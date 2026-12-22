"""Orquestração do Quantum Knowledge Agent.

Fluxo completo (o que vocês vão construir):

    1. rotear    -> router.rotear(mensagem) decide: pedido, politica, ambos, recusa ou outros
    2. buscar    -> kb.buscar(pergunta) traz os trechos das políticas com score
    3. consultar -> quantum_client.consultar_pedido(numero) e consultar_envio(numero) trazem os dados reais
    4. gerar     -> monta o prompt de prompts/agente_v1.md e chama llm_client.gerar(prompt)
    5. validar   -> confere o JSON do LLM contra o ChatResponse antes de devolver ao front

No estado inicial, responder() só devolve "Backend no ar." para provar a integração com o front.
"""

from pathlib import Path
import json

import config
import httpx

import kb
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

# Modelo do prompt. É usado com .format(documentos=..., dados_pedido=..., pergunta=...).
PROMPT_PATH = Path(__file__).resolve().parent / "prompts" / "agente_v1.md"


def como_xml(trechos: list[dict]) -> str:
    """Converte os trechos em tags XML para o bloco <documentos>.

    Cada trecho vira uma linha no formato:

        <doc id="quantum_returns.md" secao="3.1" score="0.84">texto do trecho</doc>

    Score com 2 casas decimais. Lista vazia vira string vazia.
    """
    return "\n".join(
        f'<doc id="{item["doc"]}" secao="{item["secao"]}" '
        f'versao="{item.get("versao", "")}" status="{item.get("status", "vigente")}" '
        f'score="{item["score"]:.2f}">{item["texto"]}</doc>'
        for item in trechos
    )


def responder(req: ChatRequest) -> ChatResponse:
    """Executa o fluxo completo do agente e valida o contrato."""
    # Alterado GRUPO 3 — Antes: responder sempre devolvia ChatResponse(answer="Backend no ar.").
    # Foi alterado: passou a obter intent, buscar evidências e consultar dados conforme a intenção.
    # Como ficou: cada intenção segue um ramo próprio e respostas são validadas pelo schema.
    intent = router.rotear(req.message)

    if intent == "recusa":
        return ChatResponse(answer=RECUSA, needs_human=False, intent="recusa")

    if intent == "outros":
        return ChatResponse(
            answer="Posso ajudar com dúvidas sobre políticas da Quantum Commerce, como trocas, devoluções, garantia e entregas.",
            needs_human=False,
            intent="outros",
        )

    trechos: list[dict] = []
    pedido_dados: dict = {}

    if intent in {"politica", "ambos"}:
        # Alterado GRUPO 3 — Antes: o limiar impedia trechos válidos de avaria e garantia.
        # Foi alterado: os scores filtrados passaram a respeitar o limiar atual do FIAP.
        # Como ficou: "fone veio quebrado" encontra quantum_damage.md 2.1 acima do limiar.
        try:
            encontrados = kb_backend.buscar(req.message)
            trechos = [item for item in encontrados if item["score"] >= LIMIAR]
        except Exception:
            trechos = []

        if not trechos:
            return ChatResponse(answer=CONFIRMAR, needs_human=True, intent=intent)

    if intent in {"pedido", "ambos"}:
        correspondencia = router.PEDIDO.search(req.message)
        if not correspondencia:
            return ChatResponse(
                answer="Não encontrei o número do pedido na sua mensagem. Informe o número no formato ORD-AAAA-NNNNN para que possamos verificar.",
                needs_human=True,
                intent=intent,
            )

        numero = correspondencia.group(0)
        try:
            pedido = quantum_client.consultar_pedido(numero)
            envio = quantum_client.consultar_envio(numero)
            pedido_dados = {"pedido": pedido, "envio": envio}
        except (LookupError, httpx.HTTPError) as erro:
            return ChatResponse(
                answer=f"Não consegui confirmar o pedido {numero}. Um atendente humano pode verificar a situação com você.",
                needs_human=True,
                intent=intent,
            )

    prompt = kb_backend.prompt_path().read_text(encoding="utf-8").format(
        documentos=como_xml(trechos),
        dados_pedido=json.dumps(pedido_dados, ensure_ascii=False),
        pergunta=req.message,
    )

    saida = llm_client.gerar(prompt)
    resposta = ChatResponse.model_validate_json(saida)

    fontes_busca = {(item["doc"], item["secao"]): item["score"] for item in trechos}
    fontes_validadas = []
    for fonte in resposta.sources:
        score_real = fontes_busca.get((fonte.doc, fonte.secao))
        if score_real is not None:
            fontes_validadas.append(Fonte(doc=fonte.doc, secao=fonte.secao, score=score_real))

    resposta.sources = fontes_validadas
    return resposta
