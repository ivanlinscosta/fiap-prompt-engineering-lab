"""Cliente de LLM do agente.

gerar(prompt) recebe o prompt pronto e devolve o texto do modelo, que deve ser um JSON
no formato ChatResponse (o formato é pedido na seção # FORMATO de prompts/agente_v1.md).

Provedores (LLM_PROVIDER no .env):
  - mock: já funciona, sem chave. Devolve um JSON válido para testar o fluxo de ponta a ponta.
  - openai | anthropic | gemini: substitua pelo llm_client.py da Aula 01.
"""

import json
import re

import config
import httpx

# Lê as tags <doc ...> que como_xml() coloca no prompt, para o mock citar uma fonte de verdade.
_DOC = re.compile(r'<doc id="(?P<doc>[^"]+)" secao="(?P<secao>[^"]+)" score="(?P<score>[\d.]+)"[^>]*>')


class LLMRateLimitError(RuntimeError):
    """O provedor de LLM recusou a chamada por limite de uso (HTTP 429)."""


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


def _configurar() -> tuple[str, str]:
    if not config.LLM_API_KEY:
        raise ValueError("LLM_API_KEY não está configurada")
    if not config.LLM_MODEL:
        raise ValueError("LLM_MODEL não está configurado")
    return config.LLM_API_KEY, config.LLM_MODEL


def _limpar_json(texto: str) -> str:
    texto = texto.strip()
    texto = re.sub(r"^```(?:json)?\s*", "", texto, flags=re.IGNORECASE)
    texto = re.sub(r"\s*```$", "", texto)
    return texto.strip()


def _gerar_openai(prompt: str) -> str:
    chave, modelo = _configurar()
    base_url = (config.LLM_BASE_URL or "https://api.openai.com/v1").rstrip("/")
    resp = httpx.post(
        f"{base_url}/chat/completions",
        headers={"Authorization": f"Bearer {chave}"},
        json={
            "model": modelo,
            "messages": [{"role": "user", "content": prompt}],
            "temperature": 0.1,
            "response_format": {"type": "json_object"},
        },
        timeout=60.0,
    )
    if resp.status_code == 429:
        raise LLMRateLimitError("O provedor de IA está temporariamente limitando as solicitações")
    resp.raise_for_status()
    return _limpar_json(resp.json()["choices"][0]["message"]["content"])


def _gerar_anthropic(prompt: str) -> str:
    chave, modelo = _configurar()
    resp = httpx.post(
        "https://api.anthropic.com/v1/messages",
        headers={"x-api-key": chave, "anthropic-version": "2023-06-01"},
        json={
            "model": modelo,
            "max_tokens": 2048,
            "temperature": 0.1,
            "messages": [{"role": "user", "content": prompt}],
        },
        timeout=60.0,
    )
    resp.raise_for_status()
    texto = "".join(bloco.get("text", "") for bloco in resp.json().get("content", []))
    return _limpar_json(texto)


def _gerar_gemini(prompt: str) -> str:
    chave, modelo = _configurar()
    resp = httpx.post(
        f"https://generativelanguage.googleapis.com/v1beta/models/{modelo}:generateContent",
        headers={"x-goog-api-key": chave},
        json={
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"temperature": 0.1, "responseMimeType": "application/json"},
        },
        timeout=60.0,
    )
    resp.raise_for_status()
    partes = resp.json().get("candidates", [{}])[0].get("content", {}).get("parts", [])
    return _limpar_json("".join(p.get("text", "") for p in partes))


_PROVEDORES = {
    "mock": _gerar_mock,
    "openai": _gerar_openai,
    "anthropic": _gerar_anthropic,
    "gemini": _gerar_gemini,
}


def gerar(prompt: str) -> str:
    """Envia o prompt ao provedor configurado e devolve o texto da resposta."""
    return _PROVEDORES[config.LLM_PROVIDER](prompt)
