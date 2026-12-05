"""Base de conhecimento das políticas da Quantum Commerce (Lab 2 · Parte 1).

Os documentos vêm da Quantum Commerce API (/api/v1/kb). Baixe para dataset/ com:
    python baixar_kb.py

Pipeline:
    trechos(pasta)  -> lê cada quantum_*.md e divide por "## seção"
    indexar()       -> gera os embeddings dos trechos e grava kb_index/vetores.npy e kb_index/meta.json
    buscar(p, k=3)  -> gera o embedding da pergunta e devolve o top-k por similaridade de cosseno

CLI:
    python kb.py indexar
    python kb.py buscar "Quantos dias tenho para devolver?"

Lembretes para o modelo intfloat/multilingual-e5-small (config.EMBEDDING_MODEL):
  - Trechos da base recebem o prefixo "passage: "; perguntas recebem "query: ".
  - Use normalize_embeddings=True em model.encode(): assim o produto escalar é o cosseno.
  - Use o MESMO modelo na indexação e na busca. Trocou o modelo? Rode indexar de novo.

Dependências: pip install -r requirements-lab2.txt
Importe numpy e sentence_transformers DENTRO das funções, para o backend subir sem elas.
"""

import argparse
import json
import re
import sys
from functools import lru_cache
from pathlib import Path

import config

VETORES_PATH = config.KB_INDEX_DIR / "vetores.npy"
META_PATH = config.KB_INDEX_DIR / "meta.json"


def trechos(pasta: Path | str = config.DATASET_DIR) -> list[dict]:
    """Lê os arquivos quantum_*.md da pasta e divide cada um por seção "## ".

    Devolve uma lista de dicionários, um por seção:
        {
            "doc": "quantum_returns.md",
            "secao": "3.1",              # número/título da seção, como aparece no "## "
            "versao": "2.0",             # do cabeçalho do documento
            "vigencia": "2026-01-01",    # do cabeçalho do documento
            "texto": "...conteúdo da seção...",
        }
    """
    resultado = []
    for arquivo in sorted(Path(pasta).glob("quantum_*.md")):
        cabecalho, *secoes = re.split(r"^## ", arquivo.read_text(encoding="utf-8"), flags=re.MULTILINE)
        meta = dict(re.findall(r"^-\s*([^:]+):\s*(.+)$", cabecalho, flags=re.MULTILINE))
        for bloco in secoes:
            titulo, _, corpo = bloco.partition("\n")
            numero, _, nome = titulo.strip().partition(" ")
            texto = " ".join(corpo.split())
            if texto:
                resultado.append(
                    {
                        "doc": arquivo.name,
                        "secao": numero,
                        "titulo": nome.strip(),
                        "versao": meta.get("Versão", ""),
                        "vigencia": meta.get("Vigência", ""),
                        "texto": texto,
                    }
                )
    return resultado


def indexar() -> None:
    """Gera os embeddings de todos os trechos e grava o índice em kb_index/.

    Arquivos gerados:
        kb_index/vetores.npy  -> matriz (n_trechos, dim) com embeddings normalizados
        kb_index/meta.json    -> lista de trechos na mesma ordem das linhas da matriz
    """
    import numpy as np

    ts = trechos()
    if not ts:
        raise FileNotFoundError(f"Nenhum quantum_*.md em {config.DATASET_DIR}. Rode: python baixar_kb.py")
    vetores = _modelo().encode(
        [f"passage: {t['titulo']}. {t['texto']}" for t in ts], normalize_embeddings=True
    )
    config.KB_INDEX_DIR.mkdir(exist_ok=True)
    np.save(VETORES_PATH, vetores)
    META_PATH.write_text(
        json.dumps({"modelo": config.EMBEDDING_MODEL, "trechos": ts}, ensure_ascii=False, indent=1),
        encoding="utf-8",
    )
    _indice.cache_clear()


def buscar(pergunta: str, k: int = 3) -> list[dict]:
    """Devolve os k trechos mais parecidos com a pergunta, do maior para o menor score.

    Cada item é o dicionário de meta.json acrescido de "score" (float, cosseno de 0 a 1):
        {"doc": "...", "secao": "...", "versao": "...", "vigencia": "...", "texto": "...", "score": 0.84}
    """
    import numpy as np

    vetores, meta = _indice()
    q = _modelo().encode("query: " + pergunta, normalize_embeddings=True)
    scores = vetores @ q
    return [{**meta[i], "score": float(scores[i])} for i in np.argsort(-scores)[:k]]


@lru_cache(maxsize=1)
def _modelo():
    from sentence_transformers import SentenceTransformer

    return SentenceTransformer(config.EMBEDDING_MODEL)


@lru_cache(maxsize=1)
def _indice():
    import numpy as np

    meta = json.loads(META_PATH.read_text(encoding="utf-8"))
    if meta["modelo"] != config.EMBEDDING_MODEL:
        raise RuntimeError(f"Índice gerado com {meta['modelo']}. Rode: python kb.py indexar")
    return np.load(VETORES_PATH), meta["trechos"]


def _cli() -> int:
    parser = argparse.ArgumentParser(description="Base de conhecimento da Quantum Commerce")
    sub = parser.add_subparsers(dest="comando", required=True)
    sub.add_parser("indexar", help=f"indexa os quantum_*.md de {config.DATASET_DIR}")
    p_buscar = sub.add_parser("buscar", help="busca os trechos mais parecidos com a pergunta")
    p_buscar.add_argument("pergunta")
    p_buscar.add_argument("-k", type=int, default=3)
    args = parser.parse_args()

    try:
        if args.comando == "indexar":
            indexar()
            print(f"Índice gravado em {config.KB_INDEX_DIR} (modelo {config.EMBEDDING_MODEL})")
        else:
            for pos, t in enumerate(buscar(args.pergunta, args.k), start=1):
                marca = "ok " if t["score"] >= config.KB_LIMIAR else "   "
                print(f"{pos}. {marca}{t['score']:.3f}  {t['doc']} · {t['secao']}")
                print(f"   {t['texto'][:160].strip()}...")
            print(f"\n(limiar atual: {config.KB_LIMIAR:.2f})")
    except NotImplementedError as erro:
        print(f"Ainda não implementado. {erro}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(_cli())
