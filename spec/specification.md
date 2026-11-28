# Especificação — Agente Monitor de Ocorrências

## Resumo

Um agente Python que monitora mensagens de WhatsApp (importadas de arquivo), processa cada uma pelo pipeline de extração (v1, v2 e v3), consolida os resultados por loja, gravidade e período, e apresenta tudo em uma interface web interativa com relatório navegável.

## Funcionalidades

### F1 — Importação de mensagens

- Ler um arquivo de exportação do WhatsApp (formato `dd/mm/aaaa hh:mm - Nome: texto`) ou um JSONL com os campos `mensagem_id`, `data_hora`, `remetente`, `texto` e opcionalmente `responde_a`.
- Validar formato e rejeitar entradas malformadas com log do motivo.
- Suportar reimportação sem duplicar ocorrências (idempotência por `mensagem_id`).

### F2 — Pipeline de extração (v1, v2, v3)

- **v1 (zero-shot):** enviar a mensagem crua à API, preservar resposta livre.
- **v2 (persona + few-shot):** persona de coordenador, exemplos e saída JSON estruturada.
- **v3 (segurança + RAG):**
  - **3A — Filtro de segurança:** detectar prompt injection, conteúdo ofensivo ou fora de escopo. Status `BLOQUEADO` quando detectado.
  - **3B — Extração com RAG:** recuperar trechos do manual por TF-IDF, extrair os 6 campos obrigatórios com citação literal.
- Executar os mesmos casos nas três versões com modelo e parâmetros constantes.
- Registrar latência, tokens consumidos e custo estimado por chamada.

### F3 — Validação e alertas

- Validar JSON sintaticamente.
- Verificar loja contra o diretório (alertas `LOJA_INEXISTENTE`, `LOJA_DIVERGENTE`, `LOJA_INFERIDA_PELO_GERENTE`).
- Verificar coerência da gravidade com a regra consultada.
- Verificar presença e relevância da citação literal.
- Classificar destino: `EXTRAIDO`, `REVISAO_NECESSARIA`, `BLOQUEADO`, `SEM_OCORRENCIA`, `ERRO_TECNICO`.

### F4 — Consolidação de lote

- Associar mensagens do mesmo incidente: vínculo explícito (`responde_a`), vínculo candidato (mesma loja + mesmo tipo + janela de 30 minutos → revisão humana).
- Preservar ocorrências secundárias no consolidado.
- Priorizar pela gravidade mais alta quando houver múltiplas ocorrências.
- Calcular score de prioridade: CRÍTICO 80–100, ALTO 55–79, MODERADO 30–54, BAIXO < 30.

### F5 — Interface web

- **Tecnologia:** Flask + HTML/CSS/JS (decisão do usuário em 25/11/2026).
- **Painel principal:**
  - Upload de arquivo de mensagens (txt ou jsonl).
  - Botão para processar lote.
  - Indicador de progresso por mensagem.
- **Visão consolidada:**
  - Tabela de ocorrências com filtros por loja, gravidade, período e status.
  - Cartões de indicadores: total de mensagens, ocorrências extraídas, bloqueios, pendências de revisão.
  - Mapa de calor por loja e gravidade.
- **Comparação v1 × v2 × v3:**
  - Tabela lado a lado com entrada, saída de cada versão, validações e julgamento.
  - Métricas agregadas: JSON válido (%), acurácia operacional (%), latência média, custo total.
- **Detalhe de ocorrência:**
  - Campos extraídos, trechos RAG recuperados com IDs e scores, mensagem original.
  - Fila de revisão humana com botão de aprovação/rejeição.
- **Relatório exportável:**
  - Gerar HTML completo em `results/` conforme as regras do CLAUDE.md.
  - Botão de download do relatório.

### F6 — Modo offline / sem API

- Modo de demonstração com respostas simuladas (fixture) quando `OPENAI_API_KEY` não estiver definida.
- Permitir testar a interface, a validação e a consolidação sem custo de API.

## Requisitos não funcionais

- Mascaramento de dados sensíveis (CPF, telefone, e-mail) antes de enviar à API e nos logs.
- UTF-8 em todos os arquivos.
- Configuração centralizada (modelo, parâmetros, caminhos) em um único módulo.
- Dependências declaradas em `pyproject.toml`.
- Compatível com Python 3.12 no Windows.

## Fora de escopo

- Conexão automática ao WhatsApp (evolução futura).
- Processamento de áudio e imagens.
- Deploy em produção.
- Autenticação de usuários na interface.
