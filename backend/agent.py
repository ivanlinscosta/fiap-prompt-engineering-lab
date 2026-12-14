"""Orquestração do Quantum Knowledge Agent.

Fluxo completo (o que vocês vão construir):

    1. rotear    -> router.rotear(mensagem) decide: pedido, politica, ambos, recusa ou outros
    2. buscar    -> kb.buscar(pergunta) traz os trechos das políticas com score
    3. consultar -> quantum_client.consultar_pedido(numero) e consultar_envio(numero) trazem os dados reais
    4. gerar     -> monta o prompt de prompts/agente_v1.md e chama llm_client.gerar(prompt)
    5. validar   -> confere o JSON do LLM contra o ChatResponse antes de devolver ao front

No estado inicial, responder() só devolve "Backend no ar." para provar a integração com o front.
"""
import kb_backend
import html

from pathlib import Path

import config
import llm_client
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

# Modelo do prompt. É usado com .format(documentos=..., dados_pedido=..., pergunta=...).
PROMPT_PATH = Path(__file__).resolve().parent / "prompts" / "agente_v1.md"


def como_xml(trechos: list[dict]) -> str:
    """Converte os trechos devolvidos por kb.buscar() em XML para o bloco <documentos> do prompt.

    Cada trecho vira uma linha no formato:

        <doc id="quantum_returns.md" secao="3.1" score="0.84">texto do trecho</doc>

    Score com 2 casas decimais. Lista vazia vira string vazia.
    """
    docs = []
    for t in trechos:
        atributos = (
            f'id="{html.escape(str(t["doc"]), quote=True)}" '
            f'secao="{html.escape(str(t["secao"]), quote=True)}" '
            f'score="{float(t["score"]):.2f}" '
            f'versao="{html.escape(str(t.get("versao", "")), quote=True)}" '
            f'status="{html.escape(str(t.get("status", "vigente")), quote=True)}"'
        )
        texto = html.escape(str(t.get("texto", "")))
        docs.append(f"<doc {atributos}>{texto}</doc>")
    return "\n".join(docs)



def responder(req: ChatRequest) -> ChatResponse:
    """Recebe a mensagem do cliente e devolve a resposta no contrato ChatResponse.

    Qualquer exceção lançada aqui é capturada em main.py e vira needs_human = true.
    """
    # TODO [Lab 2 · Parte 2] Etapa 1 · ROTEAR
    # Dica: intent = router.rotear(req.message). Se for "recusa", devolva RECUSA com intent="recusa".

    # Etapa 2 · BUSCAR: kb_backend escolhe v1 ou v2 conforme KB_BACKEND.
    trechos = [
        t for t in kb_backend.buscar(req.message)
        if t["score"] >= LIMIAR
    ]

    # TODO [Lab 1 · Parte 3] Etapa 3 · CONSULTAR (rota de pedido)
    # Dica: para "pedido" ou "ambos", extraia o número com router.PEDIDO.search(req.message) e chame
    # quantum_client.consultar_pedido(numero) e consultar_envio(numero). Trate httpx.HTTPError e LookupError.

    # Etapa 4 · GERAR: kb_backend seleciona o prompt compatível com o backend de busca.
    modelo = kb_backend.prompt_path().read_text(encoding="utf-8")
    prompt = modelo.format(
        documentos=como_xml(trechos),
        dados_pedido="{}",
        pergunta=req.message,
    )

    # O prompt contém instruções e contexto, não é a resposta do agente.
    # Envie-o ao provedor configurado e valide o JSON que o modelo devolver.
    resposta_json = llm_client.gerar(prompt)
    return ChatResponse.model_validate_json(resposta_json)
