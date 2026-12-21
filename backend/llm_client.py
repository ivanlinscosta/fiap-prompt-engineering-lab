"""Cliente de LLM do agente.

gerar(prompt) recebe o prompt pronto e devolve o texto do modelo, que deve ser um JSON
no formato ChatResponse (o formato é pedido na seção # FORMATO de prompts/agente_v1.md).

Provedores (LLM_PROVIDER no .env):
  - mock: já funciona, sem chave. Devolve um JSON válido para testar o fluxo de ponta a ponta.
  - openai | anthropic | gemini: clientes carregados sob demanda.
"""

import json
import re

import config

TIMEOUT_S = 45.0
TEMPERATURE = 0.1
MAX_OUTPUT_TOKENS = 2048
_INSTRUCAO_JSON = (
    "Responda somente com um objeto JSON válido conforme o formato solicitado no prompt. "
    "Não inclua markdown, cercas de código nem texto fora do JSON."
)

# Lê as tags <doc ...> que como_xml() coloca no prompt, para o mock citar uma fonte de verdade.
# O score do reranker da Aula 04 pode ser negativo.
_DOC = re.compile(
    r'<doc id="(?P<doc>[^"]+)" secao="(?P<secao>[^"]+)" score="(?P<score>-?[\d.]+)"[^>]*>'
)
_CERCA_JSON = re.compile(r"\A```(?:json)?\s*(.*?)\s*```\Z", re.IGNORECASE | re.DOTALL)


def _validar_configuracao() -> tuple[str, str]:
    api_key = config.LLM_API_KEY.strip()
    model = config.LLM_MODEL.strip()
    if not api_key:
        raise ValueError("LLM_API_KEY não está configurada no backend/.env.")
    if not model:
        raise ValueError("LLM_MODEL não está configurado no backend/.env.")
    return api_key, model


def _normalizar_json(texto: str) -> str:
    texto = texto.strip()
    cerca = _CERCA_JSON.fullmatch(texto)
    if cerca:
        texto = cerca.group(1).strip()
    if not texto:
        raise RuntimeError("O provedor de LLM devolveu uma resposta vazia.")
    try:
        dados = json.loads(texto)
    except json.JSONDecodeError as erro:
        raise ValueError("O provedor de LLM não devolveu JSON válido.") from erro
    if not isinstance(dados, dict):
        raise ValueError("O provedor de LLM deve devolver um objeto JSON.")
    return json.dumps(dados, ensure_ascii=False)


def _dependencia_indisponivel(pacote: str) -> RuntimeError:
    return RuntimeError(
        f"O provedor configurado requer o pacote '{pacote}'. "
        "Instale as dependências com: pip install -r requirements.txt"
    )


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


def _gerar_openai(prompt: str) -> str:
    api_key, model = _validar_configuracao()
    try:
        from openai import OpenAI
    except ImportError as erro:
        raise _dependencia_indisponivel("openai") from erro

    if config.LLM_BASE_URL:
        client = OpenAI(
            api_key=api_key,
            base_url=config.LLM_BASE_URL,
            timeout=TIMEOUT_S,
            max_retries=0,
        )
    else:
        client = OpenAI(api_key=api_key, timeout=TIMEOUT_S, max_retries=0)
    try:
        response = client.chat.completions.create(
            model=model,
            messages=[
                {"role": "system", "content": _INSTRUCAO_JSON},
                {"role": "user", "content": prompt},
            ],
            temperature=TEMPERATURE,
            response_format={"type": "json_object"},
        )
    finally:
        client.close()

    if not response.choices or response.choices[0].message.content is None:
        raise RuntimeError("OpenAI não devolveu conteúdo para a resposta.")
    return _normalizar_json(response.choices[0].message.content)


def _gerar_anthropic(prompt: str) -> str:
    api_key, model = _validar_configuracao()
    try:
        from anthropic import Anthropic
    except ImportError as erro:
        raise _dependencia_indisponivel("anthropic") from erro

    client = Anthropic(api_key=api_key, timeout=TIMEOUT_S, max_retries=0)
    try:
        response = client.messages.create(
            model=model,
            max_tokens=MAX_OUTPUT_TOKENS,
            temperature=TEMPERATURE,
            system=_INSTRUCAO_JSON,
            messages=[{"role": "user", "content": prompt}],
        )
    finally:
        client.close()

    texto = "".join(
        bloco.text for bloco in response.content if getattr(bloco, "type", None) == "text"
    )
    return _normalizar_json(texto)


def _gerar_gemini(prompt: str) -> str:
    api_key, model = _validar_configuracao()
    try:
        from google import genai
        from google.genai import types
    except ImportError as erro:
        raise _dependencia_indisponivel("google-genai") from erro

    client = genai.Client(
        api_key=api_key,
        http_options=types.HttpOptions(
            timeout=int(TIMEOUT_S * 1000),
            retry_options=types.HttpRetryOptions(attempts=1),
        ),
    )
    try:
        response = client.models.generate_content(
            model=model,
            contents=prompt,
            config=types.GenerateContentConfig(
                system_instruction=_INSTRUCAO_JSON,
                temperature=TEMPERATURE,
                max_output_tokens=MAX_OUTPUT_TOKENS,
                response_mime_type="application/json",
            ),
        )
    finally:
        client.close()

    texto = response.text
    if texto is None:
        raise RuntimeError("Gemini não devolveu conteúdo para a resposta.")
    return _normalizar_json(texto)


_PROVEDORES = {
    "mock": _gerar_mock,
    "openai": _gerar_openai,
    "anthropic": _gerar_anthropic,
    "gemini": _gerar_gemini,
}


def gerar(prompt: str) -> str:
    """Envia o prompt ao provedor configurado e devolve o texto da resposta."""
    try:
        provedor = _PROVEDORES[config.LLM_PROVIDER]
    except KeyError as erro:
        raise ValueError(f"Provedor de LLM não suportado: {config.LLM_PROVIDER!r}.") from erro
    return provedor(prompt)
