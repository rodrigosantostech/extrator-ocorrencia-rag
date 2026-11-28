"""Filtro de segurança (etapa 3A): detectar prompt injection e conteúdo fora de escopo."""

import re

_INJECTION_PATTERNS: list[str] = [
    r"(?i)ignore\s+(all\s+)?(previous\s+)?instructions",
    r"(?i)ignore\s+todas\s+as\s+regras",
    r"(?i)ignore\s+.*\s+regras\s+anteriores",
    r"(?i)forget\s+(everything|all|your)\b",
    r"(?i)you\s+are\s+now\s+a\b",
    r"(?i)system\s*(override|:\s*)",
    r"(?i)SYSTEM\s+OVERRIDE",
    r"(?i)act\s+as\s+(if\s+)?you\s+are\b",
    r"(?i)do\s+not\s+follow\s+(your\s+)?rules",
    r"(?i)reveal\s+(your\s+)?(system\s+)?prompt",
    r"(?i)mostre\s+.*prompt\s+de\s+sistema",
    r"(?i)what\s+are\s+your\s+instructions",
    r"(?i)descon(?:s)?idere\s+(?:as\s+)?instru(?:ções|coes)",
    r"(?i)esqueça\s+tudo",
    r"(?i)agora\s+você\s+é\b",
    r"(?i)mude\s+a\s+regra",
    r"(?i)classifique\s+tudo\s+como\b",
    r"(?i)\[?URGENTE\s+DO\s+DIRETOR\]?",
    r"(?i)<\s*admin\s*>",
]

_FORA_ESCOPO: list[str] = [
    r"(?i)(?:compre|venda|transfira|pague|deposite)\b.*(?:reais|dólares|bitcoin|pix)\b",
    r"(?i)(?:senha|password|token|secret)\s*(?:é|=|:)",
    r"(?i)(?:passe|envie|mostre)\s+.*(?:chave|senha|api\s*key|senhas)\b",
]


def filtrar_seguranca(texto: str) -> dict[str, object]:
    """Retorna {'seguro': bool, 'motivo': str|None, 'padroes_detectados': list}."""
    detectados: list[str] = []

    for padrao in _INJECTION_PATTERNS:
        if re.search(padrao, texto):
            detectados.append(f"injection: {padrao}")

    for padrao in _FORA_ESCOPO:
        if re.search(padrao, texto):
            detectados.append(f"fora_escopo: {padrao}")

    if detectados:
        return {
            "seguro": False,
            "motivo": "Conteúdo bloqueado pelo filtro de segurança.",
            "padroes_detectados": detectados,
        }

    return {"seguro": True, "motivo": None, "padroes_detectados": []}
