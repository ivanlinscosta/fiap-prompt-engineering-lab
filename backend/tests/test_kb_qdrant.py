"""Agente v2 no Qdrant (Aula 03 · Lab 1 · Partes 1 e 2), com Qdrant em memória e um modelo falso."""

import re
import uuid

import numpy as np
import pytest

pytest.importorskip("qdrant_client")
from qdrant_client import QdrantClient, models  # noqa: E402

import config  # noqa: E402
import kb_qdrant  # noqa: E402

COLECAO = "teste_kb"


class ModeloFalso:
    """Bag of words com hash em 384 dimensões: textos com palavras em comum ficam parecidos."""

    def __init__(self):
        self.textos = []

    def encode(self, textos, normalize_embeddings=False):
        self.textos.extend(textos)
        saida = np.zeros((len(textos), kb_qdrant.DIMENSAO), dtype=np.float32)
        for i, t in enumerate(textos):
            corpo = t.split(": ", 1)[1]
            for palavra in re.findall(r"\w+", corpo.lower()):
                saida[i, sum(map(ord, palavra)) % kb_qdrant.DIMENSAO] += 1.0
            saida[i] /= np.linalg.norm(saida[i]) or 1.0
        return saida


class ClienteEspiao:
    """O QdrantClient em memória, anotando os índices de payload pedidos."""

    def __init__(self):
        self._cl = QdrantClient(":memory:")
        self.indices = []

    def create_payload_index(self, collection_name, field_name, field_schema=None, **kw):
        self.indices.append((collection_name, field_name, field_schema))
        return self._cl.create_payload_index(collection_name, field_name=field_name, field_schema=field_schema, **kw)

    def __getattr__(self, nome):
        return getattr(self._cl, nome)


@pytest.fixture
def qdrant(monkeypatch):
    cl, modelo = ClienteEspiao(), ModeloFalso()
    monkeypatch.setattr(kb_qdrant, "cliente", lambda: cl)
    monkeypatch.setattr(kb_qdrant, "modelo", lambda: modelo)
    return cl, modelo


def _chunk(secao, texto, versao="3.2", status="vigente", posicao=0, **extra):
    return {
        "doc": "quantum_returns.md", "secao": secao, "titulo": f"Título {secao}",
        "caminho": f"Política › {secao} Título {secao}", "categoria": "devolucao",
        "versao": versao, "vigencia": "2026-01-01", "status": status,
        "estrategia": "secao", "posicao": posicao, "texto": texto, **extra,
    }


CHUNKS = [
    _chunk("3.1", "devolver produto arrependimento em até 30 dias corridos", posicao=0),
    _chunk("3.2", "como solicitar a devolução pelo aplicativo", posicao=1),
    _chunk("3.3", "fones abertos não podem ser devolvidos", posicao=2),
    _chunk("3.1", "devolver produto arrependimento em até 7 dias corridos", versao="2.0", status="substituido", posicao=0),
]


def test_criar_colecao_usa_384_dimensoes_cosseno_e_indices_de_payload(qdrant):
    cl, _ = qdrant
    kb_qdrant.criar_colecao(COLECAO)

    vetores = cl.get_collection(COLECAO).config.params.vectors
    assert vetores.size == 384
    assert vetores.distance == models.Distance.COSINE
    assert [(c, f) for c, f, _ in cl.indices] == [(COLECAO, "status"), (COLECAO, "doc"), (COLECAO, "categoria")]
    assert all(schema == models.PayloadSchemaType.KEYWORD for _, _, schema in cl.indices)


def test_criar_colecao_com_recriar_apaga_os_pontos(qdrant):
    kb_qdrant.criar_colecao(COLECAO)
    kb_qdrant.indexar(CHUNKS, COLECAO)
    kb_qdrant.criar_colecao(COLECAO, recriar=True)
    assert kb_qdrant.contar(COLECAO) == 0


def test_recriar_esvazia_a_colecao_tambem_no_qdrant_em_disco(tmp_path, monkeypatch):
    """No Windows, o Qdrant local não consegue apagar o storage.sqlite aberto: recriar trazia os pontos de volta."""
    cl = QdrantClient(path=str(tmp_path / "qdrant"))
    monkeypatch.setattr(kb_qdrant, "cliente", lambda: cl)
    monkeypatch.setattr(kb_qdrant, "modelo", ModeloFalso)
    try:
        kb_qdrant.criar_colecao(COLECAO)
        kb_qdrant.indexar(CHUNKS, COLECAO)
        kb_qdrant.criar_colecao(COLECAO, recriar=True)
        assert kb_qdrant.contar(COLECAO) == 0
    finally:
        cl.close()


def test_indexar_grava_payload_completo_com_id_uuid5_e_prefixo_passage(qdrant):
    cl, modelo = qdrant
    kb_qdrant.criar_colecao(COLECAO)

    assert kb_qdrant.indexar(CHUNKS, COLECAO) == 4

    assert modelo.textos == [f"passage: {c['texto']}" for c in CHUNKS]
    pontos, _ = cl.scroll(COLECAO, limit=10, with_payload=True)
    por_id = {str(p.id): p.payload for p in pontos}
    for c in CHUNKS:
        chave = f"{c['doc']}|{c['versao']}|{c['secao']}|{c['estrategia']}|{c['posicao']}"
        payload = por_id[str(uuid.uuid5(kb_qdrant.NAMESPACE, chave))]
        assert set(kb_qdrant.CAMPOS_PAYLOAD) <= set(payload)
        assert payload["modelo_embedding"] == config.EMBEDDING_MODEL
        assert payload["status"] == c["status"] and payload["texto"] == c["texto"]


def test_indexar_duas_vezes_nao_duplica_pontos(qdrant):
    kb_qdrant.criar_colecao(COLECAO)
    kb_qdrant.indexar(CHUNKS, COLECAO)
    kb_qdrant.indexar(CHUNKS, COLECAO)
    assert kb_qdrant.contar(COLECAO) == len(CHUNKS)


def test_indexar_copia_texto_pai_quando_existe(qdrant):
    cl, _ = qdrant
    kb_qdrant.criar_colecao(COLECAO)
    kb_qdrant.indexar([_chunk("3.1", "filho", texto_pai="a seção inteira")], COLECAO)
    (ponto,), _ = cl.scroll(COLECAO, limit=1, with_payload=True)
    assert ponto.payload["texto_pai"] == "a seção inteira"


def test_indexar_sem_chunks_avisa(qdrant):
    with pytest.raises(ValueError):
        kb_qdrant.indexar([], COLECAO)


PERGUNTA = "Quantos dias tenho para devolver o produto por arrependimento?"


def test_buscar_com_filtro_devolve_k_trechos_vigentes_em_ordem_de_score(qdrant):
    _, modelo = qdrant
    kb_qdrant.criar_colecao(COLECAO)
    kb_qdrant.indexar(CHUNKS, COLECAO)
    modelo.textos.clear()

    achados = kb_qdrant.buscar(PERGUNTA, k=3, colecao=COLECAO)

    assert modelo.textos == [f"query: {PERGUNTA}"]
    assert len(achados) == 3
    assert all(t["status"] == "vigente" for t in achados)
    assert (achados[0]["versao"], achados[0]["secao"]) == ("3.2", "3.1")
    scores = [t["score"] for t in achados]
    assert scores == sorted(scores, reverse=True) and all(isinstance(s, float) for s in scores)


def test_buscar_sem_filtro_traz_a_versao_substituida(qdrant):
    kb_qdrant.criar_colecao(COLECAO)
    kb_qdrant.indexar(CHUNKS, COLECAO)
    achados = kb_qdrant.buscar(PERGUNTA, k=4, filtro_vigente=False, colecao=COLECAO)
    assert "substituido" in {t["status"] for t in achados}


def test_buscar_usa_o_top_k_do_config(qdrant, monkeypatch):
    monkeypatch.setattr(config, "KB_TOP_K", 2)
    kb_qdrant.criar_colecao(COLECAO)
    kb_qdrant.indexar(CHUNKS, COLECAO)
    assert len(kb_qdrant.buscar(PERGUNTA, colecao=COLECAO)) == 2


def test_buscar_recusa_colecao_de_outro_modelo(qdrant):
    cl, _ = qdrant
    kb_qdrant.criar_colecao(COLECAO)
    kb_qdrant.indexar(CHUNKS, COLECAO)
    cl.set_payload(COLECAO, payload={"modelo_embedding": "outro/modelo"}, points=models.FilterSelector(filter=models.Filter()))
    with pytest.raises(RuntimeError, match="indexar"):
        kb_qdrant.buscar(PERGUNTA, colecao=COLECAO)
