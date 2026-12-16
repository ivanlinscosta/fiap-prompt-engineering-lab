"""Integração do chat com a escala de logits, sem carregar os modelos."""

import agent
from schemas import ChatRequest


def test_limiar_negativo(monkeypatch):
    monkeypatch.setattr(agent, "LIMIAR", -3.0)
    monkeypatch.setattr(agent.config, "KB_BACKEND", "hibrido")
    monkeypatch.setattr(agent.llm_client, "gerar", agent.llm_client._gerar_mock)
    trecho = dict(doc="devolucao.md", secao="1", texto="Prazo", status="vigente", versao="1", score=-3.01)
    monkeypatch.setattr(agent.kb_backend, "buscar", lambda pergunta: [trecho])
    req = ChatRequest(session_id="teste", message="Posso devolver?")
    assert agent.responder(req).needs_human

    trecho["score"] = -3.0
    resposta = agent.responder(req)
    assert not resposta.needs_human
    assert resposta.sources[0].score == -3.0


def test_fonte_ausente_na_busca(monkeypatch):
    monkeypatch.setattr(agent.config, "KB_BACKEND", "hibrido")
    trecho = dict(doc="garantia.md", secao="1", texto="Garantia", score=agent.LIMIAR)
    monkeypatch.setattr(agent.kb_backend, "buscar", lambda pergunta: [trecho])
    monkeypatch.setattr(
        agent.llm_client, "gerar",
        lambda prompt: '{"answer":"Teste","sources":[{"doc":"outra.md","secao":"1","score":1}]}',
    )
    resposta = agent.responder(ChatRequest(session_id="teste", message="Tenho garantia?"))
    assert resposta.needs_human
    assert not resposta.sources
