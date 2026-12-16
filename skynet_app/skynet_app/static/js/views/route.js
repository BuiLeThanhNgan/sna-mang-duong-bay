// Tìm đường: k đường ngắn nhất (Yen), tối ưu theo số chặng hoặc km, tránh sân bay.
import { autocomplete } from '../autocomplete.js';
import * as M from '../map.js';
import { $, cssVar, fmt, fmtInt, html, raw } from '../util.js';

const EXAMPLES = [['HAN', 'JFK'], ['SYD', 'LHR'], ['HAN', 'GRU'], ['ANC', 'IST'],
  ['ORD', 'SYD'], ['LAX', 'IST'], ['PQC', 'HPH'], ['VCS', 'DIN'], ['CAH', 'VDO'], ['HAN', 'CAH']];
const examples = () => EXAMPLES.filter(([a, b]) => M.node(a) && M.node(b)).slice(0, 4);

export async function renderRoute(ctx, from = '', to = '', params) {
  ctx.setWide(false);
  M.reset();
  const mode = params.get('mode') === 'km' ? 'km' : 'hops';
  const avoid = (params.get('avoid') || '').split(',').filter(Boolean);

  ctx.panel.innerHTML = html`
    <p class="eyebrow">Tìm đường bay</p>
    <h2 class="ptitle">Nối chuyến giữa hai sân bay</h2>
    <p class="lead">Thuật toán BFS / Dijkstra cho đường ngắn nhất và Yen cho các phương án thay thế, chạy trên đồ thị vô hướng.</p>
    <div class="row">
      <div class="field"><label for="rFrom">Điểm đi</label><input id="rFrom" type="text" placeholder="VD: HAN" value="${from}"></div>
      <button class="btn ghost swap" id="rSwap" type="button" title="Đổi chiều" aria-label="Đổi chiều" style="margin-bottom:12px">⇄</button>
      <div class="field"><label for="rTo">Điểm đến</label><input id="rTo" type="text" placeholder="VD: JFK" value="${to}"></div>
    </div>
    <div class="field"><span class="lbl-s">Tối ưu theo</span>
      <div class="seg" id="rMode">
        <button type="button" data-m="hops" aria-pressed="${mode === 'hops'}">Ít chặng nhất</button>
        <button type="button" data-m="km" aria-pressed="${mode === 'km'}">Quãng đường ngắn nhất</button>
      </div></div>
    <div class="field"><label for="rAvoid">Tránh sân bay (giả lập đóng cửa)</label>
      <input id="rAvoid" type="text" placeholder="Thêm sân bay cần tránh…">
      <div class="chips" id="rAvoidChips" style="margin-top:6px"></div></div>
    <div class="btns"><button class="btn" id="rGo" type="button">Tìm đường</button></div>
    <div id="rOut" class="sec"></div>`;

  const st = { from, to, mode, avoid };
  const $from = $('#rFrom', ctx.panel), $to = $('#rTo', ctx.panel);
  const push = () => {
    const q = new URLSearchParams();
    if (st.mode === 'km') q.set('mode', 'km');
    if (st.avoid.length) q.set('avoid', st.avoid.join(','));
    ctx.go(`#/route/${st.from}/${st.to}${q.toString() ? '?' + q : ''}`);
  };
  autocomplete($from, (a) => { st.from = a.code; $from.value = a.code; if (st.to) push(); }, { keepValue: true });
  autocomplete($to, (a) => { st.to = a.code; $to.value = a.code; if (st.from) push(); }, { keepValue: true });
  autocomplete($('#rAvoid', ctx.panel), (a) => { if (!st.avoid.includes(a.code)) st.avoid.push(a.code); push(); });
  $('#rAvoidChips', ctx.panel).innerHTML = st.avoid.map((c) => html`<button class="chip" data-c="${c}" type="button"><b>${c}</b><span class="x" aria-label="bỏ">×</span></button>`).join('');
  $('#rAvoidChips', ctx.panel).addEventListener('click', (e) => {
    const b = e.target.closest('[data-c]'); if (!b) return;
    st.avoid = st.avoid.filter((c) => c !== b.dataset.c); push();
  });
  $('#rMode', ctx.panel).addEventListener('click', (e) => {
    const b = e.target.closest('[data-m]'); if (!b) return; st.mode = b.dataset.m; if (st.from && st.to) push();
  });
  $('#rSwap', ctx.panel).addEventListener('click', () => { [st.from, st.to] = [st.to, st.from]; push(); });
  $('#rGo', ctx.panel).addEventListener('click', () => {
    st.from = ($from.dataset.code || $from.value.split(' ')[0]).toUpperCase();
    st.to = ($to.dataset.code || $to.value.split(' ')[0]).toUpperCase();
    if (st.from && st.to) push();
  });

  const out = $('#rOut', ctx.panel);
  if (!from || !to) {
    out.innerHTML = html`<h3 style="font-size:17px;margin-bottom:8px">Ví dụ</h3><div class="chips">${examples().map(([a, b]) => raw(html`<a class="chip" href="#/route/${a}/${b}"><b>${a}</b>→<b>${b}</b></a>`))}</div>`;
    if (from) { M.ring(from); M.fit([from]); }
    return;
  }

  out.innerHTML = '<div class="sk"></div><div class="sk" style="height:90px"></div>';
  let r;
  try { r = await ctx.api.route(from, to, mode, avoid, 3); } catch (e) { out.innerHTML = html`<p class="msg">${e.message}</p>`; return; }
  if (ctx.stale()) return;
  if (!r.found) {
    out.innerHTML = html`<p class="msg">Không còn đường nào nối ${r.src.code} và ${r.dst.code} khi tránh ${r.avoid.map((x) => x.code).join(', ')}.
      Mạng bị chia cắt giữa hai sân bay này.</p>`;
    M.ring(r.src.code); M.ring(r.dst.code); M.fit([r.src.code, r.dst.code]);
    return;
  }

  out.innerHTML = html`
    <dl class="summary">
      <div class="kpi accent"><dt>Chặng tối thiểu</dt><dd>${r.min_hops}</dd></div>
      <div class="kpi" title="Số đường đi có cùng số chặng tối thiểu (σ trong công thức betweenness)"><dt>Số đường tối ưu σ</dt><dd>${fmtInt(r.n_shortest)}</dd></div>
      <div class="kpi"><dt>Chim bay (km)</dt><dd>${fmtInt(r.direct_km)}</dd></div>
    </dl>
    <h3 style="font-size:17px;margin:0 0 8px">${r.paths.length} phương án ${mode === 'km' ? '(ngắn nhất theo km)' : '(ít chặng nhất)'}</h3>
    <div id="opts">${r.paths.map((p, i) => raw(html`
      <div class="opt" data-i="${i}" tabindex="0" aria-current="${i === 0}">
        <div class="opt-h"><b>Phương án ${i + 1}</b><span>${p.hops} chặng · ${fmtInt(p.km)} km · vòng thêm ${fmt((p.km / r.direct_km - 1) * 100, 0)}%</span></div>
        <div class="path-codes">${raw(p.stops.map((s) => html`${s.code}`).join('<em>→</em>'))}</div>
        <ol class="legs" ${i === 0 ? '' : 'hidden'}>${p.stops.map((s, j) => raw(html`
          <li class="${j === 0 || j === p.stops.length - 1 ? 'end' : ''}">
            <div class="st"><span><b>${s.code}</b>${s.city}, ${s.country}</span></div>
            ${j < p.legs.length ? raw(html`<div class="leg">✈ ${fmtInt(p.legs[j].km)} km · ${fmtInt(p.legs[j].flights)} chuyến/${ctx.meta.dataset.days || 3} ngày${p.legs[j].airlines.length ? ' · ' + p.legs[j].airlines.map((x) => x.name).join(', ') : ''}</div>`) : ''}
          </li>`))}</ol>
      </div>`))}</div>
    ${r.avoid.length ? raw(html`<p class="note">Đã tránh: ${r.avoid.map((x) => x.code).join(', ')}</p>`) : ''}
    <p class="note">${String(ctx.meta.dataset.scope || '').startsWith('vn') ? `Số chuyến lấy từ lịch bay ACV ${ctx.meta.dataset.period_text}.` : `Số chuyến lấy từ dữ liệu OpenSky ${ctx.meta.dataset.period_text || '3 ngày'}; vùng phủ ADS-B ở châu Á còn thưa nên có thể thấp hơn thực tế.`}</p>`;

  const drawMap = (sel) => {
    M.reset();
    M.focusOn([...new Set(r.paths.flatMap((p) => p.stops.map((s) => s.code)))]);
    r.paths.forEach((p, i) => {
      if (i === sel) return;
      p.stops.slice(1).forEach((s, j) => M.line(p.stops[j].code, s.code, { color: cssVar('--ink3'), weight: 1.5, dashArray: '4 5', opacity: 0.7 }));
    });
    const p = r.paths[sel];
    p.stops.slice(1).forEach((s, j) => M.line(p.stops[j].code, s.code, { weight: 3.5 }));
    p.stops.forEach((s, j) => { M.ring(s.code, j === 0 || j === p.stops.length - 1 ? { weight: 3 } : {}); M.label(s.code, s.code); });
    r.avoid.forEach((x) => M.ring(x.code, { color: cssVar('--warn'), dashArray: '3 3' }));
    M.setLegendExtra(html`<span class="ttl">Đường đậm: phương án ${sel + 1} · nét đứt: phương án thay thế</span>`);
    M.fit(p.stops.map((s) => s.code), 4);
  };
  drawMap(0);
  $('#opts', ctx.panel).addEventListener('click', (e) => {
    const o = e.target.closest('.opt'); if (!o) return;
    const i = +o.dataset.i;
    ctx.panel.querySelectorAll('.opt').forEach((x) => {
      const on = +x.dataset.i === i;
      x.setAttribute('aria-current', on); x.querySelector('.legs').hidden = !on;
    });
    drawMap(i);
  });
}
