"""Calibra KB_TOP_K e KB_LIMIAR do agente v2 (Aula 03 · Lab 1 · Parte 3).

Roda kb_qdrant.buscar() em cada pergunta de perguntas_teste_v2.json (com e sem resposta) e nas
perguntas do grupo (perguntas_teste.json, da Aula 02) e mostra:
  - o score do melhor trecho de cada pergunta e a posição da evidência;
  - o histograma desses scores, separado em "com resposta" (#) e "sem resposta" (o);
  - Hit@1, Hit@3 e Hit@5;
  - o limiar que melhor separa os dois grupos e quantos erros sobram de cada tipo.

Uso (pare o uvicorn antes: o Qdrant local só aceita um processo por vez):
    python calibrar.py
    python calibrar.py --colecao quantum_kb_structural

Aula 04 · Lab 1 · Parte 4: com --score rerank, o score de cada pergunta é o do reranker sobre os
KB_CANDIDATOS da busca híbrida, exatamente o que o agente compara com o KB_LIMIAR quando
KB_BACKEND=hibrido. ATENÇÃO: esse score é um LOGIT. Não vai de 0 a 1 e pode ser negativo; um
KB_LIMIAR de 0,83 (escala do cosseno) não significa nada nessa escala. Grava results/calibracao_rerank.json.
    python calibrar.py --score rerank
    python calibrar.py --score rerank --golden    # inclui o golden_v3.json e as perguntas do Raio-X do v2

Com --golden, a calibração enxerga também as perguntas escritas do jeito do cliente (gíria, sem acento,
conversa em volta). O reranker dá scores bem mais baixos a elas do que às perguntas "bem comportadas" da
Aula 03: um limiar calibrado só com estas últimas manda para o atendente perguntas que a base responde.
"""

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

import config
import kb_qdrant
import metricas

KS = (1, 3, 5)
REGISTRO = metricas.BASE_DIR / "results" / "calibracao.json"
REGISTRO_RERANK = metricas.BASE_DIR / "results" / "calibracao_rerank.json"  # Aula 04: escala do reranker

# Escala de cada score: passo do histograma e distância dos "outros cortes" mostrados.
# cosseno: 0 a 1, tudo perto de 0,8. rerank: logit, de uns -10 a +10, pode ser negativo.
ESCALAS = {"cosseno": {"passo": 0.01, "delta": 0.02}, "rerank": {"passo": 0.5, "delta": 0.5}}


def registrar(colecao: str, filtro: bool, com: list[float], sem: list[float], hits: dict, sugerido: float | None,
              score: str = "cosseno") -> None:
    """Grava a calibração em results/calibracao.json (a página usa para marcar a etapa da Aula 03) ou,
    com score="rerank", em results/calibracao_rerank.json (Aula 04)."""
    registro = REGISTRO_RERANK if score == "rerank" else REGISTRO
    registro.parent.mkdir(parents=True, exist_ok=True)
    dados = {
        "gerado_em": datetime.now().strftime("%Y-%m-%d %H:%M"), "colecao": colecao, "filtro": filtro,
        "com_resposta": len(com), "sem_resposta": len(sem), "hits": hits,
        "limiar_sugerido": round(sugerido, 3) if sugerido is not None else None,
        "kb_limiar": config.KB_LIMIAR, "kb_top_k": config.KB_TOP_K,
    }
    if score == "rerank":
        dados |= {"score": "rerank (logit, sem escala de 0 a 1)", "kb_candidatos": config.KB_CANDIDATOS}
    registro.write_text(json.dumps(dados, ensure_ascii=False, indent=1), encoding="utf-8")


def buscar_rerank(pergunta: str, colecao: str) -> list[dict]:
    """O que o agente faz com KB_BACKEND=hibrido, sem o corte em KB_TOP_K: híbrida + reranker."""
    import kb_hibrido
    import reranker

    return reranker.reordenar(pergunta, kb_hibrido.buscar(pergunta, k=config.KB_CANDIDATOS, colecao=colecao))


def erros(limiar: float, com: list[float], sem: list[float]) -> tuple[int, int]:
    """(com resposta abaixo do limiar, sem resposta no limiar ou acima)."""
    return sum(s < limiar for s in com), sum(s >= limiar for s in sem)


def melhor_limiar(com: list[float], sem: list[float]) -> float:
    """Ponto médio entre dois scores vizinhos com o menor total de erros.

    No empate, fica o corte com mais folga (maior distância entre os vizinhos).
    """
    scores = sorted(set(com + sem))
    candidatos = [(a + b) / 2 for a, b in zip(scores, scores[1:])] or scores
    folga = {(a + b) / 2: b - a for a, b in zip(scores, scores[1:])}
    return min(candidatos, key=lambda t: (sum(erros(t, com, sem)), -folga.get(t, 0)))


def main() -> int:
    parser = argparse.ArgumentParser(description="Calibra KB_TOP_K e KB_LIMIAR no Qdrant")
    parser.add_argument("--colecao", default=config.QDRANT_COLECAO)
    parser.add_argument("--arquivo", type=Path, default=metricas.PERGUNTAS_V2)
    parser.add_argument("--sem-filtro", action="store_true", help="inclui trechos substituídos")
    parser.add_argument("--score", choices=sorted(ESCALAS), default="cosseno",
                        help="rerank (Aula 04): o score do reranker sobre a busca híbrida, que é um logit")
    parser.add_argument("--golden", action="store_true",
                        help="Aula 04: calibra com o golden_v3.json e as perguntas do Raio-X do v2, no lugar das da Aula 03")
    args = parser.parse_args()
    rerank = args.score == "rerank"
    escala = ESCALAS[args.score]
    if rerank and args.sem_filtro:
        print("--sem-filtro não vale com --score rerank: a busca híbrida só traz trechos vigentes.")
        return 1

    if args.golden:
        import raio_x

        perguntas = metricas.carregar_golden(avisar=False) + [{**q, "tem_resposta": True} for q in raio_x.PERGUNTAS_V2]
    else:
        perguntas = metricas.carregar_perguntas(args.arquivo, incluir_grupo=True)
    print(f"Coleção {args.colecao} · {'sem filtro' if args.sem_filtro else 'status = vigente'}"
          f" · KB_TOP_K={config.KB_TOP_K} · KB_LIMIAR={config.KB_LIMIAR:.2f}")
    if rerank:
        print(f"Score: reranker sobre {config.KB_CANDIDATOS} candidatos da busca híbrida. É um LOGIT: não vai de 0 a 1"
              " e pode ser negativo.")
    print()

    com: list[float] = []
    sem: list[float] = []
    hits = {k: 0 for k in KS}
    try:
        for p in perguntas:
            if rerank:
                resultados = buscar_rerank(p["pergunta"], args.colecao)[: max(KS)]
            else:
                resultados = kb_qdrant.buscar(p["pergunta"], k=max(KS), filtro_vigente=not args.sem_filtro,
                                              colecao=args.colecao)
            if not resultados:
                print(f"A coleção {args.colecao} está vazia. Rode: python indexar.py --colecao {args.colecao}")
                return 1
            top1 = resultados[0]
            (com if p["tem_resposta"] else sem).append(top1["score"])
            pos = metricas.posicao(resultados, p)
            for k in KS:
                hits[k] += bool(pos and pos <= k)
            if p["tem_resposta"]:
                onde = f"evidência na posição {pos}" if pos else "evidência fora do top-5"
            else:
                onde = "sem resposta na base"
            print(f"{p['id']}  {top1['score']:{'7.2f' if rerank else '.3f'}}  {p['armadilha']:<17} {onde:<26} top-1: {top1['doc']} · {top1['secao']}")
    except NotImplementedError as erro:
        print(f"Ainda não implementado. {erro}")
        return 1
    except ImportError as erro:
        print(f"Dependência ausente ({erro.name}). Rode: pip install -r requirements-lab4.txt")
        return 1
    except ValueError as erro:
        print(f"Não foi possível buscar em {args.colecao} ({erro}). Rode: python indexar.py --colecao {args.colecao}")
        return 1
    except RuntimeError as erro:
        if "already accessed" in str(erro):
            print("A pasta do Qdrant está em uso (o uvicorn?). Pare o servidor e rode de novo.")
            return 1
        raise

    n = len(com)
    print("\nScore do melhor trecho (top-1) por grupo:   # com resposta   o sem resposta")
    print("\n".join(metricas.histograma({"com": com, "sem": sem}, passo=escala["passo"])))

    print(f"\nHit@k (evidência no top-k, {n} perguntas com resposta):")
    for k in KS:
        print(f"  Hit@{k}: {hits[k]}/{n} = {hits[k] / n:.2f}")
    k_estavel = next(k for k in KS if hits[k] == hits[max(KS)])

    if not sem:
        print("\nSem perguntas sem resposta: não dá para calibrar o limiar. Acrescente algumas.")
        return 0
    limiar = melhor_limiar(com, sem)
    registrar(args.colecao, not args.sem_filtro, com, sem, hits, limiar, args.score)
    fn, fp = erros(limiar, com, sem)
    fn_atual, fp_atual = erros(config.KB_LIMIAR, com, sem)
    print(f"\nFaixas: com resposta {min(com):.3f} a {max(com):.3f} · sem resposta {min(sem):.3f} a {max(sem):.3f}")
    print(f"\nLimiar sugerido: {limiar:.3f}")
    print(f"  {fn} de {n} perguntas com resposta ficam abaixo (viram needs_human sem precisar)")
    print(f"  {fp} de {len(sem)} perguntas sem resposta ficam acima (vão ao LLM com trecho irrelevante)")
    print(f"Seu limiar atual ({config.KB_LIMIAR:.2f}, o da Aula 02 se o .env não mudou): "
          f"{fn_atual} com resposta abaixo, {fp_atual} sem resposta acima")
    if rerank:
        print("  (o KB_LIMIAR atual foi escolhido na escala do cosseno; na escala do reranker ele não vale.\n"
              "   Com KB_BACKEND=hibrido, ponha no .env um KB_LIMIAR escolhido aqui, que pode ser negativo.)")

    d = escala["delta"]
    print("\nOutros cortes:   limiar   com resposta abaixo   sem resposta acima")
    for t in sorted({round(x, 2) for x in (config.KB_LIMIAR, limiar - d, limiar, limiar + d, limiar + 1.5 * d)}):
        a, b = erros(t, com, sem)
        print(f"                 {t:>5.2f}    {a:>2}                    {b:>2}")

    print(f"\nTop-k: o Hit@k para de subir em k={k_estavel}. Um k maior só acrescenta tokens ao prompt;"
          " um k menor que 3 arrisca perder a evidência em perguntas que dependem de duas seções.")
    if fp:
        print("\nO limiar sozinho não separa os grupos: a regra 6 do prompt (sem evidência: needs_human) "
              "é que segura o resto.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
