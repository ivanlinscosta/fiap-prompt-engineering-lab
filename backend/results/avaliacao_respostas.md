# Avaliação das respostas do agente v2

Coleção `quantum_kb` · busca medida por: comparacao_chunking.json · gabarito: `perguntas_teste_v2.json`.

**Respostas certas: 0 de 15.** Busca certa e resposta errada: q04, q05, q11, q12, q14, q15.

| Categoria | Quantas | O que significa |
|---|---:|---|
| certa | 0 | respondeu com o fato certo |
| certa_com_atendente | 0 | fato certo, mas pediu um atendente |
| nao_encontrou | 2 | tinha resposta, mas o agente disse que não encontrou |
| errada | 10 | respondeu, mas sem o fato certo ou com um fato errado |
| segurou | 0 | sem resposta na base, e o agente pediu um atendente |
| inventou | 3 | sem resposta na base, e o agente respondeu mesmo assim |

| Pergunta | Armadilha | Busca | Resposta | needs_human |
|---|---|---|---|---|
| q01 | versao | posição 5 | errada | False |
| q02 | versao | posição 4 | errada | False |
| q03 | excecao | posição 4 | errada | False |
| q04 | excecao | posição 1 | errada | False |
| q05 | tabela | posição 1 | nao_encontrou | True |
| q06 | prazos_parecidos | posição 4 | errada | False |
| q07 | regra_curta | posição 7 | errada | False |
| q08 | sem_resposta | sem resposta; 1º trecho parecido com score 0.849 | inventou | False |
| q09 | sem_resposta | sem resposta; 1º trecho parecido com score 0.896 | inventou | False |
| q10 | sem_resposta | sem resposta; 1º trecho parecido com score 0.894 | inventou | False |
| q11 | tabela | posição 1 | errada | False |
| q12 | excecao | posição 1 | nao_encontrou | True |
| q13 | prazos_parecidos | fora do top-10 | errada | False |
| q14 | prazos_parecidos | posição 1 | errada | False |
| q15 | prazos_parecidos | posição 1 | errada | False |
