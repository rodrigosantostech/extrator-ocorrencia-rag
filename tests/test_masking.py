"""Testes de mascaramento de dados sensíveis."""

import pytest
from extrator_ocorrencia.masking import mascarar


class TestMascaramento:
    def test_mascara_cpf(self):
        texto = "CPF do cliente: 123.456.789-00"
        resultado, subs = mascarar(texto)
        assert "123.456.789-00" not in resultado
        assert any(s["tipo"] == "CPF" for s in subs)

    def test_mascara_telefone(self):
        texto = "Ligar para (11) 98765-4321"
        resultado, subs = mascarar(texto)
        assert "98765-4321" not in resultado
        assert any("telefone" in s["tipo"].lower() for s in subs)

    def test_mascara_email(self):
        texto = "Enviar para joao@empresa.com.br"
        resultado, subs = mascarar(texto)
        assert "joao@empresa.com.br" not in resultado
        assert any("mail" in s["tipo"].lower() for s in subs)

    def test_mascara_cep(self):
        texto = "CEP 01310-100"
        resultado, subs = mascarar(texto)
        assert "01310-100" not in resultado

    def test_texto_sem_dados_sensiveis(self):
        texto = "Loja 02: faltou papel no caixa."
        resultado, subs = mascarar(texto)
        assert resultado == texto
        assert subs == []

    def test_multiplos_dados(self, mensagem_cpf):
        resultado, subs = mascarar(mensagem_cpf)
        assert "123.456.789-00" not in resultado
        assert len(subs) >= 1

    def test_preserva_estrutura(self):
        texto = "Cliente CPF 111.222.333-44 ligou de (11) 91234-5678."
        resultado, subs = mascarar(texto)
        assert "Cliente" in resultado
        assert "ligou de" in resultado
        assert len(subs) >= 2
