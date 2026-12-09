# Comparação de estratégias de chunking

Gerado por `python comparar.py` em 2026-12-09 00:07 · 27 perguntas (23 com resposta, 4 sem; 10 do grupo) · top-3 · `intfloat/multilingual-e5-small`.

- **v1 do grupo:** o `kb.trechos()` da Aula 02, em memória e sem filtro, sobre a base atualizada.
- **Hit@3:** fração das perguntas com resposta em que o chunk certo aparece num dos 3 primeiros.
- **MRR:** média de 1/posição do primeiro chunk certo (até a posição 10; ausente = 0).
- **Palavras/chunk:** tamanho médio dos chunks da coleção.
- **Tokens/pergunta:** soma dos 3 chunks que iriam para o prompt, ~4 caracteres por token.
- **Desatualizados:** chunks com status diferente de `vigente` no top-3, somados em todas as perguntas.

| Configuração | Estratégia | Filtro | Chunks | Palavras/chunk | Hit@3 | MRR | Tokens/pergunta | Desatualizados no top-3 |
|---|---|---|---:|---:|---:|---:|---:|---:|
| `v1 do grupo` | v1 do grupo | não | 47 | 61 | 1.00 | 0.855 | 356 | 9 |
| `quantum_kb` | structural | não | 50 | 63 | 1.00 | 0.884 | 308 | 11 |
| `quantum_kb` | structural | sim | 50 | 63 | 1.00 | 0.949 | 307 | 0 |

## Posição do chunk certo por pergunta

`—` = fora do top-10. `(subst. em N)` = um trecho substituído apareceu na posição N do top-3.

| Pergunta | Armadilha | v1 do grupo | quantum_kb · sem filtro | quantum_kb · filtro |
|---|---|---|---|---|
| q01 | versao | 2 (subst. em 1) | 2 (subst. em 1) | 1 |
| q02 | versao | 1 (subst. em 2) | 2 (subst. em 1) | 1 |
| q03 | excecao | 1 | 1 | 1 |
| q04 | excecao | 1 | 1 | 1 |
| q05 | tabela | 1 (subst. em 2) | 1 (subst. em 2) | 1 |
| q06 | prazos_parecidos | 1 | 1 | 1 |
| q07 | regra_curta | 1 | 1 (subst. em 2) | 1 |
| q11 | tabela | 1 | 1 | 1 |
| q12 | excecao | 2 | 1 | 1 |
| q13 | prazos_parecidos | 1 | 1 | 1 |
| q14 | excecao | 1 | 1 | 1 |
| q16 | versao | 2 (subst. em 1) | 2 (subst. em 1) | 1 |
| q17 | excecao | 1 (subst. em 2) | 1 (subst. em 1) | 1 |
| g01 | do_grupo | 1 (subst. em 1) | 1 (subst. em 1) | 1 |
| g02 | do_grupo | 3 (subst. em 1) | 1 (subst. em 2) | 1 |
| g03 | do_grupo | 2 | 2 | 2 |
| g04 | do_grupo | 3 | 3 | 3 |
| g05 | do_grupo | 1 | 1 | 1 |
| g06 | do_grupo | 1 | 1 | 1 |
| g07 | do_grupo | 1 | 1 | 1 |
| g08 | do_grupo | 1 | 1 | 1 |
| g09 | do_grupo | 1 | 1 | 1 |
| g10 | do_grupo | 1 | 1 | 1 |
