# Placar do agente: v2 × v3

Grupo: 09 (Guiherme, Jaffer, Patrick e Paulo Roberto)
Gerado em: 2026-12-15

As duas versões medidas no **mesmo** `golden_v3.json`, com o mesmo LLM e a mesma temperatura.
Copie os números dos arquivos indicados na coluna "De onde vem". Não arredonde a favor do v3.

| Métrica | v2 | v3 | De onde vem |
|---|---:|---:|---|
| Hit@3 da busca | 0,93 | 0,93 | `results/comparacao_v3.md`, linhas `v2` e a estratégia do v3 |
| MRR da busca | 0,936 | 0,914 | `results/comparacao_v3.md` |
| Respostas certas (de 21, com o golden completo) | 18 | 18 | `respostas_certas` em `results/metricas_v2.json` e `metricas_v3.json` |
| Fidelidade média (0 a 1) | 0,810 | 0,833 | `fidelidade` nas métricas, gravada pelo `juiz.py avaliar` |
| Abstenção certa (sem resposta → atendente) | 4 de 5 | 5 de 5 | `abstencao_certa` nas métricas |
| Tokens de contexto por pergunta | 316 | 310 | `results/comparacao_v3.md`, coluna Tokens/pergunta |
| Latência p95 (ms) | 4964 | 4068 | `latencia_p95_ms` nas métricas (tempo do `/api/chat` inteiro) |

## Juiz

- Concordância do juiz com o grupo (`python juiz.py calibrar`): fidelidade 0,90 · relevância 1,00 (n = 10)
- Temperatura usada: 0,0 (o `llm_client.gerar()` passou a aceitar `temperatura`)
- O que mudou na rubrica entre a primeira e a última calibração: nada, uma única calibração (a concordância já passou de 0,80). A divergência (q05, fidelidade) é o juiz estar certo: a resposta diz que o prazo conta "a partir da data de entrega", que não está no trecho 6.1 (está no 3.1). A nota do grupo foi mantida, como manda o README.

## Regressão

Saída de `python regressao.py --baseline results/metricas_v2.json --nova results/metricas_v3.json`:

```
Base: metricas_v2.json (v2) · nova: metricas_v3.json (v3)

  correcao    0.857 -> 0.857  (+0.000, tolerância -0.02)
  fidelidade  0.810 -> 0.833  (+0.023, tolerância -0.05)

Perguntas que pioraram: q19
Fatos proibidos na nova: nenhum

LIBERADO: a versão nova não piorou além das tolerâncias.
```

Código de saída: 0.

Perguntas que pioraram, e por quê (camada que falhou: busca, reranker, prompt ou integração):

| Pergunta | v2 | v3 | Camada | Por quê |
|---|---|---|---|---|
| q19 | certa | não encontrou | reranker | O trecho certo (`quantum_returns.md` 5.1) estava em 3º na híbrida, mas o reranker o pôs em 5º e deu −8,7 ao melhor trecho da pergunta com cumprimento e história: abaixo do limiar, foi para o atendente |
| q10 | inventou | segurou | prompt/limiar | O v3 melhorou: com o limiar do reranker o trecho de outro assunto deixou de chegar ao LLM |

## Decisão do grupo

- [x] O v3 substitui o v2 (tag `v3`)
- [ ] O v3 ainda não substitui o v2

Justificativa, com os números acima (o que ganhou, o que custou em latência e o que o regressao.py disse):

O `regressao.py` liberou (código 0). A correção empata (18 de 21 nas duas versões), a fidelidade sobe de 0,810
para 0,833, a abstenção certa vai de 4 de 5 para 5 de 5 (o v2 inventava a q10) e nenhum fato proibido apareceu.
Custo: 76 ms por pergunta a mais, pequeno perto dos 3 a 5 s do LLM; a latência p95 do chat não piorou (4964 → 4068 ms).

O ganho é menor do que o esperado, e o grupo precisa saber: o Hit@3 da busca não muda (0,93) e o MRR cai um
pouco (0,936 → 0,914), porque o embedding do gateway já era bom. O v3 também perde onde o v2 acertava: a q19
(conversa) e a r01 (`pending`). Dois pontos fracos continuam abertos: o limiar escolhido corta perguntas com gíria
que a base responde (q17 e q19), e o juiz não enxerga essas abstenções erradas (relevância 1,00 nas duas versões).

**Decisão proposta (o grupo confere antes de dar o `git tag v3`):** o v3 substitui o v2, pela abstenção e pela
fidelidade, sem regressão além da tolerância.
