import json

import httpx
import pytest

import llm_client


@pytest.fixture
def gateway(monkeypatch):
    """Provedor openai com a rede trocada por um transporte em memória."""
    estado = {"conteudo": '{"answer": "ok"}', "requisicoes": []}

    def responder(req):
        estado["requisicoes"].append(req)
        mensagem = {"role": "assistant", "content": estado["conteudo"]}
        corpo = {
            "id": "x",
            "object": "chat.completion",
            "created": 0,
            "model": "m",
            "choices": [{"index": 0, "finish_reason": "stop", "message": mensagem}],
        }
        return httpx.Response(200, json=corpo)

    monkeypatch.setattr(llm_client.config, "LLM_PROVIDER", "openai")
    monkeypatch.setattr(llm_client.config, "LLM_API_KEY", "chave-teste")
    monkeypatch.setattr(llm_client.config, "LLM_MODEL", "modelo-teste")
    monkeypatch.setattr(llm_client.config, "LLM_BASE_URL", "https://gateway.teste/v1", raising=False)
    monkeypatch.setattr(
        llm_client,
        "_http_client",
        lambda: httpx.Client(transport=httpx.MockTransport(responder)),
        raising=False,
    )
    return estado


def test_envia_prompt_modelo_e_chave_para_o_gateway(gateway):
    assert llm_client.gerar("meu prompt") == '{"answer": "ok"}'
    req = gateway["requisicoes"][0]
    corpo = json.loads(req.content)
    assert str(req.url) == "https://gateway.teste/v1/chat/completions"
    assert req.headers["Authorization"] == "Bearer chave-teste"
    assert corpo["model"] == "modelo-teste"
    assert corpo["temperature"] == 0
    assert corpo["response_format"] == {"type": "json_object"}
    assert corpo["messages"] == [{"role": "user", "content": "meu prompt"}]


@pytest.mark.parametrize("cercado", ['```json\n{"a": 1}\n```', '```\n{"a": 1}\n```', '  {"a": 1}\n'])
def test_remove_cercas_de_codigo(gateway, cercado):
    gateway["conteudo"] = cercado
    assert llm_client.gerar("p") == '{"a": 1}'


@pytest.mark.parametrize(("esforco", "enviado"), [("low", "low"), ("", None)])
def test_esforco_de_raciocinio_e_opcional(gateway, monkeypatch, esforco, enviado):
    monkeypatch.setattr(llm_client.config, "LLM_REASONING_EFFORT", esforco, raising=False)
    llm_client.gerar("p")
    assert json.loads(gateway["requisicoes"][0].content).get("reasoning_effort") == enviado


def test_conteudo_vazio_vira_texto_vazio(gateway):
    gateway["conteudo"] = None
    assert llm_client.gerar("p") == ""
