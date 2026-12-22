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
# O score pode ser negativo: com KB_BACKEND=hibrido (Aula 04) ele é o logit do reranker.
# Aceita atributos extras (versao, status) antes ou depois do score.
_DOC = re.compile(r'<doc id="(?P<doc>[^"]+)" secao="(?P<secao>[^"]+)"[^>]*?\sscore="(?P<score>-?[\d.]+)"[^>]*>')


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


def _limpar_json(texto: str) -> str:
    """Remove cercas de Markdown que alguns modelos usam em torno de JSON."""
    texto = texto.strip()
    if texto.startswith("```"):
        linhas = texto.splitlines()
        if linhas and linhas[0].strip().lower().startswith("```"):
            linhas = linhas[1:]
        if linhas and linhas[-1].strip() == "```":
            linhas = linhas[:-1]
        texto = "\n".join(linhas).strip()
    return texto


# TODO [Lab 2 · Parte 2] Substitua pelo llm_client.py da Aula 01.
# Dica: mantenha a assinatura gerar(prompt) -> str, use config.LLM_API_KEY e config.LLM_MODEL e peça JSON
# (temperature baixa). Se o modelo cercar o JSON com ```json, remova as cercas antes de devolver.
def _gerar_openai(prompt: str) -> str:
    # Alterado GRUPO 3 — Antes: a função levantava NotImplementedError.
    # Foi alterado: passou a validar chave/modelo e enviar POST para /chat/completions.
    # Como ficou: autentica com Bearer, usa fiap-fast, temperatura zero e exige JSON.
    if not config.LLM_API_KEY:
        raise RuntimeError("LLM_API_KEY não configurada")
    if not config.LLM_MODEL:
        raise RuntimeError("LLM_MODEL não configurado")

    response = httpx.post(
        f"{config.LLM_BASE_URL}/chat/completions",
        headers={
            "Authorization": f"Bearer {config.LLM_API_KEY}",
            "Content-Type": "application/json",
        },
        json={
            "model": config.LLM_MODEL,
            "messages": [
                {"role": "system", "content": "Retorne exclusivamente JSON válido, sem Markdown ou texto extra."},
                {"role": "user", "content": prompt},
            ],
            "temperature": 0,
            "response_format": {"type": "json_object"},
        },
        timeout=30.0,
    )
    response.raise_for_status()
    dados = response.json()
    texto = dados["choices"][0]["message"]["content"]
    return _limpar_json(texto)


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
