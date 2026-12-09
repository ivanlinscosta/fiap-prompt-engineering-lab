import json

import pytest

import kb

DOC = """# Política de Teste

- Documento: quantum_teste.md
- Versão: 3.2
- Vigência: 2026-01-01

## 1.1 Objetivo

Primeiro texto.

## 2.1 Prazo para devolver

Linha um.

Linha dois.
"""


@pytest.fixture
def pasta(tmp_path):
    (tmp_path / "quantum_teste.md").write_text(DOC, encoding="utf-8")
    (tmp_path / "README.md").write_text("## 9.9 Ignorado\n\nnão é política", encoding="utf-8")
    return tmp_path


def test_trechos_divide_por_secao_com_metadados(pasta):
    comum = {"doc": "quantum_teste.md", "versao": "3.2", "vigencia": "2026-01-01"}
    assert kb.trechos(pasta) == [
        {**comum, "secao": "1.1", "titulo": "Objetivo", "texto": "Primeiro texto."},
        {**comum, "secao": "2.1", "titulo": "Prazo para devolver", "texto": "Linha um.\n\nLinha dois."},
    ]


class ModeloFalso:
    """Substitui o modelo de 500 MB: vetor [1,0] se falar de prazo, senão [0,1]."""

    def __init__(self):
        self.textos = []

    def encode(self, textos, normalize_embeddings):
        import numpy as np

        assert normalize_embeddings
        self.textos += textos
        return np.array([[1.0, 0.0] if "razo" in t else [0.0, 1.0] for t in textos], dtype="float32")


@pytest.fixture
def indice(pasta, tmp_path, monkeypatch):
    pytest.importorskip("numpy")
    modelo = ModeloFalso()
    destino = tmp_path / "kb_index"
    monkeypatch.setattr(kb.config, "DATASET_DIR", pasta)
    monkeypatch.setattr(kb.config, "KB_INDEX_DIR", destino)
    monkeypatch.setattr(kb, "VETORES_PATH", destino / "vetores.npy")
    monkeypatch.setattr(kb, "META_PATH", destino / "meta.json")
    monkeypatch.setattr(kb, "_modelo", lambda: modelo, raising=False)
    if hasattr(kb, "_indice"):
        kb._indice.cache_clear()
    yield modelo
    if hasattr(kb, "_indice"):
        kb._indice.cache_clear()


def test_indexar_grava_modelo_e_trechos_e_usa_titulo_ponto_texto(indice):
    kb.indexar()
    meta = json.loads(kb.META_PATH.read_text(encoding="utf-8"))
    assert meta["modelo"] == kb.config.EMBEDDING_MODEL
    assert [t["secao"] for t in meta["trechos"]] == ["1.1", "2.1"]
    assert indice.textos[1] == "passage: Prazo para devolver. Linha um.\n\nLinha dois."


def test_indice_de_outro_modelo_pede_reindexar(indice, monkeypatch):
    kb.indexar()
    monkeypatch.setattr(kb.config, "EMBEDDING_MODEL", "outro-modelo")
    kb._indice.cache_clear()
    with pytest.raises(RuntimeError, match="kb.py indexar"):
        kb.buscar("x")


def test_buscar_ordena_por_score_e_usa_prefixo_query(indice):
    kb.indexar()
    r = kb.buscar("Qual o prazo?", k=2)
    assert [(t["secao"], t["score"]) for t in r] == [("2.1", 1.0), ("1.1", 0.0)]
    assert type(r[0]["score"]) is float
    assert indice.textos[-1] == "query: Qual o prazo?"
    assert len(kb.buscar("Qual o prazo?", k=1)) == 1


def test_buscar_sem_indice_lanca_file_not_found(indice):
    with pytest.raises(FileNotFoundError):
        kb.buscar("x")


def test_indexar_sem_documentos_avisa(indice, tmp_path, monkeypatch):
    vazia = tmp_path / "vazia"
    vazia.mkdir()
    monkeypatch.setattr(kb.config, "DATASET_DIR", vazia)
    with pytest.raises(FileNotFoundError, match="baixar_kb"):
        kb.indexar()
