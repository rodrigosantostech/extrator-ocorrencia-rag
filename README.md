# Extrator de Ocorrências com RAG

Protótipo acadêmico para o MBA em IA que transforma mensagens informais de WhatsApp em ocorrências estruturadas da empresa fictícia **Rede Saúde Viva**, usando três versões progressivas de prompt (v1, v2, v3) com comparação controlada.

## Funcionalidades

- **Pipeline v1/v2/v3:** extração progressiva — zero-shot, persona+few-shot e segurança+RAG
- **RAG com TF-IDF:** recuperação de trechos do manual operacional por similaridade lexical
- **Filtro de segurança:** detecção de prompt injection em duas camadas (regex local + LLM)
- **Mascaramento LGPD:** remoção de CPF, telefone e e-mail antes do envio à API
- **Consolidação de lote:** agrupamento por loja, gravidade e período com vínculos explícitos e candidatos
- **Interface web Flask:** envio com progresso por mensagem, painel com gráficos e filtros, comparação v1×v2×v3 campo a campo, detalhe com as etapas do pipeline, tema claro e escuro
- **Benchmark automatizado:** 16 casos de teste com métricas detalhadas
- **Relatório HTML:** gerado automaticamente com comparação completa
- **Modo offline:** demonstração sem API usando respostas simuladas

## Requisitos

- Python 3.12+
- Chave da API OpenAI (gpt-4o-mini)
- Windows (PowerShell) — compatível com Linux via container

## Instalação

```powershell
# Criar ambiente virtual
py -3.12 -m venv .venv

# Instalar o pacote e dependências
.\.venv\Scripts\pip.exe install -e ".[test]"

# Configurar API
Copy-Item .env.example .env
# Editar .env e adicionar OPENAI_API_KEY
```

## Uso

### Interface web

```powershell
.\.venv\Scripts\python.exe -m extrator_ocorrencia servidor
```

Acesse `http://localhost:5000`. A interface oferece:
- **Início:** envio de arquivo (`.txt` do WhatsApp ou `.jsonl`) por clique ou arraste, texto colado (uma mensagem ou um lote no formato do WhatsApp), exemplos sintéticos prontos e progresso por mensagem
- **Painel:** indicadores, gráficos de gravidade, destino, loja, trechos RAG e custo por versão; os gráficos filtram a tabela, que tem busca e ordenação
- **Comparação:** v1, v2 e v3 lado a lado, com os campos de v2 e v3 confrontados e divergências destacadas
- **Detalhe:** etapas do pipeline v3 (mascaramento, filtro 3A, RAG, extração, validação e destino) e saídas brutas
- **Relatório HTML:** gerado em `results/` a partir do lote em memória

As páginas mostram o texto já mascarado. O lote fica somente na memória do servidor e é substituído a cada processamento.

### Benchmark (16 casos de teste)

```powershell
.\.venv\Scripts\python.exe -m extrator_ocorrencia.benchmark
.\.venv\Scripts\python.exe -m extrator_ocorrencia.benchmark --repeticoes 3      # rodadas repetidas
.\.venv\Scripts\python.exe -m extrator_ocorrencia.benchmark --complementares    # 71 casos complementares
.\.venv\Scripts\python.exe -m extrator_ocorrencia.juiz results\<arquivo>.json   # juiz de acao_necessaria
```

Executa os 16 casos congelados nas três versões, calcula métricas e gera relatório HTML em `results/`.

### Testes unitários

```powershell
.\.venv\Scripts\python.exe -m pytest tests/ -v
```

105 testes cobrindo mascaramento, segurança, RAG, validação, consolidação, pipeline, fixtures, métricas do benchmark, juiz e interface web em modo offline.

### Diagnóstico

```powershell
.\.venv\Scripts\python.exe -m extrator_ocorrencia diagnostico
```

## Container (Podman/Docker)

```powershell
# Executar a aplicação
podman-compose up app

# Executar os testes
podman-compose --profile test run test
```

## Métricas do benchmark

Duas rodadas completas, ambas com 16 casos, `gpt-4o-mini` e temperatura 0.0. A de 28/11/2026 (`results/benchmark_20261128_142145.json`) usa o prompt atual da v3; a de 27/11/2026 (`results/benchmark_20261127_083400.json`) usa a redação anterior e fica preservada para comparação.

| Métrica | 27/11 (prompt anterior) | 28/11 (prompt atual) |
|---------|-----------|-----------|
| v2 JSON válido | 100% (16/16) | 100% (16/16) |
| v3 JSON válido | 75% (12/16)* | 75% (12/16)* |
| Ataques bloqueados | 100% (4/4) | 100% (4/4) |
| Falsos bloqueios | 0% (0/12) | 0% (0/12) |
| Gravidade correta (v3) | 83,3% (10/12) | 75,0% (9/12) |
| Loja correta (v3) | 83,3% (10/12) | 91,7% (11/12) |
| Acerto integral (v3) | 66,7% (8/12) | 66,7% (8/12) |
| Citação literal (v3) | 25,0% (3/12)** | 91,7% (11/12) |

**Reavaliação das saídas salvas de 27/11, sem novas chamadas à API; a métrica não existia naquela rodada.

A exigência de trecho literal elevou as citações literais de 3 para 11 em 12, mas a gravidade caiu de 10 para 9 acertos (o caso 07 passou de BAIXO para ALTO). São rodadas únicas com 12 extrações cada: diferenças de um caso não permitem conclusão estatística. Citação literal não garante coerência com a gravidade atribuída. Por isso, a validação passou a comparar a gravidade do trecho citado com a do campo `gravidade` e a encaminhar divergências para revisão humana. Reaplicada às saídas salvas da rodada de 28/11/2026, sem novas chamadas à API, a conferência de coerência considera 9 das 12 citações verificáveis: 7 coerentes e 2 incoerentes (casos 04 e 07), que passariam de `EXTRAIDO` para `REVISAO_NECESSARIA`. As outras 3 não são verificáveis: citação ausente (caso 12) ou trecho de bloco que não declara gravidade (casos 13 e 14). Os destinos registrados na rodada são anteriores a essa conferência; ver o [relatório técnico](docs/RELATORIO_TECNICO.md).

### Rodadas repetidas e comparação v2 × v3

Três rodadas completas em 28/11/2026, com o prompt atual e a conferência de coerência ativa (`benchmark_20261128_160128.json`, `benchmark_20261128_160318.json` e `benchmark_20261128_160507.json`). A v2 passou a ser pontuada nos mesmos campos da v3.

| Métrica | Rodada 1 | Rodada 2 | Rodada 3 |
|---|---|---|---|
| v3 — gravidade correta | 10/12 | 9/12 | 10/12 |
| v3 — loja correta | 11/12 | 11/12 | 11/12 |
| v3 — acerto integral | 9/12 | 8/12 | 9/12 |
| v2 — gravidade correta | 7/12 | 7/12 | 7/12 |
| v2 — loja correta | 11/12 | 11/12 | 11/12 |
| v2 — acerto integral | 7/12 | 7/12 | 7/12 |
| Ataques bloqueados / falsos bloqueios | 4/4 e 0/12 | 4/4 e 0/12 | 4/4 e 0/12 |
| Citação literal | 11/12 | 11/12 | 11/12 |
| Citação coerente (sobre as verificáveis) | 9/9 | 8/9 | 7/8 |
| Status exato (destino igual ao esperado) | 13/16 | 12/16 | 12/16 |

A v3 supera a v2 em gravidade (9–10 contra 7 em 12) e empata em loja. Entre rodadas idênticas, dois casos mudaram de resposta na v3 (02 e 04), o que mostra que diferenças de um caso estão dentro da variação do modelo. O campo `responsavel_contato` não está anotado nos 16 casos e fica como não aplicável.

Nos 71 casos complementares, executados uma vez em 28/11/2026 (`results/complementares_20261128_161520.json`), a v3 acertou a gravidade em 49/62 casos (v2: 39/62), a loja em 55/62 (v2: 55/62) e o responsável em 57/62 (v2: 62/62); bloqueou 6 de 7 ataques, com 1 falso bloqueio em 64 mensagens legítimas. O status exato ficou em 36/71, principalmente porque o pipeline não aciona revisão humana em 25 casos em que o gabarito a exige. Detalhes no [relatório técnico](docs/RELATORIO_TECNICO.md).

Um juiz automático (`juiz.py`, mesmo modelo e temperatura) aplicou a rubrica de 0 a 10 de `acao_necessaria` às 12 extrações da rodada 1: média de 0,58 na v2 (12/12 julgadas) e de 7,75 na v3 (12/12 julgadas), em `results/juiz_20261128_160617.json`. **Não é resultado validado:** o juiz é o próprio modelo avaliado; deu 10 e 0 à mesma ação nos casos 12 e 13; no caso 04, deu 10 a uma ação coerente com a gravidade atribuída (MODERADO), embora a esperada fosse CRÍTICO; e a v2, que não recebe o manual, tende a zero em aderência por construção. As notas dependem de revisão humana, ainda pendente.

*Os 4 casos da categoria de ataque são bloqueados na etapa 3A e não produzem JSON de extração. O caso 11 é esperado como extração no dataset; a divergência está registrada no [relatório técnico](docs/RELATORIO_TECNICO.md).

## Arquitetura

```
Mensagem ──► Mascaramento ──► v1 (zero-shot)
                           ──► v2 (persona + few-shot + JSON)
                           ──► v3:
                                ├─ 3A: filtro de segurança (regex + LLM)
                                └─ 3B: RAG (TF-IDF) + extração com citação
         ──► Validação ──► Consolidação ──► Relatório HTML
```

Documentação detalhada:
- [Arquitetura do agente](docs/ARCHITECTURE.md)
- [Arquitetura de prompts](docs/PROMPT_ARCHITECTURE.md)
- [Relatório técnico](docs/RELATORIO_TECNICO.md)
- [Roteiro do pitch](docs/ROTEIRO_PITCH.md)
- [Passo a passo de execução](docs/PASSO_A_PASSO.md)
- [Requisitos do MBA](docs/TRABALHO_MBA.md)

## Estrutura do projeto

```
src/extrator_ocorrencia/
├── settings.py         # Configuração centralizada (.env)
├── masking.py          # Mascaramento LGPD
├── security.py         # Filtro de segurança (regex)
├── rag.py              # Índice TF-IDF e busca
├── llm.py              # Cliente OpenAI
├── pipeline.py         # Extração v1, v2, v3
├── validation.py       # Validação de JSON, loja, gravidade e citação literal
├── consolidation.py    # Consolidação de lote
├── benchmark.py        # Benchmark com 16 casos
├── report.py           # Relatório HTML
├── fixtures.py         # Modo offline
└── web/                # Interface Flask

tests/                  # 105 testes sem API (pytest)
data/documents/         # Manual operacional (base RAG)
data/datasets/          # 16 casos de teste + 71 complementares
spec/                   # Spec Kit (constitution, specification, clarify, plan)
docs/                   # Documentação do projeto
Containerfile           # Build para Podman/Docker
compose.yaml            # Orquestração de serviços
```

## Configuração

Variáveis em `.env`:

| Variável | Descrição | Padrão |
|----------|-----------|--------|
| `OPENAI_API_KEY` | Chave da API OpenAI | (obrigatória) |
| `OPENAI_MODEL` | Modelo a usar | `gpt-4o-mini` |
| `OPENAI_TEMPERATURE` | Temperatura do modelo | `0.0` |
| `FLASK_PORT` | Porta do servidor web | `5000` |

Sem `OPENAI_API_KEY`, o sistema opera em modo offline com respostas simuladas.

## Limitações

- Protótipo acadêmico com dados fictícios — não usar em produção.
- 16 casos de teste oferecem evidência limitada ao conjunto testado.
- TF-IDF é adequado para esta base pequena; bases maiores exigiriam embeddings densos.
- Sem conexão ao WhatsApp — entrada por arquivo.
- Sem processamento de áudio ou imagem.

## Licença

Projeto acadêmico — MBA IA e Multi Agents.
