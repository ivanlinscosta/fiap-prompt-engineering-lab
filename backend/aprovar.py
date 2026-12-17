"""Canal de decisão humana pelo terminal. Grupo 01.

Uso:  python aprovar.py APR-1011 approved --aprovador operador.ana --comentario "atraso conferido"
      python aprovar.py APR-1012 approved --aprovador supervisor.bruno --par APR-1011    (dual control)
"""

import argparse
import json

import aprovacoes

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Registra a decisão humana de uma aprovação de cupom.")
    parser.add_argument("approval_id")
    parser.add_argument("decisao", choices=["approved", "rejected"])
    parser.add_argument("--aprovador", required=True)
    parser.add_argument("--comentario", default="")
    parser.add_argument("--par", help="id da outra aprovação do dual control")
    args = parser.parse_args()
    resultado = aprovacoes.decidir(args.approval_id, args.decisao, args.aprovador, args.comentario, args.par)
    print(json.dumps(resultado, ensure_ascii=False, indent=2))
