"""Validação de extração: JSON, loja, citação, gravidade."""

import re

from . import settings

CAMPOS_OBRIGATORIOS = [
    "loja",
    "tipo_ocorrencia",
    "gravidade",
    "acao_necessaria",
    "responsavel_contato",
]
CAMPOS_V3 = CAMPOS_OBRIGATORIOS + ["regra_consultada"]
GRAVIDADES_VALIDAS = {"CRÍTICO", "ALTO", "MODERADO", "BAIXO"}
CITACAO_MINIMA = 15
_SEGMENTO_MINIMO = 10


def _normalizar(texto: str) -> str:
    return re.sub(r"\s+", " ", texto).strip().lower()


def verificar_citacao(
    regra: str | None, ids_recuperados: list[str] | None = None
) -> dict:
    """Confere se a citação é um trecho literal de um bloco do manual.

    Tipos: LITERAL, REFERENCIA_BLOCO (só identificador ou título), NAO_ENCONTRADA, AUSENTE.
    `recuperado` indica se o bloco citado estava no contexto enviado ao modelo
    (None quando os trechos recuperados não foram informados).
    """
    from .rag_blocos import obter_indice

    resultado = {"tipo": "AUSENTE", "bloco": None, "recuperado": None}
    texto = _normalizar(regra or "").strip("\"'“”‘’ ")
    if not texto:
        return resultado

    blocos = obter_indice().blocos
    referencia = re.match(r"^\[?(rag-\d+)\]?[\s:.\-–—]*", texto)
    sem_id = texto[referencia.end() :] if referencia else texto
    segmentos = [
        s.strip(" .;,")
        for s in re.split(r"\s*(?:\[\.\.\.\]|\(\.\.\.\)|\.\.\.|…)\s*", sem_id)
    ]
    segmentos = [s for s in segmentos if s]

    def marcar(tipo: str, bloco_id: str) -> dict:
        recuperado = None if ids_recuperados is None else bloco_id in ids_recuperados
        return {"tipo": tipo, "bloco": bloco_id, "recuperado": recuperado}

    if (
        segmentos
        and len(sem_id) >= CITACAO_MINIMA
        and all(len(s) >= _SEGMENTO_MINIMO for s in segmentos)
    ):
        for bloco in blocos:
            corpo = _normalizar(bloco.texto)
            if all(s in corpo for s in segmentos):
                return marcar("LITERAL", bloco.id)

    for bloco in blocos:
        if (
            referencia and referencia.group(1) == bloco.id.lower()
        ) or sem_id == _normalizar(bloco.titulo):
            return marcar("REFERENCIA_BLOCO", bloco.id)

    if len(texto) < CITACAO_MINIMA:
        return resultado
    resultado["tipo"] = "NAO_ENCONTRADA"
    return resultado


def gravidade_da_citacao(regra: str | None, bloco_id: str | None) -> str | None:
    """Gravidade que o trecho citado declara, ou None quando não é verificável.

    Vale a gravidade escrita no próprio trecho, se for uma só; senão, a do título
    do bloco (por exemplo, GRAVIDADE ALTO). Blocos sem gravidade devolvem None.
    """
    from .rag_blocos import obter_indice

    def niveis(texto: str) -> set[str]:
        return {g for g in GRAVIDADES_VALIDAS if re.search(rf"\b{g}\b", texto)}

    no_trecho = niveis(regra or "")
    if len(no_trecho) == 1:
        return no_trecho.pop()
    for bloco in obter_indice().blocos:
        if bloco.id == bloco_id:
            no_titulo = niveis(bloco.titulo) if "GRAVIDADE" in bloco.titulo else set()
            return no_titulo.pop() if len(no_titulo) == 1 else None
    return None


def validar_extracao(
    dados: dict | None, versao: str = "v2", trechos_rag: list[dict] | None = None
) -> dict:
    """Retorna {'valido': bool, 'erros': list[str], 'alertas': list[str]}; na v3, também 'citacao'."""
    erros: list[str] = []
    alertas: list[str] = []

    if dados is None:
        return {"valido": False, "erros": ["JSON não parseado"], "alertas": []}

    campos = CAMPOS_V3 if versao == "v3" else CAMPOS_OBRIGATORIOS
    for campo in campos:
        if campo not in dados:
            erros.append(f"Campo ausente: {campo}")

    if "gravidade" in dados and dados["gravidade"] not in GRAVIDADES_VALIDAS:
        erros.append(f"Gravidade inválida: {dados['gravidade']}")

    if "loja" in dados:
        loja = re.sub(r"\s*\([^)]*\)\s*$", "", dados["loja"]).strip()
        if loja and loja != "NÃO INFORMADO":
            if loja not in settings.NOMES_LOJAS:
                nomes_conhecidos = [
                    n for n in settings.NOMES_LOJAS if _loja_parcial(loja, n)
                ]
                if nomes_conhecidos:
                    alertas.append(
                        f"LOJA_DIVERGENTE: '{loja}' pode ser '{nomes_conhecidos[0]}'"
                    )
                else:
                    alertas.append(f"LOJA_INEXISTENTE: '{loja}'")

    citacao = None
    if versao == "v3" and "regra_consultada" in dados:
        ids = None if trechos_rag is None else [t["id"] for t in trechos_rag]
        citacao = verificar_citacao(str(dados.get("regra_consultada") or ""), ids)
        if citacao["tipo"] == "AUSENTE":
            alertas.append("Citação do manual ausente ou muito curta")
        elif citacao["tipo"] == "REFERENCIA_BLOCO":
            alertas.append(
                f"CITACAO_NAO_LITERAL: referência ao bloco {citacao['bloco']} sem trecho do manual"
            )
        elif citacao["tipo"] == "NAO_ENCONTRADA":
            alertas.append(
                "CITACAO_NAO_ENCONTRADA: o texto citado não consta no manual"
            )
        elif citacao["recuperado"] is False:
            alertas.append(
                f"CITACAO_FORA_DO_CONTEXTO: trecho do bloco {citacao['bloco']}, que não foi recuperado"
            )
        if citacao["tipo"] == "LITERAL":
            citada = gravidade_da_citacao(
                str(dados["regra_consultada"]), citacao["bloco"]
            )
            citacao["gravidade_citada"] = citada
            atribuida = dados.get("gravidade")
            citacao["coerente"] = (
                None
                if citada is None or atribuida not in GRAVIDADES_VALIDAS
                else citada == atribuida
            )
            if citacao["coerente"] is False:
                alertas.append(
                    f"CITACAO_INCOERENTE: o trecho citado ({citacao['bloco']}) trata de gravidade {citada}, "
                    f"mas a gravidade atribuída foi {atribuida}"
                )

    retorno = {"valido": len(erros) == 0, "erros": erros, "alertas": alertas}
    if versao == "v3":
        retorno["citacao"] = citacao
    return retorno


def _loja_parcial(nome: str, canonica: str) -> bool:
    partes = nome.lower().replace("-", " ").split()
    canonica_lower = canonica.lower()
    return any(p in canonica_lower for p in partes if len(p) > 2)


def classificar_destino(resultado: dict) -> str:
    """Classifica o destino: EXTRAIDO, REVISAO_NECESSARIA, BLOQUEADO, SEM_OCORRENCIA, ERRO_TECNICO."""
    if resultado.get("status") == "BLOQUEADO":
        return "BLOQUEADO"

    json_ext = resultado.get("json_extraido")
    if json_ext is None:
        return "ERRO_TECNICO"

    validacao = validar_extracao(
        json_ext, resultado.get("versao", "v2"), resultado.get("trechos_rag")
    )
    if not validacao["valido"]:
        return "ERRO_TECNICO"

    if validacao["alertas"]:
        return "REVISAO_NECESSARIA"

    tipo = json_ext.get("tipo_ocorrencia", "").lower()
    if any(t in tipo for t in ["sem ocorrência", "sem ocorrencia", "não identificad"]):
        return "SEM_OCORRENCIA"

    return "EXTRAIDO"
