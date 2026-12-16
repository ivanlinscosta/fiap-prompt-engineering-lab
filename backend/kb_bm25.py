"""Busca por palavras (BM25) do agente v3 (Aula 04 · Lab 1 · Parte 1).

O v2 busca por significado (embeddings). Ele erra quando a pergunta depende de um termo EXATO que o
embedding dilui: um status como "pending", um código como ORD-2026-10005, o nome de um plano. O BM25
faz o contrário: só olha as palavras. Pontua um trecho pelo quanto ele repete os termos da pergunta,
dando mais peso aos termos raros na base (IDF) e descontando os trechos longos.

    chunks()                -> os mesmos chunks estruturais VIGENTES do agente v2 (completo)
    tokenizar(texto)        -> lista de termos: minúsculas, sem acento, códigos com hífen inteiros (TODO)
    indice()                -> o BM25Okapi sobre os chunks tokenizados, montado uma vez (completo)
    buscar(pergunta, k=20)  -> top-k com score BM25, sem os trechos de score <= 0 (TODO)

O índice fica em memória e é montado na primeira busca (é rápido: são ~50 chunks). Ele usa
chunkers.gerar("structural"), o mesmo corte que o grupo indexou no Qdrant na Aula 03. Se o grupo
indexou o quantum_kb com outro max_palavras, ajuste MAX_PALAVRAS: os dois lados precisam ter os
mesmos trechos, ou a fusão do Lab 1 · Parte 2 não reconhece o mesmo trecho nas duas listas.

CLI:
    python kb_bm25.py tokens "Meu pedido ORD-2026-10005 não chegou, é possível devolver?"
    python kb_bm25.py buscar "Quantum Care Plus franquia"
    python kb_bm25.py buscar "o pedido tá pending faz tempo" -k 5
    python kb_bm25.py teste                 # confere o tokenizar() e o buscar() desta parte

Dependências: pip install -r requirements-lab4.txt (rank-bm25)
"""

import argparse
import re
import sys
import unicodedata
from functools import lru_cache

import chunkers

# O mesmo corte do agente v2 (Aula 03 · Lab 2). Mude se o grupo escolheu outro max_palavras.
ESTRATEGIA = "structural"
MAX_PALAVRAS = 120

# Quantos candidatos a busca devolve por padrão: é o que vai para a fusão (kb_hibrido.py).
K_PADRAO = 20


@lru_cache(maxsize=1)
def chunks() -> tuple[dict, ...]:
    """Os chunks estruturais vigentes, com doc, versao, secao, estrategia, posicao e texto.

    São os mesmos pontos que estão na coleção do Qdrant (o mesmo chunkers.gerar() do indexar.py),
    sem os substituídos: o BM25 não tem filtro de payload, então a vigência é garantida aqui.
    """
    todos = chunkers.gerar(ESTRATEGIA, max_palavras=MAX_PALAVRAS)
    return tuple(c for c in todos if c["status"] == "vigente")


def _sem_acento(texto: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", texto) if not unicodedata.combining(c))


def tokenizar(texto: str) -> list[str]:
    """Quebra o texto nos termos que o BM25 compara. A pergunta e os chunks passam pela MESMA função.

        tokenizar("Meu pedido ORD-2026-10005 não chegou")
        -> ["meu", "pedido", "ord-2026-10005", "nao", "chegou"]

    Regras:
      - minúsculas e sem acento ("não" e "nao" viram o mesmo termo; o cliente nem sempre acentua);
      - códigos com hífen ficam inteiros ("ord-2026-10005", "intra-auriculares"): cortar em
        "ord", "2026" e "10005" faria o código casar com qualquer trecho que cite o ano 2026;
      - pontuação, "|" das tabelas e "›" do caminho de títulos não viram termo.
    """
    # TODO [Aula 04 · Lab 1 · Parte 1] Escreva a tokenização:
    #   1. texto em minúsculas e sem acento (use _sem_acento, que já está pronta);
    #   2. re.findall com um padrão que pega sequências de letras e dígitos, opcionalmente ligadas
    #      por hífen. Dica: r"[a-z0-9]+(?:-[a-z0-9]+)*". O "_" de "awaiting_pickup" pode ficar dentro
    #      do termo se vocês acrescentarem "_" às duas classes de caracteres: decidam e justifiquem;
    #   3. devolva a lista de termos (com repetições: o BM25 conta a frequência).
    # Teste: python kb_bm25.py tokens "Meu pedido ORD-2026-10005 não chegou" e python kb_bm25.py teste
    # Alterado GRUPO 3 — Antes: a função apenas levantava NotImplementedError (TODO da Aula 04 · Lab 1 · Parte 1).
    # Foi alterado: implementada a tokenização com minúsculas, remoção de acentos e re.findall.
    # Por quê: o BM25 compara termos exatos, então a pergunta e os chunks precisam passar pela MESMA
    #   normalização; sem remover acento, "não" (chunk) e "nao" (cliente sem acento) seriam termos diferentes.
    # Decisão sobre "_": NÃO incluímos "_" nas classes de caracteres. O cliente escreve "awaiting pickup" ou
    #   "pending", quase nunca "awaiting_pickup"; se o "_" fizesse parte do termo, o código da base
    #   ("awaiting_pickup") não casaria com a pergunta em linguagem natural. Assim "awaiting_pickup" vira os
    #   termos "awaiting" e "pickup", que casam com as duas formas de escrever.
    # Por que o hífen: o padrão [a-z0-9]+(?:-[a-z0-9]+)* mantém "ord-2026-10005" e "intra-auriculares"
    #   inteiros; cortar em "ord", "2026" e "10005" faria o código casar com qualquer trecho que cite 2026.
    # Como ficou: lista de termos com repetições (o BM25 conta a frequência), sem pontuação, "|" nem "›".
    return re.findall(r"[a-z0-9]+(?:-[a-z0-9]+)*", _sem_acento(texto.lower()))


@lru_cache(maxsize=1)
def indice():
    """O BM25Okapi sobre os chunks tokenizados, na mesma ordem de chunks(). Montado uma vez por processo."""
    from rank_bm25 import BM25Okapi

    return BM25Okapi([tokenizar(c["texto"]) for c in chunks()])


def buscar(pergunta: str, k: int = K_PADRAO) -> list[dict]:
    """Os k chunks com maior score BM25, do maior para o menor.

    Cada item é o chunk acrescido de "score" (o score BM25, que NÃO vai de 0 a 1: depende do tamanho da
    base e da pergunta; só a ordem importa na fusão) e de "origem": "bm25".

    Trechos com score <= 0 ficam de fora: não têm nenhum termo da pergunta (score 0) ou só têm termos
    que aparecem em mais da metade da base, que o BM25Okapi pune com IDF negativo. Sem esse corte,
    uma pergunta sem nenhum termo em comum ainda devolveria k trechos "encontrados".
    """
    # TODO [Aula 04 · Lab 1 · Parte 1] Busque no índice:
    #   1. scores = indice().get_scores(tokenizar(pergunta)): um score por chunk, na ordem de chunks();
    #   2. filtre ANTES de montar o top-k: só os índices com score > 0;
    #   3. ordene esses índices pelo score, do maior para o menor, e fique com os k primeiros;
    #   4. devolva [{**chunks()[i], "score": float(scores[i]), "origem": "bm25"} ...].
    #   Cuidado: copie o chunk com {**c}; não altere o dicionário de chunks(), que é compartilhado.
    # Teste: python kb_bm25.py buscar "Quantum Care Plus franquia". O 1º lugar é quantum_care.md · 2.1.
    # Alterado GRUPO 3 — Antes: a função apenas levantava NotImplementedError (TODO da Aula 04 · Lab 1 · Parte 1).
    # Foi alterado: implementada a busca no índice BM25 com corte de score <= 0 e top-k.
    # Por quê: get_scores() devolve um score para TODOS os chunks. Score 0 significa "nenhum termo da
    #   pergunta neste trecho" e o BM25Okapi dá IDF negativo a termos presentes em mais da metade da base;
    #   sem filtrar antes do top-k, uma pergunta sem nada em comum com a base ainda devolveria k trechos
    #   "encontrados" e o agente trataria lixo como evidência.
    # Como ficou: só entram os chunks com score > 0, ordenados do maior para o menor; cada resultado é uma
    #   CÓPIA do chunk ({**c}) com "score" e "origem": "bm25", para não alterar o cache compartilhado de chunks().
    todos = chunks()
    scores = indice().get_scores(tokenizar(pergunta))
    positivos = [i for i, s in enumerate(scores) if s > 0]
    positivos.sort(key=lambda i: scores[i], reverse=True)
    return [{**todos[i], "score": float(scores[i]), "origem": "bm25"} for i in positivos[:k]]


# ---------------------------------------------------------------- verificação (Lab 1 · Parte 1)


def verificar() -> list[tuple[bool, str]]:
    """Confere o tokenizar() e o buscar() contra as regras desta parte. Lança NotImplementedError no TODO."""
    checagens: list[tuple[bool, str]] = []

    def checar(ok: bool, mensagem: str) -> None:
        checagens.append((bool(ok), mensagem))

    t = tokenizar("Meu pedido ORD-2026-10005 NÃO chegou. Fones intra-auriculares | R$ 150,00 › Seção")
    checar("ord-2026-10005" in t, "o código ORD-2026-10005 fica inteiro, em minúsculas")
    checar("nao" in t and "não" not in t, "acentos removidos: NÃO -> nao")
    checar("intra-auriculares" in t, "palavra com hífen fica inteira: intra-auriculares")
    checar(not any(x in t for x in ("|", "›", ".", ",", "")), "pontuação, '|' e '›' não viram termo")

    res = buscar("Quantum Care Plus franquia")
    checar(bool(res) and (res[0]["doc"], res[0]["secao"]) == ("quantum_care.md", "2.1"),
           "'Quantum Care Plus franquia': 1º lugar é quantum_care.md · 2.1")
    checar(all(r["status"] == "vigente" for r in res), "nenhum trecho substituído no resultado")
    checar(all(r["score"] > 0 for r in res), "nenhum trecho com score <= 0")
    checar(all(a["score"] >= b["score"] for a, b in zip(res, res[1:])), "resultado em ordem decrescente de score")
    checar(len(buscar("Quantum Care Plus franquia", k=3)) <= 3, "o k limita o tamanho da lista")
    checar(buscar("xyzzy criptomoeda bitcoin") == [], "pergunta sem nenhum termo da base devolve lista vazia")
    return checagens


def _cli() -> int:
    parser = argparse.ArgumentParser(description="Busca BM25 sobre os chunks do agente v2")
    sub = parser.add_subparsers(dest="comando", required=True)
    p_tokens = sub.add_parser("tokens", help="mostra a tokenização de um texto")
    p_tokens.add_argument("texto")
    p_buscar = sub.add_parser("buscar", help="top-k por BM25")
    p_buscar.add_argument("pergunta")
    p_buscar.add_argument("-k", type=int, default=10)
    sub.add_parser("teste", help="confere o tokenizar() e o buscar() do Lab 1 · Parte 1")
    args = parser.parse_args()

    try:
        if args.comando == "tokens":
            print(tokenizar(args.texto))
            return 0
        if args.comando == "teste":
            checagens = verificar()
            for ok, mensagem in checagens:
                print(f"{'ok    ' if ok else 'FALHOU'}  {mensagem}")
            falhas = sum(not ok for ok, _ in checagens)
            print("\nTudo certo." if not falhas else f"\n{falhas} falha(s).")
            return 1 if falhas else 0
        print(f"BM25 sobre {len(chunks())} chunks {ESTRATEGIA} vigentes · termos: {tokenizar(args.pergunta)}\n")
        resultados = buscar(args.pergunta, args.k)
        if not resultados:
            print("Nenhum trecho com score > 0: nenhum termo da pergunta aparece na base.")
        for pos, t in enumerate(resultados, start=1):
            print(f"{pos}. {t['score']:6.2f}  {t['doc']} v{t['versao']} · {t['secao']}  (posição {t['posicao']})")
            print(f"   {t['texto'][:160].strip().replace(chr(10), ' · ')}...")
    except NotImplementedError as erro:
        print(f"Ainda não implementado. {erro}")
        return 1
    except ImportError as erro:
        print(f"Dependência ausente ({erro.name}). Rode: pip install -r requirements-lab4.txt")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(_cli())
