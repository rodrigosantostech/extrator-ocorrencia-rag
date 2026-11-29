# Clarify — Decisões de esclarecimento

**Atualizado em:** 26/11/2026

| Pergunta | Decisão | Data |
|---|---|---|
| Tecnologia de interface | Flask + HTML/CSS/JS | 25/11/2026 |
| Chave da API OpenAI | Usuário já possui; configurar via `.env` | 25/11/2026 |
| Modelo | gpt-4o-mini | 25/11/2026 |
| Temperatura | 0.0 (determinístico) | 25/11/2026 |
| Modo offline | Implementado como fallback automático | 25/11/2026 |
| RAG | TF-IDF com scikit-learn, top-3 trechos | 25/11/2026 |
| Container runtime | Podman (usuário usa localmente) | 26/11/2026 |
| Testes | pytest com 189 testes sem API | 26/11/2026 |
| Normalização de loja | Remover sufixos como "(SP)" antes da validação | 25/11/2026 |
| Prompt v2 | Chaves simples no template (não f-string) | 25/11/2026 |
