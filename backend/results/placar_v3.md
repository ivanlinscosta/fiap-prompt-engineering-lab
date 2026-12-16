# Placar do agente: v2 × v3

Grupo: <!-- nomes -->
Gerado em: <!-- data -->

As duas versões medidas no **mesmo** `golden_v3.json`, com o mesmo LLM e a mesma temperatura.
Copie os números dos arquivos indicados na coluna "De onde vem". Não arredonde a favor do v3.

| Métrica | v2 | v3 | De onde vem |
|---|---:|---:|---|
| Hit@3 da busca | | | `results/comparacao_v3.md`, linhas `v2` e a estratégia do v3 |
| MRR da busca | | | `results/comparacao_v3.md` |
| Respostas certas (de 21, com o golden completo) | | | `respostas_certas` em `results/metricas_v2.json` e `metricas_v3.json` |
| Fidelidade média (0 a 1) | | | `fidelidade` nas métricas, gravada pelo `juiz.py avaliar` |
| Abstenção certa (sem resposta → atendente) | | | `abstencao_certa` nas métricas |
| Tokens de contexto por pergunta | | | `results/comparacao_v3.md`, coluna Tokens/pergunta |
| Latência p95 (ms) | | | `latencia_p95_ms` nas métricas (tempo do `/api/chat` inteiro) |

## Juiz

- Concordância do juiz com o grupo (`python juiz.py calibrar`): fidelidade ____ · relevância ____ (n = __)
- Temperatura usada: ____
- O que mudou na rubrica entre a primeira e a última calibração:

## Regressão

Saída de `python regressao.py --baseline results/metricas_v2.json --nova results/metricas_v3.json`:

```
(cole aqui)
```

Perguntas que pioraram, e por quê (camada que falhou: busca, reranker, prompt ou integração):

| Pergunta | v2 | v3 | Camada | Por quê |
|---|---|---|---|---|
| | | | | |

## Decisão do grupo

- [ ] O v3 substitui o v2 (tag `v3`)
- [ ] O v3 ainda não substitui o v2

Justificativa, com os números acima (o que ganhou, o que custou em latência e o que o regressao.py disse):

<!-- escreva aqui -->
