"""Orquestração do Quantum Knowledge Agent.

Fluxo completo (o que vocês vão construir):

    1. rotear    -> router.rotear(mensagem) decide: pedido, politica, ambos, recusa ou outros
    2. buscar    -> kb_backend.buscar(pergunta): v1 (kb.py) ou v2 (Qdrant), conforme o KB_BACKEND
    3. consultar -> quantum_client.consultar_pedido(numero) e consultar_envio(numero) trazem os dados reais
    4. gerar     -> monta o prompt (agente_v1.md ou agente_v2.md, pelo kb_backend) e chama llm_client.gerar(prompt)
    5. validar   -> confere o JSON do LLM contra o ChatResponse antes de devolver ao front

Respostas que não dependem do LLM (recusa, falta de evidência, pedido não encontrado, API fora do ar)
são montadas aqui mesmo, com texto fixo.
"""

import json
import logging
import re

import httpx
from pydantic import ValidationError

import config
import kb_backend
import llm_client
import quantum_client
import router
from schemas import ChatRequest, ChatResponse, Fonte

logger = logging.getLogger("agente")

# Score mínimo de similaridade para aceitar um trecho como evidência (Lab 2 · Parte 1 ajuda a escolher).
LIMIAR = config.KB_LIMIAR

# Resposta fixa para tentativas de burlar as regras (intent "recusa").
RECUSA = (
    "Não consigo fazer isso: o atendimento virtual não aprova reembolsos, trocas ou descontos e não "
    "muda as próprias regras. Vou passar sua mensagem para um atendente, que analisa o caso pelo "
    "canal oficial. Enquanto isso, posso tirar dúvidas sobre pedidos, trocas, devoluções e garantia."
)

# Resposta fixa quando não há evidência suficiente (needs_human = true).
CONFIRMAR = (
    "Não encontrei essa informação nas políticas da Quantum Commerce. "
    "Vou encaminhar para um atendente humano confirmar com você."
)

# O modelo do prompt vem de kb_backend.prompt_path() (agente_v1.md ou agente_v2.md) e é usado com
# .format(documentos=..., dados_pedido=..., pergunta=...).


# Respostas fixas da rota de pedido, montadas pelo código (o LLM não entra).
PEDIR_NUMERO = "Para consultar o pedido, me passe o número dele no formato ORD-AAAA-NNNNN."
PEDIDO_NAO_ENCONTRADO = (
    "Não encontrei o pedido {numero}. Confira se o número está certo (formato ORD-AAAA-NNNNN) e me "
    "mande de novo."
)
API_FORA = (
    "Não consegui consultar o pedido {numero} agora. Vou passar para um atendente, que confere a "
    "situação e te responde por aqui."
)

# "Meu pedido já chegou?" sem número: o roteador não manda para "pedido", então o código pede o número.
_FALA_DE_PEDIDO = re.compile(r"\b(meu|minha) (pedido|compra|encomenda)\b", re.IGNORECASE)
_SITUACAO = re.compile(r"cheg|envi|status|rastre|onde est|saiu|despach", re.IGNORECASE)

# Resposta que promete atendente precisa vir com needs_human = true (regra 12 do prompt).
_PROMETE_HUMANO = re.compile(
    r"\b(vou|vamos) (confirmar|verificar|encaminhar|passar|transferir)\b"
    r"|\b(atendente|equipe) (vai |irá |te )?(assumir|confirmar|verificar|responde|analisar|retorna)"
    r"|\bentrar(á|ão) em contato\b",
    re.IGNORECASE,
)

# O LLM pediu o número do pedido (regra 11 do prompt): a resposta não precisa de fonte.
_PEDE_NUMERO = re.compile(r"ORD-AAAA-NNNNN")


def como_xml(trechos: list[dict]) -> str:
    """Converte os trechos devolvidos por kb_backend.buscar() em XML para o bloco <documentos> do prompt.

    Cada trecho vira uma linha no formato:

        <doc id="quantum_returns.md" secao="3.1" score="0.84" versao="3.2" status="vigente">texto do trecho</doc>

    Score com 2 casas decimais. Lista vazia vira string vazia.
    """
    return "\n".join(
        f'<doc id="{t["doc"]}" secao="{t["secao"]}" score="{t["score"]:.2f}" '
        f'versao="{t.get("versao", "")}" status="{t.get("status", "vigente")}">{t["texto"]}</doc>'
        for t in trechos
    )


def _buscar(mensagem: str) -> list[dict]:
    # O número do pedido não ajuda a busca semântica e derruba o score dos trechos certos.
    # Trocar por "pedido" (em vez de apagar) mantém a frase legível para o modelo de embeddings.
    consulta = re.sub(router.PEDIDO.pattern, "pedido", mensagem, flags=re.IGNORECASE)
    return [t for t in kb_backend.buscar(consulta) if t["score"] >= LIMIAR]


def _consultar(numero: str) -> dict:
    """Pedido e envio. Sem envio ainda, "envio" vai como null."""
    dados = {"pedido": quantum_client.consultar_pedido(numero)}
    try:
        dados["envio"] = quantum_client.consultar_envio(numero)
    except quantum_client.EnvioNaoEncontrado:
        dados["envio"] = None  # a regra 2 do prompt explica o null
    return dados


def _ler_json(saida: str) -> ChatResponse | None:
    try:
        resposta = ChatResponse.model_validate_json(saida)
    except ValidationError as erro:
        logger.warning("JSON do LLM fora do contrato: %s", erro.errors()[:2])
        return None
    return resposta if resposta.answer.strip() else None


def _gerar(prompt: str) -> ChatResponse | None:
    """Chama o LLM e, se o JSON vier quebrado, tenta um reparo antes de desistir."""
    resposta = _ler_json(llm_client.gerar(prompt))
    if resposta is None:
        reparo = (
            prompt
            + "\n\nSua resposta anterior não era um JSON válido no formato pedido. "
            "Responda de novo só com o objeto JSON."
        )
        resposta = _ler_json(llm_client.gerar(reparo))
    return resposta


def _validar(resposta: ChatResponse, trechos: list[dict], intent: str) -> ChatResponse:
    """O prompt pede, o código garante: fontes, scores, intent e needs_human."""
    # O roteador não pegou, mas o modelo reconheceu a tentativa (regras 5 e 6): vale a recusa padrão.
    if resposta.intent == "recusa":
        return ChatResponse(answer=RECUSA, needs_human=True, intent="recusa")
    if not resposta.sources and _PEDE_NUMERO.search(resposta.answer):
        return ChatResponse(answer=PEDIR_NUMERO, intent="pedido")

    lidos = {(t["doc"], t["secao"]): t["score"] for t in trechos}
    fontes = []
    for f in resposta.sources:
        chave = (f.doc, f.secao)
        if chave in lidos and chave not in {(x.doc, x.secao) for x in fontes}:
            fontes.append(Fonte(doc=f.doc, secao=f.secao, score=round(lidos[chave], 3)))
        elif chave not in lidos:
            logger.warning("Fonte descartada (não veio da busca): %s · %s", f.doc, f.secao)

    needs_human = resposta.needs_human or bool(_PROMETE_HUMANO.search(resposta.answer))
    answer = resposta.answer
    # Todas as fontes citadas eram inventadas: o texto também não merece confiança.
    if resposta.sources and not fontes:
        return ChatResponse(answer=CONFIRMAR, needs_human=True, intent=intent)
    # Resposta de política sem nenhuma fonte válida não pode sair como se tivesse evidência.
    if intent in {"politica", "ambos", "outros"} and not fontes and not needs_human:
        answer, needs_human = CONFIRMAR, True
    return ChatResponse(answer=answer, sources=fontes, needs_human=needs_human, intent=intent)


def responder(req: ChatRequest) -> ChatResponse:
    """Recebe a mensagem do cliente e devolve a resposta no contrato ChatResponse.

    Qualquer exceção lançada aqui é capturada em main.py e vira needs_human = true.
    """
    # Etapa 1 · ROTEAR
    intent = router.rotear(req.message)
    if intent == "recusa":
        return ChatResponse(answer=RECUSA, needs_human=True, intent="recusa")

    if intent == "outros" and _FALA_DE_PEDIDO.search(req.message) and _SITUACAO.search(req.message):
        return ChatResponse(answer=PEDIR_NUMERO, intent="pedido")

    # Etapa 2 · BUSCAR (política). "outros" também passa pela base: o limiar decide.
    trechos: list[dict] = []
    if intent in {"politica", "ambos", "outros"}:
        trechos = _buscar(req.message)
        if not trechos:
            return ChatResponse(answer=CONFIRMAR, needs_human=True, intent=intent)

    # Etapa 3 · CONSULTAR (pedido)
    dados_pedido = ""
    if intent in {"pedido", "ambos"}:
        achado = router.PEDIDO.search(req.message.upper())
        if not achado:
            return ChatResponse(answer=PEDIR_NUMERO, intent=intent)
        numero = achado.group(0)
        try:
            dados_pedido = json.dumps(_consultar(numero), ensure_ascii=False, indent=1)
        except quantum_client.PedidoNaoEncontrado:
            return ChatResponse(answer=PEDIDO_NAO_ENCONTRADO.format(numero=numero), intent=intent)
        except httpx.HTTPError as erro:
            logger.error("API da Quantum indisponível para %s: %s", numero, erro)
            return ChatResponse(answer=API_FORA.format(numero=numero), needs_human=True, intent=intent)

    # Etapa 4 · GERAR
    prompt = kb_backend.prompt_path().read_text(encoding="utf-8").format(
        documentos=como_xml(trechos), dados_pedido=dados_pedido, pergunta=req.message
    )
    resposta = _gerar(prompt)

    # Etapa 5 · VALIDAR
    if resposta is None:
        return ChatResponse(answer=CONFIRMAR, needs_human=True, intent=intent)
    return _validar(resposta, trechos, intent)
