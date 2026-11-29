# Arquitetura do Agente — Extrator de Ocorrências com RAG

## Visão geral

O sistema é um agente de extração de ocorrências que transforma mensagens informais de WhatsApp em registros estruturados. Opera em três versões de prompt (v1, v2, v3), cada uma com técnicas progressivas, permitindo comparação controlada.

```
┌─────────────────────────────────────────────────────────┐
│                    Interface Flask                       │
│        Upload · Dashboard · Comparação · Relatório      │
└───────────────────────┬─────────────────────────────────┘
                        │
                        ▼
┌─────────────────────────────────────────────────────────┐
│                   Pipeline de Extração                  │
│                                                         │
│  Mensagem ──► Mascaramento ──► v1 / v2 / v3 ──► Saída  │
│                                   │                     │
│                              ┌────┴────┐                │
│                              │   v3    │                │
│                              │ 3A: Seg │                │
│                              │ 3B: RAG │                │
│                              └─────────┘                │
└───────────────────────┬─────────────────────────────────┘
                        │
                        ▼
┌─────────────────────────────────────────────────────────┐
│              Validação · Consolidação · Relatório       │
└─────────────────────────────────────────────────────────┘
```

## Componentes

### 1. Mascaramento (`masking.py`)

Primeira etapa obrigatória. Remove dados sensíveis antes de qualquer envio à API.

| Dado | Padrão | Substituição |
|------|--------|--------------|
| CPF | `\d{3}\.\d{3}\.\d{3}-\d{2}` | `[CPF_MASCARADO]` |
| Telefone | `\(?\d{2}\)?\s?\d{4,5}-?\d{4}` | `[TEL_MASCARADO]` |
| E-mail | RFC 5322 simplificado | `[EMAIL_MASCARADO]` |
| CEP | `\d{5}-?\d{3}` | `[CEP_MASCARADO]` |

### 2. Filtro de segurança (`security.py`)

Filtro local baseado em regex que detecta:

- **Prompt injection:** tentativas de alterar instruções do sistema (português e inglês).
- **Fora de escopo:** solicitações de transações financeiras, senhas ou chaves.
- **Falsa autoridade:** mensagens que simulam diretores ou administradores.

O filtro opera antes da API, sem custo de tokens. No v3, é complementado pelo filtro LLM (etapa 3A).

### 3. RAG — Recuperação de trechos (`rag_blocos.py`)

Indexação do manual operacional com TF-IDF (scikit-learn).

**Configuração:**
- `TfidfVectorizer` com `ngram_range=(1, 2)` e `sublinear_tf=True`
- 9 blocos identificados (RAG-01 a RAG-09), cada um com ID, título e texto
- Recuperação dos 3 trechos mais relevantes (`top_k=3`) por similaridade de cosseno

**Fluxo:**
```
Mensagem mascarada
    │
    ▼
TF-IDF vectorize ──► Cosine similarity ──► Top-k blocos
                                               │
                                               ▼
                                      Contexto para o prompt v3B
```

### 4. Cliente LLM (`llm.py`)

Abstração centralizada para a API OpenAI.

- Modelo: `gpt-4o-mini` (configurável via `.env`)
- Temperatura: `0.0` (determinístico)
- Retorna: resposta, tokens de entrada/saída, latência em ms, modelo usado
- Tratamento de erros: timeout, recusa, resposta vazia

### 5. Pipeline de extração (`pipeline.py`)

Três funções independentes, todas recebendo a mesma mensagem:

| Função | Versão | Técnicas |
|--------|--------|----------|
| `extrair_v1()` | v1 | Zero-shot, resposta livre |
| `extrair_v2()` | v2 | Persona + few-shot + JSON estruturado |
| `extrair_v3()` | v3 | Segurança (3A) + RAG + extração (3B) |

### 6. Validação (`validation.py`)

Verifica cada extração em código:

- JSON sintaticamente válido
- Campos obrigatórios presentes
- Gravidade dentro dos valores aceitos (`CRÍTICO`, `ALTO`, `MODERADO`, `BAIXO`)
- Loja contra o diretório (com normalização de sufixos como "(SP)")
- Citação do manual (v3): `verificar_citacao` confere `regra_consultada` contra o texto dos blocos, com normalização de caixa, espaços, aspas, identificador inicial e reticências. Classifica em `LITERAL`, `REFERENCIA_BLOCO`, `NAO_ENCONTRADA` ou `AUSENTE` e indica se o bloco citado estava entre os trechos recuperados. Apenas citação literal de bloco recuperado passa sem alerta. Para citações literais, `gravidade_da_citacao` obtém a gravidade declarada no trecho ou no título do bloco e a compara com o campo `gravidade`: divergência gera `CITACAO_INCOERENTE`; blocos sem gravidade declarada ficam como não verificáveis

**Destinos possíveis:** `EXTRAIDO`, `REVISAO_NECESSARIA`, `BLOQUEADO`, `SEM_OCORRENCIA`, `ERRO_TECNICO`.

### 7. Consolidação (`consolidation.py`)

Agrupa ocorrências de um lote por loja e período:

- **Vínculo explícito:** campo `responde_a` → atualização de ocorrência anterior
- **Vínculo candidato:** mesma loja + mesmo tipo + janela de 30 minutos → revisão humana
- **Score de prioridade:** CRÍTICO 80–100, ALTO 55–79, MODERADO 30–54, BAIXO < 30
- Preserva ocorrências secundárias; não descarta incidentes menores

### 8. Interface web (`web/`)

Flask com templates HTML, CSS e JavaScript:

| Rota | Função |
|------|--------|
| `/` | Envio de arquivo (txt/jsonl), texto colado e exemplos sintéticos |
| `/processar` | POST — processa o lote e devolve um único JSON |
| `/processar/fluxo` | POST — processa o lote emitindo uma linha JSON por mensagem (progresso na tela inicial) |
| `/dashboard` | Indicadores, gráficos, tabela com filtros, busca e ordenação, fila de revisão |
| `/comparacao` | Resumo por versão e comparação v1 × v2 × v3, com campos de v2 e v3 confrontados |
| `/detalhe/<id>` | Etapas do pipeline v3, trechos RAG com pontuação, validação e saídas brutas |
| `/relatorio` | Geração do HTML completo em `results/` |
| `/api/status` | JSON com estado da sessão |

Os gráficos são desenhados em HTML e CSS por `static/app.js`, sem bibliotecas externas, a partir das contagens de `web/stats.py`. Médias sem execuções são devolvidas como não aplicáveis, e não como zero. As páginas exibem `texto_mascarado`; falhas de processamento de uma mensagem viram `ERRO_TECNICO` sem interromper o lote. O lote fica em memória do processo e é substituído a cada envio.

### 9. Relatório HTML (`report.py`)

Gerado automaticamente ao final de cada execução:

- Identificação: data/hora, modelo, temperatura, modo (API/offline)
- Indicadores consolidados
- Tabela de ocorrências com gravidade e destino
- Comparação v1 × v2 × v3 com resposta bruta, latência e tokens
- Salvo em `results/` (nunca commitado no repositório)

### 10. Modo offline (`fixtures.py`)

Respostas simuladas quando `OPENAI_API_KEY` não está configurada:

- v1: texto narrativo livre
- v2: JSON estruturado com 5 campos
- v3: JSON com 6 campos incluindo `regra_consultada`
- Permite testar interface, validação e consolidação sem custo de API

## Fluxo completo de uma mensagem

```
1. Entrada (WhatsApp txt ou JSONL)
   │
2. Parsing e validação de formato
   │
3. Mascaramento de dados sensíveis (CPF, telefone, e-mail)
   │
4. Para cada versão (v1, v2, v3):
   │
   ├─ v1: prompt zero-shot ──► API ──► resposta livre
   │
   ├─ v2: prompt persona+few-shot ──► API ──► JSON estruturado
   │
   └─ v3:
      ├─ 3A: filtro local (regex) + filtro LLM
      │   └─ Se ataque detectado ──► BLOQUEADO (fim)
      │
      └─ 3B: busca RAG (TF-IDF) ──► prompt com contexto ──► API ──► JSON + citação
   │
5. Validação (JSON, loja, gravidade, citação)
   │
6. Classificação de destino
   │
7. Consolidação por loja e período
   │
8. Relatório HTML em results/
```

## Diretório de lojas

| Código | Nome completo | Gerente |
|--------|--------------|---------|
| Loja 01 | Centro | Mariana Costa |
| Loja 02 | Jardins | Roberto Silva |
| Loja 03 | Campinas Centro | Fernanda Lima |
| Loja 04 | Santos Praia | Carlos Prado |

## Contrato de saída

| Campo | Tipo | Regra |
|-------|------|-------|
| `loja` | string | Nome canônico ou `NÃO INFORMADO` |
| `tipo_ocorrencia` | string | Descrição curta (3–5 palavras) |
| `gravidade` | enum | `CRÍTICO` · `ALTO` · `MODERADO` · `BAIXO` |
| `acao_necessaria` | string | Ação sustentada pela regra recuperada |
| `responsavel_contato` | string | Pessoa citada ou `NÃO INFORMADO` |
| `regra_consultada` | string | Citação literal do manual (apenas v3) |

## Estrutura de arquivos

```
src/extrator_ocorrencia/
├── __init__.py
├── __main__.py
├── cli.py              # Comandos: diagnostico, servidor, benchmark
├── settings.py         # Configuração centralizada (.env)
├── config.py           # Configuração de caminhos
├── masking.py          # Mascaramento de dados sensíveis
├── security.py         # Filtro de segurança (regex)
├── rag_blocos.py       # Índice TF-IDF dos 9 blocos do Anexo B (pipeline avaliado)
├── rag.py              # Índice dos 189 trechos com manifesto (extrair e consultar)
├── base.py             # Leitura e verificação do manifesto
├── config.py, api.py   # Configuração e cliente Responses API (extrair e consultar)
├── extracao.py         # Extração unitária v1–v3 (comando extrair)
├── assistente.py       # Consulta ao manual em duas etapas (comando consultar)
├── privacidade.py      # Minimização e filtros do assistente
├── relatorio.py        # Relatórios HTML/JSON do assistente
├── llm.py              # Cliente OpenAI centralizado
├── pipeline.py         # Extração v1, v2, v3
├── validation.py       # Validação de JSON, loja, gravidade
├── consolidation.py    # Consolidação de lote
├── fixtures.py         # Modo offline (respostas simuladas)
├── report.py           # Geração de relatório HTML
├── benchmark.py        # Benchmark dos 16 casos, repetições e casos complementares
├── juiz.py             # Juiz automático de acao_necessaria (complementar, sujeito a revisão humana)
├── agente/             # Agente conversacional (guardrails, memoria, ferramentas, orquestrador, relatorio)
├── web/
    ├── __init__.py
    ├── app.py           # Aplicação Flask
    ├── stats.py         # Contagens para os gráficos do painel
    ├── templates/       # HTML (base, index, dashboard, comparison, detail, vazio)
    └── static/          # CSS e JavaScript
```

## Agente conversacional (`agente/`)

Adicionado em 28/11/2026. Conversa com memória curta sobre o manual e as ocorrências, na página **Agente** da interface web.

| Módulo | Responsabilidade |
| --- | --- |
| `guardrails.py` | Verificações determinísticas de entrada (tamanho, dado de saúde, mascaramento, injeção, escopo) e de saída (dado pessoal, chave, vazamento de instruções, tamanho); limitador de uso por minuto e por conversa |
| `memoria.py` | Conversas em memória do processo, com expiração em 2 horas, máximo de 200 conversas e contexto dos últimos 6 turnos válidos |
| `ferramentas.py` | `consultar_manual` (assistente de consulta), `analisar_ocorrencia` (pipeline v3, com revisão obrigatória para gravidade CRÍTICA) e `resumir_lote` |
| `orquestrador.py` | Turno fixo: limite de uso → guard rails de entrada → roteador → uma ferramenta → guard rails de saída → registro |
| `relatorio.py` | Relatório HTML auditável da conversa em `results/` |

**Roteador.** Uma chamada à Responses API com JSON Schema estrito classifica a intenção (`CONSULTAR_MANUAL`, `ANALISAR_OCORRENCIA`, `RESUMIR_LOTE`, `CONVERSA`, `FORA_DE_ESCOPO`), reescreve perguntas de continuação e separa o relato a analisar. Histórico e mensagem são enviados como dados JSON, nunca como instruções. A decisão é conferida em código: contrato, reaplicação dos filtros à pergunta reescrita e exigência de que o relato conste da mensagem original. Sem chave ou com falha, usa-se roteamento local por padrões.

**Limites deliberados.** Uma ferramenta por turno e nenhum laço autônomo; nenhuma ação externa; respostas fixas para conversa e fora de escopo. Assim, um turno faz no máximo três chamadas à API na consulta (roteador, filtro e resposta) ou o roteador mais as duas etapas do pipeline v3 na análise.

**Interface.** Rotas `/agente`, `/agente/mensagem` (POST JSON da própria origem), `/agente/reiniciar` e `/agente/relatorio`. A sessão usa cookie `HttpOnly` e `SameSite=Strict`; a página monta todo texto vindo do agente com `textContent`.

**Limitações.** A memória se perde ao reiniciar o servidor e não é compartilhada entre processos. Os limites de uso são por cookie: reiniciar a conversa cria nova sessão, e o limite global por minuto é a contenção de custo restante. A avaliação do roteador (`agente/avaliacao.py`) mede apenas guard rails de entrada e roteamento, sem executar as ferramentas.

