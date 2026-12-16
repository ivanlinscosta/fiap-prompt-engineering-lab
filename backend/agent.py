"""Busca e validação de evidências para as perguntas sobre políticas."""

from html import escape

import config
import kb_backend
import llm_client
import router
from schemas import ChatRequest, ChatResponse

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
    """Serializa a evidência com a versão e o status quando disponíveis."""
    linhas = []
    for t in trechos:
        atributos = {"id": t["doc"], "secao": t["secao"], "score": f'{t["score"]:.2f}'}
        atributos.update({k: t[k] for k in ("versao", "status") if k in t})
        attrs = " ".join(f'{k}="{escape(str(v))}"' for k, v in atributos.items())
        linhas.append(f'<doc {attrs}>{escape(t["texto"])}</doc>')
    return "\n".join(linhas)


def responder(req: ChatRequest) -> ChatResponse:
    intent = router.rotear(req.message)
    if intent == "recusa":
        return ChatResponse(answer=RECUSA, intent=intent)
    if intent in ("pedido", "ambos"):
        # A consulta de pedidos reais ainda não está implementada.
        return ChatResponse(answer="Um atendente vai verificar seu pedido.", intent=intent, needs_human=True)
    if intent == "outros":
        return ChatResponse(answer="Olá! Posso ajudar com as políticas da Quantum Commerce.", intent=intent)

    trechos = [t for t in kb_backend.buscar(req.message) if t["score"] >= LIMIAR]
    encaminhar = ChatResponse(answer=CONFIRMAR, intent=intent, needs_human=True)
    if not trechos:
        return encaminhar

    prompt = kb_backend.prompt_path().read_text(encoding="utf-8").format(
        documentos=como_xml(trechos), dados_pedido="{}", pergunta=escape(req.message)
    )
    resposta = ChatResponse.model_validate_json(llm_client.gerar(prompt))
    scores = {}
    for t in trechos:
        scores.setdefault((t["doc"], t["secao"]), t["score"])
    if not resposta.sources and not resposta.needs_human:
        return encaminhar
    for fonte in resposta.sources:
        chave = (fonte.doc, fonte.secao)
        if chave not in scores:
            return encaminhar
        fonte.score = scores[chave]
    resposta.intent = intent
    return resposta
