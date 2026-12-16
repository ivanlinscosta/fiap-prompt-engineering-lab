# Agente v2 × buscas do v3

Gerado por `python comparar.py --v3` em 2026-12-15 20:41 · coleção `quantum_kb` · 31 perguntas (27 com resposta) · top-3 · 20 candidatos para o reranker.

> `ms/pergunta` mede a busca em si (Qdrant, BM25 e reranker). O embedding da pergunta é calculado antes de cronometrar, porque com o gateway ele é uma chamada de rede que as buscas vetoriais pagam igual.

| Estratégia | Hit@3 | MRR | ms/pergunta | Tokens/pergunta | Desatualizados no top-3 |
|---|---:|---:|---:|---:|---:|
| v2 | 0.93 | 0.936 | 0.4 | 316 | 0 |
| bm25 | 0.85 | 0.757 | 0.1 | 314 | 0 |
| hibrido | 0.96 | 0.858 | 0.5 | 319 | 0 |
| hibrido_rerank | 0.93 | 0.914 | 76.1 | 310 | 0 |

## Posição do trecho certo por pergunta

`—` = fora do top-10.

| Pergunta | Armadilha | v2 | bm25 | hibrido | hibrido_rerank |
|---|---|---|---|---|---|
| q01 | versao | 1 | 1 | 1 | 1 |
| q02 | versao | 1 | 7 | 2 | 1 |
| q03 | excecao | 1 | 1 | 1 | 1 |
| q04 | excecao | 1 | 1 | 1 | 1 |
| q05 | tabela | 1 | 2 | 1 | 1 |
| q06 | prazos_parecidos | 1 | 1 | 1 | 1 |
| q07 | regra_curta | 1 | 1 | 1 | 1 |
| q11 | tabela | 1 | 1 | 1 | 1 |
| q12 | excecao | 1 | 1 | 1 | 1 |
| q13 | prazos_parecidos | 1 | 1 | 1 | 1 |
| q14 | regra_curta | 1 | 1 | 1 | 1 |
| g01 | do_grupo | 1 | 1 | 1 | 1 |
| g02 | do_grupo | 1 | 1 | 1 | 1 |
| g03 | do_grupo | 1 | 2 | 1 | 1 |
| g04 | do_grupo | 1 | 1 | 1 | 1 |
| g05 | do_grupo | 1 | 2 | 1 | 1 |
| g06 | do_grupo | 1 | 1 | 1 | 1 |
| g07 | do_grupo | 1 | 3 | 2 | 1 |
| g08 | do_grupo | 1 | 1 | 1 | 1 |
| g09 | do_grupo | 1 | 2 | 2 | 1 |
| g10 | do_grupo | 1 | 1 | 1 | 1 |
| r01 | nome_exato | 1 | 2 | 1 | 12 |
| r02 | nome_exato | 1 | 1 | 1 | 1 |
| r03 | giria | 8 | 1 | 2 | 3 |
| r04 | giria | 1 | 6 | 2 | 1 |
| r05 | giria | 7 | 7 | 6 | 1 |
| r06 | conversa | 1 | 6 | 2 | 4 |

## Decisão do grupo

- Estratégia escolhida para o agente v3: **`hibrido_rerank`** (é o que o `KB_BACKEND=hibrido` executa).
- Por quê, com os números acima:
  - **Hit@3 não melhora sobre o v2 (0,93 = 0,93)** e o MRR é um pouco menor (0,914 contra 0,936), porque o
    embedding `fiap-embedding` do grupo já é forte nas perguntas bem escritas (v2 em 1º lugar em quase todas).
  - O ganho está nas perguntas do jeito do cliente (r03 a r06 e q17): o v2 achou o trecho em 8º e 7º lugar
    em r03 e r05; o `hibrido_rerank` sobe r05 para 1º e r03 para 3º. A `hibrido` pura tem o melhor Hit@3 (0,96).
  - O reranker **perde** em r01 (`pending`: do 1º para o 12º) e r06 (conversa: do 1º para o 4º).
  - Custo: 76 ms/pergunta contra 0,4 ms do v2, irrelevante diante dos 3 a 5 s da chamada ao LLM.
  - Só o score do reranker tem sentido para o `KB_LIMIAR` (o RRF fica sempre entre 0,01 e 0,03 e nunca separa
    "com resposta" de "sem resposta"): por isso o agente usa a híbrida **com** reranker.
