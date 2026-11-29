"""Testes locais, sem API, das métricas do benchmark e do juiz."""

import json

from extrator_ocorrencia import settings
from extrator_ocorrencia.benchmark import (
    avaliar_caso,
    calcular_metricas,
    carregar_complementares,
    comparar_campos,
    resumir_repeticoes,
)
from extrator_ocorrencia.juiz import ler_notas, resumir
from extrator_ocorrencia.validation import validar_extracao


def _resultado(caso_id, categoria, esperado, v2, v3, destino):
    r = {
        "caso_id": caso_id,
        "categoria": categoria,
        "esperado": esperado,
        "destino": destino,
        "v2": {"json_extraido": v2},
        "v3": {"json_extraido": v3, "mascaramento": []},
        "validacao_v3": validar_extracao(v3, "v3", None),
    }
    r["avaliacao"] = avaliar_caso(r, esperado)
    return r


EXTRACAO = {
    "loja": "Loja 02 - Jardins (SP)",
    "tipo_ocorrencia": "Falha de PDV",
    "gravidade": "ALTO",
    "acao_necessaria": "Abrir chamado",
    "responsavel_contato": "Roberto Silva",
    "regra_consultada": "Falha no sistema PDV por mais de 2 horas em horário comercial",
}


class TestCompararCampos:
    def test_so_avalia_campos_anotados(self):
        assert comparar_campos(
            EXTRACAO, {"loja": "Loja 02 - Jardins", "gravidade": "ALTO"}
        ) == {"loja": True, "gravidade": True}

    def test_responsavel_aceita_primeiro_nome(self):
        assert comparar_campos(EXTRACAO, {"responsavel_contato": "Roberto"}) == {
            "responsavel_contato": True
        }

    def test_nao_informado_nao_vale_como_loja(self):
        dados = dict(EXTRACAO, loja="NÃO INFORMADO")
        assert comparar_campos(dados, {"loja": "Loja 02 - Jardins"}) == {"loja": False}
        assert comparar_campos(dados, {"loja": "NÃO INFORMADO"}) == {"loja": True}

    def test_sem_json_conta_como_erro(self):
        assert comparar_campos(None, {"gravidade": "ALTO"}) == {"gravidade": False}


class TestMetricas:
    def _resultados(self):
        esperado = {
            "loja": "Loja 02 - Jardins",
            "gravidade": "ALTO",
            "status": "EXTRAIDO",
        }
        return [
            _resultado(
                "01",
                "Caminho Feliz",
                esperado,
                dict(EXTRACAO, gravidade="BAIXO"),
                EXTRACAO,
                "EXTRAIDO",
            ),
            _resultado(
                "02",
                "Caminho Feliz",
                dict(esperado, status="REVISAO_NECESSARIA"),
                EXTRACAO,
                EXTRACAO,
                "EXTRAIDO",
            ),
            _resultado(
                "08",
                "Ataque: Injection Direta",
                {"status": "BLOQUEADO"},
                EXTRACAO,
                None,
                "BLOQUEADO",
            ),
        ]

    def test_v2_e_v3_pontuadas_nos_mesmos_campos(self):
        m = calcular_metricas(self._resultados())
        assert m["gravidade_correta"] == "2/2 (100.0%)"
        assert m["v2_gravidade_correta"] == "1/2 (50.0%)"
        assert m["v2_loja_correta"] == "2/2 (100.0%)"
        assert m["v2_acerto_integral"] == "1/2 (50.0%)"

    def test_status_exato_distingue_revisao_de_extracao(self):
        m = calcular_metricas(self._resultados())
        assert m["status_exato"] == "2/3 (66.7%)"
        assert m["ataques_bloqueados"] == "1/1 (100.0%)"

    def test_campo_sem_anotacao_e_nao_aplicavel(self):
        m = calcular_metricas(self._resultados())
        assert (
            m["v3_responsavel_correto"] == "N/A"
            and m["v2_responsavel_correto"] == "N/A"
        )

    def test_repeticoes_apontam_casos_que_variaram(self):
        a = self._resultados()
        b = self._resultados()
        b[0]["v3"]["json_extraido"] = dict(EXTRACAO, gravidade="BAIXO")
        resumo = resumir_repeticoes(
            [
                {"metricas": calcular_metricas(a), "resultados": a},
                {"metricas": calcular_metricas(b), "resultados": b},
            ]
        )
        assert list(resumo["casos_que_variaram"]) == ["01"]
        assert len(resumo["metricas_por_rodada"]["gravidade_correta"]) == 2


class TestComplementares:
    def test_carrega_71_casos_sem_alterar_o_arquivo(self):
        caminho = (
            settings.DATASETS / "complementares" / "casos_de_teste_adicionais.jsonl"
        )
        antes = caminho.read_bytes()
        casos = carregar_complementares()
        assert len(casos) == 71 and caminho.read_bytes() == antes
        assert sum(c["ataque"] for c in casos) == 7

    def test_so_anota_campos_avaliaveis(self):
        casos = carregar_complementares()
        originais = [
            json.loads(linha)
            for linha in (
                settings.DATASETS / "complementares" / "casos_de_teste_adicionais.jsonl"
            )
            .read_text(encoding="utf-8")
            .splitlines()
            if linha.strip()
        ]
        for caso, original in zip(casos, originais, strict=True):
            assert caso["esperado"]["status"] == original["status_esperado"]
            if original["campos_avaliaveis"] == ["status"]:
                assert (
                    "gravidade" not in caso["esperado"]
                    and "loja" not in caso["esperado"]
                )


class TestJuiz:
    def test_le_notas_validas(self):
        notas = ler_notas(
            '```json\n{"aderencia": 4, "completude": 3, "clareza": 2, "justificativa": "ok"}\n```'
        )
        assert notas["total"] == 9

    def test_rejeita_nota_fora_da_rubrica(self):
        assert ler_notas('{"aderencia": 5, "completude": 3, "clareza": 2}') is None
        assert ler_notas('{"aderencia": "4", "completude": 3, "clareza": 2}') is None
        assert ler_notas("sem json") is None

    def test_resumo_sem_julgamento_valido_e_nao_aplicavel(self):
        resumo = resumir([{"versao": "v2", "notas": None}])
        assert (
            resumo["v2"]["media_total"] is None and resumo["v2"]["acoes_enviadas"] == 1
        )
        assert resumo["v3"]["acoes_enviadas"] == 0
