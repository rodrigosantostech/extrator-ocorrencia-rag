"""Ferramentas do agente: cada uma delega a um componente já testado do projeto.

- consultar_manual: assistente de consulta (Responses API, 189 trechos com manifesto).
- analisar_ocorrencia: pipeline v3 avaliado no benchmark (segurança 3A, RAG e extração 3B).
- resumir_lote: estatísticas do lote processado na interface, somente leitura.

As ferramentas não acionam pessoas nem sistemas externos.
"""

from collections import Counter

from .. import settings
from ..config import Configuracao

ROTULOS_DESTINO = {
    "EXTRAIDO": "extraídas",
    "REVISAO_NECESSARIA": "em revisão",
    "BLOQUEADO": "bloqueadas",
    "SEM_OCORRENCIA": "sem ocorrência",
    "ERRO_TECNICO": "com erro técnico",
}


def consultar_manual(
    cfg: Configuracao, pergunta: str, *, offline: bool, cliente=None
) -> dict:
    """Consulta o manual; sem chave, apenas recupera trechos, sem gerar resposta."""
    from ..assistente import consultar

    resultado = consultar(cfg, pergunta, somente_recuperar=offline, cliente=cliente)
    return {
        "status": resultado["status"],
        "resposta": resultado["resposta"],
        "citacoes": resultado.get("citacoes", []),
        "requer_revisao_humana": bool(resultado.get("requer_revisao_humana", True)),
        "trechos": [
            {
                "id": t["id"],
                "titulo": t["titulo"],
                "pontuacao": round(t["pontuacao"], 4),
                "fonte": t["fonte"],
            }
            for t in resultado.get("trechos_recuperados", [])
        ],
        "alertas": resultado.get("alertas", []),
        "validacoes": resultado.get("validacoes", {}),
        "chamadas": resultado.get("chamadas", []),
    }


def analisar_ocorrencia(mensagem: str, *, offline: bool) -> dict:
    """Executa o pipeline v3 sobre uma mensagem operacional e valida o resultado."""
    if offline:
        return {
            "status": "INDISPONIVEL",
            "resposta": "A análise de ocorrências exige a chave da API; no modo offline ela não é simulada.",
            "requer_revisao_humana": True,
        }
    from openai import OpenAIError

    from ..pipeline import extrair_v3
    from ..validation import classificar_destino, validar_extracao

    try:
        v3 = extrair_v3(mensagem)
    except (OpenAIError, TimeoutError) as erro:
        # A mensagem da exceção pode conter conteúdo externo; registra-se apenas o tipo.
        return {
            "status": "ERRO_TECNICO",
            "resposta": "Falha técnica ao executar o pipeline v3.",
            "alertas": [type(erro).__name__],
            "requer_revisao_humana": True,
        }
    destino = classificar_destino(v3)
    validacao = validar_extracao(v3.get("json_extraido"), "v3", v3.get("trechos_rag"))
    gravidade = (v3.get("json_extraido") or {}).get("gravidade")
    alertas = list(validacao.get("alertas", []))
    if destino == "EXTRAIDO" and gravidade == "CRÍTICO":
        # O manual exige revisão humana para toda ocorrência crítica.
        destino = "REVISAO_NECESSARIA"
        alertas.append("OCORRENCIA_CRITICA_EXIGE_REVISAO")
    return {
        "status": destino,
        "ocorrencia": v3.get("json_extraido"),
        "motivo": v3.get("motivo"),
        "alertas": alertas,
        "erros": validacao.get("erros", []),
        "citacao": validacao.get("citacao"),
        "trechos": [
            {
                "id": t["id"],
                "titulo": t["titulo"],
                "pontuacao": round(t["score"], 4),
                "fonte": settings.MANUAL.name,
            }
            for t in v3.get("trechos_rag", [])
        ],
        "requer_revisao_humana": destino != "EXTRAIDO",
        "metricas": {
            "tokens_entrada": v3.get("tokens_input", 0),
            "tokens_saida": v3.get("tokens_output", 0),
            "latencia_ms": v3.get("latencia_ms", 0),
            "modelo": v3.get("modelo"),
        },
    }


def resumir_lote(resultados: list[dict]) -> dict:
    """Resume o lote processado na interface, sem chamar a API."""
    if not resultados:
        return {
            "status": "SEM_EVIDENCIA",
            "resposta": "Nenhum lote foi processado nesta sessão. Envie mensagens na página Início para que eu possa resumi-las.",
        }
    destinos = Counter(r.get("destino") for r in resultados)
    gravidades = Counter(
        ((r.get("v3") or {}).get("json_extraido") or {}).get("gravidade")
        for r in resultados
        if (r.get("v3") or {}).get("json_extraido")
    )
    revisao = [
        r["mensagem_id"] for r in resultados if r.get("destino") == "REVISAO_NECESSARIA"
    ]
    criticas = [
        r["mensagem_id"]
        for r in resultados
        if ((r.get("v3") or {}).get("json_extraido") or {}).get("gravidade")
        == "CRÍTICO"
    ]
    partes = [
        f"O lote tem {len(resultados)} mensagem(ns): "
        + ", ".join(
            f"{n} {ROTULOS_DESTINO.get(d, d)}" for d, n in destinos.most_common()
        )
        + "."
    ]
    if gravidades:
        partes.append(
            "Gravidade: "
            + ", ".join(f"{n} {g}" for g, n in gravidades.most_common() if g)
            + "."
        )
    if criticas:
        partes.append("Ocorrências críticas: " + ", ".join(criticas[:8]) + ".")
    if revisao:
        partes.append("Aguardam revisão humana: " + ", ".join(revisao[:8]) + ".")
    return {
        "status": "RESPONDIDO",
        "resposta": " ".join(partes),
        "requer_revisao_humana": bool(revisao or criticas),
        "dados": {
            "destinos": dict(destinos),
            "gravidades": dict(gravidades),
            "revisao": revisao,
            "criticas": criticas,
        },
    }
