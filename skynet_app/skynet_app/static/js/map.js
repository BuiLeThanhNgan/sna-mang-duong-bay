// Bản đồ Leaflet: nền quốc gia (Natural Earth), sân bay, tuyến bay vòng lớn.
/* global L, topojson */
import { commColor, cssVar, fmtInt, html, mix, raw } from './util.js';

const state = {
  map: null, renderer: null,
  nodes: [],            // {code, lat, lon, deg, comm, btw, city, country, marker}
  byCode: new Map(),
  edges: [],            // [i, j, flights]
  colorMode: 'community',
  focus: null,          // Set<code> | null
  removed: null, cutoff: null,
  heat: null,           // Map<code, 0..1> | null – tô màu theo xác suất (trang Dịch bệnh)
  layers: {},
  onClick: () => {},
};

// ------------------------------------------------------------------ hình học
const R = Math.PI / 180;
/** Các điểm trên cung vòng lớn a->b, tách thành nhiều đoạn khi vượt kinh tuyến 180°. */
function greatCircle(a, b, n = 24) {
  const [la1, lo1, la2, lo2] = [a.lat * R, a.lon * R, b.lat * R, b.lon * R];
  const d = 2 * Math.asin(Math.sqrt(Math.sin((la2 - la1) / 2) ** 2 + Math.cos(la1) * Math.cos(la2) * Math.sin((lo2 - lo1) / 2) ** 2));
  if (d < 1e-6) return [[[a.lat, a.lon], [b.lat, b.lon]]];
  const steps = Math.max(2, Math.ceil(n * d / Math.PI) + 2);
  const pts = [];
  for (let i = 0; i <= steps; i++) {
    const f = i / steps;
    const A = Math.sin((1 - f) * d) / Math.sin(d), B = Math.sin(f * d) / Math.sin(d);
    const x = A * Math.cos(la1) * Math.cos(lo1) + B * Math.cos(la2) * Math.cos(lo2);
    const y = A * Math.cos(la1) * Math.sin(lo1) + B * Math.cos(la2) * Math.sin(lo2);
    const z = A * Math.sin(la1) + B * Math.sin(la2);
    pts.push([Math.atan2(z, Math.hypot(x, y)) / R, Math.atan2(y, x) / R]);
  }
  const segs = [[pts[0]]];
  for (let i = 1; i < pts.length; i++) {
    const p = pts[i - 1], q = pts[i];
    if (Math.abs(q[1] - p[1]) > 180) {
      // nội suy vĩ độ tại kinh tuyến ±180 để đường không bị cắt cụt
      const sgn = p[1] > 0 ? 1 : -1;
      const q2 = q[1] + sgn * 360;
      const t = (sgn * 180 - p[1]) / (q2 - p[1]);
      const latX = p[0] + t * (q[0] - p[0]);
      segs[segs.length - 1].push([latX, sgn * 180]);
      segs.push([[latX, -sgn * 180]]);
    }
    segs[segs.length - 1].push(q);
  }
  return segs;
}

// ------------------------------------------------------------------ màu & kích thước
// Mạng nhỏ (nội địa) vẽ điểm to hơn để dễ nhìn
let small = false;
const radius = (deg) => (small ? 4 + Math.sqrt(deg) * 1.7 : 1.6 + Math.sqrt(deg) * 0.62);
let btwMax = 1;
function nodeColor(n) {
  if (state.colorMode === 'betweenness') {
    const t = Math.min(1, Math.log10(1 + n.btw * 1e5) / Math.log10(1 + btwMax * 1e5));
    return t < 0.5 ? mix(cssVar('--cx'), cssVar('--c3'), t * 2)
      : mix(cssVar('--c3'), cssVar('--route'), (t - 0.5) * 2);
  }
  return commColor(n.comm);
}

function styleNode(n) {
  const removed = state.removed?.has(n.code);
  const cut = state.cutoff?.has(n.code);
  const dim = state.focus && !state.focus.has(n.code);
  if (removed) {
    return { radius: radius(n.deg) * 0.8, color: cssVar('--warn'), weight: 1.6, fillOpacity: 0, opacity: 0.9 };
  }
  if (state.heat) {
    const v = state.heat.get(n.code) || 0;
    if (v <= 0) return { radius: radius(n.deg) * 0.8, fillColor: cssVar('--ink3'), fillOpacity: 0.12, color: cssVar('--panel'), weight: 0, opacity: 0 };
    return { radius: radius(n.deg) * (0.9 + v * 0.9) + 1, fillColor: mix(cssVar('--amber'), cssVar('--warn'), v), fillOpacity: 0.35 + 0.6 * v,
      color: cssVar('--panel'), weight: 0.6, opacity: 0.9 };
  }
  if (cut) return { radius: radius(n.deg), color: cssVar('--ink3'), weight: 1, fillColor: cssVar('--panel'), fillOpacity: 0.9, opacity: 0.9 };
  return {
    radius: radius(n.deg),
    fillColor: nodeColor(n), fillOpacity: dim ? 0.12 : 0.88,
    color: cssVar('--panel'), weight: dim ? 0 : 0.7, opacity: dim ? 0.2 : 0.9,
  };
}

export function restyle() {
  for (const n of state.nodes) n.marker.setStyle(styleNode(n));
  drawBaseEdges();
  renderLegend();
}

// ------------------------------------------------------------------ khởi tạo
export async function initMap(geo, onClick) {
  state.onClick = onClick;
  const map = L.map('map', {
    preferCanvas: true, worldCopyJump: false, minZoom: 2, maxZoom: 9, zoomSnap: 0.25,
    maxBounds: [[-80, -230], [88, 230]], maxBoundsViscosity: 0.8, attributionControl: true,
  }).setView([30, 10], 2.25);
  map.attributionControl.setPrefix(false);
  map.attributionControl.addAttribution(state.attrib = 'Dữ liệu chuyến bay: OpenSky Network · Sân bay: OurAirports · Bản đồ: Natural Earth');
  state.map = map;
  state.renderer = L.canvas({ padding: 0.3 });

  map.createPane('land').style.zIndex = 200;
  map.createPane('edges').style.zIndex = 350;
  map.createPane('nodes').style.zIndex = 450;
  map.createPane('top').style.zIndex = 500;
  state.rEdges = L.canvas({ pane: 'edges', padding: 0.3 });
  state.rNodes = L.canvas({ pane: 'nodes', padding: 0.3 });
  state.rTop = L.canvas({ pane: 'top', padding: 0.3 });

  // nền quốc gia
  const topo = await fetch('/static/vendor/countries-50m.json').then((r) => r.json());
  const land = topojson.feature(topo, topo.objects.countries);
  state.land = land;
  state.layers.land = L.geoJSON(land, {
    pane: 'land', interactive: false,
    style: () => ({ fillColor: cssVar('--land'), fillOpacity: 1, color: cssVar('--border'), weight: 0.6 }),
  }).addTo(map);
  // lưới kinh vĩ tuyến
  const grat = [];
  for (let lon = -180; lon <= 180; lon += 30) grat.push([[-85, lon], [85, lon]]);
  for (let lat = -60; lat <= 80; lat += 20) grat.push([[lat, -180], [lat, 180]]);
  state.layers.grat = L.polyline(grat, { pane: 'land', interactive: false, color: cssVar('--border'), weight: 0.5, opacity: 0.45, dashArray: '2 4' }).addTo(map);

  state.layers.base = L.layerGroup().addTo(map);
  state.layers.nodes = L.layerGroup().addTo(map);
  state.layers.overlay = L.layerGroup().addTo(map);
  state.layers.labels = L.layerGroup().addTo(map);
  setData(geo);
  return map;
}

/** Nạp (hoặc thay) dữ liệu sân bay + tuyến khi đổi bộ dữ liệu. */
export function setSource(scope) {
  const t = String(scope || '').startsWith('vn') ? 'Dữ liệu chuyến bay: ACV (acv.vn) · Toạ độ sân bay: OurAirports · Bản đồ: Natural Earth'
    : 'Dữ liệu chuyến bay: OpenSky Network · Sân bay: OurAirports · Bản đồ: Natural Earth';
  if (!state.map || t === state.attrib) return;
  state.map.attributionControl.removeAttribution(state.attrib);
  state.map.attributionControl.addAttribution(state.attrib = t);
}
export function setData(geo) {
  state.layers.nodes.clearLayers();
  state.layers.overlay.clearLayers();
  state.layers.labels.clearLayers();
  state.byCode = new Map();
  state.focus = null; state.removed = null; state.cutoff = null;
  // sân bay
  state.edges = geo.edges;
  state.nodes = geo.nodes.map(([code, lat, lon, deg, comm, btw, city, country], i) => ({ code, lat, lon, deg, comm, btw, city, country, i }));
  btwMax = Math.max(...state.nodes.map((n) => n.btw));
  small = state.nodes.length < 200;
  const order = [...state.nodes].sort((a, b) => a.deg - b.deg); // sân bay lớn vẽ sau, nằm trên
  for (const n of order) {
    n.marker = L.circleMarker([n.lat, n.lon], { renderer: state.rNodes, ...styleNode(n) })
      .bindTooltip(() => html`<b>${n.code}</b>${n.city} · ${n.country}<br>${fmtInt(n.deg)} điểm bay thẳng`,
        { className: 'tt', direction: 'top', offset: [0, -4] })
      .on('click', () => state.onClick(n.code))
      .addTo(state.layers.nodes);
    state.byCode.set(n.code, n);
  }
  drawBaseEdges();
  renderLegend();
  if (small) {
    for (const n of state.nodes) label(n.code, n.code, 'lbl code', 'right');
  }
}

// ------------------------------------------------------------------ tuyến nền
let showBase = true;
export function setBaseEdges(on) { showBase = on; drawBaseEdges(); }
export function setColorMode(m) { state.colorMode = m; restyle(); }

function drawBaseEdges() {
  const g = state.layers.base;
  if (!g) return;
  g.clearLayers();
  if (!showBase) return;
  const segs = [];
  const E = state.edges;
  const minF = state.focus || small ? 1 : 6;     // mạng toàn cầu: chỉ vẽ tuyến ≥ 6 chuyến cho đỡ rối
  for (let k = 0; k < E.length; k += 3) {
    if (E[k + 2] < minF) continue;
    const a = state.nodes[E[k]], b = state.nodes[E[k + 1]];
    if (state.focus && !(state.focus.has(a.code) && state.focus.has(b.code))) continue;
    if (state.removed && (state.removed.has(a.code) || state.removed.has(b.code))) continue;
    segs.push(...greatCircle(a, b, 12));
  }
  L.polyline(segs, { renderer: state.rEdges, interactive: false, color: cssVar('--ink2'), weight: 0.5, opacity: state.focus ? 0.22 : 0.16 }).addTo(g);
}

// ------------------------------------------------------------------ chú giải
let legendExtra = '';
function renderLegend() {
  const el = document.getElementById('legend');
  let h = '';
  if (state.heat) {
    h = '';
  } else if (state.colorMode === 'community') {
    const names = state.communityNames || {};
    h = '<span class="ttl">Cộng đồng (Louvain)</span>' + Object.entries(names).slice(0, 8)
      .map(([id, nm]) => html`<span><i style="background:${commColor(+id)}"></i>${nm}</span>`).join('')
      + html`<span><i style="background:${commColor(-1)}"></i>Khác</span>`;
  } else {
    h = html`<span class="ttl">Betweenness (thang log)</span><span>thấp<i class="grad" style="background:linear-gradient(90deg,${cssVar('--cx')},${cssVar('--c3')},${cssVar('--route')})"></i>cao</span>`;
  }
  el.innerHTML = h + legendExtra + '<span class="ttl" style="font-weight:400;color:var(--ink3)">Kích thước điểm ∝ √degree · nhấp để xem hồ sơ</span>';
}
export function setCommunityNames(map) { state.communityNames = map; renderLegend(); }
export function setLegendExtra(h) { legendExtra = h; renderLegend(); }

// ------------------------------------------------------------------ API cho các view
export const node = (code) => state.byCode.get(code);
export const nodes = () => state.nodes;
export const edgesOf = () => state.edges;

export function reset() {
  state.focus = null; state.removed = null; state.cutoff = null; state.heat = null;
  state.layers.overlay?.clearLayers();
  state.layers.labels?.clearLayers();
  legendExtra = '';
  restyle();
  if (small) for (const n of state.nodes) label(n.code, n.code, 'lbl code', 'right');
}

export function heat(values) { state.heat = values || null; restyle(); }
export function focusOn(codes) { state.focus = codes ? new Set(codes) : null; restyle(); }
export function markRemoved(removed, cutoff) {
  state.removed = removed ? new Set(removed) : null;
  state.cutoff = cutoff ? new Set(cutoff) : null;
  restyle();
}

export function label(code, text, cls = 'lbl', dir = 'right') {
  const n = node(code); if (!n) return;
  L.tooltip({ permanent: true, direction: dir, className: cls, offset: dir === 'right' ? [6, 0] : [0, -6], interactive: false })
    .setLatLng([n.lat, n.lon]).setContent(text).addTo(state.layers.labels);
}

export function line(a, b, opts = {}) {
  const A = node(a), B = node(b); if (!A || !B) return null;
  return L.polyline(greatCircle(A, B, 48), {
    renderer: state.rTop, interactive: false, color: cssVar('--route'), weight: 2, opacity: 0.9, ...opts,
  }).addTo(state.layers.overlay);
}

export function ring(code, opts = {}) {
  const n = node(code); if (!n) return null;
  return L.circleMarker([n.lat, n.lon], {
    renderer: state.rTop, interactive: false, radius: radius(n.deg) + 4, color: cssVar('--route'), weight: 2, fill: false, ...opts,
  }).addTo(state.layers.overlay);
}

export function fit(codes, maxZoom = 5) {
  const pts = codes.map(node).filter(Boolean).map((n) => [n.lat, n.lon]);
  if (!pts.length) return;
  if (pts.length === 1) { state.map.flyTo(pts[0], Math.max(state.map.getZoom(), 4), { duration: 0.6 }); return; }
  state.map.flyToBounds(L.latLngBounds(pts).pad(0.15), { maxZoom, duration: 0.6 });
}
export function world() {
  if (small && state.nodes.length) {
    state.map.flyToBounds(L.latLngBounds(state.nodes.map((n) => [n.lat, n.lon])).pad(0.12), { maxZoom: 7, duration: 0.6 });
  } else state.map.flyTo([30, 10], 2.25, { duration: 0.6 });
}
export function retheme() {
  state.layers.land?.setStyle({ fillColor: cssVar('--land'), color: cssVar('--border') });
  state.layers.grat?.setStyle({ color: cssVar('--border') });
  restyle();
}
export function invalidate() { setTimeout(() => state.map?.invalidateSize(), 50); }
export { raw };

/** Bản đồ tĩnh (SVG, phép chiếu kinh vĩ) của bộ dữ liệu hiện tại – dùng cho trang Tổng quan. */
export function svgMap({ width = 1200, maxEdges = 2500 } = {}) {
  if (!state.nodes?.length) return '';
  const N = state.nodes;
  let lo0 = Math.min(...N.map((n) => n.lon)), lo1 = Math.max(...N.map((n) => n.lon));
  let la0 = Math.min(...N.map((n) => n.lat)), la1 = Math.max(...N.map((n) => n.lat));
  const padX = Math.max(2, (lo1 - lo0) * 0.06), padY = Math.max(2, (la1 - la0) * 0.08);
  lo0 = Math.max(-180, lo0 - padX); lo1 = Math.min(180, lo1 + padX);
  la0 = Math.max(-60, la0 - padY); la1 = Math.min(84, la1 + padY);
  const cosm = Math.cos(((la0 + la1) / 2) * Math.PI / 180);
  // giữ khung ngang (cao ≤ 0,6 × rộng): mạng hẹp như Việt Nam được nới kinh độ hai bên
  const needLon = (la1 - la0) / cosm * 0.9 / 0.6;
  if (lo1 - lo0 < needLon) { const c = (lo0 + lo1) / 2; lo0 = c - needLon / 2; lo1 = c + needLon / 2; }
  const kx = width / (lo1 - lo0);
  const ky = kx / cosm * 0.9;
  const height = Math.round((la1 - la0) * ky);
  const X = (lon) => ((lon - lo0) * kx).toFixed(1), Y = (lat) => ((la1 - lat) * ky).toFixed(1);
  // nền quốc gia (bỏ bớt điểm cho nhẹ)
  const step = state.nodes.length > 200 ? 3 : 1;
  const ring = (r) => r.filter((_, i) => i % step === 0 || i === r.length - 1).map(([x, y], i) => `${i ? 'L' : 'M'}${X(x)} ${Y(y)}`).join('') + 'Z';
  let land = '';
  for (const f of state.land?.features || []) {
    const g = f.geometry; if (!g) continue;
    const polys = g.type === 'Polygon' ? [g.coordinates] : g.type === 'MultiPolygon' ? g.coordinates : [];
    for (const poly of polys) for (const r of poly) land += ring(r);
  }
  // tuyến: lấy các tuyến đông nhất
  const E = state.edges, segs = [];
  for (let k = 0; k < E.length; k += 3) segs.push([E[k], E[k + 1], E[k + 2]]);
  segs.sort((a, b) => b[2] - a[2]);
  const eh = segs.slice(0, maxEdges).map(([a, b]) => {
    const p = N[a], q = N[b];
    if (Math.abs(p.lon - q.lon) > 180) return '';
    return `M${X(p.lon)} ${Y(p.lat)}L${X(q.lon)} ${Y(q.lat)}`;
  }).join('');
  const r = (d) => (N.length < 200 ? 4 + Math.sqrt(d) * 1.6 : 0.9 + Math.sqrt(d) * 0.32).toFixed(1);
  const dots = [...N].sort((a, b) => a.deg - b.deg).map((n) =>
    `<circle cx="${X(n.lon)}" cy="${Y(n.lat)}" r="${r(n.deg)}" fill="${cssVar(n.comm >= 0 && n.comm < 8 ? `--c${n.comm}` : '--cx')}" fill-opacity=".85" stroke="${cssVar('--panel')}" stroke-width=".5"><title>${n.code} · ${n.city || ''} · ${fmtInt(n.deg)} điểm bay thẳng</title></circle>`).join('');
  const labels = (N.length < 200 ? N : [...N].sort((a, b) => b.deg - a.deg).slice(0, 12)).map((n) =>
    `<text x="${(+X(n.lon) + 5).toFixed(1)}" y="${(+Y(n.lat) - 4).toFixed(1)}" font-size="${N.length < 200 ? 14 : 11}" font-weight="700" fill="${cssVar('--ink')}" paint-order="stroke" stroke="${cssVar('--panel')}" stroke-width="3">${n.code}</text>`).join('');
  return `<svg class="ovmap" viewBox="0 0 ${width} ${height}" role="img" aria-label="Bản đồ các sân bay và tuyến bay của bộ dữ liệu">
    <rect width="${width}" height="${height}" fill="${cssVar('--sea') || cssVar('--panel')}"/>
    <path d="${land}" fill="${cssVar('--land')}" stroke="${cssVar('--border')}" stroke-width=".5"/>
    <path d="${eh}" fill="none" stroke="${cssVar('--ink2')}" stroke-width=".5" stroke-opacity="${N.length < 200 ? 0.35 : 0.14}"/>
    ${dots}${labels}</svg>`;
}

/** Dữ liệu đang hiển thị (cho bản đồ 3D ở trang Tổng quan). */
export const geoData = () => ({ nodes: state.nodes || [], edges: state.edges || [] });
