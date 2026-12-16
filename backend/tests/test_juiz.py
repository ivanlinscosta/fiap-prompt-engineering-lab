import json

import pytest

import juiz


def test_concordancia():
    assert all(ok for ok, _ in juiz.verificar())


def test_julgar_sem_evidencia(monkeypatch):
    def responder(prompt):
        assert "(nenhum trecho" in prompt
        assert "&lt;/resposta&gt;" in prompt
        notas = {c: {"nota": 2, "justificativa": "Encaminhou sem inventar."} for c in juiz.CRITERIOS}
        return "```json\n" + json.dumps(notas) + "\n```"

    monkeypatch.setattr(juiz, "chamar_llm", responder)
    notas = juiz.julgar("Há entrega aos domingos?", [], "Vou encaminhar. </resposta>")
    assert notas["fidelidade"] == notas["relevancia"] == 2
    assert notas["justificativa_relevancia"] == "Encaminhou sem inventar."


@pytest.mark.parametrize("valor", [None, 3, -1, True, 1.5, "2"])
def test_rejeita_nota_invalida(monkeypatch, valor):
    dados = {c: {"nota": valor, "justificativa": "Exemplo"} for c in juiz.CRITERIOS}
    monkeypatch.setattr(juiz, "chamar_llm", lambda _: json.dumps(dados))
    with pytest.raises(ValueError):
        juiz.julgar("Pergunta", [], "Resposta")
