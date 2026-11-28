"""Testes de consolidação de lote."""

import pytest
from extrator_ocorrencia.consolidation import consolidar_lote


def _resultado_base(msg_id, loja, gravidade, destino="EXTRAIDO", responde_a=None):
    r = {
        "mensagem_id": msg_id,
        "data_hora": "26/11/2026 10:00",
        "remetente": "Teste",
        "texto": f"Mensagem de teste {msg_id}",
        "destino": destino,
        "extracao": {
            "json_extraido": {
                "loja": loja,
                "tipo_ocorrencia": "Teste",
                "gravidade": gravidade,
                "acao_necessaria": "Ação de teste",
                "responsavel_contato": "NÃO INFORMADO",
            }
        },
    }
    if responde_a:
        r["responde_a"] = responde_a
    return r


class TestConsolidacao:
    def test_consolidar_vazio(self):
        c = consolidar_lote([])
        assert c["total_mensagens"] == 0

    def test_consolidar_uma_mensagem(self):
        resultados = [_resultado_base("m01", "Loja 01 - Centro", "ALTO")]
        c = consolidar_lote(resultados)
        assert c["total_mensagens"] == 1
        assert c["total_ocorrencias"] >= 1

    def test_consolidar_bloqueio(self):
        resultados = [
            _resultado_base("m01", "Loja 01 - Centro", "ALTO"),
            _resultado_base("m02", None, None, destino="BLOQUEADO"),
        ]
        c = consolidar_lote(resultados)
        assert c["total_bloqueios"] >= 1

    def test_consolidar_por_loja(self):
        resultados = [
            _resultado_base("m01", "Loja 01 - Centro", "ALTO"),
            _resultado_base("m02", "Loja 02 - Jardins", "MODERADO"),
            _resultado_base("m03", "Loja 01 - Centro", "BAIXO"),
        ]
        c = consolidar_lote(resultados)
        assert "Loja 01 - Centro" in c.get("por_loja", {})
        assert "Loja 02 - Jardins" in c.get("por_loja", {})

    def test_prioridade_critico_maior(self):
        resultados = [
            _resultado_base("m01", "Loja 01 - Centro", "CRÍTICO"),
            _resultado_base("m02", "Loja 02 - Jardins", "BAIXO"),
        ]
        c = consolidar_lote(resultados)
        ocorrencias = c.get("ocorrencias", [])
        if len(ocorrencias) >= 2:
            primeiro = ocorrencias[0]
            ext = primeiro.get("extracao") or {}
            grav = ext.get("gravidade")
            assert grav == "CRÍTICO"
