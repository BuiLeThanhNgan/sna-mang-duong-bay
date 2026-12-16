// Tiện ích dùng chung: định dạng số kiểu Việt Nam, DOM, màu, thông báo.

const nfInt = new Intl.NumberFormat('vi-VN');
export const fmtInt = (v) => nfInt.format(Math.round(v));
export const fmt = (v, d = 2) =>
  new Intl.NumberFormat('vi-VN', { minimumFractionDigits: d, maximumFractionDigits: d }).format(v);
export const pct = (v, d = 1) => fmt(v * 100, d) + '%';
/** Số rất nhỏ (centrality) -> 4 chữ số có nghĩa. */
export const sig = (v) => {
  if (v === 0) return '0';
  if (Math.abs(v) >= 1) return fmt(v, 2);
  const d = Math.min(6, Math.max(2, 3 - Math.floor(Math.log10(Math.abs(v)))));
  return fmt(v, d);
};

export const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) =>
  ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));

/** Template literal tag: tự escape giá trị, trừ khi bọc bằng raw(). */
export function html(strings, ...vals) {
  return strings.reduce((out, s, i) => {
    let v = i < vals.length ? vals[i] : '';
    if (Array.isArray(v)) v = v.map((x) => (x && x.__raw ? x.s : esc(x))).join('');
    else if (v && v.__raw) v = v.s;
    else v = esc(v);
    return out + s + v;
  }, '');
}
export const raw = (s) => ({ __raw: true, s });

export const $ = (sel, root = document) => root.querySelector(sel);
export const $$ = (sel, root = document) => [...root.querySelectorAll(sel)];

export const cssVar = (name) => getComputedStyle(document.documentElement).getPropertyValue(name).trim();
export const commColor = (c) => cssVar(c >= 0 && c < 8 ? `--c${c}` : '--cx');

export function debounce(fn, ms = 200) {
  let t;
  return (...a) => { clearTimeout(t); t = setTimeout(() => fn(...a), ms); };
}

let toastTimer;
export function toast(text, isErr = false) {
  const t = $('#toast');
  t.textContent = text;
  t.className = 'toast' + (isErr ? ' err' : '');
  t.hidden = false;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => (t.hidden = true), 3500);
}

let pending = 0;
export function progress(on) {
  const p = $('#progress');
  pending += on ? 1 : -1;
  if (pending > 0) { p.className = 'progress on'; }
  else { pending = 0; p.className = 'progress done'; setTimeout(() => (p.className = 'progress'), 350); }
}

/** Nội suy màu tuyến tính giữa hai mã hex. */
export function mix(a, b, t) {
  const pa = a.match(/\w\w/g).map((h) => parseInt(h, 16));
  const pb = b.match(/\w\w/g).map((h) => parseInt(h, 16));
  return '#' + pa.map((x, i) => Math.round(x + (pb[i] - x) * t).toString(16).padStart(2, '0')).join('');
}
