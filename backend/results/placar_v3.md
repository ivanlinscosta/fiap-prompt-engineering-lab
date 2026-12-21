# Placar do agente: v2 × v3

Grupo: Grupo 05 · Turma 5AIER (`QUANTUM_LAB_GROUP=grupo-05`)

| Integrante | RM |
|---|---|
| Heitor Vrunski Moreira | RM377654 |
| Kelvin Wiliian Benites Umbelino | RM378330 |
| Lucas Lahm | RM377522 |
| Otavio Correa Ferreira | RM378442 |

Gerado em: 2026-12-21

As duas versões medidas no **mesmo** `golden_v3.json`, com o mesmo LLM e a mesma temperatura.
Copie os números dos arquivos indicados na coluna "De onde vem". Não arredonde a favor do v3.

LLM das duas versões e do juiz: `fiap-standard`, no gateway da FIAP. O `fiap-fast`, usado nas entregas
anteriores, respondia 404 no gateway em 21/12/2026 (o modelo por trás dele foi descontinuado). Por isso os
números do v2 daqui não são os da entrega da Aula 03: o v2 foi medido de novo, no golden, com o
`fiap-standard`. Temperatura do agente: 0,1. API da Quantum em modo `mock`.

| Métrica | v2 | v3 | De onde vem |
|---|---:|---:|---|
| Hit@3 da busca | 0.86 | 0.93 | `results/comparacao_v3.md`, linhas `v2` e a estratégia do v3 |
| MRR da busca | 0.847 | 0.891 | `results/comparacao_v3.md` |
| Respostas certas (de 21, com o golden completo) | 16 | 17 | `respostas_certas` em `results/metricas_v2.json` e `metricas_v3.json` |
| Fidelidade média (0 a 1) | 0.881 | 0.976 | `fidelidade` nas métricas, gravada pelo `juiz.py avaliar` |
| Abstenção certa (sem resposta → atendente) | 4 de 5 | 5 de 5 | `abstencao_certa` nas métricas |
| Tokens de contexto por pergunta | 315 | 315 | `results/comparacao_v3.md`, coluna Tokens/pergunta |
| Latência p95 (ms) | 3228 | 5153 | `latencia_p95_ms` nas métricas (tempo do `/api/chat` inteiro) |

O Hit@3, o MRR e os tokens vêm das 33 perguntas do `comparar.py --v3` (15/12). As outras linhas vêm das 21
perguntas do golden (21/12).

## Juiz

- Concordância do juiz com o grupo (`python juiz.py calibrar`): fidelidade 0.90 · relevância 1.00 (n = 10)
  Concordância exata; até 1 ponto, 1.00 nos dois critérios. Detalhe em `results/juiz_calibracao.json`.
  A única divergência é a fidelidade de q05: a resposta diz "15 dias corridos a partir da entrega"; o trecho (`quantum_returns.md` 6.1) traz os 15 dias corridos, mas não "a partir da entrega". O grupo deu 2 e o juiz deu 1, por tratar o complemento como detalhe sem apoio literal.
- Temperatura usada: 0.0 (o `llm_client.gerar()` passou a aceitar `temperatura`; o agente continua em 0,1)
- O que mudou na rubrica entre a primeira e a última calibração: nada. A primeira calibração já passou da
  meta de 0,80 nos dois critérios, e a rubrica ficou como estava.

Decisões da rubrica (`prompts/juiz_v1.md`): a resposta que só encaminha para um atendente tem fidelidade 2
(não afirma nada) e relevância 2 quando os trechos não respondem à pergunta, ou 0 quando respondem.

## Regressão

Saída de `python regressao.py --baseline results/metricas_v2.json --nova results/metricas_v3.json`:

```
Base: metricas_v2.json (v2) · nova: metricas_v3.json (v3)

  correcao    0.762 -> 0.810  (+0.048, tolerância -0.02)
  fidelidade  0.881 -> 0.976  (+0.095, tolerância -0.05)

Perguntas que pioraram: nenhuma
Fatos proibidos na nova: nenhum

LIBERADO: a versão nova não piorou além das tolerâncias.
codigo de saida: 0
```

Perguntas que pioraram, e por quê (camada que falhou: busca, reranker, prompt ou integração):

| Pergunta | v2 | v3 | Camada | Por quê |
|---|---|---|---|---|
| nenhuma | | | | Nenhuma pergunta certa no v2 ficou errada no v3. |

Mudou para melhor: q10 ("A garantia cobre roubo do celular?", sem resposta na base). O v2 respondeu com
`needs_human = false` a partir de `quantum_warranty.md` 3.1 (cosseno 0.887, acima do limiar 0.860); no v3 o
reranker deu -2.69, abaixo do limiar -0.783, e o agente encaminhou para o atendente.

Erradas nas duas versões: q16, q17, q19 e q21 (README, seção 28, limitações).

## Decisão do grupo

- [x] O v3 substitui o v2 (tag `v3`)
- [ ] O v3 ainda não substitui o v2

Justificativa, com os números acima (o que ganhou, o que custou em latência e o que o regressao.py disse):

O `regressao.py` liberou (código de saída 0): a correção subiu de 0.762 para 0.810 (+0.048), a fidelidade
do juiz subiu de 0.881 para 0.976 (+0.095), nenhuma pergunta piorou e nenhuma resposta do v3 trouxe fato
proibido. O ganho está na abstenção: o v3 segurou as 5 perguntas sem resposta (o v2, 4), e nas respostas de
q09 e q20 o juiz deixou de apontar fatos sem apoio nos trechos. Na busca, o Hit@3 foi de 0.86 para 0.93 e o
MRR de 0.847 para 0.891, com os mesmos 315 tokens de contexto.

O custo é a latência: o p95 do chat foi de 3228 ms para 5153 ms (+60%), por causa do reranker em CPU
(2611 ms por pergunta na medição da busca). E o v3 não resolveu o que o v2 errava: as três perguntas
coloquiais novas do golden (q17, q19 e q21) continuam indo para o atendente nas duas versões.

O juiz que mediu a fidelidade concorda com o grupo em 0.90 (fidelidade) e 1.00 (relevância) na amostra de
10 respostas, acima da meta de 0,80.
