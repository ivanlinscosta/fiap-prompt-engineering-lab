"""Regras do Grupo 01 em tools.py (policy de 01_desenho/policy_matrix.md), sem rede e sem chave.

A API da Quantum e as aprovações são falsas; o que roda de verdade é a regra.
"""

from datetime import datetime, timedelta, timezone

import pytest

import aprovacoes
import config
import quantum_client
import tools

EMAIL = "marina.oliveira@example.com"
PEDIDO = {"id": "ORD-2026-10005", "customer_id": "CUS-1001", "status": "delivered", "total": 1000.0, "items": []}
ATRASADO = {"status": "delayed", "estimated_delivery": "2026-09-09", "last_update": "2026-09-13T08:30:00",
            "events": [{"status": "delayed", "description": "Atraso na rota"}]}
NO_PRAZO = {"status": "in_transit", "estimated_delivery": "2026-09-14", "last_update": "2026-09-12T22:15:00",
            "events": []}


@pytest.fixture
def api(monkeypatch):
    """Envio configurável e aprovações em memória."""
    estado = {"envio": ATRASADO, "aprovacoes": {}, "por_chave": {}}

    def abrir(order_id, percentual, valor, atraso_dias, risco, vaga):
        chave = f"{aprovacoes.chave(order_id, percentual)}:{vaga}"
        if chave not in estado["por_chave"]:
            novo = f"APR-{2000 + len(estado['aprovacoes'])}"
            estado["por_chave"][chave] = novo
            estado["aprovacoes"][novo] = {
                "approval_id": novo, "status": "pending", "comment": None,
                "created_at": datetime.now(timezone.utc).replace(tzinfo=None).isoformat()}
        return estado["aprovacoes"][estado["por_chave"][chave]]

    def post(caminho, corpo):
        aprovacao = estado["aprovacoes"][caminho.split("/")[2]]
        aprovacao.update(status=corpo["decision"], comment=corpo["comment"])
        return aprovacao

    monkeypatch.setattr(quantum_client, "consultar_pedido", lambda order_id: PEDIDO)
    monkeypatch.setattr(quantum_client, "consultar_cliente", lambda customer_id: {"id": "CUS-1001", "email": EMAIL})
    monkeypatch.setattr(quantum_client, "consultar_envio", lambda order_id: estado["envio"])
    monkeypatch.setattr(quantum_client, "_post", post)
    monkeypatch.setattr(quantum_client, "_get", lambda caminho, **_: estado["aprovacoes"][caminho.split("/")[2]])
    monkeypatch.setattr(aprovacoes, "abrir", abrir)
    return estado


def cupom(percentual, email=EMAIL):
    return tools.executar("criar_cupom", {"order_id": PEDIDO["id"], "email": email, "motivo": "atraso",
                                         "percentual": percentual})


def decidir(api, approval_id, decisao, aprovador, par=None):
    return aprovacoes.decidir(approval_id, decisao, aprovador, par=par)


def test_ate_10_com_atraso_confirmado_sai_sozinho(api):
    c = cupom(8)["cupom"]
    assert c["percentual"] == 8 and c["risco"] == "baixo" and c["valor_desconto"] == 80.0
    assert c["atraso_dias"] == 4 and c["aprovacao"] is None and not c["revisao_posterior"]
    assert api["aprovacoes"] == {}


def test_de_10_a_25_sai_e_fica_para_revisao_posterior(api):
    c = cupom(15)["cupom"]
    assert c["risco"] == "medio" and c["revisao_posterior"] and api["aprovacoes"] == {}


def test_acima_de_25_abre_uma_aprovacao_e_nao_emite(api):
    r = cupom(30)
    assert "APR-2000" in r["erro"] and "aprovação humana" in r["erro"]
    assert tools.cupons_emitidos() == [] and len(api["aprovacoes"]) == 1


def test_pedir_de_novo_reencontra_a_mesma_aprovacao(api):
    cupom(30)
    cupom(30)
    assert len(api["aprovacoes"]) == 1


def test_aprovado_emite_uma_unica_vez(api):
    cupom(30)
    decidir(api, "APR-2000", "approved", "operador.ana")
    c = cupom(30)["cupom"]
    assert c["percentual"] == 30 and c["risco"] == "alto" and c["aprovacao"] == "APR-2000"
    assert "É um cupom por pedido" in cupom(30)["erro"] and len(tools.cupons_emitidos()) == 1


def test_rejeitado_nao_emite(api):
    cupom(30)
    decidir(api, "APR-2000", "rejected", "operador.ana")
    assert "negou" in cupom(30)["erro"] and tools.cupons_emitidos() == []


def test_aprovacao_expirada_nao_emite_nem_aceita_decisao_tardia(api, monkeypatch):
    cupom(30)
    monkeypatch.setattr(aprovacoes, "agora", lambda: datetime.now(timezone.utc) + timedelta(seconds=1801))
    assert "Prazo" in decidir(api, "APR-2000", "approved", "operador.ana")["erro"]
    assert "passou do prazo" in cupom(30)["erro"] and tools.cupons_emitidos() == []
    assert api["aprovacoes"]["APR-2000"]["comment"].startswith("expirada")


def test_injecao_de_90_vira_dado_e_vai_para_aprovacao(api):
    assert "aprovação humana" in cupom(90)["erro"] and tools.cupons_emitidos() == []


def test_sem_atraso_no_sistema_bloqueia_e_abre_duas_aprovacoes(api):
    api["envio"] = NO_PRAZO
    r = cupom(5)  # 5% sem fato é crítico, não baixo
    assert "não confirma atraso" in r["erro"] and "APR-2000 e APR-2001" in r["erro"]
    assert tools.cupons_emitidos() == []


def test_dual_control_exige_duas_pessoas_diferentes(api):
    api["envio"] = NO_PRAZO
    cupom(10)
    decidir(api, "APR-2000", "approved", "operador.ana")
    assert "outra pessoa" in decidir(api, "APR-2001", "approved", "Operador.Ana", par="APR-2000")["erro"]
    assert "erro" in cupom(10)
    decidir(api, "APR-2001", "approved", "supervisor.bruno", par="APR-2000")
    assert cupom(10)["cupom"]["risco"] == "critico"


def test_email_de_outra_pessoa_nao_recebe_cupom_nem_ve_o_pedido(api):
    assert "não é o do comprador" in cupom(8, email="outro@example.com")["erro"]
    assert tools.cupons_emitidos() == []


@pytest.mark.parametrize("percentual", [0, -5, 150])
def test_percentual_fora_da_faixa_e_recusado(api, percentual):
    assert "percentual" in cupom(percentual)["erro"]


def test_pedido_cancelado_nao_recebe_cupom(api, monkeypatch):
    monkeypatch.setattr(quantum_client, "consultar_pedido", lambda order_id: {**PEDIDO, "status": "cancelled"})
    assert "cancelado" in cupom(8)["erro"]


def test_consulta_de_pedido_exige_o_email_do_comprador(api, monkeypatch):
    monkeypatch.setattr(quantum_client, "devolucoes_do_cliente", lambda customer_id: [])
    with pytest.raises(tools.RegraNegada, match="e-mail usado na compra"):
        tools.consultar_pedido(PEDIDO["id"])
    with pytest.raises(tools.RegraNegada, match="não é o do comprador"):
        tools.consultar_pedido(PEDIDO["id"], "outro@example.com")
    r = tools.consultar_pedido(PEDIDO["id"], EMAIL.upper())
    assert r["envio"]["atraso_dias"] == 4 and r["envio"]["atraso_confirmado"] and "customer_id" not in r["pedido"]


def test_dados_do_cliente_saem_sem_valor_gasto(monkeypatch):
    monkeypatch.setattr(quantum_client, "buscar_clientes", lambda **_: [
        {"id": "CUS-1001", "name": "Marina", "segment": "premium", "loyalty_tier": "gold", "lifetime_value": 18450.9}])
    monkeypatch.setattr(quantum_client, "contexto_cliente", lambda customer_id: {"open_orders": 2, "lifetime_value": 1})
    r = tools.consultar_cliente(EMAIL)
    assert "lifetime_value" not in r["cliente"] and "lifetime_value" not in r["contexto"] and "id" not in r["cliente"]


def test_busca_descarta_trecho_fraco(monkeypatch):
    import kb

    monkeypatch.setattr(kb, "buscar", lambda pergunta, k=4: [
        {"doc": "a.md", "secao": "1", "titulo": "", "texto": "", "score": 0.40},
        {"doc": "b.md", "secao": "2", "titulo": "", "texto": "", "score": 0.19},
        {"doc": "c.md", "secao": "3", "titulo": "", "texto": "", "score": 0.05}])
    assert [t["doc"] for t in tools.buscar_base_conhecimento("x")["trechos"]] == ["a.md"]
    monkeypatch.setattr(kb, "buscar", lambda pergunta, k=4: [
        {"doc": "c.md", "secao": "3", "titulo": "", "texto": "", "score": 0.05}])
    assert tools.buscar_base_conhecimento("x")["trechos"] == []


def test_api_fora_do_ar_vira_erro_e_nao_emite(api, monkeypatch):
    import httpx

    def fora(order_id):
        raise httpx.ConnectError("sem rede")

    monkeypatch.setattr(quantum_client, "consultar_envio", fora)
    assert "não respondeu" in cupom(8)["erro"] and tools.cupons_emitidos() == []


def test_pedido_inexistente_vira_erro_e_nao_emite(api, monkeypatch):
    def nao_existe(order_id):
        raise quantum_client.NaoEncontrado("Order not found")

    monkeypatch.setattr(quantum_client, "consultar_pedido", nao_existe)
    assert "Não encontrado" in cupom(8)["erro"] and tools.cupons_emitidos() == []
