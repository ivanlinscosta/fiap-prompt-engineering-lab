"""Orquestração do Quantum Knowledge Agent.

Fluxo completo:

    1. rotear    -> router.rotear(mensagem) decide: pedido, politica, ambos, recusa ou outros
    2. buscar    -> kb_backend.buscar(pergunta) traz os trechos das políticas com score: v1 em memória
                    (kb.py) ou v2 no Qdrant só com trechos vigentes, conforme o KB_BACKEND do .env
    3. consultar -> quantum_client.consultar_pedido(numero) e consultar_envio(numero) trazem os dados reais;
                    em pergunta de produto, quantum_client.buscar_produto(termo) traz o catálogo
    4. gerar     -> monta o prompt de kb_backend.prompt_path() (agente_v1.md ou agente_v2.md) e chama
                    llm_client.gerar(prompt)
    5. validar   -> confere o JSON do LLM contra o ChatResponse antes de devolver ao front

Em todas as rotas, o intent devolvido é o do roteador e as fontes só podem ser trechos que vieram da busca.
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

# Resposta fixa para saudações e assuntos fora do escopo (intent "outros").
AJUDA = (
    "Olá! Sou o assistente virtual da Quantum Commerce. Posso ajudar com pedidos, entregas, "
    "trocas, devoluções, garantia e outras políticas da loja. Como posso ajudar?"
)

# Resposta fixa quando o LLM devolve algo fora do contrato (needs_human = true).
FALHA_LLM = "Não consegui montar uma resposta confiável. Vou encaminhar para um atendente humano."

# Resposta fixa quando a API da Quantum está fora do ar (needs_human = true).
FALHA_API = (
    "Não consegui consultar o seu pedido agora. "
    "Vou encaminhar para um atendente humano verificar com você."
)

FALHA_API_PRODUTOS = (
    "Não consegui consultar o catálogo agora. Vou encaminhar para um atendente humano verificar com você."
)

PEDIR_NUMERO = "Para consultar o seu pedido, me informe o número no formato ORD-AAAA-NNNNN."

# Prompt do v1. O agente usa kb_backend.prompt_path(), que troca para o agente_v2.md com KB_BACKEND=qdrant.
# É usado com .format(documentos=..., dados_pedido=..., pergunta=...).
PROMPT_PATH = Path(__file__).resolve().parent / "prompts" / "agente_v1.md"


def como_xml(trechos: list[dict]) -> str:
    """Converte os trechos devolvidos pela busca em XML para o bloco <documentos> do prompt.

    Cada trecho vira uma linha no formato:

        <doc id="quantum_returns.md" secao="3.1" score="0.84" versao="3.2" status="vigente">texto do trecho</doc>

    Score com 2 casas decimais. O v1 não tem status no trecho: conta como vigente. Lista vazia vira string vazia.
    No parent_child, o filho achou a seção, mas quem vai ao prompt é o pai (texto_pai), uma vez só, com o
    score do filho mais bem colocado.
    """
    linhas, pais = [], set()
    for t in trechos:
        texto = t.get("texto_pai") or t["texto"]
        if "texto_pai" in t:
            if texto in pais:
                continue
            pais.add(texto)
        linhas.append(
            f'<doc id="{t["doc"]}" secao="{t["secao"]}" score="{t["score"]:.2f}" '
            f'versao="{t.get("versao", "")}" status="{t.get("status", "vigente")}">{texto}</doc>'
        )
    return "\n".join(linhas)


def _consultar(numero: str) -> dict:
    """Pedido e envio para o bloco <dados_pedido>. Pedido sem envio não é erro."""
    dados = {"pedido": quantum_client.consultar_pedido(numero)}
    try:
        dados["envio"] = quantum_client.consultar_envio(numero)
    except quantum_client.EnvioNaoEncontrado:
        dados["envio"] = None
        dados["aviso"] = "O pedido ainda não foi enviado."
    return dados


def _buscar_produtos(termos: list[str], limite: int = 5) -> list[dict]:
    """Busca cada palavra no catálogo e ordena os produtos por quantas palavras casaram com o nome."""
    achados: dict[str, dict] = {}
    acertos: dict[str, int] = {}
    for termo in termos:
        for produto in quantum_client.buscar_produto(termo):
            achados[produto["sku"]] = produto
            acertos[produto["sku"]] = acertos.get(produto["sku"], 0) + 1
    ordem = sorted(achados, key=lambda sku: -acertos[sku])
    return [achados[sku] for sku in ordem[:limite]]


def _validar(saida: str, trechos: list[dict], intent: str) -> ChatResponse:
    """Confere a saída do LLM contra o contrato e as fontes contra o que veio da busca."""
    try:
        resposta = ChatResponse.model_validate_json(saida)
    except ValidationError:
        logger.warning("Saída do LLM fora do contrato: %.500s", saida)
        return ChatResponse(answer=FALHA_LLM, needs_human=True, intent=intent)
    if not resposta.answer.strip():
        return ChatResponse(answer=FALHA_LLM, needs_human=True, intent=intent)

    citadas = {(f.doc, f.secao) for f in resposta.sources}
    # Uma fonte por seção: no parent_child, vários filhos da mesma seção vêm na busca. Os trechos chegam do
    # maior para o menor score, então fica o score do filho mais bem colocado.
    fontes, vistas = [], set()
    for t in trechos:
        chave = (t["doc"], t["secao"])
        if chave in citadas and chave not in vistas:
            vistas.add(chave)
            fontes.append(Fonte(doc=t["doc"], secao=t["secao"], score=t["score"]))
    # Resposta de política sem nenhuma fonte verdadeira não tem evidência.
    if trechos and not fontes and not resposta.needs_human:
        return ChatResponse(answer=CONFIRMAR, needs_human=True, intent=intent)

    return ChatResponse(answer=resposta.answer, sources=fontes, needs_human=resposta.needs_human, intent=intent)


def responder(req: ChatRequest) -> ChatResponse:
    """Recebe a mensagem do cliente e devolve a resposta no contrato ChatResponse.

    Qualquer exceção lançada aqui é capturada em main.py e vira needs_human = true.
    """
    # Etapa 1 · ROTEAR
    intent = router.rotear(req.message)
    if intent == "recusa":
        return ChatResponse(answer=RECUSA, intent=intent)
    if intent == "outros":
        return ChatResponse(answer=AJUDA, intent=intent)

    # Pergunta de produto: consulta o catálogo. Sem produto encontrado, a dúvida segue como política
    # ("Qual o preço do frete?").
    produtos: list[dict] = []
    if intent == "pedido" and router.numero_pedido(req.message) is None:
        termos = router.termos_produto(req.message)
        if not termos:
            return ChatResponse(answer=PEDIR_NUMERO, intent=intent)
        try:
            produtos = _buscar_produtos(termos)
        except httpx.HTTPError as erro:
            logger.warning("Falha na API de produtos (%s): %s", termos, erro)
            return ChatResponse(answer=FALHA_API_PRODUTOS, needs_human=True, intent=intent)
        if not produtos:
            intent = "politica"

    # Etapa 2 · BUSCAR
    trechos: list[dict] = []
    if intent in ("politica", "ambos"):
        trechos = [t for t in kb_backend.buscar(router.sem_numero_pedido(req.message)) if t["score"] >= LIMIAR]
        if not trechos:
            return ChatResponse(answer=CONFIRMAR, needs_human=True, intent=intent)

    # Etapa 3 · CONSULTAR
    dados_pedido = json.dumps({"produtos": produtos}, ensure_ascii=False) if produtos else ""
    if intent in ("pedido", "ambos") and not produtos:
        numero = router.numero_pedido(req.message)
        if numero is None:
            return ChatResponse(answer=PEDIR_NUMERO, intent=intent)
        try:
            dados_pedido = json.dumps(_consultar(numero), ensure_ascii=False)
        except quantum_client.PedidoNaoEncontrado:
            return ChatResponse(
                answer=f"Não encontrei o pedido {numero}. Confira o número e me envie de novo, por favor.",
                intent=intent,
            )
        except httpx.HTTPError as erro:
            logger.warning("Falha na API da Quantum (%s): %s", numero, erro)
            return ChatResponse(answer=FALHA_API, needs_human=True, intent=intent)

    # Etapa 4 · GERAR
    prompt = kb_backend.prompt_path().read_text(encoding="utf-8").format(
        documentos=como_xml(trechos), dados_pedido=dados_pedido, pergunta=req.message
    )
    saida = llm_client.gerar(prompt)

    # Etapa 5 · VALIDAR
    return _validar(saida, trechos, intent)
