# Comparação de estratégias de chunking

Gerado por `python comparar.py` em 2026-12-10 09:24 · 27 perguntas (23 com resposta, 4 sem; 10 do grupo) · top-3 · `intfloat/multilingual-e5-small`.

- **v1 do grupo:** o `kb.trechos()` da Aula 02, em memória e sem filtro, sobre a base atualizada.
- **Hit@3:** fração das perguntas com resposta em que o chunk certo aparece num dos 3 primeiros.
- **MRR:** média de 1/posição do primeiro chunk certo (até a posição 10; ausente = 0).
- **Palavras/chunk:** tamanho médio dos chunks da coleção.
- **Tokens/pergunta:** soma dos 3 chunks que iriam para o prompt, ~4 caracteres por token.
- **Desatualizados:** chunks com status diferente de `vigente` no top-3, somados em todas as perguntas.

| Configuração | Estratégia | Filtro | Chunks | Palavras/chunk | Hit@3 | MRR | Tokens/pergunta | Desatualizados no top-3 |
|---|---|---|---:|---:|---:|---:|---:|---:|
| `v1 do grupo` | v1 do grupo | não | 47 | 55 | 0.96 | 0.897 | 356 | 9 |
| `quantum_kb` | structural | não | 50 | 63 | 0.96 | 0.899 | 318 | 9 |
| `quantum_kb` | structural | sim | 50 | 63 | 0.96 | 0.965 | 320 | 0 |
| `quantum_kb_secao` | secao | não | 47 | 60 | 0.96 | 0.897 | 385 | 9 |
| `quantum_kb_secao` | secao | sim | 47 | 60 | 0.96 | 0.941 | 364 | 0 |
| `quantum_kb_fixed30` | fixed | não | 99 | 29 | 0.61 | 0.564 | 127 | 4 |
| `quantum_kb_fixed30` | fixed | sim | 99 | 29 | 0.61 | 0.610 | 127 | 0 |
| `quantum_kb_fixed` | fixed | não | 51 | 56 | 0.87 | 0.729 | 247 | 9 |
| `quantum_kb_fixed` | fixed | sim | 51 | 56 | 0.87 | 0.780 | 250 | 0 |
| `quantum_kb_fixed120` | fixed | não | 28 | 103 | 0.87 | 0.838 | 480 | 12 |
| `quantum_kb_fixed120` | fixed | sim | 28 | 103 | 0.96 | 0.884 | 486 | 0 |
| `quantum_kb_fixed240` | fixed | não | 16 | 180 | 0.91 | 0.841 | 881 | 11 |
| `quantum_kb_fixed240` | fixed | sim | 16 | 180 | 1.00 | 0.877 | 884 | 0 |
| `quantum_kb_fixed15` | fixed | não | 64 | 58 | 0.96 | 0.851 | 244 | 10 |
| `quantum_kb_fixed15` | fixed | sim | 64 | 58 | 0.96 | 0.902 | 246 | 0 |
| `quantum_kb_recursive` | recursive | não | 30 | 96 | 0.91 | 0.819 | 408 | 11 |
| `quantum_kb_recursive` | recursive | sim | 30 | 96 | 0.96 | 0.884 | 426 | 0 |
| `quantum_kb_structural` | structural | não | 50 | 63 | 0.96 | 0.899 | 318 | 9 |
| `quantum_kb_structural` | structural | sim | 50 | 63 | 0.96 | 0.965 | 320 | 0 |

## Posição do chunk certo por pergunta

`—` = fora do top-10. `(subst. em N)` = um trecho substituído apareceu na posição N do top-3.

| Pergunta | Armadilha | v1 do grupo | quantum_kb · sem filtro | quantum_kb · filtro | secao · sem filtro | secao · filtro | fixed30 · sem filtro | fixed30 · filtro | fixed · sem filtro | fixed · filtro | fixed120 · sem filtro | fixed120 · filtro | fixed240 · sem filtro | fixed240 · filtro | fixed15 · sem filtro | fixed15 · filtro | recursive · sem filtro | recursive · filtro | structural · sem filtro | structural · filtro |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| q01 | versao | 2 (subst. em 1) | 2 (subst. em 1) | 1 | 2 (subst. em 1) | 1 | 1 | 1 | 2 (subst. em 1) | 1 | 2 (subst. em 1) | 1 | 3 (subst. em 1) | 2 | 3 (subst. em 1) | 2 | 2 (subst. em 1) | 1 | 2 (subst. em 1) | 1 |
| q02 | versao | 2 (subst. em 1) | 2 (subst. em 1) | 1 | 2 (subst. em 1) | 1 | 2 (subst. em 1) | 1 | 2 (subst. em 1) | 1 | 4 (subst. em 1) | 2 | 2 (subst. em 1) | 1 | 2 (subst. em 1) | 1 | 6 (subst. em 1) | 3 | 2 (subst. em 1) | 1 |
| q03 | excecao | 1 | 1 | 1 | 1 | 1 | — | — | — | — | — | — | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 |
| q04 | excecao | 1 | 1 | 1 | 1 | 1 | — | — | 2 | 2 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 |
| q05 | tabela | 1 (subst. em 2) | 1 (subst. em 2) | 1 | 1 (subst. em 2) | 1 | 5 (subst. em 3) | 4 | 1 (subst. em 3) | 1 | 1 (subst. em 2) | 1 | 1 (subst. em 2) | 1 | 1 (subst. em 3) | 1 | 3 (subst. em 2) | 2 | 1 (subst. em 2) | 1 |
| q06 | prazos_parecidos | 1 | 1 | 1 | 1 | 1 | 9 | 9 | 10 | 9 | 1 (subst. em 3) | 1 | 2 | 2 | 1 | 1 | 1 | 1 | 1 | 1 |
| q07 | regra_curta | 1 (subst. em 3) | 1 (subst. em 2) | 1 | 1 (subst. em 3) | 1 | 1 | 1 | 1 (subst. em 2) | 1 | 1 (subst. em 2) | 1 | 1 (subst. em 3) | 1 | 1 (subst. em 2) | 1 | 1 (subst. em 2) | 1 | 1 (subst. em 2) | 1 |
| q11 | tabela | 1 | 1 | 1 | 1 | 1 | — | — | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 |
| q12 | excecao | 2 | 1 | 1 | 2 | 2 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 |
| q13 | prazos_parecidos | 1 | 1 | 1 | 1 | 1 | — | — | — | — | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 |
| q14 | tabela | 1 | 1 | 1 | 1 | 1 | — | — | 1 | 1 | 1 | 1 | 1 | 1 | 2 | 2 | 1 | 1 | 1 | 1 |
| q16 | excecao | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 |
| q17 | versao | 1 (subst. em 2) | 2 (subst. em 1) | 1 | 1 (subst. em 2) | 1 | 2 (subst. em 1) | 1 | 3 (subst. em 1) | 2 | 5 (subst. em 1) | 3 | 4 (subst. em 1) | 3 | 2 (subst. em 1) | 1 | 3 (subst. em 1) | 2 | 2 (subst. em 1) | 1 |
| g01 | do_grupo | 1 (subst. em 1) | 1 (subst. em 1) | 1 | 1 (subst. em 1) | 1 | 1 | 1 | 1 (subst. em 1) | 1 | 1 (subst. em 2) | 1 | 2 (subst. em 2) | 2 | 1 (subst. em 1) | 2 | 1 (subst. em 2) | 1 | 1 (subst. em 1) | 1 |
| g02 | do_grupo | 1 (subst. em 2) | 1 (subst. em 2) | 1 | 1 (subst. em 2) | 1 | 1 | 1 | 1 (subst. em 2) | 1 | 3 (subst. em 1) | 2 | 1 (subst. em 2) | 1 | 2 (subst. em 1) | 1 | 2 (subst. em 1) | 1 | 1 (subst. em 2) | 1 |
| g03 | do_grupo | 8 (subst. em 3) | 6 | 5 | 8 (subst. em 3) | 7 | — | — | 2 | 2 | 1 (subst. em 3) | 1 | 4 (subst. em 1) | 3 | 1 (subst. em 3) | 1 | — (subst. em 1) | — | 6 | 5 |
| g04 | do_grupo | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 |
| g05 | do_grupo | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 |
| g06 | do_grupo | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 |
| g07 | do_grupo | 1 | 1 | 1 | 1 | 1 | 6 | 6 | 3 | 3 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 |
| g08 | do_grupo | 1 | 1 | 1 | 1 | 1 | 2 | 2 | 1 | 1 | 1 | 1 | 1 (subst. em 3) | 1 | 4 | 4 | 1 | 1 | 1 | 1 |
| g09 | do_grupo | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 (subst. em 3) | 1 | 1 | 1 | 1 (subst. em 3) | 1 | 1 | 1 |
| g10 | do_grupo | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 |
