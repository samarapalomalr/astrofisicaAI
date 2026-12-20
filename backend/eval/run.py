"""Avaliação do AstrofísicaAI.

    python -m eval.run --busca              # só a recuperação de trechos (não gasta o modelo)
    python -m eval.run --agente             # o agente completo, pergunta por pergunta
    python -m eval.run --agente --limite 5  # só as 5 primeiras (teste)

Grava eval/resultados/*.json e o resumo em frontend/data/eval.json (lido pelo site).
"""
from __future__ import annotations

import argparse
import json
import os
import re
import time
import unicodedata
from datetime import datetime, timezone
from pathlib import Path

from astrofisica_ai.agent import ask, get_agent
from astrofisica_ai.search import get_index, wait_embeddings

HERE = Path(__file__).resolve().parent
QUESTIONS = json.loads((HERE / "questions.json").read_text())
OUT_DIR = HERE / "resultados"
SITE = Path(__file__).resolve().parents[2] / "frontend" / "data" / "eval.json"


def _norm(s: str) -> str:
    s = unicodedata.normalize("NFC", s.lower()).replace("−", "-").replace("\u2009", " ")
    return s


def check_answer(answer: str, patterns: list[str]) -> bool:
    a = _norm(answer)
    return all(re.search(p, a) for p in patterns)


def eval_retrieval(index, methods):
    rows = []
    for q in QUESTIONS:
        if not q["artigos"]:
            continue
        for m in methods:
            ranked = index.rank(q["pergunta"], method=m)[:10]
            papers = [index.chunks[i]["paper"] for i, _ in ranked]
            first = next((r for r, p in enumerate(papers, 1) if p in q["artigos"]), None)
            covered = len({p for p in papers if p in q["artigos"]}) / len(q["artigos"])
            rows.append(dict(id=q["id"], metodo=m, hit1=first == 1, hit5=bool(first and first <= 5),
                             mrr=1 / first if first else 0.0, cobertura10=covered))
    summary = {}
    for m in methods:
        rs = [r for r in rows if r["metodo"] == m]
        summary[m] = {k: round(sum(r[k] for r in rs) / len(rs), 3) for k in ("hit1", "hit5", "mrr", "cobertura10")}
    return dict(resumo=summary, linhas=rows, perguntas=len({r["id"] for r in rows}))


def eval_agent(index, limit=None, pause=4.0):
    rows = []
    qs = QUESTIONS[:limit] if limit else QUESTIONS
    for q in qs:
        for attempt in range(3):
            try:
                out = ask(q["pergunta"], index)
                break
            except Exception as e:  # noqa: BLE001 (limite de requisições: espera mais)
                if attempt == 2:
                    raise
                print("  esperando a cota...", e)
                time.sleep(30 * (attempt + 1))
        cited = [c["paper"] for c in out["citations"]]
        if q["tipo"] == "fora_do_tema":
            correct = out["refused"]
        else:
            correct = (not out["refused"]) and check_answer(out["answer"], q["deve_conter"])
        cite_ok = None
        if q["artigos"]:
            cite_ok = any(p in q["artigos"] for p in cited)
        precision = (sum(p in q["artigos"] for p in cited) / len(cited)) if (cited and q["artigos"]) else None
        rows.append(dict(id=q["id"], tipo=q["tipo"], pergunta=q["pergunta"], resposta=out["answer"],
                         correta=correct, citou_artigo_certo=cite_ok, precisao_citacoes=precision,
                         recusou=out["refused"], fonte=out.get("fonte"), ferramentas=len(out["steps"]), segundos=out["seconds"],
                         citacoes=[f"{c['cite']}, p. {c['page']}" for c in out["citations"]],
                         passos=[s["summary"] for s in out["steps"]]))
        print(f"{q['id']} {'✓' if correct else '✗'} {q['pergunta'][:70]}")
        time.sleep(pause)
    def mean(vals):
        vals = [v for v in vals if v is not None]
        return round(sum(vals) / len(vals), 3) if vals else None
    by_type = {}
    for t in sorted({r["tipo"] for r in rows}):
        rs = [r for r in rows if r["tipo"] == t]
        by_type[t] = dict(n=len(rs), acerto=mean([r["correta"] for r in rs]))
    answerable = [r for r in rows if r["tipo"] != "fora_do_tema"]
    summary = dict(
        perguntas=len(rows), acerto=mean([r["correta"] for r in rows]), por_tipo=by_type,
        citou_artigo_certo=mean([r["citou_artigo_certo"] for r in rows]),
        precisao_citacoes=mean([r["precisao_citacoes"] for r in rows]),
        recusas_corretas=mean([r["recusou"] for r in rows if r["tipo"] == "fora_do_tema"]),
        acerto_artigos=mean([r["correta"] for r in rows if r["tipo"] in ("fato", "numero", "comparacao")]),
        acerto_geral=mean([r["correta"] for r in rows if r["tipo"] == "geral"]),
        recusas_indevidas=mean([r["recusou"] for r in answerable]),
        ferramentas_por_pergunta=mean([r["ferramentas"] for r in rows]),
        segundos_por_pergunta=mean([r["segundos"] for r in rows]))
    return dict(resumo=summary, linhas=rows)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--busca", action="store_true")
    ap.add_argument("--agente", action="store_true")
    ap.add_argument("--limite", type=int)
    ap.add_argument("--pausa", type=float, default=4.0)
    a = ap.parse_args()
    index = get_index()
    if index.embedder is not None:
        print("esperando os embeddings (na primeira vez leva uns 10 minutos por causa do limite gratuito)...")
        print("embeddings prontos" if wait_embeddings() else "sem embeddings: avaliando só a busca por palavras")
    OUT_DIR.mkdir(exist_ok=True)
    site = json.loads(SITE.read_text()) if SITE.exists() else {}
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M")
    if a.busca or not a.agente:
        methods = ["bm25", "bm25+glossario"] + (["embeddings", "hybrid"] if index.emb is not None else [])
        r = eval_retrieval(index, methods)
        (OUT_DIR / f"busca_{stamp}.json").write_text(json.dumps(r, ensure_ascii=False, indent=1))
        site["busca"] = dict(r, gerado_em=stamp)
        for m, s in r["resumo"].items():
            print(f"{m:16s} hit@1 {s['hit1']:.2f}  hit@5 {s['hit5']:.2f}  MRR {s['mrr']:.2f}")
    if a.agente:
        agent = get_agent()
        r = eval_agent(index, a.limite, a.pausa)
        r["modelo"] = getattr(agent, "model", agent.name)
        r["metodo_busca"] = "hybrid" if index.emb is not None else "bm25+glossario"
        (OUT_DIR / f"agente_{stamp}.json").write_text(json.dumps(r, ensure_ascii=False, indent=1))
        if not a.limite:
            site["agente"] = dict(r, gerado_em=stamp)
        print(json.dumps(r["resumo"], ensure_ascii=False, indent=1))
    SITE.parent.mkdir(parents=True, exist_ok=True)
    SITE.write_text(json.dumps(site, ensure_ascii=False, indent=1))
    print("resumo gravado em", SITE)


if __name__ == "__main__":
    main()
