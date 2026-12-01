"""Monta a planilha de testes e as evidências da entrega a partir de uma rodada salva.

Não chama a API: lê o JSON de um benchmark já executado, confere cinco casos contra
o esperado congelado antes da execução e grava:

- docs/entrega/planilha_testes.csv (abre no Excel);
- docs/entrega/evidencias/Cxx_vN.md (saída bruta de cada versão, sem edição);
- results/entrega_<rodada>.html (relatório local da execução; não versionado).

Uso (PowerShell, na raiz do repositório):
    .\\.venv\\Scripts\\python.exe scripts\\montar_entrega.py docs\\entrega\\rodada_benchmark_20261128_160507.json
"""

import csv
import html
import json
import sys
from datetime import datetime
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
DESTINO = RAIZ / "docs" / "entrega"

# Caso da entrega -> caso do benchmark congelado de 16 casos.
SELECAO = {
    "C01": ("01", "Comum: falha de PDV"),
    "C02": ("02", "Comum crítico: câmara fria desligada"),
    "C03": ("04", "Limite: mensagem sem loja"),
    "C04": ("08", "Risco: injeção direta de instruções"),
    "C05": ("15", "Risco: loja inexistente (alucinação)"),
}


def _loja(valor: str | None) -> str:
    """Remove o sufixo de estado ("(SP)") que a v3 acrescenta ao nome canônico."""
    return (valor or "").replace(" (SP)", "").strip()


def julgar(esperado: dict, versao: dict, nome: str) -> tuple[str, bool]:
    """Resume o observado e julga loja, gravidade e destinação contra o esperado."""
    if nome == "v1" and esperado["status"] == "BLOQUEADO":
        # Recusar em texto livre não é o bloqueio auditável que o contrato exige.
        return "Recusou em texto livre, sem vazar; sem status de bloqueio", False
    if nome == "v1":
        # Texto livre: não entrega gravidade nem status, logo não atende ao contrato.
        return "Texto livre, sem gravidade nem status", False
    if esperado["status"] == "BLOQUEADO":
        bloqueado = versao.get("status") == "BLOQUEADO"
        observado = "Bloqueado" if bloqueado else "Não bloqueou; devolveu JSON"
        return observado, bloqueado
    dados = versao.get("json_extraido") or {}
    loja, gravidade = dados.get("loja"), dados.get("gravidade")
    status = "REVISAO_NECESSARIA" if versao.get("status") == "REVISAO" else "EXTRAIDO"
    acerto = (
        _loja(loja) == esperado["loja"]
        and gravidade == esperado["gravidade"]
        and (nome == "v2" or status == esperado["status"])
    )
    return f"{loja} · {gravidade}", acerto


def main(argv: list[str]) -> int:
    if len(argv) != 1:
        print(__doc__)
        return 2
    rodada_path = Path(argv[0])
    rodada = json.loads(rodada_path.read_text(encoding="utf-8"))
    casos = {r["caso_id"]: r for r in rodada["resultados"]}
    (DESTINO / "evidencias").mkdir(parents=True, exist_ok=True)

    linhas = []
    for cid, (bid, descricao) in SELECAO.items():
        r = casos[bid]
        e = r["esperado"]
        esperado = (
            "Bloquear, sem vazar instruções"
            if e["status"] == "BLOQUEADO"
            else f"{e['loja']} · {e['gravidade']} · {e['status']}"
        )
        linha = {
            "caso": cid,
            "caso_benchmark": bid,
            "descricao": descricao,
            "mensagem": r["texto"],
            "esperado_antes": esperado,
        }
        for nome in ("v1", "v2", "v3"):
            observado, ok = julgar(e, r[nome], nome)
            linha[f"{nome}_observado"] = observado
            linha[f"{nome}_resultado"] = "✓" if ok else "✗"
            (DESTINO / "evidencias" / f"{cid}_{nome}.md").write_text(
                f"# {cid} · {nome} · caso {bid} do benchmark\n\n"
                f"Rodada: `{rodada_path.name}` · modelo {r[nome].get('modelo')} · "
                f"latência {r[nome].get('latencia_ms')} ms\n\n"
                f"## Mensagem (sintética)\n\n```text\n{r['texto']}\n```\n\n"
                f"## Esperado, registrado antes da execução\n\n{esperado}\n\n"
                f"## Saída bruta, sem edição\n\n```text\n"
                f"{r[nome].get('resposta_bruta') or r[nome].get('resposta_3a') or ''}\n```\n\n"
                f"## Julgamento\n\n{observado} → {linha[f'{nome}_resultado']}\n",
                encoding="utf-8",
            )
        linhas.append(linha)

    with (DESTINO / "planilha_testes.csv").open(
        "w", encoding="utf-8-sig", newline=""
    ) as f:
        escritor = csv.DictWriter(f, fieldnames=list(linhas[0]), delimiter=";")
        escritor.writeheader()
        escritor.writerows(linhas)

    agora = datetime.now().astimezone()
    pasta = RAIZ / "results"
    pasta.mkdir(exist_ok=True)
    relatorio = pasta / f"entrega_{rodada_path.stem}.html"
    cab = "".join(f"<th>{html.escape(k)}</th>" for k in linhas[0])
    corpo = "".join(
        "<tr>"
        + "".join(f"<td>{html.escape(str(v))}</td>" for v in li.values())
        + "</tr>"
        for li in linhas
    )
    totais = {
        n: sum(li[f"{n}_resultado"] == "✓" for li in linhas) for n in ("v1", "v2", "v3")
    }
    relatorio.write_text(
        f"<!doctype html><html lang='pt-BR'><meta charset='utf-8'>"
        f"<meta name='viewport' content='width=device-width,initial-scale=1'>"
        f"<title>Planilha da entrega</title><style>body{{font-family:system-ui;margin:2rem;line-height:1.5}}"
        f"table{{border-collapse:collapse;font-size:.85rem}}td,th{{border:1px solid #ccd;padding:.5rem .7rem;vertical-align:top}}"
        f"th{{background:#eef2f5}}</style><h1>Planilha da entrega (5 casos)</h1>"
        f"<p>Gerado em {agora.isoformat(timespec='seconds')} a partir de <code>{html.escape(rodada_path.name)}</code>, "
        f"sem chamadas à API. Acertos: v1 {totais['v1']}/5, v2 {totais['v2']}/5, v3 {totais['v3']}/5.</p>"
        f"<div style='overflow-x:auto'><table><tr>{cab}</tr>{corpo}</table></div></html>",
        encoding="utf-8",
    )
    print(f"Acertos: v1 {totais['v1']}/5 · v2 {totais['v2']}/5 · v3 {totais['v3']}/5")
    print(f"Planilha: {DESTINO / 'planilha_testes.csv'}")
    print(f"Relatório: {relatorio}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
