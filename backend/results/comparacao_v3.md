# Agente v2 × buscas do v3

Gerado por `python comparar.py --v3` em 2026-12-15 22:17 · coleção `quantum_kb` · 33 perguntas (29 com resposta) · top-3 · 20 candidatos para o reranker.

| Estratégia | Hit@3 | MRR | ms/pergunta | Tokens/pergunta | Desatualizados no top-3 |
|---|---:|---:|---:|---:|---:|
| v2 | 0.86 | 0.847 | 37.3 | 315 | 0 |
| bm25 | 0.83 | 0.823 | 0.3 | 325 | 0 |
| hibrido | 1.00 | 0.879 | 35.7 | 332 | 0 |
| hibrido_rerank | 0.93 | 0.891 | 2611.4 | 315 | 0 |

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
| q14 | tabela | 1 | 1 | 1 | 2 |
| q16 | excecao | 1 | 1 | 1 | 1 |
| q17 | versao | 1 | 1 | 1 | 1 |
| g01 | do_grupo | 1 | 1 | 1 | 1 |
| g02 | do_grupo | 1 | 1 | 1 | 1 |
| g03 | do_grupo | 5 | 4 | 3 | 2 |
| g04 | do_grupo | 1 | 1 | 1 | 1 |
| g05 | do_grupo | 1 | 1 | 1 | 1 |
| g06 | do_grupo | 1 | 1 | 1 | 1 |
| g07 | do_grupo | 1 | 1 | 1 | 1 |
| g08 | do_grupo | 1 | 1 | 1 | 1 |
| g09 | do_grupo | 1 | 1 | 1 | 1 |
| g10 | do_grupo | 1 | 1 | 1 | 1 |
| r01 | nome_exato | 5 | 2 | 2 | 13 |
| r02 | nome_exato | 1 | 1 | 1 | 1 |
| r03 | giria | 5 | 1 | 1 | 4 |
| r04 | giria | 2 | 6 | 2 | 1 |
| r05 | giria | 3 | 7 | 3 | 1 |
| r06 | conversa | 8 | 6 | 2 | 2 |

## Decisão do grupo

- Estratégia escolhida para o agente v3 e por quê (com os números acima): **`hibrido_rerank`**
  (`KB_BACKEND=hibrido`: BM25 + Qdrant pelo RRF, 20 candidatos, reranker, top-3).

  | | v2 | hibrido | hibrido_rerank |
  |---|---:|---:|---:|
  | Hit@3 | 0.86 | 1.00 | 0.93 |
  | MRR | 0.847 | 0.879 | 0.891 |
  | ms/pergunta | 37.3 | 35.7 | 2611.4 |

  - Contra o v2, o `hibrido_rerank` ganha em Hit@3 (0.86 → 0.93) e em MRR (0.847 → 0.891) com os mesmos
    315 tokens por pergunta. Ele põe em 1º lugar a evidência de q02, r04 e r05, que o v2 deixava em 1º, 2º e 3º
    e a híbrida em 3º, 2º e 3º.
  - Contra a híbrida sem reranker, ele **perde** em Hit@3 (1.00 → 0.93) e custa 73 vezes o tempo
    (35.7 → 2611.4 ms por pergunta, em CPU). O reranker derruba r01 ("o pedido tá pending faz tempo") do 2º
    para o 13º lugar e r03 ("chegou todo zoado") do 1º para o 4º. O ganho dele é só de ordem: MRR +0.012.
  - Ficamos com o reranker por um motivo que a tabela de busca não mostra: o **limiar**. O cosseno do v2 e o
    score do RRF ficam numa faixa estreita, com ou sem resposta (0.84 a 0.93 no cosseno), e não separam
    "tem resposta" de "não tem". O logit do reranker separa melhor: no `calibrar.py --score rerank`, com o
    limiar -0.783, nenhuma das 23 perguntas com resposta fica abaixo e 3 das 4 sem resposta ficam abaixo. No
    teste fim a fim (`results/placar_v3.md`), isso virou abstenção certa de 4 de 5 no v2 para 5 de 5 no v3.
  - O custo fica registrado como limitação: latência p95 do chat de 3228 ms para 5153 ms, e as perguntas
    coloquiais que o reranker pontua abaixo do limiar (README, seção 28).
