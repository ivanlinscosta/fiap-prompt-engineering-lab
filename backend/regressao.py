"""Teste de regressão do agente: a versão nova pode substituir a anterior? (Aula 04 · Lab 2 · Parte 3)

Trocar o v2 pelo v3 só é seguro se o v3 não piorar o que o v2 já fazia. O regressao.py compara as
métricas das duas versões, medidas no MESMO golden_v3.json, e decide:

    BLOQUEIA se a correção caiu mais que a tolerância      (correção = respostas certas / total)
    BLOQUEIA se a fidelidade caiu mais que a tolerância     (média do juiz, de 0 a 1)
    BLOQUEIA se alguma resposta nova trouxe um fato proibido (ex.: "qualquer seller" na q16)
    LISTA as perguntas que pioraram (certas na base e erradas na nova), mesmo quando não bloqueia

As tolerâncias existem porque o LLM varia um pouco entre execuções: uma pergunta a menos em 50 não é
regressão. Um fato proibido é: uma resposta errada sobre política vira reclamação, não estatística.

Sai com código 1 quando bloqueia, para rodar em CI (o pipeline para) e com código 0 quando libera.

    comparar_versoes(base, nova)  -> deltas, motivos do bloqueio, perguntas que pioraram (TODO)

Uso:
    python avaliar_respostas.py --versao v2 --teste results/teste_v2_golden.jsonl --salvar results/metricas_v2.json
    python avaliar_respostas.py --versao v3 --salvar results/metricas_v3.json
    python juiz.py avaliar --teste results/teste_v2_golden.jsonl --salvar results/metricas_v2.json
    python juiz.py avaliar --teste results/teste_v3.jsonl --salvar results/metricas_v3.json
    python regressao.py --baseline results/metricas_v2.json --nova results/metricas_v3.json
    python regressao.py teste                 # confere o comparar_versoes() com casos conhecidos
"""

import argparse
import json
import sys
from pathlib import Path

import metricas

RESULTADOS = metricas.BASE_DIR / "results"

# Quanto cada métrica pode cair sem bloquear (em pontos da escala de 0 a 1).
TOLERANCIAS = {"correcao": 0.02, "fidelidade": 0.05}


def comparar_versoes(base: dict, nova: dict, tolerancias: dict = TOLERANCIAS) -> dict:
    """Compara as métricas de duas versões (o JSON do avaliar_respostas.py --salvar, com a fidelidade
    acrescentada pelo juiz.py avaliar) e decide se a nova pode substituir a base.

    Devolve:
        {
            "deltas": {"correcao": -0.05, "fidelidade": 0.02},   # nova - base; None se faltar em alguma
            "motivos": ["correção caiu 0.050 (tolerância 0.02)", "fato proibido em q16"],
            "pioraram": ["q05"],          # ids certos na base e errados na nova, em ordem
            "fatos_proibidos": ["q16"],   # ids da nova com fato proibido
            "bloqueia": True,             # há pelo menos um motivo
        }

    Regras:
      - para cada métrica de tolerancias: se as duas versões têm a métrica e
        nova - base < -tolerancia, acrescente um motivo. Se alguma não tem (o juiz não rodou), o delta é None
        e a métrica não bloqueia;
      - cada id em nova["fatos_proibidos"] acrescenta um motivo "fato proibido em <id>";
      - pioraram: ids que estão nos dois por_pergunta, com "ok" true na base e false na nova. Só informa;
      - bloqueia = existe pelo menos um motivo.
    """
    # TODO [Aula 04 · Lab 2 · Parte 3] Aplique as regras acima e devolva o dicionário do exemplo.
    #   Use round(nova[m] - base[m], 3) nos deltas, para o 0.1 + 0.2 do float não decidir nada.
    #   Cuidado com o limite: uma queda exatamente igual à tolerância NÃO bloqueia.
    # Teste: python regressao.py teste
    # Alterado GRUPO 3 — Antes: a função levantava NotImplementedError (TODO da Aula 04 · Lab 2 · Parte 3).
    # Foi alterado: implementada a regra que decide se a versão nova pode substituir a base.
    # Por quê: trocar o v2 pelo v3 só é seguro se o v3 não piorar o que o v2 já fazia. A decisão vira
    #   regra automática (código de saída 1 para o CI) em vez de impressão de quem olhou a tabela.
    # Como ficou:
    #   - deltas = nova - base, com round(..., 3), para o erro do float (0.1 + 0.2) não decidir nada;
    #   - uma queda MAIOR que a tolerância bloqueia; igual à tolerância NÃO bloqueia (o LLM varia um pouco
    #     entre execuções, então uma pergunta a menos em 50 não é regressão);
    #   - métrica ausente em uma das versões (o juiz não rodou) vira delta None e não bloqueia;
    #   - todo fato proibido na nova bloqueia sem tolerância: resposta errada sobre política vira reclamação;
    #   - "pioraram" só informa: certas na base (ok true) e erradas na nova (ok false), em ordem de id.
    deltas: dict = {}
    motivos: list[str] = []
    for metrica, tolerancia in tolerancias.items():
        if metrica in base and metrica in nova:
            deltas[metrica] = round(nova[metrica] - base[metrica], 3)
            if deltas[metrica] < -tolerancia:
                motivos.append(f"{metrica} caiu {-deltas[metrica]:.3f} (tolerância {tolerancia})")
        else:
            deltas[metrica] = None
    fatos_proibidos = list(nova.get("fatos_proibidos", []))
    motivos += [f"fato proibido em {i}" for i in fatos_proibidos]
    por_base, por_nova = base.get("por_pergunta", {}), nova.get("por_pergunta", {})
    pioraram = sorted(i for i in por_base if i in por_nova and por_base[i].get("ok") and not por_nova[i].get("ok"))
    return {"deltas": deltas, "motivos": motivos, "pioraram": pioraram,
            "fatos_proibidos": fatos_proibidos, "bloqueia": bool(motivos)}


# ---------------------------------------------------------------- verificação


def _m(correcao: float, fidelidade: float | None, ok: dict, proibidos: list[str] | None = None) -> dict:
    m = {"correcao": correcao, "fatos_proibidos": proibidos or [],
         "por_pergunta": {i: {"ok": v} for i, v in ok.items()}}
    if fidelidade is not None:
        m["fidelidade"] = fidelidade
    return m


def verificar() -> list[tuple[bool, str]]:
    """Confere o comparar_versoes() com casos conhecidos. Lança NotImplementedError no TODO."""
    checagens: list[tuple[bool, str]] = []

    def checar(ok: bool, mensagem: str) -> None:
        checagens.append((bool(ok), mensagem))

    base = _m(0.80, 0.90, {"q01": True, "q02": True, "q03": False})
    r = comparar_versoes(base, _m(0.85, 0.92, {"q01": True, "q02": True, "q03": True}))
    checar(r["bloqueia"] is False and r["motivos"] == [], "melhorou em tudo: libera")
    checar(r["deltas"] == {"correcao": 0.05, "fidelidade": 0.02}, "deltas = nova - base, com 3 casas")
    r = comparar_versoes(base, _m(0.78, 0.85, {"q01": True, "q02": True, "q03": False}))
    checar(r["bloqueia"] is False, "caiu exatamente a tolerância (0.02 e 0.05): libera")
    r = comparar_versoes(base, _m(0.77, 0.90, {"q01": True, "q02": False, "q03": True}))
    checar(r["bloqueia"] is True and len(r["motivos"]) == 1, "correção caiu 0.03 (> 0.02): bloqueia, com 1 motivo")
    checar(r["pioraram"] == ["q02"], "pioraram: q02 (certa na base, errada na nova)")
    r = comparar_versoes(base, _m(0.80, 0.84, {"q01": True, "q02": True, "q03": False}))
    checar(r["bloqueia"] is True, "fidelidade caiu 0.06 (> 0.05): bloqueia")
    r = comparar_versoes(base, _m(0.90, 0.95, {"q01": True, "q02": True, "q03": True}, ["q16"]))
    checar(r["bloqueia"] is True and r["fatos_proibidos"] == ["q16"], "fato proibido bloqueia, mesmo melhorando o resto")
    r = comparar_versoes(_m(0.80, None, {}), _m(0.80, 0.50, {}))
    checar(r["deltas"]["fidelidade"] is None and r["bloqueia"] is False, "sem fidelidade na base: delta None, não bloqueia")
    return checagens


def _carregar(caminho: Path) -> dict:
    if not caminho.exists():
        raise FileNotFoundError(f"{caminho} não existe. Rode antes: python avaliar_respostas.py --versao ... --salvar {caminho}")
    return json.loads(caminho.read_text(encoding="utf-8"))


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if argv[:1] == ["teste"]:
        try:
            checagens = verificar()
        except NotImplementedError as erro:
            print(f"FALHOU  {erro}")
            return 1
        for ok, mensagem in checagens:
            print(f"{'ok    ' if ok else 'FALHOU'}  {mensagem}")
        falhas = sum(not ok for ok, _ in checagens)
        print("\nTudo certo." if not falhas else f"\n{falhas} falha(s).")
        return 1 if falhas else 0

    parser = argparse.ArgumentParser(description="Regressão: a versão nova pode substituir a base?")
    parser.add_argument("--baseline", "--base", dest="base", type=Path, default=RESULTADOS / "metricas_v2.json")
    parser.add_argument("--nova", type=Path, default=RESULTADOS / "metricas_v3.json")
    args = parser.parse_args(argv)
    try:
        base, nova = _carregar(args.base), _carregar(args.nova)
        r = comparar_versoes(base, nova)
    except (FileNotFoundError, NotImplementedError) as erro:
        print(erro)
        return 1

    ids_base, ids_nova = set(base.get("por_pergunta", {})), set(nova.get("por_pergunta", {}))
    if ids_base != ids_nova:
        print(f"Aviso: as versões não foram medidas nas mesmas perguntas (só na base: {sorted(ids_base - ids_nova)}; "
              f"só na nova: {sorted(ids_nova - ids_base)}). Rode as duas no golden_v3.json.\n")
    print(f"Base: {args.base.name} ({base.get('versao', '?')}) · nova: {args.nova.name} ({nova.get('versao', '?')})\n")
    for m, tol in TOLERANCIAS.items():
        d = r["deltas"].get(m)
        valor = "—  (sem a métrica numa das versões: rode o juiz.py avaliar)" if d is None else \
            f"{base[m]:.3f} -> {nova[m]:.3f}  ({d:+.3f}, tolerância -{tol})"
        print(f"  {m:<11} {valor}")
    print(f"\nPerguntas que pioraram: {', '.join(r['pioraram']) or 'nenhuma'}")
    print(f"Fatos proibidos na nova: {', '.join(r['fatos_proibidos']) or 'nenhum'}")
    if r["bloqueia"]:
        print("\nBLOQUEADO:")
        for motivo in r["motivos"]:
            print(f"  - {motivo}")
        return 1
    print("\nLIBERADO: a versão nova não piorou além das tolerâncias.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
