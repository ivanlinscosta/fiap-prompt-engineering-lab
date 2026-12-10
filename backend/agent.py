"""Orquestração do Quantum Knowledge Agent.

Fluxo completo (o que vocês vão construir):

    1. rotear    -> router.rotear(mensagem) decide: pedido, politica, ambos, recusa ou outros
    2. buscar    -> kb_backend.buscar(pergunta) traz os trechos das políticas com score
    3. consultar -> quantum_client.consultar_pedido(numero) e consultar_envio(numero) trazem os dados reais
    4. gerar     -> monta o prompt selecionado por kb_backend e chama llm_client.gerar(prompt)
    5. validar   -> confere o JSON do LLM contra o ChatResponse antes de devolver ao front

"""

import json
from html import escape

import httpx

import config
import kb_backend
import llm_client
import quantum_client
import router
from schemas import ChatRequest, ChatResponse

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
    """Converte os trechos devolvidos por kb_backend.buscar() em XML para o bloco <documentos>.

    Cada trecho vira uma linha no formato:

        <doc id="quantum_returns.md" secao="3.1" versao="2.0" status="vigente" score="0.84">
          texto do trecho
        </doc>

    Score com 2 casas decimais. Lista vazia vira string vazia.
    """
    return "\n".join(
        '<doc id="{doc}" secao="{secao}" versao="{versao}" status="{status}" score="{score:.2f}">{texto}</doc>'.format(
            doc=escape(str(trecho["doc"]), quote=True),
            secao=escape(str(trecho["secao"]), quote=True),
            versao=escape(str(trecho.get("versao", "")), quote=True),
            status=escape(str(trecho.get("status", "")), quote=True),
            score=float(trecho["score"]),
            texto=escape(str(trecho["texto"])),
        )
        for trecho in trechos
    )


def responder(req: ChatRequest) -> ChatResponse:
    """Recebe a mensagem do cliente e devolve a resposta no contrato ChatResponse.

    Qualquer exceção lançada aqui é capturada em main.py e vira needs_human = true.
    """
    intent = router.rotear(req.message)
    if intent == "recusa":
        return ChatResponse(answer=RECUSA, intent="recusa")
    if intent == "outros":
        return ChatResponse(answer=CONFIRMAR, needs_human=True, intent=intent)

    trechos = []
    if intent in {"politica", "ambos"}:
        trechos = [
            trecho
            for trecho in kb_backend.buscar(req.message)
            if trecho["score"] >= LIMIAR
        ]
        if not trechos:
            return ChatResponse(answer=CONFIRMAR, needs_human=True, intent=intent)

    pedido = None
    envio = None
    if intent in {"pedido", "ambos"}:
        match = router.PEDIDO.search(req.message)
        if match is None:
            return ChatResponse(
                answer="Para consultar seu pedido, informe o número no formato ORD-AAAA-NNNNN.",
                intent=intent,
            )

        numero = match.group(0)
        try:
            pedido = quantum_client.consultar_pedido(numero)
            if _pergunta_sobre_entrega(req.message):
                envio = quantum_client.consultar_envio(numero)
        except quantum_client.PedidoNaoEncontrado:
            return ChatResponse(
                answer=f"Não encontrei o pedido {numero}. Confira o número e tente novamente.",
                needs_human=intent == "ambos",
                intent=intent,
            )
        except quantum_client.EnvioNaoEncontrado:
            status = pedido.get("status")
            if status and intent == "pedido":
                answer = f"O pedido {numero} está com status '{status}' e ainda não foi enviado."
                return ChatResponse(answer=answer, intent=intent)
            return ChatResponse(answer=CONFIRMAR, needs_human=True, intent=intent)
        except httpx.HTTPError:
            return ChatResponse(
                answer=(
                    f"Não foi possível consultar o pedido {numero} agora. "
                    "Não consigo confirmar o status; um atendente humano vai ajudar."
                ),
                needs_human=True,
                intent=intent,
            )

    dados_pedido = json.dumps({"pedido": pedido, "envio": envio}, ensure_ascii=False)
    prompt = kb_backend.prompt_path().read_text(encoding="utf-8").format(
        documentos=como_xml(trechos),
        dados_pedido=dados_pedido,
        pergunta=req.message,
    )
    resposta = ChatResponse.model_validate_json(llm_client.gerar(prompt))
    fontes_validas = {(trecho["doc"], trecho["secao"]): trecho["score"] for trecho in trechos}
    fontes = []
    for fonte in resposta.sources:
        score = fontes_validas.get((fonte.doc, fonte.secao))
        if score is None:
            return ChatResponse(answer=CONFIRMAR, needs_human=True, intent=intent)
        fontes.append(fonte.model_copy(update={"score": score}))

    if trechos and not fontes:
        return ChatResponse(answer=CONFIRMAR, needs_human=True, intent=intent)
    return resposta.model_copy(update={"intent": intent, "sources": fontes})


def _pergunta_sobre_entrega(mensagem: str) -> bool:
    texto = router._normalizar(mensagem)
    termos = ("entrega", "envio", "rastreio", "rastrear", "transportadora", "status", "chegou")
    return any(termo in texto for termo in termos)
