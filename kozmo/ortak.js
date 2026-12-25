// Ortak sahne kiti: Kozmo, uzay, altyazı, kapı geçişi, zaman çizelgesi
import * as D from './engine/deco.js'; import * as T from './engine/type.js';
export { D, T }; export const { C, TAU, lerp, seg, ss, eo, ei, eio, back, clamp, mix, rgba } = D; export const W = 1080, H = 1920;
export const line = (g, p, w = 2.4, o = {}) => D.gline(g, p, { w, bb: [0, 0, W, H], ...o });
// ---- KOZMO: gezegen kafalı anlatıcı
export function yildizlar(g, n, x0, y0, w, h, t, sd = 1) { for (let i = 0; i < n; i++) { const a = D.hash(i * 1.7 + sd), b = D.hash(i * 3.3 + sd * 2), q = D.hash(i * 5.1 + sd * 3); const al = .35 + .65 * Math.sin(t * (1 + q * 2) + i) ** 2; if (q > .86) D.sparkle(g, x0 + a * w, y0 + b * h, 8 + q * 14, { alpha: al }); else { g.beginPath(); g.arc(x0 + a * w, y0 + b * h, 1 + q * 2.4, 0, TAU); g.fillStyle = `rgba(255,240,205,${al})`; g.fill(); } } }
export function el(g, x, y, yon, isaret, s = 1) { g.save(); g.translate(x, y); g.scale(yon * s, s); D.glow(g, 0, 0, 90, '#7fb6ff', .3);
  if (isaret) D.airbrush(g, [[14, -22], [104, -30], [112, -20], [106, -9], [16, -2]], { base: '#f2e8d5', dark: '#a08f6b', rim: 2 });
  D.airbrush(g, isaret ? [[-34, -26], [8, -34], [36, -22], [42, 6], [30, 32], [-10, 36], [-36, 24]] : [[-30, 30], [-40, -6], [-26, -14], [-30, -58], [-16, -62], [-8, -20], [0, -70], [15, -70], [15, -20], [28, -58], [42, -52], [34, -8], [54, -24], [62, -12], [34, 30], [2, 40]], { base: '#f2e8d5', dark: '#a08f6b', rim: 2 });
  D.airbrush(g, isaret ? [[-58, -32], [-34, -32], [-34, 32], [-58, 32]] : [[-32, 32], [34, 32], [38, 56], [-36, 56]], { base: C.gold1, light: C.goldHi, dark: C.gold0 }); g.restore(); }
export function kozmo(g, x, y, s, { t = 0, agiz = 0, bak = 0, goz = 0, el: poz = 'ac', yon = 1 } = {}) {
  g.save(); g.translate(x, y); g.scale(s, s); g.rotate(.05 * Math.sin(t * 1.3)); D.glow(g, 0, 60, 480, '#5f7dff', .34);
  // pelerin -> kuyruklu yıldız
  const L = [], R = []; for (let i = 0; i <= 26; i++) { const k = i / 26, yy = 105 + k * 560, sw = Math.sin(t * 2.4 - k * 4.2) * 78 * k * k, w = (k < .22 ? lerp(48, 205, ss(k / .22)) : lerp(205, 0, Math.pow((k - .22) / .78, .85))); L.push([sw - w, yy]); R.unshift([sw + w, yy]); }
  const P = L.concat(R); D.airbrush(g, P, { base: '#26348a', dark: '#0b0f33', light: '#7a8cf0', dir: -2.6 }); g.save(); g.clip(D.toPath(P, true)); yildizlar(g, 34, -230, 110, 460, 540, t, 4);
  D.airbrush(g, [[-20, 110], [20, 110], [70 + Math.sin(t * 2) * 10, 420], [Math.sin(t * 2.4 - 3) * 40, 560], [-70, 420]], { base: C.emerald, light: '#6fd0ac', dark: '#07251d' }); for (let i = -3; i <= 3; i++) line(g, [[i * 12, 130], [i * 46 + Math.sin(t * 2.4 - 2) * 20, 420]], 1.4); g.restore(); D.gline(g, P, { w: 4, closed: true, bb: [-230, 100, 230, 660], glow: .4 });
  for (const k of [-1, 1]) D.airbrush(g, [[0, 118], [k * 96, 88], [k * 128, 140], [k * 54, 196]], { base: '#19226a', light: '#8fa0ff', rim: 3 });
  D.airbrush(g, D.starPts(0, 152, 38, .42, t * .6, 4), { base: C.gold1, light: C.goldHi });
  // halka: arka yarı, kafa, ön yarı
  const RY = -62, halka = (a0, a1) => { g.save(); g.translate(0, RY); g.rotate(-.2); for (const [rx, ry, w] of [[238, 54, 22], [204, 44, 9], [262, 61, 5]]) { const q = D.arcPts(0, 0, rx, a0, a1, 50, ry); D.gline(g, q, { w, bb: [-262, -60, 262, 60], sheen: .25 + .5 * (.5 + .5 * Math.sin(t * 1.1)), glow: .35 }); } g.restore(); };
  halka(Math.PI, TAU);
  const G = g.createRadialGradient(-50, -60, 10, 0, 0, 150); G.addColorStop(0, '#8ea2ff'); G.addColorStop(.35, '#3b47b8'); G.addColorStop(.75, '#1a1f66'); G.addColorStop(1, '#0a0c2e'); g.beginPath(); g.arc(0, 0, 142, 0, TAU); g.fillStyle = G; g.fill();
  g.save(); g.beginPath(); g.arc(0, 0, 142, 0, TAU); g.clip(); g.save(); g.rotate(t * .12); D.glow(g, 70, 30, 130, '#c05cff', .5); D.glow(g, -60, 70, 120, '#3fd0c0', .42); yildizlar(g, 46, -150, -150, 300, 300, t, 9); g.restore(); g.beginPath(); g.ellipse(-62, -92, 46, 17, -.7, 0, TAU); g.fillStyle = 'rgba(255,255,255,.5)'; g.fill(); g.restore();
  D.gline(g, D.arcPts(0, 0, 142, 0, TAU, 80), { w: 5, bb: [-142, -142, 142, 142], glow: .5 });
  const kr = (t % 3.1) < .13 ? .08 : 1; for (const k of [-1, 1]) { const ex = k * 50 + bak * 14, ey = 24 + goz * 10; D.glow(g, ex, ey, 74, '#ffe6a3', .55); g.save(); g.translate(ex, ey); g.scale(1, kr); g.beginPath(); g.ellipse(0, 0, 27, 37, k * .08, 0, TAU); g.fillStyle = '#fff6da'; g.fill(); g.lineWidth = 4; g.strokeStyle = C.gold1; g.stroke(); g.beginPath(); g.ellipse(bak * 9, goz * 10, 14, 20, 0, 0, TAU); g.fillStyle = '#12174d'; g.fill(); D.sparkle(g, bak * 9 - 4, goz * 10 - 8, 13, { glow: 0 }); g.restore(); }
  const m = clamp(agiz); if (m > .12) { g.beginPath(); g.ellipse(bak * 10, 94, 20 + 8 * m, 5 + 17 * m, 0, 0, TAU); g.fillStyle = '#ffe6a3'; g.fill(); g.beginPath(); g.ellipse(bak * 10, 95, 13 + 7 * m, 2 + 12 * m, 0, 0, TAU); g.fillStyle = '#3a1050'; g.fill(); } else { g.beginPath(); g.moveTo(-24 + bak * 10, 86); g.quadraticCurveTo(bak * 10, 108, 24 + bak * 10, 86); g.lineWidth = 7; g.lineCap = 'round'; g.strokeStyle = '#ffe6a3'; g.stroke(); }
  halka(.0, Math.PI);
  const ma = t * 1.5, mx = Math.cos(ma) * 290, my = RY + Math.sin(ma) * 26 - Math.cos(ma) * 58; if (Math.sin(ma) > -.1 || Math.abs(mx) > 150) { g.beginPath(); g.arc(mx, my, 21, 0, TAU); const mg = g.createRadialGradient(mx - 7, my - 7, 1, mx, my, 22); mg.addColorStop(0, '#fff'); mg.addColorStop(1, '#4fb99b'); g.fillStyle = mg; g.fill(); }
  D.sparkle(g, 0, -205 + 8 * Math.sin(t * 3), 44 + 6 * Math.sin(t * 5), { rot: t * .5 });
  if (poz === 'isaret') { el(g, yon * 265, 170 + 12 * Math.sin(t * 5), yon, true, 1.15); el(g, -yon * 235, 260 + 10 * Math.sin(t * 2), -yon, false, 1); } else if (poz === 'ac') { el(g, 268, 160 + 14 * Math.sin(t * 2.6), 1, false, 1.1); el(g, -268, 160 + 14 * Math.sin(t * 2.6 + 1), -1, false, 1.1); }
  g.restore();
}
export function uzay(g, t) { const G = g.createLinearGradient(0, 0, 0, H); G.addColorStop(0, '#0a0d33'); G.addColorStop(.55, '#1b1650'); G.addColorStop(1, '#0b2a33'); g.fillStyle = G; g.fillRect(0, 0, W, H); D.sunburst(g, 540, 760, { rays: 48, r1: 2400, mode: 'wedges', colorA: 'rgba(140,160,255,.07)', rot: t * .03 }); D.glow(g, 200, 1500, 700, '#a24bff', .28); D.glow(g, 920, 300, 640, '#2fd0b8', .22); yildizlar(g, 130, 0, 0, W, H, t, 2);
  for (let i = 0; i < 4; i++) D.gline(g, D.arcPts(540, 760, 560 + i * 130, 0, TAU, 110, 300 + i * 105), { w: i ? 1.4 : 3, alpha: .7, bb: [0, 0, W, H], sheen: .2 + .5 * ((t * .2 + i * .2) % 1) }); }

export async function kur(dir, PAY = {}, kuyruk = 1.2, jen = false) {
  let JD = 0, JZ, JM; if (jen) { JD = (await (await fetch('jen/sure.json')).json()).kisa; JZ = await (await fetch('jen/zaman.json')).json(); JM = (await import('./jenerik.js')).jenerik; PAY = { ...PAY, k: JD + .2 }; }
  const Z = await (await fetch(dir + 'zaman.json')).json(), M = await (await fetch(dir + 'metin.json')).json(), K = M.map(x => x[0]), BAS = {}, SON = {}; let q = .3;
  for (const k of K) { BAS[k] = q; q += Z[k].sure + (PAY[k] ?? .15); SON[k] = q; } const son = K.at(-1), DUR = q + kuyruk; SON[son] = DUR;
  const ne = (k, s, n = 0) => { const r = Z[k].soz.filter(w => w[2].toLocaleLowerCase('tr').startsWith(s))[n]; if (!r) throw Error('kelime yok: ' + k + ' ' + s); return BAS[k] + r[0]; };
  const env = (k, t) => Z[k].zarf[Math.floor((t - BAS[k]) * 24)] || 0;
  const parca = K.flatMap(k => { const o = []; let c = []; for (const w of Z[k].soz.map(w => [w[0] + BAS[k], w[1] + BAS[k], w[2]])) { if (c.length && (c.map(x => x[2]).join(' ') + ' ' + w[2]).length > 27) { o.push(c); c = []; } c.push(w); if (/[.!?;]$/.test(w[2]) || /[:,]$/.test(w[2]) && c.map(x => x[2]).join(' ').length > 6) { o.push(c); c = []; } } if (c.length) o.push(c); return o; });
  const off = new OffscreenCanvas(W, H), og = off.getContext('2d');
  const JB = JD ? SON.k - JD : 1e9, film = S0 => { const SAHNE = !JD ? S0 : { ...S0, k: (g, t, u) => { if (t < JB + .22) S0.k(g, Math.min(t, JB), Math.min(u, JB)); if (t < JB) return; const q = t - JB; g.save(); if (q < .22) { const r = 1200 * eo(q / .22); g.beginPath(); g.arc(540, 690, r, 0, TAU); g.clip(); } JM(g, q, { kisa: true, sure: JD, agiz: JZ.b.zarf[Math.floor((q - .98) * 24)] || 0 }); g.restore(); } }; return (g, t) => { const say = K.find(k => t < SON[k]) ?? son, i = K.indexOf(say), b0 = j => j ? SON[K[j - 1]] : 0; g.save(); SAHNE[say](g, t, t - b0(i)); g.restore();
    if (i) { const u = (t - b0(i)) / .5; if (u < 1) { const e = eio(u); og.setTransform(1, 0, 0, 1, 0, 0); og.globalAlpha = 1; SAHNE[K[i - 1]](og, b0(i) - .01, b0(i) - .01 - b0(i - 1)); for (const k of [0, 1]) { const w = 540 * (1 - e); g.drawImage(off, k * 540, 0, 540, H, k ? W - w : 0, 0, w, H); line(g, [[k ? W - w : w, 0], [k ? W - w : w, H]], 7, { glow: 1 }); } } }
    D.vignette(g, W, H, .42);
    if (globalThis.UZUN) return;
    parca.forEach((c, j) => { const a = c[0][0] - .05, b = Math.min(j + 1 < parca.length ? parca[j + 1][0][0] - .05 : DUR, c.at(-1)[1] + .7, a < JB ? JB : 1e9); if (t < a || t >= b) return; const s = c.map(x => x[2]).join(' '); T.subtitleCard(g, s, { p: clamp(.62 + (t - a) / .18), cx: 540, cy: 1655, size: 60, maxW: 1010 });
      if (t > a + .08) { const F = T.FONTS.sans, tw = T.measure(g, s, 60, F, 1, 600); let pre = ''; for (const w of c) { if (t >= w[0] && t < w[1] + .05) { g.save(); g.font = `600 60px ${F}`; g.letterSpacing = '1px'; g.textAlign = 'left'; g.textBaseline = 'middle'; g.fillStyle = '#ffc545'; g.fillText(w[2], 540 - tw / 2 + (pre ? T.measure(g, pre, 60, F, 1, 600) : 0), 1655 + 60 * .08); g.restore(); break; } pre += w[2] + ' '; } } }); }; };
  return { K, BAS, SON, DUR, ne, env, film, parca };
}
