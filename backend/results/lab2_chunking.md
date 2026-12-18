# Lab 2 · Comparação das estratégias de chunking (grupo 01)

Top-3, 21 perguntas com resposta de `perguntas_teste_v2.json`, filtro `status = vigente` ligado
(exceto no v1, que não tem filtro). Detalhe por pergunta em `comparacao_chunking.md`.

| Coleção | Estratégia | Palavras/chunk | Hit@3 | MRR | Tokens/pergunta | Desatualizados no top-3 |
|---|---|---|---|---|---|---|
| v1 do grupo | seção, em memória (Aula 02) | 55 | 1,00 | 0,833 | 342 | 7 |
| quantum_kb_secao | secao | 60 | 1,00 | 0,881 | 356 | 0 |
| quantum_kb_fixed30 | fixed 30 | 29 | 0,67 | 0,660 | 124 | 0 |
| quantum_kb_fixed | fixed 60 | 56 | 0,81 | 0,743 | 247 | 0 |
| quantum_kb_fixed120 | fixed 120 | 103 | 0,91 | 0,837 | 462 | 0 |
| quantum_kb_fixed240 | fixed 240 | 180 | 0,91 | 0,829 | 823 | 0 |
| quantum_kb_fixed15 | fixed 60, overlap 15 | 58 | 0,95 | 0,864 | 246 | 0 |
| quantum_kb_recursive | recursive | 96 | 0,95 | 0,827 | 402 | 0 |
| **quantum_kb** | **structural** | **63** | **1,00** | **1,000** | **317** | **0** |

**Escolha: structural.** Foi a única com a evidência em 1º lugar nas 21 perguntas, com menos tokens
que o corte por seção e nenhum trecho substituído. O corte fixo melhora até 120 palavras e para aí,
enquanto o custo quase dobra de 120 para 240. Em relação ao corte
por seção, cinco perguntas subiram do 2º para o 1º lugar (q12, q14, g03, g06 e g10). No fixed de 60
palavras, a q03, a q13 e a q14, todas com a exceção no meio de uma seção longa, nem aparecem no
top-10: o corte separa a regra da exceção.
