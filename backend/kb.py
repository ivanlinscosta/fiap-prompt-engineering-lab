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
import functools
import json
import re
import sys
from pathlib import Path

import config

VETORES_PATH = config.KB_INDEX_DIR / "vetores.npy"
META_PATH = config.KB_INDEX_DIR / "meta.json"


_SECAO = re.compile(r"^(?P<secao>\d+(?:\.\d+)*)\s+(?P<titulo>.+)$")
_CABECALHO = re.compile(r"^-\s*(?P<chave>[^:]+):\s*(?P<valor>.+)$")


def trechos(pasta: Path | str = config.DATASET_DIR) -> list[dict]:
    """Lê os arquivos quantum_*.md da pasta e divide cada um por seção "## ".

    Devolve uma lista de dicionários, um por seção:
        {
            "doc": "quantum_returns.md",
            "secao": "3.1",              # número da seção, como aparece no "## "
            "titulo": "Direito de arrependimento: prazo para devolver",
            "versao": "3.2",             # do cabeçalho do documento
            "vigencia": "2026-01-01",    # do cabeçalho do documento
            "texto": "...conteúdo da seção...",
        }
    """
    resultado: list[dict] = []
    for arquivo in sorted(Path(pasta).glob("quantum_*.md")):
        conteudo = arquivo.read_text(encoding="utf-8")
        cabecalho, *blocos = re.split(r"^## ", conteudo, flags=re.MULTILINE)

        meta = {}
        for linha in cabecalho.splitlines():
            m = _CABECALHO.match(linha.strip())
            if m:
                meta[m["chave"].strip().lower()] = m["valor"].strip()

        for bloco in blocos:
            titulo_bruto, _, corpo = bloco.partition("\n")
            m = _SECAO.match(titulo_bruto.strip())
            secao = m["secao"] if m else titulo_bruto.strip()
            titulo = m["titulo"].strip() if m else titulo_bruto.strip()
            texto = " ".join(corpo.split())  # uma linha só, como a API devolve
            if not texto:
                continue
            resultado.append(
                {
                    "doc": arquivo.name,
                    "secao": secao,
                    "titulo": titulo,
                    "versao": meta.get("versão", ""),
                    "vigencia": meta.get("vigência", ""),
                    "texto": texto,
                }
            )
    return resultado


@functools.lru_cache(maxsize=1)
def _modelo():
    """Carrega o modelo de embeddings local uma vez só por processo."""
    from sentence_transformers import SentenceTransformer

    return SentenceTransformer(config.EMBEDDING_MODEL)


def _usa_api() -> bool:
    """Modelos "text-embedding-*" rodam pela API da OpenAI (ou gateway compatível), sem PyTorch."""
    return config.EMBEDDING_MODEL.startswith("text-embedding")


def _embutir(textos: list[str], tipo: str):
    """Devolve a matriz de embeddings normalizados. tipo é "passage" (trecho) ou "query" (pergunta).

    - Modelo local (ex.: intfloat/multilingual-e5-small): usa os prefixos "passage: " e "query: ".
    - Modelo por API (EMBEDDING_MODEL=text-embedding-3-small): sem prefixos; usa LLM_API_KEY do .env.
    """
    import numpy as np

    if _usa_api():
        import os

        from openai import OpenAI

        cliente = OpenAI(
            api_key=config.LLM_API_KEY,
            base_url=os.getenv("LLM_BASE_URL", "").strip() or None,
            timeout=30.0,
        )
        resp = cliente.embeddings.create(model=config.EMBEDDING_MODEL, input=textos)
        vetores = np.array([d.embedding for d in resp.data], dtype="float32")
        normas = np.linalg.norm(vetores, axis=1, keepdims=True)
        return vetores / np.where(normas == 0, 1, normas)

    prefixados = [f"{tipo}: {t}" for t in textos]
    try:
        return _modelo().encode(prefixados, normalize_embeddings=True)
    except (ImportError, OSError) as erro:
        # PyTorch ausente ou bloqueado pelo sistema: o mesmo modelo roda pelo ONNX Runtime.
        _avisar_onnx(erro)
        return _embutir_onnx(prefixados)


_avisou_onnx = False


def _avisar_onnx(erro: Exception) -> None:
    global _avisou_onnx
    if not _avisou_onnx:
        print(f"PyTorch indisponível ({type(erro).__name__}). Usando o ONNX Runtime para os embeddings.")
        _avisou_onnx = True


@functools.lru_cache(maxsize=1)
def _onnx():
    """Tokenizador e sessão ONNX do modelo de embeddings (baixados do Hugging Face na 1ª vez)."""
    import onnxruntime as ort
    from huggingface_hub import hf_hub_download, list_repo_files
    from tokenizers import Tokenizer

    repo = config.EMBEDDING_MODEL
    arquivos = list_repo_files(repo)
    onnx = "onnx/model.onnx" if "onnx/model.onnx" in arquivos else next(
        (a for a in arquivos if a.endswith(".onnx")), None
    )
    if onnx is None:
        raise FileNotFoundError(f"O repositório {repo} não tem arquivo .onnx.")

    tokenizador = Tokenizer.from_file(hf_hub_download(repo, "tokenizer.json"))
    pad = tokenizador.token_to_id("<pad>")
    tokenizador.enable_padding(pad_id=pad if pad is not None else 0, pad_token="<pad>")
    tokenizador.enable_truncation(max_length=512)
    sessao = ort.InferenceSession(hf_hub_download(repo, onnx), providers=["CPUExecutionProvider"])
    return tokenizador, sessao


def _embutir_onnx(prefixados: list[str]):
    """Média dos vetores dos tokens (mean pooling) e normalização, como o e5 espera."""
    import numpy as np

    tokenizador, sessao = _onnx()
    lotes = []
    for i in range(0, len(prefixados), 16):
        codigos = tokenizador.encode_batch(prefixados[i : i + 16])
        ids = np.array([c.ids for c in codigos], dtype="int64")
        mascara = np.array([c.attention_mask for c in codigos], dtype="int64")
        entradas = {"input_ids": ids, "attention_mask": mascara}
        if "token_type_ids" in {e.name for e in sessao.get_inputs()}:
            entradas["token_type_ids"] = np.zeros_like(ids)
        estados = sessao.run(None, entradas)[0]            # (lote, tokens, dimensões)
        peso = mascara[..., None].astype("float32")
        vetores = (estados * peso).sum(axis=1) / np.clip(peso.sum(axis=1), 1e-9, None)
        lotes.append(vetores / np.linalg.norm(vetores, axis=1, keepdims=True))
    return np.concatenate(lotes).astype("float32")


def _texto_passagem(t: dict) -> str:
    # O título entra junto: ele costuma trazer as palavras que o cliente usa.
    return f"{t['titulo']}. {t['texto']}"


def indexar() -> None:
    """Gera os embeddings de todos os trechos e grava o índice em kb_index/.

    Arquivos gerados:
        kb_index/vetores.npy  -> matriz (n_trechos, dim) com embeddings normalizados
        kb_index/meta.json    -> lista de trechos na mesma ordem das linhas da matriz
    """
    import numpy as np

    base = trechos()
    if not base:
        raise FileNotFoundError(
            f"Nenhum quantum_*.md em {config.DATASET_DIR}. Rode antes: python baixar_kb.py"
        )
    vetores = _embutir([_texto_passagem(t) for t in base], "passage")

    config.KB_INDEX_DIR.mkdir(exist_ok=True)
    np.save(VETORES_PATH, vetores)
    META_PATH.write_text(json.dumps(base, ensure_ascii=False, indent=2), encoding="utf-8")
    (config.KB_INDEX_DIR / "modelo.txt").write_text(config.EMBEDDING_MODEL, encoding="utf-8")
    _indice.cache_clear()
    print(f"{len(base)} trechos indexados de {len({t['doc'] for t in base})} documentos.")


@functools.lru_cache(maxsize=1)
def _indice():
    """Carrega vetores e metadados do disco uma vez só por processo."""
    import numpy as np

    vetores = np.load(VETORES_PATH)
    meta = json.loads(META_PATH.read_text(encoding="utf-8"))
    return vetores, meta


def _conferir_modelo() -> None:
    """Vetores de modelos diferentes não são comparáveis: o índice precisa ser do modelo atual."""
    marca = config.KB_INDEX_DIR / "modelo.txt"
    if marca.exists() and marca.read_text(encoding="utf-8").strip() != config.EMBEDDING_MODEL:
        raise RuntimeError(
            f"O índice foi gerado com outro modelo ({marca.read_text(encoding='utf-8').strip()}). "
            f"Rode de novo: python kb.py indexar"
        )


def buscar(pergunta: str, k: int = 3) -> list[dict]:
    """Devolve os k trechos mais parecidos com a pergunta, do maior para o menor score.

    Cada item é o dicionário de meta.json acrescido de "score" (float, cosseno de 0 a 1):
        {"doc": "...", "secao": "...", "versao": "...", "vigencia": "...", "texto": "...", "score": 0.84}
    """
    import numpy as np

    _conferir_modelo()
    vetores, meta = _indice()
    consulta = _embutir([pergunta], "query")[0]
    scores = vetores @ consulta  # vetores normalizados: produto escalar = cosseno
    melhores = np.argsort(-scores)[:k]
    return [dict(meta[i], score=float(scores[i])) for i in melhores]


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
