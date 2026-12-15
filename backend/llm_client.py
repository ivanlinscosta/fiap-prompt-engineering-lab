"""Cliente de LLM do agente.

gerar(prompt) recebe o prompt pronto e devolve o texto do modelo, que deve ser um JSON
no formato ChatResponse (o formato é pedido na seção # FORMATO de prompts/agente_v1.md).

Provedores (LLM_PROVIDER no .env):
  - mock: já funciona, sem chave. Devolve um JSON válido para testar o fluxo de ponta a ponta.
  - openai | anthropic | gemini: substitua pelo llm_client.py da Aula 01.
"""

import json
import re
import time

import httpx

import config

# Lê as tags <doc ...> que como_xml() coloca no prompt, para o mock citar uma fonte de verdade.
# O score pode ser negativo: com KB_BACKEND=hibrido (Aula 04) ele é o logit do reranker.
# versao e status (Aula 03) podem vir entre secao e score.
_DOC = re.compile(r'<doc id="(?P<doc>[^"]+)" secao="(?P<secao>[^"]+)"[^>]*?score="(?P<score>-?[\d.]+)"[^>]*>')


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
def _limpar_cercas(texto: str) -> str:
    """Remove as cercas ```json que alguns modelos colocam em volta do JSON."""
    texto = texto.strip()
    if texto.startswith("```"):
        texto = texto.strip("`").strip()
        if texto.lower().startswith("json"):
            texto = texto[4:]
    return texto.strip()


def _gerar_openai(prompt: str) -> str:
    """API compatível com a da OpenAI (chat/completions), inclusive o gateway da FIAP (LLM_BASE_URL)."""
    if not config.LLM_API_KEY:
        raise RuntimeError("LLM_API_KEY vazia: preencha no backend/.env")
    for tentativa in range(4):
        resp = httpx.post(
            f"{config.LLM_BASE_URL}/chat/completions",
            headers={"Authorization": f"Bearer {config.LLM_API_KEY}"},
            json={
                "model": config.LLM_MODEL,
                "messages": [{"role": "user", "content": prompt}],
                "temperature": 0,
            },
            timeout=60.0,
        )
        # O gateway devolve 429/5xx por instantes quando o modelo entra em cooldown: tenta de novo.
        if resp.status_code == 429 or resp.status_code >= 500:
            time.sleep(3 * (tentativa + 1))
            continue
        break
    resp.raise_for_status()
    return _limpar_cercas(resp.json()["choices"][0]["message"]["content"])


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
