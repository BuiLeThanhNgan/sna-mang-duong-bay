// Hồ sơ sân bay: độ đo, thứ hạng, vai trò, mạng ego, hãng bay, điểm bay thẳng.
import { autocomplete } from '../autocomplete.js';
import { hbars } from '../charts.js';
import * as M from '../map.js';
import { $, $$, commColor, cssVar, fmt, fmtInt, html, pct, raw, sig } from '../util.js';

const QUICK = ['HAN', 'ORD', 'AMS', 'IST', 'ANC', 'SIN', 'DXB', 'SYD'];
// Gợi ý theo bộ dữ liệu đang chọn: giữ mã có trong mạng, thiếu thì lấy các hub lớn nhất
const quickList = () => {
  const have = QUICK.filter((c) => M.node(c));
  if (have.length >= 6) return have;
  const hubs = [...M.nodes()].sort((a, b) => b.deg - a.deg).map((n) => n.code);
  return [...new Set([...have, ...hubs])].slice(0, 8);
};
const RANK_KEYS = ['degree', 'betweenness', 'closeness', 'eigenvector', 'pagerank', 'hub', 'authority'];

export async function renderAirport(ctx, code) {
  ctx.setWide(false);
  M.reset();
  if (!code) return renderPicker(ctx);

  ctx.panel.innerHTML = '<div class="sk" style="height:40px;width:50%"></div><div class="sk"></div><div class="sk"></div><div class="sk" style="height:120px"></div>';
  let a;
  try { a = await ctx.api.airport(code); } catch (e) { ctx.toast(e.message, true); return renderPicker(ctx); }
  if (ctx.stale()) return;

  const N = a.n_airports;
  const meta = ctx.meta.metrics;
  ctx.panel.innerHTML = html`
    <p class="eyebrow">Hồ sơ sân bay</p>
    <div class="phead">
      <div class="pcode">${a.code}</div>
      <div class="pmeta">
        <h2>${a.name}</h2>
        <p>${a.city} · ${a.country} · ${a.type}</p>
        <div class="chips" style="margin-top:8px">
          <a class="chip dot" style="--dot:${commColor(a.community)}" href="#/community/${a.community}">${a.community_name}</a>
          ${a.in_gcc ? '' : raw('<span class="chip">Ngoài thành phần liên thông lớn nhất</span>')}
        </div>
      </div>
    </div>
    <p class="role">${a.role}</p>

    <dl class="kpis sec">
      <div class="kpi accent"><dt>Điểm bay thẳng</dt><dd>${fmtInt(a.degree)}</dd><small>đi ${a.out_degree} · đến ${a.in_degree}</small></div>
      <div class="kpi"><dt>Chuyến ghi nhận (${ctx.meta.dataset.days || 3} ngày)</dt><dd>${fmtInt(a.flights)}</dd><small>tổng hai chiều</small></div>
      <div class="kpi"><dt>Tỉ lệ tuyến quốc tế</dt><dd>${pct(a.international_share, 0)}</dd><small>${a.n_countries ?? a.countries.length} quốc gia kết nối</small></div>
      <div class="kpi"><dt>Mạng ego</dt><dd>${fmt(a.ego.density, 3)}</dd><small>mật độ · ${a.ego.nodes} nút, ${fmtInt(a.ego.edges)} cạnh</small></div>
    </dl>

    <section class="sec">
      <h3>Thứ hạng độ đo trung tâm <small>trên ${fmtInt(N)} sân bay</small></h3>
      <div class="ranks">${RANK_KEYS.map((k) => raw(html`
        <div class="rk" title="${meta[k].desc} · giá trị ${sig(a.metrics[k])}">
          <span>${meta[k].label}</span>
          <span class="bar"><i style="width:${Math.max(2, (1 - (a.ranks[k] - 1) / N) * 100)}%"></i></span>
          <span class="v">#<b>${fmtInt(a.ranks[k])}</b></span>
        </div>`))}
        <div class="rk" title="${meta.clustering.desc}"><span>Clustering</span>
          <span class="bar"><i style="width:${a.metrics.clustering * 100}%;background:var(--c0)"></i></span>
          <span class="v"><b>${fmt(a.metrics.clustering, 3)}</b></span></div>
      </div>
      <p class="note">Thanh càng dài thì thứ hạng càng cao. Hạng tính có xét đồng hạng.</p>
    </section>

    <section class="sec">
      <h3>Hãng bay khai thác <small>số chuyến</small></h3>
      ${raw(a.airlines.length ? hbars(a.airlines.slice(0, 8).map((x) => ({ label: x.name, value: x.flights, color: cssVar('--c6'), title: x.code }))) : '<p class="note">Không có dữ liệu</p>')}
    </section>

    <section class="sec">
      <h3>Quốc gia kết nối</h3>
      <div class="chips">${a.countries.map(([c, n]) => raw(html`<span class="chip">${c} <b>${n}</b></span>`))}</div>
    </section>

    <section class="sec">
      <h3>Điểm bay thẳng <small>nhấp để mở hồ sơ</small></h3>
      <div class="scroll"><table class="tbl" id="nbTbl">
        <thead><tr><th data-sort="code">Mã</th><th data-sort="city">Thành phố</th><th class="r" data-sort="flights">Chuyến</th><th class="r" data-sort="km">km</th><th>Chiều</th></tr></thead>
        <tbody></tbody></table></div>
    </section>

    <div class="btns sec">
      <a class="btn" href="#/route/${a.code}/">Tìm đường từ ${a.code}</a>
      <a class="btn ghost" href="#/sim?closed=${a.code}">Mô phỏng đóng cửa ${a.code}</a>
    </div>`;

  // bảng điểm bay thẳng có sắp xếp
  let sortKey = 'flights', asc = false;
  const body = $('#nbTbl tbody', ctx.panel);
  const draw = () => {
    const rows = [...a.neighbors].sort((x, y) => {
      const v = typeof x[sortKey] === 'string' ? x[sortKey].localeCompare(y[sortKey]) : x[sortKey] - y[sortKey];
      return asc ? v : -v;
    });
    body.innerHTML = rows.map((n) => html`<tr data-code="${n.code}">
      <td class="code">${n.code}</td><td class="city" title="${n.city}, ${n.country}">${n.city}</td>
      <td class="r">${fmtInt(n.flights)}</td><td class="r">${fmtInt(n.km)}</td>
      <td class="dir">${n.outbound && n.inbound ? '⇄' : n.outbound ? '→ đi' : '← đến'}</td></tr>`).join('');
  };
  draw();
  $$('#nbTbl th[data-sort]', ctx.panel).forEach((th) => th.addEventListener('click', () => {
    const k = th.dataset.sort;
    asc = sortKey === k ? !asc : (k === 'code' || k === 'city');
    sortKey = k; draw();
  }));
  body.addEventListener('click', (e) => { const tr = e.target.closest('tr'); if (tr) ctx.go(`#/airport/${tr.dataset.code}`); });

  // bản đồ: mạng ego
  const maxF = Math.max(...a.neighbors.map((n) => n.flights));
  M.focusOn([a.code, ...a.neighbors.map((n) => n.code)]);
  for (const n of a.neighbors) {
    M.line(a.code, n.code, { weight: 0.8 + 3.2 * Math.sqrt(n.flights / maxF), opacity: 0.75 });
  }
  M.ring(a.code, { radius: 12, weight: 3 });
  M.label(a.code, a.code);
  a.neighbors.slice(0, 10).forEach((n) => M.label(n.code, n.code));
  M.setLegendExtra(html`<span class="ttl">Mạng ego của ${a.code}: độ dày đường ∝ √số chuyến</span>`);
  M.fit([a.code, ...a.neighbors.map((n) => n.code)], 5);
}

function renderPicker(ctx) {
  ctx.panel.innerHTML = html`
    <p class="eyebrow">Hồ sơ sân bay</p>
    <h2 class="ptitle">Chọn một sân bay</h2>
    <p class="lead">Gõ mã IATA, tên thành phố hoặc quốc gia; hoặc nhấp trực tiếp vào một điểm trên bản đồ.</p>
    <div class="field"><label for="apSearch">Sân bay</label><input id="apSearch" type="text" placeholder="VD: HAN, Frankfurt, Japan"></div>
    <section class="sec"><h3>Gợi ý nhanh</h3>
      <div class="chips">${quickList().map((c) => raw(html`<a class="chip" href="#/airport/${c}"><b>${c}</b>${M.node(c)?.city || ''}</a>`))}</div>
    </section>
    <section class="sec"><p class="msg info">Mỗi hồ sơ gồm: 10 độ đo trung tâm và thứ hạng, vai trò (hub / cầu nối / khu vực),
      mạng ego, hãng bay khai thác và danh sách điểm bay thẳng.</p></section>`;
  autocomplete($('#apSearch', ctx.panel), (x) => ctx.go(`#/airport/${x.code}`));
  M.world();
}
