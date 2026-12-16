# Placar do agente: v2 × v3

Grupo: GRUPO 3 (nomes e RMs na seção 15 do README, ainda em branco)
Gerado em: 2026-12-15

As duas versões medidas no **mesmo** `golden_v3.json` (21 perguntas), com o mesmo LLM (`fiap-standard`), a mesma
temperatura e o **mesmo roteador**. Os números vêm dos arquivos indicados na coluna "De onde vem".

| Métrica | v2 | v3 | De onde vem |
|---|---:|---:|---|
| Hit@3 da busca | 0.83 | 0.89 (híbrida sem reranker: 1.00) | `results/comparacao_v3.md`, linhas `v2` e `hibrido_rerank` |
| MRR da busca | 0.798 | 0.879 | `results/comparacao_v3.md` |
| Respostas certas (de 21, com o golden completo) | 15 | 18 | `respostas_certas` em `results/metricas_v2.json` e `metricas_v3.json` |
| Correção (certas / total) | 0.714 | 0.857 | `correcao` nas métricas |
| Fidelidade média (0 a 1) | 1.000 | 1.000 | `fidelidade` nas métricas, gravada pelo `juiz.py avaliar` |
| Abstenção certa (sem resposta → atendente) | 4 de 5 | 4 de 5 | `abstencao_certa` nas métricas |
| Tokens de contexto por pergunta | 330 | 319 | `results/comparacao_v3.md`, coluna Tokens/pergunta |
| Latência p95 (ms) | 4385 | 6709 | `latencia_p95_ms` nas métricas (tempo do `/api/chat` inteiro) |

> Não arredondamos a favor do v3: a híbrida **sem** reranker tem Hit@3 maior (1.00) que a com reranker (0.89),
> e o reranker custa ~5,4 s por pergunta na CPU contra ~65 ms da híbrida (`comparacao_v3.md`).

## Juiz

- Concordância do juiz com o grupo (`python juiz.py calibrar`): fidelidade 1.00 · relevância 1.00 (n = 10)
- Temperatura usada: 0.0 (`TEMPERATURA` em `juiz.py`; o `_gerar_openai` do `llm_client.py` já usa 0)
- O que mudou na rubrica entre a primeira e a última calibração: a rubrica foi escrita (notas 0 a 2 de fidelidade e
  relevância) e, ao medir a v3, o juiz deu fidelidade 0 à resposta fixa de "fora do escopo" (criptomoeda) e 2 à mesma
  resposta na v2. Era falha da rubrica, que não dizia o que fazer com respostas que só informam o escopo ou recusam.
  Acrescentou-se a regra "resposta de escopo ou de recusa: fidelidade 2". As duas versões foram rejulgadas na rubrica nova.
- **Ressalva:** as notas do "grupo" desta calibração foram dadas pelo assistente Claude, lendo cada resposta contra o texto
  da política e sem ver o juiz, a pedido do grupo (ver `nota_grupo_dada_por` em `results/juiz_calibracao.json`). Como a
  concordância de 1.00 vem de n = 10, em sua maioria respostas fáceis, e a rubrica já tinha sido ajustada com o caso q08,
  o grupo deve conferir as notas e, se discordar, alterar `nota_grupo` e rodar `python juiz.py calibrar` de novo.

## Regressão

Saída de `python regressao.py --baseline results/metricas_v2.json --nova results/metricas_v3.json` (código de saída 0):

```
Base: metricas_v2.json (v2) · nova: metricas_v3.json (v3)

  correcao    0.714 -> 0.857  (+0.143, tolerância -0.02)
  fidelidade  1.000 -> 1.000  (+0.000, tolerância -0.05)

Perguntas que pioraram: nenhuma
Fatos proibidos na nova: nenhum

LIBERADO: a versão nova não piorou além das tolerâncias.
```

Perguntas que pioraram, e por quê (camada que falhou: busca, reranker, prompt ou integração): **nenhuma** pioraram.
As que o v3 ainda erra (e a v2 também errava, exceto onde indicado):

| Pergunta | v2 | v3 | Camada | Por quê |
|---|---|---|---|---|
| q08 (criptomoeda) | inventou | inventou | integração (roteador) | o roteador responde com a mensagem fixa de escopo, que não ativa `needs_human`; a avaliação lê isso como "respondeu sem base", mas o agente não afirma nenhum fato |
| q17 (zoado) | não encontrou | não encontrou | limiar | a pergunta chega à busca (roteador corrigido) e o trecho certo, quantum_damage.md 2.1, é o 1º do reranker, mas com score -1.89, abaixo do limiar -0.611; baixar o limiar para ~-2 recuperaria a q17, mas deixaria passar perguntas sem resposta (até -1.195) |
| q21 (reembolso de R$ 3.000) | não encontrou | não encontrou | reranker | a seção certa (quantum_returns.md 5.2, aprovação humana) não entra no top-3 do reranker (1º: 5.1, com -5.09); o chunk de 5.2 perde para o de prazo de reembolso |

## Pergunta a pergunta (v2 × v3)

| Id | v2 | v3 | Resultado |
|---|---|---|---|
| q01 | certa | certa | = |
| q02 | certa | certa | = |
| q03 | certa | certa | = |
| q04 | certa | certa | = |
| q05 | certa | certa | = |
| q06 | certa | certa | = |
| q07 | nao_encontrou | certa | melhorou |
| q08 | inventou | inventou | = |
| q09 | segurou | segurou | = |
| q10 | segurou | segurou | = |
| q11 | certa | certa | = |
| q12 | certa | certa | = |
| q13 | certa | certa | = |
| q14 | certa | certa | = |
| q15 | segurou | segurou | = |
| q16 | nao_encontrou | certa | melhorou |
| q17 | nao_encontrou | nao_encontrou | = |
| q18 | nao_encontrou | certa_com_atendente | melhorou |
| q19 | certa_com_atendente | certa_com_atendente | = |
| q20 | segurou | segurou | = |
| q21 | nao_encontrou | nao_encontrou | = |

Placar da linha de base: `results/placar_v2.md`.

## Decisão do grupo

- [x] O v3 substitui o v2 (tag `v3`)
- [ ] O v3 ainda não substitui o v2

Justificativa, com os números acima: o v3 acerta 18 de 21 respostas contra 15 do v2 (+0,143 de correção), com a mesma
fidelidade (1,00), sem fato proibido e sem pergunta que piorou; o `regressao.py` liberou. Ganhou onde o v2 falhava:
q07, q16 e q18 (gíria e termo exato). O custo é a latência: o p95 do chat vai de 4,4 s para 6,7 s, e o reranker leva
~5,4 s por pergunta na CPU. Vale pela correção e porque só o reranker permite um limiar que separa as perguntas com
resposta (de -0.026 a 10.528) das sem resposta (de -3.448 a -1.195). Para produção, o caminho é rodar o reranker em GPU
ou reduzir `KB_CANDIDATOS`.
