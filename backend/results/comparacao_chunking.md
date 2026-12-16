# Comparação de estratégias de chunking

Gerado por `python comparar.py` em 2026-12-15 19:55 · 16 perguntas (12 com resposta, 4 sem; 1 do grupo) · top-3 · `intfloat/multilingual-e5-small`.

- **v1 do grupo:** o `kb.trechos()` da Aula 02, em memória e sem filtro, sobre a base atualizada.
- **Hit@3:** fração das perguntas com resposta em que o chunk certo aparece num dos 3 primeiros.
- **MRR:** média de 1/posição do primeiro chunk certo (até a posição 10; ausente = 0).
- **Palavras/chunk:** tamanho médio dos chunks da coleção.
- **Tokens/pergunta:** soma dos 3 chunks que iriam para o prompt, ~4 caracteres por token.
- **Desatualizados:** chunks com status diferente de `vigente` no top-3, somados em todas as perguntas.

| Configuração | Estratégia | Filtro | Chunks | Palavras/chunk | Hit@3 | MRR | Tokens/pergunta | Desatualizados no top-3 |
|---|---|---|---:|---:|---:|---:|---:|---:|
| `v1 do grupo` | v1 do grupo | não | 47 | 55 | 0.83 | 0.729 | 310 | 5 |
| `quantum_kb` | structural | não | 50 | 63 | 1.00 | 0.917 | 314 | 7 |
| `quantum_kb` | structural | sim | 50 | 63 | 1.00 | 1.000 | 316 | 0 |
| `quantum_kb_secao` | secao | não | 47 | 60 | 1.00 | 0.875 | 375 | 6 |
| `quantum_kb_secao` | secao | sim | 47 | 60 | 1.00 | 0.958 | 358 | 0 |
| `quantum_kb_fixed30` | fixed | não | 99 | 29 | 0.42 | 0.401 | 126 | 3 |
| `quantum_kb_fixed30` | fixed | sim | 99 | 29 | 0.42 | 0.447 | 126 | 0 |
| `quantum_kb_fixed` | fixed | não | 51 | 56 | 0.75 | 0.633 | 250 | 7 |
| `quantum_kb_fixed` | fixed | sim | 51 | 56 | 0.75 | 0.718 | 254 | 0 |
| `quantum_kb_fixed120` | fixed | não | 28 | 103 | 0.83 | 0.812 | 462 | 8 |
| `quantum_kb_fixed120` | fixed | sim | 28 | 103 | 0.92 | 0.875 | 468 | 0 |
| `quantum_kb_fixed240` | fixed | não | 16 | 180 | 1.00 | 0.819 | 843 | 6 |
| `quantum_kb_fixed240` | fixed | sim | 16 | 180 | 1.00 | 0.875 | 856 | 0 |
| `quantum_kb_fixed15` | fixed | não | 64 | 58 | 0.92 | 0.840 | 242 | 7 |
| `quantum_kb_fixed15` | fixed | sim | 64 | 58 | 0.92 | 0.854 | 243 | 0 |
| `quantum_kb_recursive` | recursive | não | 30 | 96 | 0.92 | 0.792 | 387 | 7 |
| `quantum_kb_recursive` | recursive | sim | 30 | 96 | 1.00 | 0.861 | 416 | 0 |
| `quantum_kb_structural` | structural | não | 50 | 63 | 1.00 | 0.917 | 314 | 7 |
| `quantum_kb_structural` | structural | sim | 50 | 63 | 1.00 | 1.000 | 316 | 0 |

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
| q07 | regra_curta | 4 | 1 (subst. em 2) | 1 | 1 (subst. em 3) | 1 | 1 | 1 | 1 (subst. em 2) | 1 | 1 (subst. em 2) | 1 | 1 (subst. em 3) | 1 | 1 (subst. em 2) | 1 | 1 (subst. em 2) | 1 | 1 (subst. em 2) | 1 |
| q11 | tabela | 1 | 1 | 1 | 1 | 1 | — | — | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 |
| q12 | excecao | 2 | 1 | 1 | 2 | 2 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 |
| q13 | prazos_parecidos | 1 | 1 | 1 | 1 | 1 | — | — | — | — | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 |
| q14 | prazos_parecidos | 1 | 1 | 1 | 1 | 1 | — | — | 1 | 1 | 1 | 1 | 1 | 1 | 4 | 4 | 2 | 2 | 1 | 1 |
| g01 | do_grupo | — (subst. em 1) | 1 (subst. em 1) | 1 | 1 (subst. em 1) | 1 | 1 | 1 | 1 (subst. em 1) | 1 | 1 (subst. em 2) | 1 | 2 (subst. em 2) | 2 | 1 (subst. em 1) | 2 | 1 (subst. em 2) | 1 | 1 (subst. em 1) | 1 |
