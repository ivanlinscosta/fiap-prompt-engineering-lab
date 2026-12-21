import json

import agent
from schemas import ChatRequest


def _request(message: str) -> ChatRequest:
    return ChatRequest(session_id="test", message=message)


def test_como_xml_escapa_conteudo_de_documento():
    xml = agent.como_xml(
        [
            {
                "doc": 'quantum_"returns".md',
                "secao": "2.1",
                "versao": "2.0",
                "status": "vigente",
                "score": 0.876,
                "texto": "Texto <nao confiavel> & restante",
            }
        ]
    )

    assert xml == (
        '<doc id="quantum_&quot;returns&quot;.md" secao="2.1" versao="2.0" status="vigente" score="0.88">'
        "Texto &lt;nao confiavel&gt; &amp; restante</doc>"
    )


def test_politica_usa_trechos_acima_do_limiar_e_corrige_score_da_fonte(monkeypatch):
    trechos = [
        {"doc": "abaixo.md", "secao": "1.1", "score": 0.79, "texto": "Ignorar."},
        {"doc": "quantum_returns.md", "secao": "3.1", "score": 0.91, "texto": "30 dias."},
    ]
    prompt_recebido = {}

    # Fixa o limiar: o KB_LIMIAR do .env muda de escala com o KB_BACKEND (cosseno no v2, logit no v3).
    monkeypatch.setattr(agent, "LIMIAR", 0.80)
    monkeypatch.setattr(agent.kb_backend, "buscar", lambda *_args, **_kwargs: trechos)

    def gerar(prompt):
        prompt_recebido["valor"] = prompt
        return json.dumps(
            {
                "answer": "Você tem 30 dias.",
                "sources": [
                    {"doc": "quantum_returns.md", "secao": "3.1", "score": 0.01}
                ],
                "needs_human": False,
                "intent": "politica",
            }
        )

    monkeypatch.setattr(agent.llm_client, "gerar", gerar)
    resposta = agent.responder(_request("Me arrependi. Quantos dias tenho para devolver?"))

    assert "abaixo.md" not in prompt_recebido["valor"]
    assert resposta.sources[0].score == 0.91
    assert resposta.needs_human is False
    assert resposta.intent == "politica"


def test_politica_sem_evidencia_encaminha_para_atendimento(monkeypatch):
    monkeypatch.setattr(agent.kb_backend, "buscar", lambda *_args, **_kwargs: [])
    monkeypatch.setattr(
        agent.llm_client,
        "gerar",
        lambda _prompt: (_ for _ in ()).throw(AssertionError("LLM não deve ser chamado")),
    )

    resposta = agent.responder(_request("Qual é a regra?"))

    assert resposta.needs_human is True
    assert resposta.sources == []


def test_fonte_inexistente_no_contexto_encaminha_para_atendimento(monkeypatch):
    monkeypatch.setattr(
        agent.kb_backend,
        "buscar",
        lambda *_args, **_kwargs: [
            {"doc": "quantum_returns.md", "secao": "3.1", "score": 0.91, "texto": "30 dias."}
        ],
    )
    monkeypatch.setattr(
        agent.llm_client,
        "gerar",
        lambda _prompt: json.dumps(
            {
                "answer": "Resposta sem sustentação.",
                "sources": [{"doc": "inventado.md", "secao": "1.1", "score": 0.91}],
                "needs_human": False,
                "intent": "politica",
            }
        ),
    )

    resposta = agent.responder(_request("Me arrependi. Quantos dias tenho para devolver?"))

    assert resposta.needs_human is True
    assert resposta.sources == []
