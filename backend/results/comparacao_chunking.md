# Comparação de estratégias de chunking

## Estratégia escolhida: `structural` (máx. 120 palavras) com filtro de vigência

| | v1 do grupo | `structural` · filtro | `secao` · filtro | `fixed240` · filtro | `fixed120` · filtro |
|---|---:|---:|---:|---:|---:|
| Hit@3 | 1,00 | **1,00** | 1,00 | 1,00 | 0,95 |
| MRR | 0,929 | **1,000** | 0,976 | 0,929 | 0,881 |
| Tokens por pergunta | 331 | **306** | 329 | 853 | 470 |
| Desatualizados no top-3 | 10 | **0** | 0 | 0 | 0 |

**Motivo:** o `structural` é o único com Hit@3 1,00 **e** MRR 1,000 (a evidência fica sempre em 1º lugar), gastando menos tokens que o v1 (306 contra 331) e nenhum trecho desatualizado (o v1 traz 10). O `fixed240` empata em Hit@3, mas com MRR 0,929 e 853 tokens, quase o triplo. O `fixed30` e o `fixed120` perdem exceções e tabelas (Hit@3 de 0,81 e 0,95). O `secao` chega perto, mas o `structural` leva o caminho (documento › seção) para dentro do chunk e quebra as seções longas (`quantum_care.md` 3.1, 318 palavras) em 3 chunks com o mesmo título, sem separar a exceção do selo Certificado.

> Esta seção foi escrita à mão: o `python comparar.py` regrava o arquivo e a apaga. Se rodar de novo, copie-a de volta.

---

Gerado por `python comparar.py` em 2026-12-08 21:20 · 25 perguntas (21 com resposta, 4 sem; 10 do grupo) · top-3 · `fiap-embedding`.

- **v1 do grupo:** o `kb.trechos()` da Aula 02, em memória e sem filtro, sobre a base atualizada.
- **Hit@3:** fração das perguntas com resposta em que o chunk certo aparece num dos 3 primeiros.
- **MRR:** média de 1/posição do primeiro chunk certo (até a posição 10; ausente = 0).
- **Palavras/chunk:** tamanho médio dos chunks da coleção.
- **Tokens/pergunta:** soma dos 3 chunks que iriam para o prompt, ~4 caracteres por token.
- **Desatualizados:** chunks com status diferente de `vigente` no top-3, somados em todas as perguntas.

| Configuração | Estratégia | Filtro | Chunks | Palavras/chunk | Hit@3 | MRR | Tokens/pergunta | Desatualizados no top-3 |
|---|---|---|---:|---:|---:|---:|---:|---:|
| `v1 do grupo` | v1 do grupo | não | 47 | 55 | 1.00 | 0.929 | 331 | 10 |
| `quantum_kb` | secao | não | 47 | 60 | 1.00 | 0.929 | 358 | 10 |
| `quantum_kb` | secao | sim | 47 | 60 | 1.00 | 0.976 | 329 | 0 |
| `quantum_kb_secao` | secao | não | 47 | 60 | 1.00 | 0.929 | 358 | 10 |
| `quantum_kb_secao` | secao | sim | 47 | 60 | 1.00 | 0.976 | 329 | 0 |
| `quantum_kb_fixed30` | fixed | não | 99 | 29 | 0.81 | 0.649 | 130 | 8 |
| `quantum_kb_fixed30` | fixed | sim | 99 | 29 | 0.81 | 0.683 | 129 | 0 |
| `quantum_kb_fixed` | fixed | não | 51 | 56 | 0.81 | 0.776 | 251 | 11 |
| `quantum_kb_fixed` | fixed | sim | 51 | 56 | 0.86 | 0.810 | 252 | 0 |
| `quantum_kb_fixed120` | fixed | não | 28 | 103 | 0.91 | 0.813 | 472 | 14 |
| `quantum_kb_fixed120` | fixed | sim | 28 | 103 | 0.95 | 0.881 | 470 | 0 |
| `quantum_kb_fixed240` | fixed | não | 16 | 180 | 1.00 | 0.873 | 889 | 8 |
| `quantum_kb_fixed240` | fixed | sim | 16 | 180 | 1.00 | 0.929 | 853 | 0 |
| `quantum_kb_fixed15` | fixed | não | 64 | 58 | 1.00 | 0.897 | 259 | 7 |
| `quantum_kb_fixed15` | fixed | sim | 64 | 58 | 1.00 | 0.929 | 260 | 0 |
| `quantum_kb_recursive` | recursive | não | 30 | 96 | 1.00 | 0.873 | 425 | 10 |
| `quantum_kb_recursive` | recursive | sim | 30 | 96 | 1.00 | 0.929 | 442 | 0 |
| `quantum_kb_structural` | structural | não | 50 | 63 | 1.00 | 0.952 | 317 | 9 |
| `quantum_kb_structural` | structural | sim | 50 | 63 | 1.00 | 1.000 | 306 | 0 |
| `quantum_kb_parent_child` | parent_child | não | 94 | 39 | 1.00 | 0.944 | 325 | 9 |
| `quantum_kb_parent_child` | parent_child | sim | 94 | 39 | 1.00 | 0.976 | 296 | 0 |

## Posição do chunk certo por pergunta

`—` = fora do top-10. `(subst. em N)` = um trecho substituído apareceu na posição N do top-3.

| Pergunta | Armadilha | v1 do grupo | quantum_kb · sem filtro | quantum_kb · filtro | secao · sem filtro | secao · filtro | fixed30 · sem filtro | fixed30 · filtro | fixed · sem filtro | fixed · filtro | fixed120 · sem filtro | fixed120 · filtro | fixed240 · sem filtro | fixed240 · filtro | fixed15 · sem filtro | fixed15 · filtro | recursive · sem filtro | recursive · filtro | structural · sem filtro | structural · filtro | parent_child · sem filtro | parent_child · filtro |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| q01 | versao | 2 (subst. em 1) | 2 (subst. em 1) | 1 | 2 (subst. em 1) | 1 | 3 (subst. em 1) | 2 | 2 (subst. em 1) | 1 | 2 (subst. em 1) | 1 | 3 (subst. em 1) | 2 | 3 (subst. em 1) | 2 | 2 (subst. em 1) | 1 | 2 (subst. em 1) | 1 | 3 (subst. em 1) | 2 |
| q02 | versao | 2 (subst. em 1) | 2 (subst. em 1) | 1 | 2 (subst. em 1) | 1 | 2 (subst. em 1) | 1 | 10 (subst. em 1) | 6 | 3 (subst. em 1) | 1 | 2 (subst. em 1) | 1 | 2 (subst. em 1) | 1 | 2 (subst. em 1) | 1 | 2 (subst. em 1) | 1 | 2 (subst. em 1) | 1 |
| q03 | excecao | 1 | 1 | 1 | 1 | 1 | — | — | — | — | — | — | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 |
| q04 | excecao | 1 | 1 | 1 | 1 | 1 | 3 | 3 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 |
| q05 | tabela | 1 (subst. em 2) | 1 (subst. em 2) | 1 | 1 (subst. em 2) | 1 | 8 (subst. em 2) | 6 | 1 (subst. em 2) | 1 | 1 (subst. em 2) | 1 | 1 (subst. em 2) | 1 | 1 (subst. em 2) | 1 | 3 (subst. em 1) | 2 | 1 (subst. em 2) | 1 | 1 (subst. em 2) | 1 |
| q06 | prazos_parecidos | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 (subst. em 3) | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 |
| q07 | regra_curta | 1 (subst. em 3) | 1 (subst. em 3) | 1 | 1 (subst. em 3) | 1 | 1 (subst. em 3) | 1 | 1 (subst. em 3) | 1 | 1 (subst. em 2) | 1 | 1 | 1 | 1 | 1 | 1 (subst. em 3) | 1 | 1 | 1 | 1 | 1 |
| q11 | tabela | 1 | 1 | 1 | 1 | 1 | — | — | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 |
| q12 | excecao | 2 | 2 | 2 | 2 | 2 | 1 | 1 | 1 | 1 | 2 | 2 | 2 | 2 | 2 | 2 | 2 | 2 | 1 | 1 | 1 | 1 |
| q13 | prazos_parecidos | 1 | 1 | 1 | 1 | 1 | — | — | — | — | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 |
| q14 | regra_curta | 1 (subst. em 3) | 1 (subst. em 3) | 1 | 1 (subst. em 3) | 1 | 1 (subst. em 2) | 1 | 1 (subst. em 2) | 1 | 1 (subst. em 2) | 1 | 1 | 1 | 1 (subst. em 3) | 1 | 1 (subst. em 2) | 1 | 1 (subst. em 3) | 1 | 1 (subst. em 2) | 1 |
| g01 | do_grupo | 1 (subst. em 1) | 1 (subst. em 1) | 1 | 1 (subst. em 1) | 1 | 1 (subst. em 3) | 1 | 1 (subst. em 2) | 1 | 1 (subst. em 2) | 1 | 1 (subst. em 1) | 2 | 1 (subst. em 1) | 1 | 1 (subst. em 1) | 1 | 1 (subst. em 1) | 1 | 1 (subst. em 2) | 1 |
| g02 | do_grupo | 1 (subst. em 2) | 1 (subst. em 2) | 1 | 1 (subst. em 2) | 1 | 1 (subst. em 2) | 1 | 1 (subst. em 2) | 1 | 4 (subst. em 1) | 2 | 2 (subst. em 1) | 1 | 1 | 1 | 1 (subst. em 2) | 1 | 1 (subst. em 2) | 1 | 1 (subst. em 3) | 1 |
| g03 | do_grupo | 1 (subst. em 3) | 1 (subst. em 3) | 1 | 1 (subst. em 3) | 1 | 1 | 1 | 1 | 1 | 1 (subst. em 2) | 1 | 2 (subst. em 1) | 1 | 1 | 1 | 1 (subst. em 3) | 1 | 1 | 1 | 1 | 1 |
| g04 | do_grupo | 1 | 1 | 1 | 1 | 1 | 2 | 2 | 5 (subst. em 3) | 3 | 2 (subst. em 3) | 2 | 1 | 1 | 1 | 1 | 2 | 2 | 1 (subst. em 2) | 1 | 1 (subst. em 3) | 1 |
| g05 | do_grupo | 1 | 1 | 1 | 1 | 1 | 3 | 3 | 2 | 2 | 1 | 1 | 1 | 1 | 2 | 2 | 1 | 1 | 1 | 1 | 1 | 1 |
| g06 | do_grupo | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 |
| g07 | do_grupo | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 |
| g08 | do_grupo | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 |
| g09 | do_grupo | 1 | 1 | 1 | 1 | 1 | 2 | 2 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 |
| g10 | do_grupo | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 |
