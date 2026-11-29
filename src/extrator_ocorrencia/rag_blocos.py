"""RAG do pipeline v1/v2/v3 e do benchmark: TF-IDF sobre os 9 blocos do Anexo B.

Lê os blocos [RAG-xx] de `manual_v2026_3/11_resumo_rag.md`, arquivo verificado pelo manifesto
usado em `rag.py`. O módulo `rag.py` indexa os 189 trechos do manual para os comandos
`consultar` e `extrair`; os dois índices coexistem por terem finalidades e medições distintas.
"""

import re
from dataclasses import dataclass, field
from pathlib import Path

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from . import settings


@dataclass
class BlocoRAG:
    id: str
    titulo: str
    texto: str


@dataclass
class ResultadoRAG:
    bloco: BlocoRAG
    score: float


@dataclass
class IndiceRAG:
    blocos: list[BlocoRAG] = field(default_factory=list)
    _vectorizer: TfidfVectorizer | None = field(default=None, repr=False)
    _matriz: object = field(default=None, repr=False)

    def carregar_manual(self, caminho: Path | None = None) -> None:
        caminho = caminho or settings.MANUAL
        # Marcadores de conteúdo original (comentários HTML) não fazem parte das regras.
        texto = re.sub(
            r"<!--.*?-->", "", caminho.read_text(encoding="utf-8"), flags=re.DOTALL
        )
        padrao = re.compile(
            r"\[(?P<id>RAG-\d+)\s+(?P<titulo>[^\]]+)\]\s*\n(?P<corpo>.*?)(?=\n\[RAG-|\Z)",
            re.DOTALL,
        )
        self.blocos = []
        for m in padrao.finditer(texto):
            self.blocos.append(
                BlocoRAG(
                    id=m.group("id"),
                    titulo=m.group("titulo").strip(),
                    texto=m.group("corpo").strip(),
                )
            )
        self._indexar()

    def _indexar(self) -> None:
        if not self.blocos:
            return
        textos = [f"{b.titulo}\n{b.texto}" for b in self.blocos]
        self._vectorizer = TfidfVectorizer(
            analyzer="word",
            ngram_range=(1, 2),
            max_features=5000,
            sublinear_tf=True,
        )
        self._matriz = self._vectorizer.fit_transform(textos)

    def buscar(self, consulta: str, top_k: int | None = None) -> list[ResultadoRAG]:
        if self._vectorizer is None or self._matriz is None:
            return []
        top_k = top_k or settings.RAG_TOP_K
        vetor = self._vectorizer.transform([consulta])
        scores = cosine_similarity(vetor, self._matriz).flatten()
        indices = scores.argsort()[::-1][:top_k]
        return [
            ResultadoRAG(bloco=self.blocos[i], score=float(scores[i]))
            for i in indices
            if scores[i] > 0.0
        ]


_indice_global: IndiceRAG | None = None


def obter_indice() -> IndiceRAG:
    global _indice_global
    if _indice_global is None:
        _indice_global = IndiceRAG()
        _indice_global.carregar_manual()
    return _indice_global


def buscar_trechos(consulta: str, top_k: int | None = None) -> list[ResultadoRAG]:
    return obter_indice().buscar(consulta, top_k)
