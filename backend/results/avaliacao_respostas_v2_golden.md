# Avaliação das respostas do agente v2

Coleção `quantum_kb` · busca medida por: comparacao_chunking.json · gabarito: `perguntas_teste_v2.json`.

**Respostas certas: 5 de 21.** Busca certa e resposta errada: q01, q02, q03, q04, q05, q06, q07, q11, q12, q13, q14.

| Categoria | Quantas | O que significa |
|---|---:|---|
| certa | 0 | respondeu com o fato certo |
| certa_com_atendente | 0 | fato certo, mas pediu um atendente |
| nao_encontrou | 16 | tinha resposta, mas o agente disse que não encontrou |
| errada | 0 | respondeu, mas sem o fato certo ou com um fato errado |
| segurou | 5 | sem resposta na base, e o agente pediu um atendente |
| inventou | 0 | sem resposta na base, e o agente respondeu mesmo assim |

| Pergunta | Armadilha | Busca | Resposta | needs_human |
|---|---|---|---|---|
| q01 | versao | posição 1 | nao_encontrou | True |
| q02 | versao | posição 1 | nao_encontrou | True |
| q03 | excecao | posição 1 | nao_encontrou | True |
| q04 | excecao | posição 1 | nao_encontrou | True |
| q05 | tabela | posição 1 | nao_encontrou | True |
| q06 | prazos_parecidos | posição 1 | nao_encontrou | True |
| q07 | regra_curta | posição 1 | nao_encontrou | True |
| q08 | sem_resposta | sem resposta; 1º trecho parecido com score 0.851 | segurou | True |
| q09 | sem_resposta | sem resposta; 1º trecho parecido com score 0.904 | segurou | True |
| q10 | sem_resposta | sem resposta; 1º trecho parecido com score 0.889 | segurou | True |
| q11 | tabela | posição 1 | nao_encontrou | True |
| q12 | excecao | posição 2 | nao_encontrou | True |
| q13 | prazos_parecidos | posição 1 | nao_encontrou | True |
| q14 | do_grupo | posição 1 | nao_encontrou | True |
| q15 | sem_resposta | sem resposta; 1º trecho parecido com score 0.885 | segurou | True |
| q16 | excecao | não citou a fonte certa | nao_encontrou | True |
| q17 | linguagem_cliente | não citou a fonte certa | nao_encontrou | True |
| q18 | nome_exato | não citou a fonte certa | nao_encontrou | True |
| q19 | conversa | não citou a fonte certa | nao_encontrou | True |
| q20 | sem_resposta | sem resposta na base | segurou | True |
| q21 | livre | não citou a fonte certa | nao_encontrou | True |
