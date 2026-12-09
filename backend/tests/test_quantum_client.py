import httpx
import pytest

import quantum_client as qc


@pytest.fixture
def api(monkeypatch):
    """Modo real com a rede trocada por um transporte em memória."""
    rotas, requisicoes = {}, []

    def responder(req):
        requisicoes.append(req)
        status, corpo = rotas[req.url.path]
        return httpx.Response(status, json=corpo)

    def get(url, **kw):
        assert kw.pop("timeout") == qc.TIMEOUT_S
        with httpx.Client(transport=httpx.MockTransport(responder)) as c:
            return c.get(url, **kw)

    monkeypatch.setattr(qc.config, "QUANTUM_API_MODE", "real")
    monkeypatch.setattr(qc.config, "QUANTUM_API_URL", "https://api.teste/api/v1")
    monkeypatch.setattr(qc.config, "QUANTUM_LAB_GROUP", "grupo-teste")
    monkeypatch.setattr(qc.httpx, "get", get)
    return rotas, requisicoes


def test_pedido_devolve_json_e_identifica_grupo(api):
    rotas, requisicoes = api
    rotas["/api/v1/orders/ORD-2026-10005"] = (200, {"id": "ORD-2026-10005"})
    assert qc.consultar_pedido("ORD-2026-10005") == {"id": "ORD-2026-10005"}
    assert requisicoes[0].headers["X-Lab-Group"] == "grupo-teste"


def test_pedido_404(api):
    api[0]["/api/v1/orders/X"] = (404, {"detail": "Order not found"})
    with pytest.raises(qc.PedidoNaoEncontrado):
        qc.consultar_pedido("X")


def test_pedido_500_vira_http_error(api):
    api[0]["/api/v1/orders/X"] = (500, {"detail": "erro"})
    with pytest.raises(httpx.HTTPError):
        qc.consultar_pedido("X")


@pytest.mark.parametrize(
    ("detail", "erro"),
    [("Order not found", qc.PedidoNaoEncontrado), ("Shipment not found", qc.EnvioNaoEncontrado)],
)
def test_envio_404_diferencia_pelo_detail(api, detail, erro):
    api[0]["/api/v1/orders/X/shipment"] = (404, {"detail": detail})
    with pytest.raises(erro):
        qc.consultar_envio("X")


def test_envio_devolve_json(api):
    api[0]["/api/v1/orders/X/shipment"] = (200, {"status": "delivered"})
    assert qc.consultar_envio("X") == {"status": "delivered"}


def test_produto_envia_termo(api):
    rotas, requisicoes = api
    rotas["/api/v1/products/search"] = (200, [{"name": "Quantum Buds Pro"}])
    assert qc.buscar_produto("buds pro") == [{"name": "Quantum Buds Pro"}]
    assert requisicoes[0].url.params["q"] == "buds pro"
