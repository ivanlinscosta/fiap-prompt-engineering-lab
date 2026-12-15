"""Testes das rotas da página Agente v3 (Aula 04) que não dependem do Qdrant.

Rodar a partir de backend/:  pytest
"""

from fastapi.testclient import TestClient

from main import app

client = TestClient(app)


def test_progresso_lista_todas_as_partes_da_aula_04():
    resp = client.get("/api/lab/v3/progresso")
    assert resp.status_code == 200
    dados = resp.json()
    assert [p["id"] for p in dados["passos"]] == ["l1p1", "l1p2", "l1p3", "l1p4", "l2p1", "l2p2", "l2p3", "l2p4"]
    assert all(p["status"] in {"ok", "todo", "pendente", "erro"} for p in dados["passos"])
    assert dados["config"]["kb_candidatos"] >= 1


def test_golden_mostra_o_estado_de_cada_pergunta():
    resp = client.get("/api/lab/v3/golden")
    assert resp.status_code == 200
    dados = resp.json()
    assert dados["total"] == len(dados["itens"]) >= 16
    q16 = next(i for i in dados["itens"] if i["id"] == "q16")
    assert q16["evidencia"] == {"doc": "quantum_care.md", "secao": "3.1", "versao": "1.0"}
    assert all(i["estado"] in {"pronta", "falta revisar", "a fazer"} for i in dados["itens"])


def test_regressao_sem_metricas_nao_quebra():
    resp = client.get("/api/lab/v3/regressao")
    assert resp.status_code == 200
    assert set(resp.json()["tolerancias"]) == {"correcao", "fidelidade"}
