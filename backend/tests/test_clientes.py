"""quantum_client no modo real e limpeza da saída do LLM, sem rede."""

import httpx
import pytest

import llm_client
import quantum_client


def resposta(status: int, corpo) -> httpx.Response:
    return httpx.Response(status, json=corpo, request=httpx.Request("GET", "http://teste"))


@pytest.mark.parametrize(
    ("corpo", "erro"),
    [
        ({"detail": "Shipment not found"}, quantum_client.EnvioNaoEncontrado),
        ({"detail": "Order not found"}, quantum_client.PedidoNaoEncontrado),
        ("Shipment not found", quantum_client.EnvioNaoEncontrado),
    ],
)
def test_404_do_envio_e_separado_pelo_detail(monkeypatch, corpo, erro):
    monkeypatch.setattr(quantum_client.httpx, "get", lambda *a, **k: resposta(404, corpo))
    with pytest.raises(erro):
        quantum_client._consultar_envio_real("ORD-2026-10031")


def test_erro_500_vira_http_error(monkeypatch):
    monkeypatch.setattr(quantum_client.httpx, "get", lambda *a, **k: resposta(500, {"detail": "x"}))
    with pytest.raises(httpx.HTTPError):
        quantum_client._consultar_pedido_real("ORD-2026-10005")


def test_cabecalho_do_grupo_vai_em_toda_chamada(monkeypatch):
    chamadas = []

    def falso_get(url, **kwargs):
        chamadas.append(kwargs)
        return resposta(200, [])

    monkeypatch.setattr(quantum_client.httpx, "get", falso_get)
    quantum_client._buscar_produto_real("buds")
    assert "X-Lab-Group" in chamadas[0]["headers"]
    assert chamadas[0]["params"] == {"q": "buds"}
    assert chamadas[0]["timeout"] == quantum_client.TIMEOUT_S


@pytest.mark.parametrize("texto", ['```json\n{"a": 1}\n```', '```JSON\n{"a": 1}\n```', '{"a": 1}'])
def test_cercas_de_codigo_saem_da_resposta(texto):
    assert llm_client._sem_cercas(texto) == '{"a": 1}'
