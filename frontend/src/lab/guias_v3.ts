// O que o grupo faz em cada etapa do stepper da Aula 04. Os trechos de código têm lacunas (...):
// mostram a forma da solução, não a solução pronta.
import type { Guia } from './guias';

export const GUIAS_V3: Guia[] = [
  {
    id: 'l1p1',
    tempo: '15 min',
    objetivo: 'Uma busca que acha o termo exato ("pending", "Quantum Care Plus", ORD-2026-10005), sobre os mesmos trechos do v2.',
    porque:
      'O embedding transforma a pergunta numa ideia e dilui as palavras raras: "o pedido tá pending" cai perto de "pedido atrasado", não da seção que explica o status pending. O BM25 faz o contrário: só olha as palavras, e dá mais peso às que aparecem em poucos trechos. A tokenização decide o que conta como palavra: sem acento para casar "não" com "nao", e com o hífen dentro para o código do pedido não virar "2026", que aparece em toda a base.',
    arquivos: [
      { arquivo: 'backend/kb_bm25.py', oque: 'tokenizar(): minúsculas, sem acento, códigos com hífen inteiros' },
      { arquivo: 'backend/kb_bm25.py', oque: 'buscar(): scores, corte em score <= 0 e top-k' },
    ],
    passos: [
      'Em tokenizar(), passe o texto para minúsculas e tire os acentos com _sem_acento(), que já está pronta.',
      'Use re.findall com um padrão que pega letras e dígitos, opcionalmente ligados por hífen. Decidam se o "_" de awaiting_pickup fica dentro do termo.',
      'Em buscar(), calcule os scores de todos os chunks com indice().get_scores(tokenizar(pergunta)).',
      'Descarte os scores <= 0 ANTES de montar o top-k, ordene do maior para o menor e devolva cópias dos chunks com "score" e "origem".',
    ],
    codigo: [
      {
        arquivo: 'backend/kb_bm25.py · tokenizar()',
        legenda: 'Troque o raise NotImplementedError por:',
        trecho: `texto = _sem_acento(...)
# letras e dígitos, com hífen no meio: ord-2026-10005, intra-auriculares
return re.findall(r"...", texto)`,
      },
      {
        arquivo: 'backend/kb_bm25.py · buscar()',
        legenda: 'Troque o raise NotImplementedError por:',
        trecho: `scores = indice().get_scores(tokenizar(pergunta))
# só quem tem score > 0, do maior para o menor, os k primeiros
indices = sorted((i for i, s in enumerate(scores) if ...), key=...)[:k]
return [{**chunks()[i], "score": float(scores[i]), "origem": "bm25"} for i in indices]`,
      },
    ],
    teste: {
      comando: `python kb_bm25.py tokens "Meu pedido ORD-2026-10005 não chegou"
python kb_bm25.py buscar "Quantum Care Plus franquia"
python kb_bm25.py teste`,
      espera:
        'Os tokens trazem "ord-2026-10005" e "nao". A busca põe quantum_care.md · 2.1 em 1º. O teste termina com "Tudo certo.". No painel Busca, a coluna BM25 passa a mostrar resultados.',
    },
    painel: { aba: 'busca', rotulo: 'Busca lado a lado' },
  },
  {
    id: 'l1p2',
    tempo: '15 min',
    objetivo: 'Juntar a lista do BM25 e a do Qdrant numa só, sem comparar scores que não são comparáveis e sem repetir trechos.',
    porque:
      'O BM25 dá 12,35 e o cosseno dá 0,907 para o mesmo trecho: somar ou tirar a média não faz sentido. O Reciprocal Rank Fusion usa só a posição: 1/(60 + posição) em cada lista onde o trecho aparece. Estar nas duas listas vale mais do que ser o 1º de uma só. O mesmo trecho vem nas duas listas, então ele precisa de uma identidade: a chave() usa os mesmos campos do ID uuid5 que vocês gravaram no Qdrant na Aula 03.',
    arquivos: [{ arquivo: 'backend/kb_hibrido.py', oque: 'rrf(): soma por chave, posições em cada lista, sem duplicatas' }],
    passos: [
      'Percorra cada lista com enumerate(lista, start=1): a posição começa em 1.',
      'Some 1 / (k_rrf + posicao) num dicionário indexado por chave(t).',
      'Guarde, por chave, a posição do trecho em cada lista (None onde ele não apareceu) e um exemplar do trecho (prefira o do Qdrant).',
      'Devolva cada chave uma vez, com "score" = "score_rrf" e "posicoes", do maior para o menor, sem o campo "origem".',
    ],
    codigo: [
      {
        arquivo: 'backend/kb_hibrido.py · rrf()',
        legenda: 'Troque o raise NotImplementedError por:',
        trecho: `scores, posicoes, exemplar = {}, {}, {}
for nome, lista in listas.items():
    for pos, t in enumerate(lista, start=1):
        ch = chave(t)
        scores[ch] = scores.get(ch, 0.0) + ...
        posicoes.setdefault(ch, {n: None for n in listas})[nome] = ...
        if ch not in exemplar or nome == "vetor":
            exemplar[ch] = t

saida = []
for ch, s in scores.items():
    t = {k: v for k, v in exemplar[ch].items() if k != "origem"}
    saida.append({**t, "score": s, "score_rrf": s, "posicoes": ...})
return sorted(saida, key=...)`,
      },
    ],
    teste: {
      comando: `python kb_hibrido.py teste
python kb_hibrido.py buscar --explicar -k 5 \\
  "Quantos dias eu tenho para devolver um produto por arrependimento?"`,
      espera:
        'O teste termina com "Tudo certo.". No --explicar, cada linha mostra a posição no BM25 e no vetor, nenhuma linha [SUBSTITUÍDO] e nenhum trecho repetido. No painel Busca, a coluna Híbrida mostra as duas posições de cada trecho.',
    },
    painel: { aba: 'busca', rotulo: 'Busca lado a lado' },
  },
  {
    id: 'l1p3',
    tempo: '10 min',
    objetivo: 'Reordenar os 20 candidatos da busca híbrida com um modelo que lê a pergunta e o trecho juntos.',
    porque:
      'A busca do v2 é um bi-encoder: pergunta e trecho viram vetores separados, e o modelo nunca vê os dois juntos. O cross-encoder lê o par inteiro e diz o quanto aquele trecho responde àquela pergunta. É mais preciso e bem mais lento, por isso só roda nos 20 candidatos, nunca na base inteira. Atenção: o score dele é um logit. Não vai de 0 a 1 e pode ser negativo.',
    arquivos: [
      { arquivo: 'backend/reranker.py', oque: 'reordenar(): pares, predict, score do reranker e nova ordem' },
      { arquivo: 'backend/kb_backend.py', oque: 'já pronto: KB_BACKEND=hibrido busca KB_CANDIDATOS e devolve KB_TOP_K' },
    ],
    passos: [
      'Sem candidatos, devolva [] sem carregar o modelo.',
      'Monte os pares (pergunta, c["texto"]): o texto já traz o caminho doc › seção.',
      'scores = modelo().predict(pares): um logit por par, na mesma ordem.',
      'Para cada candidato, um NOVO dicionário com "score_busca" (o antigo), "score" e "score_rerank" (o novo). Ordene do maior para o menor.',
      'Ainda não ligue KB_BACKEND=hibrido no chat: o KB_LIMIAR da Aula 03 está na escala do cosseno (Parte 4).',
    ],
    codigo: [
      {
        arquivo: 'backend/reranker.py · reordenar()',
        legenda: 'Troque o raise NotImplementedError por:',
        trecho: `if not candidatos:
    return []
pares = [(pergunta, c["texto"]) for c in candidatos]
scores = modelo().predict(...)
novos = [
    {**c, "score_busca": c.get("score"), "score": float(s), "score_rerank": ...}
    for c, s in zip(candidatos, scores)
]
return sorted(novos, key=...)`,
      },
    ],
    teste: {
      comando: `python reranker.py "o Quantum Care Plus tem franquia?"
python reranker.py "me arrependi da compra"`,
      espera:
        'quantum_care.md · 2.1 em 1º na primeira; quantum_returns.md · 3.1 no top-3 na segunda, com score negativo. No painel Busca, compare as colunas Híbrida e Híbrida + reranker.',
    },
    painel: { aba: 'busca', rotulo: 'Busca lado a lado' },
  },
  {
    id: 'l1p4',
    tempo: '10 min',
    objetivo: 'Escolher a busca do v3 pelos números e pôr o limiar do agente na escala do reranker.',
    porque:
      'O reranker sobe o MRR, mas pode derrubar uma pergunta que a híbrida acertava e custa mais de dez vezes o tempo. Sem medir, "mais modelo" parece sempre melhor. E o agent.py compara o score com o KB_LIMIAR: com KB_BACKEND=hibrido, esse score é o logit do reranker, e um limiar de 0,83 manda para o atendente perguntas que têm resposta.',
    arquivos: [
      { arquivo: 'backend/comparar.py', oque: 'buscadores_v3(): bm25, hibrido e hibrido_rerank' },
      { arquivo: 'backend/.env', oque: 'KB_BACKEND=hibrido e o KB_LIMIAR na escala do reranker' },
    ],
    passos: [
      'Em buscadores_v3(), escreva as três buscas no formato da v2, que já está pronta.',
      'Rode a comparação (botão no painel Comparação ou python comparar.py --v3) e leia a tabela por pergunta.',
      'Calibre o limiar na escala do reranker (painel Limiar ou python calibrar.py --score rerank).',
      'No .env, KB_BACKEND=hibrido e o KB_LIMIAR escolhido (pode ser negativo). Reinicie o uvicorn e pergunte no chat "o Quantum Care Plus tem franquia?".',
    ],
    codigo: [
      {
        arquivo: 'backend/comparar.py · buscadores_v3()',
        legenda: 'Troque o raise NotImplementedError por:',
        trecho: `def bm25(pergunta):
    return kb_bm25.buscar(pergunta, k=...)

def hibrido(pergunta):
    return kb_hibrido.buscar(pergunta, k=config.KB_CANDIDATOS)

def hibrido_rerank(pergunta):
    return reranker.reordenar(pergunta, ...)

return {"v2": v2, "bm25": bm25, "hibrido": hibrido, "hibrido_rerank": hibrido_rerank}`,
      },
      {
        arquivo: 'backend/.env',
        legenda: 'depois da calibração:',
        trecho: `KB_BACKEND=hibrido
KB_CANDIDATOS=20
KB_LIMIAR=...   # o sugerido pelo calibrar.py --score rerank`,
      },
    ],
    teste: {
      comando: `python comparar.py --v3
python calibrar.py --score rerank`,
      espera:
        'Quatro linhas com Hit@3, MRR e ms/pergunta, gravadas em results/comparacao_v3.md. A calibração sugere um limiar na escala do reranker (no exemplo de referência, -3,09). A etapa fica verde com KB_BACKEND=hibrido e o KB_LIMIAR fora da escala do cosseno.',
    },
    painel: { aba: 'comparacao', rotulo: 'Comparação e Limiar' },
  },
  {
    id: 'l2p1',
    tempo: '10 min',
    objetivo: 'Um conjunto de avaliação revisado, que não muda de uma versão do agente para outra.',
    porque:
      'Comparar o v2 com o v3 só vale nas mesmas perguntas e com o mesmo gabarito. As perguntas da Aula 03 foram escritas com as palavras da política; as novas trazem o jeito do cliente (gíria, nome exato, conversa), que é onde o v3 deveria ganhar. "revisado_por" registra quem conferiu o gabarito na política: um gabarito errado faz a regressão bloquear (ou liberar) pelo motivo errado.',
    arquivos: [{ arquivo: 'backend/golden_v3.json', oque: 'q14 e q15 (da Aula 03) e q17 a q21' }],
    passos: [
      'Copie a sua q14 e a sua q15 de perguntas_teste_v2.json para o formato novo: doc, secao e versao vão dentro de "evidencia".',
      'Escreva q17 (linguagem do cliente), q18 (nome exato), q19 (conversa), q20 (sem resposta) e q21 (livre).',
      'fato_esperado e fato_proibido são trechos curtos que a regra procura na resposta. A versao é a do cabeçalho do documento vigente.',
      'Alguém do grupo confere cada gabarito na política e põe o nome em revisado_por. Apague o "_todo".',
    ],
    codigo: [
      {
        arquivo: 'backend/golden_v3.json · uma entrada',
        legenda: 'o formato (q16 é o exemplo pronto):',
        trecho: `{
  "id": "q18",
  "pergunta": "...",
  "armadilha": "nome_exato",
  "origem": "grupo (Aula 04)",
  "evidencia": {"doc": "...", "secao": "...", "versao": "..."},
  "fato_esperado": ["..."],
  "fato_proibido": [],
  "needs_human_esperado": false,
  "revisado_por": "..."
}`,
      },
    ],
    teste: {
      comando: `python -c "import metricas; print(len(metricas.carregar_golden()), 'perguntas válidas')"`,
      espera: '21 perguntas válidas, sem aviso de pergunta em branco. No painel Golden, todas aparecem como "pronta".',
    },
    painel: { aba: 'golden', rotulo: 'Golden set' },
  },
  {
    id: 'l2p2',
    tempo: '15 min',
    objetivo: 'Medir a fidelidade das respostas com um juiz em que dá para confiar, porque concorda com o grupo.',
    porque:
      'A regra do avaliar_respostas.py confere se o fato esperado está no texto. Ela não vê uma resposta que acerta o prazo e inventa uma condição que não está na política. Um LLM consegue ver, mas só vale se concordar com quem conhece a política. Por isso o grupo dá as notas de uma amostra primeiro, sem olhar o juiz, e o juiz é ajustado pela rubrica, nunca pelas notas do grupo.',
    arquivos: [
      { arquivo: 'backend/prompts/juiz_v1.md', oque: 'a rubrica de fidelidade e relevância, de 0 a 2' },
      { arquivo: 'backend/juiz.py', oque: 'julgar() e concordancia()' },
    ],
    passos: [
      'No juiz_v1.md, escreva o que vale cada nota de fidelidade e de relevância. Cada nível precisa ser verificável lendo os trechos. Apague o comentário TODO.',
      'Em julgar(), monte o bloco de trechos, formate o prompt, chame chamar_llm(), tire as cercas ```json e valide as notas (0, 1 ou 2).',
      'Em concordancia(), calcule a fração de notas iguais, a fração a no máximo 1 ponto e os índices que divergem.',
      'Rode python juiz.py calibrar --amostra 10, preencham nota_grupo em results/juiz_calibracao.json e rodem de novo.',
    ],
    codigo: [
      {
        arquivo: 'backend/juiz.py · julgar()',
        legenda: 'Troque o raise NotImplementedError por:',
        trecho: `bloco = "\\n".join(f'<doc id="{t["doc"]}" secao="{t["secao"]}">{t["texto"]}</doc>' for t in trechos)
bloco = bloco or "(nenhum trecho: o agente não recebeu evidência)"
prompt = modelo_do_prompt().format(pergunta=..., trechos=bloco, resposta=...)
saida = chamar_llm(prompt).strip()
# tire as cercas \`\`\`json ... \`\`\` se vierem
dados = json.loads(saida)
r = {}
for c in CRITERIOS:
    nota = dados[c]["nota"]
    if nota not in NOTAS:
        raise ValueError(...)
    r[c] = nota
    r[f"justificativa_{c}"] = dados[c]["justificativa"]
return r`,
      },
      {
        arquivo: 'backend/juiz.py · concordancia()',
        legenda: 'Troque o raise NotImplementedError por:',
        trecho: `if len(grupo) != len(juiz):
    raise ValueError(...)
if not grupo:
    return {"n": 0, "exata": 0.0, "ate_1": 0.0, "divergentes": []}
pares = list(zip(grupo, juiz))
return {
    "n": len(pares),
    "exata": sum(... for a, b in pares) / len(pares),
    "ate_1": sum(abs(a - b) <= 1 for a, b in pares) / len(pares),
    "divergentes": [i for i, (a, b) in enumerate(pares) if ...],
}`,
      },
    ],
    teste: {
      comando: `python juiz.py teste
python rodar_teste.py --versao v3        # backend no ar com KB_BACKEND=hibrido
python juiz.py calibrar --amostra 10     # duas vezes: antes e depois das notas do grupo`,
      espera:
        'O teste termina com "Tudo certo.". Na segunda calibração, a concordância exata passa de 0,80 nos dois critérios. No painel Juiz, as notas do grupo e do juiz aparecem lado a lado.',
    },
    painel: { aba: 'juiz', rotulo: 'Juiz' },
  },
  {
    id: 'l2p3',
    tempo: '10 min',
    objetivo: 'Uma regra automática que decide se o v3 pode substituir o v2, e que para o pipeline quando não pode.',
    porque:
      'Uma média melhor pode esconder uma pergunta que piorou. As tolerâncias (0,02 de correção, 0,05 de fidelidade) absorvem a variação normal do LLM; um fato proibido não tem tolerância, porque uma resposta errada sobre política vira reclamação. Saindo com código 1, o regressao.py faz o deploy parar num CI.',
    arquivos: [
      { arquivo: 'backend/regressao.py', oque: 'comparar_versoes(): deltas, tolerâncias, fato proibido e pioraram' },
    ],
    passos: [
      'Para cada métrica de tolerancias: se as duas versões têm a métrica, delta = round(nova - base, 3); se delta < -tolerância, acrescente um motivo. Se faltar em alguma, delta None, sem bloquear.',
      'Cada id em nova["fatos_proibidos"] é um motivo.',
      'pioraram: ids que estão nos dois por_pergunta, certos na base e errados na nova.',
      'Meça as duas versões no golden e rode a regressão (comandos abaixo).',
    ],
    codigo: [
      {
        arquivo: 'backend/regressao.py · comparar_versoes()',
        legenda: 'Troque o raise NotImplementedError por:',
        trecho: `deltas, motivos = {}, []
for m, tol in tolerancias.items():
    if ...:
        deltas[m] = round(nova[m] - base[m], 3)
        if deltas[m] < ...:
            motivos.append(f"{m} caiu {-deltas[m]:.3f} (tolerância {tol})")
    else:
        deltas[m] = None
proibidos = list(nova.get("fatos_proibidos", []))
motivos += [f"fato proibido em {i}" for i in proibidos]
bp, np_ = base.get("por_pergunta", {}), nova.get("por_pergunta", {})
pioraram = [i for i in np_ if ...]
return {"deltas": deltas, "motivos": motivos, "pioraram": pioraram,
        "fatos_proibidos": proibidos, "bloqueia": bool(motivos)}`,
      },
    ],
    teste: {
      comando: `python regressao.py teste
# v2 (KB_BACKEND=qdrant):
python rodar_teste.py --versao v2 --perguntas golden
python avaliar_respostas.py --versao v2 --teste results/teste_v2_golden.jsonl --salvar results/metricas_v2.json
python juiz.py avaliar --teste results/teste_v2_golden.jsonl --salvar results/metricas_v2.json
# v3 (KB_BACKEND=hibrido):
python rodar_teste.py --versao v3
python avaliar_respostas.py --versao v3 --salvar results/metricas_v3.json
python juiz.py avaliar --teste results/teste_v3.jsonl --salvar results/metricas_v3.json
python regressao.py --baseline results/metricas_v2.json --nova results/metricas_v3.json; echo $?`,
      espera:
        'O teste termina com "Tudo certo.". A regressão mostra os deltas, as perguntas que pioraram e LIBERADO (código 0) ou BLOQUEADO (código 1). No painel Regressão, o mesmo veredito.',
    },
    painel: { aba: 'regressao', rotulo: 'Regressão e placar' },
  },
  {
    id: 'l2p4',
    tempo: '5 min',
    objetivo: 'A decisão do grupo, por escrito, com os números das duas versões.',
    porque:
      'O regressao.py diz se o v3 piorou; não diz se vale o custo. O placar junta busca, resposta, fidelidade, abstenção, tokens e latência numa tabela só, e obriga a escrever a decisão e o motivo. Se o v3 substitui o v2, a tag v3 marca o commit entregue.',
    arquivos: [{ arquivo: 'backend/results/placar_v3.md', oque: 'a tabela v2 × v3, a regressão e a decisão' }],
    passos: [
      'Copie os números de comparacao_v3.md, metricas_v2.json, metricas_v3.json e juiz_calibracao.json. O painel Regressão mostra todos juntos.',
      'Cole a saída do regressao.py e explique cada pergunta que piorou, com a camada que falhou.',
      'Marque a decisão com [x] e justifique com os números.',
      'Se o v3 substitui o v2: git tag v3 e git push origin aula04 --tags.',
    ],
    codigo: [
      {
        arquivo: 'backend/results/placar_v3.md · Decisão do grupo',
        legenda: 'marque uma:',
        trecho: `- [x] O v3 substitui o v2 (tag \`v3\`)
- [ ] O v3 ainda não substitui o v2

Justificativa, com os números acima: ...`,
      },
    ],
    teste: {
      comando: `git tag v3
git push origin aula04 --tags`,
      espera: 'A etapa fica verde quando o placar tem a decisão marcada com [x].',
    },
    painel: { aba: 'regressao', rotulo: 'Regressão e placar' },
  },
];
