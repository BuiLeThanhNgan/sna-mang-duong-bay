// Biểu đồ SVG nhẹ, không phụ thuộc thư viện ngoài.
import { esc, fmt, fmtInt, html } from './util.js';

const W = 560, H = 260, M = { t: 14, r: 16, b: 44, l: 54 };

function ticksLinear(min, max, n = 5) {
  const span = max - min || 1;
  const step0 = span / n, mag = 10 ** Math.floor(Math.log10(step0));
  const step = [1, 2, 2.5, 5, 10].map((m) => m * mag).find((s) => s >= step0);
  const out = [];
  for (let v = Math.ceil(min / step) * step; v <= max + 1e-9; v += step) out.push(+v.toFixed(10));
  return out;
}
function ticksLog(min, max) {
  const out = [];
  for (let e = Math.floor(Math.log10(min)); e <= Math.ceil(Math.log10(max)); e++) out.push(10 ** e);
  return out;
}

/**
 * Biểu đồ đường / điểm.
 * series: [{name, color, points:[[x,y]], dots?:bool, dash?:string}]
 */
export function lineChart({ series, xLabel = '', yLabel = '', logX = false, logY = false,
  xFmt = (v) => fmt(v, 0), yFmt = (v) => fmt(v, 0), yMin, yMax, xMin, xMax, vline, hline, w = W, h = H }) {
  const all = series.flatMap((s) => s.points);
  const xs = all.map((p) => p[0]), ys = all.map((p) => p[1]);
  const x0 = xMin ?? Math.min(...xs), x1 = xMax ?? Math.max(...xs);
  const y0 = yMin ?? (logY ? Math.min(...ys) : Math.min(0, ...ys)), y1 = yMax ?? Math.max(...ys);
  const iw = w - M.l - M.r, ih = h - M.t - M.b;
  const tx = logX ? (v) => (Math.log10(v) - Math.log10(x0)) / (Math.log10(x1) - Math.log10(x0)) : (v) => (v - x0) / (x1 - x0 || 1);
  const ty = logY ? (v) => (Math.log10(v) - Math.log10(y0)) / (Math.log10(y1) - Math.log10(y0)) : (v) => (v - y0) / (y1 - y0 || 1);
  const X = (v) => M.l + tx(v) * iw, Y = (v) => M.t + ih - ty(v) * ih;
  const xt = (logX ? ticksLog(x0, x1) : ticksLinear(x0, x1)).filter((v) => v >= x0 && v <= x1);
  const yt = (logY ? ticksLog(y0, y1) : ticksLinear(y0, y1)).filter((v) => v >= y0 && v <= y1);

  let g = `<g class="grid">${yt.map((v) => `<line x1="${M.l}" x2="${w - M.r}" y1="${Y(v)}" y2="${Y(v)}"/>`).join('')}</g>`;
  g += `<g class="axis"><line x1="${M.l}" x2="${w - M.r}" y1="${M.t + ih}" y2="${M.t + ih}"/></g>`;
  g += xt.map((v) => `<text x="${X(v)}" y="${M.t + ih + 16}" text-anchor="middle">${esc(xFmt(v))}</text>`).join('');
  g += yt.map((v) => `<text x="${M.l - 8}" y="${Y(v) + 4}" text-anchor="end">${esc(yFmt(v))}</text>`).join('');
  g += `<text x="${M.l + iw / 2}" y="${h - 6}" text-anchor="middle">${esc(xLabel)}</text>`;
  g += `<text transform="translate(13 ${M.t + ih / 2}) rotate(-90)" text-anchor="middle">${esc(yLabel)}</text>`;
  if (hline != null) g += `<line x1="${M.l}" x2="${w - M.r}" y1="${Y(hline)}" y2="${Y(hline)}" stroke="var(--ink3)" stroke-dasharray="4 4"/>`;
  if (vline != null) g += `<line x1="${X(vline)}" x2="${X(vline)}" y1="${M.t}" y2="${M.t + ih}" stroke="var(--route)" stroke-width="1.5"/>`;
  for (const s of series) {
    if (s.dots) {
      g += s.points.map((p) => `<circle cx="${X(p[0])}" cy="${Y(p[1])}" r="${s.r || 3}" fill="${s.color}" fill-opacity=".8"/>`).join('');
    } else {
      const d = s.points.map((p, i) => `${i ? 'L' : 'M'}${X(p[0]).toFixed(1)},${Y(p[1]).toFixed(1)}`).join('');
      g += `<path d="${d}" fill="none" stroke="${s.color}" stroke-width="${s.width || 2.2}" ${s.dash ? `stroke-dasharray="${s.dash}"` : ''} stroke-linejoin="round"/>`;
    }
    if (s.mark) g += `<circle cx="${X(s.mark[0])}" cy="${Y(s.mark[1])}" r="5" fill="${s.color}" stroke="var(--panel)" stroke-width="2"/>`;
  }
  const legend = series.filter((s) => s.name).map((s) =>
    html`<span style="display:inline-flex;align-items:center;gap:5px;margin-right:12px;font-size:12px;color:var(--ink2)"><i style="width:14px;height:3px;border-radius:2px;background:${s.color}"></i>${s.name}</span>`).join('');
  return `<div class="chart"><svg viewBox="0 0 ${w} ${h}" role="img">${g}</svg>${legend ? `<div>${legend}</div>` : ''}</div>`;
}

/** Biểu đồ cột dọc. */
export function barChart({ labels, values, color = 'var(--c0)', xLabel = '', yLabel = '', yFmt = fmtInt, valueLabels = true, w = W, h = H }) {
  const iw = w - M.l - M.r, ih = h - M.t - M.b;
  const max = Math.max(...values);
  const yt = ticksLinear(0, max);
  const top = yt[yt.length - 1] < max ? max : yt[yt.length - 1];
  const bw = iw / values.length;
  const Y = (v) => M.t + ih - (v / top) * ih;
  let g = `<g class="grid">${yt.map((v) => `<line x1="${M.l}" x2="${w - M.r}" y1="${Y(v)}" y2="${Y(v)}"/>`).join('')}</g>`;
  g += yt.map((v) => `<text x="${M.l - 8}" y="${Y(v) + 4}" text-anchor="end">${esc(yFmt(v))}</text>`).join('');
  values.forEach((v, i) => {
    const x = M.l + i * bw + bw * 0.14, bwi = bw * 0.72;
    const c = Array.isArray(color) ? color[i] : color;
    g += `<rect x="${x}" y="${Y(v)}" width="${bwi}" height="${M.t + ih - Y(v)}" rx="2" fill="${c}"><title>${esc(labels[i])}: ${esc(yFmt(v))}</title></rect>`;
    g += `<text x="${x + bwi / 2}" y="${M.t + ih + 16}" text-anchor="middle">${esc(labels[i])}</text>`;
    if (valueLabels) g += `<text x="${x + bwi / 2}" y="${Y(v) - 5}" text-anchor="middle" class="lbl-strong">${esc(yFmt(v))}</text>`;
  });
  g += `<g class="axis"><line x1="${M.l}" x2="${w - M.r}" y1="${M.t + ih}" y2="${M.t + ih}"/></g>`;
  g += `<text x="${M.l + iw / 2}" y="${h - 6}" text-anchor="middle">${esc(xLabel)}</text>`;
  g += `<text transform="translate(13 ${M.t + ih / 2}) rotate(-90)" text-anchor="middle">${esc(yLabel)}</text>`;
  return `<div class="chart"><svg viewBox="0 0 ${w} ${h}" role="img">${g}</svg></div>`;
}

/** Thanh ngang dạng HTML (danh sách có nhãn). rows: [{label, value, color?, title?}] */
export function hbars(rows, vFmt = fmtInt) {
  const max = Math.max(...rows.map((r) => r.value), 1);
  return `<div class="hbars">${rows.map((r) => html`
    <div class="hb" title="${r.title || r.label}"><span>${r.label}</span>
      <span class="bar"><i style="width:${(r.value / max) * 100}%;--c:${r.color || 'var(--route)'}"></i></span>
      <span class="v">${vFmt(r.value)}</span></div>`).join('')}</div>`;
}

/** Cột nhóm: labels trục x, series [{name, color, values}]. */
export function groupedBars({ labels, series, yLabel = '', yFmt = fmtInt, w = W, h = H }) {
  const iw = w - M.l - M.r, ih = h - M.t - M.b;
  const max = Math.max(...series.flatMap((s) => s.values));
  const yt = ticksLinear(0, max);
  const top = Math.max(max, yt[yt.length - 1]);
  const gw = iw / labels.length, bw = (gw * 0.76) / series.length;
  const Y = (v) => M.t + ih - (v / top) * ih;
  let g = `<g class="grid">${yt.map((v) => `<line x1="${M.l}" x2="${w - M.r}" y1="${Y(v)}" y2="${Y(v)}"/>`).join('')}</g>`;
  g += yt.map((v) => `<text x="${M.l - 8}" y="${Y(v) + 4}" text-anchor="end">${esc(yFmt(v))}</text>`).join('');
  labels.forEach((lab, i) => {
    const x0 = M.l + i * gw + gw * 0.12;
    series.forEach((s, j) => {
      const v = s.values[i], x = x0 + j * bw;
      g += `<rect x="${x + 1}" y="${Y(v)}" width="${bw - 2}" height="${M.t + ih - Y(v)}" rx="2" fill="${s.color}"><title>${esc(s.name)} · ${esc(lab)}: ${esc(yFmt(v))}</title></rect>`;
      if (labels.length <= 6) g += `<text x="${x + bw / 2}" y="${Y(v) - 5}" text-anchor="middle" class="lbl-strong" style="font-size:10.5px">${esc(yFmt(v))}</text>`;
    });
    g += `<text x="${x0 + (bw * series.length) / 2}" y="${M.t + ih + 16}" text-anchor="middle">${esc(lab)}</text>`;
  });
  g += `<g class="axis"><line x1="${M.l}" x2="${w - M.r}" y1="${M.t + ih}" y2="${M.t + ih}"/></g>`;
  g += `<text transform="translate(13 ${M.t + ih / 2}) rotate(-90)" text-anchor="middle">${esc(yLabel)}</text>`;
  const legend = series.map((s) =>
    html`<span style="display:inline-flex;align-items:center;gap:5px;margin-right:12px;font-size:12px;color:var(--ink2)"><i style="width:10px;height:10px;border-radius:2px;background:${s.color}"></i>${s.name}</span>`).join('');
  return `<div class="chart"><svg viewBox="0 0 ${w} ${h}" role="img">${g}</svg><div>${legend}</div></div>`;
}
