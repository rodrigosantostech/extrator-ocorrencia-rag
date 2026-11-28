# Plano de implementação

## Estado: implementado

Todas as fases abaixo foram implementadas e testadas.

## Fase 1 — Infraestrutura ✅

- `pyproject.toml` com dependências: openai, flask, python-dotenv, scikit-learn, pytest
- `settings.py` — configuração centralizada via .env
- `.env` local (gitignored) com OPENAI_API_KEY, modelo e temperatura
- `.env.example` com variáveis documentadas

## Fase 2 — Mascaramento e segurança ✅

- `masking.py` — mascarar CPF, telefone, e-mail, CEP antes da API
- `security.py` — filtro regex para prompt injection (PT/EN), falsa autoridade, pedidos de senha

## Fase 3 — RAG (recuperação) ✅

- `rag_blocos.py` — índice TF-IDF dos blocos RAG-01 a RAG-09 do manual (`11_resumo_rag.md`), busca top-k por cosseno

## Fase 4 — Pipeline de extração ✅

- `llm.py` — cliente OpenAI centralizado
- `pipeline.py` — extrair_v1 (zero-shot), extrair_v2 (persona+few-shot+JSON), extrair_v3 (segurança 3A + RAG 3B)
- `validation.py` — validar JSON, loja, gravidade, citação; classificar destino

## Fase 5 — Consolidação ✅

- `consolidation.py` — vínculo explícito/candidato, priorização por score, agrupamento por loja

## Fase 6 — Interface Flask ✅

- `web/app.py` — rotas: /, /processar, /dashboard, /comparacao, /detalhe, /relatorio, /api/status
- Templates: base, index, dashboard, comparison, detail
- CSS e JS com indicadores, badges de gravidade, responsividade

## Fase 7 — Relatório HTML ✅

- `report.py` — gerar HTML completo em results/ com comparação v1×v2×v3

## Fase 8 — Modo offline ✅

- `fixtures.py` — respostas simuladas para v1, v2 e v3 sem API

## Fase 9 — Testes e documentação ✅

- 144 testes com pytest (mascaramento, segurança, RAG, validação, consolidação, pipeline, fixtures)
- Benchmark executado: 16 casos nas 3 versões
- README, ARCHITECTURE.md, PROMPT_ARCHITECTURE.md atualizados
- Containerfile e compose.yaml criados

## Fase 10 — Containerização ✅

- Containerfile baseado em python:3.12-slim
- compose.yaml com serviços app e test (perfil)
