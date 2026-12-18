"""Cliente de LLM do agente.

gerar(prompt) recebe o prompt pronto e devolve o texto do modelo, que deve ser um JSON
no formato ChatResponse (o formato é pedido na seção # FORMATO de prompts/agente_v1.md).

Provedores (LLM_PROVIDER no .env):
  - mock: já funciona, sem chave. Devolve um JSON válido para testar o fluxo de ponta a ponta.
  - openai: OpenAI ou API compatível (FIAP AI Gateway, via LLM_BASE_URL).
  - anthropic | gemini: não usados pelo grupo 01.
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


_CERCA = re.compile(r"^```(?:json)?\s*|\s*```$", re.IGNORECASE)

# Modelos de raciocínio (como o fiap-fast) levam ~30 s por resposta com o esforço padrão.
_ESFORCO = "low"


def _sem_cercas(texto: str) -> str:
    return _CERCA.sub("", texto.strip())


def _gerar_openai(prompt: str) -> str:
    # Serve para a OpenAI e para qualquer API compatível, como o FIAP AI Gateway (LLM_BASE_URL).
    from openai import BadRequestError, OpenAI

    cliente = OpenAI(api_key=config.LLM_API_KEY, base_url=config.LLM_BASE_URL or None, timeout=45.0)
    pedido = {
        "model": config.LLM_MODEL,
        "messages": [{"role": "user", "content": prompt}],
        "temperature": 0,
        "response_format": {"type": "json_object"},
    }
    try:
        resp = cliente.chat.completions.create(**pedido, reasoning_effort=_ESFORCO)
    except BadRequestError:
        # Modelo sem suporte a reasoning_effort: repete a chamada sem o parâmetro.
        resp = cliente.chat.completions.create(**pedido)
    return _sem_cercas(resp.choices[0].message.content or "")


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


def gerar(prompt: str) -> str:
    """Envia o prompt ao provedor configurado e devolve o texto da resposta."""
    return _PROVEDORES[config.LLM_PROVIDER](prompt)
