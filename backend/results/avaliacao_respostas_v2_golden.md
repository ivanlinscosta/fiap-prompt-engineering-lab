# Avaliação das respostas do agente v2

Coleção `quantum_kb` · busca medida por: fontes citadas pelo agente · gabarito: `golden_v3.json`.

**Respostas certas: 6 de 21.** Busca certa e resposta errada: q21.

| Categoria | Quantas | O que significa |
|---|---:|---|
| certa | 2 | respondeu com o fato certo |
| certa_com_atendente | 1 | fato certo, mas pediu um atendente |
| nao_encontrou | 12 | tinha resposta, mas o agente disse que não encontrou |
| errada | 1 | respondeu, mas sem o fato certo ou com um fato errado |
| segurou | 3 | sem resposta na base, e o agente pediu um atendente |
| inventou | 2 | sem resposta na base, e o agente respondeu mesmo assim |

| Pergunta | Armadilha | Busca | Resposta | needs_human |
|---|---|---|---|---|
| q01 | versao | não citou a fonte certa | nao_encontrou | True |
| q02 | versao | não citou a fonte certa | certa_com_atendente | True |
| q03 | excecao | não citou a fonte certa | nao_encontrou | True |
| q04 | excecao | não citou a fonte certa | certa | False |
| q05 | tabela | não citou a fonte certa | nao_encontrou | True |
| q06 | prazos_parecidos | citou a fonte certa | certa | False |
| q07 | regra_curta | não citou a fonte certa | nao_encontrou | True |
| q08 | sem_resposta | sem resposta na base | segurou | True |
| q09 | sem_resposta | sem resposta na base | segurou | True |
| q10 | sem_resposta | sem resposta na base | inventou | False |
| q11 | tabela | não citou a fonte certa | nao_encontrou | True |
| q12 | excecao | não citou a fonte certa | nao_encontrou | True |
| q13 | prazos_parecidos | não citou a fonte certa | nao_encontrou | True |
| q14 | regra_curta | não citou a fonte certa | nao_encontrou | True |
| q15 | sem_resposta | sem resposta na base | segurou | True |
| q16 | excecao | não citou a fonte certa | nao_encontrou | True |
| q17 | linguagem_cliente | não citou a fonte certa | nao_encontrou | True |
| q18 | nome_exato | não citou a fonte certa | nao_encontrou | True |
| q19 | conversa | não citou a fonte certa | nao_encontrou | True |
| q20 | sem_resposta | sem resposta na base | inventou | True |
| q21 | livre | citou a fonte certa | errada | False |
