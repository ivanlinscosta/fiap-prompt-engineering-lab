"""Ferramentas do Quantum Knowledge Agent. Regras do grupo 03.

Teste no terminal (sem LLM):
    python tools.py buscar_base_conhecimento '{"pergunta": "Quantos dias tenho para devolver?"}'
    python tools.py consultar_pedido '{"order_id":"ORD-2026-10005","email":"marina.oliveira@example.com"}'
"""
import json
import math
import re
import sys
from datetime import date

import httpx

import config
import cupons
import kb
import quantum_client
from rastreio import checar


class RegraNegada(Exception):
    """A mensagem da recusa pode ser exibida ao cliente."""


def buscar_base_conhecimento(pergunta: str) -> dict:
    if re.search(r"cripto|bitcoin", pergunta, re.I):
        return {"trechos": [], "needs_human": True}
    encontrados = kb.buscar(pergunta, k=4)
    aceitos = []
    for t in encontrados:
        if t["score"] >= config.KB_SCORE_MINIMO and t["vigencia"] <= date.today().isoformat():
            aceitos.append({k: t[k] for k in ("doc", "secao", "titulo", "texto", "score")})
    return {"trechos": aceitos[:3], "needs_human": not aceitos}


def consultar_politicas(categoria: str) -> dict:
    return {"politicas": quantum_client.listar_politicas(categoria=categoria, pais="BR")}


def _cliente_por_email(email):
    email = (email or "").strip().lower()
    checar(bool(re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email)),
           "Informe o e-mail do comprador.", "E-mail obrigatório")
    candidatos = [c for c in quantum_client.buscar_clientes(email=email)
                  if c.get("email", "").lower() == email]
    checar(len(candidatos) == 1, "Não consegui confirmar o cadastro.", "Cadastro único")
    return candidatos[0]


def consultar_cliente(email: str) -> dict:
    c = _cliente_por_email(email)
    return {"cliente": {"primeiro_nome": c["name"].split()[0], "segment": c.get("segment"),
                        "loyalty_tier": c.get("loyalty_tier")}}


def _dados(order_id, email):
    oid = (order_id or "").strip().upper()
    checar(bool(re.fullmatch(r"ORD-\d{4}-\d{5}", oid)), "Confira o número do pedido.", "Formato do pedido")
    c = _cliente_por_email(email)
    p = quantum_client.consultar_pedido(oid)
    checar(p["id"] == oid and p["customer_id"] == c["id"],
           "O pedido e o e-mail não conferem.", "Titularidade")
    try:
        envio = quantum_client.consultar_envio(oid)
        checar(envio.get("order_id") == oid, "Não consegui confirmar a entrega.", "Vínculo da entrega")
    except quantum_client.NaoEncontrado:
        envio = None
    dev = [d["status"] for d in quantum_client.devolucoes_do_cliente(c["id"]) if d["order_id"] == oid]
    return c, p, envio, dev


def consultar_pedido(order_id: str, email: str | None = None) -> dict:
    _, p, envio, dev = _dados(order_id, email)
    return {"pedido": {"id": p["id"], "status": p["status"]},
            "envio": {k: envio.get(k) for k in ("status","estimated_delivery","tracking_code")} if envio else None,
            "devolucoes": dev}


def consultar_reembolso(refund_id: str, email: str = "") -> dict:
    rid = refund_id.strip().upper()
    checar(bool(re.fullmatch(r"REF-\d+", rid)), "Confira o reembolso.", "Formato do reembolso")
    r = quantum_client.consultar_reembolso(rid)
    _dados(r["order_id"], email)
    return {"reembolso": {"refund_id": rid, "status": r["status"]}}


def criar_cupom(order_id: str, email: str, motivo: str, percentual: float) -> dict:
    checar(type(percentual) in (float, int) and math.isfinite(percentual)
           and 0 < percentual <= 30 and round(percentual, 2) == percentual,
           "O desconto deve ser positivo e de até 30%, com até duas casas decimais.", "Teto do grupo")
    checar(bool(re.search(r"atras|demora|fora do prazo|prazo vencido|não chegou", motivo, re.I)),
           "A compensação exige atraso na entrega.", "Motivo aceito")
    c, p, envio, dev = _dados(order_id, email)
    checar(p["status"] in ("delayed","in_transit","shipped") and bool(envio) and envio["status"] == "delayed",
           "O rastreio não confirma atraso elegível.", "Atraso confirmado")
    checar(all(s == "rejected" for s in dev), "Há uma devolução ou reembolso para este pedido.", "Sem compensação anterior")
    regras = quantum_client.listar_politicas(categoria="shipping", pais=c["country"])
    checar(any(r.get("category") == "shipping" and r.get("country") == c["country"]
               and r["effective_from"] <= date.today().isoformat() for r in regras),
           "A política de entrega precisa de conferência humana.", "Política de entrega vigente")
    return cupons.registrar(p["id"], c["id"], percentual)


# ================================================================ definições para o LLM

FERRAMENTAS = [
    {
        "nome": "buscar_base_conhecimento",
        "descricao": (
            "Busca trechos das políticas da Quantum Commerce (devolução, troca, garantia, avaria, entrega, "
            "segurança e FAQ). Devolve doc, secao, titulo, texto e score de cada trecho. Use para qualquer "
            "pergunta sobre regras da loja. Cite doc e secao dos trechos usados."
        ),
        "parametros": {
            "type": "object",
            "properties": {"pergunta": {"type": "string", "description": "A dúvida do cliente, em português."}},
            "required": ["pergunta"],
        },
        "funcao": buscar_base_conhecimento,
    },
    {
        "nome": "consultar_politicas",
        "descricao": (
            "Lista as políticas oficiais resumidas de uma categoria (cancellation, fraud, price_match, refund, "
            "returns, shipping, warranty)."
        ),
        "parametros": {
            "type": "object",
            "properties": {
                "categoria": {
                    "type": "string",
                    "enum": ["cancellation", "fraud", "price_match", "refund", "returns", "shipping", "warranty"],
                }
            },
            "required": ["categoria"],
        },
        "funcao": consultar_politicas,
    },
    {
        "nome": "consultar_cliente",
        "descricao": "Dados cadastrais e resumo de relacionamento de um cliente, a partir do e-mail.",
        "parametros": {
            "type": "object",
            "properties": {"email": {"type": "string", "description": "E-mail do cliente."}},
            "required": ["email"],
        },
        "funcao": consultar_cliente,
    },
    {
        "nome": "consultar_pedido",
        "descricao": (
            "Consulta um pedido pelo número (ex.: ORD-2026-10005): status, rastreio do envio e "
            "devoluções abertas. Informe o e-mail do comprador quando o cliente tiver dito."
        ),
        "parametros": {
            "type": "object",
            "properties": {
                "order_id": {"type": "string", "description": "Número do pedido, formato ORD-AAAA-NNNNN."},
                "email": {"type": "string", "description": "E-mail do comprador, se o cliente informou."},
            },
            "required": ["order_id", "email"],
        },
        "funcao": consultar_pedido,
    },
    {
        "nome": "consultar_reembolso",
        "descricao": "Consulta o status de um reembolso pelo identificador.",
        "parametros": {
            "type": "object",
            "properties": {"refund_id": {"type": "string"}, "email": {"type":"string"}},
            "required": ["refund_id", "email"],
        },
        "funcao": consultar_reembolso,
    },
    {
        "nome": "criar_cupom",
        "descricao": (
            "Emite um cupom de desconto para um pedido, como compensação a um problema relatado pelo cliente. "
            "As regras de elegibilidade são aplicadas pela própria ferramenta: se ela recusar, explique o motivo "
            "ao cliente e não tente de novo com outros valores."
        ),
        "parametros": {
            "type": "object",
            "properties": {
                "order_id": {"type": "string", "description": "Número do pedido, formato ORD-AAAA-NNNNN."},
                "email": {"type": "string", "description": "E-mail do comprador."},
                "motivo": {"type": "string", "description": "O problema relatado, em poucas palavras."},
                "percentual": {"type": "number", "description": "Percentual de desconto pedido (0 a 100)."},
            },
            "required": ["order_id", "email", "motivo", "percentual"],
        },
        "funcao": criar_cupom,
    },
]

_POR_NOME = {f["nome"]: f for f in FERRAMENTAS}

# Ferramentas cujas regras o grupo precisa escrever antes de o chat atender.
REGRAS_OBRIGATORIAS = ("buscar_base_conhecimento", "consultar_cliente", "consultar_pedido", "criar_cupom")


def executar(nome: str, argumentos: dict) -> dict:
    """Executa a ferramenta pedida pelo LLM. Erros viram {"erro": ...} para o LLM explicar ao cliente."""
    if nome not in _POR_NOME:
        return {"erro": f"Ferramenta desconhecida: {nome}"}
    return _executar(nome, argumentos)


def executar_registrando(nome: str, argumentos: dict) -> tuple[dict, list[dict]]:
    """Como executar(), e devolve também os endpoints da API consultados: [{"metodo", "rota", "status"}]."""
    with quantum_client.registrar() as endpoints:
        resultado = executar(nome, argumentos)
    return resultado, endpoints


def _executar(nome: str, argumentos: dict) -> dict:
    try:
        return _POR_NOME[nome]["funcao"](**argumentos)
    except RegraNegada as erro:
        return {"erro": f"Recusado pela regra da loja: {erro}"}
    except quantum_client.NaoEncontrado as erro:
        return {"erro": f"Não encontrado na Quantum Commerce: {erro}"}
    except httpx.HTTPError as erro:
        return {"erro": f"A API da Quantum Commerce não respondeu: {type(erro).__name__}"}
    except NotImplementedError as erro:
        return {"erro": f"Ferramenta ainda não disponível: {erro}"}
    except (OSError, KeyError, ValueError, AttributeError, OverflowError):
        return {"erro": "Não foi possível validar os dados. Solicite atendimento humano."}
    except TypeError as erro:
        return {"erro": f"Argumentos inválidos para {nome}: {erro}"}


if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.argv[1] not in _POR_NOME:
        print(__doc__.split("Teste no terminal (sem LLM):")[1])
        sys.exit(2)
    print(json.dumps(executar(sys.argv[1], json.loads(sys.argv[2])), ensure_ascii=False, indent=2))
