import comparar


def test_medir_calcula_metricas_e_deduplica_contexto_parent_child():
    resultados = [
        {"doc": "outro.md", "secao": "1.1", "texto": "filho A", "texto_pai": "contexto pai"},
        {"doc": "alvo.md", "secao": "2.1", "texto": "filho B", "texto_pai": "contexto pai"},
        {"doc": "antigo.md", "secao": "1.1", "texto": "trecho antigo", "status": "substituido"},
    ]
    pergunta = {"tem_resposta": True, "doc_esperado": "alvo.md", "secao_esperada": "2.1"}

    resultado = comparar.medir(resultados, pergunta)

    assert resultado == {
        "posicao": 2,
        "hit3": True,
        "rr": 0.5,
        "tokens": comparar.metricas.tokens(["contexto pai", "trecho antigo"]),
        "desatualizados": 1,
    }


def test_medir_preserva_rr_quando_evidencia_fica_depois_do_top3():
    resultados = [
        {"doc": "outro1.md", "secao": "1.1", "texto": "primeiro"},
        {"doc": "outro2.md", "secao": "1.1", "texto": "segundo"},
        {"doc": "antigo.md", "secao": "1.1", "texto": "terceiro", "status": "substituido"},
        {"doc": "alvo.md", "secao": "2.1", "texto": "quarto"},
    ]
    pergunta = {"tem_resposta": True, "doc_esperado": "alvo.md", "secao_esperada": "2.1"}

    resultado = comparar.medir(resultados, pergunta)

    assert resultado == {
        "posicao": 4,
        "hit3": False,
        "rr": 0.25,
        "tokens": comparar.metricas.tokens(["primeiro", "segundo", "terceiro"]),
        "desatualizados": 1,
    }


def test_medir_retorna_metricas_vazias_sem_resultados():
    resultado = comparar.medir([], {"tem_resposta": True})

    assert resultado == {
        "posicao": None,
        "hit3": False,
        "rr": 0,
        "tokens": 0,
        "desatualizados": 0,
    }
