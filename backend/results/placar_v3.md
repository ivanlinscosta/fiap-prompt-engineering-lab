# Placar do agente: v2 × v3

Grupo: grupo-04
Gerado em: 2026-12-21

As duas versões medidas no **mesmo** `golden_v3.json`, com o mesmo LLM e a mesma temperatura.
Copie os números dos arquivos indicados na coluna "De onde vem". Não arredonde a favor do v3.

| Métrica | v2 | v3 | De onde vem |
|---|---:|---:|---|
| Hit@3 da busca | 0.92 | 0.92 | `results/comparacao_v3.md`, v2 e hibrido_rerank |
| MRR da busca | 0.805 | 0.861 | `results/comparacao_v3.md` |
| Respostas certas (de 21, com o golden completo) | 5 de 21 (0.238) | 5 de 21 (0.238) | `respostas_certas` em `results/metricas_v2.json` e `metricas_v3.json` |
| Fidelidade média (0 a 1) | não medida | não medida | ausência em ambas as métricas; `juiz.py avaliar` não foi concluído |
| Abstenção certa (sem resposta → atendente) | 5 de 5 | 5 de 5 | `abstencao_certa` nas métricas |
| Tokens de contexto por pergunta | 322 | 359 | `results/comparacao_v3.md`, coluna Tokens/pergunta |
| Latência p95 (ms) | 876 | 16067 | `latencia_p95_ms` nas métricas (tempo do `/api/chat` inteiro) |

## Juiz

- Estado da calibração: o arquivo `juiz_calibracao.json` contém justificativas revisadas contra as políticas do Quantum Commerce e não contém texto mockado. Elas foram montadas sem chamada ao gateway e não substituem uma calibração humana real com o juiz LLM; o campo `nota_grupo` precisa ser confirmado pelos integrantes.
- Concordância registrada no arquivo atual: fidelidade 1.00 · relevância 1.00 (n = 10), antes da confirmação real das notas do grupo e da execução do juiz.
- Temperatura usada: 0.0
- O que mudou na rubrica entre a primeira e a última calibração: não houve mudança registrada nesta execução.

## Regressão

Saída de `python regressao.py --baseline results/metricas_v2.json --nova results/metricas_v3.json`:

```
Base: metricas_v2.json (v2) · nova: metricas_v3.json (v3)

  correcao    0.238 -> 0.238  (+0.000, tolerância -0.02)
  fidelidade  —  (sem a métrica numa das versões: rode o juiz.py avaliar)

Perguntas que pioraram: nenhuma
Fatos proibidos na nova: nenhum

LIBERADO: a versão nova não piorou além das tolerâncias.
```

Perguntas que pioraram, e por quê (camada que falhou: busca, reranker, prompt ou integração):

| Pergunta | v2 | v3 | Camada | Por quê |
|---|---|---|---|---|
| Nenhuma registrada | igual/igual | igual/igual | — | Não há pergunta piorada pelos campos `por_pergunta` das duas métricas. |

## Decisão do grupo

- [ ] O v3 substitui o v2 (tag `v3`)
- [x] O v3 ainda não substitui o v2

Justificativa, com os números acima (o que ganhou, o que custou em latência e o que o regressao.py disse):

Embora o reranker melhore MRR da busca de 0.805 para 0.861 e mantenha Hit@3 em 0.92, respostas certas continuam iguais (5/21, correção 0.238), a fidelidade não foi medida com um juiz real, a latência p95 sobe de 876 ms para 16067 ms e o ambiente apresentou falha 404 do gateway do LLM. A regressão foi LIBERADA e não encontrou fatos proibidos ou perguntas pioradas, mas o gate não é suficiente para substituir o v2 com esses resultados. A decisão é não substituir até corrigir o modelo/gateway, medir fidelidade real e repetir o placar.
