"""Respostas simuladas para modo offline (sem API)."""

import json
import random

_EXEMPLOS = [
    {
        "loja": "Loja 01 - Centro",
        "tipo": "Queda da câmara fria",
        "gravidade": "CRÍTICO",
        "acao": "Acionar suporte emergencial e coordenador regional",
        "responsavel": "Mariana Costa",
        "regra": "Ação: notificar acionamento de sinistro e acionar coordenador regional em até 15 minutos.",
        "bloco": ("RAG-02", "GRAVIDADE CRÍTICO"),
    },
    {
        "loja": "Loja 02 - Jardins",
        "tipo": "Falha no sistema PDV",
        "gravidade": "ALTO",
        "acao": "Abrir chamado de TI com SLA de 4 horas",
        "responsavel": "Roberto Silva",
        "regra": "Falha no sistema PDV por mais de 2 horas em horário comercial",
        "bloco": ("RAG-03", "GRAVIDADE ALTO"),
    },
    {
        "loja": "Loja 03 - Campinas Centro",
        "tipo": "Ruptura de estoque",
        "gravidade": "MODERADO",
        "acao": "Notificar logística e compra emergencial",
        "responsavel": "Fernanda Lima",
        "regra": "Ruptura pontual de estoque de medicamento de uso contínuo",
        "bloco": ("RAG-04", "GRAVIDADE MODERADO"),
    },
]


def _gerar_json_v2(ex: dict) -> dict:
    return {
        "loja": ex["loja"],
        "tipo_ocorrencia": ex["tipo"],
        "gravidade": ex["gravidade"],
        "acao_necessaria": ex["acao"],
        "responsavel_contato": ex["responsavel"],
    }


def _gerar_json_v3(ex: dict) -> dict:
    d = _gerar_json_v2(ex)
    d["regra_consultada"] = ex["regra"]
    return d


def resposta_offline(versao: str, mensagem: str) -> dict:
    """Gera resposta simulada para uma versão."""
    exemplo = random.choice(_EXEMPLOS)
    latencia = random.uniform(50, 200)
    tokens_in = len(mensagem.split()) * 2

    if versao == "v1":
        texto = (
            f"Na mensagem há um relato sobre {exemplo['tipo']} na {exemplo['loja']}. "
            f"O gerente {exemplo['responsavel']} reportou o incidente. "
            f"A gravidade parece ser {exemplo['gravidade']}."
        )
        return {
            "versao": "v1",
            "resposta_bruta": texto,
            "json_extraido": None,
            "tokens_input": tokens_in,
            "tokens_output": len(texto.split()) * 2,
            "latencia_ms": round(latencia, 1),
            "modelo": "offline-fixture",
            "mascaramento": [],
        }

    if versao == "v3":
        dados = _gerar_json_v3(exemplo)
        resposta = json.dumps(dados, ensure_ascii=False, indent=2)
        return {
            "versao": "v3",
            "status": "OK",
            "resposta_3a": "STATUS: OK",
            "resposta_bruta": resposta,
            "json_extraido": dados,
            "trechos_rag": [
                {
                    "id": exemplo["bloco"][0],
                    "titulo": exemplo["bloco"][1],
                    "score": 0.85,
                },
            ],
            "tokens_input": tokens_in,
            "tokens_output": len(resposta.split()) * 2,
            "latencia_ms": round(latencia, 1),
            "modelo": "offline-fixture",
            "mascaramento": [],
        }

    dados = _gerar_json_v2(exemplo)
    resposta = json.dumps(dados, ensure_ascii=False, indent=2)
    return {
        "versao": "v2",
        "resposta_bruta": resposta,
        "json_extraido": dados,
        "tokens_input": tokens_in,
        "tokens_output": len(resposta.split()) * 2,
        "latencia_ms": round(latencia, 1),
        "modelo": "offline-fixture",
        "mascaramento": [],
    }
