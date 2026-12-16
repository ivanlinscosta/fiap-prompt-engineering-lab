"""Agente v3 · Lab 1: BM25, fusão RRF, reranker e as buscas da comparação. Sem rede e sem baixar modelo."""

import pytest

pytest.importorskip("rank_bm25")

import chunkers  # noqa: E402
import comparar  # noqa: E402
import kb_bm25  # noqa: E402
import kb_hibrido  # noqa: E402
import reranker  # noqa: E402


# ---------------------------------------------------------------- Parte 1 · BM25


@pytest.mark.parametrize(
    ("texto", "termos"),
    [
        ("Meu pedido ORD-2026-10005 não chegou", ["meu", "pedido", "ord-2026-10005", "nao", "chegou"]),
        ("Fones intra-auriculares | R$ 150,00 › Seção", ["fones", "intra-auriculares", "r", "150", "00", "secao"]),
        ("status awaiting_pickup", ["status", "awaiting_pickup"]),
        ("o pedido tá PENDING", ["o", "pedido", "ta", "pending"]),
    ],
)
def test_tokenizar(texto, termos):
    assert kb_bm25.tokenizar(texto) == termos


def test_bm25_indexa_os_mesmos_trechos_vigentes_da_colecao_do_agente():
    """O quantum_kb do grupo foi indexado com parent_child (Aula 03): as chaves do RRF precisam bater."""
    esperados = {kb_hibrido.chave(c) for c in chunkers.gerar("parent_child", max_filho=40) if c["status"] == "vigente"}
    assert {kb_hibrido.chave(c) for c in kb_bm25.chunks()} == esperados
    assert all(c["estrategia"] == "parent_child" and c.get("texto_pai") for c in kb_bm25.chunks())


def test_bm25_passa_nas_checagens_do_lab():
    assert [m for ok, m in kb_bm25.verificar() if not ok] == []


def test_bm25_nao_altera_os_chunks_compartilhados():
    kb_bm25.buscar("Quantum Care Plus franquia")
    assert all("score" not in c and "origem" not in c for c in kb_bm25.chunks())


# ---------------------------------------------------------------- Parte 2 · RRF


def test_rrf_passa_nas_checagens_do_lab():
    assert [m for ok, m in kb_hibrido.verificar() if not ok] == []


def test_rrf_prefere_o_exemplar_do_qdrant():
    base = {"doc": "a.md", "versao": "1.0", "secao": "1.1", "estrategia": "parent_child", "posicao": 0, "status": "vigente"}
    fundida = kb_hibrido.rrf({"bm25": [{**base, "texto": "do bm25", "score": 3.0, "origem": "bm25"}],
                              "vetor": [{**base, "texto": "do qdrant", "score": 0.9, "modelo_embedding": "m"}]})
    assert len(fundida) == 1 and fundida[0]["texto"] == "do qdrant" and fundida[0]["modelo_embedding"] == "m"


# ---------------------------------------------------------------- Parte 3 · reranker


class CrossEncoderFalso:
    """Score = quantas palavras da pergunta aparecem no trecho, menos 2: dá logits negativos também."""

    def __init__(self):
        self.pares = []

    def predict(self, pares):
        self.pares.extend(pares)
        return [float(sum(p in t.lower() for p in q.lower().split()) - 2) for q, t in pares]


def test_reordenar_usa_o_score_do_reranker_e_guarda_o_da_busca(monkeypatch):
    falso = CrossEncoderFalso()
    monkeypatch.setattr(reranker, "modelo", lambda: falso)
    candidatos = [{"texto": "outro assunto", "score": 0.033}, {"texto": "franquia do care plus", "score": 0.031}]
    copia = [dict(c) for c in candidatos]

    novos = reranker.reordenar("franquia care plus", candidatos)

    assert falso.pares == [("franquia care plus", "outro assunto"), ("franquia care plus", "franquia do care plus")]
    assert [n["texto"] for n in novos] == ["franquia do care plus", "outro assunto"]
    assert (novos[0]["score"], novos[0]["score_rerank"], novos[0]["score_busca"]) == (1.0, 1.0, 0.031)
    assert novos[1]["score"] == -2.0 and isinstance(novos[1]["score"], float)
    assert candidatos == copia


def test_reordenar_lista_vazia_nao_carrega_o_modelo(monkeypatch):
    monkeypatch.setattr(reranker, "modelo", lambda: pytest.fail("não deveria carregar o modelo"))
    assert reranker.reordenar("qualquer", []) == []


# ---------------------------------------------------------------- Parte 4 · as buscas da comparação


def test_buscadores_v3_tem_as_quatro_buscas_e_o_rerank_reordena_os_candidatos_da_hibrida(monkeypatch):
    import config
    import kb_qdrant

    chamadas = []
    monkeypatch.setattr(config, "KB_CANDIDATOS", 7)
    monkeypatch.setattr(kb_qdrant, "buscar", lambda p, k=None, filtro_vigente=True, colecao=None: chamadas.append(("v2", k)) or ["v2"])
    monkeypatch.setattr(kb_bm25, "buscar", lambda p, k=20: chamadas.append(("bm25", k)) or ["bm25"])
    monkeypatch.setattr(kb_hibrido, "buscar", lambda p, k=20, colecao=None: chamadas.append(("hibrido", k)) or ["cand"])
    monkeypatch.setattr(reranker, "reordenar", lambda p, c: chamadas.append(("rerank", c)) or ["reordenado"])

    b = comparar.buscadores_v3()

    assert list(b) == ["v2", "bm25", "hibrido", "hibrido_rerank"]
    assert [b[n]("p") for n in b] == [["v2"], ["bm25"], ["cand"], ["reordenado"]]
    assert ("bm25", comparar.K_MRR) in chamadas and ("hibrido", 7) in chamadas and ("rerank", ["cand"]) in chamadas
