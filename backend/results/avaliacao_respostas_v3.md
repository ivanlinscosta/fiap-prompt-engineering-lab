# Avaliação das respostas do agente v2

Coleção `quantum_kb_structural` · busca medida por: comparacao_chunking.json · gabarito: `perguntas_teste_v2.json`.

**Respostas certas: 18 de 21.** Busca certa e resposta errada: nenhuma.

| Categoria | Quantas | O que significa |
|---|---:|---|
| certa | 12 | respondeu com o fato certo |
| certa_com_atendente | 2 | fato certo, mas pediu um atendente |
| nao_encontrou | 2 | tinha resposta, mas o agente disse que não encontrou |
| errada | 0 | respondeu, mas sem o fato certo ou com um fato errado |
| segurou | 4 | sem resposta na base, e o agente pediu um atendente |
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
| q08 | sem_resposta | sem resposta; 1º trecho parecido com score 0.847 | inventou | False |
| q09 | sem_resposta | sem resposta; 1º trecho parecido com score 0.893 | segurou | True |
| q10 | sem_resposta | sem resposta; 1º trecho parecido com score 0.887 | segurou | True |
| q11 | tabela | posição 1 | certa | False |
| q12 | excecao | posição 1 | certa | False |
| q13 | prazos_parecidos | posição 1 | certa | False |
| q14 | tabela | posição 1 | certa | False |
| q15 | sem_resposta | sem resposta; 1º trecho parecido com score 0.869 | segurou | True |
| q16 | excecao | citou a fonte certa | certa | False |
| q17 | linguagem_cliente | não citou a fonte certa | nao_encontrou | True |
| q18 | nome_exato | citou a fonte certa | certa_com_atendente | True |
| q19 | conversa | citou a fonte certa | certa_com_atendente | True |
| q20 | sem_resposta | sem resposta na base | segurou | True |
| q21 | livre | não citou a fonte certa | nao_encontrou | True |
