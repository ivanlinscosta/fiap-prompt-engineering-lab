# Agente v2 × buscas do v3

Gerado por `python comparar.py --v3` em 2026-12-16 17:27 · coleção `quantum_kb` · 31 perguntas (27 com resposta) · top-3 · 20 candidatos para o reranker.

| Estratégia | Hit@3 | MRR | ms/pergunta | Tokens/pergunta | Desatualizados no top-3 |
|---|---:|---:|---:|---:|---:|
| v2 | 0.89 | 0.865 | 211.5 | 312 | 0 |
| bm25 | 0.81 | 0.757 | 0.2 | 318 | 0 |
| hibrido | 1.00 | 0.895 | 275.7 | 326 | 0 |
| hibrido_rerank | 0.89 | 0.889 | 3932.7 | 310 | 0 |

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
| q14 | prazos_parecidos | 1 | 1 | 1 | 1 |
| g01 | do_grupo | 1 | 1 | 1 | 1 |
| g02 | do_grupo | 1 | 1 | 1 | 6 |
| g03 | do_grupo | 1 | 6 | 1 | 1 |
| g04 | do_grupo | 1 | 1 | 1 | 1 |
| g05 | do_grupo | 1 | 1 | 1 | 1 |
| g06 | do_grupo | 1 | 3 | 1 | 1 |
| g07 | do_grupo | 1 | 1 | 1 | 1 |
| g08 | do_grupo | 1 | 3 | 1 | 1 |
| g09 | do_grupo | 1 | 1 | 1 | 1 |
| g10 | do_grupo | 1 | 1 | 1 | 1 |
| r01 | nome_exato | 5 | 2 | 2 | 13 |
| r02 | nome_exato | 1 | 1 | 1 | 1 |
| r03 | giria | 5 | 1 | 1 | 4 |
| r04 | giria | 2 | 6 | 2 | 1 |
| r05 | giria | 3 | 7 | 3 | 1 |
| r06 | conversa | 8 | 6 | 2 | 2 |

## Decisão do grupo

**Estratégia escolhida: `hibrido_rerank`** (`KB_BACKEND=hibrido`, `KB_CANDIDATOS=20`, `KB_TOP_K=3`,
`KB_LIMIAR=-0.72`).

A escolha se baseia nas seguintes considerações:

1. **Na busca, o reranker não trouxe um ganho que compense o tempo a mais.** A busca híbrida sozinha já
   colocava o trecho certo entre os três primeiros em todas as perguntas (Hit@3 de 1,00). O reranker,
   cerca de 14 vezes mais lento, acertou menos (Hit@3 de 0,89): melhorou algumas perguntas e piorou
   outras. Em "o pedido tá pending faz tempo", por exemplo, ele entendeu a pergunta como reclamação de
   atraso e trocou a explicação do status pela regra de pedido extraviado.

2. **Por outro lado, a nota do reranker é a única que permite ao agente reconhecer quando a base não tem
   a resposta.** No v2, as notas das perguntas com e sem resposta ficavam praticamente iguais, e o agente
   acabava respondendo o que não sabia, como na pergunta sobre o prazo de entrega no Japão, em que inventou
   um prazo. Com o reranker, as perguntas sem resposta recebem notas claramente mais baixas: com o limiar
   de −0,72, nenhuma delas chega ao LLM. O custo é que poucas perguntas com resposta (3 de 21) são
   encaminhadas a um atendente sem necessidade.

Por essas duas questões, e considerando que se trata de um agente de atendimento, em que é importante zelar
para que ele não responda algo falso ao cliente, o grupo optou pela busca híbrida com reranker: é preferível
encaminhar algumas perguntas a um atendente a correr o risco de o agente inventar uma resposta.
