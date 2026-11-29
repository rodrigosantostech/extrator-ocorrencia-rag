"""Mascaramento de dados sensíveis antes de envio à API e nos logs."""

import re

_PADROES: list[tuple[str, str, str]] = [
    (r"\b\d{3}\.\d{3}\.\d{3}-\d{2}\b", "[CPF_MASCARADO]", "CPF"),
    (r"\b\d{11}\b", "[CPF_MASCARADO]", "CPF sem pontuação"),
    (r"\b(?:\+55\s?)?\(?\d{2}\)?\s?\d{4,5}-?\d{4}\b", "[TEL_MASCARADO]", "telefone"),
    (
        r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b",
        "[EMAIL_MASCARADO]",
        "e-mail",
    ),
    (r"\b\d{5}-?\d{3}\b", "[CEP_MASCARADO]", "CEP"),
]


def mascarar(texto: str) -> tuple[str, list[dict[str, str]]]:
    """Retorna (texto_mascarado, lista_de_substituicoes)."""
    substituicoes: list[dict[str, str]] = []
    resultado = texto
    for padrao, mascara, tipo in _PADROES:
        for match in re.finditer(padrao, resultado):
            substituicoes.append(
                {"tipo": tipo, "original_hash": str(hash(match.group()))}
            )
        resultado = re.sub(padrao, mascara, resultado)
    return resultado, substituicoes
