"""Orquestração do Quantum Knowledge Agent.

Fluxo completo (o que vocês vão construir):

    1. rotear    -> router.rotear(mensagem) decide: pedido, politica, ambos, recusa ou outros
    2. buscar    -> kb_backend.buscar(pergunta) traz os trechos das políticas com score
    3. consultar -> quantum_client.consultar_pedido(numero) e consultar_envio(numero) trazem os dados reais
    4. gerar     -> monta o prompt de kb_backend.prompt_path() e chama llm_client.gerar(prompt)
    5. validar   -> confere o JSON do LLM contra o ChatResponse antes de devolver ao front

"""

import json

import httpx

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

# Modelo do prompt: kb_backend.prompt_path() devolve o v1 ou o v2 conforme o KB_BACKEND.
# É usado com .format(documentos=..., dados_pedido=..., pergunta=...).


def como_xml(trechos: list[dict]) -> str:
    """Converte os trechos devolvidos por kb.buscar() em XML para o bloco <documentos> do prompt.

    Cada trecho vira uma linha no formato:

        <doc id="quantum_returns.md" secao="3.1" versao="2.0" status="vigente" score="0.84">texto do trecho</doc>

    Score com 2 casas decimais. Lista vazia vira string vazia.
    """
    return "\n".join(
        f'<doc id="{t["doc"]}" secao="{t["secao"]}" versao="{t.get("versao", "")}" '
        f'status="{t.get("status", "")}" score="{t["score"]:.2f}">{t["texto"]}</doc>'
        for t in trechos
    )


def _limpar_json(saida: str) -> str:
    """Remove as cercas ```json que alguns modelos colocam em volta da resposta."""
    saida = saida.strip()
    if saida.startswith("```"):
        saida = saida.strip("`").strip()
        if saida.lower().startswith("json"):
            saida = saida[4:]
    return saida.strip()


def _dados_do_pedido(numero: str) -> dict:
    """Consulta pedido e envio. Pedido inexistente e falha de rede sobem como exceção."""
    pedido = quantum_client.consultar_pedido(numero)
    try:
        envio = quantum_client.consultar_envio(numero)
    except quantum_client.EnvioNaoEncontrado:
        envio = None  # o pedido existe, só não tem envio ainda
    return {"pedido": pedido, "envio": envio}


def responder(req: ChatRequest) -> ChatResponse:
    """Recebe a mensagem do cliente e devolve a resposta no contrato ChatResponse.

    Qualquer exceção lançada aqui é capturada em main.py e vira needs_human = true.
    """
    # Etapa 1 · ROTEAR
    intent = router.rotear(req.message)
    if intent == "recusa":
        return ChatResponse(answer=RECUSA, intent="recusa")
    if intent == "outros":
        return ChatResponse(
            answer="Olá! Posso ajudar com dúvidas sobre pedidos, trocas, devoluções, garantia e outras "
            "políticas da Quantum Commerce. Como posso ajudar?",
            intent="outros",
        )

    # Etapa 2 · BUSCAR (v1 em memória ou v2 no Qdrant, conforme o KB_BACKEND)
    trechos: list[dict] = []
    if intent in ("politica", "ambos"):
        trechos = [t for t in kb_backend.buscar(req.message) if t["score"] >= LIMIAR]
        if not trechos:
            return ChatResponse(answer=CONFIRMAR, needs_human=True, intent=intent)

    # Etapa 3 · CONSULTAR (rota de pedido)
    dados_pedido: dict = {}
    if intent in ("pedido", "ambos"):
        achado = router.PEDIDO.search(req.message)
        try:
            dados_pedido = _dados_do_pedido(achado.group(0))
        except LookupError:
            return ChatResponse(
                answer="Não encontrei esse pedido. Confira o número (formato ORD-AAAA-NNNNN) e tente de novo.",
                intent=intent,
            )
        except httpx.HTTPError:
            return ChatResponse(
                answer="Não consegui consultar o pedido agora. Vou encaminhar para um atendente humano.",
                needs_human=True,
                intent=intent,
            )

    # Etapa 4 · GERAR
    prompt = kb_backend.prompt_path().read_text(encoding="utf-8").format(
        documentos=como_xml(trechos),
        dados_pedido=json.dumps(dados_pedido, ensure_ascii=False),
        pergunta=req.message,
    )
    saida = llm_client.gerar(prompt)

    # Etapa 5 · VALIDAR
    resposta = ChatResponse.model_validate_json(_limpar_json(saida))
    reais = {(t["doc"], t["secao"]): t["score"] for t in trechos}
    resposta.sources = [
        Fonte(doc=f.doc, secao=f.secao, score=reais[(f.doc, f.secao)])  # score real do kb, nunca o do LLM
        for f in resposta.sources
        if (f.doc, f.secao) in reais  # descarta fonte inventada
    ]
    resposta.intent = intent
    return resposta
