"""Lab 2 · Partes 2 e 3: chunking estrutural, parent_child e as métricas de uma pergunta."""

import pytest

import chunkers
import comparar
import metricas

LONGA = " ".join(f"Frase número {i} da regra longa." for i in range(1, 31))  # 30 frases, 180 palavras

DOC = f"""# Política de Teste

- Documento: quantum_teste.md
- Categoria: devolucao
- Versão: 3.2
- Vigência: 2026-01-01

## 1.1 Curta

Uma regra curta.

## 2.1 Longa demais

{LONGA}
"""

CAMINHO_LONGA = "Política de Teste › 2.1 Longa demais"


@pytest.fixture
def pastas(tmp_path):
    (tmp_path / "quantum_teste.md").write_text(DOC, encoding="utf-8")
    return [tmp_path]


def test_structural_poe_o_caminho_na_frente_de_cada_chunk(pastas):
    chunks = chunkers.structural(max_palavras=120, pastas=pastas)
    assert chunks[0]["texto"] == "Política de Teste › 1.1 Curta\nUma regra curta."
    assert all(c["texto"].startswith(c["caminho"] + "\n") for c in chunks)


def test_structural_divide_secao_longa_sem_cortar_frase_nem_perder_palavra(pastas):
    longos = [c for c in chunkers.structural(max_palavras=120, pastas=pastas) if c["secao"] == "2.1"]
    corpos = [c["texto"].removeprefix(CAMINHO_LONGA + "\n") for c in longos]
    assert len(longos) == 2
    assert all(len(t.split()) <= 120 and t.endswith(".") for t in corpos)
    assert " ".join(corpos) == LONGA
    assert {c["versao"] for c in longos} == {"3.2"} and {c["status"] for c in longos} == {"vigente"}


def test_structural_passa_nas_checagens_da_base_real():
    checagens, n = chunkers.verificar_structural()
    assert n > 0 and [m for ok, m in checagens if not ok] == []


def test_parent_child_leva_a_secao_inteira_como_pai(pastas):
    filhos = [c for c in chunkers.parent_child(max_filho=40, pastas=pastas) if c["secao"] == "2.1"]
    assert len(filhos) >= 5
    assert all(len(c["texto"].removeprefix(CAMINHO_LONGA + "\n").split()) <= 40 for c in filhos)
    assert {c["texto_pai"] for c in filhos} == {f"{CAMINHO_LONGA}\n{LONGA}"}


PERGUNTA = {"id": "t", "tem_resposta": True, "doc_esperado": "a.md", "secao_esperada": "1.1",
            "evidencia": "trinta dias", "armadilha": "versao"}


def _r(texto, status="vigente", doc="a.md", **extra):
    return {"doc": doc, "secao": "1.1", "texto": texto, "status": status, "score": 0.5, **extra}


def test_medir_evidencia_na_segunda_posicao_com_um_substituido():
    resultados = [_r("sete dias", "substituido"), _r("trinta dias corridos"), _r("outro", doc="b.md"), _r("fora", doc="b.md")]
    m = comparar.medir(resultados, PERGUNTA)
    assert m == {"posicao": 2, "hit3": True, "rr": 0.5, "desatualizados": 1,
                 "tokens": metricas.tokens(["sete dias", "trinta dias corridos", "outro"])}


def test_medir_sem_chunk_certo():
    m = comparar.medir([_r("nada", doc="b.md")] * 4, PERGUNTA)
    assert (m["posicao"], m["hit3"], m["rr"], m["desatualizados"]) == (None, False, 0.0, 0)


def test_medir_evidencia_fora_do_top3_nao_conta_no_hit3():
    resultados = [_r("x", doc="b.md"), _r("y", doc="b.md"), _r("z", doc="b.md"), _r("trinta dias")]
    m = comparar.medir(resultados, PERGUNTA)
    assert (m["posicao"], m["hit3"], m["rr"]) == (4, False, 0.25)


def test_medir_conta_o_pai_repetido_uma_vez_e_aceita_trecho_sem_status():
    pai = "a seção inteira com trinta dias"
    resultados = [{"doc": "a.md", "secao": "1.1", "texto": "filho 1", "texto_pai": pai, "score": 0.9},
                  {"doc": "a.md", "secao": "1.1", "texto": "filho 2", "texto_pai": pai, "score": 0.8}]
    m = comparar.medir(resultados, PERGUNTA)
    assert m["tokens"] == metricas.tokens([pai]) and m["desatualizados"] == 0
