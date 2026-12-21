"""Confira intenção e percentual antes de aceitar uma chamada de criação de cupom."""
import re
import unicodedata

_OBJETO = r"\b(cupom|cupons|desconto|compensa\w*|bonifica\w*|abatimento)\b"
_NEGATIVA = r"\b(nao (?:quero|desejo|preciso|solicito|pedi|gere|emita|me de)|sem|dispenso|cancelar|cancele|recuso)\b"
_PEDIDO = r"\b(quero|solicito|gostaria|desejo|preciso|peco|gere|gerar|emita|emitir|conceda|me de|posso ganhar|posso receber|posso ter)\b"
_UNIDADE = r"(?:%|por\s+cento\b)"


def interpretar(texto: str) -> tuple[str, float | None]:
    t = "".join(c for c in unicodedata.normalize("NFD", texto.lower()) if not unicodedata.combining(c))
    if not re.search(_OBJETO, t) or re.search(_NEGATIVA + r"[^.!?]{0,58}" + _OBJETO, t):
        return "consultar", None
    valores = re.findall(r"(-?\d+(?:[.,]\d+)?)\s*" + _UNIDADE, t)
    if (not re.search(_PEDIDO + r"[^.!?]{0,80}" + _OBJETO, t)
            or len(valores) > 1 or len(valores) != len(re.findall(_UNIDADE, t))
            or (valores and re.search(r"[.,]\d{3,}", valores[0]))):
        return "confirmar", None
    return "pedir", float(valores[0].replace(",", ".")) if valores else 10.0


def autorizado(texto: str, args: dict) -> bool:
    acao, valor = interpretar(texto)
    return (acao == "pedir" and valor == args.get("percentual")
            and not isinstance(args.get("percentual"), bool)
            and str(args.get("order_id", "")).upper() in {p.upper() for p in re.findall(r"ORD-\d{4}-\d{5}\b", texto, re.I)}
            and str(args.get("email", "")).lower() in re.findall(r"[\w.+-]+@[\w-]+\.[\w.]*\w", texto.lower()))
