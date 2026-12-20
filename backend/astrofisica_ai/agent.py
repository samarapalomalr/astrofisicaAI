"""O agente: ferramentas, laço de chamadas do Gemini, citações e modo demonstração."""
from __future__ import annotations

import json
import logging
import os
import re
import time

from .astro import OPERATIONS, calcular
from .corpus import BY_KEY, INDEX_DIR, PAPERS, cite, pdf_url, private_papers

log = logging.getLogger("astrofisica_ai.agent")

REFUSAL = "Eu respondo perguntas de astronomia e astrofísica."
MAX_ROUNDS = 6

SYSTEM_PROMPT = f"""Você é o AstrofísicaAI, um assistente de astrofísica: estrelas, evolução estelar, espectroscopia,
nucleossíntese, o Sistema Solar, galáxias, buracos negros, cosmologia e técnicas de observação.
Você também tem um acervo de artigos científicos sobre estrelas de bário, estrelas CH, estrelas AGB e o
processo-s, que consulta com as ferramentas.

Regras:
1. Se a pergunta tiver relação com os temas do acervo (estrelas de bário, estrelas CH, AGB, processo-s,
   abundâncias químicas, anãs brancas companheiras, binárias, nucleossíntese, os autores ou artigos do acervo),
   chame `buscar` antes de responder. Os artigos estão em inglês: escreva as consultas em INGLÊS, com os termos
   técnicos. Se a pergunta tiver várias partes ou comparar artigos, faça uma busca para cada parte.
2. Quando usar um trecho, cite-o com o identificador entre colchetes, por exemplo [S3] ou [S1, S4].
   Cite só trechos que você recebeu. Nunca invente citações.
3. Para perguntas gerais de astrofísica que os artigos não cobrem, responda com o seu conhecimento, de forma
   correta e didática, sem citações. Se buscou e não achou nos artigos, diga em meia frase que a resposta não
   vem do acervo e responda mesmo assim.
4. Se a pergunta não for de astronomia, astrofísica ou ciências próximas (física, matemática usada na área,
   história da astronomia), comece exatamente com "{REFUSAL}" e sugira, em uma frase, uma pergunta de astrofísica.
5. Para contas (raio a partir de massa e log g, distância pela paralaxe, magnitude absoluta, luminosidade),
   use a ferramenta `calcular` e mostre a fórmula usada.
6. Use `ler_pagina` quando precisar de uma tabela ou de mais contexto em volta de um trecho.
7. Responda em português do Brasil, de forma direta (2 a 7 frases), com números e unidades corretos.
8. Não use LaTeX nem cifrões: escreva símbolos e unidades em texto simples (M☉, 10⁶, ≲, Å, processo-s).
"""

TOOLS = [
    {
        "name": "buscar",
        "description": "Busca trechos relevantes nos artigos do acervo. Escreva a consulta em inglês.",
        "parameters": {
            "type": "object",
            "properties": {
                "consulta": {"type": "string", "description": "consulta em inglês, com termos técnicos"},
                "artigo": {"type": "string", "description": "opcional: chave de um artigo para buscar só nele",
                           "enum": [p["key"] for p in PAPERS]},
            },
            "required": ["consulta"],
        },
    },
    {
        "name": "ler_pagina",
        "description": "Devolve o texto de uma página inteira de um artigo (útil para tabelas).",
        "parameters": {
            "type": "object",
            "properties": {"artigo": {"type": "string", "enum": [p["key"] for p in PAPERS]},
                           "pagina": {"type": "integer"}},
            "required": ["artigo", "pagina"],
        },
    },
    {
        "name": "listar_artigos",
        "description": "Lista os artigos do acervo (chave, autores, ano e título).",
    },
    {
        "name": "calcular",
        "description": "Calculadora de astrofísica estelar. Operações: " + "; ".join(f"{k}: {v}" for k, v in OPERATIONS.items()),
        "parameters": {
            "type": "object",
            "properties": {
                "operacao": {"type": "string", "enum": list(OPERATIONS)},
                "massa": {"type": "number", "description": "massa em M☉"},
                "logg": {"type": "number"}, "raio": {"type": "number", "description": "raio em R☉"},
                "paralaxe_mas": {"type": "number"}, "magnitude": {"type": "number"},
                "distancia_pc": {"type": "number"}, "mbol": {"type": "number"},
            },
            "required": ["operacao"],
        },
    },
]


class Runner:
    """Executa as ferramentas e numera os trechos devolvidos (S1, S2...; páginas P1...)."""

    def __init__(self, index, method: str = "hybrid", k: int = 6):
        self.index, self.method, self.k = index, method, k
        self.sources: dict[str, dict] = {}
        self.steps: list[dict] = []
        self._pages = None

    def _new_id(self, prefix):
        return f"{prefix}{sum(1 for s in self.sources if s.startswith(prefix)) + 1}"

    def run(self, name: str, args: dict) -> dict:
        try:
            result, summary = self._run(name, args)
        except Exception as e:  # noqa: BLE001 (o erro volta para o modelo, que pode corrigir a chamada)
            result, summary = {"erro": str(e)}, f"erro: {e}"
        self.steps.append(dict(tool=name, args=args, summary=summary))
        return result

    def _run(self, name, a):
        if name == "buscar":
            hits = self.index.search(a["consulta"], k=self.k, method=self.method, paper=a.get("artigo"))
            out = []
            for h in hits:
                known = next((sid for sid, s in self.sources.items() if s.get("chunk") == h["id"]), None)
                sid = known or self._new_id("S")
                self.sources[sid] = dict(chunk=h["id"], paper=h["paper"], page=h["page"], text=h["text"])
                out.append(dict(id=sid, artigo=cite(h["paper"]), chave=h["paper"], pagina=h["page"],
                                secao=h.get("section"), texto=h["text"][:900]))
            return {"trechos": out}, f"{len(out)} trechos para “{a['consulta']}”"
        if name == "ler_pagina":
            if self._pages is None:
                self._pages = json.loads((INDEX_DIR / "pages.json").read_text())
            pages = self._pages.get(a["artigo"]) or []
            p = int(a["pagina"])
            if not 1 <= p <= len(pages):
                return {"erro": f"o artigo tem {len(pages)} páginas"}, "página inexistente"
            sid = self._new_id("P")
            self.sources[sid] = dict(chunk=None, paper=a["artigo"], page=p, text=pages[p - 1][:600])
            return {"id": sid, "artigo": cite(a["artigo"]), "pagina": p, "texto": pages[p - 1][:3500]}, \
                f"leu a página {p} de {cite(a['artigo'])}"
        if name == "listar_artigos":
            return {"artigos": [dict(chave=p["key"], autores=p["authors"], ano=p["year"], titulo=p["title"])
                                for p in PAPERS]}, "listou os artigos"
        if name == "calcular":
            args = {k: v for k, v in a.items() if v is not None}
            r = calcular(**args)
            return r, f"{a['operacao']}: {r['resultado']} {r['unidade']}"
        raise ValueError(f"ferramenta desconhecida: {name}")


def citations(answer: str, sources: dict[str, dict]) -> list[dict]:
    """Extrai [S3], [S1, P2]... na ordem em que aparecem na resposta."""
    seen = []
    for group in re.findall(r"\[((?:[SP]\d+)(?:\s*,\s*[SP]\d+)*)\]", answer):
        for sid in re.split(r"\s*,\s*", group):
            if sid in sources and sid not in seen:
                seen.append(sid)
    out = []
    papers = {**BY_KEY, **{p["key"]: p for p in private_papers()}}
    for sid in seen:
        s = sources[sid]
        p = papers.get(s["paper"], {})
        out.append(dict(id=sid, paper=s["paper"], page=s["page"], cite=cite(s["paper"]), title=p.get("title", ""),
                        url=pdf_url(p, s["page"]) if p else "", text=s["text"][:600]))
    return out


class GeminiAgent:
    name = "gemini"

    def __init__(self, api_key: str, model: str):
        from google import genai
        from google.genai import types

        self.client = genai.Client(api_key=api_key)
        self.types = types
        self.model = model

    def answer(self, question: str, history: list[dict], runner: Runner) -> str:
        t = self.types
        config = t.GenerateContentConfig(system_instruction=SYSTEM_PROMPT, temperature=0.2,
                                         tools=[t.Tool(function_declarations=TOOLS)])
        contents = []
        for turn in history[-8:]:
            text = (turn.get("text") or "").strip()
            if text:
                role = "model" if turn.get("role") in ("assistant", "model") else "user"
                contents.append(t.Content(role=role, parts=[t.Part(text=text)]))
        contents.append(t.Content(role="user", parts=[t.Part(text=question)]))
        response = None
        for _ in range(MAX_ROUNDS + 1):
            response = self.client.models.generate_content(model=self.model, contents=contents, config=config)
            calls = response.function_calls or []
            if not calls:
                break
            contents.append(response.candidates[0].content)
            parts = [t.Part.from_function_response(name=c.name, response=runner.run(c.name, dict(c.args or {})))
                     for c in calls]
            contents.append(t.Content(role="user", parts=parts))
        return ((response.text if response else "") or "").strip() or "Não consegui responder agora. Tente de novo."


DEMO_NOTE = ("No modo demonstração (sem modelo de linguagem) só consigo mostrar trechos dos artigos do acervo, "
             "e não encontrei trechos para esta pergunta.")


class DemoAgent:
    """Sem chave de API: devolve os trechos mais relevantes (busca por palavras + glossário)."""

    name = "demo"

    def answer(self, question: str, history: list[dict], runner: Runner) -> str:
        from .search import tokenize

        res = runner.run("buscar", {"consulta": question})
        hits = res.get("trechos", [])[:3]
        # nomes próprios e identificadores da pergunta (Betelgeuse, HD 12345) precisam existir no acervo
        words = re.sub(r"\b[A-ZÀ-Ú][\wÀ-ú-]+ et al\.?|\(?(19|20)\d{2}\)?", " ", question).split()
        words = [w.strip("?,.;:()") for w in words]
        names = [w for i, w in enumerate(words) if w and ((i > 0 and w[:1].isupper()) or any(ch.isdigit() for ch in w))]
        vocab = runner.index.bm25.idf
        missing = [w for w in names for tok in tokenize(w) if tok not in vocab]
        if not hits or missing:
            return DEMO_NOTE
        lines = ["Trechos mais relevantes do acervo (modo demonstração, sem modelo de linguagem):"]
        for h in hits:
            first = re.split(r"(?<=[.!?])\s+", h["texto"])[:2]
            lines.append(f"- {h['artigo']}, p. {h['pagina']}: “{' '.join(first)[:320]}” [{h['id']}]")
        return "\n".join(lines)


def runner_has_citations(text: str, runner: Runner) -> bool:
    return bool(citations(text, runner.sources))


def model_name() -> str:
    return os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite").strip()


_agent = None


def get_agent():
    global _agent
    if _agent is None:
        key = os.getenv("GEMINI_API_KEY", "").strip()
        if key:
            try:
                _agent = GeminiAgent(key, model_name())
            except ImportError:
                log.warning("google-genai não instalado; modo demonstração")
                _agent = DemoAgent()
        else:
            _agent = DemoAgent()
    return _agent


def ask(question: str, index, history: list[dict] | None = None, method: str | None = None, agent=None) -> dict:
    agent = agent or get_agent()
    method = method or ("hybrid" if index.emb is not None else "bm25+glossario")
    runner = Runner(index, method=method)
    t0 = time.time()
    text = agent.answer(question, history or [], runner)
    return dict(answer=text, citations=citations(text, runner.sources), steps=runner.steps,
                provider=agent.name, method=method, seconds=round(time.time() - t0, 2),
                refused=text.strip().startswith(REFUSAL),
                fonte="artigos" if runner_has_citations(text, runner) else "geral")
