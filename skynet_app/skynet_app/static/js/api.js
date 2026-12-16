// Lớp gọi REST API của Flask backend (có cache theo URL).
import { progress } from './util.js';

const cache = new Map();
let ds = '';            // bộ dữ liệu đang chọn (?ds=)
export const getDataset = () => ds;
export function setDataset(key) { ds = key || ''; }

async function get(path, params = {}, { useCache = true, global = false } = {}) {
  if (!global && ds) params = { ...params, ds };
  const qs = new URLSearchParams(Object.entries(params).filter(([, v]) => v !== undefined && v !== null && v !== ''));
  const url = path + (qs.toString() ? '?' + qs : '');
  if (useCache && cache.has(url)) return cache.get(url);
  progress(true);
  try {
    const res = await fetch(url);
    const body = await res.json().catch(() => ({}));
    if (!res.ok) throw new Error(body.error || `Lỗi ${res.status}`);
    if (useCache) cache.set(url, body);
    return body;
  } finally {
    progress(false);
  }
}

export const api = {
  health: () => get('/api/health', {}, { useCache: false }),
  datasets: () => get('/api/datasets', {}, { global: true }),
  compare: () => get('/api/compare', {}, { global: true }),
  meta: () => get('/api/meta'),
  geo: () => get('/api/geo'),
  search: (q, limit = 8) => get('/api/search', { q, limit }),
  airport: (code) => get(`/api/airport/${encodeURIComponent(code)}`),
  route: (from, to, mode, avoid, k = 3) => get('/api/route', { from, to, mode, avoid: avoid.join(','), k }),
  ranking: (metric, opts = {}) => get('/api/ranking', { metric, ...opts }),
  rankingCsvUrl: (metric, opts = {}) => '/api/ranking.csv?' + new URLSearchParams({ metric, limit: 500, ...opts, ...(ds ? { ds } : {}) }),
  countries: () => get('/api/countries'),
  community: (id) => get(`/api/community/${id}`),
  simulate: (strategy, n, closed = [], seed = 42) => get('/api/simulate', { strategy, n, closed: closed.join(','), seed }),
  curve: (strategy, seed = 42) => get('/api/curve', { strategy, seed }),
  epidemic: (seeds, days, r0) => get('/api/epidemic', { seeds: seeds.join(','), days, r0 }),
  epiPresets: (days, r0) => get('/api/epidemic/presets', { days, r0 }),
  linkpred: (code, method, k = 15) => get('/api/linkpred', { code, method, k }),
  linkpredEval: () => get('/api/linkpred/eval'),
};
