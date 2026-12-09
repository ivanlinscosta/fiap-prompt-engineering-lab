"""Configuração do backend, lida do arquivo .env.

Copie .env.example para .env e ajuste os valores. Nunca versione o .env.
"""

import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")


def _ler(nome: str, padrao: str = "") -> str:
    return os.getenv(nome, padrao).strip()


# Front autorizado no CORS. Aceita mais de uma origem separada por vírgula.
FRONT_URL = _ler("FRONT_URL", "http://localhost:5173")
FRONT_ORIGENS = [origem.strip() for origem in FRONT_URL.split(",") if origem.strip()]

# APIs da Quantum Commerce (sem autenticação; o X-Lab-Group identifica o grupo)
QUANTUM_API_URL = _ler(
    "QUANTUM_API_URL", "https://tool-automation-fiap-production.up.railway.app/api/v1"
).rstrip("/")
QUANTUM_LAB_GROUP = _ler("QUANTUM_LAB_GROUP", "anonymous")
QUANTUM_API_MODE = _ler("QUANTUM_API_MODE", "mock").lower()  # mock | real

# LLM
LLM_PROVIDER = _ler("LLM_PROVIDER", "mock").lower()  # mock | openai | anthropic | gemini
LLM_API_KEY = _ler("LLM_API_KEY")
LLM_MODEL = _ler("LLM_MODEL")  # ex.: o mesmo modelo usado na Aula 01
# Alterado GRUPO 3 — Antes: não existia URL própria do gateway LLM.
# Foi alterado: LLM_BASE_URL passou a ser lida do ambiente com fallback para OpenAI.
# Como ficou: o cliente OpenAI usa https://fiap-ai-gateway-production.up.railway.app/v1.
LLM_BASE_URL = _ler("LLM_BASE_URL", "https://api.openai.com/v1").rstrip("/")

# Base de conhecimento (Lab 2)
# Alterado GRUPO 3 — Antes: EMBEDDING_MODEL apontava para Hugging Face e KB_LIMIAR era 0.80.
# Foi alterado: o ambiente passou a usar fiap-embedding e limiar 0.60.
# Como ficou: a busca aceita o score real observado de 0.669 para a pergunta de devolução.
EMBEDDING_MODEL = _ler("EMBEDDING_MODEL", "intfloat/multilingual-e5-small")
KB_LIMIAR = float(_ler("KB_LIMIAR", "0.80"))
DATASET_DIR = (BASE_DIR / _ler("DATASET_DIR", "../dataset")).resolve()
KB_INDEX_DIR = BASE_DIR / "kb_index"

if QUANTUM_API_MODE not in {"mock", "real"}:
    raise ValueError(f"QUANTUM_API_MODE inválido: {QUANTUM_API_MODE!r}. Use 'mock' ou 'real'.")

if LLM_PROVIDER not in {"mock", "openai", "anthropic", "gemini"}:
    raise ValueError(
        f"LLM_PROVIDER inválido: {LLM_PROVIDER!r}. Use 'mock', 'openai', 'anthropic' ou 'gemini'."
    )
