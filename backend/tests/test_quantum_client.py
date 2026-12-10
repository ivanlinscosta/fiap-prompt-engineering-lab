import httpx
import pytest

import quantum_client


def test_consultar_pedido_real_envia_cabecalhos_timeout_e_retorna_json(monkeypatch):
    esperado = {"id": "ORD-2026-10005", "status": "in_transit"}
    chamada = {}

    def fake_get(url, **kwargs):
        chamada["url"] = url
        chamada.update(kwargs)
        return httpx.Response(200, json=esperado, request=httpx.Request("GET", url))

    monkeypatch.setattr(quantum_client.config, "QUANTUM_API_URL", "https://api.example/api/v1")
    monkeypatch.setattr(quantum_client.config, "QUANTUM_LAB_GROUP", "grupo-teste")
    monkeypatch.setattr(quantum_client.httpx, "get", fake_get)

    resultado = quantum_client._consultar_pedido_real("ORD-2026-10005")

    assert resultado == esperado
    assert chamada == {
        "url": "https://api.example/api/v1/orders/ORD-2026-10005",
        "headers": {"X-Lab-Group": "grupo-teste"},
        "timeout": quantum_client.TIMEOUT_S,
    }


def test_consultar_pedido_real_mapeia_404(monkeypatch):
    response = httpx.Response(404, request=httpx.Request("GET", "https://api.example/orders/ORD-404"))
    monkeypatch.setattr(quantum_client.httpx, "get", lambda *args, **kwargs: response)

    with pytest.raises(quantum_client.PedidoNaoEncontrado):
        quantum_client._consultar_pedido_real("ORD-404")


@pytest.mark.parametrize(
    ("detail", "erro"),
    [
        ("Order not found", quantum_client.PedidoNaoEncontrado),
        ("Shipment not found", quantum_client.EnvioNaoEncontrado),
    ],
)
def test_consultar_envio_real_classifica_404(detail, erro, monkeypatch):
    response = httpx.Response(404, json={"detail": detail})
    monkeypatch.setattr(quantum_client.httpx, "get", lambda *args, **kwargs: response)

    with pytest.raises(erro):
        quantum_client._consultar_envio_real("ORD-2026-10005")


def test_consultar_envio_real_envia_cabecalhos_timeout_e_retorna_json(monkeypatch):
    esperado = {"order_id": "ORD-2026-10005", "status": "in_transit"}
    chamada = {}

    def fake_get(url, **kwargs):
        chamada["url"] = url
        chamada.update(kwargs)
        return httpx.Response(200, json=esperado, request=httpx.Request("GET", url))

    monkeypatch.setattr(quantum_client.config, "QUANTUM_API_URL", "https://api.example/api/v1")
    monkeypatch.setattr(quantum_client.config, "QUANTUM_LAB_GROUP", "grupo-teste")
    monkeypatch.setattr(quantum_client.httpx, "get", fake_get)

    resultado = quantum_client._consultar_envio_real("ORD-2026-10005")

    assert resultado == esperado
    assert chamada == {
        "url": "https://api.example/api/v1/orders/ORD-2026-10005/shipment",
        "headers": {"X-Lab-Group": "grupo-teste"},
        "timeout": quantum_client.TIMEOUT_S,
    }


def test_buscar_produto_real_envia_query_e_retorna_json(monkeypatch):
    esperado = [{"id": "P-1", "name": "Quantum Buds"}]
    chamada = {}

    def fake_get(url, **kwargs):
        chamada["url"] = url
        chamada.update(kwargs)
        return httpx.Response(200, json=esperado, request=httpx.Request("GET", url))

    monkeypatch.setattr(quantum_client.config, "QUANTUM_API_URL", "https://api.example/api/v1")
    monkeypatch.setattr(quantum_client.config, "QUANTUM_LAB_GROUP", "grupo-teste")
    monkeypatch.setattr(quantum_client.httpx, "get", fake_get)

    resultado = quantum_client._buscar_produto_real("buds")

    assert resultado == esperado
    assert chamada == {
        "url": "https://api.example/api/v1/products/search",
        "params": {"q": "buds"},
        "headers": {"X-Lab-Group": "grupo-teste"},
        "timeout": quantum_client.TIMEOUT_S,
    }


def test_erro_http_na_busca_de_produtos_e_propago(monkeypatch):
    response = httpx.Response(503, request=httpx.Request("GET", "https://api.example/products/search"))
    monkeypatch.setattr(quantum_client.httpx, "get", lambda *args, **kwargs: response)

    with pytest.raises(httpx.HTTPStatusError):
        quantum_client._buscar_produto_real("buds")
