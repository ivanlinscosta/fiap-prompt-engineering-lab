"""Rotas da página "Agente v3" do front (Aula 04). Completo: não faz parte dos labs.

A página mostra o que o grupo está construindo na Aula 04: o progresso dos TODOs (verde só quando o
código funciona), o Raio-X do v2, as quatro buscas lado a lado, a comparação v2 × v3, a calibração do
limiar na escala do reranker, o golden set, a calibração do juiz e a regressão v2 × v3.

Tudo roda dentro do uvicorn e usa a mesma trava do Qdrant da página Agente v2 (lab_api._trava).
As dependências (qdrant-client, rank-bm25, sentence-transformers) são importadas dentro das funções.
"""

import inspect
import json
import re
import time

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

import config
import metricas
from lab_api import _qdrant, _trava

router = APIRouter(prefix="/api/lab/v3", tags=["agente v3"])

RESULTADOS = metricas.BASE_DIR / "results"
PLACAR = RESULTADOS / "placar_v3.md"
K_LISTA = 10  # quantos itens cada coluna da busca mostra


# ---------------------------------------------------------------- utilidades


def _todo(funcao) -> bool:
    """A função ainda tem o raise NotImplementedError do TODO da Aula 04?"""
    return 'raise NotImplementedError("Aula 04' in inspect.getsource(funcao)


def _passo(id_: str, etapa: str, titulo: str, status: str, detalhe: str, aba: str) -> dict:
    return {"id": id_, "etapa": etapa, "titulo": titulo, "status": status, "detalhe": detalhe, "aba": aba}


def _ler(nome: str) -> dict | None:
    arquivo = RESULTADOS / nome
    return json.loads(arquivo.read_text(encoding="utf-8")) if arquivo.exists() else None


def _checagens(verificar) -> tuple[str, str]:
    """Roda um verificar() que devolve [(ok, mensagem)] e traduz em (status, detalhe)."""
    try:
        checagens = verificar()
    except NotImplementedError as erro:
        msg = str(erro)
        if "Aula 03" in msg:
            return "todo", f"Termine a Aula 03 antes: {msg}"
        return "todo", msg
    except ImportError as erro:
        return "erro", f"Dependência ausente ({erro.name}). Rode: pip install -r requirements-lab4.txt"
    except Exception as erro:  # é o código do grupo: o erro vira a mensagem da etapa
        return "erro", f"{type(erro).__name__}: {erro}"
    falhas = [m for ok, m in checagens if not ok]
    if falhas:
        return "erro", f"Falhou: {falhas[0]}" + (f" (e mais {len(falhas) - 1})" if len(falhas) > 1 else "")
    return "ok", f"{len(checagens)} checagens ok"


def _modelo_reranker_baixado() -> bool:
    try:
        import reranker
        from huggingface_hub import try_to_load_from_cache

        return isinstance(try_to_load_from_cache(reranker.MODELO, "config.json"), str)
    except Exception:
        return False


# ---------------------------------------------------------------- progresso: verde = funciona


def _verificar_reranker() -> tuple[str, str]:
    import reranker

    if _todo(reranker.reordenar):
        return "todo", "reranker.reordenar(): pares (pergunta, texto), predict e o score do reranker em \"score\""
    if not _modelo_reranker_baixado():
        return "pendente", f"Código pronto. Baixe o modelo no terminal (uma vez, ~470 MB): python reranker.py \"teste\""
    pergunta = "Qual a franquia por acionamento do Quantum Care Plus?"
    candidatos = [
        {"doc": "x.md", "secao": "9.9", "texto": "Entregas em capitais são feitas em até 2 dias úteis.", "score": 0.9},
        {"doc": "quantum_care.md", "secao": "2.1",
         "texto": "Quantum Care Plus | 24 meses | sim | não | R$ 150,00 de franquia por acionamento", "score": 0.1},
    ]
    copia = [dict(c) for c in candidatos]
    try:
        saida = reranker.reordenar(pergunta, candidatos)
    except Exception as erro:
        return "erro", f"{type(erro).__name__}: {erro}"
    if candidatos != copia:
        return "erro", "reordenar() alterou os dicionários recebidos: devolva cópias ({**c, ...})."
    if reranker.reordenar(pergunta, []) != []:
        return "erro", "Lista vazia deve devolver lista vazia."
    if len(saida) != 2 or saida[0].get("doc") != "quantum_care.md":
        return "erro", "O trecho que responde à pergunta não ficou em 1º: a ordem é pelo score do reranker, do maior para o menor?"
    if any(t.get("score") != t.get("score_rerank") or "score_busca" not in t for t in saida):
        return "erro", "Cada item precisa de \"score\" = \"score_rerank\" (o do reranker) e de \"score_busca\" (o antigo)."
    if {t["doc"]: t["score_busca"] for t in saida} != {"x.md": 0.9, "quantum_care.md": 0.1}:
        return "erro", "\"score_busca\" deve guardar o score que o candidato tinha antes."
    ligado = "ligado no agente" if config.KB_BACKEND == "hibrido" else "o agente ainda usa KB_BACKEND=" + config.KB_BACKEND
    return "ok", f"Reordena certo (1º: {saida[0]['score']:.2f}, 2º: {saida[1]['score']:.2f}) · {ligado}"


def _verificar_comparacao() -> tuple[str, str]:
    import comparar

    if _todo(comparar.buscadores_v3):
        return "todo", "comparar.buscadores_v3(): as buscas bm25, hibrido e hibrido_rerank"
    comp, cal = _ler("comparacao_v3.json"), _ler("calibracao_rerank.json")
    falta = []
    if not comp:
        falta.append("rode a comparação (python comparar.py --v3 ou o botão do painel Comparação)")
    if not cal:
        falta.append("calibre na escala do reranker (python calibrar.py --score rerank ou o painel Limiar)")
    if config.KB_BACKEND != "hibrido":
        falta.append("ponha KB_BACKEND=hibrido no .env e reinicie o uvicorn")
    elif cal and 0.5 <= config.KB_LIMIAR <= 1.0 and cal.get("limiar_sugerido", 1) < 0.5:
        falta.append(f"o KB_LIMIAR={config.KB_LIMIAR:.2f} ainda parece o do cosseno (sugerido {cal['limiar_sugerido']})")
    if falta:
        return "pendente", "Falta: " + "; ".join(falta) + "."
    return "ok", f"Comparado em {comp['gerado_em']} · KB_LIMIAR={config.KB_LIMIAR:.2f} (sugerido {cal['limiar_sugerido']})"


def _estado_golden() -> dict:
    """As perguntas do golden_v3.json com o estado de cada uma e o resultado da validação."""
    todas = json.loads(metricas.GOLDEN.read_text(encoding="utf-8"))
    itens = []
    for p in todas:
        branco = not p.get("pergunta", "").strip()
        itens.append({
            "id": p.get("id", "?"), "pergunta": p.get("pergunta", ""), "armadilha": p.get("armadilha", ""),
            "origem": p.get("origem", ""), "evidencia": p.get("evidencia", {}),
            "fato_esperado": p.get("fato_esperado", []), "fato_proibido": p.get("fato_proibido", []),
            "needs_human_esperado": p.get("needs_human_esperado"), "revisado_por": p.get("revisado_por", ""),
            "estado": "a fazer" if branco else ("falta revisar" if "_todo" in p or not p.get("revisado_por") else "pronta"),
            "todo": p.get("_todo", ""),
        })
    erro = None
    try:
        metricas.carregar_golden(avisar=False)
    except SystemExit as e:  # carregar_golden usa sys.exit com a mensagem do problema
        erro = str(e.code)
    return {"total": len(itens), "prontas": sum(i["estado"] == "pronta" for i in itens), "erro": erro, "itens": itens}


def _verificar_golden() -> tuple[str, str]:
    g = _estado_golden()
    if g["erro"]:
        return "erro", g["erro"]
    faltam = [i["id"] for i in g["itens"] if i["estado"] != "pronta"]
    if faltam:
        return "todo", f"{g['prontas']} de {g['total']} prontas. Faltam: {', '.join(faltam)} (pergunta, gabarito e revisado_por, sem _todo)."
    return "ok", f"{g['total']} perguntas revisadas"


def _verificar_juiz() -> tuple[str, str]:
    import juiz

    falta = []
    if "TODO [Aula 04" in juiz.PROMPT.read_text(encoding="utf-8"):
        falta.append("rubrica em prompts/juiz_v1.md")
    falta += [f"juiz.{f.__name__}()" for f in (juiz.julgar, juiz.concordancia) if _todo(f)]
    if falta:
        return "todo", "Falta: " + "; ".join(falta)
    status, detalhe = _checagens(juiz.verificar)
    if status != "ok":
        return status, detalhe
    cal = _ler("juiz_calibracao.json")
    if not cal:
        return "pendente", "Código pronto. Rode python juiz.py calibrar --amostra 10 e preencham as notas do grupo."
    if "concordancia" not in cal:
        return "pendente", "Amostra criada. Preencham nota_grupo em results/juiz_calibracao.json e rodem python juiz.py calibrar de novo."
    c = cal["concordancia"]
    menor = min(c[k]["exata"] for k in juiz.CRITERIOS)
    texto = f"fidelidade {c['fidelidade']['exata']:.2f} · relevância {c['relevancia']['exata']:.2f}"
    if menor < juiz.CONCORDANCIA_MINIMA:
        return "pendente", f"Concordância {texto}: abaixo de {juiz.CONCORDANCIA_MINIMA:.2f}. Ajustem a rubrica e calibrem de novo."
    return "ok", f"Concordância {texto}"


def _verificar_regressao() -> tuple[str, str]:
    import regressao

    if _todo(regressao.comparar_versoes):
        return "todo", "regressao.comparar_versoes(): deltas, tolerâncias, fato proibido e perguntas que pioraram"
    status, detalhe = _checagens(regressao.verificar)
    if status != "ok":
        return status, detalhe
    base, nova = _ler("metricas_v2.json"), _ler("metricas_v3.json")
    if not (base and nova):
        return "pendente", "Código pronto. Meça as duas versões no golden: avaliar_respostas.py --salvar results/metricas_v2.json e metricas_v3.json."
    r = regressao.comparar_versoes(base, nova)
    return "ok", ("BLOQUEADO: " + "; ".join(r["motivos"])) if r["bloqueia"] else "LIBERADO: o v3 não piorou além das tolerâncias"


def _verificar_placar() -> tuple[str, str]:
    texto = PLACAR.read_text(encoding="utf-8") if PLACAR.exists() else ""
    if not re.search(r"^- \[[xX]\]", texto, re.M):
        return "pendente", "Preencham results/placar_v3.md e marquem a decisão do grupo ([x])."
    return "ok", "Decisão registrada no placar"


@router.get("/progresso")
def progresso() -> dict:
    import kb_bm25
    import kb_hibrido

    passos = [
        _passo("l1p1", "Lab 1 · Parte 1", "BM25", *_checagens(kb_bm25.verificar), "busca"),
        _passo("l1p2", "Lab 1 · Parte 2", "Fusão RRF", *_checagens(kb_hibrido.verificar), "busca"),
        _passo("l1p3", "Lab 1 · Parte 3", "Reranker", *_verificar_reranker(), "busca"),
        _passo("l1p4", "Lab 1 · Parte 4", "Comparar e recalibrar", *_verificar_comparacao(), "comparacao"),
        _passo("l2p1", "Lab 2 · Parte 1", "Golden set", *_verificar_golden(), "golden"),
        _passo("l2p2", "Lab 2 · Parte 2", "Juiz calibrado", *_verificar_juiz(), "juiz"),
        _passo("l2p3", "Lab 2 · Parte 3", "Regressão", *_verificar_regressao(), "regressao"),
        _passo("l2p4", "Lab 2 · Parte 4", "Placar v2 × v3", *_verificar_placar(), "regressao"),
    ]
    import reranker

    return {
        "config": {
            "kb_backend": config.KB_BACKEND,
            "kb_top_k": config.KB_TOP_K,
            "kb_limiar": config.KB_LIMIAR,
            "kb_candidatos": config.KB_CANDIDATOS,
            "colecao": config.QDRANT_COLECAO,
            "reranker": reranker.MODELO,
            "reranker_baixado": _modelo_reranker_baixado(),
            "llm": config.LLM_PROVIDER,
        },
        "passos": passos,
    }


# ---------------------------------------------------------------- abertura: Raio-X do v2


@router.get("/raio-x")
def raio_x_do_v2() -> dict:
    import raio_x

    with _trava:
        _qdrant()
        try:
            return raio_x.raio_x_v2()
        except NotImplementedError as erro:
            raise HTTPException(501, f"O v2 do grupo ainda não está completo ({erro}). Termine a Aula 03.")
        except ValueError as erro:
            raise HTTPException(422, f"{erro}. Indexe a coleção {config.QDRANT_COLECAO}.")


# ---------------------------------------------------------------- as quatro buscas lado a lado


class ParametrosBusca(BaseModel):
    pergunta: str = Field(min_length=1, max_length=500)


def _item(t: dict) -> dict:
    campos = ("doc", "secao", "versao", "status", "posicao", "texto", "posicoes", "score_busca")
    return {k: t.get(k) for k in campos if k in t} | {"score": round(float(t["score"]), 4)}


@router.post("/busca")
def busca(p: ParametrosBusca) -> dict:
    """A mesma pergunta no v2, no BM25, na híbrida e na híbrida com reranker. Cada coluna falha sozinha."""
    colunas = []
    with _trava:
        kb_qdrant = _qdrant()
        import kb_bm25
        import kb_hibrido
        import reranker

        hibrida: list[dict] | None = None

        def v2():
            return kb_qdrant.buscar(p.pergunta, k=K_LISTA, filtro_vigente=True)

        def bm25():
            return kb_bm25.buscar(p.pergunta, k=K_LISTA)

        def hibrido():
            nonlocal hibrida
            hibrida = kb_hibrido.buscar(p.pergunta, k=config.KB_CANDIDATOS)
            return hibrida

        def rerank():
            if hibrida is None:
                raise RuntimeError("a busca híbrida falhou: o reranker não tem candidatos")
            if not _modelo_reranker_baixado():
                raise RuntimeError('baixe o modelo no terminal (uma vez, ~470 MB): python reranker.py "teste"')
            return reranker.reordenar(p.pergunta, hibrida)

        for nome, titulo, fn in (("v2", "v2 · vetorial", v2), ("bm25", "BM25 · palavras", bm25),
                                 ("hibrido", "Híbrida · RRF", hibrido), ("hibrido_rerank", "Híbrida + reranker", rerank)):
            coluna = {"nome": nome, "titulo": titulo, "itens": [], "erro": None, "ms": None}
            try:
                inicio = time.perf_counter()
                coluna["itens"] = [_item(t) for t in fn()[:K_LISTA]]
                coluna["ms"] = round((time.perf_counter() - inicio) * 1000, 1)
            except NotImplementedError as erro:
                coluna["erro"] = str(erro)
            except ImportError as erro:
                coluna["erro"] = f"Dependência ausente ({erro.name}). Rode: pip install -r requirements-lab4.txt"
            except Exception as erro:
                coluna["erro"] = f"{type(erro).__name__}: {erro}"
            colunas.append(coluna)
    return {"limiar": config.KB_LIMIAR, "top_k": config.KB_TOP_K, "kb_backend": config.KB_BACKEND, "colunas": colunas}


@router.get("/perguntas")
def perguntas() -> list[dict]:
    """Atalhos do painel Busca: as do Raio-X do v2 e algumas das armadilhas da Aula 03."""
    import raio_x

    return [{"id": p["id"], "pergunta": p["pergunta"], "armadilha": p["armadilha"],
             "esperado": f'{p["doc_esperado"]} · {p["secao_esperada"]}'} for p in raio_x.PERGUNTAS_V2]


# ---------------------------------------------------------------- comparação v2 × v3


@router.get("/comparacao")
def comparacao() -> dict:
    dados = _ler("comparacao_v3.json")
    return {"disponivel": True, **dados} if dados else {"disponivel": False}


@router.post("/comparar")
def comparar_agora() -> dict:
    import comparar

    with _trava:
        _qdrant()
        try:
            dados = comparar.executar_v3(comparar.perguntas_v3())
        except NotImplementedError as erro:
            raise HTTPException(501, str(erro))
    return {"disponivel": True, **dados}


# ---------------------------------------------------------------- limiar na escala do reranker


@router.get("/calibracao")
def calibracao() -> dict:
    """O score do reranker (top-1) de cada pergunta, como o calibrar.py --score rerank. Registra a calibração."""
    import calibrar

    perguntas = metricas.carregar_perguntas(incluir_grupo=True, avisar=False)
    if not _modelo_reranker_baixado():
        raise HTTPException(503, 'Baixe o modelo do reranker no terminal (uma vez, ~470 MB): python reranker.py "teste"')
    itens = []
    with _trava:
        _qdrant()
        try:
            for p in perguntas:
                res = calibrar.buscar_rerank(p["pergunta"], config.QDRANT_COLECAO)[:5]
                if not res:
                    continue
                itens.append({"id": p["id"], "pergunta": p["pergunta"], "armadilha": p["armadilha"],
                              "tem_resposta": bool(p["tem_resposta"]), "score": round(res[0]["score"], 3),
                              "posicao": metricas.posicao(res, p), "top1": f'{res[0]["doc"]} · {res[0]["secao"]}'})
        except NotImplementedError as erro:
            raise HTTPException(501, str(erro))
    com = [i["score"] for i in itens if i["tem_resposta"]]
    sem = [i["score"] for i in itens if not i["tem_resposta"]]
    sugerido = calibrar.melhor_limiar(com, sem) if com and sem else None
    hits = {k: sum(bool(i["posicao"] and i["posicao"] <= k) for i in itens if i["tem_resposta"]) for k in calibrar.KS}
    if sugerido is not None:
        calibrar.registrar(config.QDRANT_COLECAO, True, com, sem, hits, sugerido, "rerank")
    return {"itens": itens, "limiar_atual": config.KB_LIMIAR, "limiar_sugerido": round(sugerido, 3) if sugerido is not None else None,
            "hits": hits, "com_resposta": len(com), "kb_backend": config.KB_BACKEND, "candidatos": config.KB_CANDIDATOS}


# ---------------------------------------------------------------- Lab 2: golden, juiz e regressão


@router.get("/golden")
def golden() -> dict:
    return _estado_golden()


@router.get("/juiz")
def juiz_calibracao() -> dict:
    import juiz

    dados = _ler("juiz_calibracao.json")
    base = {"minimo": juiz.CONCORDANCIA_MINIMA, "temperatura": juiz.TEMPERATURA, "llm": config.LLM_PROVIDER}
    return {"disponivel": True, **base, **dados} if dados else {"disponivel": False, **base}


@router.get("/regressao")
def regressao_v2_v3() -> dict:
    import regressao

    base, nova = _ler("metricas_v2.json"), _ler("metricas_v3.json")
    saida: dict = {"base": base, "nova": nova, "tolerancias": regressao.TOLERANCIAS, "resultado": None, "erro": None}
    if base and nova:
        try:
            saida["resultado"] = regressao.comparar_versoes(base, nova)
        except NotImplementedError as erro:
            saida["erro"] = str(erro)
        except Exception as erro:
            saida["erro"] = f"{type(erro).__name__}: {erro}"
    saida["comparacao"] = _ler("comparacao_v3.json")
    saida["placar"] = _verificar_placar()[0] == "ok"
    return saida
