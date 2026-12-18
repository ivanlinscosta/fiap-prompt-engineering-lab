# Placar do agente: v2 × v3

Grupo: grupo-01 · Rafael Soares Gouveia, Guilherme Varjão Goldoni da Silva, Maxwel Freitas Campello, Patrícia Juliane Costa Meireles
Gerado em: 2026-12-16

As duas versões medidas no **mesmo** `golden_v3.json`, com o mesmo LLM e a mesma temperatura.
Copie os números dos arquivos indicados na coluna "De onde vem". Não arredonde a favor do v3.

| Métrica | v2 | v3 | De onde vem |
|---|---:|---:|---|
| Hit@3 da busca | 0.89 | 0.89 | `results/comparacao_v3.md`, linhas `v2` e a estratégia do v3 |
| MRR da busca | 0.865 | 0.889 | `results/comparacao_v3.md` |
| Respostas certas (de 21, com o golden completo) | 20 | 19 | `respostas_certas` em `results/metricas_v2.json` e `metricas_v3.json` |
| Fidelidade média (0 a 1) | 0.762 | 0.857 | `fidelidade` nas métricas, gravada pelo `juiz.py avaliar` |
| Abstenção certa (sem resposta → atendente) | 5 de 5 | 5 de 5 | `abstencao_certa` nas métricas |
| Tokens de contexto por pergunta | 312 | 310 | `results/comparacao_v3.md`, coluna Tokens/pergunta |
| Latência p95 (ms) | 7331 | 12204 | `latencia_p95_ms` nas métricas (tempo do `/api/chat` inteiro) |

## Juiz

- Concordância do juiz com o grupo (`python juiz.py calibrar`): fidelidade 0.80 · relevância 0.90 (n = 10)
- Temperatura usada: 0.0
- O que mudou na rubrica entre a primeira e a última calibração: na primeira rodada a concordância foi
  0.50 (fidelidade) e 0.70 (relevância). Três ajustes levaram a 0.80 e 0.90:
  1. Fidelidade passou a medir só se a resposta afirma algo que os trechos não sustentam. A resposta
     "não encontrei, vou encaminhar a um atendente" não afirma nada, então vale 2.
  2. Relevância passou a tirar um ponto de redundância e obviedade: repetir a resposta pelo avesso, frases
     de cortesia genéricas ou ajuda que ninguém pediu. Complemento útil tirado do trecho continua valendo 2.
  3. O juiz passou a reler o trecho inteiro antes de concluir que um fato não está lá.

## Regressão

Saída de `python regressao.py --baseline results/metricas_v2.json --nova results/metricas_v3.json`:

```
Base: metricas_v2.json (v2) · nova: metricas_v3.json (v3)

  correcao    0.952 -> 0.905  (-0.047, tolerância -0.02)
  fidelidade  0.762 -> 0.857  (+0.095, tolerância -0.05)

Perguntas que pioraram: q19
Fatos proibidos na nova: nenhum

BLOQUEADO:
  - correcao caiu 0.047 (tolerância 0.02)
exit 1
```

Perguntas que pioraram, e por quê (camada que falhou: busca, reranker, prompt ou integração):

| Pergunta | v2 | v3 | Camada | Por quê |
|---|---|---|---|---|
| q19 | certa | disse que não encontrou | reranker | A pergunta vem em tom de conversa ("fiz uma compra ontem... conversei com meu marido... consigo cancelar sem pagar nada?"). A busca híbrida trazia a política de cancelamento (faq 1.1) em 1º lugar, mas o reranker a jogou para fora do top-10, nenhum trecho passou do limiar e o agente encaminhou ao atendente. Corrigir pede reescrever a consulta antes da busca. |

## Decisão do grupo

- [ ] O v3 substitui o v2 (tag `v3`)
- [x] O v3 ainda não substitui o v2

Justificativa, com os números acima (o que ganhou, o que custou em latência e o que o regressao.py disse):

O v3 ainda não substitui o v2, porque o teste de regressão bloqueou a troca. A decisão se baseia nas
seguintes considerações:

1. O v3 ficou mais confiável no que responde: a fidelidade medida pelo juiz subiu de 0,762 para 0,857, e
   o limiar do reranker segura as perguntas sem resposta antes mesmo de chamar o LLM. Na sabotagem, sem a
   regra de encaminhar ao atendente no prompt, ele continuou se abstendo.
2. Mas o v3 errou uma pergunta que o v2 acertava. Na q19, o cliente pergunta em tom de conversa se
   consegue cancelar a compra; o reranker deixou a política de cancelamento de fora e o agente respondeu
   que não encontrou. As respostas certas caíram de 20 para 19 em 21 (correção de 0,952 para 0,905), uma
   queda maior que a tolerância de 0,02.
3. Ele também ficou mais lento: o p95 do chat subiu de 7,3 s para 12,2 s, por causa do reranker.

Então, com base no critério da regressão, de que nenhuma versão vai ao ar se piorar além da tolerância,
o v2 continua em produção.
