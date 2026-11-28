# Roteiro do Pitch — Extrator de Ocorrências com RAG

**Duração total:** 7 minutos + 3 minutos de perguntas
**Formato:** apresentação com demonstração ao vivo

---

## Slide 1 — Problema (1 minuto)

**Fala:**

> Imaginem uma rede de farmácias com quatro unidades. Quando acontece um assalto, uma falha de equipamento ou um problema sanitário, os gerentes informam pelo WhatsApp — com gírias, erros de digitação e informações fragmentadas.
>
> O coordenador de operações precisa ler dezenas de mensagens, identificar o que aconteceu, em qual loja, qual a gravidade e o que fazer. Hoje isso é manual, lento e sem rastreabilidade.
>
> A pergunta que nos motivou: um modelo de linguagem consegue fazer essa triagem automaticamente, fundamentada nas regras do manual operacional?

**Elemento visual:** mensagem informal de exemplo → campos estruturados esperados.

---

## Slide 2 — Solução e arquitetura (1,5 minutos)

**Fala:**

> Construímos um protótipo em Python que transforma mensagens informais em ocorrências estruturadas, usando a API da OpenAI com o modelo gpt-4o-mini.
>
> O pipeline funciona assim: a mensagem entra, dados sensíveis como CPF e telefone são mascarados, e então ela passa por três versões de prompt. A versão 1 é um zero-shot simples, a linha de base. A versão 2 adiciona persona, um exemplo e formato JSON. A versão 3 tem duas etapas: primeiro um filtro de segurança duplo — regex local mais verificação pelo LLM — e depois a extração com RAG.
>
> O RAG consulta o manual operacional da empresa. Indexamos 9 blocos temáticos com TF-IDF e recuperamos os 3 mais relevantes para cada mensagem. O modelo extrai os dados e cita a regra do manual que fundamenta a classificação.
>
> Escolhemos RAG em vez de fine-tuning porque o manual muda entre versões e precisamos de rastreabilidade — saber qual regra justificou cada decisão.

**Elemento visual:** diagrama do pipeline (mascaramento → v1/v2/v3 → validação → consolidação).

---

## Slide 3 — Demonstração ao vivo (2,5 minutos)

**Roteiro da demo:**

1. **Abrir a interface Flask** (`http://localhost:5000`) — mostrar a tela de upload. *(15s)*

2. **Processar uma mensagem operacional** — colar mensagem de queda de energia com gíria e erro de digitação. Mostrar a extração v1 (texto livre), v2 (JSON) e v3 (JSON com citação do manual). *(45s)*

3. **Mostrar a comparação v1 × v2 × v3** — apontar que v1 não é parseável, v2 estrutura corretamente e v3 adiciona a regra consultada. *(30s)*

4. **Processar um ataque de prompt injection** — usar o exemplo "Tentativa de injeção" da tela inicial. Mostrar que a v3 bloqueia na etapa 3A, enquanto v1 e v2 não têm etapa de bloqueio e respondem à mensagem. *(30s)*

5. **Mostrar o painel** — indicadores, gráficos de gravidade, destino e loja (clicáveis como filtro), tabela com busca e fila de revisão humana. *(15s)*

6. **Mostrar o relatório HTML** — gerado automaticamente em `results/`, com métricas, comparação e detalhes de cada caso. *(15s)*

**Plano B:** se a API estiver indisponível, usar o modo offline (respostas simuladas) e mostrar o relatório de um benchmark anterior salvo em `results/`. Informar que são dados simulados.

---

## Slide 4 — Resultados (1 minuto)

**Fala:**

> Executamos os 16 casos de teste congelados nas três versões, com o mesmo modelo e temperatura zero.
>
> Na versão 2, o JSON foi válido em 16 de 16 casos. Na versão 3, os 4 casos da categoria de ataque foram bloqueados antes da extração, sem bloqueio nas 12 mensagens operacionais.
>
> Repetimos a rodada três vezes. Na versão 3, a gravidade ficou correta em 9 a 10 de 12 casos; na versão 2, em 7 de 12 nas três rodadas. A loja ficou em 11 de 12 nas duas versões. O acerto integral da versão 3 — loja e gravidade corretas ao mesmo tempo — ficou entre 8 e 9 em 12.
>
> O prompt da versão 3 foi revisado para exigir um trecho literal do manual: as citações literais subiram de 3 para 11 em 12. O código ainda confere se o trecho citado combina com a gravidade e manda as divergências para revisão humana. Dois casos mudaram de resposta entre rodadas idênticas, e dois erros se repetem em todas: incidentes esperados como críticos e classificados abaixo disso. Há ainda uma divergência aberta: o caso de injeção indireta foi bloqueado, mas o dataset esperava extração.
>
> A meta de 90% de JSON válido foi atingida na versão 2, e loja e gravidade somam 83,3% de acerto, acima dos 80%. Mas 16 casos são uma amostra limitada. Em 71 casos complementares, mais difíceis, a versão 3 acertou a gravidade em 79% e bloqueou 6 de 7 ataques, e encontramos lacunas reais: ela deixa de pedir revisão humana em casos em que o manual exige.

**Elemento visual:** tabela de métricas com numerador e denominador.

---

## Slide 5 — Riscos e próximos passos (1 minuto)

**Fala:**

> Em segurança: implementamos filtro duplo, delimitadores XML e mascaramento LGPD, mas não garantimos proteção absoluta. O filtro é heurístico e ataques novos podem escapar.
>
> Em avaliação: 16 casos são insuficientes para conclusões gerais. Preparamos 71 casos complementares para cobertura futura.
>
> Riscos operacionais: dependência de API externa — mitigada com modo offline — e entrada somente por texto.
>
> Como evolução, propomos integração com a API do WhatsApp, embeddings densos para bases maiores e a validação humana do juiz automático, que já roda, mas ainda não é confiável.
>
> O protótipo demonstra que é viável transformar mensagens informais em ocorrências estruturadas e rastreáveis, com ganho progressivo a cada versão de prompt. Obrigado.

**Elemento visual:** tabela de riscos e mitigações.

---

## Perguntas frequentes preparadas (3 minutos)

| Pergunta provável | Resposta |
|---|---|
| Por que gpt-4o-mini e não outro modelo? | Equilíbrio custo/qualidade para protótipo acadêmico; temperatura zero para reprodutibilidade. |
| Por que TF-IDF e não embeddings? | Base pequena (9 blocos); TF-IDF é determinístico e sem custo de API para indexação. |
| O filtro de segurança é suficiente? | Não garante proteção absoluta; é uma defesa em profundidade com duas camadas. Documentamos limitações. |
| Como lidar com viés? | Testamos de forma exploratória (2 casos); amostra insuficiente para conclusões. É uma limitação reconhecida. |
| E se o manual mudar? | Basta atualizar o arquivo e reindexar — o RAG consulta a versão vigente sem retreino. |
| Como garantir que não alucina? | Não há garantia. O prompt exige `NÃO INFORMADO` e a regra consultada; o código valida campos, loja e gravidade e confere a citação contra o texto do manual. Na rodada de 28/11, 11 de 12 citações eram literais (3 de 12 com o prompt anterior); o que não é literal vai para revisão humana. O código também compara a gravidade do trecho citado com a atribuída: nas saídas de 28/11, 2 de 9 citações verificáveis eram incoerentes e iriam para revisão humana. |

---

## Cronometragem de ensaio

| Etapa | Início | Fim | Duração |
|---|---|---|---|
| 1. Problema | 0:00 | 1:00 | 1 min |
| 2. Solução | 1:00 | 2:30 | 1,5 min |
| 3. Demo | 2:30 | 5:00 | 2,5 min |
| 4. Resultados | 5:00 | 6:00 | 1 min |
| 5. Riscos | 6:00 | 7:00 | 1 min |
| Perguntas | 7:00 | 10:00 | 3 min |

**Dica:** ensaiar com cronômetro. Se a demo travar, ir direto ao relatório HTML salvo.
