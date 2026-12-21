"""Cliente de LLM do agente.

gerar(prompt) recebe o prompt pronto e devolve o texto do modelo, que deve ser um JSON
no formato ChatResponse (o formato é pedido na seção # FORMATO de prompts/agente_v1.md).

Provedores (LLM_PROVIDER no .env):
  - mock: já funciona, sem chave. Devolve um JSON válido para testar o fluxo de ponta a ponta.
  - openai: usa a API Chat Completions com saída JSON.
  - anthropic | gemini: ainda precisam ser implementados.
"""

import json
import re

import config

TIMEOUT_S = 30.0
TEMPERATURA = 0.1  # o agente; o juiz da Aula 04 passa a dele (0.0) em gerar(prompt, temperatura=...)

# Lê as tags <doc ...> que como_xml() coloca no prompt, para o mock citar uma fonte de verdade.
# Aceita atributos entre secao e score (o como_xml() do v2 acrescenta versao e status).
# O score pode ser negativo: com KB_BACKEND=hibrido (Aula 04) ele é o logit do reranker.
_DOC = re.compile(r'<doc id="(?P<doc>[^"]+)" secao="(?P<secao>[^"]+)"[^>]*? score="(?P<score>-?[\d.]+)"[^>]*>')
_CERCA_JSON = re.compile(r"\A```(?:json)?\s*(.*?)\s*```\Z", re.IGNORECASE | re.DOTALL)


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


def _gerar_openai(prompt: str, temperatura: float = TEMPERATURA) -> str:
    from openai import OpenAI

    if not config.LLM_API_KEY:
        raise ValueError("Configure LLM_API_KEY para usar o provedor OpenAI.")
    if not config.LLM_MODEL:
        raise ValueError("Configure LLM_MODEL para usar o provedor OpenAI.")

    with OpenAI(
        api_key=config.LLM_API_KEY,
        base_url=config.LLM_BASE_URL or None,
        timeout=TIMEOUT_S,
        max_retries=0,
    ) as client:
        resposta = client.chat.completions.create(
            model=config.LLM_MODEL,
            messages=[{"role": "user", "content": prompt}],
            temperature=temperatura,
            response_format={"type": "json_object"},
        )

    if not resposta.choices:
        raise ValueError("O provedor OpenAI não retornou uma resposta.")
    conteudo = resposta.choices[0].message.content
    if not conteudo or not conteudo.strip():
        raise ValueError("O provedor OpenAI retornou conteúdo vazio.")

    texto = conteudo.strip()
    cercado = _CERCA_JSON.fullmatch(texto)
    return cercado.group(1).strip() if cercado else texto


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


def gerar(prompt: str, temperatura: float | None = None) -> str:
    """Envia o prompt ao provedor configurado e devolve o texto da resposta.

    temperatura só vale para o provedor OpenAI; sem ela, o agente usa TEMPERATURA.
    """
    if temperatura is not None and config.LLM_PROVIDER == "openai":
        return _gerar_openai(prompt, temperatura)
    return _PROVEDORES[config.LLM_PROVIDER](prompt)
