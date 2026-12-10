# Lab 2 · Comparação de chunking (agente v2)

Gerado por `python gerar_entrega_v2.py` a partir de `results/comparacao_chunking.json` (medição de 2026-12-10 09:24, top-3, modelo `intfloat/multilingual-e5-small`). A tabela com todas as coleções está em `results/comparacao_chunking.md`.

| Coleção | Estratégia | Filtro | Chunks | Palavras/chunk | Hit@3 | MRR | Tokens/pergunta | Desatualizados no top-3 |
|---|---|---|---:|---:|---:|---:|---:|---:|
| `quantum_kb_fixed` | fixed | não | 51 | 56 | 0.87 | 0.729 | 247 | 9 |
| `quantum_kb_fixed` | fixed | sim | 51 | 56 | 0.87 | 0.780 | 250 | 0 |
| `quantum_kb_structural` | structural | não | 50 | 63 | 0.96 | 0.899 | 318 | 9 |
| `quantum_kb_structural` | structural | sim | 50 | 63 | 0.96 | 0.965 | 320 | 0 |

## Posição da evidência por pergunta (com filtro)

| Pergunta | Armadilha | `quantum_kb_fixed` | `quantum_kb_structural` |
|---|---|---:|---:|
| q01 | versao | 1 | 1 |
| q02 | versao | 1 | 1 |
| q03 | excecao | fora do top-10 | 1 |
| q04 | excecao | 2 | 1 |
| q05 | tabela | 1 | 1 |
| q06 | prazos_parecidos | 9 | 1 |
| q07 | regra_curta | 1 | 1 |
| q11 | tabela | 1 | 1 |
| q12 | excecao | 1 | 1 |
| q13 | prazos_parecidos | fora do top-10 | 1 |
| q14 | tabela | 1 | 1 |
| q16 | excecao | 1 | 1 |
| q17 | versao | 2 | 1 |
| g01 | do_grupo | 1 | 1 |
| g02 | do_grupo | 1 | 1 |
| g03 | do_grupo | 2 | 5 |
| g04 | do_grupo | 1 | 1 |
| g05 | do_grupo | 1 | 1 |
| g06 | do_grupo | 1 | 1 |
| g07 | do_grupo | 3 | 1 |
| g08 | do_grupo | 1 | 1 |
| g09 | do_grupo | 1 | 1 |
| g10 | do_grupo | 1 | 1 |

## Decisão

Estratégia escolhida: **structural** (`quantum_kb_structural`). Com o filtro de vigência, ela tem Hit@3 0.96 contra 0.87 do fixed (`quantum_kb_fixed`), MRR 0.965 contra 0.780, com 63 palavras por chunk e 320 tokens por pergunta. Sem o filtro, 9 trechos substituídos chegariam ao top-3; com o filtro, 0.
