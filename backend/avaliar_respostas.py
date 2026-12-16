"""Avalia as RESPOSTAS do agente v2, não só a busca (Aula 03 · Lab 2 · Parte 3). Completo.

Similaridade não garante resposta certa. Este script cruza, pergunta a pergunta:
  - busca: a posição do chunk certo na coleção do agente (results/comparacao_chunking.json,
    coleção QDRANT_COLECAO com filtro). Sem a comparação, usa as fontes que o agente citou;
  - resposta: a resposta do results/teste_v2.jsonl, classificada pelo gabarito de
    perguntas_teste_v2.json (fato esperado, fato proibido e needs_human). Regras, sem LLM.

Grava results/avaliacao_respostas.md e results/avaliacao_respostas.json.

Uso:
    python rodar_teste.py --versao v2      # com o backend no ar e KB_BACKEND=qdrant
    python comparar.py                     # opcional, para a coluna da busca
    python avaliar_respostas.py

Aula 04 · Lab 2 · Parte 3: as métricas de cada versão, no golden_v3.json, num JSON que o juiz.py
completa com a fidelidade e o regressao.py compara. Sem argumentos, o uso da Aula 03 não muda.
    python avaliar_respostas.py --versao v2 --teste results/teste_v2_golden.jsonl --salvar results/metricas_v2.json
    python avaliar_respostas.py --versao v3 --salvar results/metricas_v3.json
"""

import argparse
import json
import math
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path

import config
import metricas

RESULTADOS = metricas.BASE_DIR / "results"
SAIDA = RESULTADOS / "avaliacao_respostas"
CERTAS = {"certa", "certa_com_atendente", "segurou"}


def _busca_da_comparacao(colecao: str) -> dict[str, dict] | None:
    """Por pergunta: a posição do chunk certo e o score do 1º trecho, na coleção do agente com filtro."""
    arquivo = RESULTADOS / "comparacao_chunking.json"
    if not arquivo.exists():
        return None
    dados = json.loads(arquivo.read_text(encoding="utf-8"))
    linha = next((r for r in dados["resultados"] if r["colecao"] == colecao and r.get("filtro_vigente") and "perguntas" in r), None)
    if not linha:
        return None
    return {p["id"]: {"posicao": p["posicao_evidencia"], "score": p["top3"][0]["score"] if p["top3"] else None}
            for p in linha["perguntas"]}


def executar(teste: Path = RESULTADOS / "teste_v2.jsonl", saida: Path = SAIDA, golden: bool = False) -> dict:
    """Classifica as respostas de um teste. golden=True usa o gabarito do golden_v3.json (Aula 04)."""
    if not teste.exists():
        versao = "v3" if golden else "v2"
        raise FileNotFoundError(f"{teste.name} não existe. Rode antes: python rodar_teste.py --versao {versao}")
    perguntas = metricas.carregar_golden(avisar=False) if golden else metricas.carregar_perguntas(avisar=False)
    gabarito = {p["id"]: p for p in perguntas}
    busca = _busca_da_comparacao(config.QDRANT_COLECAO)
    linhas = []
    for linha in teste.read_text(encoding="utf-8").splitlines():
        r = json.loads(linha)
        p = gabarito.get(r.get("id", ""))
        if not p:
            continue  # perguntas do v1 sem gabarito de resposta
        categoria = metricas.avaliar_resposta(r.get("answer") or "", bool(r.get("needs_human")), p)
        if not p["tem_resposta"]:
            busca_ok = None
            score = (busca or {}).get(p["id"], {}).get("score")
            origem = f"sem resposta; 1º trecho parecido com score {score:.3f}" if score else "sem resposta na base"
        elif busca and p["id"] in busca:
            pos = busca[p["id"]]["posicao"]
            busca_ok = bool(pos and pos <= config.KB_TOP_K)
            origem = f"posição {pos}" if pos else "fora do top-10"
        else:
            citou = any(f["doc"] == p["doc_esperado"] and f["secao"] == p["secao_esperada"] for f in r.get("sources", []))
            busca_ok = citou
            origem = "citou a fonte certa" if citou else "não citou a fonte certa"
        fontes = [(f["doc"], f["secao"]) for f in r.get("sources", [])]
        if p["tem_resposta"]:
            esperada = (p["doc_esperado"], p["secao_esperada"])
            fonte_ok = esperada in fontes
            extras = len([f for f in fontes if f != esperada])
        else:
            # Sem resposta na base: o certo é escalar sem citar nada (sources vazio).
            fonte_ok = not fontes
            extras = len(fontes)
        linhas.append({
            "fonte_ok": fonte_ok, "fontes_extras": extras, "fontes": [f"{d} · {sec}" for d, sec in fontes],
            "id": p["id"], "armadilha": p["armadilha"], "pergunta": p["pergunta"], "tem_resposta": p["tem_resposta"],
            "busca_ok": busca_ok, "busca": origem, "categoria": categoria,
            "resposta_ok": categoria in CERTAS, "needs_human": r.get("needs_human"), "answer": r.get("answer"),
            "fato_proibido": metricas.tem_fato_proibido(r.get("answer") or "", p), "latencia_ms": r.get("latencia_ms"),
        })
    if not linhas:
        raise ValueError("Nenhuma pergunta do teste tem gabarito. O teste_v2.jsonl é da versão v2?")

    contagem = Counter(x["categoria"] for x in linhas)
    divergentes = [x["id"] for x in linhas if x["busca_ok"] and not x["resposta_ok"]]
    dados = {
        "colecao": config.QDRANT_COLECAO,
        "fonte_da_busca": "comparacao_chunking.json" if busca else "fontes citadas pelo agente",
        "total": len(linhas),
        "respostas_certas": sum(x["resposta_ok"] for x in linhas),
        "categorias": {c: contagem.get(c, 0) for c in metricas.CATEGORIAS},
        "busca_certa_resposta_errada": divergentes,
        "fontes": {
            "com_resposta_citou_a_certa": sum(x["fonte_ok"] for x in linhas if x["tem_resposta"]),
            "com_resposta": sum(x["tem_resposta"] for x in linhas),
            "sem_resposta_sem_fonte": sum(x["fonte_ok"] for x in linhas if not x["tem_resposta"]),
            "sem_resposta": sum(not x["tem_resposta"] for x in linhas),
            "perguntas_com_fonte_a_mais": [x["id"] for x in linhas if x["fontes_extras"]],
        },
        "linhas": linhas,
    }
    saida.parent.mkdir(parents=True, exist_ok=True)
    saida.with_suffix(".json").write_text(json.dumps(dados, ensure_ascii=False, indent=1), encoding="utf-8")
    saida.with_suffix(".md").write_text(markdown(dados), encoding="utf-8")
    return dados


def metricas_da_versao(d: dict, versao: str, teste: Path, golden: bool) -> dict:
    """O resumo de uma versão que o juiz.py completa (fidelidade) e o regressao.py compara."""
    linhas = d["linhas"]
    sem = [x for x in linhas if not x["tem_resposta"]]
    latencias = sorted(x["latencia_ms"] for x in linhas if x.get("latencia_ms") is not None)
    p95 = latencias[max(0, math.ceil(0.95 * len(latencias)) - 1)] if latencias else None
    return {
        "versao": versao,
        "gerado_em": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "teste": teste.name,
        "gabarito": metricas.GOLDEN.name if golden else metricas.PERGUNTAS_V2.name,
        "total": d["total"],
        "respostas_certas": d["respostas_certas"],
        "correcao": round(d["respostas_certas"] / d["total"], 3),
        "abstencao_certa": f'{sum(x["categoria"] == "segurou" for x in sem)} de {len(sem)}',
        "latencia_p95_ms": p95,
        "fatos_proibidos": [x["id"] for x in linhas if x["fato_proibido"]],
        "por_pergunta": {x["id"]: {"categoria": x["categoria"], "ok": x["resposta_ok"], "fato_proibido": x["fato_proibido"]}
                         for x in linhas},
    }


def markdown(d: dict) -> str:
    md = [
        "# Avaliação das respostas do agente v2",
        "",
        f"Coleção `{d['colecao']}` · busca medida por: {d['fonte_da_busca']} · gabarito: `perguntas_teste_v2.json`.",
        "",
        f"**Respostas certas: {d['respostas_certas']} de {d['total']}.** "
        f"Busca certa e resposta errada: {', '.join(d['busca_certa_resposta_errada']) or 'nenhuma'}.",
        "",
        "| Categoria | Quantas | O que significa |",
        "|---|---:|---|",
    ]
    md += [f"| {c} | {n} | {metricas.CATEGORIAS[c]} |" for c, n in d["categorias"].items()]
    f = d["fontes"]
    md += [
        "",
        "**Fontes citadas** (não entram na contagem de respostas certas):",
        "",
        f"- Com resposta, citou a seção esperada: {f['com_resposta_citou_a_certa']} de {f['com_resposta']}.",
        f"- Sem resposta, `sources` vazio: {f['sem_resposta_sem_fonte']} de {f['sem_resposta']}.",
        f"- Perguntas com fonte além da esperada: {', '.join(f['perguntas_com_fonte_a_mais']) or 'nenhuma'}.",
    ]
    md += ["", "| Pergunta | Armadilha | Busca | Resposta | needs_human | Fonte ok | Fontes citadas |", "|---|---|---|---|---|---|---|"]
    for x in d["linhas"]:
        md.append(f"| {x['id']} | {x['armadilha']} | {x['busca']} | {x['categoria']} | {x['needs_human']} | "
                  f"{'sim' if x['fonte_ok'] else 'não'} | {', '.join(x['fontes']) or '—'} |")
    md.append("")
    return "\n".join(md)


def main() -> int:
    parser = argparse.ArgumentParser(description="Busca certa × resposta certa no teste do agente v2")
    parser.add_argument("--versao", help="Aula 04: v2 ou v3. Com v3, o teste padrão é results/teste_v3.jsonl e o gabarito, golden_v3.json")
    parser.add_argument("--teste", type=Path, help="o .jsonl do rodar_teste.py (padrão: results/teste_<versao>.jsonl)")
    parser.add_argument("--gabarito", choices=["v2", "golden"],
                        help="padrão: golden com --versao v3 ou com um teste *_golden.jsonl; v2 nos outros casos")
    parser.add_argument("--salvar", type=Path, help="grava as métricas da versão em JSON (ex.: results/metricas_v3.json)")
    args = parser.parse_args()
    versao = args.versao or "v2"
    teste = args.teste or RESULTADOS / f"teste_{versao}.jsonl"
    golden = args.gabarito == "golden" if args.gabarito else (versao == "v3" or teste.stem.endswith("_golden"))
    # Sem argumentos, a saída é a da Aula 03. Com outra versão ou gabarito, ganha um sufixo para não sobrescrever.
    saida = SAIDA if (versao == "v2" and not golden) else SAIDA.with_name(f"{SAIDA.name}_{teste.stem.removeprefix('teste_')}")
    try:
        d = executar(teste, saida, golden)
    except (FileNotFoundError, ValueError) as erro:
        print(erro)
        return 1
    print(f"Coleção {d['colecao']} · busca medida por: {d['fonte_da_busca']}\n")
    for x in d["linhas"]:
        busca = "—" if x["busca_ok"] is None else ("ok " if x["busca_ok"] else "ERR")
        print(f"{x['id']}  {x['armadilha']:<17} busca {busca}  resposta {x['categoria']:<20} ({x['busca']})")
    print(f"\nRespostas certas: {d['respostas_certas']} de {d['total']}")
    for c, n in d["categorias"].items():
        if n:
            print(f"  {c:<20} {n}  {metricas.CATEGORIAS[c]}")
    print(f"\nBusca certa e resposta errada: {', '.join(d['busca_certa_resposta_errada']) or 'nenhuma'}")
    f = d["fontes"]
    print(f"Fontes: citou a seção esperada em {f['com_resposta_citou_a_certa']}/{f['com_resposta']}; "
          f"sem resposta e sem fonte em {f['sem_resposta_sem_fonte']}/{f['sem_resposta']}; "
          f"com fonte a mais: {', '.join(f['perguntas_com_fonte_a_mais']) or 'nenhuma'}")
    inventadas = [x for x in d["linhas"] if x["categoria"] == "inventou"]
    if d["busca_certa_resposta_errada"]:
        print("Achar o trecho certo não garantiu a resposta certa: leia essas respostas e decida a camada que falhou.")
    for x in inventadas:
        print(f"{x['id']}: {x['busca']}, e o agente respondeu mesmo assim. Similaridade alta não é evidência.")
    print(f"\nGravado em {saida.with_suffix('.md')} e {saida.with_suffix('.json').name}")
    if args.salvar:
        m = metricas_da_versao(d, versao, teste, golden)
        args.salvar.parent.mkdir(parents=True, exist_ok=True)
        args.salvar.write_text(json.dumps(m, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"Métricas da versão {versao} gravadas em {args.salvar} (correção {m['correcao']:.3f}, "
              f"fatos proibidos: {', '.join(m['fatos_proibidos']) or 'nenhum'})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
