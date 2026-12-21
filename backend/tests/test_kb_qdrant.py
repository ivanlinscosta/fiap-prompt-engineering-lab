from types import SimpleNamespace

import kb_qdrant


class Vetor:
    def tolist(self):
        return [0.1, 0.2, 0.3]


class Modelo:
    def __init__(self):
        self.argumentos = None

    def encode(self, texto, normalize_embeddings):
        self.argumentos = (texto, normalize_embeddings)
        return Vetor()


class Cliente:
    def __init__(self, pontos):
        self.pontos = pontos
        self.argumentos = None

    def query_points(self, **argumentos):
        self.argumentos = argumentos
        return SimpleNamespace(points=self.pontos)


def executar_busca(filtro_vigente, monkeypatch):
    ponto = SimpleNamespace(payload={"doc": "politica.md"}, score=0.87)
    modelo = Modelo()
    cliente = Cliente([ponto])
    modelos_conferidos = []
    monkeypatch.setattr(kb_qdrant, "modelo", lambda: modelo)
    monkeypatch.setattr(kb_qdrant, "cliente", lambda: cliente)
    monkeypatch.setattr(
        kb_qdrant,
        "_conferir_modelo",
        lambda pontos, colecao: modelos_conferidos.append((pontos, colecao)),
    )

    resultados = kb_qdrant.buscar("pergunta de teste", k=2, filtro_vigente=filtro_vigente)

    assert modelo.argumentos == ("query: pergunta de teste", True)
    assert cliente.argumentos["query"] == [0.1, 0.2, 0.3]
    assert cliente.argumentos["limit"] == 2
    assert cliente.argumentos["with_payload"] is True
    assert modelos_conferidos == [([ponto], kb_qdrant.config.QDRANT_COLECAO)]
    assert resultados == [{"doc": "politica.md", "score": 0.87}]
    return cliente.argumentos["query_filter"]


def test_buscar_filtra_apenas_documentos_vigentes(monkeypatch):
    from qdrant_client import models

    filtro = executar_busca(True, monkeypatch)

    assert filtro == models.Filter(
        must=[
            models.FieldCondition(
                key="status",
                match=models.MatchValue(value="vigente"),
            )
        ]
    )


def test_buscar_sem_filtro_envia_none(monkeypatch):
    assert executar_busca(False, monkeypatch) is None


def test_criar_colecao_recriar_limpa_pontos_local(tmp_path, monkeypatch):
    monkeypatch.setattr(kb_qdrant.config, "QDRANT_PATH", tmp_path)
    monkeypatch.setattr(kb_qdrant.config, "QDRANT_URL", None)
    kb_qdrant.cliente.cache_clear()
    try:
        kb_qdrant.criar_colecao("teste_recriar")
        primeiro = kb_qdrant.cliente()
        from qdrant_client import models

        primeiro.upsert(
            "teste_recriar",
            [models.PointStruct(id=1, vector=[0.1] * kb_qdrant.DIMENSAO, payload={"doc": "teste"})],
        )
        assert primeiro.count("teste_recriar", exact=True).count == 1

        kb_qdrant.criar_colecao("teste_recriar", recriar=True)

        assert kb_qdrant.contar("teste_recriar") == 0
    finally:
        kb_qdrant.cliente().close()
        kb_qdrant.cliente.cache_clear()
