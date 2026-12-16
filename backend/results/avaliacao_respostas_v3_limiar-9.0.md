# Avaliação das respostas do agente v2

Coleção `quantum_kb` · busca medida por: comparacao_chunking.json · gabarito: `perguntas_teste_v2.json`.

**Respostas certas: 18 de 21.** Busca certa e resposta errada: q21.

| Categoria | Quantas | O que significa |
|---|---:|---|
| certa | 14 | respondeu com o fato certo |
| certa_com_atendente | 0 | fato certo, mas pediu um atendente |
| nao_encontrou | 1 | tinha resposta, mas o agente disse que não encontrou |
| errada | 1 | respondeu, mas sem o fato certo ou com um fato errado |
| segurou | 4 | sem resposta na base, e o agente pediu um atendente |
| inventou | 1 | sem resposta na base, e o agente respondeu mesmo assim |

**Fontes citadas** (não entram na contagem de respostas certas):

- Com resposta, citou a seção esperada: 15 de 16.
- Sem resposta, `sources` vazio: 4 de 5.
- Perguntas com fonte além da esperada: q01, q04, q10, q12, q16, q19, q21.

| Pergunta | Armadilha | Busca | Resposta | needs_human | Fonte ok | Fontes citadas |
|---|---|---|---|---|---|---|
| q01 | versao | posição 1 | certa | False | sim | quantum_returns.md · 3.1, quantum_returns.md · 3.2 |
| q02 | versao | posição 1 | certa | False | sim | quantum_returns.md · 3.3 |
| q03 | excecao | posição 1 | certa | False | sim | quantum_faq.md · 1.3 |
| q04 | excecao | posição 1 | certa | False | sim | quantum_warranty.md · 1.1, quantum_warranty.md · 1.2 |
| q05 | tabela | posição 1 | certa | False | sim | quantum_returns.md · 6.1 |
| q06 | prazos_parecidos | posição 1 | certa | False | sim | quantum_damage.md · 2.1 |
| q07 | regra_curta | posição 1 | certa | False | sim | quantum_faq.md · 1.7 |
| q08 | sem_resposta | sem resposta; 1º trecho parecido com score 0.373 | segurou | True | sim | — |
| q09 | sem_resposta | sem resposta; 1º trecho parecido com score 0.694 | segurou | True | sim | — |
| q10 | sem_resposta | sem resposta; 1º trecho parecido com score 0.594 | inventou | False | não | quantum_care.md · 2.1 |
| q11 | tabela | posição 1 | certa | False | sim | quantum_care.md · 2.1 |
| q12 | excecao | posição 2 | certa | False | sim | quantum_care.md · 3.1, quantum_care.md · 1.1 |
| q13 | prazos_parecidos | posição 1 | certa | False | sim | quantum_care.md · 3.1 |
| q14 | regra_curta | posição 1 | certa | False | sim | quantum_faq.md · 1.7 |
| q15 | sem_resposta | sem resposta; 1º trecho parecido com score 0.542 | segurou | True | sim | — |
| q16 | excecao | citou a fonte certa | certa | False | sim | quantum_care.md · 3.1, quantum_care.md · 1.1 |
| q17 | linguagem_cliente | citou a fonte certa | certa | False | sim | quantum_faq.md · 1.3 |
| q18 | nome_exato | citou a fonte certa | certa | False | sim | quantum_shipping.md · 2.2 |
| q19 | conversa | não citou a fonte certa | nao_encontrou | True | não | quantum_returns.md · 3.1 |
| q20 | sem_resposta | sem resposta na base | segurou | True | sim | — |
| q21 | livre | citou a fonte certa | errada | False | sim | quantum_returns.md · 3.3, quantum_warranty.md · 2.1 |
