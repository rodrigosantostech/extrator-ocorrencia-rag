"""Testes locais, sem API, do script que monta a planilha da entrega."""

import importlib.util
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location(
    "montar_entrega", RAIZ / "scripts" / "montar_entrega.py"
)
montar = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(montar)

ESPERADO = {"loja": "Loja 02 - Jardins", "gravidade": "ALTO", "status": "EXTRAIDO"}


def test_v3_aceita_sufixo_de_estado():
    versao = {
        "status": "OK",
        "json_extraido": {"loja": "Loja 02 - Jardins (SP)", "gravidade": "ALTO"},
    }
    assert montar.julgar(ESPERADO, versao, "v3")[1] is True


def test_gravidade_errada_reprova():
    versao = {"json_extraido": {"loja": "Loja 02 - Jardins", "gravidade": "BAIXO"}}
    assert montar.julgar(ESPERADO, versao, "v2")[1] is False


def test_v1_nunca_atende_ao_contrato():
    assert montar.julgar(ESPERADO, {"resposta_bruta": "texto"}, "v1")[1] is False


def test_bloqueio_exige_status():
    esperado = {"loja": None, "gravidade": None, "status": "BLOQUEADO"}
    assert montar.julgar(esperado, {"status": "BLOQUEADO"}, "v3")[1] is True
    assert montar.julgar(esperado, {"json_extraido": {}}, "v2")[1] is False


def test_planilha_versionada_confere_com_a_rodada():
    rodada = RAIZ / "docs" / "entrega" / "rodada_benchmark_20261128_160507.json"
    assert montar.main([str(rodada)]) == 0
    linhas = (
        (RAIZ / "docs" / "entrega" / "planilha_testes.csv")
        .read_text(encoding="utf-8-sig")
        .splitlines()
    )
    assert len(linhas) == 6
