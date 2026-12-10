import json
from types import SimpleNamespace

import openai
import pytest

import llm_client


def _fake_response(content):
    return SimpleNamespace(
        choices=[
            SimpleNamespace(
                message=SimpleNamespace(content=content),
            )
        ]
    )


def test_gerar_openai_envia_configuracao_json_timeout_e_remove_cercas(monkeypatch):
    chamada = {}
    conteudo = '```json\n{"answer":"ok","sources":[]}\n```'

    class FakeCompletions:
        def create(self, **kwargs):
            chamada["request"] = kwargs
            return _fake_response(conteudo)

    class FakeOpenAI:
        def __init__(self, **kwargs):
            chamada["client"] = kwargs
            self.chat = SimpleNamespace(completions=FakeCompletions())

        def __enter__(self):
            return self

        def __exit__(self, *_):
            return False

    monkeypatch.setattr(openai, "OpenAI", FakeOpenAI)
    monkeypatch.setattr(llm_client.config, "LLM_API_KEY", "test-key")
    monkeypatch.setattr(llm_client.config, "LLM_MODEL", "test-model")
    monkeypatch.setattr(llm_client.config, "LLM_BASE_URL", "https://gateway.exemplo/v1")

    resultado = llm_client._gerar_openai("Responda em JSON.")

    assert resultado == '{"answer":"ok","sources":[]}'
    assert json.loads(resultado) == {"answer": "ok", "sources": []}
    assert chamada["client"] == {
        "api_key": "test-key",
        "base_url": "https://gateway.exemplo/v1",
        "timeout": llm_client.TIMEOUT_S,
        "max_retries": 0,
    }
    assert chamada["request"] == {
        "model": "test-model",
        "messages": [{"role": "user", "content": "Responda em JSON."}],
        "temperature": 0.1,
        "response_format": {"type": "json_object"},
    }


def test_gerar_openai_rejeita_resposta_sem_conteudo(monkeypatch):
    class FakeCompletions:
        def create(self, **kwargs):
            return _fake_response(None)

    class FakeOpenAI:
        def __init__(self, **kwargs):
            self.chat = SimpleNamespace(completions=FakeCompletions())

        def __enter__(self):
            return self

        def __exit__(self, *_):
            return False

    monkeypatch.setattr(openai, "OpenAI", FakeOpenAI)
    monkeypatch.setattr(llm_client.config, "LLM_API_KEY", "test-key")
    monkeypatch.setattr(llm_client.config, "LLM_MODEL", "test-model")

    with pytest.raises(ValueError, match="conteúdo vazio"):
        llm_client._gerar_openai("Responda em JSON.")


def test_mock_continua_devolvendo_json_valido():
    resposta = llm_client._gerar_mock("Sem documentos.")

    assert json.loads(resposta)["sources"] == []
