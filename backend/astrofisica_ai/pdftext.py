"""Extração de texto dos PDFs, limpeza e divisão em trechos por página."""
from __future__ import annotations

import re
from pathlib import Path

SECTION_RE = re.compile(
    r"^\s*(?:\d+(?:\.\d+)*\.?\s+)?(abstract|introduction|observations?|data|analysis|results|discussion|"
    r"conclusions?|summary|atmospheric parameters|abundances?|kinematics|references|acknowledg\w*|appendix)\b",
    re.I)


def clean_page(text: str) -> str:
    lines = []
    for ln in text.splitlines():
        s = ln.strip()
        if len(s) <= 2:                       # marca d'água vertical do arXiv vira letras soltas
            continue
        if re.match(r"^arXiv:\d{4}\.\d{4,5}", s):
            continue
        lines.append(s)
    t = "\n".join(lines)
    t = re.sub(r"(\w)-\n(\w)", r"\1\2", t)      # junta palavras hifenizadas no fim da linha
    t = re.sub(r"\s*\n\s*", " ", t)
    t = re.sub(r"\s{2,}", " ", t)
    return t.strip()


def extract_pages(path: str | Path) -> list[str]:
    from pypdf import PdfReader

    reader = PdfReader(str(path))
    return [clean_page(p.extract_text() or "") for p in reader.pages]


def guess_section(text: str, current: str | None) -> str | None:
    head = text[:400]
    for m in re.finditer(r"(?:^|\.\s)(\d+(?:\.\d+)?\.?\s+[A-Z][A-Za-z ]{3,40})", head):
        s = SECTION_RE.match(m.group(1))
        if s:
            return s.group(1).capitalize()
    return current


JUNK_RE = re.compile(r"(University|Universit[àé]|Observat[oó]rio|Institut|Department|Laborat[oó]rio|e-mail|@|"
                     r"Received\b|Accepted\b|in original form|Key words|ORCID|arXiv:\d)", re.I)


def drop_front_matter(sentences: list[str]) -> list[str]:
    """Tira frases de afiliação, e-mail e datas de recebimento, que só poluem a busca."""
    return [s for s in sentences if len(JUNK_RE.findall(s)) < 2 and not re.search(r"@\w", s)]


def chunk_pages(pages: list[str], size: int = 1100, overlap: int = 220, stop_at_references: bool = True):
    """Divide cada página em trechos de ~size caracteres, cortando em fim de frase.

    Os trechos nunca atravessam páginas, para a citação apontar a página certa.
    A seção de referências é descartada (só atrapalha a busca).
    """
    chunks = []
    section = None
    for pno, text in enumerate(pages, start=1):
        if not text:
            continue
        if stop_at_references:
            m = re.search(r"\b(References|REFERENCES|Bibliography)\b(?!\s+(?:to|in|for))", text)
            if m and pno > 2 and m.start() < len(text) * 0.8:
                text = text[: m.start()]
                if len(text) < 200:
                    break
        section = guess_section(text, section)
        sentences = re.split(r"(?<=[.!?])\s+(?=[A-Z(\[])", text)
        if pno <= 2:
            sentences = drop_front_matter(sentences)
        buf = ""
        for s in sentences:
            if len(buf) + len(s) > size and buf:
                chunks.append(dict(page=pno, section=section, text=buf.strip()))
                buf = buf[-overlap:].split(" ", 1)[-1] + " "
            buf += s + " "
        if buf.strip():
            chunks.append(dict(page=pno, section=section, text=buf.strip()))
        if stop_at_references and re.search(r"\bReferences\b", pages[pno - 1]) and pno > 2:
            pass
    return chunks
