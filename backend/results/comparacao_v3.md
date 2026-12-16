# Agente v2 × buscas do v3

Gerado por `python comparar.py --v3` em 2026-12-15 20:48 · coleção `quantum_kb` · 20 perguntas (17 com resposta) · top-3 · 20 candidatos para o reranker.

| Estratégia | Hit@3 | MRR | ms/pergunta | Tokens/pergunta | Desatualizados no top-3 |
|---|---:|---:|---:|---:|---:|
| v2 | 0.82 | 0.786 | 65.9 | 317 | 0 |
| bm25 | 0.77 | 0.742 | 0.4 | 325 | 0 |
| hibrido | 1.00 | 0.833 | 46.7 | 338 | 0 |
| hibrido_rerank | 0.88 | 0.868 | 1845.6 | 313 | 0 |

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
| g01 | do_grupo | 1 | 1 | 1 | 1 |
| r01 | nome_exato | 5 | 2 | 2 | — |
| r02 | nome_exato | 1 | 1 | 1 | 1 |
| r03 | giria | 5 | 1 | 1 | 4 |
| r04 | giria | 2 | 6 | 2 | 1 |
| r05 | giria | 3 | 7 | 3 | 1 |
| r06 | conversa | 8 | 6 | 2 | 2 |

## Decisão do grupo

Usamos a busca híbrida com reranker para priorizar a posição da primeira evidência correta (MRR de 0,868 contra 0,833). O custo foi de 1.845,6 ms por pergunta contra 46,7 ms sem reordenação. Em r01 e r03 a evidência saiu do top 3, reduzindo o Hit@3 de 17/17 para 15/17. A calibração em 14 perguntas sugeriu o limiar de -0,611.
