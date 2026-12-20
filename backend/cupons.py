"""Registro local do laboratório. Só o operador do backend decide pelo terminal."""
import argparse
import json
import secrets
from datetime import date, timedelta, datetime, timezone
from pathlib import Path
from filelock import FileLock

import config
from rastreio import checar


def _arquivo(nome):
    return config.CUPONS_PATH.with_name(nome)


def _trava():
    config.CUPONS_PATH.parent.mkdir(parents=True, exist_ok=True)
    return FileLock(str(_arquivo("cupons.lock")), timeout=10)


def _ler(arq: Path):
    return json.loads(arq.read_text(encoding="utf-8")) if arq.exists() else []


def _gravar(arq, registros):
    temp = arq.with_suffix(".tmp")
    temp.write_text(json.dumps(registros, indent=2, ensure_ascii=False), encoding="utf-8")
    temp.replace(arq)


def emitidos(order_id=None):
    return [c for c in _ler(config.CUPONS_PATH) if order_id is None or c["order_id"] == order_id]


def registrar(pedido, cliente, percentual):
    with _trava():
        rows = emitidos()
        checar(not any(c["order_id"] == pedido for c in rows),
               "Este pedido já recebeu um cupom.", "Um cupom por pedido")
        hoje = date.today()
        base = dict(order_id=pedido, customer_id=cliente, percentual=percentual,
                    motivo="atraso na entrega", grupo=config.QUANTUM_LAB_GROUP)
        modo = "automático" if percentual < 10 else "revisão posterior"
        if percentual > 25:
            arq = _arquivo("aprovacoes.json")
            fila = _ler(arq)
            item = next((i for i in fila if all(i[k] == v for k, v in base.items())), None)
            if item is None:
                item = dict(**base, protocolo="REV-"+secrets.token_hex(5).upper(),
                            status="pendente", criado_em=hoje.isoformat())
                _gravar(arq, fila + [item])
            checar(item["status"] != "recusado", "O responsável recusou este desconto.", "Parecer humano")
            if item["status"] != "aprovado":
                return {"status": "pendente", "protocolo": item["protocolo"], "needs_human": True,
                        "mensagem": "Aguardando aprovação humana. Nenhum cupom emitido."}
            checar(item["status"] == "aprovado", "Falta aprovação.", "Parecer favorável")
            modo = "aprovação prévia"
            base["protocolo"] = item["protocolo"]
        codigo = "QTM-" + secrets.token_hex(3).upper()
        while any(c["codigo"] == codigo for c in rows):
            codigo = "QTM-" + secrets.token_hex(3).upper()
        # O registro de emissão também é o log de supervisão, sem e-mail.
        novo = dict(**base, codigo=codigo, criado_em=hoje.isoformat(),
                    valido_ate=(hoje + timedelta(days=30)).isoformat(),
                    controle=modo, revisar=10 <= percentual <= 25)
        _gravar(config.CUPONS_PATH, rows + [novo])
        return {"cupom": {k: novo[k] for k in ("codigo","percentual","valido_ate","controle")}}


def decidir(protocolo, decisao, responsavel):
    if decisao not in ("aprovar", "recusar") or not responsavel.strip():
        raise ValueError("Informe uma decisão e o responsável.")
    with _trava():
        arq = _arquivo("aprovacoes.json")
        fila = _ler(arq)
        for item in fila:
            if item["protocolo"] == protocolo and item["status"] == "pendente":
                item.update(status="aprovado" if decisao == "aprovar" else "recusado",
                            responsavel=responsavel, decidido_em=datetime.now(timezone.utc).isoformat())
                _gravar(arq, fila)
                return item["status"]
        raise ValueError("Protocolo inexistente ou já decidido.")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("acao", choices=["listar", "aprovar", "recusar"])
    p.add_argument("protocolo", nargs="?")
    p.add_argument("--responsavel", default="")
    args = p.parse_args()
    if args.acao == "listar":
        print(json.dumps({"solicitacoes": _ler(_arquivo("aprovacoes.json")),
                          "supervisao": [r for r in emitidos() if r.get("revisar")]},
                         ensure_ascii=False, indent=2))
    elif args.protocolo and args.responsavel.strip():
        print(decidir(args.protocolo, args.acao, args.responsavel))
    else:
        p.error("Informe o protocolo e --responsavel.")
