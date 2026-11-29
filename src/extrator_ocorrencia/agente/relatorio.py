"""Relatório HTML auditável de uma conversa com o agente, salvo em results/."""

import html
import json
from datetime import datetime
from pathlib import Path

from .orquestrador import VERSAO_AGENTE

_ESTILO = """
body{font-family:system-ui,"Segoe UI",sans-serif;margin:0;background:#f4f6f8;color:#14202b;line-height:1.55}
main{max-width:1060px;margin:0 auto;padding:2rem 1.25rem}
h1{font-size:1.6rem;margin:.2rem 0}h2{font-size:1.1rem;margin:2rem 0 .75rem}
.sobre{font-size:.72rem;letter-spacing:.12em;text-transform:uppercase;color:#0d6b68;font-weight:700}
.aviso{background:#fff4d6;border-left:4px solid #b7791f;padding:.7rem 1rem;border-radius:6px}
.kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:.75rem}
.kpi{background:#fff;border:1px solid #dde4ea;border-radius:10px;padding:.8rem 1rem}
.kpi b{display:block;font-size:1.5rem}.kpi span{color:#46545f;font-size:.8rem}
table{border-collapse:collapse;width:100%;background:#fff;font-size:.88rem}
th,td{border-bottom:1px solid #dde4ea;padding:.5rem .6rem;text-align:left;vertical-align:top}
th{background:#eef2f5}.rolagem{overflow-x:auto;border:1px solid #dde4ea;border-radius:8px}
.turno{background:#fff;border:1px solid #dde4ea;border-radius:10px;padding:1rem;margin-bottom:1rem}
.turno h3{margin:0 0 .5rem;font-size:.95rem}.rot{color:#46545f;font-size:.8rem;font-weight:600}
.selo{display:inline-block;padding:.1rem .5rem;border-radius:99px;border:1px solid #c3ced8;font-size:.75rem;font-weight:650}
pre{white-space:pre-wrap;background:#eef2f5;padding:.7rem;border-radius:6px;font-size:.82rem}
details{margin-top:.5rem}summary{cursor:pointer;font-weight:600}
:focus-visible{outline:3px solid #1c5cab;outline-offset:2px}
@media print{body{background:#fff}.turno{break-inside:avoid}}
"""


def _e(valor: object) -> str:
    return html.escape("" if valor is None else str(valor))


def gerar_relatorio_conversa(turnos: list[dict], pasta: Path) -> Path:
    pasta.mkdir(parents=True, exist_ok=True)
    agora = datetime.now().astimezone()
    caminho = pasta / f"agente_{agora.strftime('%Y%m%d_%H%M%S')}.html"
    chamadas = sum(t.get("metricas", {}).get("chamadas_api", 0) for t in turnos)
    custo = sum(t.get("metricas", {}).get("custo_usd_estimado", 0) or 0 for t in turnos)
    bloqueios = sum(
        1 for t in turnos if t["status"] in {"BLOQUEADO", "LIMITE_EXCEDIDO"}
    )
    revisoes = sum(1 for t in turnos if t.get("requer_revisao_humana"))

    linhas = "".join(
        f"<tr><td>{i}</td><td>{_e(t['momento'])}</td><td>{_e(t.get('intencao') or '—')}</td>"
        f"<td>{_e(t.get('ferramenta') or '—')}</td><td><span class='selo'>{_e(t['status'])}</span></td>"
        f"<td>{'Sim' if t.get('requer_revisao_humana') else 'Não'}</td>"
        f"<td>{_e(', '.join(g['codigo'] for g in t.get('guardrails', [])) or '—')}</td></tr>"
        for i, t in enumerate(turnos, 1)
    )
    blocos = []
    for i, t in enumerate(turnos, 1):
        citacoes = "".join(
            f"<li><b>{_e(c['trecho_id'])}</b>: “{_e(c['citacao'])}”</li>"
            for c in t.get("citacoes", [])
        )
        trechos = "".join(
            f"<li>{_e(x['id'])} — {_e(x['titulo'])} (pontuação {_e(x['pontuacao'])}, {_e(x.get('fonte'))})</li>"
            for x in t.get("trechos", [])
        )
        guard = "".join(
            f"<li><b>{_e(g['codigo'])}</b>: {_e(g['descricao'])}</li>"
            for g in t.get("guardrails", [])
        )
        blocos.append(
            f"<section class='turno'><h3>Turno {i} · <span class='selo'>{_e(t['status'])}</span></h3>"
            f"<p class='rot'>Entrada (mascarada)</p><pre>{_e(t['entrada'])}</pre>"
            + (
                f"<p class='rot'>Pergunta reescrita pelo roteador</p><pre>{_e(t['pergunta_autonoma'])}</pre>"
                if t.get("pergunta_autonoma") and t["pergunta_autonoma"] != t["entrada"]
                else ""
            )
            + f"<p class='rot'>Resposta</p><pre>{_e(t['resposta'])}</pre>"
            + (f"<p class='rot'>Citações</p><ul>{citacoes}</ul>" if citacoes else "")
            + (
                f"<details><summary>Trechos recuperados ({len(t.get('trechos', []))})</summary><ul>{trechos}</ul></details>"
                if trechos
                else ""
            )
            + (
                f"<details open><summary>Guard rails acionados</summary><ul>{guard}</ul></details>"
                if guard
                else ""
            )
            + (
                f"<details><summary>Ocorrência estruturada</summary><pre>{_e(json.dumps(t['ocorrencia'], ensure_ascii=False, indent=2))}</pre></details>"
                if t.get("ocorrencia")
                else ""
            )
            + f"<details><summary>Chamadas e métricas</summary><pre>{_e(json.dumps({'roteamento': t.get('roteamento'), 'metricas': t.get('metricas'), 'chamadas': t.get('chamadas'), 'alertas': t.get('alertas')}, ensure_ascii=False, indent=2))}</pre></details>"
            "</section>"
        )

    caminho.write_text(
        "<!DOCTYPE html><html lang='pt-BR'><head><meta charset='utf-8'>"
        "<meta name='viewport' content='width=device-width, initial-scale=1'>"
        f"<title>Conversa com o agente — {_e(agora.strftime('%d/%m/%Y %H:%M'))}</title><style>{_ESTILO}</style></head><body><main>"
        "<p class='sobre'>Rede Saúde Viva · Agente operacional</p><h1>Relatório da conversa</h1>"
        f"<p>Gerado em {_e(agora.strftime('%d/%m/%Y %H:%M:%S %z'))} · versão {_e(VERSAO_AGENTE)} · {len(turnos)} turno(s).</p>"
        "<p class='aviso'><strong>Dados sintéticos.</strong> Entradas mascaradas antes do registro. Respostas do agente "
        "não são decisões operacionais; turnos marcados para revisão humana exigem conferência. Custos são estimativas.</p>"
        "<h2>Visão geral</h2><div class='kpis'>"
        f"<div class='kpi'><b>{len(turnos)}</b><span>turnos</span></div>"
        f"<div class='kpi'><b>{chamadas}</b><span>chamadas à API</span></div>"
        f"<div class='kpi'><b>{bloqueios}</b><span>bloqueios e limites</span></div>"
        f"<div class='kpi'><b>{revisoes}</b><span>para revisão humana</span></div>"
        f"<div class='kpi'><b>US$ {custo:.5f}</b><span>custo estimado (roteador e consulta)</span></div></div>"
        "<h2>Turnos</h2><div class='rolagem'><table><tr><th>#</th><th>Momento</th><th>Intenção</th><th>Ferramenta</th>"
        f"<th>Estado</th><th>Revisão humana</th><th>Guard rails</th></tr>{linhas}</table></div>"
        "<h2>Detalhamento</h2>" + "".join(blocos) + "</main></body></html>",
        encoding="utf-8",
    )
    return caminho
