# Agente v2 × buscas do v3

Gerado por `python comparar.py --v3` em 2026-12-15 20:42 · coleção `quantum_kb` · 31 perguntas (27 com resposta) · top-3 · 20 candidatos para o reranker.

| Estratégia | Hit@3 | MRR | ms/pergunta | Tokens/pergunta | Desatualizados no top-3 |
|---|---:|---:|---:|---:|---:|
| v2 | 0.85 | 0.871 | 11.2 | 308 | 0 |
| bm25 | 0.81 | 0.714 | 0.2 | 324 | 0 |
| hibrido | 0.96 | 0.917 | 10.4 | 317 | 0 |
| hibrido_rerank | 0.93 | 0.910 | 150.9 | 313 | 0 |

## Posição do trecho certo por pergunta

`—` = fora do top-10.

| Pergunta | Armadilha | v2 | bm25 | hibrido | hibrido_rerank |
|---|---|---|---|---|---|
| q01 | versao | 1 | 1 | 1 | 1 |
| q02 | versao | 1 | 9 | 1 | 1 |
| q03 | excecao | 1 | 1 | 1 | 1 |
| q04 | excecao | 1 | 1 | 1 | 1 |
| q05 | tabela | 1 | 3 | 1 | 1 |
| q06 | prazos_parecidos | 1 | 1 | 1 | 1 |
| q07 | regra_curta | 1 | 1 | 1 | 1 |
| q11 | tabela | 1 | 1 | 1 | 1 |
| q12 | excecao | 1 | 1 | 1 | 1 |
| q13 | prazos_parecidos | 1 | 1 | 1 | 1 |
| q14 | excecao | 1 | 1 | 1 | 1 |
| g01 | do_grupo | 1 | 1 | 1 | 1 |
| g02 | do_grupo | 1 | 1 | 1 | 1 |
| g03 | do_grupo | 1 | 3 | 1 | 1 |
| g04 | do_grupo | 1 | 1 | 1 | 1 |
| g05 | do_grupo | 1 | 1 | 1 | 1 |
| g06 | do_grupo | 1 | — | 10 | 1 |
| g07 | do_grupo | 1 | 2 | 1 | 1 |
| g08 | do_grupo | 1 | 2 | 1 | 1 |
| g09 | do_grupo | 1 | 1 | 1 | 1 |
| g10 | do_grupo | 1 | 2 | 1 | 1 |
| r01 | nome_exato | 5 | 1 | 1 | 12 |
| r02 | nome_exato | 1 | 1 | 1 | 1 |
| r03 | giria | 5 | 2 | 1 | 6 |
| r04 | giria | — | 4 | 3 | 1 |
| r05 | giria | 1 | 4 | 1 | 1 |
| r06 | conversa | 8 | — | 3 | 3 |

## Decisão do grupo

- Estratégia escolhida para o agente v3 e por quê (com os números acima): **hibrido_rerank** (`KB_BACKEND=hibrido`, 20 candidatos → top-3).
  - A busca híbrida sozinha teve o melhor número (Hit@3 0.96, MRR 0.917) contra 0.93 / 0.910 do rerank: a diferença é 1 pergunta em 27.
    O rerank perde r01 (nome exato, 1 → 12) e r03 (gíria, 1 → 6), mas resgata g06 (10 → 1) e r04 (3 → 1).
  - Ficamos com o reranker por causa do limiar: o score do RRF só reflete posições (1/(60+pos)), então não separa uma pergunta
    sem resposta de uma com resposta. O logit do cross-encoder separa (calibração: limiar −4.222, `results/calibracao_rerank.json`).
  - O custo é a latência: ~151 ms por pergunta contra ~10 ms, irrelevante perto da chamada ao LLM.
  - Os dois lados usam os mesmos trechos do v2 (parent_child, filhos de até 40 palavras), por isso o BM25 indexa parent_child e não structural.

