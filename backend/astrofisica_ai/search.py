"""Busca nos trechos: BM25 (palavras), embeddings (significado) e híbrida (RRF).

Os artigos estão em inglês e as perguntas costumam vir em português. O BM25 puro
não liga "anã" a "dwarf"; por isso há um pequeno glossário de astrofísica para
traduzir os termos da consulta. Os embeddings do Gemini são multilíngues e não
precisam disso. A avaliação compara as variantes.
"""
from __future__ import annotations

import json
import logging
import math
import os
import re
import threading
import unicodedata
from collections import Counter

import numpy as np

from .corpus import INDEX_DIR

STOP = set("""a an and are as at be by for from has have in is it its of on or that the this to was were with
which we our these their than also into been can not but all such may using used both other more between
o a os as um uma de do da dos das e é em no na nos nas que para por com se ao à como mais qual quais quantas
quantos sobre segundo foi foram ser são entre essa esse esta este artigo artigos estrela estrelas""".split())

# glossário de termos (português → inglês) para a busca por palavras
GLOSSARY = {
    "anã": "dwarf", "anãs": "dwarfs", "ana": "dwarf", "anas": "dwarfs", "gigante": "giant", "gigantes": "giants",
    "subgigante": "subgiant", "subgigantes": "subgiants", "bário": "barium", "bario": "barium", "literatura": "literature",
    "massa": "mass", "massas": "masses", "metalicidade": "metallicity", "abundância": "abundance",
    "abundâncias": "abundances", "abundancia": "abundance", "abundancias": "abundances",
    "carbono": "carbon", "nitrogênio": "nitrogen", "oxigênio": "oxygen", "európio": "europium eu",
    "lantânio": "lanthanum la", "cério": "cerium ce", "ítrio": "yttrium", "zircônio": "zirconium",
    "estrôncio": "strontium sr", "nióbio": "niobium nb", "molibdênio": "molybdenum mo", "rutênio": "ruthenium ru",
    "samário": "samarium sm", "neodímio": "neodymium nd", "ferro": "iron fe", "disco": "disc disk",
    "fino": "thin", "espesso": "thick", "halo": "halo", "binária": "binary", "binárias": "binaries",
    "companheira": "companion", "companheiras": "companions", "anã branca": "white dwarf",
    "branca": "white", "brancas": "white", "órbita": "orbit orbital", "órbitas": "orbits orbital",
    "período": "period", "excentricidade": "eccentricity", "temperatura": "temperature teff",
    "gravidade": "gravity logg", "superficial": "surface", "luminosidade": "luminosity", "raio": "radius",
    "distância": "distance", "paralaxe": "parallax", "telescópio": "telescope", "espectro": "spectrum",
    "espectros": "spectra", "espectrógrafo": "spectrograph", "resolução": "resolution", "modelos": "models",
    "modelo": "model", "nucleossíntese": "nucleosynthesis", "captura": "capture", "nêutrons": "neutron neutrons",
    "nêutron": "neutron", "processo": "process", "elementos": "elements", "elemento": "element",
    "pesados": "heavy", "leves": "light", "rotação": "rotation", "cinemática": "kinematics",
    "fonte": "source", "diluição": "dilution", "fortes": "strong", "forte": "strong", "fracas": "mild weak",
    "suaves": "mild", "mediana": "median", "média": "mean average", "linhas": "lines", "linha": "line",
    "diagrama": "diagram", "evolutivas": "evolutionary", "trilhas": "tracks", "pico": "peak",
    "distribuição": "distribution", "amostra": "sample", "primeira": "first", "vez": "time",
    "novas": "new", "nova": "new", "confirmadas": "confirmed identified", "identificadas": "identified",
    "probabilidade": "probability", "idade": "age", "idades": "ages", "velocidade": "velocity",
    "radial": "radial", "excluído": "excluded", "excluíram": "excluded", "transferência": "transfer",
}


def strip_accents(s: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn")


def _stem(w: str) -> str:
    # radical mínimo para o inglês: dwarfs → dwarf, abundances → abundance
    if len(w) > 4 and w.endswith("ies"):
        return w[:-3] + "y"
    if len(w) > 3 and w.endswith("s") and not w.endswith("ss"):
        return w[:-1]
    return w


def tokenize(text: str) -> list[str]:
    t = strip_accents(text.lower())
    toks = re.findall(r"[a-z]+|\d+(?:\.\d+)?", t.replace(",", "."))
    return [_stem(w) for w in toks if w not in STOP and (len(w) > 1 or w.isdigit())]


def expand_query(q: str) -> str:
    low = q.lower()
    extra = []
    for pt, en in GLOSSARY.items():
        if re.search(rf"\b{re.escape(pt)}\b", low):
            extra.append(en)
    return q + " " + " ".join(extra)


class BM25:
    def __init__(self, docs: list[str], k1: float = 1.4, b: float = 0.75):
        self.k1, self.b = k1, b
        self.toks = [tokenize(d) for d in docs]
        self.len = np.array([len(t) for t in self.toks], dtype=float)
        self.avg = self.len.mean() if len(self.len) else 1.0
        self.tf = [Counter(t) for t in self.toks]
        df = Counter(w for t in self.toks for w in set(t))
        N = len(docs)
        self.idf = {w: math.log(1 + (N - n + 0.5) / (n + 0.5)) for w, n in df.items()}

    def scores(self, query: str) -> np.ndarray:
        q = tokenize(query)
        s = np.zeros(len(self.toks))
        for w in set(q):
            idf = self.idf.get(w)
            if idf is None:
                continue
            f = np.array([tf.get(w, 0) for tf in self.tf], dtype=float)
            s += idf * f * (self.k1 + 1) / (f + self.k1 * (1 - self.b + self.b * self.len / self.avg))
        return s


class Index:
    """Trechos + BM25 + (opcional) matriz de embeddings normalizada."""

    def __init__(self, chunks: list[dict], embeddings: np.ndarray | None = None, embedder=None):
        self.chunks = chunks
        self.bm25 = BM25([f"{c.get('title', '')} {c['text']}" for c in chunks])
        self.emb = embeddings
        self.embedder = embedder

    @classmethod
    def load(cls, embedder=None):
        path = INDEX_DIR / "chunks.json"
        if not path.exists():
            raise FileNotFoundError("índice não encontrado: rode `python -m astrofisica_ai.build_index`")
        chunks = json.loads(path.read_text())
        emb = None
        if embedder is not None:
            emb = embedder.load_or_build(chunks)
        return cls(chunks, emb, embedder)

    def _filter(self, paper: str | None) -> np.ndarray:
        if not paper:
            return np.ones(len(self.chunks), dtype=bool)
        return np.array([c["paper"] == paper for c in self.chunks])

    def rank(self, query: str, method: str = "hybrid", paper: str | None = None) -> list[tuple[int, float]]:
        mask = self._filter(paper)
        lists = []
        if method in ("bm25", "bm25+glossario", "hybrid") or self.emb is None:
            q = query if method == "bm25" else expand_query(query)
            s = self.bm25.scores(q)
            s[~mask] = -1
            lists.append(s)
        if method in ("embeddings", "hybrid") and self.emb is not None:
            qv = self.embedder.embed_query(query)
            s = self.emb @ qv
            s[~mask] = -1
            lists.append(s)
        if len(lists) == 1:
            s = lists[0]
            order = np.argsort(-s)
            return [(int(i), float(s[i])) for i in order if s[i] > 0 and mask[i]]
        # fusão por posição recíproca (Reciprocal Rank Fusion, k = 60)
        fused = np.zeros(len(self.chunks))
        for s in lists:
            order = np.argsort(-s)
            ranks = np.empty(len(s)); ranks[order] = np.arange(len(s))
            fused += 1.0 / (60 + ranks)
        fused[~mask] = -1
        order = np.argsort(-fused)
        return [(int(i), float(fused[i])) for i in order if mask[i]]

    def search(self, query: str, k: int = 6, method: str = "hybrid", paper: str | None = None) -> list[dict]:
        out = []
        for i, score in self.rank(query, method, paper)[:k]:
            out.append(dict(self.chunks[i], score=round(score, 4), idx=i))
        return out


_index = None
_lock = threading.Lock()
EMBED_ERROR = None   # motivo da falha dos embeddings, mostrado em /api/health
log = logging.getLogger("astrofisica_ai.search")


def get_index() -> Index:
    """Carrega o índice na hora com BM25. Os embeddings (se houver chave) são calculados
    em segundo plano; enquanto isso, a busca funciona só por palavras."""
    global _index, EMBED_ERROR
    with _lock:
        if _index is None:
            _index = Index.load(None)
            key = os.getenv("GEMINI_API_KEY", "").strip()
            if key and os.getenv("ESPECTRO_EMBEDDINGS", "1") != "0":
                try:
                    from .embed import GeminiEmbedder
                    _index.embedder = GeminiEmbedder(key, os.getenv("GEMINI_EMBED_MODEL", "gemini-embedding-001"))
                    if os.getenv("VERCEL"):  # vetores prontos no repositório: carrega já, em milissegundos
                        _build_embeddings(_index)
                    else:
                        threading.Thread(target=_build_embeddings, args=(_index,), daemon=True).start()
                except Exception as e:  # noqa: BLE001
                    EMBED_ERROR = f"{type(e).__name__}: {e}"[:300]
    return _index


def _build_embeddings(index: Index):
    global EMBED_ERROR
    try:
        index.emb = index.embedder.load_or_build(index.chunks)
        EMBED_ERROR = None
        log.info("embeddings prontos: busca híbrida ativada")
    except Exception as e:  # noqa: BLE001
        EMBED_ERROR = f"{type(e).__name__}: {e}"[:300]
        log.warning("embeddings falharam (%s); seguindo só com BM25", e)


def embeddings_status() -> str | None:
    idx = _index
    if idx is None or idx.embedder is None:
        return None
    if idx.emb is not None:
        return "prontos"
    done, total = getattr(idx.embedder, "progress", (0, 0))
    return f"calculando {done}/{total}" if total else "calculando"


def wait_embeddings(timeout: float = 3600) -> bool:
    """Para a avaliação: espera os embeddings ficarem prontos (ou falharem)."""
    import time
    t0 = time.time()
    while time.time() - t0 < timeout:
        idx = _index
        if idx is None or idx.embedder is None or idx.emb is not None or EMBED_ERROR:
            return idx is not None and idx.emb is not None
        time.sleep(2)
    return False
