"""Agente conversacional da Rede Saúde Viva.

Conversa sobre o manual operacional e as ocorrências, com guard rails de entrada e saída,
memória curta por sessão, uma ferramenta por turno e auditoria de cada turno.
"""

from .memoria import MemoriaConversas
from .orquestrador import responder

__all__ = ["MemoriaConversas", "responder"]
