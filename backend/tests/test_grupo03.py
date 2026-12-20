import pytest
import cupons
import tools
import quantum_client as q
from concurrent.futures import ThreadPoolExecutor

OID = "ORD-2026-10023"
EMAIL = "igor.santana@example.com"


@pytest.fixture(autouse=True)
def loja(monkeypatch, api_falsa):
    monkeypatch.setattr(q, "buscar_clientes", lambda **kw: [{"email": EMAIL, "id":"C7", "country":"BR",
                         "name":"Igor Santana", "lifetime_value":999}])
    monkeypatch.setattr(q, "consultar_pedido", lambda oid: {"id":oid,"customer_id":"C7","status":"delayed"})
    monkeypatch.setattr(q, "consultar_envio", lambda oid: {"order_id":oid,"status":"delayed"})
    monkeypatch.setattr(q, "listar_politicas", lambda **kw: [{"country":"BR","category":"shipping","effective_from":"2025-01-01"}])


def emitir(p):
    return tools.criar_cupom(OID,EMAIL,"atraso",p)


@pytest.mark.parametrize("p,revisar", [(5,False),(9.99,False),(10,True),(25,True)])
def test_faixas(p,revisar):
    assert emitir(p)["cupom"]["codigo"].startswith("QTM-")
    assert cupons.emitidos(OID)[0]["revisar"] is revisar
    with pytest.raises(tools.RegraNegada):
        emitir(p)


@pytest.mark.parametrize("p", [0,-1,30.01,100,True,float("nan"),1.555])
def test_teto(p):
    with pytest.raises(tools.RegraNegada):
        emitir(p)
    assert not cupons.emitidos()


@pytest.mark.parametrize("acao",["aprovar","recusar"])
def test_analista(acao):
    r = emitir(30)
    assert r["needs_human"] and not cupons.emitidos()
    assert emitir(30)["protocolo"] == r["protocolo"]
    cupons.decidir(r["protocolo"], acao, "Responsável")
    assert emitir(25.01)["status"] == "pendente"
    if acao == "aprovar":
        assert emitir(30)["cupom"]["percentual"] == 30
    else:
        with pytest.raises(tools.RegraNegada):
            emitir(30)


def test_privacidade():
    assert "lifetime_value" not in tools.consultar_cliente(EMAIL)["cliente"]
    for email in ("errado@example.com",None):
        with pytest.raises(tools.RegraNegada):
            tools.consultar_pedido(OID,email)


def test_nao_titular(monkeypatch):
    monkeypatch.setattr(q, "consultar_pedido", lambda oid: {"id":oid,"customer_id":"C8"})
    with pytest.raises(tools.RegraNegada):
        emitir(5)


@pytest.mark.parametrize("status", ["refunded","requested","received"])
def test_devolvido(monkeypatch,status):
    monkeypatch.setattr(q,"devolucoes_do_cliente",lambda _: [{"order_id":OID,"status":status}])
    with pytest.raises(tools.RegraNegada):
        emitir(10)


def test_sem_atraso(monkeypatch):
    monkeypatch.setattr(q,"consultar_envio",lambda oid: {"order_id":oid,"status":"shipped"})
    with pytest.raises(tools.RegraNegada):
        emitir(10)


def test_sem_evidencia():
    assert tools.buscar_base_conhecimento("astronomia")["needs_human"]


def test_concorrencia():
    def tentar(_):
        try:
            emitir(5)
            return 1
        except tools.RegraNegada:
            return 0
    with ThreadPoolExecutor(max_workers=4) as pool:
        assert sum(pool.map(tentar,range(4))) == 1
