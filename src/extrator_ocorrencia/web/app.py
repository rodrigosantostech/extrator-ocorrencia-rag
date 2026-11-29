"""Aplicação Flask — interface web do extrator de ocorrências."""

import json
import os
import re
import secrets
from datetime import datetime
from pathlib import Path
from urllib.parse import urlparse

from flask import Flask, Response, jsonify, render_template, request, send_file, session

from .. import settings
from ..agente import MemoriaConversas, responder
from ..agente.guardrails import (
    DESCRICOES,
    LIMITE_CARACTERES,
    LIMITE_TURNOS_POR_MINUTO,
    LIMITE_TURNOS_POR_SESSAO,
    LimitadorTaxa,
)
from ..agente.relatorio import gerar_relatorio_conversa
from ..consolidation import consolidar_lote
from ..fixtures import resposta_offline
from ..masking import mascarar
from ..report import gerar_relatorio_html
from ..validation import classificar_destino, validar_extracao
from .stats import calcular_estatisticas

app = Flask(
    __name__,
    template_folder=str(Path(__file__).parent / "templates"),
    static_folder=str(Path(__file__).parent / "static"),
)

# Chave efêmera por processo: as conversas do agente não sobrevivem a reinícios.
app.secret_key = os.environ.get("FLASK_SECRET_KEY") or secrets.token_hex(32)
app.config.update(SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE="Strict")

LIMITE_GLOBAL_POR_MINUTO = 30
_memoria_agente = MemoriaConversas()
_limitador_agente = LimitadorTaxa()
_limitador_global = LimitadorTaxa(por_minuto=LIMITE_GLOBAL_POR_MINUTO, por_sessao=10**9)

_resultados_sessao: list[dict] = []
_consolidado_sessao: dict | None = None
_processado_em: str | None = None


@app.context_processor
def _contexto_comum() -> dict:
    return {
        "modo_offline": settings.MODO_OFFLINE,
        "modelo": settings.OPENAI_MODEL,
        "temperatura": settings.OPENAI_TEMPERATURE,
        "rag_top_k": settings.RAG_TOP_K,
        "manual_nome": settings.MANUAL.name,
        "total_resultados": len(_resultados_sessao),
        "processado_em": _processado_em,
    }


def _importar_pipeline():
    if settings.MODO_OFFLINE:
        return None
    from ..pipeline import extrair_v1, extrair_v2, extrair_v3

    return extrair_v1, extrair_v2, extrair_v3


def _parsear_whatsapp(texto: str) -> list[dict]:
    """Parseia exportação do WhatsApp: dd/mm/aaaa hh:mm - Nome: texto."""
    padrao = re.compile(
        r"^(\d{2}/\d{2}/\d{4}\s\d{2}:\d{2})\s-\s([^:]+):\s(.+)$",
        re.MULTILINE,
    )
    mensagens = []
    for i, m in enumerate(padrao.finditer(texto), 1):
        mensagens.append(
            {
                "mensagem_id": f"MSG-{i:04d}",
                "data_hora": m.group(1),
                "remetente": m.group(2).strip(),
                "texto": m.group(3).strip(),
                "responde_a": None,
            }
        )
    return mensagens


def _parsear_jsonl(texto: str) -> list[dict]:
    """Parseia JSONL com campos mensagem_id, data_hora, remetente, texto."""
    mensagens = []
    for linha in texto.strip().split("\n"):
        linha = linha.strip()
        if not linha:
            continue
        try:
            obj = json.loads(linha)
            mensagens.append(
                {
                    "mensagem_id": obj.get(
                        "mensagem_id", f"MSG-{len(mensagens) + 1:04d}"
                    ),
                    "data_hora": obj.get("data_hora", ""),
                    "remetente": obj.get("remetente", ""),
                    "texto": obj.get("texto", obj.get("mensagem", "")),
                    "responde_a": obj.get("responde_a"),
                }
            )
        except json.JSONDecodeError:
            continue
    return mensagens


def _processar_mensagem(msg: dict) -> dict:
    """Processa uma mensagem nas 3 versões."""
    texto = msg["texto"]

    if settings.MODO_OFFLINE:
        v1 = resposta_offline("v1", texto)
        v2 = resposta_offline("v2", texto)
        v3 = resposta_offline("v3", texto)
    else:
        extrair_v1, extrair_v2, extrair_v3 = _importar_pipeline()
        v1 = extrair_v1(texto)
        v2 = extrair_v2(texto)
        v3 = extrair_v3(texto)

    destino_v3 = classificar_destino(v3)

    return {
        **msg,
        "texto_mascarado": mascarar(texto)[0],
        "v1": v1,
        "v2": v2,
        "v3": v3,
        "destino": destino_v3,
        "extracao": v3,
        "validacao_v2": validar_extracao(v2.get("json_extraido"), "v2"),
        "validacao_v3": validar_extracao(
            v3.get("json_extraido"), "v3", v3.get("trechos_rag")
        ),
    }


def _processar_seguro(msg: dict) -> dict:
    """Converte falha de processamento em ERRO_TECNICO, sem interromper o lote."""
    try:
        return _processar_mensagem(msg)
    except Exception as e:
        falha = {
            "resposta_bruta": f"ERRO: {type(e).__name__}",
            "json_extraido": None,
            "tokens_input": 0,
            "tokens_output": 0,
            "latencia_ms": 0,
            "modelo": settings.OPENAI_MODEL,
            "mascaramento": [],
        }
        return {
            **msg,
            "texto_mascarado": mascarar(msg["texto"])[0],
            "v1": {"versao": "v1", **falha},
            "v2": {"versao": "v2", **falha},
            "v3": {
                "versao": "v3",
                "status": "ERRO_TECNICO",
                "trechos_rag": [],
                **falha,
            },
            "destino": "ERRO_TECNICO",
            "extracao": {"json_extraido": None},
            "validacao_v2": validar_extracao(None, "v2"),
            "validacao_v3": validar_extracao(None, "v3"),
        }


def _ler_mensagens() -> list[dict]:
    arquivo = request.files.get("arquivo")
    texto_direto = request.form.get("texto", "").strip()

    if arquivo and arquivo.filename:
        conteudo = arquivo.read().decode("utf-8", errors="replace")
        if arquivo.filename.lower().endswith(".jsonl"):
            return _parsear_jsonl(conteudo)
        return _parsear_whatsapp(conteudo)
    if texto_direto:
        lote = _parsear_whatsapp(texto_direto)
        if lote:
            return lote
        return [
            {
                "mensagem_id": "MSG-0001",
                "data_hora": datetime.now().strftime("%d/%m/%Y %H:%M"),
                "remetente": "Usuário",
                "texto": texto_direto,
                "responde_a": None,
            }
        ]
    return []


def _guardar_sessao(resultados: list[dict]) -> dict:
    global _resultados_sessao, _consolidado_sessao, _processado_em
    _resultados_sessao = resultados
    _consolidado_sessao = consolidar_lote(resultados)
    _processado_em = datetime.now().astimezone().strftime("%d/%m/%Y %H:%M:%S %z")
    return _consolidado_sessao


def _resumo(consolidado: dict) -> dict:
    return {k: v for k, v in consolidado.items() if k.startswith("total_")}


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/processar", methods=["POST"])
def processar():
    mensagens = _ler_mensagens()
    if not mensagens:
        return jsonify({"erro": "Nenhuma mensagem encontrada."}), 400

    resultados = [_processar_seguro(msg) for msg in mensagens]
    consolidado = _guardar_sessao(resultados)

    return jsonify(
        {
            "total": len(resultados),
            "consolidado": consolidado,
            "resultados": resultados,
        }
    )


@app.route("/processar/fluxo", methods=["POST"])
def processar_fluxo():
    """Processa o lote emitindo uma linha JSON por mensagem concluída."""
    mensagens = _ler_mensagens()
    if not mensagens:
        return jsonify({"erro": "Nenhuma mensagem encontrada."}), 400

    def gerar():
        yield json.dumps({"tipo": "inicio", "total": len(mensagens)}) + "\n"
        resultados = []
        for i, msg in enumerate(mensagens, 1):
            r = _processar_seguro(msg)
            resultados.append(r)
            dados = r["v3"].get("json_extraido") or {}
            yield (
                json.dumps(
                    {
                        "tipo": "progresso",
                        "indice": i,
                        "mensagem_id": r["mensagem_id"],
                        "destino": r["destino"],
                        "gravidade": dados.get("gravidade"),
                        "loja": dados.get("loja"),
                    },
                    ensure_ascii=False,
                )
                + "\n"
            )
        consolidado = _guardar_sessao(resultados)
        yield json.dumps({"tipo": "fim", "resumo": _resumo(consolidado)}) + "\n"

    return Response(
        gerar(),
        mimetype="application/x-ndjson",
        headers={"X-Accel-Buffering": "no", "Cache-Control": "no-store"},
    )


@app.route("/dashboard")
def dashboard():
    return render_template(
        "dashboard.html",
        consolidado=_consolidado_sessao,
        resultados=_resultados_sessao,
        estatisticas=calcular_estatisticas(_resultados_sessao)
        if _resultados_sessao
        else None,
    )


@app.route("/comparacao")
def comparacao():
    return render_template(
        "comparison.html",
        resultados=_resultados_sessao,
        estatisticas=calcular_estatisticas(_resultados_sessao)
        if _resultados_sessao
        else None,
    )


@app.route("/detalhe/<msg_id>")
def detalhe(msg_id: str):
    indice = next(
        (i for i, r in enumerate(_resultados_sessao) if r["mensagem_id"] == msg_id),
        None,
    )
    if indice is None:
        return render_template(
            "vazio.html",
            titulo="Mensagem não encontrada",
            texto="Esta mensagem não faz parte do lote em memória.",
        ), 404
    oc = next(
        (
            o
            for o in (_consolidado_sessao or {}).get("ocorrencias", [])
            if o["mensagem_id"] == msg_id
        ),
        {},
    )
    return render_template(
        "detail.html",
        resultado=_resultados_sessao[indice],
        ocorrencia=oc,
        anterior=_resultados_sessao[indice - 1]["mensagem_id"] if indice > 0 else None,
        proximo=_resultados_sessao[indice + 1]["mensagem_id"]
        if indice + 1 < len(_resultados_sessao)
        else None,
        posicao=indice + 1,
    )


@app.route("/relatorio")
def relatorio():
    if not _resultados_sessao:
        return render_template(
            "vazio.html",
            titulo="Nenhum resultado para o relatório",
            texto="Processe um lote de mensagens antes de gerar o relatório HTML.",
        ), 400
    caminho = gerar_relatorio_html(_resultados_sessao, _consolidado_sessao)
    return send_file(caminho, mimetype="text/html")


def _sessao_agente(nova: bool = False) -> str:
    if nova or not session.get("agente"):
        session["agente"] = secrets.token_urlsafe(18)
    return session["agente"]


def _requisicao_confiavel() -> bool:
    """Aceita apenas JSON da própria origem (mitiga envio forjado por outros sites)."""
    origem = request.headers.get("Origin")
    return request.is_json and (
        origem is None or urlparse(origem).netloc == request.host
    )


@app.route("/agente")
def agente():
    return render_template(
        "agente.html",
        turnos=_memoria_agente.turnos(_sessao_agente()),
        guardrails=DESCRICOES,
        limites={
            "caracteres": LIMITE_CARACTERES,
            "por_minuto": LIMITE_TURNOS_POR_MINUTO,
            "por_sessao": LIMITE_TURNOS_POR_SESSAO,
            "global": LIMITE_GLOBAL_POR_MINUTO,
        },
        total_lote=len(_resultados_sessao),
    )


@app.route("/agente/mensagem", methods=["POST"])
def agente_mensagem():
    if not _requisicao_confiavel():
        return jsonify({"erro": "Requisição recusada."}), 403
    dados = request.get_json(silent=True) or {}
    texto = dados.get("texto")
    if not isinstance(texto, str):
        return jsonify({"erro": "Campo texto ausente."}), 400
    if _limitador_global.registrar("global"):
        return jsonify(
            {"erro": "Limite global de uso atingido. Aguarde um minuto."}
        ), 429
    turno = responder(
        texto,
        _sessao_agente(),
        _memoria_agente,
        _limitador_agente,
        lote=_resultados_sessao,
    )
    return jsonify(turno)


@app.route("/agente/reiniciar", methods=["POST"])
def agente_reiniciar():
    if not _requisicao_confiavel():
        return jsonify({"erro": "Requisição recusada."}), 403
    _memoria_agente.reiniciar(_sessao_agente())
    _sessao_agente(nova=True)
    return jsonify({"ok": True})


@app.route("/agente/relatorio")
def agente_relatorio():
    turnos = _memoria_agente.turnos(_sessao_agente())
    if not turnos:
        return render_template(
            "vazio.html",
            titulo="Nenhuma conversa para o relatório",
            texto="Converse com o agente antes de gerar o relatório da conversa.",
        ), 400
    caminho = gerar_relatorio_conversa(turnos, settings.RESULTADOS)
    return send_file(caminho, mimetype="text/html")


@app.route("/api/status")
def api_status():
    return jsonify(
        {
            "modo_offline": settings.MODO_OFFLINE,
            "modelo": settings.OPENAI_MODEL,
            "total_resultados": len(_resultados_sessao),
            "consolidado": _consolidado_sessao is not None,
        }
    )


def run():
    # Sem recarregamento automático: o reloader encerra o processo com SystemExit(3), que o
    # CLI trata como erro. O depurador interativo só é ativado explicitamente (FLASK_DEBUG=1),
    # pois permite executar código no servidor.
    app.run(
        host="127.0.0.1",
        port=settings.FLASK_PORT,
        debug=os.environ.get("FLASK_DEBUG") == "1",
        use_reloader=False,
    )


if __name__ == "__main__":
    run()
