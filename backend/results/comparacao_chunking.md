# Comparação de estratégias de chunking

Gerado por `python comparar.py` em 2026-12-10 15:11 · 16 perguntas (12 com resposta, 4 sem; 1 do grupo) · top-3 · `intfloat/multilingual-e5-small`.

- **v1 do grupo:** o `kb.trechos()` da Aula 02, em memória e sem filtro, sobre a base atualizada.
- **Hit@3:** fração das perguntas com resposta em que o chunk certo aparece num dos 3 primeiros.
- **MRR:** média de 1/posição do primeiro chunk certo (até a posição 10; ausente = 0).
- **Palavras/chunk:** tamanho médio dos chunks da coleção.
- **Tokens/pergunta:** soma dos 3 chunks que iriam para o prompt, ~4 caracteres por token.
- **Desatualizados:** chunks com status diferente de `vigente` no top-3, somados em todas as perguntas.

| Configuração | Estratégia | Filtro | Chunks | Palavras/chunk | Hit@3 | MRR | Tokens/pergunta | Desatualizados no top-3 |
|---|---|---|---:|---:|---:|---:|---:|---:|
| `v1 do grupo` | | não | | | v1 indisponível: Aula 03 · Lab 2 · Parte 3: calcule as métricas de uma pergunta em comparar.medir() | | | |
| `quantum_kb` | | não | | | TODO: Aula 03 · Lab 2 · Parte 3: calcule as métricas de uma pergunta em comparar.medir() | | | |
| `quantum_kb` | | sim | | | TODO: Aula 03 · Lab 2 · Parte 3: calcule as métricas de uma pergunta em comparar.medir() | | | |
| `quantum_kb_secao` | | não | | | TODO: Aula 03 · Lab 2 · Parte 3: calcule as métricas de uma pergunta em comparar.medir() | | | |
| `quantum_kb_secao` | | sim | | | TODO: Aula 03 · Lab 2 · Parte 3: calcule as métricas de uma pergunta em comparar.medir() | | | |
| `quantum_kb_fixed30` | | não | | | TODO: Aula 03 · Lab 2 · Parte 3: calcule as métricas de uma pergunta em comparar.medir() | | | |
| `quantum_kb_fixed30` | | sim | | | TODO: Aula 03 · Lab 2 · Parte 3: calcule as métricas de uma pergunta em comparar.medir() | | | |
| `quantum_kb_fixed` | | não | | | TODO: Aula 03 · Lab 2 · Parte 3: calcule as métricas de uma pergunta em comparar.medir() | | | |
| `quantum_kb_fixed` | | sim | | | TODO: Aula 03 · Lab 2 · Parte 3: calcule as métricas de uma pergunta em comparar.medir() | | | |
| `quantum_kb_fixed120` | | não | | | TODO: Aula 03 · Lab 2 · Parte 3: calcule as métricas de uma pergunta em comparar.medir() | | | |
| `quantum_kb_fixed120` | | sim | | | TODO: Aula 03 · Lab 2 · Parte 3: calcule as métricas de uma pergunta em comparar.medir() | | | |
| `quantum_kb_fixed240` | | não | | | TODO: Aula 03 · Lab 2 · Parte 3: calcule as métricas de uma pergunta em comparar.medir() | | | |
| `quantum_kb_fixed240` | | sim | | | TODO: Aula 03 · Lab 2 · Parte 3: calcule as métricas de uma pergunta em comparar.medir() | | | |
| `quantum_kb_fixed15` | | não | | | TODO: Aula 03 · Lab 2 · Parte 3: calcule as métricas de uma pergunta em comparar.medir() | | | |
| `quantum_kb_fixed15` | | sim | | | TODO: Aula 03 · Lab 2 · Parte 3: calcule as métricas de uma pergunta em comparar.medir() | | | |
| `quantum_kb_recursive` | | não | | | TODO: Aula 03 · Lab 2 · Parte 3: calcule as métricas de uma pergunta em comparar.medir() | | | |
| `quantum_kb_recursive` | | sim | | | TODO: Aula 03 · Lab 2 · Parte 3: calcule as métricas de uma pergunta em comparar.medir() | | | |
| `quantum_kb_structural` | | não | | | TODO: Aula 03 · Lab 2 · Parte 3: calcule as métricas de uma pergunta em comparar.medir() | | | |
| `quantum_kb_structural` | | sim | | | TODO: Aula 03 · Lab 2 · Parte 3: calcule as métricas de uma pergunta em comparar.medir() | | | |

## Posição do chunk certo por pergunta

`—` = fora do top-10. `(subst. em N)` = um trecho substituído apareceu na posição N do top-3.

| Pergunta | Armadilha |  |
|---|---|
| q01 | versao |  |
| q02 | versao |  |
| q03 | excecao |  |
| q04 | excecao |  |
| q05 | tabela |  |
| q06 | prazos_parecidos |  |
| q07 | regra_curta |  |
| q11 | tabela |  |
| q12 | excecao |  |
| q13 | prazos_parecidos |  |
| q14 | tabela |  |
| g01 | do_grupo |  |
