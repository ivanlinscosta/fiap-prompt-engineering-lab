import httpx
import pytest

import config
import quantum_client


def preparar_resposta(monkeypatch, status_code, body):
    chamadas = {}

    def fake_get(url, **kwargs):
        chamadas["url"] = url
        chamadas.update(kwargs)
        request = httpx.Request("GET", url, params=kwargs.get("params"))
        return httpx.Response(status_code, json=body, request=request)

    monkeypatch.setattr(quantum_client.httpx, "get", fake_get)
    monkeypatch.setattr(config, "QUANTUM_API_URL", "https://quantum.example/api/v1")
    monkeypatch.setattr(config, "QUANTUM_LAB_GROUP", "grupo-teste")
    return chamadas


def test_consultar_pedido_real_envia_cabecalho_timeout_e_retorna_json(monkeypatch):
    pedido = {"id": "ORD-2026-10005", "status": "delivered"}
    chamadas = preparar_resposta(monkeypatch, 200, pedido)

    resultado = quantum_client._consultar_pedido_real("ORD-2026-10005")

    assert resultado == pedido
    assert chamadas["url"] == (
        "https://quantum.example/api/v1/orders/ORD-2026-10005"
    )
    assert chamadas["headers"] == {"X-Lab-Group": "grupo-teste"}
    assert chamadas["timeout"] == quantum_client.TIMEOUT_S


def test_consultar_pedido_real_converte_404(monkeypatch):
    preparar_resposta(monkeypatch, 404, {"detail": "Order not found"})

    with pytest.raises(quantum_client.PedidoNaoEncontrado):
        quantum_client._consultar_pedido_real("ORD-2026-99999")


def test_consultar_pedido_real_propaga_erro_http(monkeypatch):
    preparar_resposta(monkeypatch, 503, {"detail": "service unavailable"})

    with pytest.raises(httpx.HTTPStatusError):
        quantum_client._consultar_pedido_real("ORD-2026-10005")


@pytest.mark.parametrize(
    ("detail", "tipo_erro"),
    [
        ("Order not found", quantum_client.PedidoNaoEncontrado),
        ("Shipment not found", quantum_client.EnvioNaoEncontrado),
    ],
)
def test_consultar_envio_real_diferencia_404(monkeypatch, detail, tipo_erro):
    preparar_resposta(monkeypatch, 404, {"detail": detail})

    with pytest.raises(tipo_erro):
        quantum_client._consultar_envio_real("ORD-2026-10031")


def test_consultar_envio_real_propaga_404_desconhecido(monkeypatch):
    preparar_resposta(monkeypatch, 404, {"detail": "unexpected"})

    with pytest.raises(httpx.HTTPStatusError):
        quantum_client._consultar_envio_real("ORD-2026-10031")


def test_buscar_produto_real_envia_query_e_retorna_lista(monkeypatch):
    produtos = [{"sku": "QTM-AUD-01023", "name": "Quantum Buds Pro"}]
    chamadas = preparar_resposta(monkeypatch, 200, produtos)

    resultado = quantum_client._buscar_produto_real("buds pro")

    assert resultado == produtos
    assert chamadas["url"] == "https://quantum.example/api/v1/products/search"
    assert chamadas["params"] == {"q": "buds pro"}
    assert chamadas["headers"] == {"X-Lab-Group": "grupo-teste"}
    assert chamadas["timeout"] == quantum_client.TIMEOUT_S
