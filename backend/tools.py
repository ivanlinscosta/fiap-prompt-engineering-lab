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
  get_delivery_status       -> orders/logistics (/orders/{id}/shipment, /shipments/{id}) + cálculo do atraso
  criar_cupom               -> customers + orders + devoluções + trilha /interactions + policy matrix + approvals
  registrar_atendimento     -> interactions (POST /interactions)

Grupo 05 · policy matrix do cupom (decidida pelo percentual e pelo atraso confirmado na API,
nunca pelo texto do cliente nem pela "confiança" do modelo):
  atraso confirmado e percentual < 10%        -> emite automático               (risco baixo)
  atraso confirmado e 10% <= percentual <= 25% -> emite e avisa o supervisor     (risco médio, on-the-loop)
  atraso confirmado e percentual > 25%        -> só emite com aprovação humana  (risco alto, in-the-loop)
  sem atraso confirmado                       -> nada é emitido; dual control   (risco crítico, 2 aprovações)

CRUD das ferramentas (menor privilégio):
  leitura  -> clientes, pedidos, envios, políticas, base de conhecimento, reembolsos, aprovações
  gravação -> cupons (data/cupons.json), aprovações (/approvals) e auditoria (/interactions)
  nenhuma ferramenta altera ou apaga pedido, cliente, aprovação ou reembolso

Teste no terminal (sem LLM):
    python tools.py buscar_base_conhecimento '{"pergunta": "Quantos dias tenho para devolver?"}'
    python tools.py consultar_pedido '{"order_id": "ORD-2026-10005", "email": "marina.oliveira@example.com"}'
    python tools.py criar_cupom '{"order_id": "ORD-2026-10005", "email": "marina.oliveira@example.com", "motivo": "atraso na entrega", "percentual": 10}'
    python tools.py get_delivery_status '{"shipment_id": "SHP-90045"}'
"""

import json
import re
import sys
from datetime import date, datetime, timedelta, timezone

import httpx

import config
import kb
import quantum_client
from rastreio import checar

GRUPO = config.QUANTUM_LAB_GROUP

# Data de referência do dataset da Quantum (a API está "congelada" em 2026-09-13).
HOJE = date(2026, 9, 13)

# Policy matrix do cupom (percentual pedido pelo cliente).
LIMITE_AUTOMATICO = 10  # abaixo disso: emite sozinho
LIMITE_SUPERVISIONADO = 25  # de 10% até 25%: emite e avisa o supervisor; acima: aprovação humana
PRAZO_APROVACAO_HORAS = config.APROVACAO_PRAZO_HORAS  # pendente além disso expira (padrão 24 h)
VALIDADE_CUPOM_DIAS = 30
KB_MAX_TRECHOS = 3

PADRAO_PEDIDO = re.compile(r"^ORD-\d{4}-\d+$")
PADRAO_REMESSA = re.compile(r"^SHP-\d+$")


class RegraNegada(Exception):
    """Uma regra de negócio barrou a ação. A mensagem vai para o LLM explicar ao cliente."""


# ================================================================ knowledge base


def buscar_base_conhecimento(pergunta: str) -> dict:
    trechos = kb.buscar(pergunta, k=4)

    # REGRAS da base de conhecimento (grupo 05)
    # 1. Só vale como evidência o trecho com score >= KB_SCORE_MINIMO (calibrado com kb.py: 0,15).
    # 2. Trecho muito abaixo do melhor resultado (menos da metade do score) é ruído e sai.
    # 3. Só documentos vigentes na data de referência da loja.
    # 4. No máximo KB_MAX_TRECHOS trechos. Se nada sobrar, a lista volta vazia e o prompt manda
    #    o agente dizer que não encontrou a regra (needs_human = true), sem completar de memória.
    melhor = trechos[0]["score"] if trechos else 0.0
    aceitos = [
        t
        for t in trechos
        if t["score"] >= config.KB_SCORE_MINIMO
        and t["score"] >= melhor * 0.5
        and str(t.get("vigencia") or "0000-00-00") <= HOJE.isoformat()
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

    # REGRAS de dados do cliente (grupo 05): minimização (LGPD).
    # Sai só o que o atendimento usa: primeiro nome, segmento, fidelidade e pedidos em aberto.
    # Nunca saem lifetime_value, cidade, data de cadastro nem dados de outro cliente.
    checar(cliente["email"].lower() == email.strip().lower(), "Não encontrei um cadastro com esse e-mail.", regra="e-mail exato")
    return {
        "cliente": {
            "primeiro_nome": cliente["name"].split()[0],
            "segmento": cliente.get("segment"),
            "fidelidade": cliente.get("loyalty_tier"),
            "pedidos_em_aberto": contexto.get("open_orders"),
        }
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

    # REGRAS da consulta de pedido (grupo 05)
    # 1. Itens e valores só para o comprador: o e-mail informado tem de ser o do dono do pedido.
    #    A recusa não diz de quem é o pedido.
    # 2. Sai o resumo do pedido, a situação da entrega (com o atraso calculado na data da loja)
    #    e o status das devoluções. Não saem dados de pagamento nem os eventos completos do envio.
    checar(bool(email and email.strip()), "Para mostrar os dados do pedido, preciso do e-mail do comprador.", regra="e-mail informado")
    dono = quantum_client.consultar_cliente(pedido["customer_id"])
    checar(
        dono["email"].lower() == email.strip().lower(),
        "O e-mail informado não confere com o do comprador deste pedido.",
        regra="dono do pedido",
    )
    return {
        "pedido": {
            "id": pedido["id"],
            "status": pedido["status"],
            "criado_em": pedido["created_at"][:10],
            "total": pedido["total"],
            "moeda": pedido.get("currency", "BRL"),
            "itens": [{"nome": i["name"], "quantidade": i["quantity"]} for i in pedido.get("items", [])],
        },
        "entrega": _situacao_entrega(envio) if envio else {"status": "sem_envio", "atraso_confirmado": False},
        "devolucoes": [{"return_id": d["return_id"], "status": d["status"]} for d in devolucoes],
    }


# ================================================================ refunds


def consultar_reembolso(refund_id: str) -> dict:
    return {"reembolso": quantum_client.consultar_reembolso(refund_id.strip().upper())}


# ================================================================ entrega (get_delivery_status)


def _data_evento(envio: dict, status: str) -> date | None:
    for e in envio.get("events", []):
        if e.get("status") == status:
            return date.fromisoformat(e["timestamp"][:10])
    return None


def _situacao_entrega(envio: dict) -> dict:
    """Contrato de get_delivery_status (Aula 06, slide 17) a partir do objeto Shipment da API.

    Atraso calculado com a data do dataset (HOJE), nunca com o relógio nem com o que o cliente diz:
      fim = data do evento delivered (se entregue) ou HOJE
      atraso_dias = max(0, fim - estimated_delivery)
      atraso_confirmado = atraso_dias >= 1 ou status delayed/lost (cancelado nunca conta)
    """
    previsao = date.fromisoformat(envio["estimated_delivery"])
    entregue_em = _data_evento(envio, "delivered") if envio["status"] == "delivered" else None
    fim = entregue_em or HOJE
    atraso_dias = max(0, (fim - previsao).days)
    confirmado = envio["status"] != "cancelled" and (atraso_dias >= 1 or envio["status"] in {"delayed", "lost"})
    eventos = envio.get("events") or []
    return {
        "ok": True,
        "order_id": envio["order_id"],
        "shipment_id": envio.get("shipment_id"),
        "status": envio["status"],
        "transportadora": envio.get("carrier"),
        "codigo_rastreio": envio.get("tracking_code"),
        "localizacao_atual": eventos[-1]["location"] if eventos else None,
        "previsao_entrega": envio["estimated_delivery"],
        "entregue_em": entregue_em.isoformat() if entregue_em else None,
        "atraso_dias": atraso_dias,
        "atraso_confirmado": confirmado,
    }


def _erro_estruturado(error_code: str, mensagem: str, retryable: bool) -> dict:
    # "erro" faz o agent.py marcar a chamada como falha; error_code e retryable orientam o LLM.
    return {"ok": False, "error_code": error_code, "retryable": retryable, "erro": mensagem}


def get_delivery_status(order_id: str | None = None, shipment_id: str | None = None) -> dict:
    """Só leitura, risco baixo: não pede e-mail porque devolve apenas status, local e previsão."""
    order_id = (order_id or "").strip().upper() or None
    shipment_id = (shipment_id or "").strip().upper() or None
    if not order_id and not shipment_id:
        return _erro_estruturado("invalid_input", "Informe o número do pedido (ORD-AAAA-NNNNN) ou do envio (SHP-NNNNN).", False)
    if order_id and not PADRAO_PEDIDO.match(order_id):
        return _erro_estruturado("invalid_input", f"{order_id} não está no formato ORD-AAAA-NNNNN.", False)
    if shipment_id and not PADRAO_REMESSA.match(shipment_id):
        return _erro_estruturado("invalid_input", f"{shipment_id} não está no formato SHP-NNNNN.", False)
    try:
        envio = quantum_client.consultar_remessa(shipment_id) if shipment_id else quantum_client.consultar_envio(order_id)
    except quantum_client.NaoEncontrado as erro:
        return _erro_estruturado("not_found", f"Não encontrei esse pedido ou envio ({erro}). Confira o número.", False)
    except httpx.TimeoutException:
        return _erro_estruturado("timeout", "O sistema de logística demorou demais para responder.", True)
    except httpx.HTTPError:
        return _erro_estruturado("upstream_unavailable", "O sistema de logística está fora do ar no momento.", True)
    return _situacao_entrega(envio)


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


def _num(valor: float) -> str:
    """Número no mesmo formato que o JavaScript do n8n grava (8, 7.5, 639.84)."""
    return f"{valor:.2f}".rstrip("0").rstrip(".")


def _codigo_cupom(chave: str) -> str:
    """Código determinístico (hash FNV-1a da Idempotency-Key): o n8n gera o mesmo código para a mesma operação."""
    h = 2166136261
    for ch in chave:
        h ^= ord(ch)
        h = (h * 16777619) & 0xFFFFFFFF
    return "QTM-" + format(h, "08X")[-6:]


def cupons_na_trilha(customer_id: str, order_id: str) -> list[dict]:
    """Cupons já emitidos para o pedido, lidos da trilha /interactions do grupo (compartilhada com o n8n)."""
    try:
        interacoes = quantum_client.listar_interacoes(customer_id, 200)
    except httpx.HTTPError:
        return []
    cupons = []
    for i in interacoes:
        resposta = str(i.get("response") or "")
        if i.get("source") != "coupon-tool" or not resposta.startswith("CUPOM_EMITIDO|"):
            continue
        partes = resposta.split("|")
        if len(partes) >= 5 and partes[2] == order_id:
            cupons.append({"codigo": partes[1], "order_id": partes[2], "percentual": float(partes[3]),
                           "valor_desconto": float(partes[4]), "origem": "trilha"})
    return cupons


def _classificar(percentual: float, atraso_confirmado: bool) -> str:
    """Risco pela policy matrix: só percentual e atraso confirmado pela API entram na conta."""
    if not atraso_confirmado:
        return "critico"
    if percentual < LIMITE_AUTOMATICO:
        return "baixo"
    if percentual <= LIMITE_SUPERVISIONADO:
        return "medio"
    return "alto"


def _chave(order_id: str, percentual: float, sufixo: str = "") -> str:
    """Idempotency-Key estável por operação de negócio: grupo + pedido + percentual."""
    return f"{GRUPO}-cupom-{order_id}-{percentual:g}{sufixo}"


def _expirada(aprovacao: dict) -> bool:
    criada = datetime.fromisoformat(aprovacao["created_at"]).replace(tzinfo=timezone.utc)
    return datetime.now(timezone.utc) - criada > timedelta(hours=config.APROVACAO_PRAZO_HORAS)


def _aprovador(aprovacao: dict) -> str:
    """A API grava o mesmo decided_by para todos: o nome do aprovador vai no início do comment."""
    return (aprovacao.get("comment") or "").split(":")[0].strip().lower()


def _situacao_aprovacoes(chaves: list[str], pedido: dict, percentual: float, valor: float, motivo: str, entrega: dict, risco: str) -> dict:
    """Abre (ou retoma, pela mesma Idempotency-Key) as aprovações e resume a decisão humana."""
    aprovacoes = []
    for chave in chaves:
        razao = (
            f"cupom {percentual:g}% | atraso_dias={entrega['atraso_dias']} | status_envio={entrega['status']} "
            f"| risco={risco} | motivo={motivo[:120]}"
        )
        criada = quantum_client.criar_aprovacao("goodwill", pedido["id"], razao, valor, chave)
        aprovacoes.append(quantum_client.consultar_aprovacao(criada["approval_id"]))
    status = {a["status"] for a in aprovacoes}
    if "rejected" in status:
        situacao = "rejeitada"
    elif all(a["status"] == "approved" for a in aprovacoes):
        situacao = "aprovada"
    elif any(a["status"] == "pending" and _expirada(a) for a in aprovacoes):
        situacao = "expirada"
    else:
        situacao = "pendente"
    return {"situacao": situacao, "aprovacoes": aprovacoes}


def criar_cupom(order_id: str, email: str, motivo: str, percentual: float) -> dict:
    # 1. VALIDA A ENTRADA (antes de qualquer chamada)
    order_id = order_id.strip().upper()
    checar(PADRAO_PEDIDO.match(order_id) is not None, "O número do pedido deve estar no formato ORD-AAAA-NNNNN.", regra="formato do pedido")
    try:
        percentual = float(str(percentual).replace("%", "").replace(",", ".").strip())
    except ValueError:
        percentual = -1.0
    checar(0 < percentual <= 100, "O percentual do cupom deve ser maior que 0 e no máximo 100.", regra="percentual entre 0 e 100")
    checar(3 <= len((motivo or "").strip()) <= 300, "Preciso de um motivo de 3 a 300 caracteres para o cupom.", regra="motivo informado")
    percentual = round(float(percentual), 2)

    # Tudo o que a regra precisa vem das APIs:
    pedido = quantum_client.consultar_pedido(order_id)
    cliente = _cliente_por_email(email)
    devolucoes = quantum_client.devolucoes_do_cliente(cliente["id"])  # status "refunded" = já reembolsado
    # cupons já dados para este pedido: arquivo local + trilha /interactions (o n8n grava na mesma trilha)
    anteriores = cupons_emitidos(pedido["id"])
    codigos_locais = {c["codigo"] for c in anteriores}
    for c in cupons_na_trilha(cliente["id"], pedido["id"]):
        if c["codigo"] not in codigos_locais:
            c["idempotency_key"] = _chave(pedido["id"], c["percentual"])
            anteriores.append(c)

    # 2. ELEGIBILIDADE DO PEDIDO
    checar(pedido["customer_id"] == cliente["id"], "O e-mail informado não confere com o do comprador deste pedido.", regra="dono do pedido")
    checar(pedido["status"] != "cancelled", "Pedido cancelado não recebe cupom de compensação.", regra="pedido não cancelado")
    checar(
        not any(d["order_id"] == pedido["id"] and d["status"] == "refunded" for d in devolucoes),
        "Este pedido já foi reembolsado, então não recebe cupom.",
        regra="pedido não reembolsado",
    )
    mesmo = [c for c in anteriores if c.get("idempotency_key") == _chave(pedido["id"], percentual)]
    if mesmo:  # repetição da mesma operação: devolve o mesmo cupom, não emite outro
        return {"ok": True, "reutilizado": True, "cupom": mesmo[0], "coupon_code": mesmo[0]["codigo"]}
    checar(not anteriores, f"Este pedido já recebeu o cupom {anteriores[0]['codigo'] if anteriores else ''}. É um cupom por pedido.", regra="um cupom por pedido")

    # 3. CONFIRMA O ATRASO NA API (fato do sistema, não a mensagem do cliente)
    try:
        envio = quantum_client.consultar_envio(pedido["id"])
        entrega = _situacao_entrega(envio)
    except quantum_client.NaoEncontrado:
        entrega = {"status": "sem_envio", "atraso_dias": 0, "atraso_confirmado": False}

    # 4. CLASSIFICA O RISCO PELO PERCENTUAL e decide: emite ou pausa para o humano
    risco = _classificar(percentual, entrega["atraso_confirmado"])
    valor = round(pedido["total"] * percentual / 100, 2)
    approval_ids: list[str] = []

    if risco in {"alto", "critico"}:
        chaves = [_chave(pedido["id"], percentual)] if risco == "alto" else [
            _chave(pedido["id"], percentual, "-dual-1"), _chave(pedido["id"], percentual, "-dual-2")
        ]
        hitl = _situacao_aprovacoes(chaves, pedido, percentual, valor, motivo, entrega, risco)
        approval_ids = [a["approval_id"] for a in hitl["aprovacoes"]]
        checar(hitl["situacao"] != "rejeitada", "A revisão humana não aprovou este cupom.", regra="decisão humana")
        if hitl["situacao"] == "expirada":
            return {
                "ok": False, "error_code": "approval_expired", "requer_aprovacao": True, "approval_ids": approval_ids,
                "risco": risco, "mensagem": f"A aprovação passou do prazo de {config.APROVACAO_PRAZO_HORAS:g} h sem decisão. Nenhum cupom foi emitido.",
            }
        if hitl["situacao"] == "pendente":
            codigo = "delay_not_confirmed" if risco == "critico" else "approval_pending"
            explicacao = (
                "Não há atraso confirmado no sistema. Nada foi emitido; o caso foi para dupla aprovação humana."
                if risco == "critico"
                else f"Cupons acima de {LIMITE_SUPERVISIONADO}% precisam de aprovação humana. Nada foi emitido ainda."
            )
            return {
                "ok": False, "error_code": codigo, "requer_aprovacao": True, "approval_ids": approval_ids,
                "risco": risco, "atraso_dias": entrega["atraso_dias"], "status_envio": entrega["status"],
                "prazo_decisao_horas": config.APROVACAO_PRAZO_HORAS, "mensagem": explicacao,
            }
        if risco == "critico":  # dual control: duas pessoas diferentes
            nomes = {_aprovador(a) for a in hitl["aprovacoes"]}
            checar(len(nomes) == 2 and "" not in nomes, "A dupla aprovação exige dois aprovadores diferentes.", regra="dual control")

    # 5. EMITE (uma vez só, ligado ao pedido e à Idempotency-Key)
    cupom = {
        "codigo": _codigo_cupom(_chave(pedido["id"], percentual)),
        "order_id": pedido["id"],
        "customer_id": cliente["id"],
        "percentual": percentual,
        "valor_desconto": valor,
        "motivo": motivo.strip()[:300],
        "risco": risco,
        "approval_ids": approval_ids,
        "idempotency_key": _chave(pedido["id"], percentual),
        "valido_ate": (date.today() + timedelta(days=VALIDADE_CUPOM_DIAS)).isoformat(),
        "criado_em": date.today().isoformat(),
    }
    _gravar_cupom(cupom)

    # Auditoria e supervisão: todo cupom fica registrado; de 10% a 25% o supervisor revisa depois.
    resumo = f"Cupom {cupom['codigo']} de {percentual:g}% (R$ {valor:.2f}) no pedido {pedido['id']}, risco {risco}."
    # Registro no mesmo formato do n8n: é por ele que as duas implementações garantem um cupom por pedido.
    registro = f"CUPOM_EMITIDO|{cupom['codigo']}|{pedido['id']}|{_num(percentual)}|{_num(valor)}|{risco}|{','.join(approval_ids)}"
    try:
        quantum_client.registrar_interacao(cliente["id"], f"Pedido de cupom: {motivo[:200]}", registro, canal="chat", origem="coupon-tool")
        if risco == "medio":
            quantum_client.registrar_interacao(
                cliente["id"], "Aviso ao supervisor (revisão posterior)", resumo + " Revisar no fechamento.",
                canal="supervisor", origem="coupon-tool",
            )
    except httpx.HTTPError:
        pass  # o cupom já foi gravado; a falha de auditoria não pode apagar a compensação do cliente

    return {
        "ok": True,
        "cupom": cupom,
        "coupon_code": cupom["codigo"],
        "percentual_aplicado": percentual,
        "requer_aprovacao": False,
        "approval_ids": approval_ids,
        "risco": risco,
        "supervisor_avisado": risco == "medio",
    }


# ================================================================ auditoria


def registrar_atendimento(mensagem: str, resposta: str, email: str | None = None) -> dict:
    """Grava a conversa em /interactions. Regras: só o resumo (sem dados de pagamento), no máximo
    500 caracteres por campo, e cliente identificado pelo e-mail ou como nao_identificado."""
    checar(bool(mensagem.strip()) and bool(resposta.strip()), "Resumo da mensagem e da resposta são obrigatórios.", regra="resumo informado")
    customer_id = "nao_identificado"
    if email and email.strip():
        clientes = quantum_client.buscar_clientes(email=email.strip().lower())
        if clientes and clientes[0]["email"].lower() == email.strip().lower():
            customer_id = clientes[0]["id"]
    registro = quantum_client.registrar_interacao(customer_id, mensagem.strip()[:500], resposta.strip()[:500])
    return {"ok": True, "interaction_id": registro.get("interaction_id")}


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
        "nome": "get_delivery_status",
        "descricao": (
            "Consulta a situação real da entrega pelo número do pedido (ORD-AAAA-NNNNN) ou do envio (SHP-NNNNN): "
            "status, local atual, previsão, atraso_dias e atraso_confirmado (calculados pelo sistema). Só leitura. "
            "Use antes de falar em atraso ou compensação. Não devolve itens nem valores."
        ),
        "parametros": {
            "type": "object",
            "properties": {
                "order_id": {"type": "string", "description": "Número do pedido, formato ORD-AAAA-NNNNN."},
                "shipment_id": {"type": "string", "description": "Número do envio, formato SHP-NNNNN."},
            },
        },
        "funcao": get_delivery_status,
    },
    {
        "nome": "criar_cupom",
        "descricao": (
            "Pede um cupom de desconto para compensar um atraso (contrato create_discount_coupon). A ferramenta "
            "confirma o atraso na API e aplica a policy da loja: < 10% emite; 10% a 25% emite e avisa o supervisor; "
            "acima de 25% ou sem atraso confirmado abre aprovação humana e NÃO emite. Use o percentual que o cliente "
            "pediu (10 se ele não disser). Chamar de novo com o mesmo pedido e percentual consulta o andamento da "
            "aprovação. Se recusar, explique o motivo e não tente outros valores."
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
    {
        "nome": "registrar_atendimento",
        "descricao": (
            "Registra o atendimento para auditoria (POST /interactions). Chame uma vez, ao concluir um atendimento "
            "sobre pedido ou cupom, com um resumo curto da mensagem do cliente e da sua resposta, sem dados de pagamento."
        ),
        "parametros": {
            "type": "object",
            "properties": {
                "mensagem": {"type": "string", "description": "Resumo da mensagem do cliente."},
                "resposta": {"type": "string", "description": "Resumo da resposta dada."},
                "email": {"type": "string", "description": "E-mail do cliente, se ele informou."},
            },
            "required": ["mensagem", "resposta"],
        },
        "funcao": registrar_atendimento,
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
