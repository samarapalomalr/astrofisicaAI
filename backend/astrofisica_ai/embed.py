"""Embeddings do Gemini com cache por trecho e respeito ao limite gratuito.

O nível gratuito permite cerca de 30 mil tokens por minuto nos embeddings. O
acervo tem centenas de trechos, então o cálculo é feito em lotes, com pausas, e
salvo a cada lote em backend/embeddings/ (vetores, não texto). Esse arquivo
pode ir para o git: assim o servidor no Render não precisa recalcular tudo a
cada vez que acorda. Só trechos novos ou alterados são calculados.
"""
from __future__ import annotations

import hashlib
import logging
import os
import re
import time
from pathlib import Path

import numpy as np

log = logging.getLogger("astrofisica_ai.embed")
CACHE_DIR = Path(__file__).resolve().parent.parent / "embeddings"
TOKENS_PER_MIN = 24_000          # margem abaixo do limite de 30 mil


def chunk_hash(c: dict) -> str:
    return hashlib.sha1(f"{c.get('title', '')}\n{c['text']}".encode()).hexdigest()[:16]


def _tokens(text: str) -> int:
    return len(text) // 3 + 1


class GeminiEmbedder:
    def __init__(self, api_key: str, model: str = "gemini-embedding-001", dim: int = 768):
        from google import genai
        from google.genai import types

        self.client = genai.Client(api_key=api_key)
        self.types = types
        self.model = model
        self.dim = dim
        self.progress = (0, 0)       # (prontos, total), para o /api/health
        self._window: list[tuple[float, int]] = []

    def _wait_budget(self, tokens: int):
        while True:
            now = time.time()
            self._window = [(t, n) for t, n in self._window if now - t < 60]
            used = sum(n for _, n in self._window)
            if used + tokens <= TOKENS_PER_MIN or not self._window:
                self._window.append((now, tokens))
                return
            time.sleep(max(1.0, 60 - (now - self._window[0][0]) + 0.5))

    def _call(self, texts: list[str], task: str) -> np.ndarray:
        cfg = self.types.EmbedContentConfig(task_type=task, output_dimensionality=self.dim)
        for attempt in range(6):
            self._wait_budget(sum(_tokens(t) for t in texts))
            try:
                r = self.client.models.embed_content(model=self.model, contents=texts, config=cfg)
                M = np.asarray([e.values for e in r.embeddings], dtype=np.float32)
                return M / np.linalg.norm(M, axis=1, keepdims=True)
            except Exception as e:  # noqa: BLE001
                msg = str(e)
                if "429" not in msg and "RESOURCE_EXHAUSTED" not in msg or attempt == 5:
                    raise
                m = re.search(r"retry in ([\d.]+)s", msg)
                wait = float(m.group(1)) + 2 if m else 30 * (attempt + 1)
                log.info("limite de embeddings: esperando %.0f s", wait)
                time.sleep(wait)
        raise RuntimeError("embeddings indisponíveis")

    def embed_query(self, text: str) -> np.ndarray:
        return self._call([text], "RETRIEVAL_QUERY")[0]

    def _cache_path(self) -> Path:
        return CACHE_DIR / f"{self.model}_{self.dim}.npz"

    def load_or_build(self, chunks: list[dict]) -> np.ndarray:
        path = self._cache_path()
        cache: dict[str, np.ndarray] = {}
        if path.exists():
            z = np.load(path, allow_pickle=False)
            cache = dict(zip(z["hashes"].tolist(), z["vectors"]))
        hashes = [chunk_hash(c) for c in chunks]
        missing = [i for i, h in enumerate(hashes) if h not in cache]
        self.progress = (len(chunks) - len(missing), len(chunks))
        if missing and os.getenv("VERCEL"):
            # na função não dá para calcular aos poucos nem salvar: os poucos trechos sem vetor
            # ficam com zero e continuam aparecendo pela busca por palavras
            if len(missing) > 0.1 * len(chunks):
                raise RuntimeError(f"{len(missing)} trechos sem vetor em backend/embeddings/")
            zero = np.zeros(self.dim, dtype=np.float32)
            return np.stack([cache.get(h, zero) for h in hashes])
        if missing:
            log.info("calculando embeddings de %d trechos (os outros %d vêm do cache)", len(missing),
                     len(chunks) - len(missing))
            CACHE_DIR.mkdir(exist_ok=True)
            batch, size = [], 0
            for i in missing + [None]:
                if i is not None:
                    text = f"{chunks[i].get('title', '')}\n{chunks[i]['text']}"
                    if batch and (size + _tokens(text) > 8000 or len(batch) >= 40):
                        self._flush(batch, chunks, hashes, cache, path)
                        batch, size = [], 0
                    batch.append(i); size += _tokens(text)
                elif batch:
                    self._flush(batch, chunks, hashes, cache, path)
        return np.stack([cache[h] for h in hashes])

    def _flush(self, batch, chunks, hashes, cache, path):
        texts = [f"{chunks[i].get('title', '')}\n{chunks[i]['text']}" for i in batch]
        M = self._call(texts, "RETRIEVAL_DOCUMENT")
        for i, v in zip(batch, M):
            cache[hashes[i]] = v
        # salva a cada lote: se o processo parar, o que já foi feito não se perde
        keys = list(cache)
        np.savez(path, hashes=np.array(keys), vectors=np.stack([cache[k] for k in keys]))
        done = sum(h in cache for h in hashes)
        self.progress = (done, len(hashes))
        log.info("embeddings: %d/%d", done, len(hashes))
