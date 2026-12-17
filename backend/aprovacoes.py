"""Aprovação humana (HITL) do cupom, na coleção /approvals da Quantum Commerce. Grupo 01.

A base da aula não traz essa coleção em quantum_client.py; este módulo é a extensão do grupo.
Quem chama é a regra de tools.criar_cupom e o canal de decisão (aprovar.py).

Regras (01_desenho/policy_matrix.md):
  - cupom acima de 25%            -> 1 aprovação (human-in-the-loop);
  - cupom sem atraso no sistema   -> 2 aprovações de pessoas diferentes (dual control);
  - ninguém decidiu em 30 minutos -> a aprovação é fechada como rejeitada e o cupom não sai.

A chave de idempotência leva grupo, pedido e percentual: pedir de novo reencontra a MESMA
aprovação em vez de abrir outra.
"""

import re
from datetime import datetime, timezone

import httpx

import config
import quantum_client

_APROVADOR = re.compile(r"aprovador=([^;]+)")


def agora() -> datetime:
    return datetime.now(timezone.utc)


def chave(order_id: str, percentual: float) -> str:
    return f"{config.QUANTUM_LAB_GROUP}:cupom:{config.CUPOM_NAMESPACE}:{order_id}:{percentual:g}"


def abrir(order_id: str, percentual: float, valor: float, atraso_dias: int, risco: str, vaga: str) -> dict:
    """POST /approvals. A mesma chave devolve sempre a mesma aprovação (201 na primeira vez, 200 depois)."""
    motivo = f"cupom {percentual:g}% | atraso_dias={atraso_dias} | risco={risco}"
    if vaga.startswith("D"):
        motivo += f" | dual={vaga[1]}/2"
    corpo = {"type": "goodwill", "reference_id": order_id, "amount": valor, "reason": motivo,
             "requested_by": "coupon-tool"}
    cabecalhos = {**quantum_client._cabecalhos(), "Idempotency-Key": f"{chave(order_id, percentual)}:{vaga}"}
    try:
        resp = httpx.post(f"{config.QUANTUM_API_URL}/approvals", json=corpo, headers=cabecalhos,
                          timeout=quantum_client.TIMEOUT_S)
    except httpx.HTTPError:
        quantum_client.anotar("POST", "/approvals", "sem resposta")
        raise
    quantum_client.anotar("POST", "/approvals", resp.status_code)
    return consultar(quantum_client._tratar(resp)["approval_id"])


def consultar(approval_id: str) -> dict:
    return quantum_client._get(f"/approvals/{approval_id}")


def aprovador_de(aprovacao: dict) -> str | None:
    """A API grava o mesmo decided_by para todos: o nome do aprovador fica no comment."""
    achado = _APROVADOR.search(aprovacao.get("comment") or "")
    return achado.group(1).strip().casefold() if achado else None


def fora_do_prazo(aprovacao: dict) -> bool:
    criada = datetime.fromisoformat(aprovacao["created_at"]).replace(tzinfo=timezone.utc)  # a API grava UTC sem fuso
    return (agora() - criada).total_seconds() > config.PRAZO_APROVACAO_S


def expirada(aprovacao: dict) -> bool:
    return (aprovacao.get("comment") or "").startswith("expirada")


def situacao(aprovacao: dict) -> str:
    """pendente | aprovada | rejeitada | expirada. Pendente além do prazo é fechada aqui."""
    if aprovacao["status"] == "approved":
        return "aprovada"
    if aprovacao["status"] == "rejected":
        return "expirada" if expirada(aprovacao) else "rejeitada"
    if fora_do_prazo(aprovacao):
        quantum_client._post(f"/approvals/{aprovacao['approval_id']}/decision", {
            "decision": "rejected", "comment": f"expirada: sem decisão em {config.PRAZO_APROVACAO_S} s"})
        return "expirada"
    return "pendente"


def decidir(approval_id: str, decisao: str, aprovador: str, comentario: str = "", par: str | None = None) -> dict:
    """Canal de decisão: grava approved/rejected com o nome de quem decidiu.

    par = id da outra aprovação do dual control (a segunda pessoa não pode ser a mesma).
    """
    aprovador = (aprovador or "").replace(";", " ").strip()[:80]
    if decisao not in ("approved", "rejected"):
        return {"erro": "decisão deve ser 'approved' ou 'rejected'."}
    if not aprovador:
        return {"erro": "Informe o nome do aprovador."}
    atual = consultar(approval_id)
    if atual["status"] != "pending":
        return {"erro": f"Aprovação já decidida ({atual['status']})."}
    if situacao(atual) == "expirada":
        return {"erro": "Prazo de aprovação encerrado: o cupom não será emitido."}
    if par and decisao == "approved":
        outra = consultar(par)
        if outra["status"] == "approved" and aprovador_de(outra) == aprovador.casefold():
            return {"erro": "Dual control: a segunda aprovação precisa ser de outra pessoa."}
    comentario = f"aprovador={aprovador}; {comentario.strip()}".rstrip("; ").strip()
    resposta = quantum_client._post(f"/approvals/{approval_id}/decision", {"decision": decisao, "comment": comentario})
    return {"approval_id": approval_id, "status": resposta["status"], "aprovador": aprovador}
