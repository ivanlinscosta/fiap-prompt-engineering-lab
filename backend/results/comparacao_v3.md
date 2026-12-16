# Agente v2 × buscas do v3

Gerado por `python comparar.py --v3` em 2026-12-15 20:58 · coleção `quantum_kb_structural` · 22 perguntas (18 com resposta) · top-3 · 20 candidatos para o reranker.

| Estratégia | Hit@3 | MRR | ms/pergunta | Tokens/pergunta | Desatualizados no top-3 |
|---|---:|---:|---:|---:|---:|
| v2 | 0.83 | 0.798 | 94.0 | 330 | 0 |
| bm25 | 0.78 | 0.757 | 0.6 | 334 | 0 |
| hibrido | 1.00 | 0.843 | 64.7 | 349 | 0 |
| hibrido_rerank | 0.89 | 0.879 | 5385.2 | 319 | 0 |

## Posição do trecho certo por pergunta

`—` = fora do top-10.

| Pergunta | Armadilha | v2 | bm25 | hibrido | hibrido_rerank |
|---|---|---|---|---|---|
| q01 | versao | 1 | 1 | 1 | 1 |
| q02 | versao | 1 | 7 | 3 | 1 |
| q03 | excecao | 1 | 1 | 1 | 1 |
| q04 | excecao | 1 | 1 | 1 | 1 |
| q05 | tabela | 1 | 2 | 1 | 1 |
| q06 | prazos_parecidos | 1 | 1 | 1 | 1 |
| q07 | regra_curta | 1 | 1 | 1 | 1 |
| q11 | tabela | 1 | 1 | 1 | 1 |
| q12 | excecao | 1 | 1 | 1 | 1 |
| q13 | prazos_parecidos | 1 | 1 | 1 | 1 |
| q14 | tabela | 1 | 1 | 1 | 1 |
| g01 | do_grupo | 1 | 1 | 1 | 1 |
| r01 | nome_exato | 5 | 2 | 2 | 13 |
| r02 | nome_exato | 1 | 1 | 1 | 1 |
| r03 | giria | 5 | 1 | 1 | 4 |
| r04 | giria | 2 | 6 | 2 | 1 |
| r05 | giria | 3 | 7 | 3 | 1 |
| r06 | conversa | 8 | 6 | 2 | 2 |

## Decisão do grupo

- Estratégia escolhida para o agente v3 e por quê (com os números acima): **hibrido_rerank** (BM25 + Qdrant por RRF,
  20 candidatos, reordenados pelo cross-encoder, `KB_TOP_K=3`). Tem o maior MRR (0.879 contra 0.798 do v2, 0.757 do
  bm25 e 0.843 da híbrida) e, principalmente, é o único cujo score separa "tem resposta" de "não tem resposta"
  (`calibrar.py --score rerank`: limiar -0.611, 0 de 12 com resposta abaixo e 0 de 4 sem resposta acima). O RRF da
  híbrida só mede posição, então não serve para o agente se abster.
- O que o reranker custa: Hit@3 cai de 1.00 (híbrida) para 0.89, porque derruba o `pending` (r01) para o 13º lugar, e a
  latência vai de ~65 ms para ~5,4 s por pergunta, na CPU. O reranker ajudou em r04, r05 (gíria) e q02 (sobe de 3º para 1º)
  e atrapalhou em r01 (nome exato) e r03 (de 1º para 4º).
- A híbrida sem reranker é a alternativa se a latência importar mais que a abstenção correta.
