"""Busca híbrida do agente v3: BM25 + Qdrant, fundidos por RRF (Aula 04 · Lab 1 · Parte 2).

As duas buscas erram em perguntas diferentes: o BM25 (kb_bm25.py) acerta o termo exato e erra a
paráfrase; o Qdrant (kb_qdrant.py) acerta a paráfrase e erra o termo exato. A busca híbrida roda as
duas e junta as listas.

Os scores das duas não são comparáveis: o BM25 vai de 0 a qualquer número, o cosseno fica perto de
0,8 para quase tudo. Somar ou tirar a média deles não faz sentido. O Reciprocal Rank Fusion (RRF) usa
só a POSIÇÃO de cada trecho em cada lista:

    score_rrf(trecho) = soma, em cada lista onde ele aparece, de 1 / (K_RRF + posição)

Com K_RRF = 60, o 1º lugar vale 1/61 = 0,0164 e o 10º vale 1/70 = 0,0143: estar nas DUAS listas
pesa mais do que ser o 1º de uma só.

    chave(trecho)                 -> identidade do trecho nas duas listas (completo)
    rrf(listas, k_rrf)            -> a fusão, sem duplicatas (TODO)
    buscar(pergunta, k=20)        -> BM25 + Qdrant com filtro de vigência + rrf (completo)

CLI:
    python kb_hibrido.py buscar "Quantum Care Plus franquia"
    python kb_hibrido.py buscar "o pedido tá pending faz tempo" --explicar
    python kb_hibrido.py teste            # confere o rrf() desta parte com listas de exemplo

Pare o uvicorn antes (o Qdrant local só aceita um processo por vez).
"""

import argparse
import sys

import config
import kb_bm25

K_RRF = 60  # constante do RRF: amortece a diferença entre as primeiras posições
K_PADRAO = 20  # candidatos de cada lista e da lista fundida

# Os campos do payload que identificam um trecho. São os mesmos do ID uuid5 que o grupo gravou no
# Qdrant na Aula 03 (kb_qdrant.indexar(): f"{doc}|{versao}|{secao}|{estrategia}|{posicao}") e os
# mesmos que chunkers.gerar() preenche para o BM25. "secao" sozinha não serve: o structural divide
# uma seção longa (quantum_care.md 3.1) em vários chunks com a mesma seção.
CAMPOS_CHAVE = ("doc", "versao", "secao", "estrategia", "posicao")


def chave(trecho: dict) -> tuple:
    """O mesmo trecho tem a mesma chave nas duas listas, mesmo com scores e textos de origens diferentes."""
    return tuple(trecho[campo] for campo in CAMPOS_CHAVE)


def rrf(listas: dict[str, list[dict]], k_rrf: int = K_RRF) -> list[dict]:
    """Funde listas já ordenadas (a melhor primeiro) pelo Reciprocal Rank Fusion.

    Recebe as listas pelo nome, ex.: {"bm25": [...], "vetor": [...]}, e devolve UMA lista, sem trechos
    repetidos, do maior para o menor score_rrf. Cada item é o trecho com:

        "score":     o score_rrf (é o campo que o agente compara; o reranker troca depois);
        "score_rrf": o mesmo valor, guardado para o --explicar e para a comparação;
        "posicoes":  a posição (1, 2, 3...) do trecho em cada lista, ou None se não apareceu nela,
                     ex.: {"bm25": 1, "vetor": None}.

    Os scores originais não entram na conta: só a posição.
    """
    # TODO [Aula 04 · Lab 1 · Parte 2] Escreva a fusão:
    #   1. percorra cada lista com enumerate(lista, start=1) e acumule, por chave(t),
    #      1 / (k_rrf + posicao) num dicionário de scores;
    #   2. guarde também, por chave(t), a posição em cada lista (as que faltarem ficam None) e um
    #      exemplar do trecho. Prefira o da lista "vetor" (o payload do Qdrant), se houver;
    #   3. monte a lista final com {**trecho, "score": s, "score_rrf": s, "posicoes": {...}}, tire o
    #      "origem" que o BM25 põe (o trecho agora vem das duas) e ordene do maior para o menor score.
    #   Cada chave aparece UMA vez na saída, mesmo que o trecho esteja nas duas listas.
    # Teste: python kb_hibrido.py teste
    # Alterado GRUPO 3 — Antes: a função apenas levantava NotImplementedError (TODO da Aula 04 · Lab 1 · Parte 2).
    # Foi alterado: implementado o Reciprocal Rank Fusion sobre as posições de cada lista.
    # Por quê: o score do BM25 (0 a dezenas) e o cosseno (~0,8 para tudo) não são comparáveis; somar ou
    #   tirar a média deles daria peso arbitrário a uma das buscas. O RRF usa só a POSIÇÃO, então um
    #   trecho presente nas duas listas sobe naturalmente.
    # Como ficou: para cada lista e posição (a partir de 1) soma-se 1/(k_rrf + posicao) na chave(t) do
    #   trecho; guarda-se a posição em cada lista (None onde não apareceu) e um exemplar do trecho,
    #   preferindo o da lista "vetor" (payload do Qdrant). A saída tem cada chave UMA vez, sem o campo
    #   "origem" do BM25, com score = score_rrf e ordenada do maior para o menor.
    pontos: dict[tuple, float] = {}
    posicoes: dict[tuple, dict] = {}
    exemplares: dict[tuple, dict] = {}
    for nome, lista in listas.items():
        for posicao, trecho in enumerate(lista, start=1):
            c = chave(trecho)
            pontos[c] = pontos.get(c, 0.0) + 1 / (k_rrf + posicao)
            posicoes.setdefault(c, {n: None for n in listas})[nome] = posicao
            if c not in exemplares or nome == "vetor":
                exemplares[c] = trecho
    fundida = []
    for c, s in pontos.items():
        trecho = {k: v for k, v in exemplares[c].items() if k != "origem"}
        fundida.append({**trecho, "score": s, "score_rrf": s, "posicoes": posicoes[c]})
    fundida.sort(key=lambda t: t["score"], reverse=True)
    return fundida


def buscar(pergunta: str, k: int = K_PADRAO, colecao: str = config.QDRANT_COLECAO) -> list[dict]:
    """BM25 e Qdrant (com o filtro de vigência da Aula 03), k candidatos de cada, fundidos pelo RRF.

    Devolve até k trechos fundidos. Nenhum substituído: o Qdrant filtra por status e o BM25 só indexa
    os vigentes.
    """
    import kb_qdrant

    listas = {
        "bm25": kb_bm25.buscar(pergunta, k=k),
        "vetor": kb_qdrant.buscar(pergunta, k=k, filtro_vigente=True, colecao=colecao),
    }
    return rrf(listas)[:k]


# ---------------------------------------------------------------- verificação (Lab 1 · Parte 2)


def _t(doc: str, secao: str, posicao: int = 0) -> dict:
    return {"doc": doc, "versao": "1.0", "secao": secao, "estrategia": "structural", "posicao": posicao,
            "status": "vigente", "texto": f"{doc} {secao}", "score": 0.0}


def verificar() -> list[tuple[bool, str]]:
    """Confere o rrf() com listas de exemplo, sem Qdrant nem BM25. Lança NotImplementedError no TODO."""
    a, b, c, d = _t("a.md", "1.1"), _t("b.md", "2.1"), _t("c.md", "3.1", 0), _t("c.md", "3.1", 1)
    bm25 = [{**a, "score": 9.0, "origem": "bm25"}, {**c, "score": 5.0, "origem": "bm25"}]
    vetor = [{**b, "score": 0.91}, {**a, "score": 0.90}, {**d, "score": 0.85}]
    fundida = rrf({"bm25": bm25, "vetor": vetor})
    chaves = [chave(t) for t in fundida]
    checagens: list[tuple[bool, str]] = []

    def checar(ok: bool, mensagem: str) -> None:
        checagens.append((bool(ok), mensagem))

    checar(len(chaves) == len(set(chaves)) == 4, "nenhum trecho duplicado: 5 entradas nas listas viram 4 trechos")
    checar(chaves and chaves[0] == chave(a), "o trecho que está nas DUAS listas fica em 1º lugar")
    s_a = next((t["score_rrf"] for t in fundida if chave(t) == chave(a)), None)
    checar(s_a is not None and abs(s_a - (1 / 61 + 1 / 62)) < 1e-9, "score_rrf de a = 1/(60+1) + 1/(60+2): só as posições contam")
    checar(any(chave(t) == chave(c) for t in fundida) and any(chave(t) == chave(d) for t in fundida),
           "dois chunks da mesma seção (posições 0 e 1) continuam separados")
    pos_a = next((t.get("posicoes") for t in fundida if chave(t) == chave(a)), None)
    checar(pos_a == {"bm25": 1, "vetor": 2}, "posicoes de a = {'bm25': 1, 'vetor': 2}")
    pos_b = next((t.get("posicoes") for t in fundida if chave(t) == chave(b)), None)
    checar(pos_b == {"bm25": None, "vetor": 1}, "posicoes de b = {'bm25': None, 'vetor': 1}")
    checar(all(t["score"] == t["score_rrf"] for t in fundida), "o campo score é o score_rrf")
    checar(all(x["score"] >= y["score"] for x, y in zip(fundida, fundida[1:])), "ordem decrescente de score")
    checar(all("origem" not in t for t in fundida), "o campo origem do BM25 não sobra no trecho fundido")
    checar(rrf({"bm25": [], "vetor": []}) == [], "listas vazias devolvem lista vazia")
    return checagens


def _cli() -> int:
    parser = argparse.ArgumentParser(description="Busca híbrida (BM25 + Qdrant, RRF)")
    parser.add_argument("--colecao", default=config.QDRANT_COLECAO)
    sub = parser.add_subparsers(dest="comando", required=True)
    p_buscar = sub.add_parser("buscar", help="top-k da busca híbrida")
    p_buscar.add_argument("pergunta")
    p_buscar.add_argument("-k", type=int, default=10)
    p_buscar.add_argument("--explicar", action="store_true", help="mostra a posição de cada trecho nas duas listas")
    sub.add_parser("teste", help="confere o rrf() do Lab 1 · Parte 2")
    args = parser.parse_args()

    try:
        if args.comando == "teste":
            checagens = verificar()
            for ok, mensagem in checagens:
                print(f"{'ok    ' if ok else 'FALHOU'}  {mensagem}")
            falhas = sum(not ok for ok, _ in checagens)
            print("\nTudo certo." if not falhas else f"\n{falhas} falha(s).")
            return 1 if falhas else 0
        resultados = buscar(args.pergunta, k=max(args.k, K_PADRAO), colecao=args.colecao)
        print(f"Híbrida · BM25 + {args.colecao} (status = vigente) · RRF k={K_RRF}\n")
        if args.explicar:
            print(f"{'':4}{'RRF':>8}  {'BM25':>5}  {'vetor':>5}  trecho")
        for pos, t in enumerate(resultados[: args.k], start=1):
            velho = "  [SUBSTITUÍDO]" if t["status"] != "vigente" else ""
            if args.explicar:
                p = t.get("posicoes", {})
                fmt = lambda x: f"{x:>5}" if x else "    —"  # noqa: E731
                print(f"{pos:>2}. {t['score_rrf']:8.4f}  {fmt(p.get('bm25'))}  {fmt(p.get('vetor'))}  "
                      f"{t['doc']} v{t['versao']} · {t['secao']} (posição {t['posicao']}){velho}")
            else:
                print(f"{pos}. {t['score_rrf']:.4f}  {t['doc']} v{t['versao']} · {t['secao']}{velho}")
                print(f"   {t['texto'][:160].strip().replace(chr(10), ' · ')}...")
        if args.explicar:
            print("\nBM25 e vetor: posição do trecho em cada lista (— = não apareceu entre os "
                  f"{max(args.k, K_PADRAO)} primeiros). RRF = soma de 1/({K_RRF} + posição).")
    except NotImplementedError as erro:
        print(f"Ainda não implementado. {erro}")
        return 1
    except ImportError as erro:
        print(f"Dependência ausente ({erro.name}). Rode: pip install -r requirements-lab4.txt")
        return 1
    except RuntimeError as erro:
        if "already accessed" in str(erro):
            print("A pasta do Qdrant está em uso por outro processo (o uvicorn?). Pare o servidor ou use QDRANT_URL.")
            return 1
        raise
    return 0


if __name__ == "__main__":
    sys.exit(_cli())
