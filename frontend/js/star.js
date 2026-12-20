// Laboratório da estrela: mude a temperatura e veja a cor da estrela, a curva de
// Planck e as linhas de absorção mudarem. Física simplificada, mas com os
// comportamentos certos: lei de Wien, Balmer mais forte perto de 10 000 K,
// metais e Na D nas estrelas frias, bandas de TiO nas M, hélio nas quentes, e
// as linhas de Ba II e Sr II reforçadas numa estrela de bário.

const H = 6.62607015e-34, C = 2.99792458e8, KB = 1.380649e-23;
const L0 = 360, L1 = 790;                         // faixa mostrada, em nm

export const PRESETS = [
  { id: "sol", name: "Sol", T: 5772, type: "G2 V", r: 1 },
  { id: "betelgeuse", name: "Betelgeuse", T: 3600, type: "M1–M2 Ia", r: 2.2 },
  { id: "sirius", name: "Sírius A", T: 9940, type: "A1 V", r: 1.15 },
  { id: "rigel", name: "Rigel", T: 12100, type: "B8 Ia", r: 1.8 },
  { id: "bario", name: "Estrela de bário", T: 4800, type: "gigante K, rica em bário", r: 1.5, barium: true }
];

// linhas: λ (nm), nome, de onde vem, e a força em função da temperatura
const gauss = (T, T0, w) => Math.exp(-((Math.log10(T) - Math.log10(T0)) ** 2) / (2 * w * w));
const LINES = [
  { l: 393.4, n: "Ca II K", el: "cálcio ionizado", f: (T) => 0.9 * gauss(T, 5200, 0.14) },
  { l: 396.8, n: "Ca II H", el: "cálcio ionizado", f: (T) => 0.85 * gauss(T, 5200, 0.14) },
  { l: 407.8, n: "Sr II", el: "estrôncio (processo-s)", f: (T, b) => (b ? 0.75 : 0.18) * gauss(T, 5000, 0.16) },
  { l: 410.2, n: "Hδ", el: "hidrogênio (Balmer)", f: (T) => 0.75 * gauss(T, 9500, 0.12) },
  { l: 434.0, n: "Hγ", el: "hidrogênio (Balmer)", f: (T) => 0.8 * gauss(T, 9500, 0.12) },
  { l: 438.4, n: "Fe I", el: "ferro", f: (T) => 0.55 * gauss(T, 4600, 0.13) },
  { l: 447.1, n: "He I", el: "hélio neutro", f: (T) => 0.7 * gauss(T, 22000, 0.1) },
  { l: 455.4, n: "Ba II", el: "bário ionizado (processo-s)", f: (T, b) => (b ? 0.9 : 0.2) * gauss(T, 5000, 0.16) },
  { l: 486.1, n: "Hβ", el: "hidrogênio (Balmer)", f: (T) => 0.85 * gauss(T, 9500, 0.12) },
  { l: 517.3, n: "Mg b", el: "magnésio", f: (T) => 0.6 * gauss(T, 4800, 0.14) },
  { l: 527.0, n: "Fe I", el: "ferro", f: (T) => 0.45 * gauss(T, 4600, 0.13) },
  { l: 587.6, n: "He I", el: "hélio neutro", f: (T) => 0.55 * gauss(T, 22000, 0.1) },
  { l: 589.3, n: "Na D", el: "sódio", f: (T) => 0.85 * gauss(T, 4000, 0.15) },
  { l: 614.2, n: "Ba II", el: "bário ionizado (processo-s)", f: (T, b) => (b ? 0.7 : 0.12) * gauss(T, 5000, 0.16) },
  { l: 649.7, n: "Ba II", el: "bário ionizado (processo-s)", f: (T, b) => (b ? 0.6 : 0.1) * gauss(T, 5000, 0.16) },
  { l: 656.3, n: "Hα", el: "hidrogênio (Balmer)", f: (T) => 0.9 * gauss(T, 9000, 0.14) }
];
// bandas moleculares de TiO (só nas estrelas frias): começo da banda e largura
const TIO = [[476, 12], [495, 14], [517, 16], [545, 18], [559, 16], [616, 20], [672, 22], [705, 26]];

function planck(lnm, T) {
  const l = lnm * 1e-9;
  return (2 * H * C * C) / l ** 5 / (Math.exp((H * C) / (l * KB * T)) - 1);
}

export function spectralType(T) {
  if (T >= 30000) return "O";
  if (T >= 10000) return "B";
  if (T >= 7500) return "A";
  if (T >= 6000) return "F";
  if (T >= 5200) return "G";
  if (T >= 3700) return "K";
  return "M";
}

/** Cor aproximada de um corpo negro (algoritmo de Tanner Helland), em [0, 255]. */
export function kelvinRGB(T) {
  const t = T / 100;
  let r, g, b;
  if (t <= 66) { r = 255; g = 99.47 * Math.log(t) - 161.12; b = t <= 19 ? 0 : 138.52 * Math.log(t - 10) - 305.04; }
  else { r = 329.7 * (t - 60) ** -0.1332; g = 288.12 * (t - 60) ** -0.0755; b = 255; }
  return [r, g, b].map((v) => Math.max(0, Math.min(255, v)));
}

/** Cor de um comprimento de onda visível (aproximação de Dan Bruton). */
function waveRGB(l) {
  let r = 0, g = 0, b = 0;
  if (l < 440) { r = -(l - 440) / 60; b = 1; }
  else if (l < 490) { g = (l - 440) / 50; b = 1; }
  else if (l < 510) { g = 1; b = -(l - 510) / 20; }
  else if (l < 580) { r = (l - 510) / 70; g = 1; }
  else if (l < 645) { r = 1; g = -(l - 645) / 65; }
  else { r = 1; }
  const edge = l < 420 ? 0.3 + 0.7 * (l - 380) / 40 : l > 700 ? 0.3 + 0.7 * (780 - l) / 80 : 1;
  const k = Math.max(0.08, Math.min(1, edge));
  return [r * k, g * k, b * k];
}

function absorption(l, T, barium) {
  let keep = 1;
  for (const ln of LINES) {
    const d = ln.f(T, barium);
    if (d < 0.02) continue;
    const w = ln.n.startsWith("H") ? 1.6 : 0.9;      // linhas de Balmer são mais largas
    keep *= 1 - d * Math.exp(-((l - ln.l) ** 2) / (2 * w * w));
  }
  if (T < 4200) {
    const s = Math.min(1, (4200 - T) / 900);
    for (const [l0, w] of TIO) if (l >= l0 && l < l0 + w) keep *= 1 - 0.45 * s * (1 - (l - l0) / w);
  }
  return keep;
}

export function initStarLab(root, { onChange } = {}) {
  const star = root.querySelector("#star");
  const spec = root.querySelector("#spec");
  const slider = root.querySelector("#temp");
  const tip = root.querySelector("#spec-tip");
  const out = {
    T: root.querySelector("#r-temp"), peak: root.querySelector("#r-peak"),
    type: root.querySelector("#r-type"), name: root.querySelector("#r-name")
  };
  const baBox = root.querySelector("#barium");
  const state = { T: 5772, barium: false, r: 1, preset: "sol", pulse: 0 };
  const reduce = matchMedia("(prefers-reduced-motion: reduce)").matches;

  // presets
  const box = root.querySelector("#presets");
  box.innerHTML = PRESETS.map((p) => `<button type="button" data-id="${p.id}">${p.name}</button>`).join("");
  box.querySelectorAll("button").forEach((b) => b.addEventListener("click", () => {
    const p = PRESETS.find((x) => x.id === b.dataset.id);
    animateTo(p.T, p.r);
    state.preset = p.id;
    baBox.checked = state.barium = !!p.barium;
    update();
  }));
  slider.addEventListener("input", () => { state.T = Number(slider.value); state.preset = null; update(); });
  baBox.addEventListener("change", () => { state.barium = baBox.checked; update(); });

  let anim = null;
  function animateTo(T, r) {
    const from = { T: state.T, r: state.r }, t0 = performance.now();
    cancelAnimationFrame(anim);
    const step = (now) => {
      const k = reduce ? 1 : Math.min(1, (now - t0) / 700);
      const e = 1 - (1 - k) ** 3;
      state.T = Math.exp(Math.log(from.T) + (Math.log(T) - Math.log(from.T)) * e);
      state.r = from.r + (r - from.r) * e;
      slider.value = Math.round(state.T);
      update(false);
      if (k < 1) anim = requestAnimationFrame(step);
    };
    anim = requestAnimationFrame(step);
  }

  function update(full = true) {
    const T = state.T;
    const peak = 2.897771955e6 / T;
    out.T.textContent = `${Math.round(T).toLocaleString("pt-BR")} K`;
    out.peak.textContent = `${Math.round(peak).toLocaleString("pt-BR")} nm` + (peak < 380 ? " (ultravioleta)" : peak > 750 ? " (infravermelho)" : "");
    const p = PRESETS.find((x) => x.id === state.preset);
    out.type.textContent = p ? p.type : `tipo ${spectralType(T)}`;
    out.name.textContent = p ? p.name : "Estrela de laboratório";
    box.querySelectorAll("button").forEach((b) => b.setAttribute("aria-pressed", b.dataset.id === state.preset));
    drawSpectrum();
    if (full && onChange) onChange(state);
  }

  // ---------------------------------------------------- espectro
  function drawSpectrum() {
    const dpr = Math.min(devicePixelRatio || 1, 2);
    const r = spec.getBoundingClientRect();
    if (!r.width) return;
    spec.width = r.width * dpr; spec.height = r.height * dpr;
    const ctx = spec.getContext("2d");
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    const W = r.width, Hh = r.height, band = Math.round(Hh * 0.46), top = Hh - band;
    ctx.clearRect(0, 0, W, Hh);
    const T = state.T;
    const peakL = Math.min(Math.max(2.897771955e6 / T, L0), L1);
    const Imax = planck(2.897771955e6 / T >= L0 && 2.897771955e6 / T <= L1 ? 2.897771955e6 / T : (2.897771955e6 / T < L0 ? L0 : L1), T);
    // faixa colorida com as linhas
    for (let x = 0; x < W; x++) {
      const l = L0 + ((L1 - L0) * x) / W;
      const I = planck(l, T) / Imax;
      const a = absorption(l, T, state.barium);
      const [cr, cg, cb] = waveRGB(l);
      const k = (0.25 + 0.75 * I) * a;
      ctx.fillStyle = `rgb(${cr * 255 * k},${cg * 255 * k},${cb * 255 * k})`;
      ctx.fillRect(x, top, 1.2, band);
    }
    // curva de Planck (intensidade relativa)
    ctx.beginPath();
    for (let x = 0; x <= W; x += 2) {
      const l = L0 + ((L1 - L0) * x) / W;
      const y = top - 8 - (planck(l, T) / Imax) * (top - 22) * absorption(l, T, state.barium) ** 0.35;
      x ? ctx.lineTo(x, y) : ctx.moveTo(x, y);
    }
    ctx.strokeStyle = "rgba(255,255,255,0.85)"; ctx.lineWidth = 1.6; ctx.stroke();
    // pico de Wien
    const px = ((peakL - L0) / (L1 - L0)) * W;
    ctx.setLineDash([3, 4]); ctx.strokeStyle = "rgba(255,255,255,0.35)";
    ctx.beginPath(); ctx.moveTo(px, 10); ctx.lineTo(px, top); ctx.stroke(); ctx.setLineDash([]);
    ctx.fillStyle = "rgba(255,255,255,0.7)"; ctx.font = "12px Instrument Sans, system-ui";
    const lab = 2.897771955e6 / T < L0 ? "← pico no ultravioleta" : 2.897771955e6 / T > L1 ? "pico no infravermelho →" : "pico de emissão";
    ctx.textAlign = px > W - 120 ? "right" : px < 120 ? "left" : "center";
    ctx.fillText(lab, Math.min(Math.max(px, 4), W - 4), 12);
    // escala de comprimentos de onda
    ctx.textAlign = "center"; ctx.fillStyle = "rgba(255,255,255,0.45)"; ctx.font = "11px Instrument Sans, system-ui";
    for (let l = 400; l <= 750; l += 50) ctx.fillText(`${l}`, ((l - L0) / (L1 - L0)) * W, top - 2 > 0 ? Hh - 4 : Hh - 4);
  }

  spec.addEventListener("pointermove", (e) => {
    const r = spec.getBoundingClientRect();
    const l = L0 + ((L1 - L0) * (e.clientX - r.left)) / r.width;
    const near = LINES.map((ln) => ({ ln, d: Math.abs(ln.l - l), s: ln.f(state.T, state.barium) }))
      .filter((o) => o.d < 2.5 && o.s > 0.08).sort((a, b) => a.d - b.d)[0];
    if (near) {
      tip.hidden = false;
      tip.innerHTML = `<b>${near.ln.n}</b> ${near.ln.l.toLocaleString("pt-BR")} nm<br>${near.ln.el}`;
      tip.style.left = `${e.clientX - r.left}px`;
    } else tip.hidden = true;
  });
  spec.addEventListener("pointerleave", () => { tip.hidden = true; });

  // ---------------------------------------------------- estrela
  function drawStar(t) {
    const dpr = Math.min(devicePixelRatio || 1, 2);
    const rect = star.getBoundingClientRect();
    if (!rect.width) return;
    if (star.width !== Math.round(rect.width * dpr)) { star.width = rect.width * dpr; star.height = rect.height * dpr; }
    const ctx = star.getContext("2d");
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    const W = rect.width, Hh = rect.height, cx = W / 2, cy = Hh / 2;
    ctx.clearRect(0, 0, W, Hh);
    const [r, g, b] = kelvinRGB(state.T);
    const R = Math.min(W, Hh) * 0.2 * Math.min(1.45, 0.75 + 0.3 * state.r) * (1 + 0.04 * state.pulse);
    // brilho difuso
    const outer = Math.min(W, Hh) / 2 - 2;            // o brilho some antes da borda do canvas
    const glow = ctx.createRadialGradient(cx, cy, R * 0.6, cx, cy, outer);
    glow.addColorStop(0, `rgba(${r},${g},${b},0.55)`);
    glow.addColorStop(0.35, `rgba(${r},${g},${b},0.16)`);
    glow.addColorStop(1, "rgba(0,0,0,0)");
    ctx.fillStyle = glow; ctx.fillRect(0, 0, W, Hh);
    // raios (difração), girando devagar
    ctx.save(); ctx.translate(cx, cy); ctx.rotate(reduce ? 0 : t / 40000);
    for (let i = 0; i < 4; i++) {
      ctx.rotate(Math.PI / 4);
      const L = Math.min(R * 3, outer);
      const sp = ctx.createLinearGradient(-L, 0, L, 0);
      sp.addColorStop(0, "rgba(255,255,255,0)"); sp.addColorStop(0.5, `rgba(${r},${g},${b},${i % 2 ? 0.18 : 0.32})`); sp.addColorStop(1, "rgba(255,255,255,0)");
      ctx.fillStyle = sp; ctx.fillRect(-L, -0.8, 2 * L, 1.6);
    }
    ctx.restore();
    // disco com escurecimento de borda e granulação leve
    const disc = ctx.createRadialGradient(cx - R * 0.2, cy - R * 0.2, R * 0.1, cx, cy, R);
    disc.addColorStop(0, `rgb(${Math.min(255, r + 60)},${Math.min(255, g + 60)},${Math.min(255, b + 60)})`);
    disc.addColorStop(0.7, `rgb(${r},${g},${b})`);
    disc.addColorStop(1, `rgb(${r * 0.6},${g * 0.55},${b * 0.5})`);
    ctx.beginPath(); ctx.arc(cx, cy, R, 0, Math.PI * 2); ctx.fillStyle = disc; ctx.fill();
    if (!reduce) {
      ctx.save(); ctx.beginPath(); ctx.arc(cx, cy, R, 0, Math.PI * 2); ctx.clip();
      for (let i = 0; i < 40; i++) {
        const a = i * 2.39996 + t / 9000, d = R * Math.sqrt((i + 0.5) / 40);
        ctx.fillStyle = `rgba(255,255,255,${0.04 + 0.04 * Math.sin(t / 700 + i)})`;
        ctx.beginPath(); ctx.arc(cx + Math.cos(a) * d, cy + Math.sin(a) * d, R * 0.12, 0, Math.PI * 2); ctx.fill();
      }
      ctx.restore();
    }
    state.pulse *= 0.94;
  }
  const loop = (t) => { drawStar(t); requestAnimationFrame(loop); };
  requestAnimationFrame(loop);
  new ResizeObserver(() => drawSpectrum()).observe(spec);
  update();
  return { pulse: () => { state.pulse = 1; } };
}
