import numpy as np

from astrofisica_ai import embed
from astrofisica_ai.embed import GeminiEmbedder


class FakeEmbedder(GeminiEmbedder):
    def __init__(self):            # sem cliente: só testa lotes e cache
        self.model, self.dim, self.progress, self._window, self.calls = "fake", 4, (0, 0), [], []

    def _call(self, texts, task):
        self.calls.append(len(texts))
        M = np.array([[len(t), 1, 0, 0] for t in texts], dtype=np.float32)
        return M / np.linalg.norm(M, axis=1, keepdims=True)


def test_cache_por_trecho(tmp_path, monkeypatch):
    monkeypatch.setattr(embed, "CACHE_DIR", tmp_path)
    chunks = [dict(title="t", text="x" * (100 + i)) for i in range(90)]
    e = FakeEmbedder()
    M = e.load_or_build(chunks)
    assert M.shape == (90, 4) and max(e.calls) <= 40 and sum(e.calls) == 90
    assert e.progress == (90, 90)
    # de novo: tudo vem do cache; um trecho novo calcula só ele
    e2 = FakeEmbedder()
    M2 = e2.load_or_build(chunks + [dict(title="t", text="novo")])
    assert e2.calls == [1] and np.allclose(M2[:90], M)
