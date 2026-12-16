"""Reranker do agente v3: um cross-encoder reordena os candidatos (Aula 04 · Lab 1 · Parte 3).

A busca do v2 é um bi-encoder: a pergunta e o trecho viram vetores SEPARADOS, e o score é o cosseno
entre eles. É rápido (os vetores dos trechos estão prontos no Qdrant), mas o modelo nunca vê a
pergunta e o trecho juntos.

O cross-encoder lê o par (pergunta, trecho) de uma vez e devolve um número: o quanto aquele trecho
responde àquela pergunta. É mais preciso e bem mais lento, por isso só roda nos KB_CANDIDATOS que a
busca híbrida trouxe, nunca na base inteira:

    busca híbrida (barata, 20 candidatos)  ->  reranker (cara, 20 pares)  ->  KB_TOP_K para o prompt

ATENÇÃO À ESCALA. O score do reranker é um LOGIT: não vai de 0 a 1 e pode ser negativo (ex.: 6,2 para
o trecho certo, -9,8 para um sem relação). O agente compara t["score"] com o KB_LIMIAR; com
KB_BACKEND=hibrido, esse score é o do reranker, então o KB_LIMIAR da Aula 03 (0,8x, escala do
cosseno) deixa passar quase tudo. Recalibre: python calibrar.py --score rerank (Lab 1 · Parte 4).

    modelo()                         -> o cross-encoder, carregado só na primeira chamada (completo)
    reordenar(pergunta, candidatos)  -> candidatos com o score do reranker, em nova ordem (TODO)

CLI:
    python reranker.py "o rastreio tá parado há 12 dias úteis"
    python reranker.py "o pedido tá pending faz tempo" -k 5

O modelo (~470 MB) é baixado do Hugging Face na primeira execução e fica no cache da máquina.
Dependências: pip install -r requirements-lab4.txt
"""

import argparse
import sys
from functools import lru_cache

import config

MODELO = "cross-encoder/mmarco-mMiniLMv2-L12-H384-v1"  # multilíngue, treinado no mMARCO (inclui português)


@lru_cache(maxsize=1)
def modelo():
    """O cross-encoder, carregado na PRIMEIRA chamada e reaproveitado depois.

    Importar este módulo não carrega nada: o backend sobe rápido com KB_BACKEND=qdrant, e só quem usa
    o reranker paga o carregamento (alguns segundos na primeira pergunta).
    """
    from sentence_transformers import CrossEncoder

    return CrossEncoder(MODELO)


def reordenar(pergunta: str, candidatos: list[dict]) -> list[dict]:
    """Reordena os candidatos pelo cross-encoder, do maior para o menor score do reranker.

    Devolve NOVOS dicionários (não altera os recebidos), cada um com:
        "score":        o score do reranker: é o campo que o LIMIAR do agent.py compara;
        "score_rerank": o mesmo valor, guardado com nome explícito;
        "score_busca":  o "score" que o candidato tinha antes (o score_rrf da busca híbrida).

    Lista vazia devolve lista vazia, sem carregar o modelo.
    """
    # TODO [Aula 04 · Lab 1 · Parte 3] Reordene com o cross-encoder:
    #   1. sem candidatos, devolva [] (não carregue o modelo à toa);
    #   2. monte os pares [(pergunta, c["texto"]) for c in candidatos]: o texto do chunk já traz o
    #      caminho de títulos (doc › seção), que ajuda o modelo a saber de que plano ou política ele fala;
    #   3. scores = modelo().predict(pares): um número por par, na mesma ordem (logits, sem escala);
    #   4. para cada candidato, um novo dicionário com "score_busca" (o score antigo), "score" e
    #      "score_rerank" (o novo, convertido com float());
    #   5. ordene do maior para o menor "score" e devolva.
    # Teste: python reranker.py "o rastreio tá parado há 12 dias úteis". O quantum_damage.md · 3.1,
    # 3º na busca híbrida, sobe para o 1º lugar.
    # Alterado GRUPO 3 — Antes: a função apenas levantava NotImplementedError (TODO da Aula 04 · Lab 1 · Parte 3).
    # Foi alterado: implementada a reordenação dos candidatos com o cross-encoder.
    # Por quê: o bi-encoder do Qdrant nunca vê pergunta e trecho juntos; o cross-encoder lê o par e mede
    #   quanto o trecho responde à pergunta, o que corrige erros de gíria e de conversa em volta da dúvida.
    #   Ele é lento, por isso roda só nos candidatos da busca híbrida, nunca na base inteira.
    # Como ficou: sem candidatos devolve [] sem carregar o modelo; com candidatos, um predict() em lote
    #   dos pares (pergunta, texto do chunk, que já traz o caminho de títulos). Cada candidato vira um NOVO
    #   dicionário (os recebidos não são alterados) com "score_busca" (score antigo), "score" e
    #   "score_rerank" (logit do reranker). O "score" é o que o LIMIAR do agent.py compara, por isso o
    #   KB_LIMIAR precisa ser recalibrado na escala do logit (calibrar.py --score rerank).
    if not candidatos:
        return []
    pares = [(pergunta, c["texto"]) for c in candidatos]
    logits = modelo().predict(pares)
    novos = [
        {**c, "score_busca": c["score"], "score": float(s), "score_rerank": float(s)}
        for c, s in zip(candidatos, logits)
    ]
    novos.sort(key=lambda t: t["score"], reverse=True)
    return novos


def _cli() -> int:
    parser = argparse.ArgumentParser(description="Busca híbrida antes e depois do reranker")
    parser.add_argument("pergunta")
    parser.add_argument("-k", type=int, default=config.KB_TOP_K, help="quantos mostrar (padrão KB_TOP_K)")
    parser.add_argument("--candidatos", type=int, default=config.KB_CANDIDATOS)
    args = parser.parse_args()

    try:
        import kb_hibrido

        candidatos = kb_hibrido.buscar(args.pergunta, k=args.candidatos)
        novos = reordenar(args.pergunta, candidatos)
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

    antes = {(c["doc"], c["versao"], c["secao"], c["posicao"]): i for i, c in enumerate(candidatos, start=1)}
    print(f"{len(candidatos)} candidatos da busca híbrida -> top-{args.k} do reranker ({MODELO})")
    print(f"Score do reranker: logit, sem escala de 0 a 1. KB_LIMIAR atual: {config.KB_LIMIAR:.2f}\n")
    print(f"{'':4}{'rerank':>8}  {'antes':>5}  trecho")
    for pos, t in enumerate(novos[: args.k], start=1):
        de = antes.get((t["doc"], t["versao"], t["secao"], t["posicao"]))
        marca = "ok " if t["score"] >= config.KB_LIMIAR else "   "
        print(f"{pos:>2}. {marca}{t['score']:7.2f}  {de:>5}  {t['doc']} v{t['versao']} · {t['secao']}")
        print(f"         {t['texto'][:140].strip().replace(chr(10), ' · ')}...")
    return 0


if __name__ == "__main__":
    sys.exit(_cli())
