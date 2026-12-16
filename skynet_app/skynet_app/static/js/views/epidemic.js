// Mô phỏng dịch bệnh SEIR: người dùng chọn sân bay bùng phát, so với tập nguồn do các thuật toán chọn (Mục 12.1.10).
import { autocomplete } from '../autocomplete.js';
import { lineChart } from '../charts.js';
import * as M from '../map.js';
import { $, cssVar, esc, fmt, fmtInt, html, raw } from '../util.js';

const PCOL = {
  'Lựa chọn của bạn': '--route', 'CC-CELF+ (đề xuất)': '--ok', 'CELF (SEIR)': '--c6',
  'PageRank': '--amber', 'Degree (lưu lượng)': '--sky', 'RIS trên IC thay thế': '--c4',
};
const col = (k) => cssVar(PCOL[k] || '--ink3');

export async function renderEpidemic(ctx, params) {
  ctx.setWide(false);
  M.reset();
  const st = {
    seeds: (params.get('seeds') || '').split(',').filter(Boolean),
    days: +(params.get('days') || 30), r0: +(params.get('r0') || 2.5), day: null,
  };
  const isVN = String(ctx.meta.dataset?.scope || '').startsWith('vn');

  ctx.panel.innerHTML = html`
    <p class="eyebrow">Mô phỏng dịch bệnh · trục chính của đồ án</p>
    <h2 class="ptitle">Dịch bùng phát ở 5 sân bay – sau ${st.days} ngày lan tới đâu?</h2>
    <p class="lead">Mô hình SEIR: mỗi sân bay là một vùng 200.000 dân; người nhiễm đi máy bay theo lưu lượng thật (số chuyến × 150 khách), ủ bệnh 3 ngày, khỏi sau 5 ngày. Một sân bay <b>có ổ dịch</b> khi tích luỹ ≥ 20 ca. Hãy tự chọn 5 sân bay rồi so với lựa chọn của các thuật toán.</p>
    <div class="field"><label for="eSeed">Sân bay bùng phát dịch (tối đa 5)</label>
      <input id="eSeed" type="text" placeholder="${isVN ? 'VD: HAN, SGN, ICN…' : 'VD: ORD, LHR, DXB…'}"><div class="chips" id="eChips" style="margin-top:6px"></div></div>
    <div class="field"><label>Dùng tập do thuật toán chọn</label><div class="btns" id="ePre"><span class="note">Đang tính các tập tham chiếu…</span></div></div>
    <div class="field"><label for="eDays">Số ngày theo dõi: <b id="eDaysV">${st.days}</b></label>
      <input id="eDays" type="range" min="10" max="60" step="5" value="${st.days}"></div>
    <div class="field"><label for="eR0">Hệ số lây cơ bản R₀: <b id="eR0V">${fmt(st.r0, 1)}</b></label>
      <input id="eR0" type="range" min="1.5" max="4" step="0.5" value="${st.r0}"></div>
    <div class="btns"><button class="btn" id="eRun" type="button">Chạy mô phỏng</button></div>
    <div id="eOut" class="sec"></div>
    <section class="sec" id="eCmp"></section>
    <section class="sec" id="eChart"></section>
    <section class="sec" id="eDay"></section>
    <section class="sec" id="eTop"></section>
    <section class="sec" id="eImp"></section>`;

  let presets = {}, last = null;
  const sync = () => history.replaceState(null, '', `#/epidemic?${new URLSearchParams({ seeds: st.seeds.join(','), days: st.days, r0: st.r0 })}`);
  const drawChips = () => {
    $('#eChips', ctx.panel).innerHTML = st.seeds.map((c) => html`<button class="chip" data-c="${c}" type="button"><b>${c}</b><span class="x">×</span></button>`).join('')
      || '<span class="note">Chưa chọn sân bay nào</span>';
  };

  const loadPresets = async () => {
    try { presets = await ctx.api.epiPresets(st.days, st.r0); } catch (e) { ctx.toast(e.message, true); return; }
    if (ctx.stale()) return;
    const names = Object.keys(presets);
    $('#ePre', ctx.panel).innerHTML = names.length ? names.map((k) => html`<button class="btn ghost sm" data-p="${k}" type="button" title="${presets[k].note}">
      <i style="display:inline-block;width:9px;height:9px;border-radius:50%;background:${col(k)};margin-right:6px"></i>${k}</button>`).join('')
      : '<span class="note">Bộ dữ liệu này chưa có tập tham chiếu.</span>';
    if (!st.seeds.length) { const d = presets['CC-CELF+ (đề xuất)'] || presets['Degree (lưu lượng)']; if (d) { st.seeds = d.codes.slice(0, 5); drawChips(); } }
  };

  const drawMap = (res, d) => {
    const h = new Map(res.nodes.map((r) => [r.code, d == null ? r.p : r.cdf[Math.min(d, r.cdf.length - 1)]]));
    M.reset(); M.heat(h);
    res.seeds.forEach((c) => { M.ring(c, { color: cssVar('--route'), weight: 3 }); M.label(c, c); });
    M.setLegendExtra(html`<span class="ttl">Xác suất có ổ dịch ${d == null ? `sau ${res.days} ngày` : `đến ngày ${d}`}</span>
      <span>thấp<i class="grad" style="background:linear-gradient(90deg,${cssVar('--amber')},${cssVar('--warn')})"></i>cao</span>
      <span class="ttl"><span style="color:var(--route)">○</span> sân bay bùng phát</span>`);
  };

  const run = async () => {
    if (!st.seeds.length) { ctx.toast('Chọn ít nhất 1 sân bay', true); return; }
    sync();
    $('#eOut', ctx.panel).innerHTML = '<p class="note">Đang mô phỏng 100 lần…</p>';
    let res;
    try { [res] = await Promise.all([ctx.api.epidemic(st.seeds, st.days, st.r0), Object.keys(presets).length ? null : loadPresets()]); }
    catch (e) { ctx.toast(e.message, true); return; }
    if (ctx.stale()) return;
    last = res;
    const rows = [{ name: 'Lựa chọn của bạn', codes: res.seeds, final: res.final, sd: res.sd, curve: res.curve, mine: true },
      ...Object.entries(presets).map(([k, v]) => ({ name: k, ...v }))].sort((a, b) => b.final - a.final);
    const rank = rows.findIndex((r) => r.mine) + 1;
    const best = rows.find((r) => !r.mine);
    $('#eOut', ctx.panel).innerHTML = html`
      <div style="display:flex;align-items:flex-end;gap:16px;flex-wrap:wrap">
        <div><div class="big" style="color:var(--warn)">${fmt(res.final, 1)}</div>
          <div class="note" style="margin:4px 0 0">sân bay có ổ dịch sau ${res.days} ngày (± ${fmt(res.sd, 1)}) · ${fmt(res.share * 100, 1)}% mạng</div></div>
        <p class="msg ${rank === 1 ? 'info' : ''}" style="flex:1;min-width:180px">${rank === 1
          ? (best && Math.abs(best.final - res.final) < 0.05 ? raw(html`Lựa chọn của bạn <b>trùng</b> với tập tốt nhất của thuật toán (<b>${best.name}</b>).`) : 'Lựa chọn của bạn gây lan rộng nhất trong các tập được so sánh.')
          : raw(html`Xếp hạng <b>${rank}/${rows.length}</b>. Tập <b>${best.name}</b> lan rộng hơn ${fmt(best.final - res.final, 1)} sân bay.`)}</p>
      </div>`;
    const mx = Math.max(...rows.map((r) => r.final)) || 1;
    $('#eCmp', ctx.panel).innerHTML = html`<h3>So sánh với các thuật toán <small>số sân bay có ổ dịch</small></h3>
      <table class="tbl"><thead><tr><th>Phương pháp</th><th>Tập nguồn</th><th style="text-align:right">Ổ dịch</th><th style="text-align:right">Chọn mất</th></tr></thead><tbody>
      ${raw(rows.map((r) => html`<tr style="${r.mine ? 'background:var(--route-soft)' : ''}"><td><i style="display:inline-block;width:9px;height:9px;border-radius:50%;background:${col(r.name)};margin-right:6px"></i>${r.mine ? raw('<b>Lựa chọn của bạn</b>') : r.name}</td>
        <td class="code" style="font-size:12px">${r.codes.join(' ')}</td>
        <td style="text-align:right;white-space:nowrap"><span class="barcell" style="display:inline-block;width:60px;height:6px;background:var(--line);border-radius:3px;vertical-align:middle;margin-right:6px"><i style="display:block;height:100%;width:${(r.final / mx * 100).toFixed(0)}%;border-radius:3px"></i></span><b>${fmt(r.final, 1)}</b></td>
        <td style="text-align:right">${r.mine ? '–' : r.seconds != null ? fmt(r.seconds, 0) + ' s' : '~0 s'}</td></tr>`).join(''))}
      </tbody></table>
      <p class="note">CELF và CC-CELF+ chọn bằng chính mô phỏng SEIR; CC-CELF+ chỉ đánh giá các ứng viên theo cộng đồng + lấy mẫu nên nhanh hơn nhiều. RIS chỉ chạy được trên mô hình IC thay thế, nên chọn các sân bay rìa mạng – ít lan trong mô hình dịch thật.</p>`;
    const ser = rows.map((r) => ({ name: r.mine ? 'Bạn' : r.name.replace(' (đề xuất)', '*'), color: col(r.name), width: r.mine ? 3 : 1.8, dash: r.mine ? null : '5 3',
      points: r.curve.map((v, i) => [i, v]) }));
    $('#eChart', ctx.panel).innerHTML = html`<h3>Số ổ dịch theo ngày</h3>${raw(lineChart({ series: ser, xLabel: 'Ngày', yLabel: 'Số sân bay có ổ dịch', w: 400, h: 240 }))}`;
    st.day = res.days;
    $('#eDay', ctx.panel).innerHTML = html`<div class="field"><label for="eD">Bản đồ theo ngày: <b id="eDv">${res.days}</b></label>
      <input id="eD" type="range" min="0" max="${res.days}" step="1" value="${res.days}"></div>
      <div class="btns"><button class="btn ghost sm" id="ePlay" type="button">▶ Phát diễn biến</button></div>`;
    const slider = $('#eD', ctx.panel);
    const setDay = (d) => { st.day = d; slider.value = d; $('#eDv', ctx.panel).textContent = d; drawMap(res, d); };
    slider.addEventListener('input', () => setDay(+slider.value));
    $('#ePlay', ctx.panel).addEventListener('click', async () => {
      for (let d = 0; d <= res.days; d++) { if (ctx.stale() || last !== res) return; setDay(d); await new Promise((r) => setTimeout(r, 180)); }
    });
    $('#eTop', ctx.panel).innerHTML = html`<h3>Sân bay có ổ dịch sớm nhất <small>${fmtInt(res.nodes.length)} sân bay có xác suất ≥ 2%</small></h3>
      <div class="chips">${raw(res.nodes.filter((r) => !res.seeds.includes(r.code)).sort((a, b) => a.day - b.day).slice(0, 16)
        .map((r) => html`<a class="chip" href="#/airport/${esc(r.code)}" title="xác suất ${fmt(r.p * 100, 0)}%"><b>${r.code}</b>ngày ${fmt(r.day, 0)}</a>`).join(''))}</div>`;
    drawMap(res, null);
  };

  autocomplete($('#eSeed', ctx.panel), (a) => {
    if (st.seeds.includes(a.code)) return;
    if (st.seeds.length >= 5) { ctx.toast('Tối đa 5 sân bay', true); return; }
    st.seeds.push(a.code); drawChips();
  });
  $('#eChips', ctx.panel).addEventListener('click', (e) => {
    const b = e.target.closest('[data-c]'); if (!b) return;
    st.seeds = st.seeds.filter((c) => c !== b.dataset.c); drawChips();
  });
  $('#ePre', ctx.panel).addEventListener('click', (e) => {
    const b = e.target.closest('[data-p]'); if (!b) return;
    st.seeds = presets[b.dataset.p].codes.slice(0, 5); drawChips(); run();
  });
  const dS = $('#eDays', ctx.panel), rS = $('#eR0', ctx.panel);
  dS.addEventListener('input', () => { $('#eDaysV', ctx.panel).textContent = dS.value; });
  rS.addEventListener('input', () => { $('#eR0V', ctx.panel).textContent = fmt(+rS.value, 1); });
  const reparam = async () => { st.days = +dS.value; st.r0 = +rS.value; presets = {}; await loadPresets(); run(); };
  dS.addEventListener('change', reparam); rS.addEventListener('change', reparam);
  $('#eRun', ctx.panel).addEventListener('click', run);
  // ---- Kịch bản: dịch từ nước ngoài lan vào Việt Nam (tính sẵn trên mạng ghép OpenSky + ACV, mục 12.2.4)
  const WAVE = (a) => (['HAN', 'SGN'].includes(a) ? 1 : ['DAD', 'PQC', 'CXR'].includes(a) ? 2 : 3);
  const WCOL = { 1: '--warn', 2: '--amber', 3: '--sky' };
  const drawImport = async () => {
    let iv;
    try { iv = await fetch('/static/research/import_vn.json', { cache: 'no-cache' }).then((r) => r.json()); } catch { return; }
    if (ctx.stale()) return;
    const box = $('#eImp', ctx.panel);
    const names = Object.keys(iv.kich_ban);
    let cur = names.includes('ORD + LHR') ? 'ORD + LHR' : names[0];
    const paint = (withMap) => {
      const k = iv.kich_ban[cur]; const sb = k.san_bay;
      const rows = Object.entries(sb).sort((a, b) => (a[1].ngay_TB ?? 99) - (b[1].ngay_TB ?? 99));
      const d0 = rows[0][1].ngay_TB;
      box.innerHTML = html`<h3>Dịch từ nước ngoài lan vào Việt Nam <small>mạng ghép OpenSky + ACV · ${iv.setup.R} lần mô phỏng · không can thiệp</small></h3>
        <div class="btns" id="eImpBtns">${raw(names.map((n) => html`<button class="btn ${n === cur ? '' : 'ghost'} sm" data-k="${n}" type="button">${n}</button>`).join(''))}</div>
        <p class="msg info">Ổ dịch đầu tiên ở Việt Nam sau khoảng <b>${fmt(k.ngay_dau_tien_TB, 0)} ngày</b>; cửa ngõ đầu tiên (có thể cùng ngày): ${raw(Object.entries(k.cua_ngo).slice(0, 4).map(([a, v]) => html`<b>${a}</b> ${fmt(v * 100, 0)}%`).join(', '))}.</p>
        <table class="tbl"><thead><tr><th>Sân bay</th><th>Đợt</th><th style="text-align:right">Ngày có ổ dịch</th><th style="text-align:right">Sau cửa ngõ</th></tr></thead><tbody>
        ${raw(rows.map(([a, v]) => html`<tr><td class="code"><a href="#/airport/${a}">${a}</a></td>
          <td><i style="display:inline-block;width:9px;height:9px;border-radius:50%;background:var(${WCOL[WAVE(a)]});margin-right:6px"></i>${['', 'Cửa ngõ', 'Quốc tế du lịch', 'Chỉ nội địa'][WAVE(a)]}</td>
          <td style="text-align:right">${v.ngay_TB == null ? '–' : fmt(v.ngay_TB, 1)}</td><td style="text-align:right">${v.ngay_TB == null ? '–' : '+' + fmt(v.ngay_TB - d0, 0)}</td></tr>`).join(''))}
        </tbody></table>
        <p class="note">Sân bay chỉ bay nội địa chỉ bị lây qua HAN và SGN – khoảng 1–2 tuần sau cửa ngõ. Bấm một kịch bản để tô bản đồ (cần bộ dữ liệu <b>Việt Nam – quốc tế</b>).</p>`;
      if (withMap && [...rows].some(([a]) => M.node(a))) {
        const span = Math.max(1, rows[rows.length - 1][1].ngay_TB - d0);
        M.reset(); M.heat(new Map(rows.filter(([, v]) => v.ngay_TB != null).map(([a, v]) => [a, 1 - (v.ngay_TB - d0) / span * 0.85])));
        rows.slice(0, 5).forEach(([a]) => M.label(a, a));
        M.setLegendExtra(html`<span class="ttl">Màu đậm = có ổ dịch sớm (kịch bản ${cur})</span>`);
      }
      $('#eImpBtns', ctx.panel).addEventListener('click', (e) => { const b = e.target.closest('[data-k]'); if (b) { cur = b.dataset.k; paint(true); } });
    };
    paint();
  };

  drawChips();
  M.world();
  drawImport();
  await loadPresets();
  if (!ctx.stale() && st.seeds.length) run();
}
