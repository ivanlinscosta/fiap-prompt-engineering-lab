import sys
import uuid
from types import SimpleNamespace

import kb_qdrant


class _Vector:
    def __init__(self, values):
        self.values = values

    def tolist(self):
        return self.values


class _Point:
    def __init__(self, **kwargs):
        self.__dict__.update(kwargs)


def _install_qdrant_models(monkeypatch):
    models = SimpleNamespace(
        Distance=SimpleNamespace(COSINE="cosine"),
        PayloadSchemaType=SimpleNamespace(KEYWORD="keyword"),
        VectorParams=lambda **kwargs: SimpleNamespace(**kwargs),
        Filter=lambda **kwargs: SimpleNamespace(**kwargs),
        FieldCondition=lambda **kwargs: SimpleNamespace(**kwargs),
        MatchValue=lambda **kwargs: SimpleNamespace(**kwargs),
        PointStruct=_Point,
    )
    monkeypatch.setitem(sys.modules, "qdrant_client", SimpleNamespace(models=models))
    return models


def test_criar_colecao_usa_cosine_384_e_indices_keyword(monkeypatch):
    _install_qdrant_models(monkeypatch)

    class Client:
        def __init__(self):
            self.collection = None
            self.indices = []

        def collection_exists(self, collection_name):
            return False

        def create_collection(self, **kwargs):
            self.collection = kwargs

        def create_payload_index(self, **kwargs):
            self.indices.append(kwargs)

    client = Client()
    monkeypatch.setattr(kb_qdrant, "cliente", lambda: client)

    kb_qdrant.criar_colecao("test_collection")

    assert client.collection["collection_name"] == "test_collection"
    assert client.collection["vectors_config"].size == 384
    assert client.collection["vectors_config"].distance == "cosine"
    assert [index["field_name"] for index in client.indices] == list(kb_qdrant.CAMPOS_INDICE)
    assert all(index["field_schema"] == "keyword" for index in client.indices)


def test_indexar_upserts_payloads_com_ids_estaveis_e_prefixo(monkeypatch):
    _install_qdrant_models(monkeypatch)
    chunks = []
    for posicao in range(2):
        chunks.append(
            {
                **{campo: f"valor-{campo}-{posicao}" for campo in kb_qdrant.CAMPOS_PAYLOAD},
                "texto": f"texto {posicao}",
                "modelo_embedding": "modelo-antigo",
                "posicao": posicao,
            }
        )
    chunks[1]["texto_pai"] = "texto pai"

    class Model:
        def encode(self, texts, normalize_embeddings):
            assert texts == ["passage: texto 0", "passage: texto 1"]
            assert normalize_embeddings is True
            return [_Vector([0.1, 0.2]), _Vector([0.3, 0.4])]

    class Client:
        def __init__(self):
            self.calls = []

        def upsert(self, **kwargs):
            self.calls.append(kwargs)

    client = Client()
    monkeypatch.setattr(kb_qdrant, "modelo", lambda: Model())
    monkeypatch.setattr(kb_qdrant, "cliente", lambda: client)

    count = kb_qdrant.indexar(chunks, "test_collection")

    assert count == 2
    assert len(client.calls) == 1
    assert client.calls[0]["collection_name"] == "test_collection"
    points = client.calls[0]["points"]
    assert [point.vector for point in points] == [[0.1, 0.2], [0.3, 0.4]]
    for chunk, point in zip(chunks, points):
        key = (
            f"{chunk['doc']}|{chunk['versao']}|{chunk['secao']}|"
            f"{chunk['estrategia']}|{chunk['posicao']}"
        )
        assert point.id == str(uuid.uuid5(kb_qdrant.NAMESPACE, key))
        assert point.payload["modelo_embedding"] == kb_qdrant.config.EMBEDDING_MODEL
        assert all(point.payload[campo] == chunk[campo] for campo in kb_qdrant.CAMPOS_PAYLOAD if campo != "modelo_embedding")
    assert "texto_pai" not in points[0].payload
    assert points[1].payload["texto_pai"] == "texto pai"


def test_indexar_rejeita_contagem_incorreta_de_embeddings(monkeypatch):
    _install_qdrant_models(monkeypatch)
    chunks = [
        {
            **{campo: f"valor-{campo}" for campo in kb_qdrant.CAMPOS_PAYLOAD},
            "texto": "texto",
        }
    ]

    class Model:
        def encode(self, texts, normalize_embeddings):
            return []

    monkeypatch.setattr(kb_qdrant, "modelo", lambda: Model())
    monkeypatch.setattr(
        kb_qdrant,
        "cliente",
        lambda: (_ for _ in ()).throw(AssertionError("upsert should not be called")),
    )

    try:
        kb_qdrant.indexar(chunks)
    except RuntimeError as error:
        assert "0 vetores para 1 chunks" in str(error)
    else:
        raise AssertionError("indexar should reject a missing embedding")


def test_buscar_usa_prefixo_normalizacao_filtro_opcional_e_payload(monkeypatch):
    _install_qdrant_models(monkeypatch)

    class Model:
        def __init__(self):
            self.inputs = []

        def encode(self, text, normalize_embeddings):
            self.inputs.append(text)
            assert normalize_embeddings is True
            return _Vector([0.5, 0.6])

    class Client:
        def __init__(self):
            self.calls = []

        def query_points(self, **kwargs):
            self.calls.append(kwargs)
            return SimpleNamespace(
                points=[
                    SimpleNamespace(
                        payload={
                            "doc": "quantum_faq.md",
                            "status": "vigente",
                            "modelo_embedding": kb_qdrant.config.EMBEDDING_MODEL,
                        },
                        score=0.87,
                    )
                ]
            )

    model = Model()
    client = Client()
    monkeypatch.setattr(kb_qdrant, "modelo", lambda: model)
    monkeypatch.setattr(kb_qdrant, "cliente", lambda: client)

    filtered = kb_qdrant.buscar("pergunta de teste", k=2, colecao="test_collection")
    unfiltered = kb_qdrant.buscar(
        "pergunta de teste",
        k=2,
        filtro_vigente=False,
        colecao="test_collection",
    )

    assert model.inputs == ["query: pergunta de teste", "query: pergunta de teste"]
    assert len(client.calls) == 2
    first, second = client.calls
    assert first["collection_name"] == "test_collection"
    assert first["query"] == [0.5, 0.6]
    assert first["query_filter"].must[0].key == "status"
    assert first["query_filter"].must[0].match.value == "vigente"
    assert second["query_filter"] is None
    assert all(call["limit"] == 2 and call["with_payload"] is True for call in client.calls)
    assert filtered == [
        {
            "doc": "quantum_faq.md",
            "status": "vigente",
            "modelo_embedding": kb_qdrant.config.EMBEDDING_MODEL,
            "score": 0.87,
        }
    ]
    assert unfiltered == filtered


def test_buscar_rejeita_colecao_indexada_com_outro_modelo(monkeypatch):
    _install_qdrant_models(monkeypatch)

    class Model:
        def encode(self, text, normalize_embeddings):
            return _Vector([0.5, 0.6])

    class Client:
        def query_points(self, **kwargs):
            return SimpleNamespace(
                points=[
                    SimpleNamespace(
                        payload={"modelo_embedding": "outro-modelo"},
                        score=0.87,
                    )
                ]
            )

    monkeypatch.setattr(kb_qdrant, "modelo", lambda: Model())
    monkeypatch.setattr(kb_qdrant, "cliente", lambda: Client())

    try:
        kb_qdrant.buscar("pergunta de teste")
    except RuntimeError as error:
        assert "indexada com outro-modelo" in str(error)
    else:
        raise AssertionError("buscar should reject a collection indexed with another model")
