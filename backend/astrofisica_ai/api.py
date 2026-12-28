"""API FastAPI: chat com o agente, lista de artigos, avaliação e o site estático."""
from __future__ import annotations

import json
import logging
import os
import time
from collections import defaultdict, deque
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import agent as agent_mod
from .corpus import PAPERS, pdf_url
from . import search as search_mod
from .search import get_index

log = logging.getLogger("astrofisica_ai.api")
FRONTEND = Path(__file__).resolve().parents[2] / "frontend"
app = FastAPI(title="AstrofísicaAI")

# limite simples por IP: 12 perguntas a cada 10 minutos (protege a cota gratuita)
_hits: dict[str, deque] = defaultdict(deque)


def _ip(request: Request) -> str:
    """Endereço da pessoa, informado pela hospedagem. Sem isto, todos dividiriam o mesmo limite."""
    h = request.headers
    if os.getenv("VERCEL"):
        ip = h.get("x-real-ip")
    elif os.getenv("RENDER"):
        ip = h.get("cf-connecting-ip") or h.get("x-forwarded-for", "").split(",")[0].strip()
    else:
        ip = None
    return ip or (request.client.host if request.client else "?")


def _rate_limit(ip: str, limit: int = 12, window: int = 600):
    q, now = _hits[ip], time.time()
    while q and now - q[0] > window:
        q.popleft()
    if len(q) >= limit:
        raise HTTPException(429, "Muitas perguntas seguidas. Espere alguns minutos e tente de novo.")
    q.append(now)


@app.on_event("startup")
def _warmup():
    # carrega o índice (e calcula os embeddings, se for o caso) sem travar a primeira pergunta
    import threading
    threading.Thread(target=lambda: _safe(get_index), daemon=True).start()


def _safe(fn):
    try:
        fn()
    except Exception as e:  # noqa: BLE001
        log.warning("aquecimento falhou: %s", e)


class ChatIn(BaseModel):
    message: str = Field(min_length=2, max_length=800)
    history: list[dict] = Field(default_factory=list)


@app.get("/api/health")
def health():
    idx = get_index()
    a = agent_mod.get_agent()
    return dict(ok=True, provider=a.name, model=getattr(a, "model", None), chunks=len(idx.chunks),
                embeddings=idx.emb is not None, embeddings_status=search_mod.embeddings_status(),
                embeddings_erro=search_mod.EMBED_ERROR)


@app.get("/api/papers")
def papers():
    idx = get_index()
    count = defaultdict(int)
    for c in idx.chunks:
        count[c["paper"]] += 1
    return [dict(p, url=pdf_url(p), abs=f"https://arxiv.org/abs/{p['arxiv']}", chunks=count[p["key"]]) for p in PAPERS]


@app.post("/api/chat")
def chat(body: ChatIn, request: Request):
    _rate_limit(_ip(request))
    try:
        return agent_mod.ask(body.message.strip(), get_index(), body.history)
    except Exception as e:  # noqa: BLE001
        msg = str(e)
        if "429" in msg or "RESOURCE_EXHAUSTED" in msg:
            raise HTTPException(503, "A cota gratuita do modelo acabou por agora. Tente mais tarde.") from e
        if "API key" in msg or "API_KEY" in msg:
            raise HTTPException(500, "A chave GEMINI_API_KEY é inválida.") from e
        log.exception("erro no chat")
        raise HTTPException(500, "Algo deu errado ao responder. Tente de novo.") from e


@app.get("/api/eval")
def evaluation():
    p = FRONTEND / "data" / "eval.json"
    if not p.exists():
        raise HTTPException(404, "avaliação ainda não rodada")
    return json.loads(p.read_text())


if FRONTEND.exists():
    app.mount("/static", StaticFiles(directory=FRONTEND), name="static")

    @app.get("/")
    def home():
        return FileResponse(FRONTEND / "index.html")
