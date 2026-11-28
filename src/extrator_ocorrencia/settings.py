"""Configuração centralizada: modelo, parâmetros e caminhos."""

import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

OPENAI_API_KEY: str = os.getenv("OPENAI_API_KEY", "")
# Modelo do pipeline v1/v2/v3, do benchmark e da interface web. Separado de OPENAI_MODEL,
# que pertence aos comandos `extrair` e `consultar` (config.py, Responses API).
OPENAI_MODEL: str = os.getenv("OPENAI_MODEL_PIPELINE", "gpt-4o-mini")
OPENAI_TEMPERATURE: float = float(os.getenv("OPENAI_TEMPERATURE", "0.0"))
FLASK_PORT: int = int(os.getenv("FLASK_PORT", "5000"))

RAIZ: Path = Path(__file__).resolve().parents[2]
DOCUMENTOS: Path = RAIZ / "data" / "documents"
MANUAL: Path = DOCUMENTOS / "manual_v2026_3" / "11_resumo_rag.md"
DATASETS: Path = RAIZ / "data" / "datasets"
RESULTADOS: Path = RAIZ / "results"

RAG_TOP_K: int = 3

LOJAS: dict[str, dict[str, str]] = {
    "Loja 01 - Centro": {"gerente": "Mariana Costa"},
    "Loja 02 - Jardins": {"gerente": "Roberto Silva"},
    "Loja 03 - Campinas Centro": {"gerente": "Fernanda Lima"},
    "Loja 04 - Santos Praia": {"gerente": "Carlos Prado"},
}

NOMES_LOJAS: set[str] = set(LOJAS.keys())

MODO_OFFLINE: bool = not OPENAI_API_KEY
