// Bản đồ 3D (deck.gl) cho trang Tổng quan: nền Trái Đất của NASA (đêm / ngày), cung bay 3D,
// sân bay Việt Nam nổi bật, và hoạt ảnh dịch lan theo ngày (kết quả mô phỏng SEIR của máy chủ).
// Mọi tài nguyên nằm trong /static/vendor nên chạy được khi không có mạng.
/* global deck */
import { cssVar, fmt, fmtInt, html, raw } from './util.js';

let loading = null;
let current = null;

function loadDeck() {
  if (window.deck) return Promise.resolve();
  if (!loading) {
    loading = new Promise((res, rej) => {
      const s = document.createElement('script');
      s.src = '/static/vendor/deckgl-9.1.14.min.js';
      s.onload = res;
      s.onerror = () => { loading = null; rej(new Error('Không tải được thư viện deck.gl')); };
      document.head.appendChild(s);
    });
  }
  return loading;
}

const rgb = (hex, a = 255) => {
  let h = String(hex || '#888').replace('#', '').trim();
  if (h.length === 3) h = h.split('').map((c) => c + c).join('');
  const n = parseInt(h, 16);
  return [(n >> 16) & 255, (n >> 8) & 255, n & 255, a];
};

/** Các điểm trên cung tròn lớn giữa hai sân bay (kinh độ được "mở" để không nhảy qua 180°). */
function greatCircle(a, b, k = 28) {
  const R = Math.PI / 180;
  const [l1, p1, l2, p2] = [a.lon * R, a.lat * R, b.lon * R, b.lat * R];
  const d = 2 * Math.asin(Math.sqrt(Math.sin((p2 - p1) / 2) ** 2 + Math.cos(p1) * Math.cos(p2) * Math.sin((l2 - l1) / 2) ** 2));
  if (d < 1e-6) return [[a.lon, a.lat], [b.lon, b.lat]];
  const out = [];
  let prev = null;
  for (let i = 0; i <= k; i++) {
    const f = i / k, A = Math.sin((1 - f) * d) / Math.sin(d), B = Math.sin(f * d) / Math.sin(d);
    const x = A * Math.cos(p1) * Math.cos(l1) + B * Math.cos(p2) * Math.cos(l2);
    const y = A * Math.cos(p1) * Math.sin(l1) + B * Math.cos(p2) * Math.sin(l2);
    const z = A * Math.sin(p1) + B * Math.sin(p2);
    let lon = Math.atan2(y, x) / R;
    const lat = Math.atan2(z, Math.sqrt(x * x + y * y)) / R;
    if (prev !== null) { while (lon - prev > 180) lon -= 360; while (lon - prev < -180) lon += 360; }
    prev = lon;
    out.push([lon, lat]);
  }
  return out;
}

const VIEWS = {
  world: { label: 'Toàn cầu', longitude: 30, latitude: 28, zoom: 1.15, pitch: 30, bearing: 0 },
  sea: { label: 'Đông Nam Á', longitude: 110, latitude: 14, zoom: 3.2, pitch: 40, bearing: -8 },
  vn: { label: 'Việt Nam', longitude: 107, latitude: 15.8, zoom: 4.7, pitch: 45, bearing: -12 },
};
const isVN = (n) => /viet ?nam/i.test(n.country || '');

/**
 * Gắn bản đồ 3D vào phần tử el.
 * geo: {nodes:[{code,lat,lon,deg,comm,city,country}], edges:[i,j,w,...]}
 * opts: {scope, seeds, days, epidemic(seeds, days) -> Promise}
 */
export async function mount(el, geo, opts = {}) {
  unmount();
  await loadDeck();
  if (!el.isConnected) return null;
  const N = geo.nodes, E = geo.edges, small = N.length < 200;
  const scope = opts.scope || 'world';

  // ---------- dữ liệu tĩnh
  const commRGB = (c) => rgb(cssVar(c >= 0 && c < 8 ? `--c${c}` : '--cx'), 235);
  const nodes = N.map((n) => ({ ...n, vn: isVN(n), c: commRGB(n.comm),
    r: small ? 5 + Math.sqrt(n.deg) * 1.6 : 1.6 + Math.sqrt(n.deg) * 0.55 }));
  const segs = [];
  for (let k = 0; k < E.length; k += 3) segs.push({ a: nodes[E[k]], b: nodes[E[k + 1]], w: E[k + 2] });
  segs.sort((x, y) => y.w - x.w);
  const maxW = segs[0]?.w || 1;
  const arcs = (small ? segs : segs.slice(0, 2600).concat(segs.slice(2600).filter((s) => s.a.vn || s.b.vn)))
    .map((s) => ({ s: [s.a.lon, s.a.lat], t: [s.b.lon, s.b.lat], w: s.w / maxW, vn: s.a.vn || s.b.vn }));
  const byDeg = [...nodes].sort((a, b) => b.deg - a.deg);
  const glow = byDeg.slice(0, small ? 6 : 30);
  const labels = small ? nodes : byDeg.slice(0, 12).concat(nodes.filter((n) => n.vn && !byDeg.slice(0, 12).includes(n)));

  // ---------- giao diện
  el.innerHTML = html`<div class="g3-map"></div>
    <div class="g3-ctl g3-tl">${raw(Object.entries(VIEWS).map(([k, v]) => html`<button type="button" data-view="${k}">${v.label}</button>`).join(''))}</div>
    <div class="g3-ctl g3-tr"><button type="button" data-bg="night" aria-pressed="true">Đêm</button><button type="button" data-bg="day">Ngày</button></div>
    <div class="g3-ctl g3-bl"><button type="button" class="g3-play" title="Phát dịch lan theo ngày">▶</button>
      <span class="g3-clock">Dịch lan từ <b>${(opts.seeds || []).join(' + ')}</b> · bấm ▶</span></div>
    <div class="g3-legend">
      <span><i style="background:#FF4D5E"></i>Sân bay / tuyến Việt Nam</span>
      <span><i style="background:#39C6FF"></i>Tuyến khác (cung = hướng bay)</span>
      <span><i style="background:#FFB300"></i>Sân bay đã có ổ dịch</span>
      <small>Nền: NASA Earth Observatory (Black Marble / Blue Marble)</small>
    </div>`;
  const host = el.querySelector('.g3-map');

  // ---------- trạng thái
  let bg = 'night', t = 0, playing = false, last = 0, epi = null, raf = 0;
  const T = opts.days || 40;
  const speed = (T * 1000) / 22000;    // toàn bộ T ngày phát trong khoảng 22 giây

  function buildEpidemic(res) {
    const day = new Map(res.nodes.filter((r) => r.p >= 0.3).map((r) => [r.code, r.day]));
    const idx = new Map(nodes.map((n, i) => [n.code, i]));
    const nb = new Map();
    for (const s of segs) {
      if (!nb.has(s.a.code)) nb.set(s.a.code, []);
      if (!nb.has(s.b.code)) nb.set(s.b.code, []);
      nb.get(s.a.code).push([s.b.code, s.w]); nb.get(s.b.code).push([s.a.code, s.w]);
    }
    const trips = [], inf = [];
    for (const [code, d] of day) {
      const n = nodes[idx.get(code)];
      if (!n) continue;
      inf.push({ ...n, day: d });
      if (d <= 0) continue;
      let best = null;
      for (const [u, w] of nb.get(code) || []) {
        const du = day.get(u);
        if (du !== undefined && du < d && (!best || w > best[1])) best = [u, w, du];
      }
      if (!best) continue;
      const path = greatCircle(nodes[idx.get(best[0])], n);
      const t0 = best[2] * 1000, t1 = d * 1000;
      trips.push({ path, ts: path.map((_, i) => t0 + ((t1 - t0) * i) / (path.length - 1)), vn: n.vn });
    }
    return { trips, inf };
  }

  function layers() {
    const L = [
      new deck.BitmapLayer({ id: 'earth', image: `/static/vendor/earth-${bg === 'night' ? 'night' : 'blue-marble'}.jpg`,
        bounds: [-180, -90, 180, 90], _imageCoordinateSystem: deck.COORDINATE_SYSTEM.LNGLAT,
        opacity: bg === 'night' ? 1 : 0.85 }),
      new deck.ArcLayer({ id: 'arcs', data: arcs, greatCircle: true, getHeight: small ? 0.5 : 0.3,
        getSourcePosition: (d) => d.s, getTargetPosition: (d) => d.t,
        getSourceColor: (d) => (d.vn ? [255, 77, 94, 210] : [57, 198, 255, epi ? 30 : 70]),
        getTargetColor: (d) => (d.vn ? [255, 200, 90, 210] : [140, 240, 255, epi ? 30 : 70]),
        getWidth: (d) => 0.5 + 3 * Math.sqrt(d.w), widthUnits: 'pixels',
        updateTriggers: { getSourceColor: [!!epi], getTargetColor: [!!epi] } }),
      new deck.ScatterplotLayer({ id: 'glow', data: glow, getPosition: (d) => [d.lon, d.lat],
        getRadius: (d) => d.r * 3.2, radiusUnits: 'pixels', getFillColor: [57, 198, 255, 45] }),
      new deck.ScatterplotLayer({ id: 'nodes', data: nodes, pickable: true, autoHighlight: true,
        getPosition: (d) => [d.lon, d.lat], getRadius: (d) => d.r, radiusUnits: 'pixels',
        getFillColor: (d) => (d.vn ? [255, 77, 94, 255] : d.c), stroked: true, lineWidthMinPixels: 1,
        getLineColor: (d) => (d.vn ? [255, 255, 255, 230] : [255, 255, 255, 90]) }),
    ];
    if (epi) {
      const now = t / 1000;
      L.push(new deck.TripsLayer({ id: 'spread', data: epi.trips, getPath: (d) => d.path, getTimestamps: (d) => d.ts,
        getColor: (d) => (d.vn ? [255, 77, 94] : [255, 179, 0]), widthMinPixels: 3, capRounded: true, jointRounded: true,
        trailLength: 3500, fadeTrail: true, currentTime: t }));
      L.push(new deck.ScatterplotLayer({ id: 'infected', data: epi.inf.filter((d) => d.day <= now),
        getPosition: (d) => [d.lon, d.lat], radiusUnits: 'pixels',
        getRadius: (d) => d.r + 3 + Math.max(0, 6 - (now - d.day) * 1.5),
        getFillColor: (d) => (d.vn ? [255, 77, 94, 235] : [255, 179, 0, 210]), stroked: true, lineWidthMinPixels: 1,
        getLineColor: [255, 255, 255, 200], updateTriggers: { getRadius: [Math.floor(now * 4)] } }));
    }
    L.push(new deck.TextLayer({ id: 'labels', data: labels, characterSet: 'auto', getPosition: (d) => [d.lon, d.lat],
      getText: (d) => d.code, getSize: small ? 15 : 13, getColor: (d) => (d.vn ? [255, 214, 120, 255] : [235, 244, 255, 235]),
      getPixelOffset: [0, -14], fontWeight: 700, fontFamily: 'Be Vietnam Pro, Arial, sans-serif',
      outlineWidth: 3, outlineColor: [5, 11, 22, 230], fontSettings: { sdf: true } }));
    return L;
  }

  const start = VIEWS[scope.startsWith('vn') ? (scope === 'vn' ? 'vn' : 'sea') : 'world'];
  const instance = new deck.DeckGL({
    container: host, initialViewState: { ...start }, controller: true,
    views: new deck.MapView({ repeat: false }),
    layers: layers(),
    getTooltip: ({ object }) => object && object.code && {
      html: `<b>${object.code}</b> · ${object.city || ''}${object.country ? ', ' + object.country : ''}<br>${fmtInt(object.deg)} điểm bay thẳng`,
      style: { background: '#0A1628', color: '#E6F1FF', border: '1px solid #39C6FF', fontSize: '12px', borderRadius: '6px' },
    },
  });
  const redraw = () => instance.setProps({ layers: layers() });

  // ---------- điều khiển
  el.querySelectorAll('[data-view]').forEach((b) => b.addEventListener('click', () => {
    instance.setProps({ initialViewState: { ...VIEWS[b.dataset.view], transitionDuration: 1200,
      transitionInterpolator: new deck.FlyToInterpolator() } });
  }));
  el.querySelectorAll('[data-bg]').forEach((b) => b.addEventListener('click', () => {
    bg = b.dataset.bg;
    el.querySelectorAll('[data-bg]').forEach((x) => x.setAttribute('aria-pressed', String(x === b)));
    redraw();
  }));
  const playBtn = el.querySelector('.g3-play'), clock = el.querySelector('.g3-clock');
  const tick = (now) => {
    if (!el.isConnected) { unmount(); return; }
    const dt = last ? now - last : 0; last = now;
    if (playing) {
      t += dt * speed;
      if (t > (T + 3) * 1000) { t = (T + 3) * 1000; playing = false; playBtn.textContent = '↺'; }
      const d = t / 1000, n = epi.inf.filter((x) => x.day <= d).length;
      const nvn = epi.inf.filter((x) => x.vn && x.day <= d).length;
      clock.innerHTML = html`Ngày <b>${fmt(Math.min(d, T), 0)}</b>/${T} · <b>${fmtInt(n)}</b> sân bay có ổ dịch${nvn ? raw(html` · Việt Nam: <b>${nvn}</b>`) : ''}`;
      redraw();
    }
    raf = requestAnimationFrame(tick);
  };
  playBtn.addEventListener('click', async () => {
    if (!epi) {
      playBtn.disabled = true; clock.textContent = 'Đang mô phỏng SEIR trên máy chủ…';
      try { epi = buildEpidemic(await opts.epidemic(opts.seeds, T)); }
      catch (e) { clock.textContent = 'Không chạy được mô phỏng: ' + e.message; playBtn.disabled = false; return; }
      playBtn.disabled = false;
    }
    if (playBtn.textContent === '↺') t = 0;
    playing = !playing || playBtn.textContent === '↺';
    playBtn.textContent = playing ? '⏸' : '▶';
    last = 0;
  });
  raf = requestAnimationFrame(tick);
  current = { instance, stop: () => cancelAnimationFrame(raf) };
  return current;
}

export function unmount() {
  if (!current) return;
  current.stop();
  try { current.instance.finalize(); } catch { /* bỏ qua */ }
  current = null;
}
