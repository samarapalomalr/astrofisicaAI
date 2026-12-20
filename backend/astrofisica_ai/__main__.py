"""Servidor local: python -m astrofisica_ai (lê o arquivo .env, se existir)."""
import os
from pathlib import Path

import uvicorn

env = Path(__file__).resolve().parents[1] / ".env"
if env.exists():
    for line in env.read_text().splitlines():
        if "=" in line and not line.lstrip().startswith("#"):
            k, v = line.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip().strip('"'))

uvicorn.run("astrofisica_ai.api:app", host="127.0.0.1", port=int(os.getenv("PORT", "8000")), reload=False)
