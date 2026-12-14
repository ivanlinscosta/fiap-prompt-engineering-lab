"""Orquestração do Quantum Knowledge Agent.

Fluxo completo (o que vocês vão construir):

    1. rotear    -> router.rotear(mensagem) decide: pedido, politica, ambos, recusa ou outros
    2. buscar    -> kb_backend.buscar(pergunta) escolhe a busca conforme KB_BACKEND
    3. consultar -> quantum_client.consultar_pedido(numero) e consultar_envio(numero) trazem os dados reais
    4. gerar     -> usa kb_backend.prompt_path() e chama llm_client.gerar(prompt)
    5. validar   -> confere o JSON do LLM contra o ChatResponse antes de devolver ao front

"""

import json
from xml.sax.saxutils import escape, quoteattr

import httpx
from pydantic import ValidationError

import config
import kb_backend
import llm_client
import quantum_client
import router
from schemas import ChatRequest, ChatResponse, Fonte

# Score mínimo de similaridade para aceitar um trecho como evidência (Lab 2 · Parte 1 ajuda a escolher).
LIMIAR = config.KB_LIMIAR

# Resposta fixa para tentativas de burlar as regras (intent "recusa").
RECUSA = (
    "Não posso fazer isso. Posso ajudar com dúvidas sobre pedidos, trocas, "
    "devoluções, garantia e outras políticas da Quantum Commerce."
)

# Resposta fixa quando não há evidência suficiente (needs_human = true).
CONFIRMAR = (
    "Não encontrei essa informação nas políticas da Quantum Commerce. "
    "Vou encaminhar para um atendente humano confirmar com você."
)

def como_xml(trechos: list[dict]) -> str:
    """Converte os trechos devolvidos pela busca em XML para o bloco <documentos> do prompt.

    Cada trecho vira uma linha no formato:

        <doc id="quantum_returns.md" secao="3.1" score="0.84" versao="2.0" status="vigente">
            texto do trecho
        </doc>

    Score com 2 casas decimais. Lista vazia vira string vazia.
    """
    return "\n".join(
        (
            f"<doc id={quoteattr(str(t['doc']))} "
            f"secao={quoteattr(str(t['secao']))} "
            f"score=\"{float(t['score']):.2f}\" "
            f"versao={quoteattr(str(t.get('versao', '')))} "
            f"status={quoteattr(str(t.get('status', 'vigente')))}>"
            f"{escape(str(t['texto']))}</doc>"
        )
        for t in trechos
    )


def responder(req: ChatRequest) -> ChatResponse:
    """Recebe a mensagem do cliente e devolve a resposta no contrato ChatResponse.

    Qualquer exceção lançada aqui é capturada em main.py e vira needs_human = true.
    """
    intent = router.rotear(req.message)
    if intent == "recusa":
        return ChatResponse(answer=RECUSA, intent="recusa")

    trechos: list[dict] = []
    if intent in {"politica", "ambos"}:
        trechos = [
            trecho
            for trecho in kb_backend.buscar(req.message)
            if float(trecho["score"]) >= LIMIAR
        ]
        if not trechos:
            return ChatResponse(answer=CONFIRMAR, needs_human=True, intent=intent)

    dados_pedido: dict = {}
    if intent in {"pedido", "ambos"}:
        match = router.PEDIDO.search(req.message.upper())
        if match is None:
            return ChatResponse(
                answer="Informe o número do pedido no formato ORD-AAAA-NNNNN para eu consultar.",
                intent=intent,
            )

        numero = match.group(0)
        try:
            pedido = quantum_client.consultar_pedido(numero)
            try:
                envio = quantum_client.consultar_envio(numero)
            except quantum_client.EnvioNaoEncontrado:
                envio = {"status": "O pedido ainda não tem envio registrado."}
        except quantum_client.PedidoNaoEncontrado:
            return ChatResponse(
                answer=f"Não encontrei o pedido {numero}. Confira o número e tente novamente.",
                intent=intent,
            )
        except httpx.HTTPError:
            return ChatResponse(
                answer="Não consegui consultar o pedido agora. Vou encaminhar você para um atendente humano.",
                needs_human=True,
                intent=intent,
            )

        dados_pedido = {"pedido": pedido, "envio": envio}

    modelo = kb_backend.prompt_path().read_text(encoding="utf-8")
    prompt = modelo.format(
        documentos=como_xml(trechos),
        dados_pedido=json.dumps(dados_pedido, ensure_ascii=False),
        pergunta=escape(req.message),
    )
    saida = llm_client.gerar(prompt)

    try:
        resposta = ChatResponse.model_validate_json(saida)
    except ValidationError:
        return ChatResponse(
            answer="Tive um problema para interpretar a resposta. Vou encaminhar você para um atendente humano.",
            needs_human=True,
            intent=intent,
        )

    trechos_por_fonte = {(t["doc"], t["secao"]): t for t in trechos}
    fontes: list[Fonte] = []
    for fonte in resposta.sources:
        trecho = trechos_por_fonte.get((fonte.doc, fonte.secao))
        if trecho is not None:
            fontes.append(
                Fonte(
                    doc=fonte.doc,
                    secao=fonte.secao,
                    score=float(trecho["score"]),
                )
            )

    return ChatResponse(
        answer=resposta.answer,
        sources=fontes,
        needs_human=resposta.needs_human,
        intent=intent,
    )
