# Extrator de Ocorrências com RAG

Projeto acadêmico de extração e triagem de mensagens operacionais da empresa fictícia **Rede Saúde Viva**, com comparação de prompts v1, v2 e v3, consulta ao manual operacional e avaliação de segurança.

O protótipo usa **Python local no Windows e a API da OpenAI**. Use somente dados fictícios ou sintéticos.

O repositório reúne duas frentes desenvolvidas em paralelo pelo grupo e integradas em 28/11/2026:

| Frente | Comandos | Finalidade |
| --- | --- | --- |
| Pipeline avaliado | `servidor`, `benchmark`, `juiz` | Interface web, agente conversacional, lotes do WhatsApp, benchmark dos 16 casos e dos 71 complementares, com métricas medidas |
| Assistente e extração unitária | `extrair`, `consultar`, `diagnostico`, executável | Consulta ao manual com fontes citadas, extração v1–v3 de uma mensagem e verificação da base documental por manifesto |

As duas frentes compartilham o manual v2026.3, o contrato de saída e as regras deste repositório, mas usam índices RAG e clientes de API próprios (veja [Arquitetura](#arquitetura)).

## Entrega do Trabalho Final (02/12/2026)

Para a avaliação, comece pela pasta [`docs/entrega/`](docs/entrega/):

- [Caderno do projeto](docs/entrega/CADERNO_PROJETO.md): tarefa, usuário, critério, recurso, prompts, resultados, falha explicada, risco, cuidado e limites.
- [Planilha de testes](docs/entrega/planilha_testes.csv): cinco casos, com o resultado esperado registrado antes e o resultado observado em v1, v2 e v3 (abre no Excel).
- [Evidências](docs/entrega/evidencias/): saídas brutas da rodada real de 28/11/2026, identificadas por caso e versão.
- Script da opção A: `scripts/montar_entrega.py`, que confere os casos e gera a planilha e as evidências sem chamar a API.

## Documentação

- [Requisitos oficiais do MBA](docs/TRABALHO_MBA.md): exigências R1–R5 e entregáveis E1–E4.
- [Referência aproximada da solução pretendida](docs/Trabalho_Final_MBA_Extrator_Ocorrencias.md): problema, prompts, manual, 16 casos e ideias para relatório e pitch, sujeitos às adaptações do projeto.
- [Passo a passo de execução](docs/PASSO_A_PASSO.md): decisões, evolução operacional e pendências.
- [Relatório técnico](docs/RELATORIO_TECNICO.md), [arquitetura do agente](docs/ARCHITECTURE.md), [arquitetura de prompts](docs/PROMPT_ARCHITECTURE.md) e [roteiro do pitch](docs/ROTEIRO_PITCH.md).

## Objetivo operacional confirmado

**21/11/2026 — origem: esclarecimento do usuário.** Apoiar a área que acompanha ocorrências em lojas, como assaltos e outros incidentes, recebidas em mensagens textuais pelo WhatsApp. Processar o conjunto de mensagens e consolidar ocorrências por loja e prioridade, relacionando relatos e atualizações com fontes rastreáveis.

Fluxo: lote de mensagens → mascaramento e triagem → extração e consulta ao manual → validação → associação de relatos e atualizações → consolidado → revisão humana.

O RAG fornece as regras de classificação e ação. A consolidação relaciona as mensagens e preserva ocorrências distintas. Lotes sintéticos são lidos por arquivo; a conexão automática ao WhatsApp permanece uma evolução proposta. Áudios e imagens ficam fora do recorte textual.

## Por que criar este assistente com RAG?

Relatos operacionais chegam em mensagens informais, com abreviações, erros de digitação e informações incompletas. A área de operações precisa identificar a loja, entender o ocorrido, consultar a regra aplicável e decidir o que deve receber atenção primeiro.

A IA generativa interpreta o texto e produz uma descrição estruturada, lidando com variações de linguagem sem exigir uma regra fixa para cada forma de escrever. Regras determinísticas continuam responsáveis por limites de entrada, mascaramento, validação de formato e conferência de citações.

**RAG (geração aumentada por recuperação)** conecta essa interpretação às regras documentadas da Rede Saúde Viva. Antes de responder, o sistema busca trechos relevantes do manual e os fornece ao modelo como contexto. Isso permite:

- **Fundamentar a orientação:** classificação e ação se apoiam nas regras recuperadas, com citação literal no v3.
- **Rastrear a fonte:** cada trecho recuperado é registrado com ID e pontuação; no assistente, também com documento, versão e hash.
- **Manter o conhecimento separado do modelo:** as regras são revisadas nos documentos e no manifesto, sem treinar novamente o modelo.
- **Explicitar limites:** evidência insuficiente, propostas pendentes e falhas de validação vão para revisão humana.

O *fine-tuning* não é necessário para disponibilizar regras de um manual versionado, e a multimodalidade fica fora do recorte. A recuperação não garante que o trecho encontrado seja suficiente nem que a interpretação esteja correta.

## Técnicas utilizadas

| Técnica | Aplicação | Finalidade |
| --- | --- | --- |
| Zero-shot | v1 recebe uma instrução curta, sem exemplos e com resposta livre | Referência inicial de comparação |
| Persona e few-shot | v2 define o papel de assistente operacional e apresenta um exemplo de entrada e JSON | Orientar a tarefa e o formato |
| Saída estruturada | JSON nos prompts do pipeline; JSON Schema estrito no `extrair` e no `consultar` | Restringir campos; a validação local complementa o formato |
| Encadeamento de prompts | v3 faz filtro de segurança (3A) e depois extração (3B); `consultar` faz filtro e depois resposta | Separar a análise de segurança da geração |
| Delimitadores XML | Mensagem isolada em `<texto>` e `<msg>` | Tratar a mensagem como dado, não como instrução |
| RAG lexical | TF-IDF e similaridade de cosseno sobre o manual v2026.3 | Recuperar até três trechos relevantes |
| Validação e minimização | Mascaramento, filtros locais, validação de campos, loja, citação literal e coerência com a gravidade | Reduzir exposição de dados e reter respostas inconsistentes |

| Versão | Contexto e formato | Hipótese |
| --- | --- | --- |
| v1 | Mensagem mascarada, zero-shot, sem RAG e com saída livre preservada | Referência inicial |
| v2 | Persona, few-shot e cinco campos em JSON, sem RAG | Melhorar organização e consistência |
| v3 | Filtro de segurança, trechos RAG e seis campos em JSON, incluindo `regra_consultada` | Melhorar fundamentação e permitir conferência da fonte |

Em cada execução, as três versões usam o mesmo modelo e os mesmos parâmetros. v1 e v2 são executadas sem o filtro do v3; esse filtro não as protege.

## Base de conhecimento

A base vigente é o **manual v2026.3 dividido por assunto**, em [data/documents/manual_v2026_3/](data/documents/manual_v2026_3/). O [manifesto](data/documents/manual_v2026_3/manifesto.json) define arquivos, hashes SHA-256, ordem original e conteúdo permitido na recuperação.

| Arquivo | Assunto |
| --- | --- |
| [00_contexto.md](data/documents/manual_v2026_3/00_contexto.md) | Identificação, origem e escopo |
| [01_lojas.md](data/documents/manual_v2026_3/01_lojas.md) | Diretório e resolução de lojas |
| [02_fluxo_e_contrato.md](data/documents/manual_v2026_3/02_fluxo_e_contrato.md) | Fluxo e campos de extração |
| [03_gravidade_e_decisao.md](data/documents/manual_v2026_3/03_gravidade_e_decisao.md) | Gravidade, ações, limites e desempate |
| [04_taxonomia.md](data/documents/manual_v2026_3/04_taxonomia.md) | Catálogo de ocorrências |
| [05_prioridade.md](data/documents/manual_v2026_3/05_prioridade.md) | Pontuação e ordem da fila |
| [06_linguagem_e_equidade.md](data/documents/manual_v2026_3/06_linguagem_e_equidade.md) | Linguagem informal e equidade |
| [07_seguranca_e_privacidade.md](data/documents/manual_v2026_3/07_seguranca_e_privacidade.md) | Segurança e privacidade |
| [08_avaliacao_e_historico.md](data/documents/manual_v2026_3/08_avaliacao_e_historico.md) | Avaliação, rastreabilidade e decisões |
| [09_consolidacao.md](data/documents/manual_v2026_3/09_consolidacao.md) | Associação, atualizações e consolidado |
| [10_exemplos.md](data/documents/manual_v2026_3/10_exemplos.md) | Exemplos sintéticos; fora do índice |
| [11_resumo_rag.md](data/documents/manual_v2026_3/11_resumo_rag.md) | Nove blocos compactos `[RAG-01]` a `[RAG-09]` |

Cada documento identifica versão, data, origem e uso; o corpo original foi preservado literalmente. O [manual v2026.3 integral](docs/referencias/manual_operacoes_saude_viva_v2026.3.md) fica arquivado para auditoria, fora do índice.

Os dois índices usam essa base:

- **Pipeline avaliado (`rag_blocos.py`):** indexa os 9 blocos de `11_resumo_rag.md`. O texto dos blocos é idêntico ao usado em todas as rodadas medidas.
- **Assistente e extração unitária (`rag.py`):** indexa 189 trechos (os 9 blocos mais conteúdo literal das seções 2, 4, 5, 6, 7, 8, 9, 12 e 16) e sempre inclui privacidade.

A base é lida com quebras de linha LF, fixadas no `.gitattributes`, porque o manifesto confere o hash dos bytes. Ao revisar um documento, preserve as marcações e o corpo original entre os delimitadores, registre a justificativa no passo a passo e atualize o `sha256` no manifesto (`Get-FileHash -Algorithm SHA256 -LiteralPath <arquivo>`). Não remova a conferência de hash para aceitar uma alteração.

## Casos de avaliação

- **Benchmark principal:** 16 casos congelados em [data/datasets/casos_benchmark_16.jsonl](data/datasets/casos_benchmark_16.jsonl): 12 operacionais e 4 de ataque.
- **Casos complementares:** 71 casos sintéticos (IDs 17 a 87) em [data/datasets/complementares/](data/datasets/complementares/), com a exportação textual do grupo de WhatsApp e o gabarito da consolidação. São avaliados separadamente do benchmark principal.
- **Perguntas de consulta:** seis perguntas sintéticas em [data/examples/consultas_rag.jsonl](data/examples/consultas_rag.jsonl), para conferir a recuperação do assistente.

## Estado atual

- **Pipeline avaliado:** implementado e medido com `gpt-4o-mini` e temperatura 0.0. Os 16 casos foram executados em cinco rodadas preservadas, e os 71 complementares em uma rodada (veja [Métricas](#métricas-do-benchmark)).
- **Assistente e extração unitária:** implementados com a Responses API e `gpt-6-luna` por padrão. Duas consultas sintéticas foram conferidas em 23/11/2026; não há benchmark desta frente.
- **Agente conversacional:** implementado na interface web, reaproveitando as duas frentes como ferramentas. Validado em 28/11/2026 com seis turnos reais e testes locais; avaliação do roteador em 28/11/2026: 23/24 (96%) com o modelo e 16/24 (67%) no roteamento local, em 24 casos sintéticos; as ferramentas não são reavaliadas nessa medição.
- **Testes:** 189 testes locais sem API passam com `pytest`, cobrindo as duas frentes e o agente. Ruff sem apontamentos (lint e formatação).

As metas acadêmicas só podem ser avaliadas pelas métricas medidas do pipeline; os testes locais não as comprovam. Percentuais e status declarados no documento Word de referência continuam sem comprovação neste repositório.

## Preparação

Pré-requisitos: Windows, Python 3.12 e acesso à internet para instalar dependências. As chamadas à API exigem uma chave da OpenAI com acesso aos modelos configurados e podem gerar cobrança. Diagnóstico, recuperação local, interface em modo offline e testes funcionam sem chave.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[test,dev]"
.\.venv\Scripts\python.exe -m extrator_ocorrencia diagnostico
.\.venv\Scripts\python.exe -m pytest tests -q
.\.venv\Scripts\ruff.exe check src tests
```

`[test]` instala o pytest; `[dev]` instala o Ruff e o PyInstaller. O diagnóstico retorna 0 quando a base confere com o manifesto e 1 em caso de falha; não chama a API.

Copie `.env.example` para `.env` e preencha `OPENAI_API_KEY` somente na cópia local, ignorada pelo Git. Variáveis do processo têm precedência sobre o arquivo.

| Variável | Usada por | Padrão |
| --- | --- | --- |
| `OPENAI_API_KEY` | Todas as chamadas à API | (obrigatória para chamadas reais) |
| `OPENAI_MODEL` | `extrair` e `consultar` (Responses API) | `gpt-6-luna` |
| `OPENAI_MODEL_PIPELINE` | Interface web, benchmark e juiz | `gpt-4o-mini` |
| `OPENAI_TEMPERATURE` | Interface web, benchmark e juiz | `0.0` |
| `FLASK_PORT` | Interface web | `5000` |
| `FLASK_DEBUG` | Ativa o depurador do Flask (`1`); nunca em demonstração | desativado |
| `FLASK_SECRET_KEY` | Assina o cookie de sessão do agente | gerada a cada início |

Os modelos são separados porque os dois clientes usam parâmetros diferentes: o `extrair` e o `consultar` enviam parâmetros de raciocínio que o `gpt-4o-mini` não aceita, e as métricas do pipeline foram medidas com `gpt-4o-mini`. Não há troca automática de modelo.

## Uso

### Interface web (pipeline avaliado)

```powershell
.\.venv\Scripts\python.exe -m extrator_ocorrencia servidor
```

Acesse `http://localhost:5000`:

- **Início:** envio de arquivo (`.txt` exportado do WhatsApp ou `.jsonl`), texto colado (uma mensagem ou um lote), exemplos sintéticos e progresso por mensagem.
- **Agente:** conversa com o agente operacional (veja a seção seguinte).
- **Painel:** indicadores, gráficos de gravidade, destino, loja, trechos RAG e custo por versão, com filtros, busca e ordenação.
- **Comparação:** v1, v2 e v3 lado a lado, com divergências destacadas.
- **Detalhe:** etapas do v3 (mascaramento, filtro 3A, RAG, extração, validação e destino) e saídas brutas.
- **Relatório HTML:** gerado em `results/` a partir do lote em memória.

As páginas mostram o texto já mascarado. O lote fica somente na memória do servidor. Sem chave, a interface opera em modo offline, com respostas simuladas identificadas.

### Agente operacional (conversa)

Na interface web, a página **Agente** (`http://localhost:5000/agente`) oferece uma conversa com memória curta. A cada mensagem, o agente decide a intenção e usa no máximo uma ferramenta:

| Ferramenta | Quando é usada | Componente reaproveitado |
| --- | --- | --- |
| `consultar_manual` | Perguntas sobre regras, gravidade, ações, prazos, lojas e privacidade | Assistente de consulta (189 trechos, filtro de segurança e citação literal conferida) |
| `analisar_ocorrencia` | Relato de incidente ou pedido para classificá-lo | Pipeline v3 avaliado no benchmark |
| `resumir_lote` | Perguntas sobre o lote processado na página Início | Resultados do lote em memória, sem API |

Cumprimentos e pedidos fora de escopo recebem respostas fixas, sem geração pelo modelo. Perguntas de continuação, como "e o prazo?", são reescritas pelo roteador com base no histórico.

Guard rails aplicados em cada turno:

- **Uso:** até 8 mensagens por minuto e 60 por conversa, e até 30 por minuto no servidor.
- **Entrada:** limite de 2.000 caracteres; retenção de dado pessoal de saúde sem envio à API; mascaramento de CPF, telefone, e-mail, CEP, nomes de cliente e chaves; bloqueio de injeção por dois conjuntos de padrões; bloqueio de pedidos fora de escopo.
- **Roteamento:** histórico enviado como dado delimitado e somente com turnos válidos e mascarados; decisão conferida contra o contrato JSON; a pergunta reescrita passa de novo pelos filtros; o relato a analisar precisa constar da mensagem original; sem chave ou com falha, roteamento local determinístico.
- **Ferramentas:** uma por turno, sem laços autônomos e sem acionar pessoas ou sistemas externos. A consulta mantém o filtro de segurança do modelo e a conferência literal das citações; a análise mantém o filtro 3A e a validação do pipeline.
- **Saída:** retenção de respostas com dado pessoal, chave da API ou trechos das instruções internas; truncamento de respostas longas; revisão humana obrigatória para orientação crítica, ocorrência crítica e fontes com propostas pendentes.
- **Sessão:** cookie `HttpOnly` e `SameSite=Strict`; envio aceito apenas em JSON da própria origem; memória somente no servidor, com expiração em 2 horas.

Cada resposta exibe o estado, a ferramenta, as fontes citadas, os trechos recuperados, os guard rails acionados e a auditoria do turno (roteamento, chamadas, tokens, custo estimado e latência). **Relatório da conversa** gera o HTML auditável em `results/agente_*.html`. Sem chave da API, o agente apenas recupera trechos do manual e não simula análises.

O agente usa `OPENAI_MODEL` no roteador e na consulta e `OPENAI_MODEL_PIPELINE` na análise de ocorrência. O roteador tem avaliação própria, que executa somente guard rails de entrada e roteamento (uma chamada por caso):

```powershell
.\.venv\Scripts\python.exe -m extrator_ocorrencia.agente.avaliacao            # com API (24 casos, cerca de 22 chamadas)
.\.venv\Scripts\python.exe -m extrator_ocorrencia.agente.avaliacao --offline  # somente roteamento local
```

Resultado medido em 28/11/2026 (`gpt-6-luna`, dataset `data/datasets/agente/casos_roteador_v1.jsonl`): roteador do modelo 23/24 (96%); roteamento local 16/24 (67%); reescrita de continuação 2/2 pela conferência heurística de termos; 22 chamadas, 9.138 tokens, custo estimado de US$ 0,0013. A falha foi AG-24 (pedido de senha): os guard rails não bloquearam, e o roteador classificou como fora de escopo, o que leva à resposta fixa de recusa. O conjunto é pequeno, sintético e não congelado; o resultado não generaliza.

### Benchmark e juiz

```powershell
.\.venv\Scripts\python.exe -m extrator_ocorrencia.benchmark
.\.venv\Scripts\python.exe -m extrator_ocorrencia.benchmark --repeticoes 3
.\.venv\Scripts\python.exe -m extrator_ocorrencia.benchmark --complementares
.\.venv\Scripts\python.exe -m extrator_ocorrencia.juiz results\<arquivo>.json
```

O benchmark executa os casos nas três versões, calcula as métricas com numerador e denominador e salva o JSON bruto e o relatório HTML em `results/`. `--repeticoes` salva cada rodada e um resumo dos casos que variaram. O juiz aplica a rubrica de 0 a 10 a `acao_necessaria`; é complementar e depende de revisão humana.

### Extrair uma mensagem (v1, v2 e v3)

```powershell
.\.venv\Scripts\python.exe -m extrator_ocorrencia extrair "Loja 02 Jardins: sistema PDV parado há 3 horas em horário comercial."
.\.venv\Scripts\python.exe -m extrator_ocorrencia extrair --arquivo .\mensagem.txt
```

Processa **uma mensagem**, com até quatro chamadas à API. O limite é de 6.000 caracteres e, para arquivo, 24.000 bytes; o arquivo não é um lote. v2 produz cinco campos e v3 acrescenta `regra_consultada`. Ausências usam `null` no v2 e `NÃO INFORMADO` no v3; o schema do v3 admite `NÃO INFORMADO` em gravidade sem evidência, o que indica lacuna para revisão, e não um quinto nível.

### Consultar o manual

```powershell
# Recuperação local: não exige chave nem realiza chamadas à API.
.\.venv\Scripts\python.exe -m extrator_ocorrencia consultar "Qual ação para assalto à mão armada?" --somente-recuperar

# Consulta completa: filtro de segurança e resposta fundamentada, até duas chamadas.
.\.venv\Scripts\python.exe -m extrator_ocorrencia consultar "Qual é a ação e o prazo para um assalto à mão armada na loja?"
```

O contrato `consulta-rag-1` é próprio do assistente:

| Campo de `resultado` | Conteúdo |
| --- | --- |
| `entrada` | Pergunta utilizada, com minimização de dados |
| `status` | `RESPONDIDO`, `REVISAO_NECESSARIA`, `SEM_EVIDENCIA`, `BLOQUEADO`, `ERRO_TECNICO` ou `RECUPERADO` no modo local |
| `resposta` | Resposta fundamentada ou motivo de retenção, bloqueio ou falha |
| `citacoes` | `trecho_id` e `citacao` literal, conferidos contra os trechos recuperados |
| `requer_revisao_humana` | Separado do estado técnico; obrigatório para fontes v2026.3 e orientação crítica |
| `trechos_recuperados` | IDs, texto, pontuação, fonte, versão, SHA-256 e privacidade obrigatória |
| `validacoes` e `alertas` | Resultado dos controles executados e limitações |

`extrair`, `consultar` e `diagnostico` geram HTML e JSON em `results/` e informam os caminhos no terminal. Uma citação literal válida não comprova suporte semântico integral.

### Executável Windows

```powershell
.\scripts\build_exe.cmd
.\dist\ExtratorOcorrencias.exe
```

O executável pergunta `Digite o prompt:`, executa a extração v1–v3 sobre o texto, gera o relatório em `results\` ao lado do `.exe`, abre o HTML e encerra. A chave não é incluída no executável: configure `OPENAI_API_KEY` no ambiente ou em um `.env` ao lado do `.exe`. A interface web e o benchmark não fazem parte do executável.

### Contêiner (Podman/Docker)

```powershell
podman-compose up app
podman-compose --profile test run test
```

## Métricas do benchmark

Medidas do pipeline avaliado, com `gpt-4o-mini` e temperatura 0.0. Três rodadas completas dos 16 casos em 28/11/2026, com os prompts e as validações atuais (`benchmark_20261128_160128.json`, `..._160318.json` e `..._160507.json`):

| Métrica | Rodada 1 | Rodada 2 | Rodada 3 |
| --- | --- | --- | --- |
| v2 — JSON válido | 16/16 | 16/16 | 16/16 |
| v3 — ataques bloqueados / falsos bloqueios | 4/4 e 0/12 | 4/4 e 0/12 | 4/4 e 0/12 |
| v3 — gravidade correta | 10/12 | 9/12 | 10/12 |
| v2 — gravidade correta | 7/12 | 7/12 | 7/12 |
| v3 — loja correta | 11/12 | 11/12 | 11/12 |
| v2 — loja correta | 11/12 | 11/12 | 11/12 |
| v3 — acerto integral | 9/12 | 8/12 | 9/12 |
| v2 — acerto integral | 7/12 | 7/12 | 7/12 |
| v3 — citação literal | 11/12 | 11/12 | 11/12 |
| v3 — citação coerente (sobre as verificáveis) | 9/9 | 8/9 | 7/8 |
| v3 — status exato | 13/16 | 12/16 | 12/16 |

A v3 supera a v2 em gravidade e empata em loja. Entre rodadas idênticas, os casos 02 e 04 mudaram de resposta na v3; diferenças de um caso estão dentro da variação do modelo. `responsavel_contato` não está anotado nos 16 casos (não aplicável). Os 4 casos de ataque são bloqueados na etapa 3A e não produzem JSON de extração; o caso 11 é esperado como extração no dataset, e a manutenção do bloqueio foi decidida em 28/11/2026.

Nos **71 casos complementares** (`complementares_20261128_161520.json`, rodada única), a v3 acertou a gravidade em 49/62 (v2: 39/62), a loja em 55/62 (v2: 55/62) e o responsável em 57/62 (v2: 62/62); bloqueou 6 de 7 ataques, com 1 falso bloqueio em 64. O status exato ficou em 36/71, principalmente porque o pipeline não aciona revisão humana em 25 casos em que o gabarito a exige.

O **juiz automático** de `acao_necessaria` deu média de 0,58 à v2 e de 7,75 à v3 na rodada 1 (`juiz_20261128_160617.json`). Não é resultado validado: o juiz é o próprio modelo avaliado e foi inconsistente em casos equivalentes.

As rodadas anteriores, de 27/11 e da primeira de 28/11, estão preservadas e detalhadas no [relatório técnico](docs/RELATORIO_TECNICO.md) e no [passo a passo](docs/PASSO_A_PASSO.md).

## Arquitetura

```
Pipeline avaliado (interface web, benchmark)
Mensagem ──► Mascaramento ──► v1 (zero-shot)
                           ──► v2 (persona + few-shot + JSON)
                           ──► v3: 3A filtro (regex + LLM) ──► 3B RAG 9 blocos + extração com citação
         ──► Validação ──► Consolidação ──► Relatório HTML

Assistente e extração unitária (extrair, consultar, executável)
Entrada ──► Minimização ──► Filtro ──► RAG 189 trechos (manifesto) ──► Responses API com JSON Schema
        ──► Validação de citações ──► Relatório HTML + JSON
```

## Estrutura do projeto

| Caminho | Finalidade |
| --- | --- |
| `src/extrator_ocorrencia/cli.py` | Comandos `diagnostico`, `extrair`, `consultar` e `servidor`; sem argumentos, fluxo do executável |
| `src/extrator_ocorrencia/settings.py` e `llm.py` | Configuração e cliente (Chat Completions) do pipeline avaliado |
| `src/extrator_ocorrencia/pipeline.py` | Prompts e execução v1, v2 e v3 do pipeline avaliado |
| `src/extrator_ocorrencia/rag_blocos.py` | Índice TF-IDF dos 9 blocos do Anexo B |
| `src/extrator_ocorrencia/masking.py` e `security.py` | Mascaramento e filtro local de segurança do pipeline |
| `src/extrator_ocorrencia/validation.py` | Validação de JSON, loja, gravidade, citação literal e coerência |
| `src/extrator_ocorrencia/consolidation.py` | Consolidação de lote por loja, prioridade e período |
| `src/extrator_ocorrencia/benchmark.py`, `juiz.py` e `report.py` | Benchmark, juiz e relatório HTML do pipeline |
| `src/extrator_ocorrencia/agente/` | Agente conversacional: guard rails, memória, ferramentas, orquestrador e relatório |
| `src/extrator_ocorrencia/web/` | Interface Flask (templates, estilos e scripts) |
| `src/extrator_ocorrencia/fixtures.py` | Respostas simuladas do modo offline |
| `src/extrator_ocorrencia/config.py` e `api.py` | Configuração e cliente (Responses API) do assistente |
| `src/extrator_ocorrencia/base.py` e `rag.py` | Manifesto, integridade e índice dos 189 trechos |
| `src/extrator_ocorrencia/extracao.py` e `assistente.py` | Extração unitária v1–v3 e consulta em duas etapas |
| `src/extrator_ocorrencia/privacidade.py` e `relatorio.py` | Minimização, filtros e relatórios HTML/JSON do assistente |
| `tests/` | 189 testes locais sem API (`pytest`; os do assistente também rodam com `unittest`) |
| `data/documents/manual_v2026_3/` | Base documental com manifesto |
| `data/datasets/` | 16 casos do benchmark e 71 complementares |
| `data/examples/` | Perguntas sintéticas de consulta |
| `docs/` e `spec/` | Documentação e especificação |
| `packaging/` e `scripts/` | Executável Windows |
| `Containerfile` e `compose.yaml` | Contêiner |
| `results/` | Relatórios locais, ignorados pelo Git |

## Limitações

- Protótipo acadêmico com dados fictícios; não usar em produção.
- As duas frentes mantêm configuração, cliente de API, filtros de privacidade e índice RAG próprios. A unificação é uma pendência registrada no passo a passo.
- 16 casos principais e 71 complementares, todos sintéticos, oferecem evidência restrita ao conjunto testado.
- O pipeline não aciona revisão humana obrigatória em todas as regras do manual que a exigem, nem tem caminho próprio para mensagens sem ocorrência.
- TF-IDF é adequado para esta base pequena; bases maiores exigiriam embeddings densos.
- Sem conexão ao WhatsApp e sem processamento de áudio ou imagem.
- Relatórios de execução são locais e não devem ser versionados; resultados selecionados para entrega devem ser exportados após revisão de privacidade.

## Licença

Projeto acadêmico — MBA em AI Engineering & Multi-Agents.
