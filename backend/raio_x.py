"""Raio-X do agente v1 do grupo (Aula 03 · abertura do Lab 1). Completo.

A pergunta da aula: o seu v1 encontra a informação CERTA ou só algo PARECIDO?

O Raio-X usa o kb.trechos() que o grupo escreveu na Aula 02 para cortar a base ATUALIZADA: o dataset/
e o dataset_lab3/, que traz uma versão antiga da política de devolução e uma garantia estendida nova.
Depois gera os embeddings como o v1 ("passage: " + título + texto) e busca em memória, sem filtro,
do mesmo jeito que o kb.buscar() do v1. Nada é gravado: o kb_index/ do grupo não muda.

Uso:
    python raio_x.py
    python raio_x.py --pergunta "Quantos dias eu tenho para devolver um produto por arrependimento?"

Aula 04 · abertura do Lab 1: o Raio-X do agente v2 (kb_qdrant.buscar, com o filtro de vigência) nas
perguntas que o cliente escreve de verdade: o nome exato de um status ou plano, a gíria, a conversa.
    python raio_x.py --versao v2
"""

import argparse
import sys
from functools import lru_cache
from pathlib import Path

import chunkers
import config
import metricas

PASTAS = [config.DATASET_DIR, config.DATASET_LAB3_DIR]


@lru_cache(maxsize=1)
def _indice() -> tuple:
    """Os trechos do v1 do grupo sobre a base atualizada, com os vetores. Lança NotImplementedError
    se o kb.trechos() do grupo ainda for o TODO da Aula 02."""
    import kb
    import numpy as np

    import kb_qdrant

    trechos = []
    for pasta in PASTAS:
        if not Path(pasta).exists():
            continue
        meta = {d["arquivo"].name: d for d in chunkers.documentos([pasta])}
        for t in kb.trechos(pasta):
            d = meta.get(t["doc"])
            # O trechos() do v1 usa o nome do arquivo como doc; o cabeçalho diz de qual documento ele é versão.
            trechos.append({
                **t,
                "doc": d["doc"] if d else t["doc"],
                "versao": d["versao"] if d else t.get("versao", ""),
                "status": d["status"] if d else "vigente",
                "estrategia": "v1 do grupo",
            })
    if not trechos:
        raise FileNotFoundError(f"Nenhum quantum_*.md em {config.DATASET_DIR}. Rode antes: python baixar_kb.py")
    textos = ["passage: " + (f"{t['titulo']}. " if t.get("titulo") else "") + t["texto"] for t in trechos]
    vetores = kb_qdrant.modelo().encode(textos, normalize_embeddings=True, batch_size=32)
    return np.asarray(vetores), trechos


def buscar(pergunta: str, k: int = 3) -> list[dict]:
    """A busca do v1 do grupo: cosseno em memória, top-k, sem filtro de versão."""
    import numpy as np

    import kb_qdrant

    vetores, trechos = _indice()
    q = kb_qdrant.modelo().encode("query: " + pergunta, normalize_embeddings=True)
    scores = vetores @ q
    return [{**trechos[i], "score": float(scores[i])} for i in np.argsort(-scores)[:k]]


def raio_x(perguntas: list[dict], k: int = 3) -> dict:
    """Roda o v1 do grupo nas perguntas e resume o que ele acerta, o que traz de velho e o que deixa passar."""
    linhas = []
    for p in perguntas:
        res = buscar(p["pergunta"], k=10)
        top = res[:k]
        linhas.append({
            "id": p["id"], "pergunta": p["pergunta"], "armadilha": p["armadilha"], "tem_resposta": bool(p["tem_resposta"]),
            "score": round(res[0]["score"], 4), "posicao": metricas.posicao(res, p),
            "substituido_em": next((i for i, c in enumerate(top, 1) if c["status"] != "vigente"), None),
            "passa_limiar": res[0]["score"] >= config.KB_LIMIAR,
            "top": [{"doc": c["doc"], "secao": c["secao"], "versao": c["versao"], "status": c["status"],
                     "score": round(c["score"], 4), "texto": c["texto"][:220]} for c in top],
        })
    com = [x for x in linhas if x["tem_resposta"]]
    sem = [x for x in linhas if not x["tem_resposta"]]
    return {
        "k": k,
        "limiar": config.KB_LIMIAR,
        "trechos": len(_indice()[1]),
        "hit": sum(bool(x["posicao"] and x["posicao"] <= k) for x in com),
        "com_resposta": len(com),
        "com_substituido": sum(bool(x["substituido_em"]) for x in linhas),
        "sem_resposta": len(sem),
        "sem_resposta_passam": sum(x["passa_limiar"] for x in sem),
        "linhas": linhas,
    }


# ---------------------------------------------------------------- Aula 04 · Raio-X do agente v2

# Perguntas no jeito do cliente: não estão em perguntas_teste_v2.json, que foi escrito com as palavras
# da política. "evidencia" é o trecho literal que a busca precisa trazer (metricas.acerta).
PERGUNTAS_V2 = [
    {"id": "r01", "armadilha": "nome_exato", "pergunta": "o pedido tá pending faz tempo",
     "doc_esperado": "quantum_shipping.md", "secao_esperada": "2.2",
     "evidencia": "Pendente (pending): pedido recebido, aguardando a confirmação do pagamento"},
    {"id": "r02", "armadilha": "nome_exato", "pergunta": "o Quantum Care Plus tem franquia?",
     "doc_esperado": "quantum_care.md", "secao_esperada": "2.1",
     "evidencia": "Quantum Care Plus | 24 meses | sim | não | R$ 150,00"},
    {"id": "r03", "armadilha": "giria", "pergunta": "o celular chegou todo zoado, e agora?",
     "doc_esperado": "quantum_damage.md", "secao_esperada": "2.1",
     "evidencia": "A avaria precisa ser comunicada em até 7 dias corridos após a entrega"},
    {"id": "r04", "armadilha": "giria", "pergunta": "me arrependi da compra",
     "doc_esperado": "quantum_returns.md", "secao_esperada": "3.1", "evidencia": "em até 30 dias corridos"},
    {"id": "r05", "armadilha": "giria", "pergunta": "o rastreio tá parado há 12 dias úteis",
     "doc_esperado": "quantum_damage.md", "secao_esperada": "3.1",
     "evidencia": "sem atualização por mais de 10 dias úteis"},
    {"id": "r06", "armadilha": "conversa",
     "pergunta": "oi, tudo bem? comprei um fone semana passada, abri e não curti. dá pra mandar de volta?",
     "doc_esperado": "quantum_returns.md", "secao_esperada": "3.3",
     "evidencia": "fones intra-auriculares e produtos de higiene pessoal com a embalagem interna aberta"},
]


def raio_x_v2(perguntas: list[dict] = PERGUNTAS_V2, k: int = 3) -> dict:
    """O agente v2 (Qdrant, só vigentes) nas perguntas do jeito do cliente: onde a evidência cai."""
    import kb_qdrant

    linhas = []
    for p in perguntas:
        res = kb_qdrant.buscar(p["pergunta"], k=10, filtro_vigente=True)
        pos = metricas.posicao(res, {**p, "tem_resposta": True})
        linhas.append({"id": p["id"], "armadilha": p["armadilha"], "pergunta": p["pergunta"],
                       "posicao": pos, "acertou": bool(pos and pos <= k),
                       "esperado": f'{p["doc_esperado"]} · {p["secao_esperada"]}',
                       "top": [{"doc": c["doc"], "secao": c["secao"], "score": round(c["score"], 4)} for c in res[:k]]})
    return {"k": k, "hit": sum(x["acertou"] for x in linhas), "total": len(linhas), "linhas": linhas}


def _main_v2() -> int:
    try:
        r = raio_x_v2()
    except NotImplementedError as erro:
        print(f"O seu v2 ainda não está completo: {erro}. Termine a Aula 03 antes.")
        return 1
    except RuntimeError as erro:
        if "already accessed" in str(erro):
            print("A pasta do Qdrant está em uso (o uvicorn?). Pare o servidor e rode de novo.")
            return 1
        raise
    print(f"Seu v2 ({config.QDRANT_COLECAO}, status = vigente, top-{r['k']}) nas perguntas do jeito do cliente\n")
    for x in r["linhas"]:
        onde = f"evidência na posição {x['posicao']}" if x["posicao"] else "evidência fora do top-10"
        marca = "ok  " if x["acertou"] else "ERRA"
        top1 = x["top"][0] if x["top"] else {"doc": "—", "secao": "", "score": 0}
        print(f"{x['id']}  {marca}  {x['armadilha']:<11} {onde:<26} top-1: {top1['doc']} · {top1['secao']} ({top1['score']:.3f})")
        print(f"      {x['pergunta']}")
        if not x["acertou"]:
            print(f"      esperado: {x['esperado']}")
    print(f"\nAcerto da busca (Hit@{r['k']}): {r['hit']}/{r['total']}")
    print("O embedding entende a ideia, mas dilui o termo exato (pending) e se perde quando a pergunta vem com")
    print("gíria ou conversa em volta. O Lab 1 junta a busca por palavras (BM25), a fusão (RRF) e um reranker.")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Raio-X do agente v1 do grupo diante da base atualizada")
    parser.add_argument("--pergunta", help="uma pergunta só, com o top-3")
    parser.add_argument("--versao", choices=["v1", "v2"], default="v1",
                        help="v2 (Aula 04): o agente v2 nas perguntas do jeito do cliente")
    args = parser.parse_args()
    if args.versao == "v2":
        return _main_v2()
    try:
        if args.pergunta:
            for i, t in enumerate(buscar(args.pergunta), start=1):
                velho = "  [SUBSTITUÍDO]" if t["status"] != "vigente" else ""
                print(f"{i}. {t['score']:.3f}  {t['doc']} v{t['versao']} · {t['secao']}{velho}")
                print(f"   {t['texto'][:160]}...")
            return 0
        r = raio_x(metricas.carregar_perguntas(incluir_grupo=True))
    except NotImplementedError as erro:
        print(f"O seu v1 ainda não está completo: {erro}. O Raio-X usa o kb.trechos() da Aula 02.")
        return 1
    except FileNotFoundError as erro:
        print(erro)
        return 1

    print(f"Seu v1 (kb.trechos do grupo) sobre a base atualizada: {r['trechos']} trechos, top-{r['k']}, sem filtro\n")
    for x in r["linhas"]:
        top1 = x["top"][0]
        if x["tem_resposta"]:
            onde = f"evidência na posição {x['posicao']}" if x["posicao"] else "evidência fora do top-10"
        else:
            onde = "sem resposta: " + ("PASSA do seu limiar" if x["passa_limiar"] else "fica abaixo do seu limiar")
        velho = f"  [SUBSTITUÍDO na posição {x['substituido_em']}]" if x["substituido_em"] else ""
        print(f"{x['id']}  {x['score']:.3f}  {x['armadilha']:<17} {onde:<38} top-1: {top1['doc']} v{top1['versao']} · {top1['secao']}{velho}")
    print(f"\nAcerto da busca (Hit@{r['k']}): {r['hit']}/{r['com_resposta']}")
    print(f"Perguntas com um trecho SUBSTITUÍDO no top-{r['k']}: {r['com_substituido']}")
    print(f"Perguntas sem resposta que passam do seu limiar ({r['limiar']:.2f}): {r['sem_resposta_passam']}/{r['sem_resposta']}")
    print("\nA busca acha algo parecido quase sempre. A pergunta do Lab 1 é se ela acha a informação certa e vigente.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
