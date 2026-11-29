"""Consolidação de lote: associação de mensagens, priorização e score."""

from datetime import datetime, timedelta

JANELA_MINUTOS = 30

SCORES_BASE = {"CRÍTICO": 80, "ALTO": 55, "MODERADO": 30, "BAIXO": 10}
GRAVIDADE_ORDEM = {"CRÍTICO": 4, "ALTO": 3, "MODERADO": 2, "BAIXO": 1}


def calcular_score(gravidade: str) -> int:
    return SCORES_BASE.get(gravidade, 0)


def consolidar_lote(resultados: list[dict]) -> dict:
    """Consolida resultados de um lote de mensagens.

    Cada item em resultados deve ter: mensagem_id, data_hora, remetente, texto,
    e o resultado da extração (v3 preferencial).
    """
    ocorrencias: list[dict] = []
    grupos: dict[str, list[dict]] = {}
    revisao_humana: list[dict] = []

    for item in resultados:
        extracao = item.get("extracao", {})
        json_ext = extracao.get("json_extraido")
        destino = item.get("destino", "ERRO_TECNICO")
        msg_id = item.get("mensagem_id", "")
        responde_a = item.get("responde_a")

        ocorrencia = {
            "mensagem_id": msg_id,
            "data_hora": item.get("data_hora", ""),
            "remetente": item.get("remetente", ""),
            "texto_original": item.get("texto", ""),
            "destino": destino,
            "extracao": json_ext,
            "responde_a": responde_a,
        }

        if destino in ("BLOQUEADO", "ERRO_TECNICO", "SEM_OCORRENCIA"):
            ocorrencias.append(ocorrencia)
            continue

        if json_ext is None:
            ocorrencias.append(ocorrencia)
            continue

        loja = json_ext.get("loja", "NÃO INFORMADO")
        tipo = json_ext.get("tipo_ocorrencia", "")
        gravidade = json_ext.get("gravidade", "BAIXO")
        ocorrencia["score"] = calcular_score(gravidade)

        # Vínculo explícito
        if responde_a:
            ocorrencia["vinculo"] = "explicito"
            ocorrencia["vinculo_ref"] = responde_a
            revisao_humana.append(
                {
                    "mensagem_id": msg_id,
                    "motivo": "Atualização/complemento de ocorrência anterior",
                    "referencia": responde_a,
                }
            )
        else:
            # Vínculo candidato: mesma loja + mesmo tipo + janela de 30 min
            chave = f"{loja}|{tipo}".lower()
            vinculado = False
            if chave in grupos:
                for anterior in grupos[chave]:
                    if _dentro_janela(
                        anterior.get("data_hora", ""), ocorrencia["data_hora"]
                    ):
                        ocorrencia["vinculo"] = "candidato"
                        ocorrencia["vinculo_ref"] = anterior["mensagem_id"]
                        revisao_humana.append(
                            {
                                "mensagem_id": msg_id,
                                "motivo": "Possível duplicata (mesma loja, tipo e janela de 30min)",
                                "referencia": anterior["mensagem_id"],
                            }
                        )
                        vinculado = True
                        break
            if not vinculado:
                ocorrencia["vinculo"] = None
                grupos.setdefault(chave, []).append(ocorrencia)

        ocorrencias.append(ocorrencia)

    # Consolidado por loja
    por_loja: dict[str, list[dict]] = {}
    for oc in ocorrencias:
        ext = oc.get("extracao") or {}
        loja = ext.get("loja", "NÃO INFORMADO")
        por_loja.setdefault(loja, []).append(oc)

    # Ordenar por score/gravidade
    for loja_ocs in por_loja.values():
        loja_ocs.sort(
            key=lambda o: o.get("score", 0),
            reverse=True,
        )

    return {
        "total_mensagens": len(resultados),
        "total_ocorrencias": sum(1 for o in ocorrencias if o["destino"] == "EXTRAIDO"),
        "total_bloqueios": sum(1 for o in ocorrencias if o["destino"] == "BLOQUEADO"),
        "total_revisao": len(revisao_humana),
        "total_erros": sum(1 for o in ocorrencias if o["destino"] == "ERRO_TECNICO"),
        "total_sem_ocorrencia": sum(
            1 for o in ocorrencias if o["destino"] == "SEM_OCORRENCIA"
        ),
        "ocorrencias": ocorrencias,
        "por_loja": por_loja,
        "revisao_humana": revisao_humana,
    }


def _dentro_janela(dt1_str: str, dt2_str: str) -> bool:
    try:
        fmt = "%d/%m/%Y %H:%M"
        dt1 = datetime.strptime(dt1_str, fmt)
        dt2 = datetime.strptime(dt2_str, fmt)
        return abs(dt2 - dt1) <= timedelta(minutes=JANELA_MINUTOS)
    except (ValueError, TypeError):
        return False
