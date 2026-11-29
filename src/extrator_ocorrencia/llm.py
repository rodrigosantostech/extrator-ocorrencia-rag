"""Cliente OpenAI centralizado."""

import time

from openai import OpenAI

from . import settings


def _cliente() -> OpenAI:
    return OpenAI(api_key=settings.OPENAI_API_KEY)


def chamar(
    mensagens: list[dict[str, str]],
    modelo: str | None = None,
    temperatura: float | None = None,
) -> dict:
    """Chama a API e retorna {'resposta': str, 'tokens_input': int, 'tokens_output': int, 'latencia_ms': float}."""
    modelo = modelo or settings.OPENAI_MODEL
    temperatura = (
        temperatura if temperatura is not None else settings.OPENAI_TEMPERATURE
    )

    inicio = time.perf_counter()
    resposta = _cliente().chat.completions.create(
        model=modelo,
        messages=mensagens,
        temperature=temperatura,
    )
    latencia = (time.perf_counter() - inicio) * 1000

    escolha = resposta.choices[0].message.content or ""
    uso = resposta.usage
    return {
        "resposta": escolha,
        "tokens_input": uso.prompt_tokens if uso else 0,
        "tokens_output": uso.completion_tokens if uso else 0,
        "latencia_ms": round(latencia, 1),
        "modelo": modelo,
    }
