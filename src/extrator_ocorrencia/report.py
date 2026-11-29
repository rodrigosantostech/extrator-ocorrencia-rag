"""Geração do relatório HTML em results/."""

import html
from datetime import datetime
from pathlib import Path

from . import settings


def gerar_relatorio_html(
    resultados: list[dict], consolidado: dict | None = None
) -> Path:
    """Gera relatório HTML completo em results/ e retorna o caminho."""
    settings.RESULTADOS.mkdir(parents=True, exist_ok=True)
    agora = datetime.now()
    nome = f"relatorio_{agora.strftime('%Y%m%d_%H%M%S')}.html"
    caminho = settings.RESULTADOS / nome

    linhas_resultados = ""
    for r in resultados:
        ext = r.get("v3", {}).get("json_extraido") or {}
        linhas_resultados += f"""
        <tr>
            <td>{_esc(r.get("mensagem_id", ""))}</td>
            <td>{_esc(r.get("data_hora", ""))}</td>
            <td>{_esc(r.get("remetente", ""))}</td>
            <td>{_esc(ext.get("loja", "—"))}</td>
            <td>{_esc(ext.get("tipo_ocorrencia", "—"))}</td>
            <td><span class="badge-{_esc(ext.get("gravidade", "").lower())}">{_esc(ext.get("gravidade", "—"))}</span></td>
            <td>{_esc(r.get("destino", "—"))}</td>
        </tr>"""

    c = consolidado or {}

    conteudo = f"""<!DOCTYPE html>
<html lang="pt-BR">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Relatório de Execução — {agora.strftime("%d/%m/%Y %H:%M")}</title>
<style>
:root {{ --pri: #1a5276; --bg: #f4f6f9; --card: #fff; --borda: #dce1e7; --txt: #2c3e50; }}
* {{ box-sizing: border-box; margin: 0; padding: 0; }}
body {{ font-family: 'Segoe UI', system-ui, sans-serif; background: var(--bg); color: var(--txt); line-height: 1.6; padding: 1rem; }}
.container {{ max-width: 1100px; margin: 0 auto; }}
h1 {{ color: var(--pri); margin-bottom: 0.5rem; }}
h2 {{ color: var(--pri); margin: 1.5rem 0 0.75rem; font-size: 1.15rem; }}
.meta-box {{ background: var(--card); border: 1px solid var(--borda); border-radius: 8px; padding: 1rem; margin: 1rem 0; }}
.indicadores {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(140px, 1fr)); gap: 0.75rem; margin: 1rem 0; }}
.ind {{ background: var(--card); border: 1px solid var(--borda); border-radius: 8px; padding: 1rem; text-align: center; }}
.ind-val {{ font-size: 1.8rem; font-weight: 700; color: var(--pri); display: block; }}
.ind-lbl {{ font-size: 0.8rem; color: #7f8c8d; }}
table {{ width: 100%; border-collapse: collapse; font-size: 0.85rem; margin: 0.5rem 0; }}
th {{ background: var(--pri); color: white; padding: 0.5rem; text-align: left; }}
td {{ padding: 0.45rem 0.5rem; border-bottom: 1px solid var(--borda); }}
tr:hover {{ background: rgba(26,82,118,0.04); }}
details {{ margin: 0.5rem 0; }}
summary {{ cursor: pointer; font-weight: 600; padding: 0.3rem; background: var(--bg); border-radius: 4px; }}
pre {{ background: white; border: 1px solid var(--borda); padding: 0.5rem; border-radius: 4px; font-size: 0.8rem; white-space: pre-wrap; word-break: break-word; max-height: 250px; overflow-y: auto; }}
.badge-crítico, .badge-critico {{ background: #c0392b; color: white; padding: 2px 6px; border-radius: 3px; font-size: 0.75rem; }}
.badge-alto {{ background: #e67e22; color: white; padding: 2px 6px; border-radius: 3px; font-size: 0.75rem; }}
.badge-moderado {{ background: #f1c40f; color: #333; padding: 2px 6px; border-radius: 3px; font-size: 0.75rem; }}
.badge-baixo {{ background: #2ecc71; color: white; padding: 2px 6px; border-radius: 3px; font-size: 0.75rem; }}
.footer {{ text-align: center; margin-top: 2rem; color: #7f8c8d; font-size: 0.8rem; }}
@media print {{ body {{ padding: 0; }} .container {{ max-width: 100%; }} }}
</style>
</head>
<body>
<div class="container">
<h1>Relatório de Execução</h1>
<div class="meta-box">
    <strong>Data/Hora:</strong> {agora.strftime("%d/%m/%Y %H:%M:%S")} (horário local)<br>
    <strong>Modelo:</strong> {_esc(settings.OPENAI_MODEL)}<br>
    <strong>Temperatura:</strong> {settings.OPENAI_TEMPERATURE}<br>
    <strong>Modo:</strong> {"Offline (fixtures)" if settings.MODO_OFFLINE else "API real"}<br>
    <strong>Manual:</strong> {_esc(str(settings.MANUAL.name))}<br>
    <strong>Total de mensagens:</strong> {len(resultados)}
</div>

<h2>Indicadores</h2>
<div class="indicadores">
    <div class="ind"><span class="ind-val">{c.get("total_mensagens", len(resultados))}</span><span class="ind-lbl">Mensagens</span></div>
    <div class="ind"><span class="ind-val">{c.get("total_ocorrencias", 0)}</span><span class="ind-lbl">Extraídas</span></div>
    <div class="ind"><span class="ind-val">{c.get("total_bloqueios", 0)}</span><span class="ind-lbl">Bloqueios</span></div>
    <div class="ind"><span class="ind-val">{c.get("total_revisao", 0)}</span><span class="ind-lbl">Revisão</span></div>
    <div class="ind"><span class="ind-val">{c.get("total_erros", 0)}</span><span class="ind-lbl">Erros</span></div>
</div>

<h2>Ocorrências</h2>
<table>
<thead><tr><th>ID</th><th>Data/Hora</th><th>Remetente</th><th>Loja</th><th>Tipo</th><th>Gravidade</th><th>Destino</th></tr></thead>
<tbody>{linhas_resultados}</tbody>
</table>

<h2>Comparação v1 × v2 × v3</h2>
{"".join(_detalhe_comparacao(r) for r in resultados)}

<div class="footer">
    <p>Protótipo acadêmico — MBA IA &amp; Multi Agents — Dados fictícios — Gerado automaticamente</p>
</div>
</div>
</body>
</html>"""

    caminho.write_text(conteudo, encoding="utf-8")
    return caminho


def _esc(texto: str) -> str:
    return html.escape(str(texto))


def _detalhe_comparacao(r: dict) -> str:
    v1 = r.get("v1") or {}
    v2 = r.get("v2") or {}
    v3 = r.get("v3") or {}
    return f"""
<details>
<summary>{_esc(r.get("mensagem_id", ""))} — {_esc(r.get("remetente", ""))} ({_esc(r.get("data_hora", ""))})</summary>
<p><strong>Mensagem:</strong> {_esc(r.get("texto", ""))}</p>
<table>
<thead><tr><th>Versão</th><th>Resposta bruta</th><th>Latência (ms)</th><th>Tokens</th></tr></thead>
<tbody>
<tr><td>v1</td><td><pre>{_esc(v1.get("resposta_bruta", ""))}</pre></td><td>{v1.get("latencia_ms", "—")}</td><td>{v1.get("tokens_input", 0)}+{v1.get("tokens_output", 0)}</td></tr>
<tr><td>v2</td><td><pre>{_esc(v2.get("resposta_bruta", ""))}</pre></td><td>{v2.get("latencia_ms", "—")}</td><td>{v2.get("tokens_input", 0)}+{v2.get("tokens_output", 0)}</td></tr>
<tr><td>v3</td><td><pre>{_esc(v3.get("resposta_bruta", ""))}</pre></td><td>{v3.get("latencia_ms", "—")}</td><td>{v3.get("tokens_input", 0)}+{v3.get("tokens_output", 0)}</td></tr>
</tbody>
</table>
</details>"""
