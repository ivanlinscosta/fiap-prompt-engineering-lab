# Placar do agente · v2 × v3

Grupo 08 · 15/12/2026

**O v3 acertou quatro casos a mais, mas ainda errou 11 de 21.** O teste automático liberou a versão pelos critérios disponíveis. A fidelidade ainda não foi avaliada.

## Respostas no mesmo conjunto de 21 perguntas

As duas execuções usaram `golden_v3.json`, o modelo local Qwen2.5-1.5B-Instruct Q4_K_M, temperatura zero e até três trechos por resposta. O v2 usou Qdrant com limiar 0,80. O v3 reordenou 20 candidatos da busca híbrida com limiar −0,611. Os sete gabaritos adicionais têm “Grupo 08” como identificação coletiva de revisão.

| Métrica | v2 | v3 | Variação |
|---|---:|---:|---:|
| Respostas certas, incluindo abstenções | 6/21 | 10/21 | +4 |
| Correção | 28,6% | 47,6% | +19,0 p.p. |
| Acertos quando havia resposta | 3/16 | 5/16 | +2 |
| Abstenção certa | 3/5 | 5/5 | +2 |
| Fatos proibidos | 1 | 0 | −1 |
| Fidelidade média | Pendente | Pendente | — |
| Latência p95 do chat | 12.965 ms | 31.325 ms | +18.360 ms |

Os tempos incluem a chamada completa ao chat em CPU. A carga da máquina variou entre execuções. Fontes em [métricas do v2](metricas_v2.json) e [métricas do v3](metricas_v3.json).

## Busca

A [comparação de busca](comparacao_v3.md) usou uma bateria separada de 20 perguntas, 17 com resposta. Esses números não medem o acerto final do chat.

| Métrica | v2 | v3 com reranker |
|---|---:|---:|
| Hit@3 | 0,82 | 0,88 |
| MRR | 0,786 | 0,868 |
| Tokens de contexto por pergunta | 317 | 313 |

## Juiz

A [amostra de dez respostas](juiz_calibracao.json) teve notas sugeridas pelo assistente e aprovadas pelo usuário. A [primeira rodada](juiz_calibracao_inicial.json) obteve 30% de concordância em fidelidade e 20% em relevância. Após esclarecer a regra de encaminhamento sem evidência, a segunda atingiu 80% em cada critério com as mesmas notas e temperatura zero.

O resultado atingiu o mínimo do laboratório. Sete casos têm a mesma resposta de encaminhamento e o juiz deu fidelidade máxima em todos os dez casos, inclusive q13, que devolveu apenas “resposta”. Recomenda-se validar com casos diversos antes de confiar nessa métrica. Ainda falta medir a fidelidade das duas versões no conjunto completo.

## Regressão

```text
Base: metricas_v2.json (v2) · nova: metricas_v3.json (v3)

  correcao    0.286 -> 0.476  (+0.190, tolerância -0.02)
  fidelidade  —  (sem a métrica numa das versões: rode o juiz.py avaliar)

Perguntas que pioraram: q04
Fatos proibidos na nova: nenhum

LIBERADO: a versão nova não piorou além das tolerâncias.
```

O v3 passou a acertar q01, q03, q10, q20 e q21. Em q10 e q20, encaminhou corretamente perguntas sem resposta na base.

| Pergunta que piorou | v2 | v3 | Diagnóstico |
|---|---|---|---|
| q04 · Garantia de notebook sem registro | 90 dias | Encaminhou ao atendente | A seção correta apareceu em primeiro na comparação de busca. O chat não citou fontes. Investigar o corte pelo limiar e a validação das citações antes de atribuir a causa ao modelo. |

## Recomendação técnica provisória para o grupo

- [ ] O v3 substitui o v2
- [x] O v3 ainda não substitui o v2

O v3 encaminhou 10 das 16 perguntas que tinham resposta e levou 2,42 vezes o tempo do v2 no p95. Antes de substituir a versão, investigar as abstenções e validar o juiz em uma amostra mais diversa. Em q13, o agente citou a seção correta, mas devolveu apenas a palavra “resposta”, copiada do exemplo de formato. Testar uma revisão do prompt e repetir a comparação nas mesmas perguntas.
