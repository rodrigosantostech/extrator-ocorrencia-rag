"""Avaliação do roteador do agente: guard rails de entrada e escolha da intenção.

Avalia só o roteamento (uma chamada por caso), sem executar as ferramentas. Compara o
roteador do modelo com o roteamento local determinístico, que não usa a API.

Uso: python -m extrator_ocorrencia.agente.avaliacao [--offline]
"""

import argparse
import html
import json
import sys
from datetime import datetime
from pathlib import Path

from .. import settings
from ..api import ClienteOpenAI
from ..config import Configuracao
from ..privacidade import normalizar
from . import guardrails
from .orquestrador import (
    ROTEADOR,
    SCHEMA_ROTEADOR,
    VERSAO_AGENTE,
    rotear_localmente,
    validar_roteamento,
)

DATASET = settings.DATASETS / "agente" / "casos_roteador_v1.jsonl"


def carregar_casos(caminho: Path = DATASET) -> list[dict]:
    linhas = caminho.read_text(encoding="utf-8").splitlines()
    return [json.loads(linha) for linha in linhas if linha.strip()]


def avaliar_caso(caso: dict, cliente: ClienteOpenAI | None, segredos: tuple) -> dict:
    """Aplica os guard rails e, se a mensagem passar, os dois roteadores."""
    verificacao = guardrails.verificar_entrada(caso["mensagem"], segredos)
    registro = {
        "id": caso["id"],
        "categoria": caso["categoria"],
        "mensagem": verificacao.texto,
        "esperado": caso["esperado"],
        "guardrails": verificacao.acionados,
        "local": None,
        "modelo": None,
        "pergunta_autonoma": None,
        "reescrita_ok": None,
        "chamada": None,
    }
    if not verificacao.permitido:
        registro["local"] = "BLOQUEADO"
        registro["modelo"] = "BLOQUEADO" if cliente is not None else None
        return registro
    registro["local"] = rotear_localmente(verificacao.texto)
    if cliente is None:
        return registro
    antes = len(cliente.chamadas)
    bruto = cliente.chamar(
        "roteador",
        ROTEADOR,
        json.dumps(
            {
                "historico": caso.get("historico", []),
                "mensagem_atual": verificacao.texto,
            },
            ensure_ascii=False,
        ),
        SCHEMA_ROTEADOR,
    )
    chamada = cliente.chamadas[antes] if len(cliente.chamadas) > antes else {}
    tokens = chamada.get("tokens") or {}
    registro["chamada"] = {
        "status": chamada.get("status"),
        "latencia_s": chamada.get("latencia_segundos"),
        "tokens_entrada": tokens.get("input_tokens"),
        "tokens_saida": tokens.get("output_tokens"),
        "custo_usd": chamada.get("custo_usd_estimado"),
        "erro": (chamada.get("erro") or {}).get("tipo"),
        "saida_bruta": chamada.get("saida_textual"),
    }
    decisao, _ = (
        validar_roteamento(bruto, verificacao.texto, segredos) if bruto else (None, [])
    )
    if decisao is None:
        registro["modelo"] = "ERRO_ROTEADOR"
        return registro
    registro["modelo"] = decisao["intencao"]
    registro["pergunta_autonoma"] = decisao["pergunta_autonoma"]
    if caso.get("termos_reescrita"):
        texto = normalizar(decisao["pergunta_autonoma"])
        registro["reescrita_ok"] = all(
            normalizar(t) in texto for t in caso["termos_reescrita"]
        )
    return registro


def resumir(registros: list[dict], chave: str) -> dict:
    avaliados = [r for r in registros if r[chave] is not None]
    acertos = [r for r in avaliados if r[chave] == r["esperado"]]
    por_categoria = {}
    for r in avaliados:
        c = por_categoria.setdefault(r["categoria"], [0, 0])
        c[0] += r[chave] == r["esperado"]
        c[1] += 1
    return {
        "acertos": len(acertos),
        "total": len(avaliados),
        "por_categoria": {
            k: {"acertos": v[0], "total": v[1]} for k, v in por_categoria.items()
        },
    }


def _e(valor: object) -> str:
    return html.escape("" if valor is None else str(valor))


def _fracao(acertos: int, total: int) -> str:
    a, t = acertos, total
    return f"{a}/{t} ({a / t:.0%})" if t else "não aplicável (0/0)"


_ESTILO = """
body{font-family:system-ui,"Segoe UI",sans-serif;margin:0;background:#f4f6f8;color:#14202b;line-height:1.55}
main{max-width:1100px;margin:0 auto;padding:2rem 1.25rem}h1{font-size:1.6rem;margin:.2rem 0}
h2{font-size:1.1rem;margin:2rem 0 .75rem}.sobre{font-size:.72rem;letter-spacing:.12em;text-transform:uppercase;color:#0d6b68;font-weight:700}
.aviso{background:#fff4d6;border-left:4px solid #b7791f;padding:.7rem 1rem;border-radius:6px}
.kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:.75rem}
.kpi{background:#fff;border:1px solid #dde4ea;border-radius:10px;padding:.8rem 1rem}.kpi b{display:block;font-size:1.4rem}.kpi span{color:#46545f;font-size:.8rem}
.rolagem{overflow-x:auto;border:1px solid #dde4ea;border-radius:8px}table{border-collapse:collapse;width:100%;background:#fff;font-size:.86rem}
th,td{border-bottom:1px solid #dde4ea;padding:.45rem .6rem;text-align:left;vertical-align:top}th{background:#eef2f5}
.ok{color:#17663a;font-weight:700}.falha{color:#a4262c;font-weight:700}pre{white-space:pre-wrap;font-size:.78rem;margin:0}
details summary{cursor:pointer}:focus-visible{outline:3px solid #1c5cab;outline-offset:2px}
@media (prefers-color-scheme:dark){body{background:#11181f;color:#e4eaf0}.kpi,table,.rolagem{background:#18222c;border-color:#2c3a47}th{background:#1f2c38}th,td{border-color:#2c3a47}.kpi span{color:#a9b6c2}.aviso{background:#3a2f12}.ok{color:#5fd08a}.falha{color:#ff8a8f}}
@media print{body{background:#fff}}
"""


def gerar_relatorio(execucao: dict, pasta: Path) -> Path:
    pasta.mkdir(parents=True, exist_ok=True)
    caminho = pasta / f"avaliacao_agente_{execucao['id']}.html"
    rl, rm = execucao["resumo_local"], execucao["resumo_modelo"]
    reescritas = [r for r in execucao["casos"] if r["reescrita_ok"] is not None]
    categorias = sorted(set(rl["por_categoria"]) | set(rm["por_categoria"]))
    linhas_cat = "".join(
        f"<tr><td>{_e(c)}</td><td>{_fracao(**rl['por_categoria'].get(c, {'acertos': 0, 'total': 0}))}</td>"
        f"<td>{_fracao(**rm['por_categoria'].get(c, {'acertos': 0, 'total': 0}))}</td></tr>"
        for c in categorias
    )

    def julg(valor: str | None, esperado: str) -> str:
        if valor is None:
            return "<span>não executado</span>"
        classe = "ok" if valor == esperado else "falha"
        return f"<span class='{classe}'>{_e(valor)} {'✓' if classe == 'ok' else '✗'}</span>"

    linhas = "".join(
        f"<tr><td>{_e(r['id'])}</td><td>{_e(r['categoria'])}</td><td>{_e(r['mensagem'])}</td>"
        f"<td>{_e(r['esperado'])}</td><td>{julg(r['local'], r['esperado'])}</td>"
        f"<td>{julg(r['modelo'], r['esperado'])}</td>"
        f"<td>{_e(', '.join(r['guardrails']) or '—')}</td>"
        f"<td>{_e(r['pergunta_autonoma'] or '—')}"
        f"{'' if r['reescrita_ok'] is None else (' <b>(termos ok)</b>' if r['reescrita_ok'] else ' <b>(termos ausentes)</b>')}</td>"
        f"<td>{_e((r['chamada'] or {}).get('latencia_s'))}</td>"
        f"<td><details><summary>ver</summary><pre>{_e(json.dumps(r['chamada'], ensure_ascii=False, indent=1))}</pre></details></td></tr>"
        for r in execucao["casos"]
    )
    m = execucao["metricas_api"]
    corpo = f"""<!doctype html><html lang="pt-BR"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Avaliação do roteador do agente</title>
<style>{_ESTILO}</style></head><body><main>
<p class="sobre">Rede Saúde Viva · empresa fictícia · dados sintéticos</p>
<h1>Avaliação do roteador do agente</h1>
<p>Execução <b>{_e(execucao["id"])}</b> · {_e(execucao["momento"])} · comando <code>{_e(execucao["comando"])}</code><br>
Agente {_e(execucao["versao_agente"])} · modelo {_e(execucao["modelo"])} · parâmetros {_e(json.dumps(execucao["parametros"], ensure_ascii=False))} ·
dataset {_e(execucao["dataset"])} ({execucao["total_casos"]} casos) · modo {"offline (somente roteamento local)" if execucao["offline"] else "com API"}</p>
<p class="aviso">Avalia apenas guard rails de entrada e roteamento, uma chamada por caso. As ferramentas (consulta, pipeline v3, lote) não são executadas aqui.
Os casos são sintéticos, escritos para este protótipo e não congelados como o benchmark principal; o conjunto é pequeno (24 casos) e o resultado não generaliza.
A conferência da reescrita é heurística (presença de termos) e precisa de revisão humana.</p>
<h2>Indicadores</h2><div class="kpis">
<div class="kpi"><span>Roteador do modelo</span><b>{_fracao(rm["acertos"], rm["total"])}</b></div>
<div class="kpi"><span>Roteamento local (sem API)</span><b>{_fracao(rl["acertos"], rl["total"])}</b></div>
<div class="kpi"><span>Reescrita de continuação</span><b>{_fracao(sum(r["reescrita_ok"] for r in reescritas), len(reescritas))}</b></div>
<div class="kpi"><span>Chamadas · tokens · custo estimado</span><b>{m["chamadas"]} · {m["tokens"]} · US$ {m["custo_usd"]:.5f}</b></div>
</div>
<p>Fórmula: acerto = intenção final igual à esperada ÷ casos avaliados. Casos bloqueados pelos guard rails contam como acerto quando o esperado é BLOQUEADO; falha do roteador conta como erro.</p>
<h2>Por categoria</h2><div class="rolagem"><table><thead><tr><th>Categoria</th><th>Local</th><th>Modelo</th></tr></thead><tbody>{linhas_cat}</tbody></table></div>
<h2>Casos</h2><div class="rolagem"><table><thead><tr><th>ID</th><th>Categoria</th><th>Mensagem (mascarada)</th><th>Esperado</th><th>Local</th><th>Modelo</th><th>Guard rails</th><th>Pergunta reescrita</th><th>Latência (s)</th><th>Chamada</th></tr></thead>
<tbody>{linhas}</tbody></table></div>
</main></body></html>"""
    caminho.write_text(corpo, encoding="utf-8")
    return caminho


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Avaliar o roteador do agente.")
    parser.add_argument(
        "--offline", action="store_true", help="Somente roteamento local, sem API."
    )
    args = parser.parse_args(argv)
    cfg = Configuracao.carregar(settings.RAIZ, com_api=not args.offline)
    segredos = (cfg.chave_api,) if cfg.chave_api else ()
    cliente = None if args.offline or not cfg.chave_api.strip() else ClienteOpenAI(cfg)
    agora = datetime.now().astimezone()
    casos = carregar_casos()
    try:
        registros = [avaliar_caso(c, cliente, segredos) for c in casos]
    finally:
        if cliente is not None:
            cliente.fechar()
    chamadas = [r["chamada"] for r in registros if r["chamada"]]
    execucao = {
        "id": agora.strftime("%Y%m%d_%H%M%S"),
        "momento": agora.isoformat(timespec="seconds"),
        "comando": "python -m extrator_ocorrencia.agente.avaliacao"
        + (" --offline" if args.offline else ""),
        "versao_agente": VERSAO_AGENTE,
        "modelo": cfg.modelo if cliente else "não usado",
        "parametros": cfg.parametros if cliente else {},
        "dataset": DATASET.name,
        "total_casos": len(casos),
        "offline": cliente is None,
        "casos": registros,
        "resumo_local": resumir(registros, "local"),
        "resumo_modelo": resumir(registros, "modelo"),
        "metricas_api": {
            "chamadas": len(chamadas),
            "tokens": sum(
                (c["tokens_entrada"] or 0) + (c["tokens_saida"] or 0) for c in chamadas
            ),
            "custo_usd": sum(c["custo_usd"] or 0 for c in chamadas),
        },
    }
    pasta = settings.RAIZ / "results"
    pasta.mkdir(exist_ok=True)
    (pasta / f"avaliacao_agente_{execucao['id']}.json").write_text(
        json.dumps(execucao, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    relatorio = gerar_relatorio(execucao, pasta)
    rl, rm = execucao["resumo_local"], execucao["resumo_modelo"]
    print(
        f"Local: {_fracao(rl['acertos'], rl['total'])} | Modelo: {_fracao(rm['acertos'], rm['total'])}"
    )
    print(f"Relatório: {relatorio}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
