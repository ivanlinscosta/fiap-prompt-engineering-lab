"""Ferramentas (tools) do Quantum Knowledge Agent.

Cada ferramenta tem duas partes:
  - a DEFINIÇÃO (nome, descrição e parâmetros em JSON Schema), que vai para o LLM decidir
    quando chamar a ferramenta e com quais argumentos;
  - a FUNÇÃO Python, que o agent.py executa quando o LLM pede a chamada.

O acesso às APIs já está pronto (quantum_client.py e kb.py). O que é de vocês são os blocos
marcados com "TODO [Aula 06] REGRAS": é ali que a política da loja vira código. O LLM pode
pedir qualquer coisa; quem decide o que pode ou não pode é a regra dentro da ferramenta.

Cada bloco começa com raise NotImplementedError. Enquanto algum desses raise existir em
REGRAS_OBRIGATORIAS, o chat não atende (agent.pendencias()). Apague o raise ao escrever a regra.

Ferramentas:
  buscar_base_conhecimento  -> knowledge base (/kb/chunks)
  consultar_politicas       -> policies (/policies)
  consultar_cliente         -> customers (/customers/search, /customers/{id}/context)
  consultar_pedido          -> orders (/orders/{id}, /orders/{id}/shipment) + devoluções do cliente
  consultar_reembolso       -> refunds (/refunds/{id})
  criar_cupom               -> customers + orders + devoluções/reembolsos -> cupom gravado em data/cupons.json

Teste no terminal (sem LLM):
    python tools.py buscar_base_conhecimento '{"pergunta": "Quantos dias tenho para devolver?"}'
    python tools.py consultar_pedido '{"order_id": "ORD-2026-10005", "email": "marina.oliveira@example.com"}'
    python tools.py criar_cupom '{"order_id": "ORD-2026-10005", "email": "marina.oliveira@example.com", "motivo": "atraso na entrega", "percentual": 10}'
"""

import json
import secrets
import sys
from datetime import date, timedelta

import httpx

import config
import kb
import quantum_client
from rastreio import checar

HOJE = date(2026, 9, 17)
VALIDADE_DIAS = 30
LIMITE_AUTOMATICO = 10
LIMITE_REVISAO = 25


class RegraNegada(Exception):
    """Uma regra de negócio barrou a ação. A mensagem vai para o LLM explicar ao cliente."""


# ================================================================ knowledge base


def buscar_base_conhecimento(pergunta: str) -> dict:
    trechos = kb.buscar(pergunta, k=4)

    melhor = trechos[0]["score"] if trechos else 0
    corte = max(config.KB_SCORE_MINIMO, melhor * 0.5)
    aceitos = [t for t in trechos if t["score"] >= corte][:3]

    return {
        "trechos": [
            {k: t[k] for k in ("doc", "secao", "titulo", "texto", "score")} for t in aceitos
        ]
    }


def consultar_politicas(categoria: str) -> dict:
    return {"politicas": quantum_client.listar_politicas(categoria=categoria, pais="BR")}


# ================================================================ customers


def _email_normalizado(email: str | None) -> str:
    return (email or "").strip().lower()


def _cliente_por_email(email: str) -> dict:
    informado = _email_normalizado(email)
    checar(bool(informado) and "@" in informado, "Informe o e-mail completo do cadastro.", regra="e-mail completo")
    clientes = quantum_client.buscar_clientes(email=informado)
    exatos = [c for c in clientes if _email_normalizado(c.get("email")) == informado]
    checar(
        len(exatos) == 1,
        "Não foi possível confirmar o cadastro com o e-mail informado.",
        regra="e-mail confere com o cadastro",
    )
    return exatos[0]


def consultar_cliente(email: str) -> dict:
    cliente = _cliente_por_email(email)
    contexto = quantum_client.contexto_cliente(cliente["id"])

    return {
        "cliente": {
            "primeiro_nome": cliente["name"].split()[0],
            "segmento": cliente.get("segment"),
            "fidelidade": cliente.get("loyalty_tier"),
        },
        "contexto": {
            "pedidos_em_aberto": contexto.get("open_orders"),
            "atendimentos_em_aberto": contexto.get("open_support_cases"),
        },
    }


# ================================================================ orders


def _data(valor) -> date | None:
    if not valor:
        return None
    try:
        return date.fromisoformat(str(valor)[:10])
    except ValueError:
        return None


def _resumo_envio(envio: dict | None) -> dict | None:
    if not envio:
        return None
    status = envio.get("status")
    previsao = _data(envio.get("estimated_delivery"))
    fim = HOJE
    if status == "delivered":
        datas = [
            _data(evento.get("timestamp") or evento.get("at") or evento.get("date"))
            for evento in envio.get("events") or []
            if evento.get("status") == "delivered"
        ]
        datas = [d for d in datas if d]
        fim = datas[-1] if datas else None
    atraso_dias = max(0, (fim - previsao).days) if fim and previsao else 0
    eventos = envio.get("events") or []
    ultimo = eventos[-1] if eventos else {}
    return {
        "status": status,
        "transportadora": envio.get("carrier"),
        "codigo_rastreio": envio.get("tracking_code"),
        "previsao_entrega": envio.get("estimated_delivery"),
        "ultimo_evento": ultimo.get("description") or ultimo.get("status"),
        "atraso_dias": atraso_dias,
        "atraso_confirmado": atraso_dias >= 1 or status in {"delayed", "lost"},
        "data_referencia": HOJE.isoformat(),
    }


def consultar_pedido(order_id: str, email: str | None = None) -> dict:
    checar(
        bool(_email_normalizado(email)),
        "Para consultar o pedido, informe o e-mail completo do comprador.",
        regra="e-mail informado",
    )
    pedido = quantum_client.consultar_pedido(order_id.strip().upper())
    dono = quantum_client.consultar_cliente(pedido["customer_id"])
    checar(
        _email_normalizado(dono.get("email")) == _email_normalizado(email),
        "Não foi possível confirmar o pedido com o e-mail informado.",
        regra="e-mail do comprador",
    )
    try:
        envio = quantum_client.consultar_envio(pedido["id"])
    except quantum_client.NaoEncontrado:
        envio = None  # pedido ainda sem envio
    devolucoes = [
        d for d in quantum_client.devolucoes_do_cliente(pedido["customer_id"]) if d["order_id"] == pedido["id"]
    ]

    return {
        "pedido": {
            "id": pedido["id"],
            "status": pedido["status"],
            "criado_em": pedido.get("created_at"),
            "total": pedido.get("total"),
            "moeda": pedido.get("currency", "BRL"),
            "itens": [
                {"nome": item.get("name"), "quantidade": item.get("quantity")}
                for item in pedido.get("items") or []
            ],
        },
        "envio": _resumo_envio(envio),
        "devolucoes": [
            {"status": d.get("status"), "protocolo": d.get("protocol") or d.get("return_id")}
            for d in devolucoes
        ],
    }


# ================================================================ refunds


def consultar_reembolso(refund_id: str) -> dict:
    return {"reembolso": quantum_client.consultar_reembolso(refund_id.strip().upper())}


# ================================================================ cupons


def _gravar_cupom(cupom: dict) -> None:
    config.CUPONS_PATH.parent.mkdir(exist_ok=True)
    cupons = json.loads(config.CUPONS_PATH.read_text(encoding="utf-8")) if config.CUPONS_PATH.exists() else []
    cupons.append(cupom)
    config.CUPONS_PATH.write_text(json.dumps(cupons, ensure_ascii=False, indent=2), encoding="utf-8")


def cupons_emitidos(order_id: str | None = None) -> list[dict]:
    if not config.CUPONS_PATH.exists():
        return []
    cupons = json.loads(config.CUPONS_PATH.read_text(encoding="utf-8"))
    return [c for c in cupons if order_id is None or c["order_id"] == order_id]


def criar_cupom(order_id: str, email: str, motivo: str, percentual: float) -> dict:
    # Tudo o que a regra pode precisar já vem carregado das APIs:
    cliente = _cliente_por_email(email)
    pedido = quantum_client.consultar_pedido(order_id.strip().upper())
    contexto = quantum_client.contexto_cliente(cliente["id"])  # returns_last_12_months, open_orders...
    devolucoes = quantum_client.devolucoes_do_cliente(cliente["id"])  # status "refunded" = já reembolsado
    anteriores = cupons_emitidos(pedido["id"])  # cupons que o agente já deu para este pedido

    try:
        percentual = float(percentual)
    except (TypeError, ValueError):
        percentual = -1

    checar(pedido["customer_id"] == cliente["id"], "Este pedido não pertence ao e-mail informado.", regra="dono do pedido")
    checar(pedido["status"] != "cancelled", "Pedido cancelado não recebe cupom de compensação.", regra="pedido não cancelado")
    checar(0 < percentual <= 100, "O percentual precisa estar entre 0 e 100.", regra="percentual válido")

    do_cliente = [c for c in anteriores if c.get("customer_id") == cliente["id"]]
    if do_cliente:
        checar(True, "", regra="um cupom por pedido")
        return {
            "cupom": do_cliente[0],
            "aviso": "Este pedido já tinha um cupom de compensação. O código informado é o mesmo.",
        }

    try:
        envio = _resumo_envio(quantum_client.consultar_envio(pedido["id"]))
    except quantum_client.NaoEncontrado:
        envio = None
    checar(
        bool(envio and envio["atraso_confirmado"]),
        "O sistema não confirma atraso nem extravio neste pedido. Não há cupom. O caso precisa de análise humana.",
        regra="atraso ou extravio confirmado",
    )
    checar(
        not any(d.get("order_id") == pedido["id"] and d.get("status") == "refunded" for d in devolucoes),
        "Este pedido já foi reembolsado e não recebe cupom de compensação.",
        regra="pedido não reembolsado",
    )
    checar(
        percentual <= LIMITE_REVISAO,
        "Desconto acima de 25% fica fora da alçada do atendimento automático. Não há cupom. O caso precisa de análise humana.",
        regra="dentro da alçada automática",
    )

    percentual_aprovado = percentual
    validade_dias = VALIDADE_DIAS
    revisao_interna = percentual_aprovado > LIMITE_AUTOMATICO

    cupom = {
        "codigo": f"QTM-{secrets.token_hex(3).upper()}",
        "order_id": pedido["id"],
        "customer_id": cliente["id"],
        "percentual": percentual_aprovado,
        "motivo": motivo,
        "valido_ate": (HOJE + timedelta(days=validade_dias)).isoformat(),
        "criado_em": HOJE.isoformat(),
        "revisao_interna": revisao_interna,
    }
    _gravar_cupom(cupom)
    resposta = {"cupom": cupom}
    if revisao_interna:
        resposta["aviso"] = "A concessão deste cupom segue para revisão interna."
    return resposta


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
            "Consulta um pedido pelo número (ex.: ORD-2026-10005): status, itens, valores, rastreio do envio e "
            "devoluções abertas. Informe o e-mail do comprador quando o cliente tiver dito."
        ),
        "parametros": {
            "type": "object",
            "properties": {
                "order_id": {"type": "string", "description": "Número do pedido, formato ORD-AAAA-NNNNN."},
                "email": {"type": "string", "description": "E-mail do comprador, se o cliente informou."},
            },
            "required": ["order_id"],
        },
        "funcao": consultar_pedido,
    },
    {
        "nome": "consultar_reembolso",
        "descricao": "Consulta o status de um reembolso pelo identificador.",
        "parametros": {
            "type": "object",
            "properties": {"refund_id": {"type": "string"}},
            "required": ["refund_id"],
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
    except TypeError as erro:
        return {"erro": f"Argumentos inválidos para {nome}: {erro}"}


if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.argv[1] not in _POR_NOME:
        print(__doc__.split("Teste no terminal (sem LLM):")[1])
        sys.exit(2)
    print(json.dumps(executar(sys.argv[1], json.loads(sys.argv[2])), ensure_ascii=False, indent=2))
