"""Testes do modo offline (fixtures)."""

import json
import pytest
from extrator_ocorrencia.fixtures import resposta_offline


class TestFixtures:
    def test_v1_retorna_texto(self):
        resultado = resposta_offline("v1", "Loja 01: faltou energia.")
        assert "resposta_bruta" in resultado
        assert len(resultado["resposta_bruta"]) > 0

    def test_v2_retorna_json_valido(self):
        resultado = resposta_offline("v2", "Loja 02: PDV quebrou.")
        texto = resultado["resposta_bruta"]
        dados = json.loads(texto)
        assert "loja" in dados
        assert "gravidade" in dados

    def test_v3_retorna_json_valido(self):
        resultado = resposta_offline("v3", "Loja 03: acabou medicamento.")
        texto = resultado["resposta_bruta"]
        dados = json.loads(texto)
        assert "loja" in dados
        assert "regra_consultada" in dados

    def test_resposta_tem_campos_meta(self):
        resultado = resposta_offline("v1", "teste")
        assert "tokens_input" in resultado
        assert "tokens_output" in resultado
        assert "latencia_ms" in resultado
        assert "modelo" in resultado
