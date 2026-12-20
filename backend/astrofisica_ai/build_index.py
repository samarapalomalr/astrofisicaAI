"""Baixa os artigos do arXiv, extrai o texto e grava data/index/chunks.json.

    python -m astrofisica_ai.build_index            # baixa (se preciso) e indexa
    python -m astrofisica_ai.build_index --sem-download
"""
from __future__ import annotations

import argparse
import json

from .corpus import INDEX_DIR, PAPERS, PDF_DIR, download, private_papers
from .pdftext import chunk_pages, extract_pages


def build(do_download: bool = True) -> list[dict]:
    if do_download:
        download()
    chunks, pages_out = [], {}
    papers = [dict(p, path=str(PDF_DIR / f"{p['key']}.pdf")) for p in PAPERS] + private_papers()
    for p in papers:
        try:
            pages = extract_pages(p["path"])
        except FileNotFoundError:
            print(f"faltando: {p['path']}")
            continue
        pages_out[p["key"]] = pages
        for n, c in enumerate(chunk_pages(pages)):
            chunks.append(dict(id=f"{p['key']}:p{c['page']}:{n}", paper=p["key"], page=c["page"],
                               section=c["section"], title=p["title"], text=c["text"],
                               private=bool(p.get("private"))))
        print(f"{p['key']:<14} {len(pages):3d} páginas")
    INDEX_DIR.mkdir(parents=True, exist_ok=True)
    (INDEX_DIR / "chunks.json").write_text(json.dumps(chunks, ensure_ascii=False))
    # texto completo por página (para a ferramenta ler_pagina)
    (INDEX_DIR / "pages.json").write_text(json.dumps(pages_out, ensure_ascii=False))
    print(f"{len(chunks)} trechos em {INDEX_DIR / 'chunks.json'}")
    return chunks


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sem-download", action="store_true")
    a = ap.parse_args()
    build(not a.sem_download)


if __name__ == "__main__":
    main()
