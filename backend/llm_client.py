"""Cliente de LLM do agente.

gerar(prompt) recebe o prompt pronto e devolve o texto do modelo, que deve ser um JSON
no formato ChatResponse (o formato é pedido na seção # FORMATO de prompts/agente_v1.md).

Provedores (LLM_PROVIDER no .env):
  - mock: já funciona, sem chave. Devolve um JSON válido para testar o fluxo de ponta a ponta.
  - openai: OpenAI ou gateway compatível (LLM_BASE_URL), com LLM_API_KEY e LLM_MODEL.
  - anthropic | gemini: não implementados.
"""

import json
import re

import httpx

import config

TIMEOUT_S = 25.0  # com 1 nova tentativa, cabe nos 60 s do front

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


def _sem_cercas(texto: str) -> str:
    return re.sub(r"^```(?:json)?\s*|\s*```$", "", texto.strip())


def _http_client() -> httpx.Client:
    return httpx.Client(timeout=TIMEOUT_S)


def _gerar_openai(prompt: str) -> str:
    from openai import OpenAI  # importado aqui para o modo mock não depender do SDK

    with OpenAI(
        api_key=config.LLM_API_KEY,
        base_url=config.LLM_BASE_URL or None,
        timeout=TIMEOUT_S,
        max_retries=1,
        http_client=_http_client(),
    ) as cliente:
        resposta = cliente.chat.completions.create(
            model=config.LLM_MODEL,
            messages=[{"role": "user", "content": prompt}],
            temperature=0,
            response_format={"type": "json_object"},
            **({"reasoning_effort": config.LLM_REASONING_EFFORT} if config.LLM_REASONING_EFFORT else {}),
        )
    return _sem_cercas(resposta.choices[0].message.content or "")


def _gerar_anthropic(prompt: str) -> str:
    raise NotImplementedError("Provedor anthropic não implementado")


def _gerar_gemini(prompt: str) -> str:
    raise NotImplementedError("Provedor gemini não implementado")


_PROVEDORES = {
    "mock": _gerar_mock,
    "openai": _gerar_openai,
    "anthropic": _gerar_anthropic,
    "gemini": _gerar_gemini,
}


def gerar(prompt: str) -> str:
    """Envia o prompt ao provedor configurado e devolve o texto da resposta."""
    return _PROVEDORES[config.LLM_PROVIDER](prompt)
