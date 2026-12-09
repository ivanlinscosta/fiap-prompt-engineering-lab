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
from pathlib import Path

import httpx

import config

VETORES_PATH = config.KB_INDEX_DIR / "vetores.npy"
META_PATH = config.KB_INDEX_DIR / "meta.json"


def trechos(pasta: Path | str = config.DATASET_DIR) -> list[dict]:
    """Lê os arquivos quantum_*.md e divide cada documento por seções "## "."""
    # Alterado GRUPO 3 — Antes: o método levantava NotImplementedError.
    # Foi alterado: passou a ler cada quantum_*.md e dividir o conteúdo por títulos ##.
    # Como ficou: devolve doc, secao, versao, vigencia e texto dos 42 trechos.
    resultado: list[dict] = []

    for arquivo in sorted(Path(pasta).glob("quantum_*.md")):
        texto_arquivo = arquivo.read_text(encoding="utf-8")
        versao = vigencia = ""

        for linha in texto_arquivo.splitlines():
            if linha.startswith("- Versão:"):
                versao = linha.split(":", 1)[1].strip()
            elif linha.startswith("- Vigência:"):
                vigencia = linha.split(":", 1)[1].strip()

        partes = re.split(r"(?m)^##\s+", texto_arquivo)
        for parte in partes[1:]:
            linhas = parte.strip().splitlines()
            if not linhas:
                continue
            cabecalho = linhas[0].strip()
            corpo = "\n".join(linhas[1:] if len(linhas) > 1 else []).strip()
            secao = cabecalho.split(maxsplit=1)[0] if cabecalho else ""
            if corpo:
                resultado.append({
                    "doc": arquivo.name,
                    "secao": secao,
                    "versao": versao,
                    "vigencia": vigencia,
                    "texto": corpo,
                })

    return resultado


def indexar() -> None:
    """Gera os embeddings da base com fiap-embedding e grava vetores.npy e meta.json."""
    # Alterado GRUPO 3 — Antes: o método de indexação não estava implementado.
    # Foi alterado: gera vetores pelo endpoint /embeddings com fiap-embedding.
    # Como ficou: grava vetores.npy normalizados e meta.json no diretório kb_index.

    import numpy as np

    ts = trechos()
    if not ts:
        raise RuntimeError(f"Nenhum arquivo quantum_*.md encontrado em {config.DATASET_DIR}")

    textos = ["passage: " + item["texto"] for item in ts]
    vetores = _embed(textos)
    vetores = vetores / np.maximum(np.linalg.norm(vetores, axis=1, keepdims=True), 1e-12)

    config.KB_INDEX_DIR.mkdir(parents=True, exist_ok=True)
    np.save(VETORES_PATH, vetores)
    META_PATH.write_text(json.dumps(ts, ensure_ascii=False, indent=2), encoding="utf-8")


_CACHE: tuple | None = None


def _embed(textos: list[str]):
    # Alterado GRUPO 3 — Antes: não havia chamada de embeddings.
    # Foi alterado: adicionada autenticação Bearer e POST no gateway FIAP.
    # Como ficou: envia passage/query e recebe embeddings ordenados pelo campo index.

    import numpy as np

    response = httpx.post(
        f"{config.LLM_BASE_URL}/embeddings",
        headers={
            "Authorization": f"Bearer {config.LLM_API_KEY}",
            "Content-Type": "application/json",
        },
        json={"model": config.EMBEDDING_MODEL, "input": textos},
        timeout=60.0,
    )
    response.raise_for_status()
    dados = response.json()["data"]
    dados.sort(key=lambda item: item["index"])
    return np.asarray([item["embedding"] for item in dados], dtype=np.float32)


def buscar(pergunta: str, k: int = 3) -> list[dict]:
    """Devolve os k trechos mais parecidos com a pergunta."""
    # Alterado GRUPO 3 — Antes: a busca levantava NotImplementedError.
    # Foi alterado: gera embedding da pergunta e calcula produto escalar dos vetores normalizados.
    # Como ficou: retorna os k trechos com maior score de similaridade de cosseno.

    import numpy as np

    global _CACHE
    if _CACHE is None:
        if not VETORES_PATH.exists() or not META_PATH.exists():
            raise RuntimeError("Índice da base não encontrado. Execute: python kb.py indexar")
        vetores = np.load(VETORES_PATH)
        meta = json.loads(META_PATH.read_text(encoding="utf-8"))
        _CACHE = (vetores, meta)

    vetores, meta = _CACHE
    query = _embed(["query: " + pergunta])[0]
    query = query / max(np.linalg.norm(query), 1e-12)
    scores = vetores @ query
    indices = np.argsort(-scores)[:k]

    resultado = []
    for indice in indices:
        item = dict(meta[int(indice)])
        item["score"] = float(scores[int(indice)])
        resultado.append(item)
    return resultado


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
