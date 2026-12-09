"""Orquestração do Quantum Knowledge Agent.

Fluxo completo (o que vocês vão construir):

    1. rotear    -> router.rotear(mensagem) decide: pedido, politica, ambos, recusa ou outros
    2. buscar    -> kb.buscar(pergunta) traz os trechos das políticas com score
    3. consultar -> quantum_client.consultar_pedido(numero) e consultar_envio(numero) trazem os dados reais
    4. gerar     -> monta o prompt de prompts/agente_v1.md e chama llm_client.gerar(prompt)
    5. validar   -> confere o JSON do LLM contra o ChatResponse antes de devolver ao front

Qualquer exceção não tratada aqui é capturada em main.py e vira needs_human = true.
"""

import json
import logging
from pathlib import Path

import httpx
from pydantic import ValidationError

import config
import kb_backend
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

# Modelo do prompt. É usado com .format(documentos=..., dados_pedido=..., pergunta=...).
PROMPT_PATH = Path(__file__).resolve().parent / "prompts" / "agente_v1.md"


def como_xml(trechos: list[dict]) -> str:
    """Converte os trechos devolvidos por kb.buscar() em XML para o bloco <documentos> do prompt.

    Cada trecho vira uma linha no formato:

        <doc id="quantum_returns.md" secao="3.1" score="0.84">texto do trecho</doc>

    Score com 2 casas decimais. Lista vazia vira string vazia.
    """
    def attrs(t: dict) -> str:
        # versao e status só existem nos trechos do v2 (Qdrant); no v1 a tag fica como antes.
        extra = "".join(f' {c}="{t[c]}"' for c in ("versao", "status") if c in t)
        return f'id="{t["doc"]}" secao="{t["secao"]}"{extra} score="{t["score"]:.2f}"'

    return "\n".join(f"<doc {attrs(t)}>{t['texto']}</doc>" for t in trechos)


def _buscar(pergunta: str) -> list[dict]:
    """Etapa 2 · BUSCAR: top-3 da base, só os trechos com score >= LIMIAR."""
    # O número do pedido não ajuda a busca semântica; tira antes de gerar o embedding.
    consulta = router.PEDIDO.sub("", pergunta).strip() or pergunta
    return [t for t in kb_backend.buscar(consulta) if t["score"] >= LIMIAR]


def _consultar(numero: str) -> dict:
    """Etapa 3 · CONSULTAR: pedido + envio na API da Quantum.

    Lança PedidoNaoEncontrado ou httpx.HTTPError. Pedido sem envio não é erro: vira envio = None.
    """
    pedido = quantum_client.consultar_pedido(numero)
    try:
        envio = quantum_client.consultar_envio(numero)
    except quantum_client.EnvioNaoEncontrado:
        envio = None
    return {
        "pedido": pedido,
        "envio": envio if envio is not None else "Pedido ainda não enviado: não há envio registrado.",
    }


def _validar(saida: str, trechos: list[dict], rota: str) -> ChatResponse:
    """Etapa 5 · VALIDAR: contrato + fontes conferidas contra a busca, com o score real do kb."""
    try:
        resposta = ChatResponse.model_validate_json(saida)
    except ValidationError:
        logger.warning("JSON do LLM fora do contrato: %r", saida[:500])
        return ChatResponse(answer=CONFIRMAR, needs_human=True, intent=rota)

    reais = {(t["doc"], t["secao"]): t["score"] for t in trechos}
    fontes: list[Fonte] = []
    vistas: set[tuple[str, str]] = set()
    for f in resposta.sources:
        chave = (f.doc, f.secao)
        if chave in reais and chave not in vistas:
            vistas.add(chave)
            fontes.append(Fonte(doc=f.doc, secao=f.secao, score=round(reais[chave], 4)))
        elif chave not in reais:
            logger.warning("Fonte descartada (não veio da busca): %s · %s", f.doc, f.secao)

    needs_human = resposta.needs_human
    # Resposta de política sem nenhuma fonte válida não tem evidência: vai para humano.
    if rota == "politica" and not fontes:
        needs_human = True

    # A intenção vem do roteador (determinístico); só aceitamos o LLM quando ele detecta "recusa".
    intent = "recusa" if resposta.intent == "recusa" else rota
    return ChatResponse(answer=resposta.answer, sources=fontes, needs_human=needs_human, intent=intent)


def responder(req: ChatRequest) -> ChatResponse:
    """Recebe a mensagem do cliente e devolve a resposta no contrato ChatResponse.

    Qualquer exceção lançada aqui é capturada em main.py e vira needs_human = true.
    """
    # Etapa 1 · ROTEAR
    rota = router.rotear(req.message)
    logger.info("rota=%s session_id=%s", rota, req.session_id)
    if rota == "recusa":
        return ChatResponse(answer=RECUSA, intent="recusa")

    # Etapa 2 · BUSCAR
    trechos: list[dict] = []
    if rota in ("politica", "ambos"):
        trechos = _buscar(req.message)
        if not trechos and rota == "politica":
            return ChatResponse(answer=CONFIRMAR, needs_human=True, intent=rota)

    # Etapa 3 · CONSULTAR
    dados_pedido = ""
    if rota in ("pedido", "ambos"):
        numero = router.PEDIDO.search(req.message.upper()).group(0)
        try:
            dados_pedido = json.dumps(_consultar(numero), ensure_ascii=False)
        except quantum_client.PedidoNaoEncontrado:
            return ChatResponse(
                answer=f"Não encontrei o pedido {numero}. Confira o número, por favor: "
                "ele segue o formato ORD-AAAA-NNNNN, como no e-mail de confirmação da compra.",
                intent=rota,
            )
        except httpx.HTTPError:
            logger.exception("Falha na API da Quantum ao consultar %s", numero)
            return ChatResponse(
                answer="Não consegui consultar o seu pedido agora. "
                "Um atendente humano vai verificar e retornar para você.",
                needs_human=True,
                intent=rota,
            )
    elif rota == "outros" and "pedido" in router._normalizar(req.message):
        # Fala de pedido, mas sem número: pede o número em vez de chutar.
        return ChatResponse(
            answer="Para consultar o seu pedido, me informe o número no formato ORD-AAAA-NNNNN "
            "(ele está no e-mail de confirmação da compra).",
            intent="pedido",
        )

    # Etapa 4 · GERAR
    prompt = kb_backend.prompt_path().read_text(encoding="utf-8").format(
        documentos=como_xml(trechos),
        dados_pedido=dados_pedido,
        pergunta=req.message,
    )
    saida = llm_client.gerar(prompt)

    # Etapa 5 · VALIDAR
    return _validar(saida, trechos, rota)
