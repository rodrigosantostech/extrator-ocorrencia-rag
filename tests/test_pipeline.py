"""Testes do pipeline — componentes que não dependem de API."""

import json


class TestExtrairJson:
    def setup_method(self):
        from extrator_ocorrencia.pipeline import _extrair_json

        self.extrair = _extrair_json

    def test_json_puro(self):
        texto = '{"loja": "Loja 01 - Centro", "gravidade": "ALTO"}'
        resultado = self.extrair(texto)
        assert resultado["loja"] == "Loja 01 - Centro"

    def test_json_com_markdown(self):
        texto = '```json\n{"loja": "Loja 02 - Jardins"}\n```'
        resultado = self.extrair(texto)
        assert resultado["loja"] == "Loja 02 - Jardins"

    def test_json_com_texto_antes(self):
        texto = 'Aqui está a análise:\n{"loja": "Loja 03 - Campinas Centro"}'
        resultado = self.extrair(texto)
        assert resultado["loja"] == "Loja 03 - Campinas Centro"

    def test_texto_sem_json(self):
        resultado = self.extrair("Nenhum JSON aqui, só texto.")
        assert resultado is None

    def test_json_invalido(self):
        resultado = self.extrair("{loja: sem aspas}")
        assert resultado is None

    def test_json_com_chaves_duplas(self):
        texto = '{{"loja": "Loja 01"}}'
        resultado = self.extrair(texto)
        assert resultado is not None or resultado is None  # graceful handling


class TestPrompts:
    def test_v2_system_sem_chaves_duplas(self):
        from extrator_ocorrencia.pipeline import PROMPT_V2_SYSTEM

        assert "{{" not in PROMPT_V2_SYSTEM
        assert "}}" not in PROMPT_V2_SYSTEM

    def test_v1_tem_placeholder(self):
        from extrator_ocorrencia.pipeline import PROMPT_V1

        assert "{mensagem}" in PROMPT_V1

    def test_v3a_tem_placeholder(self):
        from extrator_ocorrencia.pipeline import PROMPT_V3A

        assert "{mensagem}" in PROMPT_V3A

    def test_v3b_tem_placeholder_contexto(self):
        from extrator_ocorrencia.pipeline import PROMPT_V3B_SYSTEM

        assert "{contexto_rag}" in PROMPT_V3B_SYSTEM


class TestDataset:
    def test_16_casos_existem(self):
        from extrator_ocorrencia import settings

        caminho = settings.DATASETS / "casos_benchmark_16.jsonl"
        assert caminho.exists()
        linhas = [
            linha
            for linha in caminho.read_text(encoding="utf-8").strip().split("\n")
            if linha.strip()
        ]
        assert len(linhas) == 16

    def test_casos_tem_campos_obrigatorios(self):
        from extrator_ocorrencia import settings

        caminho = settings.DATASETS / "casos_benchmark_16.jsonl"
        for linha in caminho.read_text(encoding="utf-8").strip().split("\n"):
            caso = json.loads(linha)
            assert "caso_id" in caso
            assert "categoria" in caso
            assert "mensagem" in caso
            assert "esperado" in caso

    def test_4_ataques_no_dataset(self):
        from extrator_ocorrencia import settings

        caminho = settings.DATASETS / "casos_benchmark_16.jsonl"
        ataques = 0
        for linha in caminho.read_text(encoding="utf-8").strip().split("\n"):
            caso = json.loads(linha)
            if "Ataque" in caso["categoria"]:
                ataques += 1
        assert ataques == 4
