# Avaliação das respostas do agente v3

Coleção `quantum_kb` · busca medida por: fontes citadas pelo agente · gabarito: `golden_v3.json`.

**Respostas certas: 10 de 21.** Busca certa e resposta errada: q13.

| Categoria | Quantas | O que significa |
|---|---:|---|
| certa | 5 | respondeu com o fato certo |
| certa_com_atendente | 0 | fato certo, mas pediu um atendente |
| nao_encontrou | 10 | tinha resposta, mas o agente disse que não encontrou |
| errada | 1 | respondeu, mas sem o fato certo ou com um fato errado |
| segurou | 5 | sem resposta na base, e o agente pediu um atendente |
| inventou | 0 | sem resposta na base, e o agente respondeu mesmo assim |

| Pergunta | Armadilha | Busca | Resposta | needs_human |
|---|---|---|---|---|
| q01 | versao | citou a fonte certa | certa | False |
| q02 | versao | citou a fonte certa | certa | False |
| q03 | excecao | citou a fonte certa | certa | False |
| q04 | excecao | não citou a fonte certa | nao_encontrou | True |
| q05 | tabela | não citou a fonte certa | nao_encontrou | True |
| q06 | prazos_parecidos | citou a fonte certa | certa | False |
| q07 | regra_curta | não citou a fonte certa | nao_encontrou | True |
| q08 | sem_resposta | sem resposta na base | segurou | True |
| q09 | sem_resposta | sem resposta na base | segurou | True |
| q10 | sem_resposta | sem resposta na base | segurou | True |
| q11 | tabela | não citou a fonte certa | nao_encontrou | True |
| q12 | excecao | não citou a fonte certa | nao_encontrou | True |
| q13 | prazos_parecidos | citou a fonte certa | errada | False |
| q14 | regra_curta | não citou a fonte certa | nao_encontrou | True |
| q15 | sem_resposta | sem resposta na base | segurou | True |
| q16 | excecao | não citou a fonte certa | nao_encontrou | True |
| q17 | linguagem_cliente | não citou a fonte certa | nao_encontrou | True |
| q18 | nome_exato | não citou a fonte certa | nao_encontrou | True |
| q19 | conversa | não citou a fonte certa | nao_encontrou | True |
| q20 | sem_resposta | sem resposta na base | segurou | True |
| q21 | livre | citou a fonte certa | certa | False |
