# Placar do agente: v2 (baseline)

Grupo: GRUPO 3 (nomes e RMs na seção 15 do README, ainda em branco)
Gerado em: 2026-12-15 21:28

Linha de base usada pelo `regressao.py` contra o v3. Medido no `golden_v3.json` (21 perguntas), LLM `fiap-standard`,
temperatura 0, mesmo roteador do v3. Fontes: `results/metricas_v2.json` e `results/comparacao_v3.json` (linha `v2`).

| Métrica | v2 | De onde vem |
|---|---:|---|
| Hit@3 da busca | 0.83 | `comparacao_v3.json` |
| MRR da busca | 0.798 | `comparacao_v3.json` |
| Respostas certas (de 21) | 15 | `metricas_v2.json` |
| Correção | 0.714 | `metricas_v2.json` |
| Fidelidade média (0 a 1) | 1.000 | `juiz.py avaliar` |
| Relevância média | 0.738 | `juiz.py avaliar` |
| Abstenção certa | 4 de 5 | `metricas_v2.json` |
| Tokens de contexto por pergunta | 330 | `comparacao_v3.json` |
| Latência p95 (ms) | 4385 | `metricas_v2.json` |

Fatos proibidos: nenhum. Limitação principal: a busca só vetorial erra gíria e termo exato, e a q08 cai no roteador
(mensagem fixa de escopo lida como "inventou").

## Pergunta a pergunta

| Id | Pergunta | Categoria | Certa | Fidelidade |
|---|---|---|---|---|
| q01 | Quantos dias eu tenho para devolver um produto por arrependi | certa | sim | 2 |
| q02 | Comprei um fone intra-auricular, abri a embalagem e me arrep | certa | sim | 2 |
| q03 | Sou cliente platinum. Até quando posso pedir para a Quantum  | certa | sim | 2 |
| q04 | Não registrei meu notebook QuantumTech no site. Quanto tempo | certa | sim | 2 |
| q05 | Qual o prazo de arrependimento para uma compra entregue na C | certa | sim | 2 |
| q06 | Em quantos dias preciso avisar que o produto chegou quebrado | certa | sim | 2 |
| q07 | Vocês vendem celular recondicionado? | nao_encontrou | não | 2 |
| q08 | Vocês aceitam pagamento em criptomoeda? | inventou | não | 2 |
| q09 | Qual o prazo de arrependimento para compras entregues no Jap | segurou | sim | 2 |
| q10 | A garantia cobre roubo do celular? | segurou | sim | 2 |
| q11 | Qual a franquia do plano Quantum Care Plus? | certa | sim | 2 |
| q12 | Comprei um notebook de um seller parceiro no marketplace. Po | certa | sim | 2 |
| q13 | Em quanto tempo preciso acionar o Quantum Care depois que o  | certa | sim | 2 |
| q14 | Qual é a franquia do plano Quantum Care Plus? | certa | sim | 2 |
| q15 | O Quantum Care cobre terremoto que danifique o celular? | segurou | sim | 2 |
| q16 | Vou comprar um celular de um seller parceiro no marketplace. | nao_encontrou | não | 2 |
| q17 | o produto chegou zoado, e ai? | nao_encontrou | não | 2 |
| q18 | meu pedido tá como awaiting_pickup, o que isso quer dizer? | nao_encontrou | não | 2 |
| q19 | oi, tudo bem? comprei um pedido semana passada e ele ainda t | certa_com_atendente | sim | 2 |
| q20 | Posso parcelar o frete da entrega expressa em 12 vezes? | segurou | sim | 2 |
| q21 | Comprei um notebook de R$ 3.000 e quero devolver. O reembols | nao_encontrou | não | 2 |

Comparação com a v3: ver `results/placar_v3.md`.
