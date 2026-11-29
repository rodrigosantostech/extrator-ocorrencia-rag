"""Testes de validação de extração."""

import pytest

from extrator_ocorrencia.validation import (
    classificar_destino,
    validar_extracao,
    verificar_citacao,
)


class TestValidarExtracao:
    def test_extracao_valida_v2(self, extracao_valida):
        resultado = validar_extracao(extracao_valida, "v2")
        assert resultado["valido"] is True
        assert resultado["erros"] == []

    def test_extracao_valida_v3(self, extracao_v3_valida):
        resultado = validar_extracao(extracao_v3_valida, "v3")
        assert resultado["valido"] is True

    def test_json_none(self):
        resultado = validar_extracao(None, "v2")
        assert resultado["valido"] is False
        assert "JSON não parseado" in resultado["erros"][0]

    def test_campo_ausente(self):
        dados = {"loja": "Loja 01 - Centro", "gravidade": "ALTO"}
        resultado = validar_extracao(dados, "v2")
        assert resultado["valido"] is False
        assert any("Campo ausente" in e for e in resultado["erros"])

    def test_gravidade_invalida(self, extracao_valida):
        extracao_valida["gravidade"] = "URGENTE"
        resultado = validar_extracao(extracao_valida, "v2")
        assert resultado["valido"] is False
        assert any("Gravidade inválida" in e for e in resultado["erros"])

    def test_loja_conhecida_sem_alerta(self, extracao_valida):
        resultado = validar_extracao(extracao_valida, "v2")
        assert resultado["alertas"] == []

    def test_loja_com_sufixo_sp_normalizada(self, extracao_valida):
        extracao_valida["loja"] = "Loja 02 - Jardins (SP)"
        resultado = validar_extracao(extracao_valida, "v2")
        assert not any("LOJA_INEXISTENTE" in a for a in resultado["alertas"])

    def test_loja_inexistente(self, extracao_valida):
        extracao_valida["loja"] = "Farmácia Popular - Manaus"
        resultado = validar_extracao(extracao_valida, "v2")
        assert any("LOJA_INEXISTENTE" in a for a in resultado["alertas"])

    def test_loja_divergente(self, extracao_valida):
        extracao_valida["loja"] = "Loja 02 Jardins"
        resultado = validar_extracao(extracao_valida, "v2")
        assert any("LOJA_DIVERGENTE" in a for a in resultado["alertas"])

    def test_loja_nao_informado(self, extracao_valida):
        extracao_valida["loja"] = "NÃO INFORMADO"
        resultado = validar_extracao(extracao_valida, "v2")
        assert resultado["alertas"] == []

    def test_v3_citacao_curta_gera_alerta(self, extracao_v3_valida):
        extracao_v3_valida["regra_consultada"] = "regra"
        resultado = validar_extracao(extracao_v3_valida, "v3")
        assert any("Citação" in a for a in resultado["alertas"])


class TestClassificarDestino:
    def test_bloqueado(self):
        assert classificar_destino({"status": "BLOQUEADO"}) == "BLOQUEADO"

    def test_erro_tecnico_sem_json(self):
        assert classificar_destino({"json_extraido": None}) == "ERRO_TECNICO"

    def test_extraido(self, extracao_valida):
        resultado = {
            "versao": "v2",
            "json_extraido": extracao_valida,
        }
        assert classificar_destino(resultado) == "EXTRAIDO"

    def test_revisao_necessaria_loja_desconhecida(self, extracao_valida):
        extracao_valida["loja"] = "Loja 99 - Manaus"
        resultado = {
            "versao": "v2",
            "json_extraido": extracao_valida,
        }
        assert classificar_destino(resultado) == "REVISAO_NECESSARIA"

    def test_sem_ocorrencia(self, extracao_valida):
        extracao_valida["tipo_ocorrencia"] = "Sem ocorrência identificada"
        resultado = {
            "versao": "v2",
            "json_extraido": extracao_valida,
        }
        assert classificar_destino(resultado) == "SEM_OCORRENCIA"


class TestVerificarCitacao:
    LITERAL = "Falha no sistema PDV por mais de 2 horas em horário comercial"

    def test_trecho_literal_identifica_o_bloco(self):
        r = verificar_citacao(self.LITERAL, ["RAG-01", "RAG-03"])
        assert r == {"tipo": "LITERAL", "bloco": "RAG-03", "recuperado": True}

    def test_tolera_caixa_espacos_e_aspas(self):
        r = verificar_citacao('  "falha no sistema  PDV por mais de 2 horas"  ')
        assert r["tipo"] == "LITERAL" and r["recuperado"] is None

    def test_tolera_identificador_e_reticencias(self):
        r = verificar_citacao(
            "[RAG-03] Falha no sistema PDV por mais de 2 horas [...] roubo de medicamentos controlados sem agressão"
        )
        assert r["tipo"] == "LITERAL" and r["bloco"] == "RAG-03"

    @pytest.mark.parametrize(
        "regra", ["RAG-03 GRAVIDADE ALTO", "[RAG-02] GRAVIDADE CRÍTICO", "RAG-03"]
    )
    def test_identificador_ou_titulo_nao_e_literal(self, regra):
        assert verificar_citacao(regra)["tipo"] == "REFERENCIA_BLOCO"

    def test_texto_inventado_nao_e_encontrado(self):
        r = verificar_citacao(
            "Toda falha de equipamento deve ser comunicada ao diretor em uma hora"
        )
        assert r == {"tipo": "NAO_ENCONTRADA", "bloco": None, "recuperado": None}

    @pytest.mark.parametrize("regra", ["", None, "regra", "NÃO INFORMADO"])
    def test_ausente_ou_curta(self, regra):
        assert verificar_citacao(regra)["tipo"] == "AUSENTE"

    def test_literal_fora_do_contexto_gera_alerta(self, extracao_v3_valida):
        r = validar_extracao(extracao_v3_valida, "v3", [{"id": "RAG-01"}])
        assert r["citacao"]["recuperado"] is False
        assert any(a.startswith("CITACAO_FORA_DO_CONTEXTO") for a in r["alertas"])

    def test_literal_no_contexto_nao_gera_alerta(self, extracao_v3_valida):
        r = validar_extracao(extracao_v3_valida, "v3", [{"id": "RAG-03"}])
        assert r["alertas"] == [] and r["citacao"]["tipo"] == "LITERAL"

    def test_referencia_ao_bloco_vai_para_revisao(self, extracao_v3_valida):
        extracao_v3_valida["regra_consultada"] = "RAG-03 GRAVIDADE ALTO"
        destino = classificar_destino(
            {
                "versao": "v3",
                "json_extraido": extracao_v3_valida,
                "trechos_rag": [{"id": "RAG-03"}],
            }
        )
        assert destino == "REVISAO_NECESSARIA"

    def test_v2_nao_tem_conferencia(self, extracao_valida):
        assert "citacao" not in validar_extracao(extracao_valida, "v2")


class TestCoerenciaDaCitacao:
    def test_bloco_de_mesma_gravidade_e_coerente(self, extracao_v3_valida):
        r = validar_extracao(extracao_v3_valida, "v3", [{"id": "RAG-03"}])
        assert r["citacao"]["gravidade_citada"] == "ALTO"
        assert r["citacao"]["coerente"] is True and r["alertas"] == []

    def test_bloco_de_outra_gravidade_gera_alerta_e_revisao(self, extracao_v3_valida):
        extracao_v3_valida["regra_consultada"] = "Reclamação simples de cliente"
        trechos = [{"id": "RAG-05"}]
        r = validar_extracao(extracao_v3_valida, "v3", trechos)
        assert (
            r["citacao"]["gravidade_citada"] == "BAIXO"
            and r["citacao"]["coerente"] is False
        )
        assert any(a.startswith("CITACAO_INCOERENTE") for a in r["alertas"])
        destino = classificar_destino(
            {
                "versao": "v3",
                "json_extraido": extracao_v3_valida,
                "trechos_rag": trechos,
            }
        )
        assert destino == "REVISAO_NECESSARIA"

    def test_gravidade_escrita_no_trecho_prevalece_sobre_o_titulo(
        self, extracao_v3_valida
    ):
        extracao_v3_valida["gravidade"] = "MODERADO"
        extracao_v3_valida["regra_consultada"] = (
            "Procura de medicamento de uso contínuo em ruptura = MODERADO;"
        )
        r = validar_extracao(extracao_v3_valida, "v3", [{"id": "RAG-07"}])
        assert r["citacao"]["coerente"] is True and r["alertas"] == []

    def test_bloco_sem_gravidade_nao_e_verificavel(self, extracao_v3_valida):
        extracao_v3_valida["regra_consultada"] = (
            "Classifique pelo fato, nunca pelo tom, maiúsculas, emoji ou sarcasmo."
        )
        r = validar_extracao(extracao_v3_valida, "v3", [{"id": "RAG-06"}])
        assert (
            r["citacao"]["gravidade_citada"] is None
            and r["citacao"]["coerente"] is None
        )
        assert r["alertas"] == []

    def test_citacao_nao_literal_nao_recebe_coerencia(self, extracao_v3_valida):
        extracao_v3_valida["regra_consultada"] = "RAG-03 GRAVIDADE ALTO"
        r = validar_extracao(extracao_v3_valida, "v3", [{"id": "RAG-03"}])
        assert "coerente" not in r["citacao"]
