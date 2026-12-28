"""Entrada da API na Vercel: o mesmo FastAPI usado no computador. O site (frontend/) sai direto da CDN."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
from astrofisica_ai.api import app  # noqa: E402,F401
