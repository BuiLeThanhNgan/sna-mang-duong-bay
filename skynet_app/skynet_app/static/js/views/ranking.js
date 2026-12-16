// Xếp hạng sân bay theo 10 độ đo trung tâm, lọc theo cộng đồng / quốc gia, xuất CSV.
import * as M from '../map.js';
import { $, commColor, html, raw, sig } from '../util.js';

const MAIN = ['degree', 'betweenness', 'closeness', 'eigenvector', 'pagerank', 'hub', 'authority', 'clustering'];
let countriesCache = null;

export async function renderRanking(ctx, metric = 'betweenness', params) {
  ctx.setWide(false);
  M.reset();
  const meta = ctx.meta;
  if (!meta.metrics[metric]) metric = 'betweenness';
  const community = params.get('community') ?? '';
  const country = params.get('country') ?? '';
  const limit = +(params.get('limit') || 25);
  countriesCache ||= await ctx.api.countries();

  ctx.panel.innerHTML = html`
    <p class="eyebrow">Xếp hạng độ đo trung tâm</p>
    <h2 class="ptitle">${meta.metrics[metric].label}</h2>
    <p class="lead">${meta.metrics[metric].desc}.</p>
    <div class="field"><span class="lbl-s">Độ đo</span>
      <div class="seg" id="kMetric">${MAIN.map((k) => raw(html`<button type="button" data-k="${k}" aria-pressed="${k === metric}">${meta.metrics[k].label.replace('HITS – ', '')}</button>`))}</div></div>
    <div class="row">
      <div class="field"><label for="kComm">Cộng đồng</label><select id="kComm" class="inp">
        <option value="">Tất cả</option>${meta.communities.map((c) => raw(html`<option value="${c.id}" ${String(c.id) === community ? 'selected' : ''}>${c.name} (${c.size})</option>`))}
      </select></div>
      <div class="field"><label for="kCountry">Quốc gia</label><select id="kCountry" class="inp">
        <option value="">Tất cả</option>${countriesCache.map((c) => raw(html`<option ${c.country === country ? 'selected' : ''}>${c.country}</option>`))}
      </select></div>
    </div>
    <div id="kOut"><div class="sk" style="height:300px"></div></div>`;

  const push = (patch) => {
    const q = new URLSearchParams({ community, country, ...patch });
    [...q.keys()].forEach((k) => !q.get(k) && q.delete(k));
    const m = patch.metric || metric; q.delete('metric');
    ctx.go(`#/rank/${m}${q.toString() ? '?' + q : ''}`);
  };
  $('#kMetric', ctx.panel).addEventListener('click', (e) => { const b = e.target.closest('[data-k]'); if (b) push({ metric: b.dataset.k }); });
  $('#kComm', ctx.panel).addEventListener('change', (e) => push({ community: e.target.value }));
  $('#kCountry', ctx.panel).addEventListener('change', (e) => push({ country: e.target.value }));

  const opts = { limit, community, country };
  let d;
  try { d = await ctx.api.ranking(metric, opts); } catch (e) { ctx.toast(e.message, true); return; }
  if (ctx.stale()) return;
  const max = d.rows[0]?.value || 1;
  const showDelta = metric !== 'degree';
  const filtered = Boolean(community || country);

  $('#kOut', ctx.panel).innerHTML = d.rows.length ? html`
    <div class="scroll" style="max-height:none;border:0">
    <table class="tbl"><thead><tr><th class="r">#</th><th>Mã</th><th>Thành phố</th><th>Giá trị</th>${showDelta ? raw('<th class="r" title="Chênh lệch so với hạng Degree">Δ Degree</th>') : ''}</tr></thead>
    <tbody>${d.rows.map((r, i) => {
      const delta = r.rank_degree - r.rank;
      return raw(html`<tr data-code="${r.code}">
        <td class="r muted">${i + 1}${filtered && r.rank !== i + 1 ? raw(html`<br><span style="font-size:11px" title="Hạng toàn mạng">TG ${r.rank}</span>`) : ''}</td><td class="code">${r.code}</td>
        <td class="city" title="${r.city}, ${r.country}">${r.city}<br><span class="muted" style="font-size:11.5px">${r.country}</span></td>
        <td><div class="barcell"><i style="width:${Math.max(2, (r.value / max) * 56)}px"></i><span>${sig(r.value)}</span></div></td>
        ${showDelta ? raw(html`<td class="r delta ${delta > 0 ? 'up' : delta < 0 ? 'down' : ''}">${delta > 0 ? '▲' + delta : delta < 0 ? '▼' + -delta : '–'}</td>`) : ''}
      </tr>`);
    })}</tbody></table></div>
    <div class="btns sec">
      ${limit < 100 ? raw(html`<button class="btn ghost sm" id="kMore" type="button">Xem top 100</button>`) : ''}
      <a class="btn ghost sm" href="${ctx.api.rankingCsvUrl(metric, { country })}" download>Tải CSV</a>
    </div>
    ${metric === 'betweenness' && !community && !country ? raw(html`
    <section class="sec"><h3>Cầu nối bất thường <small>hạng betweenness ≫ hạng degree</small></h3>
      <div class="chips">${d.bridges.map((b) => raw(html`<a class="chip" href="#/airport/${b.iata}"><b>${b.iata}</b>degree #${Math.round(b.d_rank)} → betweenness #${Math.round(b.b_rank)}</a>`))}</div>
      <p class="note">Những sân bay ít kết nối nhưng nằm ở vị trí địa lý then chốt (Anchorage, Auckland…) giữ vai trò cầu nối liên lục địa.</p>
    </section>`) : ''}` : '<p class="empty-state">Không có sân bay phù hợp bộ lọc.</p>';

  $('#kMore', ctx.panel)?.addEventListener('click', () => push({ limit: 100 }));
  $('#kOut tbody', ctx.panel)?.addEventListener('click', (e) => { const tr = e.target.closest('tr'); if (tr) ctx.go(`#/airport/${tr.dataset.code}`); });

  // bản đồ: vòng tròn + số hạng
  const codes = d.rows.map((r) => r.code);
  M.focusOn(codes);
  d.rows.forEach((r, i) => {
    M.ring(r.code, { color: commColor(r.community), weight: 2.5 });
    if (i < 15) M.label(r.code, `${i + 1}. ${r.code}`);
  });
  M.setLegendExtra(html`<span class="ttl">Top ${codes.length} theo ${d.label}</span>`);
  if (community || country) M.fit(codes, 5); else M.world();
}
