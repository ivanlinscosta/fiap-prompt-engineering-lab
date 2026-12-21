"""Gera os dois relatórios da entrega v2 a partir da medição do comparar.py (Aula 03).

    results/lab1_calibracao.md  -> k, Hit@1/3/5, faixas de score e limiar da coleção escolhida
    results/lab2_chunking.md    -> duas coleções lado a lado: Hit@3, palavras/chunk, tokens e desatualizados

Não busca nada de novo: lê results/comparacao_chunking.json, então cada número dos relatórios vem
de uma medição registrada. Só usa a biblioteca padrão (roda sem o Qdrant e sem o modelo).

Uso (depois de `python indexar.py --varredura` e `python comparar.py`):
    python gerar_entrega_v2.py
    python gerar_entrega_v2.py --escolhida quantum_kb_structural --alternativa quantum_kb_fixed
"""

import argparse
import json
import os
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
RESULTS = BASE_DIR / "results"
MEDICAO = RESULTS / "comparacao_chunking.json"
KS = (1, 3, 5)


def ler_env() -> dict:
    """KB_TOP_K e KB_LIMIAR do .env (sem python-dotenv; nenhuma chave é lida ou gravada)."""
    valores = {"KB_TOP_K": "3", "KB_LIMIAR": "0.80"}
    env = BASE_DIR / ".env"
    if env.exists():
        for linha in env.read_text(encoding="utf-8").splitlines():
            nome, _, valor = linha.partition("=")
            if nome.strip() in valores and valor.strip():
                valores[nome.strip()] = valor.strip()
    for nome in valores:
        valores[nome] = os.getenv(nome, valores[nome])
    return {"k": int(valores["KB_TOP_K"]), "limiar": float(valores["KB_LIMIAR"])}


def linha(medicao: dict, colecao: str, filtro: bool) -> dict:
    for r in medicao["resultados"]:
        if r["colecao"] == colecao and r["filtro_vigente"] == filtro:
            return r
    sys.exit(f"{colecao} ({'com' if filtro else 'sem'} filtro) não está em {MEDICAO.name}. Rode: python comparar.py")


def erros(limiar: float, com: list[float], sem: list[float]) -> tuple[int, int]:
    return sum(s < limiar for s in com), sum(s >= limiar for s in sem)


def melhor_limiar(com: list[float], sem: list[float]) -> float:
    """O mesmo critério do calibrar.py: menor total de erros; no empate, o corte com mais folga."""
    scores = sorted(set(com + sem))
    candidatos = [(a + b) / 2 for a, b in zip(scores, scores[1:])] or scores
    folga = {(a + b) / 2: b - a for a, b in zip(scores, scores[1:])}
    return min(candidatos, key=lambda t: (sum(erros(t, com, sem)), -folga.get(t, 0)))


def calibracao(medicao: dict, colecao: str, env: dict) -> str:
    r = linha(medicao, colecao, True)
    sem_filtro = linha(medicao, colecao, False)
    ps = r["perguntas"]
    com = [p["top3"][0]["score"] for p in ps if p["tem_resposta"] and p["top3"]]
    sem = [p["top3"][0]["score"] for p in ps if not p["tem_resposta"] and p["top3"]]
    n = len(com)
    hits = {k: sum(1 for p in ps if p["tem_resposta"] and p["posicao_evidencia"] and p["posicao_evidencia"] <= k) for k in KS}
    sugerido = melhor_limiar(com, sem)
    k_estavel = next(k for k in KS if hits[k] == hits[max(KS)])
    fn, fp = erros(env["limiar"], com, sem)
    fn_s, fp_s = erros(sugerido, com, sem)

    out = [
        "# Lab 1 · Calibração de top-k e limiar (agente v2)",
        "",
        f"Gerado por `python gerar_entrega_v2.py` a partir de `results/comparacao_chunking.json` "
        f"(medição de {medicao['gerado_em']}, modelo `{medicao['modelo']}`).",
        "",
        f"- **Coleção:** `{colecao}` ({r['estrategia']}, {r['chunks']} chunks), busca com `status = vigente`.",
        f"- **Perguntas:** {n} com resposta e {len(sem)} sem resposta "
        "(`perguntas_teste_v2.json` + perguntas do grupo da Aula 02).",
        f"- **Configuração no `.env`:** `KB_TOP_K={env['k']}` · `KB_LIMIAR={env['limiar']:.3f}`.",
        "",
        "## Hit@k (evidência entre os k primeiros)",
        "",
        "| k | Hit@k | Fração |",
        "|---:|---:|---:|",
        *[f"| {k} | {hits[k]}/{n} | {hits[k] / n:.2f} |" for k in KS],
        "",
        f"O Hit@k para de subir em **k = {k_estavel}**. Um k maior só acrescenta tokens ao prompt.",
        "",
        "## Score do melhor trecho (top-1)",
        "",
        "| Grupo | Mínimo | Máximo |",
        "|---|---:|---:|",
        f"| Com resposta | {min(com):.3f} | {max(com):.3f} |",
        f"| Sem resposta | {min(sem):.3f} | {max(sem):.3f} |",
        "",
        "## Limiar",
        "",
        "| Limiar | Com resposta abaixo (needs_human sem precisar) | Sem resposta acima (vai ao LLM com trecho irrelevante) |",
        "|---:|---:|---:|",
    ]
    cortes = sorted({round(x, 3) for x in (env["limiar"], sugerido, sugerido - 0.02, sugerido + 0.02)})
    for t in cortes:
        a, b = erros(t, com, sem)
        marca = " (sugerido)" if abs(t - round(sugerido, 3)) < 1e-9 else ""
        marca += " (`.env`)" if abs(t - round(env["limiar"], 3)) < 1e-9 else ""
        out.append(f"| {t:.3f}{marca} | {a}/{n} | {b}/{len(sem)} |")
    out += [
        "",
        f"Limiar sugerido pela medição: **{sugerido:.3f}** ({fn_s}/{n} com resposta abaixo, {fp_s}/{len(sem)} sem resposta acima). "
        f"Limiar em uso: **{env['limiar']:.3f}** ({fn}/{n} abaixo, {fp}/{len(sem)} acima).",
    ]
    if fp_s:
        out.append("O limiar sozinho não separa os dois grupos: quem segura as perguntas sem resposta que passam "
                   "do corte é a regra do prompt (sem evidência → `needs_human = true`).")
    out += [
        "",
        "## Filtro de vigência",
        "",
        "| Busca | Hit@3 | MRR | Trechos substituídos no top-3 (soma) |",
        "|---|---:|---:|---:|",
        f"| sem filtro | {sem_filtro['hit3_evidencia']:.2f} | {sem_filtro['mrr']:.3f} | {sem_filtro['desatualizados_top3']} |",
        f"| `status = vigente` | {r['hit3_evidencia']:.2f} | {r['mrr']:.3f} | {r['desatualizados_top3']} |",
        "",
        "## Por pergunta (com filtro)",
        "",
        "| Pergunta | Armadilha | Tem resposta | Score top-1 | Top-1 | Posição da evidência |",
        "|---|---|---|---:|---|---:|",
    ]
    for p in ps:
        t = p["top3"][0] if p["top3"] else {}
        pos = p["posicao_evidencia"] if p["tem_resposta"] else "—"
        out.append(f"| {p['id']} | {p['armadilha']} | {'sim' if p['tem_resposta'] else 'não'} | "
                   f"{t.get('score', 0):.3f} | {t.get('doc', '')} · {t.get('secao', '')} v{t.get('versao', '')} | "
                   f"{pos if pos is not None else 'fora do top-10'} |")
    return "\n".join(out) + "\n"


def chunking(medicao: dict, escolhida: str, alternativa: str) -> str:
    linhas = [(c, f) for c in (alternativa, escolhida) for f in (False, True)]
    rs = {(c, f): linha(medicao, c, f) for c, f in linhas}
    out = [
        "# Lab 2 · Comparação de chunking (agente v2)",
        "",
        f"Gerado por `python gerar_entrega_v2.py` a partir de `results/comparacao_chunking.json` "
        f"(medição de {medicao['gerado_em']}, top-{medicao['k']}, modelo `{medicao['modelo']}`). "
        "A tabela com todas as coleções está em `results/comparacao_chunking.md`.",
        "",
        "| Coleção | Estratégia | Filtro | Chunks | Palavras/chunk | Hit@3 | MRR | Tokens/pergunta | Desatualizados no top-3 |",
        "|---|---|---|---:|---:|---:|---:|---:|---:|",
    ]
    for (c, f), r in rs.items():
        out.append(f"| `{c}` | {r['estrategia']} | {'sim' if f else 'não'} | {r['chunks']} | {r['palavras_por_chunk']:.0f} | "
                   f"{r['hit3_evidencia']:.2f} | {r['mrr']:.3f} | {r['tokens_por_pergunta']} | {r['desatualizados_top3']} |")

    e, a = rs[(escolhida, True)], rs[(alternativa, True)]
    out += [
        "",
        "## Posição da evidência por pergunta (com filtro)",
        "",
        f"| Pergunta | Armadilha | `{alternativa}` | `{escolhida}` |",
        "|---|---|---:|---:|",
    ]
    pos_a = {p["id"]: p for p in a["perguntas"]}
    for p in e["perguntas"]:
        if not p["tem_resposta"]:
            continue
        q = pos_a.get(p["id"], {})
        fmt = lambda x: "fora do top-10" if x is None else str(x)
        out.append(f"| {p['id']} | {p['armadilha']} | {fmt(q.get('posicao_evidencia'))} | {fmt(p['posicao_evidencia'])} |")
    out += [
        "",
        "## Decisão",
        "",
        f"Estratégia escolhida: **{e['estrategia']}** (`{escolhida}`). Com o filtro de vigência, ela tem Hit@3 "
        f"{e['hit3_evidencia']:.2f} contra {a['hit3_evidencia']:.2f} do {a['estrategia']} (`{alternativa}`), MRR "
        f"{e['mrr']:.3f} contra {a['mrr']:.3f}, com {e['palavras_por_chunk']:.0f} palavras por chunk e "
        f"{e['tokens_por_pergunta']} tokens por pergunta. Sem o filtro, "
        f"{rs[(escolhida, False)]['desatualizados_top3']} trechos substituídos chegariam ao top-3; com o filtro, "
        f"{e['desatualizados_top3']}.",
    ]
    return "\n".join(out) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description="Gera lab1_calibracao.md e lab2_chunking.md")
    parser.add_argument("--escolhida", default="quantum_kb_structural")
    parser.add_argument("--alternativa", default="quantum_kb_fixed")
    args = parser.parse_args()
    if not MEDICAO.exists():
        print(f"{MEDICAO} não existe. Rode antes: python indexar.py --varredura && python comparar.py")
        return 1
    medicao = json.loads(MEDICAO.read_text(encoding="utf-8"))
    env = ler_env()
    (RESULTS / "lab1_calibracao.md").write_text(calibracao(medicao, args.escolhida, env), encoding="utf-8")
    (RESULTS / "lab2_chunking.md").write_text(chunking(medicao, args.escolhida, args.alternativa), encoding="utf-8")
    print("Gravados: results/lab1_calibracao.md e results/lab2_chunking.md")
    return 0


if __name__ == "__main__":
    sys.exit(main())
