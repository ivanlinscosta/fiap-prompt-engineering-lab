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

Os embeddings são gerados pelo endpoint OpenAI-compatible do gateway FIAP:
  - Trechos recebem o prefixo "passage: "; perguntas recebem "query: ".
  - Os vetores são normalizados; o produto escalar entre vetores normalizados é o cosseno.
  - O mesmo modelo EMBEDDING_MODEL deve ser usado na indexação e na busca.
"""

import argparse
import json
import re
import sys
from functools import lru_cache
from pathlib import Path

import httpx

import config

VETORES_PATH = config.KB_INDEX_DIR / "vetores.npy"
META_PATH = config.KB_INDEX_DIR / "meta.json"


# Alterado GRUPO 3 — Antes: os trechos eram separados manualmente sem título ou cache do índice.
# Foi alterado: a leitura passou a usar expressão regular, extrair título e listar metadados completos.
# Como ficou: cada trecho contém doc, secao, titulo, versao, vigencia e texto normalizado.
def trechos(pasta: Path | str = config.DATASET_DIR) -> list[dict]:
    """Lê os arquivos quantum_*.md da pasta e divide cada um por seção "## "."""
    resultado = []
    for arquivo in sorted(Path(pasta).glob("quantum_*.md")):
        cabecalho, *secoes = re.split(
            r"^## ",
            arquivo.read_text(encoding="utf-8"),
            flags=re.MULTILINE,
        )
        meta = dict(
            re.findall(
                r"^-\s*([^:]+):\s*(.+)$",
                cabecalho,
                flags=re.MULTILINE,
            )
        )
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


# Alterado GRUPO 3 — Antes: indexar() usava chamadas FIAP avulsas e gravava o meta como lista simples.
# Foi alterado: usa os títulos junto ao texto e grava modelo e trechos em um único objeto JSON.
# Como ficou: o índice identifica o modelo usado e permite validação antes da busca.
def indexar() -> None:
    """Gera os embeddings dos trechos e grava vetores.npy e meta.json."""
    import numpy as np

    ts = trechos()
    if not ts:
        raise FileNotFoundError(
            f"Nenhum quantum_*.md em {config.DATASET_DIR}. Rode: python baixar_kb.py"
        )

    vetores = _embed(
        [f"passage: {t['titulo']}. {t['texto']}" for t in ts]
    )
    vetores = vetores / np.maximum(
        np.linalg.norm(vetores, axis=1, keepdims=True),
        1e-12,
    )

    config.KB_INDEX_DIR.mkdir(exist_ok=True)
    np.save(VETORES_PATH, vetores)
    META_PATH.write_text(
        json.dumps(
            {"modelo": config.EMBEDDING_MODEL, "trechos": ts},
            ensure_ascii=False,
            indent=1,
        ),
        encoding="utf-8",
    )
    _indice.cache_clear()


# Alterado GRUPO 3 — Antes: não havia uma função comum de embeddings adaptada ao gateway.
# Foi alterado: criada _embed() com autenticação Bearer e POST em /embeddings.
# Como ficou: indexar e buscar usam o mesmo modelo público ou FIAP configurado e vetores normalizados.
def _embed(textos: list[str]):
    import numpy as np

    modelo = config.EMBEDDING_MODEL
    if modelo == "intfloat/multilingual-e5-small":
        from sentence_transformers import SentenceTransformer

        encoder = SentenceTransformer(modelo)
        vetores = encoder.encode(textos, normalize_embeddings=True, convert_to_numpy=True)
        return np.asarray(vetores, dtype=np.float32)

    response = httpx.post(
        f"{config.LLM_BASE_URL}/embeddings",
        headers={
            "Authorization": f"Bearer {config.LLM_API_KEY}",
            "Content-Type": "application/json",
        },
        json={"model": modelo, "input": textos},
        timeout=60.0,
    )
    response.raise_for_status()
    dados = response.json()["data"]
    dados.sort(key=lambda item: item["index"])
    return np.asarray(
        [item["embedding"] for item in dados],
        dtype=np.float32,
    )


# Alterado GRUPO 3 — Antes: buscar() carregava cada índice diretamente e não validava modelo.
# Foi alterado: usa cache por _indice(), valida modelo novo e aceita índice legado por compatibilidade.
# Como ficou: buscar retorna os trechos com score real de similaridade de cosseno.
def buscar(pergunta: str, k: int = 3) -> list[dict]:
    """Devolve os k trechos mais parecidos com a pergunta, do maior para o menor score."""
    import numpy as np

    vetores, meta = _indice()
    query = _embed(["query: " + pergunta])[0]
    query = query / max(np.linalg.norm(query), 1e-12)
    scores = vetores @ query
    indices = np.argsort(-scores)[:k]
    return [
        {**meta[int(indice)], "score": float(scores[int(indice)])}
        for indice in indices
    ]


@lru_cache(maxsize=1)
def _indice():
    import numpy as np

    if not VETORES_PATH.exists() or not META_PATH.exists():
        raise RuntimeError("Índice da base não encontrado. Execute: python kb.py indexar")

    dados = json.loads(META_PATH.read_text(encoding="utf-8"))

    if isinstance(dados, dict):
        modelo = dados.get("modelo")
        if modelo and modelo != config.EMBEDDING_MODEL:
            raise RuntimeError(
                f"Índice gerado com {modelo}. Rode: python kb.py indexar"
            )
        trechos_meta = dados["trechos"]
    else:
        trechos_meta = dados

    return np.load(VETORES_PATH), trechos_meta


@lru_cache(maxsize=1)
def _modelo():
    return config.EMBEDDING_MODEL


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
    except (FileNotFoundError, RuntimeError) as erro:
        print(f"Erro na base de conhecimento: {erro}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(_cli())
