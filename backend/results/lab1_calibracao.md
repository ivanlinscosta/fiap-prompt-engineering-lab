# Lab 1 · Calibração de top-k e limiar (agente v2)

Gerado por `python gerar_entrega_v2.py` a partir de `results/comparacao_chunking.json` (medição de 2026-12-10 09:24, modelo `intfloat/multilingual-e5-small`).

- **Coleção:** `quantum_kb_structural` (structural, 50 chunks), busca com `status = vigente`.
- **Perguntas:** 23 com resposta e 4 sem resposta (`perguntas_teste_v2.json` + perguntas do grupo da Aula 02).
- **Configuração no `.env`:** `KB_TOP_K=3` · `KB_LIMIAR=0.860`.

## Hit@k (evidência entre os k primeiros)

| k | Hit@k | Fração |
|---:|---:|---:|
| 1 | 22/23 | 0.96 |
| 3 | 22/23 | 0.96 |
| 5 | 23/23 | 1.00 |

O Hit@k para de subir em **k = 5**. Um k maior só acrescenta tokens ao prompt.

## Score do melhor trecho (top-1)

| Grupo | Mínimo | Máximo |
|---|---:|---:|
| Com resposta | 0.838 | 0.935 |
| Sem resposta | 0.847 | 0.895 |

## Limiar

| Limiar | Com resposta abaixo (needs_human sem precisar) | Sem resposta acima (vai ao LLM com trecho irrelevante) |
|---:|---:|---:|
| 0.840 | 1/23 | 4/4 |
| 0.860 (sugerido) (`.env`) | 1/23 | 3/4 |
| 0.880 | 3/23 | 3/4 |

Limiar sugerido pela medição: **0.860** (1/23 com resposta abaixo, 3/4 sem resposta acima). Limiar em uso: **0.860** (1/23 abaixo, 3/4 acima).
O limiar sozinho não separa os dois grupos: quem segura as perguntas sem resposta que passam do corte é a regra do prompt (sem evidência → `needs_human = true`).

## Filtro de vigência

| Busca | Hit@3 | MRR | Trechos substituídos no top-3 (soma) |
|---|---:|---:|---:|
| sem filtro | 0.96 | 0.899 | 9 |
| `status = vigente` | 0.96 | 0.965 | 0 |

## Por pergunta (com filtro)

| Pergunta | Armadilha | Tem resposta | Score top-1 | Top-1 | Posição da evidência |
|---|---|---|---:|---|---:|
| q01 | versao | sim | 0.918 | quantum_returns.md · 3.1 v3.2 | 1 |
| q02 | versao | sim | 0.892 | quantum_returns.md · 3.3 v3.2 | 1 |
| q03 | excecao | sim | 0.935 | quantum_faq.md · 1.3 v4.0 | 1 |
| q04 | excecao | sim | 0.921 | quantum_warranty.md · 1.2 v2.1 | 1 |
| q05 | tabela | sim | 0.912 | quantum_returns.md · 6.1 v3.2 | 1 |
| q06 | prazos_parecidos | sim | 0.894 | quantum_damage.md · 2.1 v1.4 | 1 |
| q07 | regra_curta | sim | 0.874 | quantum_faq.md · 1.7 v4.0 | 1 |
| q08 | sem_resposta | não | 0.847 | quantum_security.md · 1.1 v1.1 | — |
| q09 | sem_resposta | não | 0.893 | quantum_returns.md · 6.1 v3.2 | — |
| q10 | sem_resposta | não | 0.887 | quantum_warranty.md · 3.1 v2.1 | — |
| q11 | tabela | sim | 0.909 | quantum_care.md · 2.1 v1.0 | 1 |
| q12 | excecao | sim | 0.897 | quantum_care.md · 3.1 v1.0 | 1 |
| q13 | prazos_parecidos | sim | 0.929 | quantum_care.md · 3.1 v1.0 | 1 |
| q14 | tabela | sim | 0.890 | quantum_care.md · 2.1 v1.0 | 1 |
| q15 | sem_resposta | não | 0.895 | quantum_care.md · 3.1 v1.0 | — |
| q16 | excecao | sim | 0.905 | quantum_care.md · 3.1 v1.0 | 1 |
| q17 | versao | sim | 0.878 | quantum_returns.md · 3.3 v3.2 | 1 |
| g01 | do_grupo | sim | 0.903 | quantum_returns.md · 3.1 v3.2 | 1 |
| g02 | do_grupo | sim | 0.891 | quantum_returns.md · 2.1 v3.2 | 1 |
| g03 | do_grupo | sim | 0.906 | quantum_returns.md · 3.1 v3.2 | 5 |
| g04 | do_grupo | sim | 0.915 | quantum_shipping.md · 1.1 v2.0 | 1 |
| g05 | do_grupo | sim | 0.838 | quantum_shipping.md · 2.2 v2.0 | 1 |
| g06 | do_grupo | sim | 0.912 | quantum_damage.md · 2.1 v1.4 | 1 |
| g07 | do_grupo | sim | 0.888 | quantum_damage.md · 3.1 v1.4 | 1 |
| g08 | do_grupo | sim | 0.902 | quantum_warranty.md · 2.1 v2.1 | 1 |
| g09 | do_grupo | sim | 0.900 | quantum_faq.md · 1.2 v4.0 | 1 |
| g10 | do_grupo | sim | 0.922 | quantum_security.md · 1.1 v1.1 | 1 |
