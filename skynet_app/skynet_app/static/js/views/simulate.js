// Mô phỏng độ bền: loại bỏ sân bay theo chiến lược + đóng cửa sân bay tuỳ chọn.
import { autocomplete } from '../autocomplete.js';
import { lineChart } from '../charts.js';
import * as M from '../map.js';
import { $, cssVar, debounce, fmt, fmtInt, html, pct, raw } from '../util.js';

const COLORS = { random: '--ok', degree: '--warn', betweenness: '--amber', pagerank: '--c6' };

export async function renderSim(ctx, params) {
  ctx.setWide(false);
  M.reset();
  const st = {
    strategy: params.get('strategy') || 'degree',
    n: +(params.get('n') ?? (params.get('closed') ? 0 : Math.round(ctx.meta.kpi.airports * 0.09))),
    closed: (params.get('closed') || '').split(',').filter(Boolean),
  };
  const strategies = ctx.meta.strategies;
  const N = ctx.meta.kpi.airports;
  const isVN = String(ctx.meta.dataset?.scope || '').startsWith('vn');
  const n9 = Math.round(N * 0.09);
  // Kịch bản đóng cửa mẫu: 3 hub châu Á (mạng toàn cầu) hoặc 2 trục HAN + SGN (nội địa)
  const closeSet = isVN ? ['HAN', 'SGN'] : ['ICN', 'HKG', 'BKK'].filter((c) => M.node(c));

  ctx.panel.innerHTML = html`
    <p class="eyebrow">Độ bền mạng (robustness)</p>
    <h2 class="ptitle">Điều gì xảy ra khi sân bay ngừng hoạt động?</h2>
    <p class="lead">Loại bỏ dần các sân bay rồi đo thành phần liên thông lớn nhất (GCC). Tấn công có chủ đích vào hub được so sánh với sự cố ngẫu nhiên.</p>
    <div class="field"><label for="sStrat">Chiến lược loại bỏ</label>
      <select id="sStrat" class="inp">${Object.entries(strategies).map(([k, v]) => raw(html`<option value="${k}" ${k === st.strategy ? 'selected' : ''}>${v}</option>`))}</select></div>
    <div class="field"><label for="sN">Số sân bay bị loại: <b id="sNv">${st.n}</b> (${pct(st.n / N)})</label>
      <input id="sN" type="range" min="0" max="${Math.round(N * 0.3)}" step="1" value="${st.n}"></div>
    <div class="field"><label for="sClosed">Đóng cửa thêm sân bay cụ thể</label>
      <input id="sClosed" type="text" placeholder="${isVN ? 'VD: DAD, CXR…' : 'VD: IST, ANC…'}"><div class="chips" id="sChips" style="margin-top:6px"></div></div>
    <div class="btns"><button class="btn ghost sm" id="sReset" type="button">Đặt lại</button>
      <button class="btn ghost sm" data-preset="n9" type="button">Mốc 9% (${n9} hub)</button>
      ${closeSet.length ? raw(html`<button class="btn ghost sm" data-preset="close" type="button">Đóng ${closeSet.join(' + ')}</button>`) : ''}</div>
    <div id="sOut" class="sec"></div>
    <section class="sec"><h3>Đường cong độ bền <small>tối đa 30% sân bay</small></h3><div id="sChart"></div></section>
    <section class="sec" id="sCut"></section>`;

  const out = $('#sOut', ctx.panel);
  const sync = () => {
    const q = new URLSearchParams({ strategy: st.strategy, n: st.n });
    if (st.closed.length) q.set('closed', st.closed.join(','));
    history.replaceState(null, '', `#/sim?${q}`);
  };
  const drawChips = () => {
    $('#sChips', ctx.panel).innerHTML = st.closed.map((c) => html`<button class="chip" data-c="${c}" type="button"><b>${c}</b><span class="x">×</span></button>`).join('');
  };

  let curve = null;
  const drawChart = (res) => {
    const color = cssVar(COLORS[st.strategy] || '--route');
    const pts = curve.map((p) => [p.frac * 100, p.gcc_ratio * 100]);
    $('#sChart', ctx.panel).innerHTML = lineChart({
      series: [{ points: pts, color, mark: st.closed.length ? null : [st.n / N * 100, res.gcc_ratio * 100] }],
      xLabel: '% sân bay bị loại', yLabel: '% còn trong GCC', yMin: 0, yMax: 100, hline: 50,
      vline: st.n / N * 100, xFmt: (v) => fmt(v, 0) + '%', w: 400, h: 230,
    });
  };

  const run = async () => {
    sync();
    let res;
    try {
      [res, curve] = await Promise.all([ctx.api.simulate(st.strategy, st.n, st.closed), ctx.api.curve(st.strategy)]);
    } catch (e) { ctx.toast(e.message, true); return; }
    if (ctx.stale()) return;
    const broken = res.gcc_ratio < 0.5;
    out.innerHTML = html`
      <div style="display:flex;align-items:flex-end;gap:16px;flex-wrap:wrap">
        <div><div class="big" style="color:${broken ? 'var(--warn)' : 'var(--ink)'}">${pct(res.gcc_ratio)}</div>
          <div class="note" style="margin:4px 0 0">sân bay còn trong GCC (${fmtInt(res.gcc)} / ${fmtInt(ctx.meta.kpi.gcc_size)})</div></div>
        <p class="msg ${broken ? '' : 'info'}" style="flex:1;min-width:180px">${broken
          ? 'Mạng đã vỡ: thành phần lớn nhất còn dưới một nửa. Bắc Mỹ và châu Âu tách khỏi nhau.'
          : res.gcc_ratio < 0.8 ? 'Mạng suy giảm rõ rệt nhưng vẫn còn một khối liên thông chính.' : 'Mạng vẫn liên thông tốt.'}</p>
      </div>
      <dl class="kpis sec" style="grid-template-columns:repeat(3,1fr)">
        <div class="kpi"><dt>Thành phần liên thông</dt><dd>${fmtInt(res.components)}</dd></div>
        <div class="kpi"><dt>Sân bay cô lập</dt><dd>${fmtInt(res.isolated)}</dd></div>
        <div class="kpi" title="Tỉ lệ cặp sân bay (có thứ tự) còn đi được tới nhau"><dt>Cặp còn nối được</dt><dd>${pct(res.reachable_pairs, 0)}</dd></div>
      </dl>`;
    drawChart(res);
    $('#sCut', ctx.panel).innerHTML = res.cut_off_top.length ? html`<h3>Sân bay bị tách khỏi mạng chính <small>${fmtInt(res.cut_off.length)} sân bay</small></h3>
      <div class="chips">${res.cut_off_top.map((a) => raw(html`<a class="chip" href="#/airport/${a.code}"><b>${a.code}</b>${a.city}</a>`))}</div>` : '';

    // bản đồ
    M.reset();
    const removed = [...res.removed, ...res.closed.map((c) => c.code)];
    M.markRemoved(removed, res.cut_off);
    res.closed.forEach((c) => { M.ring(c.code, { color: cssVar('--warn'), weight: 3 }); M.label(c.code, c.code); });
    res.removed.slice(0, 12).forEach((c) => M.label(c, c));
    M.setLegendExtra(html`<span class="ttl"><span style="color:var(--warn)">○</span> sân bay bị loại · <span style="color:var(--ink3)">●</span> bị tách khỏi GCC</span>`);
  };
  const runSoon = debounce(run, 180);

  const slider = $('#sN', ctx.panel);
  slider.addEventListener('input', () => {
    st.n = +slider.value;
    $('label[for=sN]', ctx.panel).innerHTML = html`Số sân bay bị loại: <b id="sNv">${st.n}</b> (${pct(st.n / N)})`;
    runSoon();
  });
  $('#sStrat', ctx.panel).addEventListener('change', (e) => { st.strategy = e.target.value; run(); });
  autocomplete($('#sClosed', ctx.panel), (a) => { if (!st.closed.includes(a.code)) st.closed.push(a.code); drawChips(); run(); });
  $('#sChips', ctx.panel).addEventListener('click', (e) => {
    const b = e.target.closest('[data-c]'); if (!b) return;
    st.closed = st.closed.filter((c) => c !== b.dataset.c); drawChips(); run();
  });
  ctx.panel.querySelectorAll('[data-preset]').forEach((b) => b.addEventListener('click', () => {
    if (b.dataset.preset === 'n9') { st.n = n9; st.closed = []; st.strategy = 'degree'; }
    else { st.n = 0; st.closed = [...closeSet]; }
    slider.value = st.n; $('#sStrat', ctx.panel).value = st.strategy;
    $('label[for=sN]', ctx.panel).innerHTML = html`Số sân bay bị loại: <b id="sNv">${st.n}</b> (${pct(st.n / N)})`;
    drawChips(); run();
  }));
  $('#sReset', ctx.panel).addEventListener('click', () => {
    st.n = 0; st.closed = []; slider.value = 0;
    $('label[for=sN]', ctx.panel).innerHTML = html`Số sân bay bị loại: <b id="sNv">0</b> (0,0%)`;
    drawChips(); run();
  });
  drawChips();
  M.world();
  run();
}
