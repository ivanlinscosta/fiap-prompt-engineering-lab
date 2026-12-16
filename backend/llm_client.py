"""Cliente de LLM do agente.

gerar(prompt) recebe o prompt pronto e devolve o texto do modelo, que deve ser um JSON
no formato ChatResponse (o formato é pedido na seção # FORMATO de prompts/agente_v1.md).

Provedores (LLM_PROVIDER no .env):
  - mock: já funciona, sem chave. Devolve um JSON válido para testar o fluxo de ponta a ponta.
  - local: llama-server em 127.0.0.1:8091, com saída JSON restrita.
  - openai | anthropic | gemini: substitua pelo llm_client.py da Aula 01.
"""

import json
import re

import config

# Lê as tags <doc ...> que como_xml() coloca no prompt, para o mock citar uma fonte de verdade.
# O score pode ser negativo: com KB_BACKEND=hibrido (Aula 04) ele é o logit do reranker.
_DOC = re.compile(r'<doc id="(?P<doc>[^"]+)" secao="(?P<secao>[^"]+)" score="(?P<score>-?[\d.]+)"[^>]*>')


def _gerar_mock(prompt: str) -> str:
    docs = _DOC.findall(prompt)
    if docs:
        doc, secao, score = docs[0]
        resposta = {
            "answer": f"[mock] Resposta simulada com base em {doc}, seção {secao}.",
            "sources": [{"doc": doc, "secao": secao, "score": float(score)}],
            "needs_human": False,
            "intent": "politica",
        }
    else:
        resposta = {
            "answer": "[mock] Resposta simulada. Configure LLM_PROVIDER no .env para usar um modelo real.",
            "sources": [],
            "needs_human": False,
            "intent": "outros",
        }
    return json.dumps(resposta, ensure_ascii=False)


# TODO [Lab 2 · Parte 2] Substitua pelo llm_client.py da Aula 01.
# Dica: mantenha a assinatura gerar(prompt) -> str, use config.LLM_API_KEY e config.LLM_MODEL e peça JSON
# (temperature baixa). Se o modelo cercar o JSON com ```json, remova as cercas antes de devolver.
def _gerar_openai(prompt: str) -> str:
    raise NotImplementedError("Lab 2 · Parte 2: substitua pelo llm_client.py da Aula 01 (openai)")


def _gerar_anthropic(prompt: str) -> str:
    raise NotImplementedError("Lab 2 · Parte 2: substitua pelo llm_client.py da Aula 01 (anthropic)")


def _gerar_gemini(prompt: str) -> str:
    raise NotImplementedError("Lab 2 · Parte 2: substitua pelo llm_client.py da Aula 01 (gemini)")


_PROVEDORES = {
    "mock": _gerar_mock,
    "openai": _gerar_openai,
    "anthropic": _gerar_anthropic,
    "gemini": _gerar_gemini,
}


def _gerar_local(prompt: str, temperatura: float, avaliacao: bool) -> str:
    """Servidor llama.cpp local com saída restrita ao esquema do agente ou do juiz."""
    import httpx
    from schemas import ChatResponse

    esquema = ChatResponse.model_json_schema()
    esquema["required"] = list(esquema["properties"])
    if avaliacao:
        criterio = {
            "type": "object",
            "properties": {
                "justificativa": {"type": "string", "minLength": 1},
                "nota": {"type": "integer", "enum": [0, 1, 2]},
            },
            "required": ["justificativa", "nota"],
        }
        esquema = {
            "type": "object",
            "properties": {"fidelidade": criterio, "relevancia": criterio},
            "required": ["fidelidade", "relevancia"],
        }
    resp = httpx.post(
        "http://127.0.0.1:8091/v1/chat/completions",
        json={
            "model": config.LLM_MODEL,
            "messages": [{"role": "user", "content": prompt}],
            "temperature": temperatura,
            "max_tokens": 384,
            "json_schema": esquema,
        },
        timeout=180,
        trust_env=False,
    )
    resp.raise_for_status()
    return resp.json()["choices"][0]["message"]["content"]


def gerar(prompt: str, temperatura: float = 0.0, *, avaliacao: bool = False) -> str:
    """Envia o prompt ao provedor configurado e devolve o texto da resposta."""
    if config.LLM_PROVIDER == "local":
        return _gerar_local(prompt, temperatura, avaliacao)
    return _PROVEDORES[config.LLM_PROVIDER](prompt)
