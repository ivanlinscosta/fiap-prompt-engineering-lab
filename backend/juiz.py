"""Juiz de respostas com LLM (LLM-as-a-judge) do agente v3 (Aula 04 · Lab 2 · Parte 2).

O avaliar_respostas.py da Aula 03 confere a resposta por regras: o fato esperado está no texto? algum
fato proibido apareceu? Ele não vê uma resposta que acerta o prazo e inventa uma condição que não está
na política. O juiz lê a pergunta, os trechos que o agente recebeu e a resposta, e dá duas notas de 0 a 2:

    fidelidade   a resposta só afirma o que os trechos sustentam?
    relevancia   a resposta responde à pergunta que o cliente fez?

Um juiz só vale alguma coisa se concordar com quem conhece a política. Por isso ele é CALIBRADO antes de
ser usado: o grupo dá as notas de uma amostra, o juiz dá as dele, e a concordância diz se dá para confiar.

    julgar(pergunta, trechos, resposta)  -> notas e justificativas do juiz (TODO)
    concordancia(grupo, juiz)            -> quanto as notas do juiz batem com as do grupo (TODO)

CLI:
    python juiz.py calibrar --amostra 10      # 1ª vez: cria results/juiz_calibracao.json para o grupo dar as notas
    python juiz.py calibrar --amostra 10      # 2ª vez, com as notas: o juiz julga e mostra a concordância
    python juiz.py avaliar --teste results/teste_v3.jsonl --salvar results/metricas_v3.json

O juiz usa o LLM do grupo (llm_client.gerar), com LLM_PROVIDER real: o provedor mock não julga.
"""

import argparse
import inspect
import json
import random
import statistics
import sys
from functools import lru_cache
from pathlib import Path

import config
import metricas

PROMPT = metricas.BASE_DIR / "prompts" / "juiz_v1.md"
RESULTADOS = metricas.BASE_DIR / "results"
CALIBRACAO = RESULTADOS / "juiz_calibracao.json"

CRITERIOS = ("fidelidade", "relevancia")
NOTAS = (0, 1, 2)

# Temperatura do juiz: entre 0 e 0,2. A mesma resposta precisa receber a mesma nota em toda execução;
# com temperatura alta, a nota varia e a regressão bloqueia (ou libera) por sorte.
TEMPERATURA = 0.0

CONCORDANCIA_MINIMA = 0.8  # abaixo disso, ajuste a rubrica antes de usar o juiz na regressão


def modelo_do_prompt() -> str:
    """O prompt do juiz. Lança NotImplementedError enquanto o comentário TODO estiver no arquivo."""
    texto = PROMPT.read_text(encoding="utf-8")
    if "TODO [Aula 04" in texto:
        raise NotImplementedError("Aula 04 · Lab 2 · Parte 2: escreva a rubrica em prompts/juiz_v1.md e apague o comentário TODO")
    return texto


def chamar_llm(prompt: str) -> str:
    """Chama o llm_client.gerar() do grupo com a TEMPERATURA do juiz, se o gerar() aceitar o parâmetro.

    O gerar(prompt) da Aula 02 não recebe temperatura: ele usa a do cliente da Aula 01. Se o seu gerar()
    ganhar um parâmetro temperatura (ou temperature), o juiz passa TEMPERATURA; se não, confira que o
    seu llm_client usa entre 0 e 0,2.
    """
    import llm_client

    if config.LLM_PROVIDER == "mock":
        raise RuntimeError("O juiz precisa de um LLM real: o provedor mock não julga. Configure LLM_PROVIDER no .env.")
    # Alterado GRUPO 3 — Antes: uma única chamada ao llm_client.gerar(); qualquer erro do gateway derrubava a avaliação.
    # Foi alterado: a chamada passou a ser repetida, com espera crescente, quando o gateway responde 429
    #   (limite de requisições) ou 5xx.
    # Por quê: o juiz.py avaliar faz uma chamada por pergunta em sequência (21 de uma vez) e o gateway da FIAP limita
    #   a taxa; sem nova tentativa, o 429 interrompia a avaliação no meio e a regressão ficava sem a fidelidade.
    # Como ficou: até 5 tentativas, esperando 5, 10, 20 e 40 s; outros erros (chave inválida, JSON) sobem na hora,
    #   porque repetir não resolveria.
    import time

    import httpx

    parametros = inspect.signature(llm_client.gerar).parameters
    extra = next(({nome: TEMPERATURA} for nome in ("temperatura", "temperature") if nome in parametros), {})
    for tentativa in range(5):
        try:
            return llm_client.gerar(prompt, **extra)
        except httpx.HTTPStatusError as erro:
            if erro.response.status_code not in (429, 500, 502, 503, 504) or tentativa == 4:
                raise
            time.sleep(5 * 2**tentativa)


def julgar(pergunta: str, trechos: list[dict], resposta: str) -> dict:
    """Julga UMA resposta. trechos são os que o agente recebeu: dicionários com "doc", "secao" e "texto".

    Devolve:
        {"fidelidade": 2, "relevancia": 1,
         "justificativa_fidelidade": "...", "justificativa_relevancia": "..."}

    Lança ValueError se o LLM não devolver um JSON no formato da seção # FORMATO do prompt, ou se
    alguma nota não for 0, 1 ou 2: uma nota inválida não pode virar média.
    """
    # TODO [Aula 04 · Lab 2 · Parte 2] Julgue a resposta:
    #   1. monte o bloco de trechos, um por linha, ex.: '<doc id="quantum_care.md" secao="2.1">texto</doc>'
    #      (sem trechos, use "(nenhum trecho: o agente não recebeu evidência)");
    #   2. prompt = modelo_do_prompt().format(pergunta=..., trechos=..., resposta=...);
    #   3. saida = chamar_llm(prompt). Se vier cercada por ```json ... ```, tire as cercas antes do json.loads;
    #   4. para cada critério de CRITERIOS, leia dados[criterio]["nota"] e dados[criterio]["justificativa"];
    #      confira que a nota está em NOTAS (senão, ValueError) e devolva o dicionário do exemplo acima.
    # Teste: python juiz.py calibrar --amostra 10 (com as notas do grupo preenchidas).
    # Alterado GRUPO 3 — Antes: a função levantava NotImplementedError (TODO da Aula 04 · Lab 2 · Parte 2).
    # Foi alterado: implementado o juiz: monta o prompt, chama o LLM, limpa as cercas de código,
    #   faz o json.loads e valida as notas.
    # Por quê: a regra do avaliar_respostas.py só procura fatos no texto; o juiz lê pergunta, trechos e
    #   resposta e vê o que a regra não vê (a resposta acerta o prazo mas inventa uma condição).
    # Como ficou:
    #   - sem trechos usa o texto "(nenhum trecho...)", para o juiz avaliar se a abstenção foi correta;
    #   - o prompt sai de modelo_do_prompt().format(...), cujas chaves { } do JSON estão dobradas;
    #   - o LLM às vezes cerca o JSON com ```json: as cercas são tiradas antes do json.loads;
    #   - uma nota fora de NOTAS (0, 1, 2) ou um JSON fora do formato lança ValueError: uma nota inválida
    #     não pode virar média, senão a regressão decide em cima de lixo.
    if trechos:
        bloco = "\n".join(f'<doc id="{t["doc"]}" secao="{t["secao"]}">{t["texto"]}</doc>' for t in trechos)
    else:
        bloco = "(nenhum trecho: o agente não recebeu evidência)"
    prompt = modelo_do_prompt().format(pergunta=pergunta, trechos=bloco, resposta=resposta)
    saida = chamar_llm(prompt).strip()
    if saida.startswith("```"):
        linhas = saida.splitlines()[1:]
        if linhas and linhas[-1].strip().startswith("```"):
            linhas = linhas[:-1]
        saida = "\n".join(linhas).strip()
    try:
        dados = json.loads(saida)
        resultado: dict = {}
        for criterio in CRITERIOS:
            nota = dados[criterio]["nota"]
            if isinstance(nota, bool) or nota not in NOTAS:
                raise ValueError(f"nota inválida em {criterio}: {nota!r} (use 0, 1 ou 2)")
            resultado[criterio] = int(nota)
            resultado[f"justificativa_{criterio}"] = str(dados[criterio]["justificativa"])
    except (json.JSONDecodeError, KeyError, TypeError) as erro:
        raise ValueError(f"O juiz não respondeu no formato do prompt ({erro}): {saida[:200]!r}") from erro
    return resultado


def concordancia(grupo: list[int], juiz: list[int]) -> dict:
    """Quanto as notas do juiz batem com as do grupo, na mesma ordem.

        concordancia([2, 1, 0, 2], [2, 2, 0, 2]) -> {"n": 4, "exata": 0.75, "ate_1": 1.0, "divergentes": [1]}

    - exata: fração das respostas em que as notas são iguais (é a que decide se o juiz serve);
    - ate_1: fração em que a diferença é no máximo 1 ponto;
    - divergentes: os índices (0, 1, 2...) em que as notas são diferentes, para o grupo ler e ajustar a rubrica.
    Listas de tamanhos diferentes lançam ValueError.
    """
    # TODO [Aula 04 · Lab 2 · Parte 2] Calcule as três medidas acima.
    #   Listas vazias: {"n": 0, "exata": 0.0, "ate_1": 0.0, "divergentes": []}.
    # Teste: python juiz.py teste
    # Alterado GRUPO 3 — Antes: a função levantava NotImplementedError (TODO da Aula 04 · Lab 2 · Parte 2).
    # Foi alterado: implementadas as três medidas de concordância entre as notas do grupo e as do juiz.
    # Por quê: um juiz só serve se concordar com quem conhece a política; a concordância EXATA decide se
    #   ele pode ser usado (meta 0,80) e a "até 1 ponto" mostra se os erros são pequenos ou grosseiros.
    # Como ficou: listas de tamanhos diferentes lançam ValueError (não dá para comparar), listas vazias
    #   devolvem zeros e "divergentes" lista os índices em que as notas diferem, para o grupo ler a
    #   justificativa do juiz e ajustar a rubrica (as notas do grupo nunca mudam para agradar o juiz).
    if len(grupo) != len(juiz):
        raise ValueError(f"As listas têm tamanhos diferentes: grupo {len(grupo)}, juiz {len(juiz)}")
    n = len(grupo)
    if n == 0:
        return {"n": 0, "exata": 0.0, "ate_1": 0.0, "divergentes": []}
    divergentes = [i for i, (g, j) in enumerate(zip(grupo, juiz)) if g != j]
    ate_1 = sum(abs(g - j) <= 1 for g, j in zip(grupo, juiz))
    return {"n": n, "exata": (n - len(divergentes)) / n, "ate_1": ate_1 / n, "divergentes": divergentes}


# ---------------------------------------------------------------- os trechos que o agente recebeu


@lru_cache(maxsize=1)
def _secoes() -> dict[tuple[str, str], str]:
    import chunkers

    return {(s["doc"], s["secao"]): f'{s["caminho"]}\n{s["texto"]}' for s in chunkers.secoes() if s["status"] == "vigente"}


def trechos_da_resposta(registro: dict) -> list[dict]:
    """Os trechos das fontes que o agente citou (doc e seção, versão vigente), com o texto da seção.

    O teste_*.jsonl guarda as fontes, não os trechos: o texto vem da base. Sem fontes (needs_human), a lista
    é vazia, e o juiz avalia se a resposta se absteve como devia.
    """
    secoes = _secoes()
    return [{"doc": f["doc"], "secao": f["secao"], "texto": secoes.get((f["doc"], f["secao"]), "")}
            for f in registro.get("sources", [])]


def _ler_teste(caminho: Path) -> list[dict]:
    if not caminho.exists():
        raise FileNotFoundError(f"{caminho.name} não existe. Rode antes: python rodar_teste.py --versao v3")
    return [json.loads(linha) for linha in caminho.read_text(encoding="utf-8").splitlines() if linha.strip()]


# ---------------------------------------------------------------- calibração (Lab 2 · Parte 2)


def calibrar(amostra: int, teste: Path, semente: int = 4) -> int:
    """1ª execução: sorteia a amostra e grava o arquivo para o grupo dar as notas.
    2ª execução (notas preenchidas): o juiz julga a mesma amostra e mostra a concordância."""
    if not CALIBRACAO.exists():
        registros = [r for r in _ler_teste(teste) if r.get("answer")]
        escolhidos = random.Random(semente).sample(registros, min(amostra, len(registros)))
        itens = [{"id": r.get("id", f"#{i}"), "pergunta": r["pergunta"], "resposta": r["answer"],
                  "trechos": trechos_da_resposta(r),
                  "nota_grupo": {c: None for c in CRITERIOS}} for i, r in enumerate(escolhidos, start=1)]
        RESULTADOS.mkdir(parents=True, exist_ok=True)
        CALIBRACAO.write_text(json.dumps({"teste": teste.name, "itens": itens}, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"Amostra de {len(itens)} respostas de {teste.name} gravada em {CALIBRACAO}.")
        print("Leiam cada resposta com os trechos, discutam e preencham nota_grupo (0, 1 ou 2) de cada critério,")
        print("SEM rodar o juiz antes. Depois rode de novo: python juiz.py calibrar")
        return 0

    dados = json.loads(CALIBRACAO.read_text(encoding="utf-8"))
    itens = dados["itens"]
    faltando = [x["id"] for x in itens if any(x["nota_grupo"].get(c) not in NOTAS for c in CRITERIOS)]
    if faltando:
        print(f"Faltam as notas do grupo em {CALIBRACAO.name}: {', '.join(faltando)}. Use 0, 1 ou 2.")
        return 1
    for x in itens:
        x["nota_juiz"] = julgar(x["pergunta"], x["trechos"], x["resposta"])
    resultado = {c: concordancia([x["nota_grupo"][c] for x in itens], [x["nota_juiz"][c] for x in itens]) for c in CRITERIOS}
    dados["concordancia"] = resultado
    dados["temperatura"] = TEMPERATURA
    CALIBRACAO.write_text(json.dumps(dados, ensure_ascii=False, indent=1), encoding="utf-8")

    print(f"{'':6}{'fidelidade':>18}{'relevancia':>18}")
    print(f"{'':6}{'grupo':>9}{'juiz':>9}{'grupo':>9}{'juiz':>9}")
    for x in itens:
        g, j = x["nota_grupo"], x["nota_juiz"]
        marca = "" if all(g[c] == j[c] for c in CRITERIOS) else "  <- diverge"
        print(f"{x['id']:<6}{g['fidelidade']:>9}{j['fidelidade']:>9}{g['relevancia']:>9}{j['relevancia']:>9}{marca}")
    print()
    for c in CRITERIOS:
        r = resultado[c]
        print(f"Concordância {c:<11} exata {r['exata']:.2f} · até 1 ponto {r['ate_1']:.2f} · n = {r['n']}")
    if min(resultado[c]["exata"] for c in CRITERIOS) < CONCORDANCIA_MINIMA:
        print(f"\nAbaixo de {CONCORDANCIA_MINIMA:.2f}: leiam as justificativas do juiz nas divergências (em "
              f"{CALIBRACAO.name}), ajustem a rubrica do juiz_v1.md e calibrem de novo. Não mudem as notas do grupo.")
    else:
        print(f"\nConcordância de pelo menos {CONCORDANCIA_MINIMA:.2f} nos dois critérios: o juiz pode entrar na regressão.")
    return 0


# ---------------------------------------------------------------- avaliação de uma versão


def avaliar(teste: Path, salvar: Path | None) -> int:
    """Julga todas as respostas do teste e grava a fidelidade e a relevância médias nas métricas da versão."""
    registros = [r for r in _ler_teste(teste) if r.get("id")]
    por_pergunta = {}
    for r in registros:
        notas = julgar(r["pergunta"], trechos_da_resposta(r), r.get("answer") or "")
        por_pergunta[r["id"]] = notas
        print(f"{r['id']:<6} fidelidade {notas['fidelidade']}  relevancia {notas['relevancia']}  {r['pergunta'][:60]}")
    medias = {c: round(statistics.mean(n[c] / 2 for n in por_pergunta.values()), 3) for c in CRITERIOS}
    print(f"\nFidelidade média {medias['fidelidade']:.3f} · relevância média {medias['relevancia']:.3f} (0 a 1: nota / 2)")
    saida = RESULTADOS / f"juiz_{teste.stem}.json"
    saida.write_text(json.dumps({"teste": teste.name, "temperatura": TEMPERATURA, "medias": medias,
                                 "por_pergunta": por_pergunta}, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"Gravado em {saida}")
    if salvar:
        if not salvar.exists():
            print(f"{salvar.name} não existe. Rode antes: python avaliar_respostas.py ... --salvar {salvar}")
            return 1
        metricas_versao = json.loads(salvar.read_text(encoding="utf-8"))
        metricas_versao["fidelidade"] = medias["fidelidade"]
        metricas_versao["relevancia"] = medias["relevancia"]
        for id_, notas in por_pergunta.items():
            if id_ in metricas_versao.get("por_pergunta", {}):
                metricas_versao["por_pergunta"][id_]["fidelidade"] = notas["fidelidade"]
        salvar.write_text(json.dumps(metricas_versao, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"Fidelidade e relevância acrescentadas a {salvar}")
    return 0


# ---------------------------------------------------------------- verificação


def verificar() -> list[tuple[bool, str]]:
    """Confere o concordancia() com casos conhecidos, sem LLM. Lança NotImplementedError no TODO."""
    checagens: list[tuple[bool, str]] = []

    def checar(ok: bool, mensagem: str) -> None:
        checagens.append((bool(ok), mensagem))

    r = concordancia([2, 1, 0, 2], [2, 2, 0, 2])
    checar(r.get("n") == 4 and abs(r.get("exata", -1) - 0.75) < 1e-9, "exata: 3 de 4 notas iguais = 0.75")
    checar(abs(r.get("ate_1", -1) - 1.0) < 1e-9, "ate_1: todas a no máximo 1 ponto = 1.0")
    checar(r.get("divergentes") == [1], "divergentes: só o índice 1")
    r = concordancia([2, 0], [0, 0])
    checar(abs(r.get("ate_1", -1) - 0.5) < 1e-9, "ate_1: 2 contra 0 é diferença de 2 pontos")
    checar(concordancia([], []) == {"n": 0, "exata": 0.0, "ate_1": 0.0, "divergentes": []}, "listas vazias")
    try:
        concordancia([1, 2], [1])
        checar(False, "listas de tamanhos diferentes lançam ValueError")
    except ValueError:
        checar(True, "listas de tamanhos diferentes lançam ValueError")
    return checagens


def main() -> int:
    parser = argparse.ArgumentParser(description="Juiz de respostas com LLM")
    sub = parser.add_subparsers(dest="comando", required=True)
    p_cal = sub.add_parser("calibrar", help="compara as notas do juiz com as do grupo numa amostra")
    p_cal.add_argument("--amostra", type=int, default=10)
    p_cal.add_argument("--teste", type=Path, default=RESULTADOS / "teste_v3.jsonl")
    p_av = sub.add_parser("avaliar", help="julga todas as respostas de um teste")
    p_av.add_argument("--teste", type=Path, default=RESULTADOS / "teste_v3.jsonl")
    p_av.add_argument("--salvar", type=Path, help="métricas da versão (avaliar_respostas.py --salvar) onde gravar a fidelidade")
    sub.add_parser("teste", help="confere o concordancia() sem LLM")
    args = parser.parse_args()

    try:
        if args.comando == "teste":
            checagens = verificar()
            for ok, mensagem in checagens:
                print(f"{'ok    ' if ok else 'FALHOU'}  {mensagem}")
            falhas = sum(not ok for ok, _ in checagens)
            print("\nTudo certo." if not falhas else f"\n{falhas} falha(s).")
            return 1 if falhas else 0
        if args.comando == "calibrar":
            return calibrar(args.amostra, args.teste)
        return avaliar(args.teste, args.salvar)
    except NotImplementedError as erro:
        print(f"Ainda não implementado. {erro}")
        return 1
    except (FileNotFoundError, RuntimeError, ValueError) as erro:
        print(erro)
        return 1


if __name__ == "__main__":
    sys.exit(main())
