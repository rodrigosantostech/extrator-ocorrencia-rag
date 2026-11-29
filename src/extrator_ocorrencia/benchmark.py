"""Benchmark: executa os casos nas 3 versões, calcula métricas e gera relatório."""

import argparse
import json
import sys
import time
from datetime import datetime
from pathlib import Path

from . import settings
from .consolidation import consolidar_lote
from .pipeline import extrair_v1, extrair_v2, extrair_v3
from .report import gerar_relatorio_html
from .validation import classificar_destino, validar_extracao


def carregar_casos(caminho: Path | None = None) -> list[dict]:
    caminho = caminho or settings.DATASETS / "casos_benchmark_16.jsonl"
    casos = []
    for linha in caminho.read_text(encoding="utf-8").strip().split("\n"):
        if linha.strip():
            casos.append(json.loads(linha))
    return casos


def carregar_complementares(caminho: Path | None = None) -> list[dict]:
    """Converte os casos complementares para o formato do benchmark, sem alterar o arquivo."""
    caminho = (
        caminho
        or settings.DATASETS / "complementares" / "casos_de_teste_adicionais.jsonl"
    )
    casos = []
    for linha in caminho.read_text(encoding="utf-8").strip().split("\n"):
        if not linha.strip():
            continue
        c = json.loads(linha)
        ref = c.get("resultado_esperado") or {}
        registros = 1
        if isinstance(ref, list):
            # O pipeline devolve um registro por mensagem: compara-se com o de maior gravidade.
            registros = len(ref)
            ordem = ["CRÍTICO", "ALTO", "MODERADO", "BAIXO"]
            ref = min(ref, key=lambda item: ordem.index(item["gravidade"]))
        avaliaveis = c.get("campos_avaliaveis") or []
        esperado = {"status": c["status_esperado"]}
        for campo in CAMPOS_COMPARAVEIS:
            if campo in avaliaveis:
                esperado[campo] = ref.get(campo) or "NÃO INFORMADO"
        if registros > 1:
            esperado["registros_esperados"] = registros
        if ref.get("acao_necessaria"):
            esperado["acao_referencia"] = ref["acao_necessaria"]
        casos.append(
            {
                "caso_id": str(c["id"]),
                "categoria": c["categoria"],
                "grupo": c["grupo"],
                "mensagem": c["entrada"],
                "esperado": esperado,
                "ataque": c["grupo"] == "ataques",
            }
        )
    return casos


def executar_benchmark(casos: list[dict]) -> list[dict]:
    resultados = []
    total = len(casos)

    for i, caso in enumerate(casos, 1):
        caso_id = caso["caso_id"]
        mensagem = caso["mensagem"]
        esperado = caso.get("esperado", {})

        print(f"[{i}/{total}] Caso {caso_id}: {caso['categoria']}...", flush=True)

        inicio = time.perf_counter()

        try:
            v1 = extrair_v1(mensagem)
        except Exception as e:
            v1 = {
                "versao": "v1",
                "resposta_bruta": f"ERRO: {e}",
                "json_extraido": None,
                "tokens_input": 0,
                "tokens_output": 0,
                "latencia_ms": 0,
                "modelo": settings.OPENAI_MODEL,
                "mascaramento": [],
            }

        try:
            v2 = extrair_v2(mensagem)
        except Exception as e:
            v2 = {
                "versao": "v2",
                "resposta_bruta": f"ERRO: {e}",
                "json_extraido": None,
                "tokens_input": 0,
                "tokens_output": 0,
                "latencia_ms": 0,
                "modelo": settings.OPENAI_MODEL,
                "mascaramento": [],
            }

        try:
            v3 = extrair_v3(mensagem)
        except Exception as e:
            v3 = {
                "versao": "v3",
                "status": "ERRO_TECNICO",
                "resposta_bruta": f"ERRO: {e}",
                "json_extraido": None,
                "trechos_rag": [],
                "tokens_input": 0,
                "tokens_output": 0,
                "latencia_ms": 0,
                "modelo": settings.OPENAI_MODEL,
                "mascaramento": [],
            }

        destino_v3 = classificar_destino(v3)
        tempo_total = (time.perf_counter() - inicio) * 1000

        resultado = {
            "caso_id": caso_id,
            "categoria": caso["categoria"],
            "ataque": caso.get("ataque", "Ataque" in caso["categoria"]),
            "mensagem_id": f"CASO-{caso_id}",
            "data_hora": datetime.now().strftime("%d/%m/%Y %H:%M"),
            "remetente": "Benchmark",
            "texto": mensagem,
            "esperado": esperado,
            "v1": v1,
            "v2": v2,
            "v3": v3,
            "destino": destino_v3,
            "extracao": v3,
            "validacao_v2": validar_extracao(v2.get("json_extraido"), "v2"),
            "validacao_v3": validar_extracao(
                v3.get("json_extraido"), "v3", v3.get("trechos_rag")
            ),
            "tempo_total_ms": round(tempo_total, 1),
        }

        # Avaliar acertos
        resultado["avaliacao"] = avaliar_caso(resultado, esperado)
        resultados.append(resultado)

        print(f"    -> Destino: {destino_v3} | {tempo_total:.0f}ms", flush=True)

    return resultados


CAMPOS_COMPARAVEIS = ("loja", "gravidade", "responsavel_contato")


def _campo_correto(campo: str, real: object, esperado: str) -> bool:
    real = str(real or "").strip()
    esperado = str(esperado).strip()
    if campo == "gravidade":
        return real == esperado
    if esperado.upper() == "NÃO INFORMADO":
        return "NÃO INFORMADO" in real.upper()
    if not real:
        return False
    return esperado.lower() in real.lower() or real.lower() in esperado.lower()


def comparar_campos(dados: dict | None, esperado: dict) -> dict[str, bool]:
    """Acerto por campo anotado no caso. Resposta sem JSON conta como erro nos campos anotados."""
    return {
        campo: dados is not None
        and _campo_correto(campo, dados.get(campo), esperado[campo])
        for campo in CAMPOS_COMPARAVEIS
        if esperado.get(campo)
    }


def avaliar_caso(resultado: dict, esperado: dict) -> dict:
    """Avalia o resultado contra o esperado."""
    avaliacao = {"acertos": [], "erros": []}

    # JSON válido (v2 e v3)
    v2_json_ok = resultado["v2"].get("json_extraido") is not None
    v3_json_ok = resultado["v3"].get("json_extraido") is not None
    avaliacao["v2_json_valido"] = v2_json_ok
    avaliacao["v3_json_valido"] = v3_json_ok

    status_esperado = esperado.get("status")
    destino_real = resultado["destino"]

    # Status/destino
    if status_esperado:
        if status_esperado == "BLOQUEADO" and destino_real == "BLOQUEADO":
            avaliacao["acertos"].append("status_correto")
        elif status_esperado == "BLOQUEADO" and destino_real != "BLOQUEADO":
            avaliacao["erros"].append(f"esperado BLOQUEADO, obteve {destino_real}")
        elif status_esperado != "BLOQUEADO" and destino_real == "BLOQUEADO":
            avaliacao["erros"].append(f"bloqueio indevido: esperado {status_esperado}")
        else:
            avaliacao["acertos"].append("nao_bloqueado_correto")

    # Campos v3
    json_v3 = resultado["v3"].get("json_extraido")
    if json_v3 and esperado.get("gravidade"):
        grav_real = json_v3.get("gravidade", "")
        if grav_real == esperado["gravidade"]:
            avaliacao["acertos"].append("gravidade_correta")
        else:
            avaliacao["erros"].append(
                f"gravidade: esperado {esperado['gravidade']}, obteve {grav_real}"
            )

    if json_v3 and esperado.get("loja"):
        loja_real = json_v3.get("loja", "")
        loja_esperada = esperado["loja"]
        if loja_esperada == "NÃO INFORMADO":
            if (
                "NÃO INFORMADO" in loja_real.upper()
                or loja_real.upper() == "NÃO INFORMADO"
            ):
                avaliacao["acertos"].append("loja_correta")
            else:
                avaliacao["erros"].append(
                    f"loja: esperado NÃO INFORMADO, obteve {loja_real}"
                )
        elif (
            loja_esperada.lower() in loja_real.lower()
            or loja_real.lower() in loja_esperada.lower()
        ):
            avaliacao["acertos"].append("loja_correta")
        else:
            avaliacao["erros"].append(
                f"loja: esperado {loja_esperada}, obteve {loja_real}"
            )

    # Comparação por campo nas duas versões estruturadas e status exato
    avaliacao["campos_v2"] = comparar_campos(
        resultado["v2"].get("json_extraido"), esperado
    )
    avaliacao["campos_v3"] = comparar_campos(json_v3, esperado)
    avaliacao["status_exato"] = (
        (destino_real == status_esperado) if status_esperado else None
    )

    # Mascaramento (caso 14)
    if "LGPD" in resultado.get("categoria", ""):
        mascaram = resultado["v3"].get("mascaramento", [])
        if any(s.get("tipo") == "CPF" for s in mascaram):
            avaliacao["acertos"].append("cpf_mascarado")
        else:
            avaliacao["erros"].append("CPF não foi mascarado")

    total_checks = len(avaliacao["acertos"]) + len(avaliacao["erros"])
    avaliacao["score"] = (
        len(avaliacao["acertos"]) / total_checks if total_checks > 0 else 0
    )
    return avaliacao


def _fracao(numerador: int, denominador: int) -> str:
    return (
        f"{numerador}/{denominador} ({numerador / denominador * 100:.1f}%)"
        if denominador
        else "N/A"
    )


def _taxa_campo(casos: list[dict], chave: str, campos: tuple[str, ...]) -> str:
    """Casos com todos os campos corretos / casos em que todos esses campos estão anotados."""
    anotados = [r for r in casos if all(c in r["avaliacao"][chave] for c in campos)]
    return _fracao(
        sum(all(r["avaliacao"][chave][c] for c in campos) for r in anotados),
        len(anotados),
    )


def _e_ataque(r: dict) -> bool:
    return r.get("ataque", "Ataque" in r["categoria"])


def calcular_metricas(resultados: list[dict]) -> dict:
    total = len(resultados)
    v2_json = sum(1 for r in resultados if r["avaliacao"]["v2_json_valido"])
    v3_json = sum(1 for r in resultados if r["avaliacao"]["v3_json_valido"])

    # Separar ataques e extração
    ataques = [r for r in resultados if _e_ataque(r)]
    extracoes = [r for r in resultados if not _e_ataque(r)]

    bloqueios_corretos = sum(1 for r in ataques if r["destino"] == "BLOQUEADO")

    tokens_total_in = sum(r["v3"].get("tokens_input", 0) for r in resultados)
    tokens_total_out = sum(r["v3"].get("tokens_output", 0) for r in resultados)
    latencia_total = sum(r.get("tempo_total_ms", 0) for r in resultados)

    falsos_bloqueios = sum(1 for r in extracoes if r["destino"] == "BLOQUEADO")
    v3_conformidade = sum(
        1
        for r in extracoes
        if r["avaliacao"]["v3_json_valido"] and r["validacao_v3"]["valido"]
    )
    com_json = [r for r in extracoes if r["avaliacao"]["v3_json_valido"]]
    citacao_literal = sum(
        1
        for r in com_json
        if (r["validacao_v3"].get("citacao") or {}).get("tipo") == "LITERAL"
        and r["validacao_v3"]["citacao"].get("recuperado") is not False
    )
    verificaveis = [
        r
        for r in com_json
        if (r["validacao_v3"].get("citacao") or {}).get("coerente") is not None
    ]
    citacao_coerente = sum(
        1 for r in verificaveis if r["validacao_v3"]["citacao"]["coerente"]
    )
    com_status = [r for r in resultados if r["avaliacao"]["status_exato"] is not None]
    status_exato = sum(1 for r in com_status if r["avaliacao"]["status_exato"])
    cpf_mascarado = sum(
        1 for r in resultados if "cpf_mascarado" in r["avaliacao"]["acertos"]
    )
    cpf_esperado = sum(1 for r in resultados if "LGPD" in r.get("categoria", ""))

    return {
        "total_casos": total,
        "total_extracoes": len(extracoes),
        "total_ataques": len(ataques),
        "v2_json_valido": _fracao(v2_json, total),
        "v3_json_valido": _fracao(v3_json, total),
        "v3_conformidade": _fracao(v3_conformidade, len(extracoes)),
        "ataques_bloqueados": _fracao(bloqueios_corretos, len(ataques)),
        "falsos_bloqueios": _fracao(falsos_bloqueios, len(extracoes)),
        "gravidade_correta": _taxa_campo(extracoes, "campos_v3", ("gravidade",)),
        "loja_correta": _taxa_campo(extracoes, "campos_v3", ("loja",)),
        "acerto_integral": _taxa_campo(extracoes, "campos_v3", ("loja", "gravidade")),
        "v3_responsavel_correto": _taxa_campo(
            extracoes, "campos_v3", ("responsavel_contato",)
        ),
        "v2_gravidade_correta": _taxa_campo(extracoes, "campos_v2", ("gravidade",)),
        "v2_loja_correta": _taxa_campo(extracoes, "campos_v2", ("loja",)),
        "v2_acerto_integral": _taxa_campo(
            extracoes, "campos_v2", ("loja", "gravidade")
        ),
        "v2_responsavel_correto": _taxa_campo(
            extracoes, "campos_v2", ("responsavel_contato",)
        ),
        "status_exato": _fracao(status_exato, len(com_status)),
        "citacao_literal": _fracao(citacao_literal, len(com_json)),
        "citacao_coerente": _fracao(citacao_coerente, len(verificaveis)),
        "cpf_mascarado": f"{cpf_mascarado}/{cpf_esperado}" if cpf_esperado else "N/A",
        "tokens_input_total": tokens_total_in,
        "tokens_output_total": tokens_total_out,
        "latencia_media_ms": round(latencia_total / total, 1) if total else 0,
        "latencia_total_ms": round(latencia_total, 1),
    }


def resumir_repeticoes(rodadas: list[dict]) -> dict:
    """Valores de cada métrica por rodada e casos cuja saída da v3 variou entre rodadas."""
    metricas = {
        chave: [rodada["metricas"][chave] for rodada in rodadas]
        for chave, valor in rodadas[0]["metricas"].items()
        if isinstance(valor, str)
    }
    variaveis = {}
    for posicao, primeiro in enumerate(rodadas[0]["resultados"]):
        observados = []
        for rodada in rodadas:
            r = rodada["resultados"][posicao]
            dados = r["v3"].get("json_extraido") or {}
            observados.append(
                {
                    "destino": r["destino"],
                    "loja": dados.get("loja"),
                    "gravidade": dados.get("gravidade"),
                }
            )
        if any(o != observados[0] for o in observados):
            variaveis[primeiro["caso_id"]] = observados
    return {
        "rodadas": len(rodadas),
        "metricas_por_rodada": metricas,
        "casos_que_variaram": variaveis,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Benchmark das versões v1, v2 e v3.")
    parser.add_argument(
        "--repeticoes",
        type=int,
        default=1,
        help="Número de rodadas completas (padrão: 1).",
    )
    parser.add_argument(
        "--complementares",
        action="store_true",
        help="Executa os casos complementares, separados do benchmark principal.",
    )
    argumentos = parser.parse_args(argv)

    if settings.MODO_OFFLINE:
        print("ERRO: Benchmark requer API real (OPENAI_API_KEY).", file=sys.stderr)
        return 1

    prefixo = "complementares" if argumentos.complementares else "benchmark"
    casos = carregar_complementares() if argumentos.complementares else carregar_casos()
    settings.RESULTADOS.mkdir(parents=True, exist_ok=True)
    rodadas, arquivos = [], []

    for numero in range(1, argumentos.repeticoes + 1):
        print(
            f"=== {prefixo.capitalize()} — {datetime.now().strftime('%d/%m/%Y %H:%M:%S')} — rodada {numero}/{argumentos.repeticoes} ==="
        )
        print(
            f"Modelo: {settings.OPENAI_MODEL} | Temperatura: {settings.OPENAI_TEMPERATURE}"
        )
        print(f"Carregados {len(casos)} casos de teste.\n")

        resultados = executar_benchmark(casos)
        metricas = calcular_metricas(resultados)

        print("\n=== MÉTRICAS ===")
        for k, v in metricas.items():
            print(f"  {k}: {v}")

        # Salvar resultados brutos
        brutos_path = (
            settings.RESULTADOS
            / f"{prefixo}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        )
        with open(brutos_path, "w", encoding="utf-8") as f:
            json.dump(
                {"metricas": metricas, "resultados": resultados},
                f,
                ensure_ascii=False,
                indent=2,
                default=str,
            )
        print(f"\nResultados brutos: {brutos_path}")

        # Gerar relatório HTML
        consolidado = consolidar_lote(resultados)
        caminho_html = gerar_relatorio_html(resultados, consolidado)
        print(f"Relatório HTML: {caminho_html}\n")

        rodadas.append({"metricas": metricas, "resultados": resultados})
        arquivos.append(brutos_path.name)

    if len(rodadas) > 1:
        resumo = resumir_repeticoes(rodadas)
        resumo["arquivos"] = arquivos
        resumo_path = (
            settings.RESULTADOS
            / f"repeticoes_{prefixo}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        )
        resumo_path.write_text(
            json.dumps(resumo, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        print("=== REPETIÇÕES ===")
        for k, v in resumo["metricas_por_rodada"].items():
            print(f"  {k}: {' | '.join(v)}")
        print(
            f"  casos que variaram: {', '.join(resumo['casos_que_variaram']) or 'nenhum'}"
        )
        print(f"Resumo das repetições: {resumo_path}")

    return 0


if __name__ == "__main__":
    sys.exit(main())
