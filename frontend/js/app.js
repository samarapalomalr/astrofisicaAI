import { initStarLab } from "./star.js";

// AstrofísicaAI: conversa com o agente, fontes citadas, avaliação e acervo.

const $ = (s) => document.querySelector(s);
const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);
const pct = (v) => (v == null ? "—" : `${Math.round(v * 100)}%`);

const SUGGESTIONS = [
  ["Estrelas", "O que acontece quando uma estrela como o Sol morre?"],
  ["Nos artigos", "Como uma estrela de bário recebe elementos pesados?"],
  ["Cosmologia", "Como sabemos que o Universo está se expandindo?"],
  ["Nos artigos", "Quantas anãs de bário já foram confirmadas por espectroscopia de alta resolução?"],
  ["Conta", "Qual seria o raio de uma estrela com 0,9 massa solar e log g = 4,4?"],
  ["Buracos negros", "O que é o horizonte de eventos?"]
];

const history = [];
let busy = false;

// ------------------------------------------------------------ laboratório da estrela
const lab = initStarLab(document.querySelector(".hero"));

/** Respostas às vezes vêm com LaTeX ($s$, $M_\odot$, 10^{6}): converte para texto legível. */
function prettyMath(html) {
  const SYM = { "\\odot": "☉", "\\sun": "☉", "\\sim": "~", "\\approx": "≈", "\\times": "×", "\\lesssim": "≲", "\\gtrsim": "≳",
    "\\leq": "≤", "\\geq": "≥", "\\pm": "±", "\\alpha": "α", "\\beta": "β", "\\lambda": "λ", "\\mu": "μ", "\\AA": "Å", "\\rm ": "", "\\mathrm": "" };
  return html.replace(/\$\$?([^$]{1,80})\$?\$/g, (_, m) => {
    let t = m;
    for (const [k, v] of Object.entries(SYM)) t = t.split(k).join(v);
    t = t.replace(/\^\{([^}]*)\}|\^(\S)/g, (_, a, b) => `<sup class="math">${a ?? b}</sup>`)
      .replace(/_\{([^}]*)\}|_(\S)/g, (_, a, b) => `<sub>${a ?? b}</sub>`)
      .replace(/[{}\\]/g, "");
    return t;
  });
}

// ------------------------------------------------------------ conversa
function addUser(text) {
  $("#empty")?.remove();
  const d = document.createElement("div");
  d.className = "msg-user";
  d.textContent = text;
  $("#messages").appendChild(d);
  return d;
}

function addBot() {
  const d = document.createElement("div");
  d.className = "msg-bot working";
  d.innerHTML = `<span class="avatar" aria-hidden="true"></span><div class="bubble"><ul class="steps"><li class="thinking">Pensando…</li></ul><div class="answer"></div><p class="meta"></p></div>`;
  $("#messages").appendChild(d);
  d.scrollIntoView({ behavior: "smooth", block: "end" });
  return d;
}

function renderAnswer(box, data) {
  const steps = box.querySelector(".steps");
  steps.innerHTML = data.steps.map((s) => `<li>${esc(label(s))}</li>`).join("");
  box.classList.remove("working");
  if (data.steps.some((s) => s.tool === "buscar")) lab.pulse();
  const order = data.citations.map((c) => c.id);
  // troca [S3] e [S1, S4] por números sobrescritos clicáveis
  const html = esc(data.answer).replace(/\[((?:[SP]\d+)(?:\s*,\s*[SP]\d+)*)\]/g, (_, g) =>
    g.split(/\s*,\s*/).map((id) => {
      const n = order.indexOf(id) + 1;
      return n ? `<sup data-src="${id}" title="Ver fonte">${n}</sup>` : "";
    }).join(""));
  box.querySelector(".answer").innerHTML = prettyMath(html).replace(/\*\*(.+?)\*\*/g, "<b>$1</b>");
  const [cls, origem] = data.refused ? ["fora", "fora do tema"] : (data.fonte ?? (data.citations.length ? "artigos" : "geral")) === "artigos" ? ["artigos", "com base nos artigos"] : ["geral", "conhecimento geral"];
  box.querySelector(".meta").innerHTML = `<span class="badge ${cls}">${origem}</span><span>` +
    `${data.steps.length} ${data.steps.length === 1 ? "ação" : "ações"} · ${String(data.seconds).replace(".", ",")} s` +
    (data.provider === "demo" ? " · modo demonstração" : "") + "</span>";
  // cada resposta guarda as próprias fontes: clicar num número de uma resposta antiga mostra as dela
  box.querySelectorAll("sup[data-src]").forEach((s) => s.addEventListener("click", () => {
    if (shown !== box) { renderSources(data.citations); shown = box; }
    flash(s.dataset.src);
  }));
  if (data.citations.length) { renderSources(data.citations); shown = box; }
}

let shown = null;

function label(s) {
  if (s.tool === "buscar") return `Buscou “${s.args.consulta}”${s.args.artigo ? ` em ${s.args.artigo}` : ""}: ${s.summary.split(" para ")[0]}`;
  if (s.tool === "ler_pagina") return `Leu a página ${s.args.pagina} de ${s.args.artigo}`;
  if (s.tool === "calcular") return `Calculou ${s.summary}`;
  if (s.tool === "listar_artigos") return "Consultou a lista de artigos";
  return s.summary;
}

function renderSources(cits) {
  $("#sources-empty").hidden = cits.length > 0;
  $("#sources").innerHTML = cits.map((c, i) => `
    <li class="src" id="src-${c.id}">
      <header><span class="n">${i + 1}</span><span class="who">${esc(c.cite)}</span><span class="pg">p. ${c.page}</span></header>
      <p>“${esc(c.text.slice(0, 420))}${c.text.length > 420 ? "…" : ""}”</p>
      ${c.url ? `<a href="${c.url}" target="_blank" rel="noopener">Abrir o artigo nessa página</a>` : `<span class="muted">documento particular</span>`}
    </li>`).join("");
}

function flash(id) {
  const el = document.getElementById(`src-${id}`);
  if (!el) return;
  el.scrollIntoView({ behavior: "smooth", block: "nearest" });
  el.classList.add("flash");
  setTimeout(() => el.classList.remove("flash"), 1400);
}

async function send(text) {
  if (busy || !text.trim()) return;
  busy = true;
  $("#send").disabled = true;
  addUser(text);
  const box = addBot();
  try {
    const r = await fetch("/api/chat", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ message: text, history: history.slice(-6) })
    });
    const data = await r.json();
    if (!r.ok) throw new Error(data.detail || "erro");
    renderAnswer(box, data);
    history.push({ role: "user", text }, { role: "assistant", text: data.answer });
  } catch (e) {
    box.classList.remove("working");
    box.querySelector(".steps").innerHTML = "";
    box.querySelector(".answer").innerHTML = `<span class="err">${esc(e.message)}</span>`;
  } finally {
    busy = false;
    $("#send").disabled = false;
    // mostra o começo da resposta (a caixa de pergunta fixa embaixo não pode cobrir o texto)
    const r = box.getBoundingClientRect();
    if (r.top < 70 || r.top > innerHeight - 220) box.scrollIntoView({ behavior: "smooth", block: r.height > innerHeight - 200 ? "start" : "end" });
  }
}

function setupChat() {
  $("#suggestions").innerHTML = SUGGESTIONS.map(([tag, q]) => `<button type="button" data-q="${esc(q)}"><small>${tag}</small>${esc(q)}</button>`).join("");
  $("#suggestions").querySelectorAll("button").forEach((b) => b.addEventListener("click", () => send(b.dataset.q)));
  const ta = $("#q");
  ta.addEventListener("input", () => { ta.style.height = "auto"; ta.style.height = `${ta.scrollHeight}px`; });
  ta.addEventListener("keydown", (e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); $("#ask").requestSubmit(); } });
  $("#ask").addEventListener("submit", (e) => { e.preventDefault(); const t = ta.value; ta.value = ""; ta.style.height = "auto"; send(t); });
}

// ------------------------------------------------------------ abas
function setupTabs() {
  document.querySelector("[data-goto=eval]")?.addEventListener("click", () => {
    document.querySelector(".tabs [data-tab=eval]").click();
    document.getElementById("perguntar").scrollIntoView({ behavior: "smooth" });
  });
  document.querySelectorAll(".tabs button").forEach((b) => b.addEventListener("click", () => {
    document.querySelectorAll(".tabs button").forEach((x) => x.setAttribute("aria-selected", x === b));
    for (const t of ["chat", "eval", "papers"]) $(`#tab-${t}`).hidden = t !== b.dataset.tab;
    if (b.dataset.tab === "eval") loadEval();
    if (b.dataset.tab === "papers") loadPapers();
  }));
}

// ------------------------------------------------------------ avaliação
const TYPES = { fato: "Fatos dos artigos", numero: "Números dos artigos", comparacao: "Comparações entre artigos", calculo: "Contas", geral: "Astrofísica geral", fora_do_tema: "Fora do tema (deve recusar)" };
const METHODS = { bm25: "Palavras (BM25)", "bm25+glossario": "Palavras + glossário PT→EN", embeddings: "Embeddings", hybrid: "Híbrida (RRF)" };
let evalLoaded = false;

async function loadEval() {
  if (evalLoaded) return;
  evalLoaded = true;
  const el = $("#eval");
  let d = null;
  try { const r = await fetch("/api/eval"); if (r.ok) d = await r.json(); } catch { /* sem avaliação ainda */ }
  if (!d || (!d.agente && !d.busca)) {
    el.innerHTML = `<div class="pending">A avaliação ainda não foi rodada neste servidor. No computador: <code>python -m eval.run --busca</code> e <code>python -m eval.run --agente</code>.</div>`;
    return;
  }
  let html = "";
  if (d.agente) {
    const s = d.agente.resumo;
    html += `<div class="kpis">
      <div class="kpi"><b>${pct(s.acerto)}</b><span>respostas certas (${s.perguntas} perguntas)</span></div>
      <div class="kpi"><b>${pct(s.citou_artigo_certo)}</b><span>citaram o artigo de onde o fato vem</span></div>
      <div class="kpi"><b>${pct(s.acerto_geral)}</b><span>acerto em astrofísica geral</span></div>
      <div class="kpi"><b>${pct(s.recusas_corretas)}</b><span>perguntas fora do tema recusadas</span></div>
    </div>
    <p class="muted">Modelo ${esc(d.agente.modelo)}, busca ${esc(METHODS[d.agente.metodo_busca] || d.agente.metodo_busca)}.
    Em média ${String(s.ferramentas_por_pergunta).replace(".", ",")} ações e ${String(s.segundos_por_pergunta).replace(".", ",")} s por pergunta.
    Precisão das citações: ${pct(s.precisao_citacoes)} dos trechos citados vêm de um artigo esperado.</p>
    <h3>Por tipo de pergunta</h3>
    <table><thead><tr><th>Tipo</th><th>Perguntas</th><th>Acerto</th></tr></thead><tbody>
      ${Object.entries(s.por_tipo).map(([t, v]) => `<tr><td>${TYPES[t] || t}</td><td class="num">${v.n}</td>
        <td class="num"><span class="bar" style="width:${Math.round(v.acerto * 120)}px"></span>${pct(v.acerto)}</td></tr>`).join("")}
    </tbody></table>`;
  }
  if (d.busca) {
    html += `<h3>A busca acha o artigo certo?</h3>
    <p class="muted">Antes de qualquer resposta, a busca precisa trazer trechos do artigo certo. A pergunta em português vai direto para cada busca, sem a reescrita em inglês que o agente faz.</p>
    <table><thead><tr><th>Busca</th><th>Artigo certo em 1º</th><th>Entre os 5 primeiros</th><th>MRR</th></tr></thead><tbody>
      ${Object.entries(d.busca.resumo).map(([m, v]) => `<tr><td>${METHODS[m] || m}</td><td class="num">${pct(v.hit1)}</td>
        <td class="num"><span class="bar" style="width:${Math.round(v.hit5 * 120)}px"></span>${pct(v.hit5)}</td><td class="num">${v.mrr.toFixed(2).replace(".", ",")}</td></tr>`).join("")}
    </tbody></table>`;
  }
  if (d.agente) {
    html += `<h3>Pergunta por pergunta</h3>` + d.agente.linhas.map((r) => `
      <details class="q"><summary><span class="${r.correta ? "ok" : "no"}">${r.correta ? "✓" : "✗"}</span>
        <span>${esc(r.pergunta)}</span></summary>
        <div class="ans">${esc(r.resposta.replace(/\[(?:[SP]\d+)(?:\s*,\s*[SP]\d+)*\]/g, "").trim())}</div>
        <p class="small">${r.citacoes.length ? "Citou: " + esc(r.citacoes.join("; ")) : "Sem citações"} · ${esc(r.passos.join(" → "))}</p>
      </details>`).join("");
  }
  el.innerHTML = html;
}

// ------------------------------------------------------------ acervo
let papersLoaded = false;
async function loadPapers() {
  if (papersLoaded) return;
  papersLoaded = true;
  const list = await fetch("/api/papers").then((r) => r.json()).catch(() => []);
  $("#papers").innerHTML = list.map((p) => `
    <li><b>${esc(p.title)}</b><span>${esc(p.authors)} (${p.year}) · ${p.chunks} trechos indexados ·
      <a href="${p.abs}" target="_blank" rel="noopener">arXiv:${p.arxiv}</a></span></li>`).join("");
}

// ------------------------------------------------------------ início
setupTabs();
setupChat();
fetch("/api/health").then((r) => r.json()).then((h) => {
  $("#mode").textContent = h.provider === "demo"
    ? "Modo demonstração: sem chave do Gemini, ele mostra os trechos mais relevantes em vez de escrever a resposta."
    : `${h.model} · ${h.chunks} trechos indexados · busca ${h.embeddings ? "híbrida (palavras + embeddings)" : "por palavras"}` +
      (h.embeddings_erro ? ` · embeddings indisponíveis: ${h.embeddings_erro}` :
        h.embeddings_status && h.embeddings_status.startsWith("calculando") ? ` · embeddings: ${h.embeddings_status}` : "");
}).catch(() => {});
