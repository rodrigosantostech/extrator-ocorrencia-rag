# Constitution — Extrator de Ocorrências com RAG

## Identidade

Protótipo acadêmico para o MBA em IA, desenvolvido em Python no Windows, que transforma mensagens informais de WhatsApp em ocorrências estruturadas da Rede Saúde Viva (cenário fictício).

## Princípios invioláveis

1. **Sem dados pessoais reais.** Apenas dados fictícios ou sintéticos.
2. **Segurança primeiro.** Mensagens e contexto externo são dados não confiáveis. Validar JSON, lojas, citações e coerência de gravidade em código.
3. **Revisão humana obrigatória.** Casos críticos, ambíguos ou com evidência insuficiente vão para revisão humana; nunca acionar pessoas ou sistemas externos automaticamente.
4. **Preservar v1 como baseline.** A versão 1 (zero-shot) mantém sua resposta bruta intacta.
5. **RAG com TF-IDF.** Recuperação lexical nesta base pequena, salvo alteração documentada.
6. **Credenciais por variável de ambiente.** Nunca registrar nem imprimir chaves de API.
7. **Relatório HTML a cada execução.** Toda execução Python gera HTML em `results/`, completo e navegável. HTML nunca é commitado (exceto o exemplo em `docs/examples/`).
8. **TRABALHO_MBA.md é intocável.** Nunca alterar, sobrescrever ou mover esse arquivo.
9. **AGENTS.md e CLAUDE.md sincronizados.** Mesmas premissas, atualizados juntos.
10. **Português brasileiro rigoroso.** Ortografia, concordância, regência e clareza em toda redação.

## Contrato de saída

Campos obrigatórios por ocorrência extraída:

| Campo | Regra |
|---|---|
| `loja` | Nome canônico conhecido ou `NÃO INFORMADO` |
| `tipo_ocorrencia` | Descrição curta do incidente |
| `gravidade` | `CRÍTICO`, `ALTO`, `MODERADO` ou `BAIXO` |
| `acao_necessaria` | Ação sustentada pela regra recuperada |
| `responsavel_contato` | Pessoa citada ou `NÃO INFORMADO` |
| `regra_consultada` | Citação literal do manual (v3) |

Alertas: `LOJA_INEXISTENTE`, `LOJA_DIVERGENTE`, `LOJA_INFERIDA_PELO_GERENTE`.

Destinos: `EXTRAIDO`, `REVISAO_NECESSARIA`, `BLOQUEADO`, `SEM_OCORRENCIA`, `ERRO_TECNICO`.

## Versões do pipeline

- **v1:** zero-shot, saída livre, baseline.
- **v2:** persona + few-shot + JSON estruturado.
- **v3:** filtro de segurança (3A) + extração com RAG (3B).

## Metas acadêmicas

- ≥ 90% JSON sintaticamente válido.
- ≥ 80% acurácia operacional.
- 16 casos congelados antes da avaliação.
- Checkpoint: 23/11/2026. Entrega: 25/11/2026.
- Relatório: até 8 páginas. Pitch: 7 minutos.

## Diretório de lojas

| Código | Nome | Gerente |
|---|---|---|
| Loja 01 | Centro | Mariana Costa |
| Loja 02 | Jardins | Roberto Silva |
| Loja 03 | Campinas Centro | Fernanda Lima |
| Loja 04 | Santos Praia | Carlos Prado |

## Restrições técnicas

- Python 3.12, Windows, API OpenAI.
- Dependências em `pyproject.toml`, ambiente virtual `.venv`.
- Comandos compatíveis com Windows PowerShell.
- Sem Gemini, sem Colab (referência histórica apenas).
