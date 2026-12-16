"""Ponte usada pelo agent.py para selecionar o v1, v2 (Aula 03) ou v3 (Aula 04).

O agent.py delega as etapas de busca e seleção do prompt a este módulo:

    Etapa 2:  kb_backend.buscar(req.message)
    Etapa 4:  kb_backend.prompt_path().read_text(...)

Quem decide entre v1 e v2 é o KB_BACKEND do .env:

| KB_BACKEND | buscar()                                          | prompt_path()          |
|------------|---------------------------------------------------|------------------------|
| memoria    | kb.buscar(pergunta, k=3), o v1 do grupo           | prompts/agente_v1.md   |
| qdrant     | kb_qdrant.buscar(pergunta, KB_TOP_K, só vigentes) | prompts/agente_v2.md   |
| hibrido    | kb_hibrido + reranker: KB_CANDIDATOS -> KB_TOP_K  | prompts/agente_v2.md   |

Com hibrido (Aula 04), o "score" de cada trecho é o do reranker: um logit, sem escala de 0 a 1, que
pode ser negativo. O LIMIAR do agent.py (KB_LIMIAR) passa a ser comparado com ele, por isso o
KB_LIMIAR precisa ser recalibrado: python calibrar.py --score rerank (Aula 04 · Lab 1 · Parte 4).
O agent.py do grupo não muda.
"""

from pathlib import Path

import config

PROMPTS = Path(__file__).resolve().parent / "prompts"
PROMPT_V1 = PROMPTS / "agente_v1.md"
PROMPT_V2 = PROMPTS / "agente_v2.md"


def buscar(pergunta: str) -> list[dict]:
    """Etapa 2 do agente: v1 em memória, v2 no Qdrant ou v3 híbrido, conforme o KB_BACKEND."""
    if config.KB_BACKEND == "hibrido":
        import kb_hibrido  # Aula 04: BM25 + Qdrant fundidos por RRF
        import reranker

        candidatos = kb_hibrido.buscar(pergunta, k=config.KB_CANDIDATOS)
        return reranker.reordenar(pergunta, candidatos)[: config.KB_TOP_K]
    if config.KB_BACKEND == "qdrant":
        import kb_qdrant  # só o v2 precisa do qdrant-client

        return kb_qdrant.buscar(pergunta, k=config.KB_TOP_K, filtro_vigente=True)
    import kb

    return kb.buscar(pergunta, k=3)


def prompt_path() -> Path:
    """Etapa 4 do agente: o prompt v1 ou o v2, conforme o KB_BACKEND. O v3 usa o mesmo prompt do v2."""
    if config.KB_BACKEND == "memoria":
        return PROMPT_V1
    if "TODO [Aula 03" in PROMPT_V2.read_text(encoding="utf-8"):
        raise NotImplementedError(
            "Aula 03 · Lab 1 · Parte 2: copie o seu agente_v1.md para prompts/agente_v2.md e escreva a regra de vigência"
        )
    return PROMPT_V2
