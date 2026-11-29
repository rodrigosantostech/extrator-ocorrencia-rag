"""Testes da interface web em modo offline (sem API)."""

import json

import pytest

from extrator_ocorrencia import settings
from extrator_ocorrencia.web import app as web
from extrator_ocorrencia.web.stats import calcular_estatisticas

LOTE = (
    "25/11/2026 08:30 - Mariana Costa: Loja 01 Centro: câmara das insulinas parou\n"
    "25/11/2026 09:10 - Roberto Silva: Loja 02 Jardins: CPF 123.456.789-00 do cliente\n"
)


@pytest.fixture
def cliente(monkeypatch):
    monkeypatch.setattr(settings, "MODO_OFFLINE", True)
    monkeypatch.setattr(web, "_resultados_sessao", [])
    monkeypatch.setattr(web, "_consolidado_sessao", None)
    return web.app.test_client()


def _resultado(destino, gravidade=None, loja=None, trechos=()):
    dados = {"gravidade": gravidade, "loja": loja} if gravidade else None
    base = {
        "json_extraido": dados,
        "latencia_ms": 100.0,
        "tokens_input": 10,
        "tokens_output": 5,
    }
    return {
        "destino": destino,
        "v1": {**base, "json_extraido": None},
        "v2": base,
        "v3": {**base, "trechos_rag": list(trechos), "mascaramento": []},
    }


def test_estatisticas_contam_gravidade_destino_e_loja():
    est = calcular_estatisticas(
        [
            _resultado(
                "EXTRAIDO",
                "CRÍTICO",
                "Loja 01 - Centro",
                [{"id": "RAG-02", "titulo": "CRÍTICO", "score": 0.5}],
            ),
            _resultado("REVISAO_NECESSARIA", "ALTO", "Loja 01 - Centro"),
            _resultado("BLOQUEADO"),
        ]
    )
    assert est["gravidade"] == {"CRÍTICO": 1, "ALTO": 1, "MODERADO": 0, "BAIXO": 0}
    assert est["destinos"]["BLOQUEADO"] == 1
    assert est["por_loja"]["Loja 01 - Centro"]["ALTO"] == 1
    assert est["trechos_rag"][0] == {"id": "RAG-02", "titulo": "CRÍTICO", "vezes": 1}
    assert est["versoes"]["v1"]["json_parseado"] == 0
    assert est["versoes"]["v2"]["json_parseado"] == 2


def test_estatisticas_sem_execucao_nao_viram_zero():
    est = calcular_estatisticas([])
    assert est["versoes"]["v3"]["latencia_media_ms"] is None


def test_paginas_vazias_respondem(cliente):
    assert cliente.get("/").status_code == 200
    assert cliente.get("/dashboard").status_code == 200
    assert cliente.get("/comparacao").status_code == 200
    assert cliente.get("/relatorio").status_code == 400
    assert cliente.get("/detalhe/MSG-0001").status_code == 404


def test_fluxo_emite_progresso_e_preenche_paginas(cliente):
    resp = cliente.post("/processar/fluxo", data={"texto": LOTE})
    eventos = [json.loads(linha) for linha in resp.get_data(as_text=True).splitlines()]
    assert [e["tipo"] for e in eventos] == ["inicio", "progresso", "progresso", "fim"]
    assert eventos[-1]["resumo"]["total_mensagens"] == 2

    for rota in ("/dashboard", "/comparacao", "/detalhe/MSG-0002"):
        pagina = cliente.get(rota)
        assert pagina.status_code == 200
        html = pagina.get_data(as_text=True)
        assert "123.456.789-00" not in html
    assert "[CPF_MASCARADO]" in cliente.get("/detalhe/MSG-0002").get_data(as_text=True)


def test_fluxo_sem_mensagens_retorna_400(cliente):
    assert cliente.post("/processar/fluxo", data={}).status_code == 400


def test_falha_no_processamento_vira_erro_tecnico(cliente, monkeypatch):
    def falhar(msg):
        raise RuntimeError("falha simulada")

    monkeypatch.setattr(web, "_processar_mensagem", falhar)
    resp = cliente.post("/processar", data={"texto": "Loja 01: teste"})
    assert resp.status_code == 200
    assert resp.get_json()["resultados"][0]["destino"] == "ERRO_TECNICO"
    assert cliente.get("/dashboard").status_code == 200
    assert cliente.get("/detalhe/MSG-0001").status_code == 200
