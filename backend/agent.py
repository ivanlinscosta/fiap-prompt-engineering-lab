"""Orquestração do Quantum Knowledge Agent.

Fluxo de responder():

    1. rotear    -> router.rotear(mensagem) decide: pedido, politica, ambos, recusa ou outros
    2. consultar -> quantum_client traz os dados reais do pedido e do envio (API primeiro)
    3. buscar    -> kb.buscar(pergunta) traz os trechos das políticas com score
    4. gerar     -> monta o prompt de prompts/agente_v1.md e chama llm_client.gerar(prompt)
    5. validar   -> confere o JSON do LLM contra o ChatResponse e as fontes contra a busca

Regra de projeto: o prompt pede, o código garante. Rota, limiar, fontes e intent são decididos
aqui, não pelo modelo.
"""

import html
import json
import logging
from pathlib import Path

import httpx
from pydantic import ValidationError

import config
import kb
import llm_client
import quantum_client
import router
from schemas import ChatRequest, ChatResponse, Fonte

logger = logging.getLogger("quantum.agent")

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

# Resposta fixa para saudações e assuntos fora do escopo (intent "outros").
AJUDA = (
    "Posso ajudar com dúvidas sobre pedidos, entregas, trocas, devoluções e garantia da "
    "Quantum Commerce. Para consultar um pedido, informe o número no formato ORD-AAAA-NNNNN."
)

PEDIDO_NAO_ENCONTRADO = (
    "Não encontrei o pedido {numero}. Confira o número, no formato ORD-AAAA-NNNNN, e envie de novo."
)

API_INDISPONIVEL = (
    "Não consegui consultar o pedido {numero} agora. Vou encaminhar para um atendente humano."
)

FALHA_NA_RESPOSTA = "Não consegui montar uma resposta confiável. Um atendente humano vai assumir."

# Como a consulta à API aparece nas fontes da resposta (doc, secao = número do pedido, score 1.0).
FONTE_API = "api/pedidos"

# O dataset da Quantum é congelado nesta data: prazos são contados a partir dela, não de hoje.
DATA_DE_REFERENCIA = "2026-09-13"

# Modelo do prompt. É usado com .format(documentos=..., dados_pedido=..., pergunta=...).
PROMPT_PATH = Path(__file__).resolve().parent / "prompts" / "agente_v1.md"

REPARO = (
    "\n\nSua resposta anterior não era um JSON válido no formato pedido. "
    "Responda de novo, somente com o objeto JSON descrito em # FORMATO."
)


def como_xml(trechos: list[dict]) -> str:
    """Converte os trechos devolvidos por kb.buscar() em XML para o bloco <documentos> do prompt.

    Cada trecho vira uma linha no formato:

        <doc id="quantum_returns.md" secao="3.1" score="0.84">texto do trecho</doc>

    Score com 2 casas decimais. Lista vazia vira string vazia.
    """
    return "\n".join(
        f'<doc id="{t["doc"]}" secao="{t["secao"]}" score="{t["score"]:.2f}">'
        f'{html.escape(t["texto"], quote=False)}</doc>'
        for t in trechos
    )


def _consultar_pedido(numero: str) -> dict:
    """Dados do pedido e do envio, prontos para o bloco <dados_pedido>.

    Lança PedidoNaoEncontrado ou httpx.HTTPError; pedido sem envio não é erro.
    """
    pedido = quantum_client.consultar_pedido(numero)
    try:
        envio = quantum_client.consultar_envio(numero)
    except quantum_client.EnvioNaoEncontrado:
        envio = "sem envio registrado: o pedido ainda não foi despachado"
    return {"data_de_referencia": DATA_DE_REFERENCIA, "pedido": pedido, "envio": envio}


def _gerar_validado(prompt: str) -> ChatResponse | None:
    """Chama o LLM e valida o JSON. Um reparo; se falhar de novo, devolve None."""
    for tentativa, texto in enumerate((prompt, prompt + REPARO), start=1):
        saida = llm_client.gerar(texto)
        try:
            return ChatResponse.model_validate_json(saida)
        except ValidationError:
            logger.warning("JSON inválido do LLM (tentativa %d): %.200s", tentativa, saida)
    return None


def responder(req: ChatRequest) -> ChatResponse:
    """Recebe a mensagem do cliente e devolve a resposta no contrato ChatResponse.

    Qualquer exceção lançada aqui é capturada em main.py e vira needs_human = true.
    """
    # Etapa 1 · ROTEAR
    intent = router.rotear(req.message)
    if intent == "recusa":
        return ChatResponse(answer=RECUSA, needs_human=True, intent="recusa")
    if intent == "outros":
        return ChatResponse(answer=AJUDA, intent="outros")

    # Etapa 3 · CONSULTAR (API primeiro: dado do pedido nunca vem do modelo)
    dados_pedido = None
    numero = None
    if intent in ("pedido", "ambos"):
        numero = router.PEDIDO.search(req.message).group()
        try:
            dados_pedido = _consultar_pedido(numero)
        except quantum_client.PedidoNaoEncontrado:
            return ChatResponse(answer=PEDIDO_NAO_ENCONTRADO.format(numero=numero), intent=intent)
        except httpx.HTTPError:
            logger.warning("API da Quantum indisponível ao consultar %s", numero)
            return ChatResponse(
                answer=API_INDISPONIVEL.format(numero=numero), needs_human=True, intent=intent
            )

    # Etapa 2 · BUSCAR (só trechos acima do limiar contam como evidência)
    trechos = []
    if intent in ("politica", "ambos"):
        trechos = [t for t in kb.buscar(req.message, k=3) if t["score"] >= LIMIAR]
        if not trechos:
            return ChatResponse(answer=CONFIRMAR, needs_human=True, intent=intent)

    # Etapa 4 · GERAR
    prompt = PROMPT_PATH.read_text(encoding="utf-8").format(
        documentos=como_xml(trechos),
        dados_pedido=json.dumps(dados_pedido, ensure_ascii=False) if dados_pedido else "",
        pergunta=req.message,
    )

    # Etapa 5 · VALIDAR
    resp = _gerar_validado(prompt)
    if resp is None:
        return ChatResponse(answer=FALHA_NA_RESPOSTA, needs_human=True, intent=intent)

    # Fontes: só vale o que a busca entregou, com o score real do kb (nunca o do modelo).
    lidos = {(t["doc"], t["secao"]): t["score"] for t in trechos}
    fontes = [
        Fonte(doc=f.doc, secao=f.secao, score=round(lidos[(f.doc, f.secao)], 2))
        for f in resp.sources
        if (f.doc, f.secao) in lidos
    ]
    citou_o_que_nao_leu = any(
        (f.doc, f.secao) not in lidos and f.doc != FONTE_API for f in resp.sources
    )
    if dados_pedido:
        fontes.append(Fonte(doc=FONTE_API, secao=numero, score=1.0))

    # Política sem fonte válida não é resposta: é caso para humano.
    sem_evidencia = intent in ("politica", "ambos") and not any(f.doc != FONTE_API for f in fontes)

    return ChatResponse(
        answer=resp.answer,
        sources=fontes,
        needs_human=resp.needs_human or citou_o_que_nao_leu or sem_evidencia,
        intent=intent,  # a rota foi decidida pelo código
    )
