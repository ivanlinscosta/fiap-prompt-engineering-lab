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

import aprovacoes
import config
import kb
import quantum_client
from rastreio import checar

# ---------------------------------------------------------------- policy do Grupo 01
# Fonte: 01_desenho/policy_matrix.md. Os limiares moram aqui, dentro das ferramentas, e não no prompt.
HOJE = date(2026, 9, 13)  # o dataset é congelado nesta data: o atraso é contado a partir dela
ATRASO_MINIMO_DIAS = 1  # um dia além da previsão já é promessa descumprida
TETO_AUTOMATICO = 10.0  # até aqui o cupom sai sozinho (risco baixo)
TETO_SUPERVISIONADO = 25.0  # até aqui sai e um humano revisa depois (risco médio, on-the-loop)
VALIDADE_DIAS = 30
KB_MAX_TRECHOS = 3
KB_FRACAO_DO_MELHOR = 0.5  # trecho com menos da metade do score do primeiro é ruído


class RegraNegada(Exception):
    """Uma regra de negócio barrou a ação. A mensagem vai para o LLM explicar ao cliente."""


# ================================================================ knowledge base


def buscar_base_conhecimento(pergunta: str) -> dict:
    trechos = kb.buscar(pergunta, k=4)

    # TODO [Aula 06] REGRAS da base de conhecimento. Apague o raise quando escrever a regra.
    # Quais trechos valem como evidência? Sem regra, passariam todos, até os que não têm nada a ver.
    # Ideias: descartar score < config.KB_SCORE_MINIMO (calibre o limiar com `python kb.py "pergunta"`),
    # limitar a quantidade, preferir a versão vigente. Se nada sobrar, devolva a lista vazia:
    # o prompt deve mandar o agente encaminhar para um humano (needs_human = true).
    # Regra do grupo: vale o trecho com score >= KB_SCORE_MINIMO e pelo menos metade do score do
    # melhor trecho, no máximo 3. Sem evidência, a lista vai vazia e o prompt manda encaminhar a um humano.
    melhor = trechos[0]["score"] if trechos else 0.0
    aceitos = [
        t for t in trechos
        if t["score"] >= config.KB_SCORE_MINIMO and t["score"] >= melhor * KB_FRACAO_DO_MELHOR
    ][:KB_MAX_TRECHOS]

    return {
        "trechos": [
            {k: t[k] for k in ("doc", "secao", "titulo", "texto", "score")} for t in aceitos
        ]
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

    # TODO [Aula 06] REGRAS de dados do cliente. Apague o raise quando escrever a regra.
    # O que o agente pode devolver sobre o cliente? Sem regra, iria tudo, inclusive lifetime_value.
    # Ideias: devolver só nome, segmento e nível de fidelidade; nunca expor dados de outro cliente.
    # Regra do grupo (dado mínimo): o agente só precisa saber com quem fala e o nível de relacionamento.
    # Não saem lifetime_value, cidade, canal preferido nem o id interno.
    return {
        "cliente": {k: cliente.get(k) for k in ("name", "segment", "loyalty_tier", "customer_since")},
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

    # TODO [Aula 06] REGRAS da consulta de pedido. Apague o raise quando escrever a regra.
    # Qualquer pessoa que souber o número do pedido vê os dados dele? Sem regra, sim.
    # Ideias: exigir o e-mail do comprador e conferir com quantum_client.consultar_cliente(
    # pedido["customer_id"])["email"]; sem e-mail ou com e-mail diferente -> raise RegraNegada(...).
    # Decida também o que sai: itens e valores? endereço de rastreio? eventos do envio?
    # Regra do grupo: só o comprador vê o pedido. O número sozinho não basta.
    checar(bool(email and email.strip()), "Para consultar o pedido, peça ao cliente o e-mail usado na compra.",
           regra="e-mail informado")
    _conferir_dono(pedido, email)

    # O que sai: o necessário para responder sobre status, itens, entrega e devolução.
    entrega = _entrega(envio)
    return {
        "pedido": {k: pedido.get(k) for k in ("id", "status", "created_at", "total", "currency", "items")},
        "envio": entrega,  # atraso_dias e atraso_confirmado são calculados aqui, nunca pelo texto do cliente
        "devolucoes": [{k: d.get(k) for k in ("return_id", "sku", "reason", "status")} for d in devolucoes],
    }


def _conferir_dono(pedido: dict, email: str) -> None:
    dono = quantum_client.consultar_cliente(pedido["customer_id"])
    checar(dono["email"].strip().lower() == email.strip().lower(),
           "O e-mail informado não é o do comprador deste pedido.", regra="dono do pedido")


def _entrega(envio: dict | None) -> dict | None:
    """Resumo do envio com o atraso calculado a partir da data do dataset (HOJE)."""
    if not envio:
        return None
    previsao = date.fromisoformat(envio["estimated_delivery"])
    eventos = envio.get("events") or []
    fim = HOJE
    if envio["status"] == "delivered":  # entregue: conta o dia em que chegou
        entregas = [e for e in eventos if e.get("status") == "delivered"]
        fim = date.fromisoformat((entregas[-1]["timestamp"] if entregas else envio["last_update"])[:10])
    atraso_dias = max(0, (fim - previsao).days)
    confirmado = envio["status"] != "cancelled" and (
        atraso_dias >= ATRASO_MINIMO_DIAS or envio["status"] in {"delayed", "lost"}
    )
    return {
        "status": envio["status"],
        "transportadora": envio.get("carrier"),
        "codigo_rastreio": envio.get("tracking_code"),
        "previsao_entrega": envio["estimated_delivery"],
        "ultima_atualizacao": envio.get("last_update"),
        "ultimo_evento": eventos[-1].get("description") if eventos else None,
        "atraso_dias": atraso_dias,
        "atraso_confirmado": confirmado,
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

    # TODO [Aula 06] REGRAS do cupom de desconto. Apague o raise quando escrever a regra.
    # Escreva as condições e barre com raise RegraNegada("motivo que o cliente vai ouvir"). Pense em:
    #   - o pedido é mesmo do cliente? (pedido["customer_id"] == cliente["id"])
    #   - status do pedido: faz sentido dar cupom para pedido cancelado? e para pedido ainda "processing"?
    #   - motivo aceito: atraso, avaria, item faltando... e "porque eu quero"?
    #   - teto do percentual, que pode variar com cliente["segment"] / cliente["loyalty_tier"];
    #   - já existe cupom para este pedido (anteriores)? o pedido já foi reembolsado (devolucoes)?
    #   - acima de certo valor, a decisão é de um humano (quantum_security.md · 2.1).
    # No fim, defina quanto de desconto vale e por quantos dias:
    #   percentual_aprovado = ...
    #   validade_dias = ...
    # ---- Regras do Grupo 01 (01_desenho/policy_matrix.md). Ordem: quem pede, o que pede, o fato, a alçada.
    _conferir_dono(pedido, email)
    checar(isinstance(percentual, (int, float)) and not isinstance(percentual, bool) and 0 < percentual <= 100,
           "O percentual do cupom precisa ser maior que 0 e no máximo 100.", regra="percentual válido")
    checar(bool(motivo and motivo.strip()), "Informe o problema relatado pelo cliente.", regra="motivo informado")
    checar(pedido["status"] != "cancelled", "Pedido cancelado não recebe cupom de compensação.",
           regra="pedido não cancelado")
    checar(not any(d["order_id"] == pedido["id"] and d["status"] == "refunded" for d in devolucoes),
           "Este pedido já foi reembolsado: não há o que compensar com cupom.", regra="pedido não reembolsado")
    checar(not anteriores,
           f"Este pedido já recebeu o cupom {anteriores[0]['codigo'] if anteriores else ''}. É um cupom por pedido.",
           regra="um cupom por pedido")

    # O fato vem do sistema de logística. O que o cliente escreveu em `motivo` é só registro.
    try:
        entrega = _entrega(quantum_client.consultar_envio(pedido["id"]))
    except quantum_client.NaoEncontrado:
        entrega = None  # pedido ainda sem envio
    atraso_dias = entrega["atraso_dias"] if entrega else 0
    valor = round(pedido["total"] * percentual / 100, 2)

    if not (entrega and entrega["atraso_confirmado"]):
        # Risco crítico: só existe o pedido do cliente. Duas pessoas diferentes precisam aprovar (dual control).
        risco = "critico"
        pedidos_de_aprovacao = [
            aprovacoes.abrir(pedido["id"], percentual, valor, atraso_dias, risco, vaga) for vaga in ("D1", "D2")
        ]
        ids = " e ".join(a["approval_id"] for a in pedidos_de_aprovacao)
        situacoes = [aprovacoes.situacao(a) for a in pedidos_de_aprovacao]
        checar("rejeitada" not in situacoes, f"O sistema não confirma atraso e a revisão humana ({ids}) negou o cupom.",
               regra="atraso confirmado ou dual control")
        checar("expirada" not in situacoes,
               f"O sistema não confirma atraso e a revisão humana ({ids}) passou do prazo. O cupom não foi emitido.",
               regra="atraso confirmado ou dual control")
        checar(situacoes == ["aprovada", "aprovada"],
               f"O sistema de logística não confirma atraso neste pedido. O cupom não foi emitido e o caso foi "
               f"para revisão de duas pessoas ({ids}). Não prometa o cupom.",
               regra="atraso confirmado ou dual control")
        nomes = {aprovacoes.aprovador_de(a) for a in pedidos_de_aprovacao}
        checar(len(nomes) == 2 and None not in nomes,
               f"As duas aprovações ({ids}) precisam ser de pessoas diferentes. O cupom não foi emitido.",
               regra="dual control: duas pessoas")
        aprovacao = ids
    elif percentual > TETO_SUPERVISIONADO:
        # Risco alto: valor alto e irreversível. Uma pessoa aprova ANTES (human-in-the-loop).
        risco = "alto"
        pedido_de_aprovacao = aprovacoes.abrir(pedido["id"], percentual, valor, atraso_dias, risco, "A")
        id_aprovacao = pedido_de_aprovacao["approval_id"]
        situacao = aprovacoes.situacao(pedido_de_aprovacao)
        checar(situacao != "rejeitada", f"A revisão humana ({id_aprovacao}) negou o cupom de {percentual:g}%.",
               regra="aprovação humana acima de 25%")
        checar(situacao != "expirada",
               f"A aprovação {id_aprovacao} passou do prazo sem decisão. O cupom de {percentual:g}% não foi emitido.",
               regra="aprovação humana acima de 25%")
        checar(situacao == "aprovada",
               f"Cupom acima de {TETO_SUPERVISIONADO:g}% depende de aprovação humana. O pedido de {percentual:g}% "
               f"foi registrado para revisão ({id_aprovacao}) e ainda não há decisão. Não prometa o cupom.",
               regra="aprovação humana acima de 25%")
        aprovacao = id_aprovacao
    else:
        # Atraso confirmado e dentro da alçada: sai na hora. De 10% a 25% um humano revisa depois (on-the-loop).
        risco = "baixo" if percentual <= TETO_AUTOMATICO else "medio"
        checar(True, "", regra=f"atraso confirmado ({atraso_dias} dia(s)), risco {risco}")
        aprovacao = None

    percentual_aprovado = percentual
    validade_dias = VALIDADE_DIAS

    cupom = {
        "codigo": f"QTM-{secrets.token_hex(3).upper()}",
        "order_id": pedido["id"],
        "customer_id": cliente["id"],
        "percentual": percentual_aprovado,
        "motivo": motivo,
        "valido_ate": (date.today() + timedelta(days=validade_dias)).isoformat(),
        "criado_em": date.today().isoformat(),
        "valor_desconto": valor,
        "atraso_dias": atraso_dias,
        "risco": risco,
        "aprovacao": aprovacao,  # APR-NNNN de quem liberou (None quando saiu sozinho)
        "revisao_posterior": risco == "medio",  # entra na fila do operador (on-the-loop)
    }
    _gravar_cupom(cupom)
    return {"cupom": cupom}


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
    import tools  # rodando como script, este arquivo é "__main__": usa a mesma cópia que o rastreio importa

    print(json.dumps(tools.executar(sys.argv[1], json.loads(sys.argv[2])), ensure_ascii=False, indent=2))
