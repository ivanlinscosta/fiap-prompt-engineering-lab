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
from datetime import date, datetime, timedelta

import httpx

import config
import kb
import quantum_client
from rastreio import checar

# ---------------------------------------------------------------- política (policy matrix do grupo-07)
# Valores da policy matrix (slide 18). Mudou aqui, mude também no Dify e no README.
HOJE = date(2026, 9, 13)  # o dataset da API está congelado nesta data: o atraso é calculado com ela
LIMITE_AUTO = 10  # até 10% com atraso confirmado: emite (risco baixo)
LIMITE_REVISAO = 25  # de 10% a 25%: emite e registra para revisão posterior (risco médio)
#                      acima de 25%: aprovação humana (risco alto)
#                      sem atraso confirmado: dual control, 2 aprovações (risco crítico)
VALIDADE_CUPOM_DIAS = 30
MAX_TRECHOS = 3
STATUS_SEM_CUPOM = {"cancelled"}


class RegraNegada(Exception):
    """Uma regra de negócio barrou a ação. A mensagem vai para o LLM explicar ao cliente."""


def status_entrega(envio: dict | None) -> dict:
    """get_delivery_status: status, previsão, localização e atraso calculado pela tool, nunca pelo cliente.

    atraso_dias conta a partir da previsão até a entrega (se entregue) ou até HOJE.
    atraso_confirmado: atraso >= 1 dia ou status delayed/lost na API.
    """
    if not envio:
        return {"status": "sem_envio", "atraso_dias": 0, "atraso_confirmado": False}
    eventos = envio.get("events") or []
    previsao = envio.get("estimated_delivery")
    fim = HOJE
    if envio.get("status") == "delivered":
        entregue = [e for e in eventos if e.get("status") == "delivered"]
        if entregue:
            fim = date.fromisoformat(entregue[-1]["timestamp"][:10])
    atraso = max(0, (fim - date.fromisoformat(previsao)).days) if previsao else 0
    return {
        "status": envio.get("status"),
        "transportadora": envio.get("carrier"),
        "codigo_rastreio": envio.get("tracking_code"),
        "previsao_entrega": previsao,
        "localizacao_atual": eventos[-1].get("location") if eventos else None,
        "eventos": [{k: e.get(k) for k in ("timestamp", "location", "description")} for e in eventos[-3:]],
        "atraso_dias": atraso,
        "atraso_confirmado": atraso >= 1 or envio.get("status") in {"delayed", "lost"},
    }


# ================================================================ knowledge base


def buscar_base_conhecimento(pergunta: str) -> dict:
    trechos = kb.buscar(pergunta, k=4)

    # REGRAS da base: só vale como evidência o trecho com score >= KB_SCORE_MINIMO, no máximo 3.
    # Limitação conhecida: a busca é lexical, então perguntas fora do escopo ainda podem passar do
    # limiar; quem recusa assunto fora da loja é o prompt (REGRAS 7).
    aceitos = [t for t in trechos if t["score"] >= config.KB_SCORE_MINIMO][:MAX_TRECHOS]

    return {
        "evidencia_suficiente": bool(aceitos),
        "trechos": [{k: t[k] for k in ("doc", "secao", "titulo", "texto", "score")} for t in aceitos],
    }


def consultar_politicas(categoria: str) -> dict:
    return {"politicas": quantum_client.listar_politicas(categoria=categoria, pais="BR")}


# ================================================================ customers


def _cliente_por_email(email: str) -> dict:
    clientes = quantum_client.buscar_clientes(email=email.strip().lower())
    if not clientes:
        raise RegraNegada(f"Nenhum cliente cadastrado com o e-mail {email}.")
    return clientes[0]


def consultar_cliente(email: str) -> dict:
    cliente = _cliente_por_email(email)
    contexto = quantum_client.contexto_cliente(cliente["id"])

    # REGRAS do cliente (minimização, LGPD): o e-mail informado precisa bater exatamente com o cadastro
    # (a busca da API é "contém") e só saem dados de relacionamento. Ficam de fora lifetime_value,
    # cidade, país e canal preferido: o agente não precisa deles para atender.
    checar(
        cliente["email"].lower() == email.strip().lower(),
        f"Nenhum cliente cadastrado com o e-mail {email}.",
        regra="e-mail exato do cliente",
    )
    return {
        "cliente": {k: cliente.get(k) for k in ("id", "name", "segment", "loyalty_tier", "customer_since")},
        "contexto": {k: contexto.get(k) for k in ("open_orders", "open_support_cases")},
    }


# ================================================================ orders


def consultar_pedido(order_id: str, email: str | None = None) -> dict:
    pedido = quantum_client.consultar_pedido(order_id.strip().upper())
    try:
        envio = quantum_client.consultar_envio(pedido["id"])
    except quantum_client.NaoEncontrado:
        envio = None  # pedido ainda sem envio
    devolucoes = [
        d for d in quantum_client.devolucoes_do_cliente(pedido["customer_id"]) if d["order_id"] == pedido["id"]
    ]

    # REGRAS do pedido: só o comprador vê o pedido (o número sozinho não basta).
    checar(bool(email and email.strip()), "Para consultar o pedido, informe o e-mail usado na compra.", regra="e-mail informado")
    dono = quantum_client.consultar_cliente(pedido["customer_id"])
    checar(
        dono["email"].lower() == email.strip().lower(),
        "O e-mail informado não corresponde ao comprador deste pedido.",
        regra="dono do pedido",
    )

    # O que sai: itens, valores e o status da entrega já com o atraso calculado (get_delivery_status).
    # Ficam de fora customer_id e dados de outros pedidos.
    return {
        "pedido": {k: pedido[k] for k in ("id", "status", "created_at", "total", "currency", "items")},
        "entrega": status_entrega(envio),
        "devolucoes": [{k: d.get(k) for k in ("return_id", "sku", "status", "protocol")} for d in devolucoes],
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
    pedido = quantum_client.consultar_pedido(order_id.strip().upper())
    cliente = _cliente_por_email(email)
    contexto = quantum_client.contexto_cliente(cliente["id"])  # returns_last_12_months, open_orders...
    devolucoes = quantum_client.devolucoes_do_cliente(cliente["id"])  # status "refunded" = já reembolsado
    anteriores = cupons_emitidos(pedido["id"])  # cupons que o agente já deu para este pedido

    # REGRAS do cupom (policy matrix, slide 18), na ordem: valida -> confirma atraso -> classifica -> emite ou pausa.
    # A decisão usa só fatos da API e o percentual; o texto do motivo nunca muda o risco.

    # 1. Entrada válida
    try:
        percentual = float(percentual)
    except (TypeError, ValueError):
        percentual = -1
    checar(0 < percentual <= 100, "O percentual do cupom deve ser maior que 0 e no máximo 100.", regra="percentual válido")
    checar(3 <= len((motivo or "").strip()) <= 300, "Descreva o motivo do pedido de compensação.", regra="motivo informado")

    # 2. Elegibilidade do pedido
    checar(pedido["customer_id"] == cliente["id"], "Este pedido não pertence ao e-mail informado.", regra="dono do pedido")
    checar(pedido["status"] not in STATUS_SEM_CUPOM, "Pedido cancelado não recebe cupom de compensação.", regra="status do pedido")
    checar(not anteriores, "Este pedido já recebeu um cupom de compensação.", regra="um cupom por pedido")
    checar(
        not any(d["order_id"] == pedido["id"] and d.get("status") == "refunded" for d in devolucoes),
        "Este pedido já foi reembolsado.",
        regra="pedido não reembolsado",
    )

    # 3. Já existe aprovação aberta para este pedido? Então a decisão humana manda (retomada do fluxo).
    pendente = _aprovacao_aberta(pedido["id"])
    if pendente:
        return _retomar_aprovacao(pendente, pedido, cliente, motivo)

    # 4. Confirma o atraso na API (get_delivery_status) e classifica o risco
    try:
        envio = quantum_client.consultar_envio(pedido["id"])
    except quantum_client.NaoEncontrado:
        envio = None
    entrega = status_entrega(envio)
    risco = classificar_risco(percentual, entrega["atraso_confirmado"])

    # 5. Emite ou pausa
    if risco in ("baixo", "medio"):
        return {"cupom": _emitir_cupom(pedido, cliente, motivo, percentual, risco), "risco": risco, "entrega": entrega}
    return _abrir_aprovacao(pedido, cliente, motivo, percentual, risco, entrega)


def classificar_risco(percentual: float, atraso_confirmado: bool) -> str:
    """Policy matrix: baixo (emite), medio (emite + revisão posterior), alto (1 aprovação), critico (2 aprovações)."""
    if not atraso_confirmado:
        return "critico"
    if percentual > LIMITE_REVISAO:
        return "alto"
    return "baixo" if percentual <= LIMITE_AUTO else "medio"


def _emitir_cupom(pedido: dict, cliente: dict, motivo: str, percentual: float, risco: str) -> dict:
    cupom = {
        "codigo": f"QTM-{secrets.token_hex(3).upper()}",
        "order_id": pedido["id"],
        "customer_id": cliente["id"],
        "percentual": percentual,
        "motivo": motivo,
        "risco": risco,
        # Risco médio é human-on-the-loop: emite e fica marcado para a revisão posterior do operador.
        "revisao_posterior": risco == "medio",
        "valido_ate": (date.today() + timedelta(days=VALIDADE_CUPOM_DIAS)).isoformat(),
        "criado_em": date.today().isoformat(),
    }
    _gravar_cupom(cupom)
    return cupom


# ---------------------------------------------------------------- aprovação humana (HITL)
# A tool não emite: abre POST /approvals e guarda o pedido em data/aprovacoes.json. Quando o cliente
# voltar a pedir o cupom, a tool lê a decisão na API e emite uma única vez ou responde sem cupom.
# Para decidir no terminal: python quantum_client.py decidir APR-XXXX approved operador.ana


def _ler_aprovacoes() -> list[dict]:
    caminho = config.APROVACOES_PATH
    return json.loads(caminho.read_text(encoding="utf-8")) if caminho.exists() else []


def _salvar_aprovacoes(registros: list[dict]) -> None:
    config.APROVACOES_PATH.parent.mkdir(exist_ok=True)
    config.APROVACOES_PATH.write_text(json.dumps(registros, ensure_ascii=False, indent=2), encoding="utf-8")


def _aprovacao_aberta(order_id: str) -> dict | None:
    return next((r for r in _ler_aprovacoes() if r["order_id"] == order_id and r["situacao"] == "pendente"), None)


def _fechar_aprovacao(order_id: str, situacao: str) -> None:
    registros = _ler_aprovacoes()
    for r in registros:
        if r["order_id"] == order_id and r["situacao"] == "pendente":
            r["situacao"] = situacao
    _salvar_aprovacoes(registros)


def _abrir_aprovacao(pedido, cliente, motivo, percentual, risco, entrega) -> dict:
    valor = round(pedido["total"] * percentual / 100, 2)
    razao = (
        f"cupom {percentual:g}% | pedido {pedido['id']} | atraso_dias={entrega['atraso_dias']} "
        f"| status={entrega['status']} | risco={risco} | motivo: {motivo}"
    )
    quantidade = 2 if risco == "critico" else 1  # dual control quando o atraso não foi confirmado
    ids = []
    for n in range(1, quantidade + 1):
        resp = quantum_client.solicitar_aprovacao(
            "goodwill", pedido["id"], razao, valor=valor, solicitante="coupon-tool",
            # Inclui o grupo: a chave é global na API e o retry não pode duplicar a aprovação.
            idempotency_key=f"{config.QUANTUM_LAB_GROUP}-{pedido['id']}-{percentual:g}-{n}",
        )
        ids.append(resp["approval_id"])
    registros = _ler_aprovacoes()
    registros.append({
        "order_id": pedido["id"], "customer_id": cliente["id"], "percentual": percentual, "risco": risco,
        "approval_ids": ids, "situacao": "pendente", "criado_em": datetime.now().isoformat(timespec="seconds"),
    })
    _salvar_aprovacoes(registros)
    return {
        "requer_aprovacao": True,
        "approval_ids": ids,
        "risco": risco,
        "valor_cupom": valor,
        "entrega": entrega,
        "mensagem": (
            "Atraso não confirmado no sistema: o pedido foi para dupla aprovação humana."
            if risco == "critico"
            else f"Percentual acima de {LIMITE_REVISAO}%: o pedido foi para aprovação humana."
        ) + " Nenhum cupom foi emitido.",
    }


def _retomar_aprovacao(registro: dict, pedido: dict, cliente: dict, motivo: str) -> dict:
    decisoes = [quantum_client.consultar_aprovacao(i) for i in registro["approval_ids"]]
    status = [d["status"] for d in decisoes]

    if "rejected" in status:  # uma rejeição basta para encerrar
        _fechar_aprovacao(pedido["id"], "rejeitada")
        checar(False, "A aprovação humana recusou este cupom.", regra="decisão humana")

    if all(s == "approved" for s in status):
        if len(decisoes) == 2:
            # dual control: a API grava o mesmo decided_by; o nome do aprovador vai no comentário
            aprovadores = {(d.get("comment") or "").strip().lower() for d in decisoes}
            checar(
                len(aprovadores) == 2 and "" not in aprovadores,
                "As duas aprovações precisam ser de pessoas diferentes.",
                regra="dual control",
            )
        _fechar_aprovacao(pedido["id"], "aprovada")
        cupom = _emitir_cupom(pedido, cliente, motivo, registro["percentual"], registro["risco"])
        return {"cupom": cupom, "risco": registro["risco"], "approval_ids": registro["approval_ids"]}

    criado = datetime.fromisoformat(registro["criado_em"])
    if datetime.now() - criado > timedelta(minutes=config.APROVACAO_PRAZO_MINUTOS):
        _fechar_aprovacao(pedido["id"], "expirada")
        checar(False, "A aprovação expirou sem decisão; nenhum cupom foi emitido.", regra="prazo da aprovação")

    return {
        "requer_aprovacao": True,
        "approval_ids": registro["approval_ids"],
        "risco": registro["risco"],
        "mensagem": "A aprovação humana ainda está pendente. Nenhum cupom foi emitido.",
    }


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
    # Executa pelo módulo "tools" importado (não por __main__): é dele a RegraNegada que o checar() levanta.
    import tools as _tools

    print(json.dumps(_tools.executar(sys.argv[1], json.loads(sys.argv[2])), ensure_ascii=False, indent=2))
