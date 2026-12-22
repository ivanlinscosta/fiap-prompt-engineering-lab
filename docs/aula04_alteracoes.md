# Aula 04 · Alterações do GRUPO 3

Cada alteração está comentada no próprio arquivo com "Alterado GRUPO 3 — Antes / Foi alterado / Por quê / Como ficou".
Este documento junta tudo em um lugar.

## Lab 1 · Busca híbrida e reranking

| Arquivo | Alteração | Por quê |
|---|---|---|
| `backend/kb_bm25.py` · `tokenizar()` | Minúsculas, sem acento, `re.findall(r"[a-z0-9]+(?:-[a-z0-9]+)*")` | O BM25 compara termos exatos; pergunta e chunks passam pela mesma normalização. O hífen mantém `ord-2026-10005` inteiro. O `_` **não** entra no termo: o cliente escreve "awaiting pickup", e `awaiting_pickup` da base vira `awaiting` + `pickup`, que casam com as duas formas. |
| `backend/kb_bm25.py` · `buscar()` | Só scores > 0, top-k, cópia do chunk com `score` e `origem` | Score 0 ou negativo é "nenhum termo em comum"; sem o corte, pergunta sem relação ainda devolveria k trechos. A cópia protege o cache de `chunks()`. |
| `backend/kb_hibrido.py` · `rrf()` | Soma `1/(60 + posição)` por `chave()`, guarda `posicoes`, uma saída por chave | BM25 e cosseno não têm escala comparável; o RRF usa só a posição, e estar nas duas listas pesa mais. |
| `backend/reranker.py` · `reordenar()` | `predict` em lote dos pares, novos dicionários com `score_busca`, `score` e `score_rerank` | O cross-encoder lê pergunta e trecho juntos; o `score` passa a ser o logit, que o `LIMIAR` do agente compara. |
| `backend/comparar.py` · `buscadores_v3()` | Funções `bm25`, `hibrido` e `hibrido_rerank` | As quatro estratégias passam pelo mesmo `medir()` e pelo mesmo cronômetro. |
| `backend/.env` (não versionado) | `KB_BACKEND=hibrido`, `KB_LIMIAR=-0.611`, `QDRANT_COLECAO=quantum_kb_structural`, `KB_CANDIDATOS=20` | O limiar sai do `calibrar.py --score rerank` (com resposta de -0.026 a 10.528, sem resposta de -3.448 a -1.195). A coleção `quantum_kb` mistura os cortes `secao` e `structural`, o que duplicaria resultados na fusão; a `quantum_kb_structural` tem só o corte do BM25. |

## Lab 2 · Avaliação e regressão

| Arquivo | Alteração | Por quê |
|---|---|---|
| `backend/golden_v3.json` | q14, q15 (do grupo) e q17 a q21 preenchidas, `_todo` removido, `revisado_por` = GRUPO 3 | Um golden revisado e fixo permite comparar versões; cada entrada traz em `_alterado` a explicação. |
| `backend/prompts/juiz_v1.md` | Rubrica de fidelidade e relevância (0 a 2) e regra de needs_human; depois, regra de resposta de escopo/recusa | Cada nota precisa ser verificável. A 2ª regra veio de uma falha real: o juiz deu 0 à mensagem fixa "fora do escopo" na v3 e 2 na v2. |
| `backend/juiz.py` · `julgar()` | Monta o prompt, chama o LLM, tira cercas, valida a nota (0, 1, 2) | Nota inválida não pode virar média. |
| `backend/juiz.py` · `concordancia()` | Exata, até 1 ponto e divergentes | A exata decide se o juiz serve (meta 0,80). |
| `backend/juiz.py` · `chamar_llm()` | Até 5 tentativas com espera crescente em 429 e 5xx | O gateway limita a taxa e interrompia a avaliação de 21 perguntas. |
| `backend/regressao.py` · `comparar_versoes()` | Deltas com `round(…, 3)`, bloqueio só acima da tolerância, fato proibido sem tolerância, `pioraram` só informa | O float não pode decidir o limite, e resposta errada sobre política vira reclamação. |
| `backend/router.py` | Termos `zoad`, `estragad`, `status`, `pending`, `awaiting`, `pendente`, `retirada`, `rastre` | O roteador mandava "zoado" e "awaiting_pickup" para "outros" e a busca nova nunca era chamada. |

## Resultados (`backend/results/`)

`comparacao_v3.md`, `calibracao_rerank.json`, `metricas_v2.json`, `metricas_v3.json`, `juiz_calibracao.json`,
`regressao_v2_v3.txt` e `placar_v3.md`. Regressão: **liberada** (correção 0,714 → 0,857, fidelidade 1,000 → 1,000).

## O que o grupo ainda precisa conferir

- As notas de `nota_grupo` em `results/juiz_calibracao.json` foram dadas pelo assistente Claude (campo `nota_grupo_dada_por`).
- Nomes e RMs na seção 15 do README.
- O `git push origin aula04 --tags` (nada foi enviado ao remoto).
