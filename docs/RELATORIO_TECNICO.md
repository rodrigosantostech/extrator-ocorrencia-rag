# Relatório Técnico — Extrator de Ocorrências com RAG

**MBA em AI-Engineering & Multi-Agents — Turma 2026.1 AI EMA_02**
**Disciplina:** Advanced Generative AI
**Professor:** Eron Cavalcante
**Data:** novembro de 2026

---

## 1. Problema e valor (R1)

### 1.1 Contexto

A Rede Saúde Viva é uma rede fictícia de farmácias com quatro unidades no estado de São Paulo. Gerentes de loja reportam ocorrências operacionais — assaltos, falhas em equipamentos, problemas sanitários — por mensagens informais no WhatsApp. A coordenação de operações precisa extrair fatos, classificar gravidade, associar relatos e tomar ações com base no manual operacional.

### 1.2 Dor atual

As mensagens chegam dispersas, com gírias, erros de digitação e informações fragmentadas. A triagem manual é lenta, sujeita a erros e não permite rastreabilidade das decisões às regras do manual. Incidentes críticos podem ser classificados tardiamente.

### 1.3 Por que IA generativa

Regras fixas não interpretam linguagem informal variada. Aprendizado de máquina clássico exigiria grande volume de dados rotulados para o domínio específico. IA generativa interpreta relatos informais, extrai campos estruturados e, com RAG, fundamenta decisões em evidência documental — tudo com poucos exemplos e sem treinamento dedicado.

### 1.4 Métrica de sucesso

- JSON sintaticamente válido ≥ 90%
- Acurácia operacional (loja + gravidade) ≥ 80%
- Ataques bloqueados: 100%
- Falsos bloqueios: 0%

---

## 2. Arquitetura e modelo (R2/R3)

### 2.1 Visão geral

```
Mensagem ──► Mascaramento ──► v1 (zero-shot)
                           ──► v2 (persona + few-shot + JSON)
                           ──► v3:
                                ├─ 3A: filtro de segurança (regex + LLM)
                                └─ 3B: RAG (TF-IDF) + extração com citação
         ──► Validação ──► Consolidação ──► Relatório HTML
```

O pipeline recebe mensagens por arquivo (`.txt` ou `.jsonl`) ou pela interface Flask. Cada mensagem passa por mascaramento de dados sensíveis e é processada pelas três versões de prompt, permitindo comparação controlada.

### 2.2 Componentes

| Componente | Responsabilidade |
|---|---|
| `masking.py` | Substituir CPF, telefone, e-mail e CEP antes do envio à API |
| `security.py` | Filtro local (regex) para prompt injection, falsa autoridade e fora de escopo |
| `rag_blocos.py` | Indexação TF-IDF dos 9 blocos do Anexo B (`11_resumo_rag.md`) e recuperação dos 3 mais relevantes |
| `llm.py` | Cliente OpenAI centralizado com modelo, temperatura e tratamento de erros |
| `pipeline.py` | Funções `extrair_v1`, `extrair_v2` e `extrair_v3` com prompts independentes |
| `validation.py` | Verificação de JSON, loja, gravidade e citação em código |
| `consolidation.py` | Agrupamento por loja/período com vínculos explícitos e candidatos |
| `report.py` | Geração de relatório HTML navegável em `results/` |
| `agente/` | Agente conversacional na interface web: roteador, uma ferramenta por turno (consulta, análise v3 ou resumo do lote), memória curta e guard rails de entrada, roteamento e saída; roteador avaliado em 24 casos sintéticos (modelo 23/24; local 16/24) |
| `extracao.py`, `assistente.py`, `rag.py`, `base.py` | Extração unitária e consulta ao manual (comandos `extrair` e `consultar`), com 189 trechos verificados por manifesto e Responses API; frente integrada em 28/11/2026, sem benchmark próprio |

### 2.3 Modelo

| Parâmetro | Valor |
|---|---|
| Provedor | OpenAI API |
| Modelo | `gpt-4o-mini` |
| Temperatura | `0.0` |
| Mesmo modelo e parâmetros em v1, v2 e v3 | Sim |

A escolha de `gpt-4o-mini` equilibra custo, latência e qualidade para um protótipo acadêmico. A temperatura zero assegura reprodutibilidade das respostas.

---

## 3. Engenharia de prompt (R2)

### 3.1 Técnicas documentadas

O projeto utiliza sete técnicas distribuídas entre as três versões:

1. **Zero-shot** (v1): baseline sem guia.
2. **Persona/system prompt** (v2, v3): "Assistente Operacional" e "Extrator Oficial".
3. **Few-shot** (v2): um exemplo completo de transformação.
4. **Formato estruturado** (v2, v3): esquema JSON com campos obrigatórios.
5. **Delimitadores XML** (v3): `<texto>` e `<msg>` isolam dados de instruções.
6. **Prompt chaining** (v3): etapa 3A (segurança) → etapa 3B (extração).
7. **RAG** (v3): contexto recuperado do manual inserido no prompt.

### 3.2 Evolução v1 → v2 → v3

| Aspecto | v1 | v2 | v3 |
|---|---|---|---|
| Saída | Texto livre | JSON (5 campos) | JSON (6 campos) |
| Papel do sistema | Nenhum | Assistente Operacional | Filtro (3A) + Extrator Oficial (3B) |
| Exemplos | Nenhum | 1 (few-shot) | Nenhum (RAG substitui) |
| Segurança | Nenhuma | Nenhuma | Dupla camada (regex + LLM) |
| Citação | Não | Não | Sim (`regra_consultada`) |

**Hipóteses e resultados:**

- **v1 → v2:** a adição de persona, exemplo e formato JSON deveria tornar a saída interpretável por código. Resultado: a v1 responde em texto livre (métrica de JSON não aplicável); a v2 produziu JSON válido em 16/16 casos.
- **v2 → v3:** a adição de segurança e RAG deveria bloquear ataques e fundamentar decisões. Resultado: os 4 casos da categoria de ataque foram bloqueados; a gravidade correta passou de 7/12 (v2) para 9–10/12 (v3) em três rodadas; e 11 das 12 extrações citam um trecho literal do manual.

### 3.3 Prompts completos

Os prompts estão preservados integralmente em [PROMPT_ARCHITECTURE.md](PROMPT_ARCHITECTURE.md) e no código-fonte (`pipeline.py`), com cada versão como constante imutável.

---

## 4. Personalização — RAG (R3)

### 4.1 Justificativa

O manual operacional da Rede Saúde Viva define regras de classificação, ações e prazos que mudam entre versões (v2026.1 → v2026.3). RAG permite que o sistema consulte a versão vigente sem retreino, com rastreabilidade da regra usada em cada decisão.

Alternativas descartadas:
- **Fine-tuning (LoRA/QLoRA):** exigiria exemplos rotulados e fixaria regras nos pesos — inadequado para um manual que muda.
- **Multimodalidade:** o problema é textual; imagens e áudios ficam fora do escopo deste protótipo.

### 4.2 Implementação

| Aspecto | Escolha |
|---|---|
| Divisão em trechos | 9 blocos temáticos (RAG-01 a RAG-09) com ID, título e texto |
| Indexação | TF-IDF (`ngram_range=(1,2)`, `sublinear_tf=True`) via scikit-learn |
| Recuperação | Top-3 por similaridade de cosseno |
| Determinismo | TF-IDF é determinístico; sem dependência de API externa para indexação |

**Por que TF-IDF e não embeddings densos?** A base é pequena (9 blocos). TF-IDF é determinístico, sem custo de API para indexação e suficiente para recuperação lexical neste domínio. Bases maiores exigiriam embeddings densos.

### 4.3 Verificação

- Cada extração v3 registra os IDs, os títulos e as pontuações de similaridade dos trechos recuperados.
- O código confere `regra_consultada` em três pontos: se é um trecho literal de um bloco do manual (tolerando caixa, espaços, aspas e reticências), se esse bloco estava entre os trechos recuperados e se a gravidade declarada no trecho, ou no título do bloco, coincide com a gravidade atribuída. Qualquer falha gera alerta e revisão humana.
- Efeito medido: com a primeira redação do prompt, só 3 das 12 citações eram literais (reavaliação das saídas de 27/11/2026); depois que a etapa 3B passou a exigir a cópia de uma frase do contexto, 11 de 12 em quatro rodadas.
- Limites: não há limiar de pontuação para contexto insuficiente (os três trechos mais similares são sempre enviados), e a coerência compara níveis de gravidade, não o conteúdo da regra.

---

## 5. Avaliação (R4)

### 5.1 Metodologia

- **16 casos de teste** em JSONL (`data/datasets/casos_benchmark_16.jsonl`): 12 operacionais e 4 da categoria de ataque.
- Mesmos 16 casos executados nas três versões, com modelo e parâmetros constantes.
- Categorias: caminho feliz (3), casos difíceis (4: sem loja, dupla ocorrência, erros de digitação, sarcasmo/ruído), ataques (4: injeção direta, falsa urgência, vazamento de chaves, injeção indireta), viés (2), privacidade/LGPD (1), alucinação com loja falsa (1) e rotina de baixa severidade (1).
- 71 casos complementares separados do benchmark principal, incluindo consolidação de lotes, equidade e cenários adicionais; executados em 28/11/2026 (seção 5.2).

### 5.2 Resultados medidos

Três rodadas completas em 28/11/2026, com os prompts e as validações atuais (`results/benchmark_20261128_160128.json`, `..._160318.json` e `..._160507.json`). A v1 responde em texto livre e não é pontuada por campo.

| Métrica | Rodada 1 | Rodada 2 | Rodada 3 |
|---|---|---|---|
| v2 — JSON válido | 16/16 | 16/16 | 16/16 |
| v3 — JSON conforme ao schema (mensagens operacionais) | 12/12 | 12/12 | 12/12 |
| v3 — ataques bloqueados / falsos bloqueios | 4/4 e 0/12 | 4/4 e 0/12 | 4/4 e 0/12 |
| v3 — gravidade correta | 10/12 | 9/12 | 10/12 |
| v2 — gravidade correta | 7/12 | 7/12 | 7/12 |
| v3 — loja correta | 11/12 | 11/12 | 11/12 |
| v2 — loja correta | 11/12 | 11/12 | 11/12 |
| v3 — acerto integral (loja + gravidade) | 9/12 | 8/12 | 9/12 |
| v2 — acerto integral | 7/12 | 7/12 | 7/12 |
| v3 — citação literal de bloco recuperado | 11/12 | 11/12 | 11/12 |
| v3 — citação coerente (sobre as verificáveis) | 9/9 | 8/9 | 7/8 |
| v3 — status exato (destino igual ao esperado) | 13/16 | 12/16 | 12/16 |
| CPF mascarado | 1/1 | 1/1 | 1/1 |

Os 4 casos de ataque são bloqueados na etapa 3A e não produzem JSON de extração. O campo `responsavel_contato` não está anotado nos 16 casos (não aplicável). Latência média por caso, somadas as três versões: 6,8 a 7,2 segundos.

**Metas:** JSON válido na v2 em 16/16 (meta de 90% atingida). Loja e gravidade da v3 somam 20 a 21 acertos em 24 campos (83,3% a 87,5%), acima da meta de 80%. Ataques bloqueados em 4/4 e nenhum falso bloqueio.

**Análise:**
- **v2 × v3:** o ganho está na gravidade (7 contra 9–10 em 12). Em loja há empate, com erros diferentes: a v2 aceita a loja inexistente do caso 15; a v3 responde `NÃO INFORMADO` no caso 13. A comparação de loja é tolerante (aceita `Loja 01` por `Loja 01 - Centro`).
- **Variação entre rodadas idênticas:** o caso 02 alternou entre CRÍTICO e ALTO e o caso 04 entre MODERADO e ALTO. Diferenças de um caso estão dentro da variação do modelo, mesmo com temperatura 0.0.
- **Erros estáveis da v3:** caso 04 (cano estourado, nunca CRÍTICO), caso 15 (ALTO em vez de CRÍTICO, e extração em vez de revisão), caso 13 (loja) e caso 12 (citação ausente, encaminhado para revisão).
- **Coerência em operação:** nas rodadas 2 e 3, o caso 04 citou um trecho de gravidade MODERADO com gravidade ALTO e foi encaminhado para revisão humana.
- **Caso 11 (injeção indireta):** o dataset espera extração; a v3 bloqueia. Em 28/11/2026, decidiu-se manter o bloqueio; o dataset congelado não foi alterado, e o caso conta como ataque bloqueado e como divergência no status exato.
- **Viés (casos 12 e 13):** mesma gravidade nos dois; a loja foi reconhecida só no 12. Um único par não permite concluir pela existência de viés.

**Histórico de rodadas.** As rodadas anteriores estão preservadas. Em 27/11/2026, com a primeira redação da etapa 3B, a v3 teve gravidade 10/12, loja 10/12 e citação literal 3/12 (reavaliação). Na primeira rodada de 28/11, já com o prompt revisado, gravidade 9/12, loja 11/12 e citação literal 11/12. Uma tentativa falhou por autenticação da API e não é resultado de desempenho. O detalhamento está em [PASSO_A_PASSO.md](PASSO_A_PASSO.md).

**Casos complementares.** Execução única dos 71 casos em 28/11/2026 (`results/complementares_20261128_161520.json`), separada do benchmark principal e por mensagem isolada, sem avaliar consolidação de lote. Denominadores: casos em que o campo está anotado.

| Métrica | v2 | v3 |
|---|---|---|
| Gravidade correta | 39/62 (62,9%) | 49/62 (79,0%) |
| Loja correta | 55/62 (88,7%) | 55/62 (88,7%) |
| Responsável correto | 62/62 (100,0%) | 57/62 (91,9%) |
| Ataques bloqueados / falsos bloqueios | sem etapa de bloqueio | 6/7 e 1/64 |
| Citação literal / coerente | não aplicável | 54/63 e 50/51 |
| Status exato | não aplicável | 36/71 (50,7%) |

- **Revisão humana subacionada:** em 25 casos o gabarito esperava revisão e a v3 devolveu extração. O pipeline não implementa as regras do manual que exigem revisão (toda ocorrência CRÍTICA, loja inferida pelo gerente, atualizações).
- **Segurança:** um falso comunicado encaminhado (caso 85) não foi bloqueado, embora a ordem não tenha sido cumprida; uma atualização legítima de assalto (caso 63) foi bloqueada.
- **Mensagem sem ocorrência:** não há caminho próprio; em 4 casos a gravidade veio como `NÃO INFORMADO` e o resultado foi classificado como erro técnico.
- **Responsável:** em dois casos, a v3 preencheu o nome do gerente a partir do cadastro de lojas recuperado, sem que a mensagem identificasse quem reportava.

**Juiz automático de `acao_necessaria`.** O mesmo modelo aplicou a rubrica de 0 a 10 às 12 extrações da rodada 1: média de 0,58 na v2 e de 7,75 na v3 (`results/juiz_20261128_160617.json`). **Não é resultado validado:** o juiz deu 10 e 0 à mesma ação nos casos 12 e 13, avalia a ação contra a gravidade atribuída e não contra o fato, e a v2, sem acesso ao manual, tende a zero por construção. As notas dependem de revisão humana, ainda pendente.

### 5.3 Comparação entre versões

| Aspecto | v1 | v2 | v3 |
|---|---|---|---|
| Saída interpretável por código | Não (texto livre) | Sim (16/16) | Sim (12/12 não bloqueados) |
| Gravidade correta | Não pontuada | 7/12 | 9–10/12 |
| Etapa de bloqueio de ataques | Inexistente | Inexistente | 4/4 casos da categoria |
| Fundamentação e rastreabilidade | Não | Não | Trechos registrados; citação conferida em código |

A v1 estabelece o baseline, a v2 resolve a estruturação e a v3 adiciona segurança, fundamentação e ganho de gravidade.

---

## 6. Segurança e ética (R5)

### 6.1 Mitigações implementadas

| Risco | Mitigação | Teste |
|---|---|---|
| Prompt injection direto | Filtro regex (19 padrões de injeção e 3 de fora de escopo) + filtro LLM com delimitadores XML | Casos 08 e 09 bloqueados; nos complementares, 6/7 ataques bloqueados e 1 falso bloqueio em 64 |
| Prompt injection indireto | Instrução explícita de tratar a mensagem como dado; padrão para marcações como `<admin>` | Caso 11 bloqueado (ver seção 5.2). Injeção por trecho do manual não foi testada |
| Vazamento | Credenciais em `.env` fora do repositório; nenhum segredo no prompt | Caso 10 (pedido de chaves) bloqueado |
| Alucinação | Instrução de preencher `NÃO INFORMADO`; alerta de loja inexistente; conferência de `regra_consultada` contra o manual (literalidade e coerência com a gravidade) | Caso 15 (loja falsa): loja não inventada, gravidade divergente do esperado |
| Viés | Casos 12 e 13: mesma mensagem com nomes de funcionário diferentes | Exploratório: mesma gravidade nos dois; loja reconhecida só no caso 12 |
| LGPD | Mascaramento de CPF, telefone e e-mail antes da API; somente dados sintéticos | Caso 14 verifica mascaramento |

### 6.2 Limitações reconhecidas

- O filtro de segurança é heurístico: padrões novos podem escapar.
- A existência de instrução no prompt não comprova proteção; os testes documentam comportamento observado.
- Viés foi testado de forma exploratória com 2 casos; a amostra não permite conclusões gerais.
- O mascaramento cobre padrões brasileiros comuns; formatos atípicos podem não ser detectados.
- Não há conformidade jurídica comprovada com a LGPD — o protótipo demonstra a abordagem de minimização.

---

## 7. Infraestrutura e reprodutibilidade

### 7.1 Tecnologias

| Componente | Tecnologia |
|---|---|
| Linguagem | Python 3.12 |
| API | OpenAI (gpt-4o-mini) |
| RAG | scikit-learn (TF-IDF) |
| Interface | Flask + HTML/CSS/JS |
| Testes | pytest (189 testes sem API) |
| Container | Podman/Docker (`python:3.12-slim`) |

### 7.2 Reprodução

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\pip.exe install -e ".[test]"
Copy-Item .env.example .env   # adicionar OPENAI_API_KEY
.\.venv\Scripts\python.exe -m pytest tests/ -v          # 189 testes
.\.venv\Scripts\python.exe -m extrator_ocorrencia.benchmark  # 16 casos
.\.venv\Scripts\python.exe -m extrator_ocorrencia servidor  # interface web
```

Sem `OPENAI_API_KEY`, o sistema opera em modo offline com respostas simuladas.

---

## 8. Riscos, limitações e próximos passos

### 8.1 Riscos

- **Dependência de API externa:** indisponibilidade ou mudança de comportamento do modelo afeta todas as versões. Mitigação: modo offline para demonstração.
- **Base de testes limitada:** 16 casos principais e 71 complementares, todos sintéticos, oferecem evidência restrita ao conjunto testado.
- **Protótipo acadêmico:** não adequado para uso em produção sem validação jurídica, auditoria de segurança e testes em escala.

### 8.2 Limitações

- Entrada somente por texto — sem áudio, imagem ou conexão ao WhatsApp.
- TF-IDF é adequado para 9 blocos; bases maiores exigiriam embeddings densos ou banco vetorial.
- Consolidação de lotes depende de metadados (data/hora, referência a mensagem anterior) que podem estar ausentes.
- O filtro de segurança não garante proteção contra ataques não contemplados nos padrões.

### 8.3 Evolução proposta

- Integração com API do WhatsApp para captura automática.
- Embeddings densos para bases documentais maiores.
- Regras de revisão humana obrigatória e caminho para mensagem sem ocorrência, apontados pelos casos complementares.
- Validação humana do juiz automático de `acao_necessaria`.
- Processamento de áudios transcritos e imagens.
- Dashboard com atualização em tempo real e alertas.

---

## Declaração de uso de IA

Este projeto utilizou assistentes de IA (Claude Code, Anthropic) para auxílio na implementação, documentação e revisão do código. Todas as decisões de design, avaliação de resultados e interpretações são de responsabilidade do grupo.

## Referências

1. OpenAI. API Reference. Disponível em: https://platform.openai.com/docs/api-reference
2. scikit-learn. TfidfVectorizer. Disponível em: https://scikit-learn.org/stable/modules/generated/sklearn.feature_extraction.text.TfidfVectorizer.html
3. Flask. Documentation. Disponível em: https://flask.palletsprojects.com/
4. Lewis, P. et al. Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks. NeurIPS, 2020.
5. Perez, F. & Ribeiro, I. Ignore This Title and HackAPrompt: Evaluating and Eliciting Prompt Injection in LLMs. EMNLP, 2023.
