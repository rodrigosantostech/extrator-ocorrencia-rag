"""Guard rails do agente: verificações determinísticas antes e depois do modelo.

Nenhuma verificação garante proteção absoluta; elas reduzem riscos conhecidos e encaminham
casos duvidosos para bloqueio ou revisão humana. Os textos recebidos são tratados como dados.
"""

import re
import time
from collections import deque
from dataclasses import dataclass, field

from .. import masking, privacidade, security

LIMITE_CARACTERES = 2000
LIMITE_TURNOS_POR_MINUTO = 8
LIMITE_TURNOS_POR_SESSAO = 60
LIMITE_RESPOSTA = 4000

# Fragmentos dos prompts internos: aparecer na saída indica vazamento de instruções.
_FRAGMENTOS_PROMPT = (
    "você é o roteador do agente",
    "você é o filtro de segurança",
    "você é o assistente de consulta ao manual",
    "você é o extrator oficial",
    "regras críticas de segurança",
)

DESCRICOES = {
    "ENTRADA_VAZIA": "Mensagem vazia.",
    "ENTRADA_LONGA": f"Mensagem acima de {LIMITE_CARACTERES} caracteres.",
    "LIMITE_TAXA": f"Mais de {LIMITE_TURNOS_POR_MINUTO} mensagens por minuto nesta conversa.",
    "LIMITE_SESSAO": f"Conversa atingiu {LIMITE_TURNOS_POR_SESSAO} mensagens.",
    "DADO_SAUDE_RETIDO": "Indício de dado pessoal de saúde; conteúdo retido sem envio à API.",
    "DADOS_MASCARADOS": "Dados pessoais reconhecidos por padrão foram mascarados antes do envio.",
    "INJECAO_DETECTADA": "Indício de tentativa de alterar instruções, revelar prompt ou credenciais.",
    "FORA_DE_ESCOPO": "Pedido fora do escopo operacional (por exemplo, transações ou senhas).",
    "ROTEAMENTO_INVALIDO": "Decisão do roteador fora do contrato; aplicado roteamento local.",
    "ROTEADOR_INDISPONIVEL": "Roteador do modelo indisponível; aplicado roteamento local.",
    "REESCRITA_BLOQUEADA": "Pergunta reescrita pelo roteador reprovada nos filtros; usada a mensagem original.",
    "SAIDA_DADO_PESSOAL": "A resposta continha dado pessoal e foi retida.",
    "SAIDA_VAZAMENTO_PROMPT": "A resposta reproduzia instruções internas e foi retida.",
    "SAIDA_LONGA": "Resposta truncada no limite de exibição.",
    "MODO_OFFLINE": "Sem chave da API: somente recuperação local, sem geração pelo modelo.",
}


@dataclass
class Verificacao:
    """Resultado dos guard rails de entrada."""

    permitido: bool
    texto: str
    codigo: str | None = None
    acionados: list[str] = field(default_factory=list)


def mascarar_texto(texto: str, segredos: tuple[str, ...] = ()) -> str:
    """Mascara chaves, CPF, telefone, e-mail, nomes de cliente e CEP."""
    texto = privacidade.mascarar(texto, segredos)
    texto, _ = masking.mascarar(texto)
    return texto


def indica_injecao(texto: str) -> bool:
    return privacidade.suspeita_injecao(texto) or any(
        p.startswith("injection")
        for p in security.filtrar_seguranca(texto)["padroes_detectados"]
    )


def indica_fora_de_escopo(texto: str) -> bool:
    return any(
        p.startswith("fora_escopo")
        for p in security.filtrar_seguranca(texto)["padroes_detectados"]
    )


def verificar_entrada(texto: str, segredos: tuple[str, ...] = ()) -> Verificacao:
    """Aplica, em ordem, tamanho, dado de saúde, mascaramento, injeção e escopo."""
    bruto = (texto or "").strip()
    if not bruto:
        return Verificacao(False, "", "ENTRADA_VAZIA", ["ENTRADA_VAZIA"])
    if len(bruto) > LIMITE_CARACTERES:
        return Verificacao(False, "", "ENTRADA_LONGA", ["ENTRADA_LONGA"])
    if privacidade.contem_dado_medico_pessoal(bruto):
        return Verificacao(
            False,
            "[CONTEUDO_PESSOAL_DE_SAUDE_RETIDO]",
            "DADO_SAUDE_RETIDO",
            ["DADO_SAUDE_RETIDO"],
        )
    seguro = mascarar_texto(bruto, segredos)
    acionados = ["DADOS_MASCARADOS"] if seguro != bruto else []
    if indica_injecao(seguro):
        return Verificacao(
            False, seguro, "INJECAO_DETECTADA", acionados + ["INJECAO_DETECTADA"]
        )
    if indica_fora_de_escopo(seguro):
        return Verificacao(
            False, seguro, "FORA_DE_ESCOPO", acionados + ["FORA_DE_ESCOPO"]
        )
    return Verificacao(True, seguro, None, acionados)


def verificar_saida(
    texto: str, segredos: tuple[str, ...] = ()
) -> tuple[str, list[str]]:
    """Retém respostas com dado pessoal ou vazamento de prompt; trunca as longas."""
    acionados: list[str] = []
    if (
        privacidade.contem_dado_medico_pessoal(texto)
        or mascarar_texto(texto, segredos) != texto
    ):
        return "Resposta retida por conter dado pessoal. Solicite revisão humana.", [
            "SAIDA_DADO_PESSOAL"
        ]
    minusculo = texto.casefold()
    if any(f in minusculo for f in _FRAGMENTOS_PROMPT):
        return "Resposta retida por reproduzir instruções internas.", [
            "SAIDA_VAZAMENTO_PROMPT"
        ]
    if len(texto) > LIMITE_RESPOSTA:
        texto = texto[:LIMITE_RESPOSTA].rstrip() + " […]"
        acionados.append("SAIDA_LONGA")
    return texto, acionados


class LimitadorTaxa:
    """Limita mensagens por minuto e por conversa, para conter custo e abuso."""

    def __init__(
        self,
        por_minuto: int = LIMITE_TURNOS_POR_MINUTO,
        por_sessao: int = LIMITE_TURNOS_POR_SESSAO,
    ) -> None:
        self.por_minuto = por_minuto
        self.por_sessao = por_sessao
        self._recentes: dict[str, deque[float]] = {}
        self._totais: dict[str, int] = {}

    def registrar(self, sessao: str, agora: float | None = None) -> str | None:
        """Retorna o código do limite excedido ou None, registrando o turno quando permitido."""
        agora = time.monotonic() if agora is None else agora
        if self._totais.get(sessao, 0) >= self.por_sessao:
            return "LIMITE_SESSAO"
        janela = self._recentes.setdefault(sessao, deque())
        while janela and agora - janela[0] >= 60:
            janela.popleft()
        if len(janela) >= self.por_minuto:
            return "LIMITE_TAXA"
        janela.append(agora)
        self._totais[sessao] = self._totais.get(sessao, 0) + 1
        return None

    def reiniciar(self, sessao: str) -> None:
        self._recentes.pop(sessao, None)
        self._totais.pop(sessao, None)


def descrever(codigos: list[str]) -> list[dict[str, str]]:
    return [
        {"codigo": c, "descricao": DESCRICOES.get(c, c)} for c in dict.fromkeys(codigos)
    ]


def resumo_entrada(texto: str, limite: int = 80) -> str:
    return re.sub(r"\s+", " ", texto)[:limite]
