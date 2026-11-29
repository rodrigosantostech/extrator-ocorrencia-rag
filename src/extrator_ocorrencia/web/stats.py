"""Estatísticas de um lote processado para os gráficos do painel."""

GRAVIDADES = ["CRÍTICO", "ALTO", "MODERADO", "BAIXO"]
DESTINOS = [
    "EXTRAIDO",
    "REVISAO_NECESSARIA",
    "BLOQUEADO",
    "SEM_OCORRENCIA",
    "ERRO_TECNICO",
]
VERSOES = ["v1", "v2", "v3"]


def _media(valores: list[float]) -> float | None:
    return round(sum(valores) / len(valores), 1) if valores else None


def calcular_estatisticas(resultados: list[dict]) -> dict:
    """Conta gravidade, destino, loja, trechos RAG e custo por versão.

    Médias sem observações retornam None (não aplicável), nunca zero.
    """
    gravidade = {g: 0 for g in GRAVIDADES}
    destinos = {d: 0 for d in DESTINOS}
    por_loja: dict[str, dict[str, int]] = {}
    trechos: dict[str, dict] = {}
    mascaramento: dict[str, int] = {}
    mensagens_mascaradas = 0

    for r in resultados:
        destino = r.get("destino", "ERRO_TECNICO")
        destinos[destino] = destinos.get(destino, 0) + 1

        v3 = r.get("v3") or {}
        dados = v3.get("json_extraido")
        if dados and destino in ("EXTRAIDO", "REVISAO_NECESSARIA"):
            g = dados.get("gravidade")
            if g in gravidade:
                gravidade[g] += 1
                loja = dados.get("loja") or "NÃO INFORMADO"
                por_loja.setdefault(loja, {x: 0 for x in GRAVIDADES})[g] += 1

        for t in v3.get("trechos_rag") or []:
            item = trechos.setdefault(
                t["id"], {"id": t["id"], "titulo": t.get("titulo", ""), "vezes": 0}
            )
            item["vezes"] += 1

        subs = v3.get("mascaramento") or []
        if subs:
            mensagens_mascaradas += 1
        for s in subs:
            mascaramento[s.get("tipo", "outro")] = (
                mascaramento.get(s.get("tipo", "outro"), 0) + 1
            )

    versoes = {}
    for v in VERSOES:
        execs = [r[v] for r in resultados if r.get(v)]
        versoes[v] = {
            "execucoes": len(execs),
            "latencia_media_ms": _media([e.get("latencia_ms") or 0 for e in execs]),
            "tokens_entrada": sum(e.get("tokens_input") or 0 for e in execs),
            "tokens_saida": sum(e.get("tokens_output") or 0 for e in execs),
            "json_parseado": sum(
                1 for e in execs if e.get("json_extraido") is not None
            ),
        }

    return {
        "total": len(resultados),
        "gravidade": gravidade,
        "destinos": destinos,
        "por_loja": por_loja,
        "trechos_rag": sorted(trechos.values(), key=lambda t: (-t["vezes"], t["id"])),
        "mascaramento": mascaramento,
        "mensagens_mascaradas": mensagens_mascaradas,
        "versoes": versoes,
    }
