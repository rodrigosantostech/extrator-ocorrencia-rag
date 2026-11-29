"""Memória curta e efêmera das conversas, somente em memória do processo.

Guarda apenas texto já mascarado e respostas já validadas. Conversas expiram por inatividade,
e o número de conversas é limitado para evitar crescimento indefinido.
"""

import time
from collections import OrderedDict, deque
from dataclasses import dataclass, field

TURNOS_NO_CONTEXTO = 6
TURNOS_GUARDADOS = 40
EXPIRACAO_SEGUNDOS = 2 * 60 * 60
MAXIMO_CONVERSAS = 200
LIMITE_TEXTO_CONTEXTO = 600


@dataclass
class Conversa:
    criada: float
    atualizada: float
    turnos: deque = field(default_factory=lambda: deque(maxlen=TURNOS_GUARDADOS))


class MemoriaConversas:
    def __init__(
        self, expiracao: float = EXPIRACAO_SEGUNDOS, maximo: int = MAXIMO_CONVERSAS
    ) -> None:
        self.expiracao = expiracao
        self.maximo = maximo
        self._conversas: OrderedDict[str, Conversa] = OrderedDict()

    def _limpar(self, agora: float) -> None:
        for chave in [
            k
            for k, c in self._conversas.items()
            if agora - c.atualizada > self.expiracao
        ]:
            del self._conversas[chave]
        while len(self._conversas) > self.maximo:
            self._conversas.popitem(last=False)

    def obter(self, sessao: str, agora: float | None = None) -> Conversa:
        agora = time.monotonic() if agora is None else agora
        self._limpar(agora)
        conversa = self._conversas.get(sessao)
        if conversa is None:
            conversa = Conversa(criada=agora, atualizada=agora)
            self._conversas[sessao] = conversa
            self._limpar(agora)
        self._conversas.move_to_end(sessao)
        return conversa

    def registrar(self, sessao: str, turno: dict, agora: float | None = None) -> None:
        agora = time.monotonic() if agora is None else agora
        conversa = self.obter(sessao, agora)
        conversa.turnos.append(turno)
        conversa.atualizada = agora

    def turnos(self, sessao: str) -> list[dict]:
        conversa = self._conversas.get(sessao)
        return list(conversa.turnos) if conversa else []

    def contexto(self, sessao: str) -> list[dict[str, str]]:
        """Últimos turnos válidos, como dados para o roteador (nunca como instruções)."""
        contexto = []
        for turno in self.turnos(sessao)[-TURNOS_NO_CONTEXTO:]:
            if turno.get("status") in {"BLOQUEADO", "LIMITE_EXCEDIDO", "ERRO_TECNICO"}:
                continue
            contexto.append(
                {"papel": "usuario", "texto": turno["entrada"][:LIMITE_TEXTO_CONTEXTO]}
            )
            contexto.append(
                {"papel": "agente", "texto": turno["resposta"][:LIMITE_TEXTO_CONTEXTO]}
            )
        return contexto

    def reiniciar(self, sessao: str) -> None:
        self._conversas.pop(sessao, None)

    def __len__(self) -> int:
        return len(self._conversas)
