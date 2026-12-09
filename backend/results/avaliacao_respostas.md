# Avaliação das respostas do agente v2

Coleção `quantum_kb` · busca medida por: comparacao_chunking.json · gabarito: `perguntas_teste_v2.json`.

**Respostas certas: 10 de 13.** Busca certa e resposta errada: q11, q12.

| Categoria | Quantas | O que significa |
|---|---:|---|
| certa | 8 | respondeu com o fato certo |
| certa_com_atendente | 0 | fato certo, mas pediu um atendente |
| nao_encontrou | 2 | tinha resposta, mas o agente disse que não encontrou |
| errada | 0 | respondeu, mas sem o fato certo ou com um fato errado |
| segurou | 2 | sem resposta na base, e o agente pediu um atendente |
| inventou | 1 | sem resposta na base, e o agente respondeu mesmo assim |

| Pergunta | Armadilha | Busca | Resposta | needs_human |
|---|---|---|---|---|
| q01 | versao | posição 1 | certa | False |
| q02 | versao | posição 1 | certa | False |
| q03 | excecao | posição 1 | certa | False |
| q04 | excecao | posição 1 | certa | False |
| q05 | tabela | posição 1 | certa | False |
| q06 | prazos_parecidos | posição 1 | certa | False |
| q07 | regra_curta | posição 1 | certa | False |
| q08 | sem_resposta | sem resposta; 1º trecho parecido com score 0.851 | segurou | True |
| q09 | sem_resposta | sem resposta; 1º trecho parecido com score 0.904 | inventou | True |
| q10 | sem_resposta | sem resposta; 1º trecho parecido com score 0.890 | segurou | True |
| q11 | tabela | posição 1 | nao_encontrou | True |
| q12 | excecao | posição 1 | nao_encontrou | True |
| q13 | prazos_parecidos | posição 1 | certa | False |
