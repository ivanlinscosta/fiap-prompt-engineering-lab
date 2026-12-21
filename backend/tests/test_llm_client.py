import json
import sys
import types
from types import SimpleNamespace

import pytest

import config
import llm_client


def test_normalizar_json_remove_cercas_e_exige_objeto():
    assert llm_client._normalizar_json('```json\n{"answer":"ok"}\n```') == '{"answer": "ok"}'

    with pytest.raises(ValueError, match="JSON válido"):
        llm_client._normalizar_json("não é JSON")
    with pytest.raises(ValueError, match="objeto JSON"):
        llm_client._normalizar_json('["não", "é", "objeto"]')


def test_openai_configura_timeout_temperature_e_json(monkeypatch):
    chamadas = {}

    class FakeOpenAI:
        def __init__(self, **kwargs):
            chamadas["cliente"] = kwargs
            self.chat = SimpleNamespace(
                completions=SimpleNamespace(create=self.create)
            )

        def create(self, **kwargs):
            chamadas["requisicao"] = kwargs
            return SimpleNamespace(
                choices=[SimpleNamespace(message=SimpleNamespace(content='{"answer":"ok"}'))]
            )

        def close(self):
            chamadas["fechado"] = True

    monkeypatch.setitem(sys.modules, "openai", SimpleNamespace(OpenAI=FakeOpenAI))
    monkeypatch.setattr(config, "LLM_API_KEY", "chave-teste")
    monkeypatch.setattr(config, "LLM_MODEL", "modelo-teste")
    monkeypatch.setattr(config, "LLM_BASE_URL", "https://gateway.example/v1")

    assert json.loads(llm_client._gerar_openai("prompt teste")) == {"answer": "ok"}
    assert chamadas["cliente"]["timeout"] == llm_client.TIMEOUT_S
    assert chamadas["cliente"]["max_retries"] == 0
    assert chamadas["cliente"]["base_url"] == "https://gateway.example/v1"
    assert chamadas["requisicao"]["model"] == "modelo-teste"
    assert chamadas["requisicao"]["temperature"] == llm_client.TEMPERATURE
    assert chamadas["requisicao"]["response_format"] == {"type": "json_object"}
    assert chamadas["fechado"] is True


def test_anthropic_retorna_blocos_texto_com_json(monkeypatch):
    chamadas = {}

    class FakeAnthropic:
        def __init__(self, **kwargs):
            chamadas["cliente"] = kwargs
            self.messages = SimpleNamespace(create=self.create)

        def create(self, **kwargs):
            chamadas["requisicao"] = kwargs
            return SimpleNamespace(
                content=[SimpleNamespace(type="text", text='```json\n{"answer":"ok"}\n```')]
            )

        def close(self):
            chamadas["fechado"] = True

    monkeypatch.setitem(sys.modules, "anthropic", SimpleNamespace(Anthropic=FakeAnthropic))
    monkeypatch.setattr(config, "LLM_API_KEY", "chave-teste")
    monkeypatch.setattr(config, "LLM_MODEL", "modelo-teste")

    assert json.loads(llm_client._gerar_anthropic("prompt teste")) == {"answer": "ok"}
    assert chamadas["cliente"]["timeout"] == llm_client.TIMEOUT_S
    assert chamadas["cliente"]["max_retries"] == 0
    assert chamadas["requisicao"]["temperature"] == llm_client.TEMPERATURE
    assert chamadas["requisicao"]["max_tokens"] == llm_client.MAX_OUTPUT_TOKENS
    assert chamadas["fechado"] is True


def test_gemini_configura_json_timeout_e_temperature(monkeypatch):
    chamadas = {}

    class FakeClient:
        def __init__(self, **kwargs):
            chamadas["cliente"] = kwargs
            self.models = SimpleNamespace(generate_content=self.generate_content)

        def generate_content(self, **kwargs):
            chamadas["requisicao"] = kwargs
            return SimpleNamespace(text='{"answer":"ok"}')

        def close(self):
            chamadas["fechado"] = True

    class FakeHttpOptions:
        def __init__(self, **kwargs):
            self.kwargs = kwargs

    class FakeHttpRetryOptions:
        def __init__(self, **kwargs):
            self.kwargs = kwargs

    class FakeGenerateContentConfig:
        def __init__(self, **kwargs):
            self.kwargs = kwargs

    genai = SimpleNamespace(Client=FakeClient)
    google_module = types.ModuleType("google")
    google_module.genai = genai
    genai_module = types.ModuleType("google.genai")
    genai_module.types = SimpleNamespace(
        HttpOptions=FakeHttpOptions,
        HttpRetryOptions=FakeHttpRetryOptions,
        GenerateContentConfig=FakeGenerateContentConfig,
    )
    monkeypatch.setitem(sys.modules, "google", google_module)
    monkeypatch.setitem(sys.modules, "google.genai", genai_module)
    monkeypatch.setattr(config, "LLM_API_KEY", "chave-teste")
    monkeypatch.setattr(config, "LLM_MODEL", "modelo-teste")

    assert json.loads(llm_client._gerar_gemini("prompt teste")) == {"answer": "ok"}
    assert chamadas["cliente"]["http_options"].kwargs["timeout"] == int(
        llm_client.TIMEOUT_S * 1000
    )
    assert (
        chamadas["cliente"]["http_options"].kwargs["retry_options"].kwargs["attempts"] == 1
    )
    assert chamadas["requisicao"]["model"] == "modelo-teste"
    assert chamadas["requisicao"]["config"].kwargs["temperature"] == llm_client.TEMPERATURE
    assert chamadas["requisicao"]["config"].kwargs["response_mime_type"] == "application/json"
    assert chamadas["fechado"] is True


def test_erro_quando_chave_ou_modelo_estao_ausentes(monkeypatch):
    monkeypatch.setattr(config, "LLM_API_KEY", "")
    with pytest.raises(ValueError, match="LLM_API_KEY"):
        llm_client._gerar_openai("prompt")

    monkeypatch.setattr(config, "LLM_API_KEY", "chave-teste")
    monkeypatch.setattr(config, "LLM_MODEL", "")
    with pytest.raises(ValueError, match="LLM_MODEL"):
        llm_client._gerar_openai("prompt")
