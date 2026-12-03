import json

import httpx

import agent
import quantum_client
from schemas import ChatRequest


def _request(message: str) -> ChatRequest:
    return ChatRequest(session_id="test", message=message)


def _llm_response(answer="Resposta do pedido"):
    return json.dumps(
        {
            "answer": answer,
            "sources": [],
            "needs_human": False,
            "intent": "pedido",
        }
    )


def test_pedido_sem_numero_pede_formato_e_nao_chama_api(monkeypatch):
    def nao_deveria_chamar(_):
        raise AssertionError("A API não deve ser chamada sem número de pedido")

    monkeypatch.setattr(quantum_client, "consultar_pedido", nao_deveria_chamar)

    resposta = agent.responder(_request("Qual o status do meu pedido?"))

    assert "ORD-AAAA-NNNNN" in resposta.answer
    assert resposta.needs_human is False


def test_pedido_encontrado_insere_pedido_e_envio_no_prompt(monkeypatch):
    pedido = {"id": "ORD-2026-10001", "status": "in_transit"}
    envio = {"tracking_code": "QTM982734BR", "status": "in_transit"}
    chamadas = []
    prompt_recebido = {}

    def buscar_pedido(numero):
        chamadas.append(("pedido", numero))
        return pedido

    def buscar_envio(numero):
        chamadas.append(("envio", numero))
        return envio

    def gerar(prompt):
        bloco = prompt.rsplit("<dados_pedido>", 1)[1].split("</dados_pedido>", 1)[0].strip()
        prompt_recebido.update(json.loads(bloco))
        return _llm_response()

    monkeypatch.setattr(quantum_client, "consultar_pedido", buscar_pedido)
    monkeypatch.setattr(quantum_client, "consultar_envio", buscar_envio)
    monkeypatch.setattr(agent.llm_client, "gerar", gerar)

    resposta = agent.responder(_request("Qual o status da entrega ORD-2026-10001?"))

    assert chamadas == [("pedido", "ORD-2026-10001"), ("envio", "ORD-2026-10001")]
    assert prompt_recebido == {"pedido": pedido, "envio": envio}
    assert resposta.answer == "Resposta do pedido"
    assert resposta.intent == "pedido"
    assert resposta.sources == []


def test_pedido_nao_encontrado_pede_conferencia(monkeypatch):
    def buscar_pedido(_):
        raise quantum_client.PedidoNaoEncontrado("missing")

    monkeypatch.setattr(quantum_client, "consultar_pedido", buscar_pedido)

    resposta = agent.responder(_request("Consulte ORD-2026-10099"))

    assert "ORD-2026-10099" in resposta.answer
    assert "Confira" in resposta.answer
    assert resposta.needs_human is False


def test_envio_nao_encontrado_informa_status_do_pedido(monkeypatch):
    monkeypatch.setattr(
        quantum_client,
        "consultar_pedido",
        lambda _: {"id": "ORD-2026-10031", "status": "confirmed"},
    )

    def sem_envio(_):
        raise quantum_client.EnvioNaoEncontrado("shipment missing")

    monkeypatch.setattr(quantum_client, "consultar_envio", sem_envio)

    resposta = agent.responder(_request("Qual o status da entrega ORD-2026-10031?"))

    assert "confirmed" in resposta.answer
    assert "ainda não foi enviado" in resposta.answer
    assert resposta.needs_human is False


def test_erro_http_na_consulta_nao_inventa_status_e_encaminha(monkeypatch):
    def falha(_):
        raise httpx.TimeoutException("timeout")

    monkeypatch.setattr(quantum_client, "consultar_pedido", falha)

    resposta = agent.responder(_request("Consulte ORD-2026-10001"))

    assert resposta.needs_human is True
    assert "Não consigo confirmar o status" in resposta.answer
    assert "in_transit" not in resposta.answer


def test_pergunta_de_pedido_sem_entrega_nao_consulta_envio(monkeypatch):
    pedido = {"id": "ORD-2026-10005", "status": "delivered"}
    monkeypatch.setattr(quantum_client, "consultar_pedido", lambda _: pedido)

    def nao_deveria_chamar(_):
        raise AssertionError("A consulta de envio só é necessária para perguntas de entrega")

    monkeypatch.setattr(quantum_client, "consultar_envio", nao_deveria_chamar)
    monkeypatch.setattr(agent.llm_client, "gerar", lambda _: _llm_response())

    resposta = agent.responder(_request("Mostre meu pedido ORD-2026-10005"))

    assert resposta.answer == "Resposta do pedido"
