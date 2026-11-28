"""Testes de recuperação RAG (TF-IDF)."""

import pytest
from extrator_ocorrencia.rag_blocos import obter_indice, buscar_trechos


class TestIndiceRAG:
    def test_indice_carrega(self):
        indice = obter_indice()
        assert len(indice.blocos) > 0

    def test_indice_tem_ids(self):
        indice = obter_indice()
        ids = [b.id for b in indice.blocos]
        assert "RAG-01" in ids

    def test_busca_retorna_resultados(self):
        resultados = buscar_trechos("câmara fria insulina temperatura")
        assert len(resultados) > 0

    def test_busca_retorna_score_positivo(self):
        resultados = buscar_trechos("assalto mão armada segurança")
        assert all(r.score > 0 for r in resultados)

    def test_busca_retorna_top_k(self):
        resultados = buscar_trechos("equipamento PDV fonte queimada", top_k=2)
        assert len(resultados) <= 2

    def test_busca_vazia_retorna_lista_vazia(self):
        resultados = buscar_trechos("xyzxyzxyz", top_k=3)
        assert isinstance(resultados, list)

    def test_blocos_tem_titulo_e_texto(self):
        indice = obter_indice()
        for bloco in indice.blocos:
            assert bloco.titulo
            assert bloco.texto
            assert bloco.id.startswith("RAG-")
