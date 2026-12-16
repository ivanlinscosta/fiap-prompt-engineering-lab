"""Compara estratégias de chunking (Aula 03 · Lab 2 · Parte 3).

O grupo escreve medir(): as métricas de UMA pergunta (TODO). O resto (rodar as buscas, somar as
perguntas, gravar o .md e o .json) já está pronto.

A primeira linha é sempre o v1 do grupo (raio_x.py: o kb.trechos() da Aula 02, em memória, sem
filtro). Depois, cada coleção do Qdrant (uma por estratégia ou tamanho), com e sem o filtro de
vigência. As perguntas são as de perguntas_teste_v2.json e as do grupo (perguntas_teste.json).

Mede, por linha:
  - Hit@3: a evidência (ou, nas perguntas do grupo, o doc e a seção) aparece num dos 3 primeiros chunks;
  - MRR (até a posição 10): 1 / posição do primeiro chunk certo;
  - palavras por chunk (média da coleção): o eixo da curva "chunk maior não é sempre melhor";
  - tokens de contexto por pergunta: soma dos 3 chunks que iriam para o prompt (~4 caracteres por token);
  - trechos desatualizados no top-3 (status diferente de vigente).

Grava results/comparacao_chunking.md e results/comparacao_chunking.json.

Uso (pare o uvicorn antes, ou use o botão "Rodar comparação" da página Agente v2):
    python indexar.py --varredura
    python comparar.py
    python comparar.py --colecoes quantum_kb_fixed quantum_kb_structural

Aula 04 · Lab 1 · Parte 4: o agente v2 contra as buscas do v3, nas mesmas perguntas (as da Aula 03, as
do grupo e as do Raio-X do v2), com Hit@3, MRR e milissegundos por pergunta. O grupo completa
buscadores_v3() (TODO). Grava results/comparacao_v3.md e results/comparacao_v3.json.
    python comparar.py --v3
"""

import argparse
import json
import statistics
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Callable

import config
import kb_qdrant
import metricas

K = 3  # top-k avaliado, o mesmo que vai para o prompt
K_MRR = 10

# Coleções procuradas quando --colecoes não é informado (as que não existirem são puladas).
# São as que o "python indexar.py --varredura" cria, mais a coleção do agente.
PADRAO = [
    config.QDRANT_COLECAO,
    "quantum_kb_secao",
    "quantum_kb_fixed30",
    "quantum_kb_fixed",
    "quantum_kb_fixed120",
    "quantum_kb_fixed240",
    "quantum_kb_fixed15",
    "quantum_kb_recursive",
    "quantum_kb_structural",
    "quantum_kb_parent_child",
]

SAIDA = metricas.BASE_DIR / "results" / "comparacao_chunking"
V1 = "v1 do grupo"


def medir(resultados: list[dict], pergunta: dict) -> dict:
    """Métricas de UMA pergunta, a partir da lista que a busca devolveu (do maior para o menor score,
    até K_MRR itens). Devolve, por exemplo:

        {"posicao": 2, "hit3": True, "rr": 0.5, "tokens": 310, "desatualizados": 1}

    - posicao: 1, 2, 3... do primeiro chunk certo (metricas.posicao já faz isso), ou None;
    - hit3: o chunk certo está entre os K primeiros;
    - rr: 1 / posicao, ou 0 quando não há chunk certo (a média de rr é o MRR);
    - tokens: o custo do contexto, metricas.tokens() dos textos que iriam ao prompt;
    - desatualizados: quantos dos K primeiros têm status diferente de "vigente".
    """
    posicao = metricas.posicao(resultados, pergunta)
    hit3 = posicao is not None and posicao <= K
    rr = 1 / posicao if posicao else 0

    top = resultados[:K]
    textos = list(dict.fromkeys(metricas.contexto(chunk) for chunk in top))
    desatualizados = sum(chunk.get("status", "vigente") != "vigente" for chunk in top)

    return {
        "posicao": posicao,
        "hit3": hit3,
        "rr": rr,
        "tokens": metricas.tokens(textos),
        "desatualizados": desatualizados,
    }


def avaliar(
    nome: str,
    perguntas: list[dict],
    filtro: bool,
    buscar: Callable[[str], list[dict]] | None = None,
    chunks: int | None = None,
    palavras: float | None = None,
) -> dict:
    """Mede uma configuração. Sem `buscar`, usa a coleção `nome` do Qdrant com ou sem filtro."""
    if buscar is None:
        def buscar(pergunta: str) -> list[dict]:
            return kb_qdrant.buscar(pergunta, k=K_MRR, filtro_vigente=filtro, colecao=nome)

        chunks, palavras = _tamanho(nome)

    linhas = []
    estrategia = ""
    for p in perguntas:
        resultados = buscar(p["pergunta"])
        estrategia = estrategia or (resultados[0].get("estrategia", "") if resultados else "")
        top = resultados[:K]
        m = medir(resultados, p)
        linhas.append(
            {
                "id": p["id"],
                "armadilha": p["armadilha"],
                "tem_resposta": p["tem_resposta"],
                "posicao_evidencia": m["posicao"],
                "hit3": m["hit3"],
                "rr": m["rr"],
                "substituido_em": next((i for i, c in enumerate(resultados, 1) if c.get("status", "vigente") != "vigente"), None),
                "desatualizados_top3": m["desatualizados"],
                "tokens_contexto": m["tokens"],
                "top3": [
                    {"doc": c["doc"], "secao": c["secao"], "versao": c.get("versao", ""), "status": c.get("status", "vigente"),
                     "score": round(c["score"], 4)}
                    for c in top
                ],
            }
        )
    com = [x for x in linhas if x["tem_resposta"]]
    return {
        "colecao": nome,
        "estrategia": estrategia,
        "filtro_vigente": filtro,
        "chunks": chunks,
        "palavras_por_chunk": palavras,
        "hit3_evidencia": round(sum(bool(x["hit3"]) for x in com) / len(com), 3),
        "mrr": round(statistics.mean(x["rr"] for x in com), 3),
        "tokens_por_pergunta": round(statistics.mean(x["tokens_contexto"] for x in linhas)),
        "desatualizados_top3": sum(x["desatualizados_top3"] for x in linhas),
        "perguntas": linhas,
    }


def _tamanho(colecao: str) -> tuple[int, float]:
    pontos, _ = kb_qdrant.cliente().scroll(colecao, limit=10_000, with_payload=["texto"], with_vectors=False)
    tamanhos = [len(p.payload.get("texto", "").split()) for p in pontos]
    return len(tamanhos), round(statistics.mean(tamanhos), 1) if tamanhos else 0.0


def avaliar_v1(perguntas: list[dict]) -> dict:
    """A linha de base: o v1 do grupo sobre a base atualizada (raio_x.py)."""
    import raio_x

    _, trechos = raio_x._indice()
    palavras = round(statistics.mean(len(t["texto"].split()) for t in trechos), 1)
    return avaliar(V1, perguntas, False, lambda q: raio_x.buscar(q, k=K_MRR), len(trechos), palavras)


def _celula(x: dict) -> str:
    pos = x["posicao_evidencia"]
    texto = str(pos) if pos else "—"
    if x["substituido_em"] and x["substituido_em"] <= K:
        texto += f" (subst. em {x['substituido_em']})"
    return texto


def _rotulo(r: dict) -> str:
    if r["colecao"] == V1:
        return V1
    return f"{r['colecao'].removeprefix('quantum_kb_')} · {'filtro' if r['filtro_vigente'] else 'sem filtro'}"


def markdown(resultados: list[dict], perguntas: list[dict], gerado_em: str) -> str:
    n_com = sum(p["tem_resposta"] for p in perguntas)
    n_grupo = sum(p["armadilha"] == "do_grupo" for p in perguntas)
    md = [
        "# Comparação de estratégias de chunking",
        "",
        f"Gerado por `python comparar.py` em {gerado_em} · {len(perguntas)} perguntas "
        f"({n_com} com resposta, {len(perguntas) - n_com} sem; {n_grupo} do grupo) · top-{K} · "
        f"`{config.EMBEDDING_MODEL}`.",
        "",
        f"- **{V1}:** o `kb.trechos()` da Aula 02, em memória e sem filtro, sobre a base atualizada.",
        f"- **Hit@{K}:** fração das perguntas com resposta em que o chunk certo aparece num dos {K} primeiros.",
        f"- **MRR:** média de 1/posição do primeiro chunk certo (até a posição {K_MRR}; ausente = 0).",
        "- **Palavras/chunk:** tamanho médio dos chunks da coleção.",
        f"- **Tokens/pergunta:** soma dos {K} chunks que iriam para o prompt, ~4 caracteres por token.",
        f"- **Desatualizados:** chunks com status diferente de `vigente` no top-{K}, somados em todas as perguntas.",
        "",
        f"| Configuração | Estratégia | Filtro | Chunks | Palavras/chunk | Hit@{K} | MRR | Tokens/pergunta | Desatualizados no top-{K} |",
        "|---|---|---|---:|---:|---:|---:|---:|---:|",
    ]
    for r in resultados:
        if "erro" in r:
            md.append(f"| `{r['colecao']}` | | {'sim' if r['filtro_vigente'] else 'não'} | | | {r['erro']} | | | |")
            continue
        md.append(
            f"| `{r['colecao']}` | {r['estrategia']} | {'sim' if r['filtro_vigente'] else 'não'} | {r['chunks']} | "
            f"{r['palavras_por_chunk']:.0f} | {r['hit3_evidencia']:.2f} | {r['mrr']:.3f} | {r['tokens_por_pergunta']} | "
            f"{r['desatualizados_top3']} |"
        )
    validos = [r for r in resultados if "erro" not in r]
    md += [
        "",
        "## Posição do chunk certo por pergunta",
        "",
        f"`—` = fora do top-{K_MRR}. `(subst. em N)` = um trecho substituído apareceu na posição N do top-{K}.",
        "",
        "| Pergunta | Armadilha | " + " | ".join(_rotulo(r) for r in validos) + " |",
        "|---|---|" + "---|" * len(validos),
    ]
    for i, p in enumerate(perguntas):
        if p["tem_resposta"]:
            md.append(f"| {p['id']} | {p['armadilha']} | " + " | ".join(_celula(r["perguntas"][i]) for r in validos) + " |")
    md.append("")
    return "\n".join(md)


def executar(colecoes: list[str], perguntas: list[dict], saida: Path = SAIDA, eco: bool = False) -> dict:
    """Avalia o v1 do grupo e as coleções, com e sem filtro, e grava o .md e o .json."""
    resultados = []
    try:
        resultados.append(avaliar_v1(perguntas))
    except (NotImplementedError, FileNotFoundError, ImportError) as erro:
        resultados.append({"colecao": V1, "filtro_vigente": False, "erro": f"v1 indisponível: {erro}"})
    for colecao in colecoes:
        for filtro in (False, True):
            try:
                resultados.append(avaliar(colecao, perguntas, filtro))
            except NotImplementedError as erro:
                resultados.append({"colecao": colecao, "filtro_vigente": filtro, "erro": f"TODO: {erro}"})
    if eco:
        for r in resultados:
            if "erro" in r:
                print(f"{_rotulo(r):<26} {r['erro']}")
            else:
                print(f"{_rotulo(r):<26} {r['palavras_por_chunk']:>5.0f} pal/chunk  Hit@{K} {r['hit3_evidencia']:.2f}"
                      f"  MRR {r['mrr']:.3f}  tokens {r['tokens_por_pergunta']:>4}  desatualizados {r['desatualizados_top3']}")

    dados = {"gerado_em": datetime.now().strftime("%Y-%m-%d %H:%M"), "k": K, "modelo": config.EMBEDDING_MODEL,
             "resultados": resultados}
    saida.parent.mkdir(parents=True, exist_ok=True)
    saida.with_suffix(".md").write_text(markdown(resultados, perguntas, dados["gerado_em"]), encoding="utf-8")
    saida.with_suffix(".json").write_text(json.dumps(dados, ensure_ascii=False, indent=1), encoding="utf-8")
    return dados


# ---------------------------------------------------------------- Aula 04 · Lab 1 · Parte 4

SAIDA_V3 = metricas.BASE_DIR / "results" / "comparacao_v3"
ESTRATEGIAS_V3 = ("v2", "bm25", "hibrido", "hibrido_rerank")


def buscadores_v3() -> dict[str, Callable[[str], list[dict]]]:
    """Uma função de busca por estratégia: recebe a pergunta e devolve a lista ordenada (a melhor
    primeiro), com pelo menos K_MRR itens quando a busca tiver tantos. O v2 já está pronto, de exemplo.

        v2              o agente da Aula 03: Qdrant, só vigentes
        bm25            só palavras (kb_bm25, Lab 1 · Parte 1)
        hibrido         BM25 + Qdrant fundidos pelo RRF (kb_hibrido, Lab 1 · Parte 2)
        hibrido_rerank  a híbrida com KB_CANDIDATOS candidatos, reordenada pelo reranker (Lab 1 · Parte 3):
                        é exatamente o que o agente faz com KB_BACKEND=hibrido, antes do corte em KB_TOP_K
    """
    import kb_bm25
    import kb_hibrido
    import reranker

    def v2(pergunta: str) -> list[dict]:
        return kb_qdrant.buscar(pergunta, k=K_MRR, filtro_vigente=True)

    # TODO [Aula 04 · Lab 1 · Parte 4] Escreva as outras três buscas, no mesmo formato da v2:
    #   - bm25: kb_bm25.buscar(pergunta, k=K_MRR);
    #   - hibrido: kb_hibrido.buscar(pergunta, k=config.KB_CANDIDATOS);
    #   - hibrido_rerank: reranker.reordenar(pergunta, <os candidatos da hibrido>).
    #   E devolva {"v2": v2, "bm25": bm25, "hibrido": hibrido, "hibrido_rerank": hibrido_rerank}.
    # Teste: python comparar.py --v3
    # Alterado GRUPO 3 — Antes: a função levantava NotImplementedError (TODO da Aula 04 · Lab 1 · Parte 4).
    # Foi alterado: escritas as três buscas que faltavam (bm25, hibrido e hibrido_rerank), no mesmo
    #   formato da v2: recebem a pergunta e devolvem a lista ordenada, a melhor primeiro.
    # Por quê: para escolher a busca do v3 pelos números (Hit@3, MRR e ms/pergunta), as quatro estratégias
    #   precisam passar pelo MESMO medir() da Aula 03, com as mesmas perguntas e o mesmo cronômetro.
    # Como ficou:
    #   - bm25: só palavras, K_MRR itens (o suficiente para o MRR olhar até a posição 10);
    #   - hibrido: BM25 + Qdrant pelo RRF, com KB_CANDIDATOS itens (é o que alimentaria o reranker);
    #   - hibrido_rerank: os mesmos candidatos da híbrida reordenados pelo cross-encoder. Fica igual ao
    #     que o agente faz com KB_BACKEND=hibrido, antes do corte em KB_TOP_K.
    def bm25(pergunta: str) -> list[dict]:
        return kb_bm25.buscar(pergunta, k=K_MRR)

    def hibrido(pergunta: str) -> list[dict]:
        return kb_hibrido.buscar(pergunta, k=config.KB_CANDIDATOS)

    def hibrido_rerank(pergunta: str) -> list[dict]:
        return reranker.reordenar(pergunta, kb_hibrido.buscar(pergunta, k=config.KB_CANDIDATOS))

    return {"v2": v2, "bm25": bm25, "hibrido": hibrido, "hibrido_rerank": hibrido_rerank}


def perguntas_v3() -> list[dict]:
    """As perguntas da Aula 03 (com as do grupo) e as do Raio-X do v2, que vêm no jeito do cliente."""
    import raio_x

    perguntas = metricas.carregar_perguntas(incluir_grupo=True, avisar=False)
    return perguntas + [{**p, "tem_resposta": True} for p in raio_x.PERGUNTAS_V2]


def executar_v3(perguntas: list[dict], saida: Path = SAIDA_V3, eco: bool = False) -> dict:
    """Mede cada estratégia de buscadores_v3() com o medir() da Aula 03 e o tempo por pergunta."""
    import kb_bm25

    chunks = kb_bm25.chunks()
    palavras = round(statistics.mean(len(c["texto"].split()) for c in chunks), 1)
    resultados = []
    for nome, buscar in buscadores_v3().items():
        buscar("aquecimento: carrega os modelos antes de medir o tempo")
        tempos: list[float] = []

        def cronometrado(pergunta: str, buscar=buscar) -> list[dict]:
            inicio = time.perf_counter()
            res = buscar(pergunta)
            tempos.append((time.perf_counter() - inicio) * 1000)
            return res

        r = avaliar(nome, perguntas, True, cronometrado, len(chunks), palavras)
        r["estrategia"] = nome
        r["ms_por_pergunta"] = round(statistics.mean(tempos), 1)
        resultados.append(r)
        if eco:
            print(f"{nome:<16} Hit@{K} {r['hit3_evidencia']:.2f}  MRR {r['mrr']:.3f}  {r['ms_por_pergunta']:>7.1f} ms/pergunta"
                  f"  tokens {r['tokens_por_pergunta']:>4}  desatualizados {r['desatualizados_top3']}")
    dados = {"gerado_em": datetime.now().strftime("%Y-%m-%d %H:%M"), "k": K, "candidatos": config.KB_CANDIDATOS,
             "colecao": config.QDRANT_COLECAO, "resultados": resultados}
    saida.parent.mkdir(parents=True, exist_ok=True)
    saida.with_suffix(".md").write_text(markdown_v3(dados, perguntas), encoding="utf-8")
    saida.with_suffix(".json").write_text(json.dumps(dados, ensure_ascii=False, indent=1), encoding="utf-8")
    return dados


def markdown_v3(dados: dict, perguntas: list[dict]) -> str:
    rs = dados["resultados"]
    md = [
        "# Agente v2 × buscas do v3",
        "",
        f"Gerado por `python comparar.py --v3` em {dados['gerado_em']} · coleção `{dados['colecao']}` · "
        f"{len(perguntas)} perguntas ({sum(p['tem_resposta'] for p in perguntas)} com resposta) · top-{K} · "
        f"{dados['candidatos']} candidatos para o reranker.",
        "",
        f"| Estratégia | Hit@{K} | MRR | ms/pergunta | Tokens/pergunta | Desatualizados no top-{K} |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    md += [f"| {r['estrategia']} | {r['hit3_evidencia']:.2f} | {r['mrr']:.3f} | {r['ms_por_pergunta']:.1f} | "
           f"{r['tokens_por_pergunta']} | {r['desatualizados_top3']} |" for r in rs]
    md += [
        "",
        "## Posição do trecho certo por pergunta",
        "",
        f"`—` = fora do top-{K_MRR}.",
        "",
        "| Pergunta | Armadilha | " + " | ".join(r["estrategia"] for r in rs) + " |",
        "|---|---|" + "---|" * len(rs),
    ]
    for i, p in enumerate(perguntas):
        if p["tem_resposta"]:
            md.append(f"| {p['id']} | {p['armadilha']} | " + " | ".join(str(r["perguntas"][i]["posicao_evidencia"] or "—") for r in rs) + " |")
    md += ["", "## Decisão do grupo", "", "- Estratégia escolhida para o agente v3 e por quê (com os números acima):", ""]
    return "\n".join(md)


def _main_v3() -> int:
    try:
        executar_v3(perguntas_v3(), eco=True)
    except NotImplementedError as erro:
        print(f"Ainda não implementado. {erro}")
        return 1
    except ImportError as erro:
        print(f"Dependência ausente ({erro.name}). Rode: pip install -r requirements-lab4.txt")
        return 1
    except RuntimeError as erro:
        if "already accessed" in str(erro):
            print("A pasta do Qdrant está em uso (o uvicorn?). Pare o servidor e rode de novo.")
            return 1
        raise
    print(f"\nGravado em {SAIDA_V3.with_suffix('.md')} e {SAIDA_V3.with_suffix('.json').name}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Compara o v1 do grupo e as estratégias de chunking no Qdrant")
    parser.add_argument("--colecoes", nargs="+", help=f"padrão: as que existirem entre {', '.join(PADRAO)}")
    parser.add_argument("--arquivo", type=Path, default=metricas.PERGUNTAS_V2)
    parser.add_argument("--saida", type=Path, default=SAIDA)
    parser.add_argument("--v3", action="store_true", help="Aula 04: v2 × bm25 × hibrido × hibrido_rerank")
    args = parser.parse_args()
    if args.v3:
        return _main_v3()

    perguntas = metricas.carregar_perguntas(args.arquivo, incluir_grupo=True)
    try:
        existentes = [c for c in dict.fromkeys(args.colecoes or PADRAO) if kb_qdrant.cliente().collection_exists(c)]
    except RuntimeError as erro:
        if "already accessed" in str(erro):
            print("A pasta do Qdrant está em uso (o uvicorn?). Pare o servidor ou use o botão da página Agente v2.")
            return 1
        raise
    faltando = [c for c in (args.colecoes or []) if c not in existentes]
    for c in faltando:
        print(f"A coleção {c} não existe. Rode: python indexar.py --estrategia <estratégia> --colecao {c}")
    if faltando:
        return 1
    if not existentes:
        print("Nenhuma coleção para comparar. Rode antes: python indexar.py --varredura")
        return 1

    executar(existentes, perguntas, args.saida, eco=True)
    print(f"\nGravado em {args.saida.with_suffix('.md')} e {args.saida.with_suffix('.json').name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
