// Điểm khởi động: nạp dữ liệu, dựng bản đồ, điều hướng theo hash (#/view/...).
import { api, getDataset, setDataset } from './api.js';
import { autocomplete } from './autocomplete.js';
import * as M from './map.js';
import { $, $$, toast } from './util.js';
import { renderAbout } from './views/about.js';
import { renderAirport } from './views/airport.js';
import { renderCommunity } from './views/community.js';
import { renderCompare } from './views/compare.js';
import { renderEpidemic } from './views/epidemic.js';
import { renderLab } from './views/lab.js';
import { renderOverview } from './views/overview.js';
import { renderRanking } from './views/ranking.js';
import { renderRecommend } from './views/recommend.js';
import { renderRoute } from './views/route.js';
import { renderSim } from './views/simulate.js';

// ---------------------------------------------------------------- giao diện sáng/tối
const THEME_KEY = 'skynet-theme';
function applyTheme(t) {
  document.documentElement.dataset.theme = t;
  try { localStorage.setItem(THEME_KEY, t); } catch { /* bỏ qua */ }
}
let theme;
try { theme = localStorage.getItem(THEME_KEY); } catch { theme = null; }
applyTheme(theme || (matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light'));

// ---------------------------------------------------------------- context cho các view
let navToken = 0;
const ctx = {
  api, toast, meta: null,
  panel: $('#panel'), board: $('#board'),
  go: (h) => { if (location.hash === h) route(); else location.hash = h; },
  stale: null,
  setWide(wide) {
    $('#layout').classList.toggle('wide', wide);
    $('#board').hidden = !wide;
    M.invalidate();
  },
};

const VIEWS = {
  overview: () => renderOverview(ctx),
  airport: (a) => renderAirport(ctx, a[0]?.toUpperCase()),
  route: (a, p) => renderRoute(ctx, (a[0] || '').toUpperCase(), (a[1] || '').toUpperCase(), p),
  rank: (a, p) => renderRanking(ctx, a[0], p),
  community: (a) => renderCommunity(ctx, a[0]),
  sim: (a, p) => renderSim(ctx, p),
  epidemic: (a, p) => renderEpidemic(ctx, p),
  recommend: (a, p) => renderRecommend(ctx, a[0], p),
  compare: () => renderCompare(ctx),
  lab: () => renderLab(ctx),
  about: () => renderAbout(ctx),
};

async function route() {
  const token = ++navToken;
  ctx.stale = () => token !== navToken;
  const [path, qs] = (location.hash.replace(/^#\/?/, '') || 'overview').split('?');
  const [view, ...args] = path.split('/').map(decodeURIComponent);
  const fn = VIEWS[view] || VIEWS.overview;
  $$('.nav a').forEach((a) => a.toggleAttribute('aria-current', a.dataset.view === (VIEWS[view] ? view : 'overview')));
  $$('.nav a[aria-current]').forEach((a) => a.setAttribute('aria-current', 'page'));
  ctx.panel.scrollTop = 0;
  try { await fn(args, new URLSearchParams(qs || '')); }
  catch (e) { console.error(e); toast('Lỗi: ' + e.message, true); }
}

// ---------------------------------------------------------------- bộ dữ liệu
const DS_KEY = 'skynet-dataset';
const legendNames = (meta) => Object.fromEntries(meta.communities.filter((c) => c.id >= 0 && c.id < 8)
  .sort((a, b) => a.id - b.id).map((c) => [c.id, c.name]));

async function loadDataset(key, first = false) {
  setDataset(key);
  const [meta, geo] = await Promise.all([api.meta(), api.geo()]);
  ctx.meta = meta;
  ctx.dataset = meta.dataset;
  if (first) await M.initMap(geo, (code) => ctx.go(`#/airport/${code}`));
  else M.setData(geo);
  M.setSource(meta.dataset?.scope);
  M.setCommunityNames(legendNames(meta));
  M.world();
  document.title = `SkyNet Explorer – ${meta.dataset.label || 'Phân tích mạng đường bay'}`;
  try { localStorage.setItem(DS_KEY, key); } catch { /* bỏ qua */ }
  $('#dsSelect').value = key;
}

async function switchDataset(key) {
  if (key === getDataset()) return;
  try {
    await loadDataset(key);
    toast(`Đã chuyển sang: ${ctx.meta.dataset.label}`);
    // trang gắn với một sân bay cụ thể có thể không tồn tại ở mạng mới -> về Tổng quan
    const view = (location.hash.replace(/^#\/?/, '') || 'overview').split(/[/?]/)[0];
    if (['airport', 'route', 'community'].includes(view)) ctx.go('#/overview'); else route();
  } catch (e) { console.error(e); toast('Lỗi: ' + e.message, true); }
}

// ---------------------------------------------------------------- khởi động
async function boot() {
  const status = $('#apiStatus');
  try {
    const cat = await api.datasets();
    ctx.datasets = cat.items;
    const groups = [...new Set(cat.items.map((d) => d.group))];
    $('#dsSelect').innerHTML = groups.map((g) => `<optgroup label="${g}">${cat.items.filter((d) => d.group === g)
      .map((d) => `<option value="${d.key}" title="${d.label}">${d.short}</option>`).join('')}</optgroup>`).join('');
    let saved;
    try { saved = localStorage.getItem(DS_KEY); } catch { saved = null; }
    const urlDs = new URLSearchParams(location.search).get('ds');
    const start = [urlDs, saved].find((k) => k && cat.items.some((d) => d.key === k)) || cat.default;
    await loadDataset(start, true);
    status.className = 'status ok'; status.title = 'Đã kết nối Flask API';
    $('#dsSelect').addEventListener('change', (e) => switchDataset(e.target.value));
  } catch (e) {
    status.className = 'status err';
    ctx.panel.innerHTML = `<p class="msg">Không kết nối được máy chủ API. Hãy chạy <code>python app.py</code> rồi mở <code>http://127.0.0.1:5000</code>.</p>`;
    console.error(e);
    return;
  }

  autocomplete($('#globalSearch'), (a) => ctx.go(`#/airport/${a.code}`));
  document.addEventListener('keydown', (e) => {
    if (e.key === '/' && !/input|textarea|select/i.test(document.activeElement.tagName)) { e.preventDefault(); $('#globalSearch').focus(); }
  });
  $('#themeBtn').addEventListener('click', () => {
    applyTheme(document.documentElement.dataset.theme === 'dark' ? 'light' : 'dark');
    M.retheme(); route();
  });
  $('#edgesToggle').addEventListener('change', (e) => M.setBaseEdges(e.target.checked));
  $('#colorMode').addEventListener('change', (e) => M.setColorMode(e.target.value));
  window.addEventListener('hashchange', route);
  setInterval(() => api.health().then(() => ($('#apiStatus').className = 'status ok')).catch(() => ($('#apiStatus').className = 'status err')), 30000);
  route();
}
boot();
