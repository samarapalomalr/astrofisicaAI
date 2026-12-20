"""Acervo de artigos: lista de artigos de acesso aberto do arXiv e download dos PDFs.

O texto dos artigos NÃO fica no repositório: os PDFs são baixados do arXiv na hora
de montar o índice (no seu computador ou no build do Render). O agente só mostra
trechos curtos, sempre com o link para o artigo original.

PDFs particulares (por exemplo, enviados pelo orientador) podem ser colocados em
data/privado/: entram no índice local, mas nunca no repositório nem no deploy.
"""
from __future__ import annotations

import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
PDF_DIR = DATA / "pdfs"
PRIVATE_DIR = DATA / "privado"
INDEX_DIR = DATA / "index"

PAPERS = [
    dict(key="roriz2024", arxiv="2402.14709", year=2024, authors="Roriz et al.",
         title="High-resolution spectroscopic analysis of four unevolved barium stars"),
    dict(key="roriz2021", arxiv="2108.08132", year=2021, authors="Roriz et al.",
         title="Heavy elements in barium stars"),
    dict(key="decastro2016", arxiv="1604.03031", year=2016, authors="de Castro et al.",
         title="Chemical abundances and kinematics of barium stars"),
    dict(key="cseh2018", arxiv="1810.01788", year=2018, authors="Cseh et al.",
         title="The s process in AGB stars as constrained by a large sample of barium stars"),
    dict(key="cseh2022", arxiv="2201.13379", year=2022, authors="Cseh et al.",
         title="Barium stars as tracers of s-process nucleosynthesis in AGB stars I. 28 stars with independently derived AGB mass"),
    dict(key="escorza2019", arxiv="1904.04095", year=2019, authors="Escorza et al.",
         title="Barium & related stars and their white-dwarf companions II. Main-sequence and subgiant stars"),
    dict(key="escorza2017", arxiv="1710.02029", year=2017, authors="Escorza et al.",
         title="Hertzsprung-Russell diagram and mass distribution of barium stars"),
    dict(key="yang2016", arxiv="1602.08704", year=2016, authors="Yang et al.",
         title="Chemical abundance analysis of 19 barium stars"),
]
BY_KEY = {p["key"]: p for p in PAPERS}


def cite(key: str) -> str:
    p = BY_KEY.get(key)
    return f"{p['authors']} ({p['year']})" if p else key


def pdf_url(p: dict, page: int | None = None) -> str:
    if not p.get("arxiv"):
        return ""
    return f"https://arxiv.org/pdf/{p['arxiv']}" + (f"#page={page}" if page else "")


def download(force: bool = False) -> list[Path]:
    """Baixa os PDFs do arXiv (com pausa entre pedidos, como o arXiv recomenda)."""
    PDF_DIR.mkdir(parents=True, exist_ok=True)
    out = []
    for i, p in enumerate(PAPERS):
        dst = PDF_DIR / f"{p['key']}.pdf"
        if dst.exists() and dst.stat().st_size > 10_000 and not force:
            out.append(dst)
            continue
        if i:
            time.sleep(3)
        req = urllib.request.Request(pdf_url(p), headers={"User-Agent": "astrofisicaAI/1.0 (projeto de estudo)"})
        with urllib.request.urlopen(req, timeout=60) as r:
            data = r.read()
        if not data.startswith(b"%PDF"):
            raise RuntimeError(f"o arXiv não devolveu um PDF para {p['arxiv']}")
        dst.write_bytes(data)
        print(f"baixado {p['key']} ({len(data) // 1024} KB)")
        out.append(dst)
    return out


def private_papers() -> list[dict]:
    """PDFs em data/privado/ viram artigos 'particulares' (só no índice local)."""
    if not PRIVATE_DIR.exists():
        return []
    items = []
    for f in sorted(PRIVATE_DIR.glob("*.pdf")):
        items.append(dict(key=f"privado-{f.stem.lower().replace(' ', '-')}", arxiv=None, year=None,
                          authors="particular", title=f.stem, path=str(f), private=True))
    return items
