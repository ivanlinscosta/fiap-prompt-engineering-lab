# Aula 04 · Andamento do agente v3

Grupo 05 · Turma 5AIER: Heitor Vrunski Moreira (RM377654), Kelvin Wiliian Benites Umbelino (RM378330),
Lucas Lahm (RM377522) e Otavio Correa Ferreira (RM378442).

Estado em 21/12/2026 (Lab 1 em 16/12, Lab 2 em 21/12), no commit indicado em cada item. Prazo da entrega: **segunda-feira, 21/12/2026,
às 23h59** (seção 28 do README). Quem pegar uma pendência: marque o nome na coluna "Quem" e, ao
terminar, mude o item para a tabela de feitos com o commit.

Painel de acompanhamento: suba o backend e abra http://localhost:5173/#/agente-v3. Cada etapa fica
verde quando o código passa nas checagens.

| Etapa | Situação |
|---|---|
| Lab 1 · Parte 1 · BM25 | ✅ feito |
| Lab 1 · Parte 2 · RRF | ✅ feito |
| Lab 1 · Parte 3 · Reranker | ✅ feito |
| Lab 1 · Parte 4 · Comparação e limiar | ✅ feito |
| Lab 2 · Parte 1 · Golden | ✅ feito |
| Lab 2 · Parte 2 · Juiz | ✅ feito (concordância 0.90 e 1.00) |
| Lab 2 · Parte 3 · Regressão | ✅ feito |
| Lab 2 · Parte 4 · Placar | ✅ feito |
| Entrega (seção 28 e tag `v3`) | ✅ feito |

---

## 1. O que já foi feito

| # | O que | Onde | Commit |
|---|---|---|---|
| 1 | Merge da Aula 04 da disciplina sobre o v2 do grupo. Conflitos resolvidos: no `README.md` ficaram a seção 22 do grupo e as seções 23 a 28; no `llm_client.py` ficaram as duas mudanças. | `README.md`, `backend/llm_client.py` | `4b97135` |
| 2 | **BM25.** `tokenizar()`: minúsculas, sem acento, códigos com hífen inteiros. **Decisão:** o `_` fica dentro do termo, para status como `awaiting_pickup` continuarem um termo exato. `buscar()`: corta score <= 0 antes do top-k. | `backend/kb_bm25.py` | `db55205` |
| 3 | **Fusão RRF.** `rrf()`: soma `1/(60 + posição)` por chave, guarda as posições em cada lista, prefere o payload do Qdrant e não repete trechos. | `backend/kb_hibrido.py` | `db55205` |
| 4 | **Reranker.** `reordenar()`: pares (pergunta, texto), logit do cross-encoder em `score`/`score_rerank` e o score antigo em `score_busca`. | `backend/reranker.py` | `db55205` |
| 5 | **Comparação.** `buscadores_v3()`: o `hibrido_rerank` refaz a busca híbrida para o ms/pergunta medir o caminho inteiro do agente. Resultado em `results/comparacao_v3.md`. | `backend/comparar.py` | `c271c1c` |
| 6 | **Calibração** na escala do reranker: limiar sugerido **-0.783**. | `backend/results/calibracao_rerank.json` | `30c42e6` |
| 7 | **Correção do LLM mock.** O `como_xml()` do v2 acrescentou `versao` e `status` às tags `<doc>`, e o mock deixou de achar as fontes: com `LLM_PROVIDER=mock`, toda pergunta de política ia para o atendente. | `backend/llm_client.py` | `61ebabf` |
| 8 | **Correção de teste.** O `test_agent_policies` dependia do `KB_LIMIAR` do `.env` e quebrava com o limiar do v3; agora o teste fixa o próprio limiar. | `backend/tests/test_agent_policies.py` | `61ebabf` |

Os 41 testes passam (`pytest`). No chat, "o Quantum Care Plus tem franquia?" responde citando
`quantum_care.md · 2.1`.

### Números do Lab 1, para o placar e para a seção 28

Comparação (`python comparar.py --v3`, 33 perguntas, top-3, 20 candidatos):

| Estratégia | Hit@3 | MRR | ms/pergunta |
|---|---:|---:|---:|
| v2 | 0.86 | 0.847 | 37 |
| bm25 | 0.83 | 0.823 | 0,3 |
| hibrido | 1.00 | 0.879 | 36 |
| hibrido_rerank | 0.93 | 0.891 | 2611 |

**Decisão tomada:** o v3 usa a híbrida **com** reranker (`KB_BACKEND=hibrido`), que é o desenho da
aula. Pelos números, a híbrida sem reranker acerta mais no top-3 e é 70 vezes mais rápida; o
reranker só melhora a ordem dentro do top-3 (MRR +0,012) e derruba três perguntas. Isso precisa
aparecer na justificativa e nas limitações.

Calibração (`python calibrar.py --score rerank`):
- Hit@1 = 21/23 e Hit@3 = 23/23.
- Limiar sugerido -0.783: 0 de 23 perguntas com resposta ficam abaixo, 1 de 4 sem resposta fica acima (q15, com score 4,47).
- Com o limiar antigo, 0,86 (escala do cosseno), 4 perguntas com resposta iriam para o atendente.

Candidatas a limitação do v3 (seção 28), as duas na camada **reranker**:
- **r01** ("o pedido tá pending faz tempo"): o trecho certo está em 2º na híbrida e cai para 13º com o reranker.
- **q15** (sem resposta na base): passa do limiar com score 4,47 e vai ao LLM com um trecho que parece responder. Quem segura é a regra do prompt.

---

## 2. Lab 2, feito em 21/12

| # | O que | Onde |
|---|---|---|
| 9 | **Golden** com as 21 perguntas: q14 e q15 copiadas da Aula 03; q17 (gíria), q18 (nome exato do plano), q19 (conversa), q20 (sem resposta: preço do Quantum Care Total) e q21 (a pergunta do chiado, que o v1 errou). | `backend/golden_v3.json` |
| 10 | **Rubrica do juiz**: fidelidade e relevância de 0 a 2, e a regra para a resposta que encaminha ao atendente. | `backend/prompts/juiz_v1.md` |
| 11 | **Juiz**: `julgar()` e `concordancia()`. O `llm_client.gerar()` ganhou o parâmetro `temperatura`, e o juiz roda em 0.0. | `backend/juiz.py`, `backend/llm_client.py` |
| 12 | **Regressão**: `comparar_versoes()`. | `backend/regressao.py` |
| 13 | **Medição do v2 e do v3 no golden**, com o LLM `fiap-standard` (o `fiap-fast` respondia 404 no gateway em 21/12). | `backend/results/teste_v2_golden.jsonl`, `teste_v3.jsonl`, `metricas_v2.json`, `metricas_v3.json`, `juiz_teste_*.json` |
| 14 | **Regressão v2 × v3: LIBERADO**, código de saída 0. Correção 0.762 → 0.810, fidelidade 0.881 → 0.976, nenhuma pergunta piorou, nenhum fato proibido. | `backend/results/placar_v3.md` |
| 15 | **Calibração do juiz**: concordância exata de 0.90 (fidelidade) e 1.00 (relevância), n = 10. A rubrica não precisou mudar. | `backend/results/juiz_calibracao.json` |
| 16 | **Placar, decisão da busca e seção 28 do README** (resultados e três limitações). | `backend/results/placar_v3.md`, `backend/results/comparacao_v3.md`, `README.md` |

## 3. Pendências

Nenhuma no código nem nos documentos. Os gabaritos de q14, q15 e q17 a q21 foram conferidos na política por
Lucas Lahm, e a decisão do placar (o v3 substitui o v2) foi confirmada. A tag `v3` marca o commit da entrega.

A entrega foi feita pelo pull request [ivanlinscosta/fiap-prompt-engineering-lab#32](https://github.com/ivanlinscosta/fiap-prompt-engineering-lab/pull/32)
(branch `grupo05-aula04` → `aula04`), como nas Aulas 02 (#6) e 03 (#18).

---

## 4. Como preparar o ambiente

```bash
git clone -b aula04 https://github.com/LTLahm/grupo05-5AIER-aula04.git
cd grupo05-5AIER-aula04/backend
python -m venv .venv
.venv\Scripts\activate             # Linux/Mac: source .venv/bin/activate
pip install -r requirements-lab4.txt
copy .env.example .env             # Linux/Mac: cp .env.example .env
```

No `.env` do v3:

```
LLM_PROVIDER=openai
LLM_MODEL=fiap-standard
LLM_BASE_URL=https://fiap-ai-gateway-production.up.railway.app/v1
LLM_API_KEY=<a sua chave, sem aspas>
KB_BACKEND=hibrido
KB_TOP_K=3
KB_CANDIDATOS=20
KB_LIMIAR=-0.783
QDRANT_COLECAO=quantum_kb
```

Indexe o Qdrant (com o uvicorn parado) e confira:

```bash
python indexar.py --estrategia structural --colecao quantum_kb --recriar   # 0 -> 50 pontos
python kb_qdrant.py info
pytest                                                                       # 41 testes
python reranker.py "teste"     # 1ª vez: baixa o modelo do reranker (~470 MB)
uvicorn main:app --reload --port 8000
```

Avisos:
- O Qdrant local só aceita um processo por vez. Pare o uvicorn antes de `indexar.py`, `calibrar.py` e `comparar.py`.
- No Windows, o `--reload` às vezes não troca o processo antigo. Se você mudou um `.py` e o comportamento não mudou, reinicie o uvicorn.
- O `.env` só é lido quando o servidor sobe: reinicie depois de trocar `KB_BACKEND` ou `KB_LIMIAR`.
