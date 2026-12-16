// So sánh các mạng: toàn cầu ↔ nội địa Việt Nam ↔ 4 mùa (phân tích theo thời gian).
import { barChart, groupedBars, hbars, lineChart } from '../charts.js';
import { $$, cssVar, fmt, fmtInt, html, mix, pct, raw } from '../util.js';

// Sân bay quân sự / phụ bị OpenSky gán nhầm thay cho sân bay dân dụng bên cạnh
const MISASSIGNED = { QPG: 'Paya Lebar (cạnh Changi – SIN)', LPAR: 'Alverca (cạnh Lisbon – LIS)', LPMT: 'Montijo (cạnh Lisbon – LIS)' };

const ROWS = [
  ['Dữ liệu', null],
  ['Nguồn', (r) => r.source],
  ['Bản ghi thô', (r) => fmtInt(r.raw_records)],
  ['Chuyến sau làm sạch', (r) => fmtInt(r.clean_flights)],
  ['Quy mô', null],
  ['Sân bay (nút)', (r) => fmtInt(r.airports)],
  ['Tuyến (cạnh vô hướng)', (r) => fmtInt(r.routes)],
  ['Hãng bay', (r) => fmtInt(r.airlines)],
  ['Bậc trung bình', (r) => fmt(r.avg_degree, 2)],
  ['Cấu trúc toàn mạng', null],
  ['Mật độ', (r) => fmt(r.density, 4)],
  ['Độ dài đường đi TB', (r) => fmt(r.avg_path_length, 3)],
  ['Đường kính', (r) => r.diameter],
  ['Phân cụm TB', (r) => fmt(r.avg_clustering, 3)],
  ['Phân cụm / ngẫu nhiên', (r) => '×' + fmt(r.avg_clustering / r.random_clustering, 1)],
  ['Assortativity', (r) => fmt(r.assortativity, 3)],
  ['Tương hỗ (reciprocity)', (r) => fmt(r.reciprocity, 3)],
  ['GCC', (r) => pct(r.gcc_ratio)],
  ['Cộng đồng (Louvain)', null],
  ['Modularity Q', (r) => fmt(r.modularity, 3)],
  ['Số cộng đồng', (r) => r.n_communities],
  ['Sân bay trung tâm', null],
  ['Top Degree', (r) => r.top_degree.join(', ')],
  ['Top Betweenness', (r) => r.top_betweenness.join(', ')],
  ['Top PageRank', (r) => r.top_pagerank.join(', ')],
];

function heat(jac, labels, dec = 3) {
  const lo = cssVar('--panel2'), hi = cssVar('--c0');
  const vals = labels.flatMap((a) => labels.filter((b) => b !== a).map((b) => jac[a][b]));
  const mn = Math.min(...vals), mx = Math.max(...vals);
  const cells = [html`<div class="h"></div>`, ...labels.map((l) => html`<div class="h">${l}</div>`)];
  for (const a of labels) {
    cells.push(html`<div class="h">${a}</div>`);
    for (const b of labels) {
      const v = jac[a][b], t = a === b ? 1 : (v - mn) / (mx - mn || 1);
      const bg = a === b ? cssVar('--ink3') : mix(lo, hi, 0.25 + 0.75 * t);
      cells.push(html`<div style="background:${bg};color:${t > 0.55 || a === b ? '#fff' : 'var(--ink)'}" title="Jaccard ${a} – ${b}">${fmt(v, dec)}</div>`);
    }
  }
  return `<div class="heat" style="grid-template-columns:70px repeat(${labels.length},1fr)">${cells.join('')}</div>`;
}

export async function renderCompare(ctx) {
  ctx.setWide(true);
  ctx.board.innerHTML = '<div class="board-inner"><div class="sk" style="height:40px;width:40%"></div><div class="sk" style="height:300px"></div></div>';
  const d = await ctx.api.compare();
  if (ctx.stale()) return;
  const rows = d.rows;
  const world = rows.find((r) => r.key === 'world');
  const vn = rows.find((r) => r.key === 'vn');
  let seasons = rows.filter((r) => r.season);
  // Bảng trên chỉ nạp vài tháng làm bộ dữ liệu riêng; phần theo thời gian dùng đủ 10 tháng
  // để khớp với dữ liệu so sánh (Jaccard, thứ hạng hub) và Chương 9 của báo cáo.
  if (d.months?.length > seasons.length) seasons = d.months;
  const S = d.season;
  const cur = ctx.dataset?.key;

  // ---------- bảng tổng hợp
  const table = html`<div class="tblwrap"><table class="tbl cmp-tbl"><thead><tr><th class="k">Chỉ số</th>
    ${rows.map((r) => raw(html`<th class="r"><a href="#/overview" data-ds="${r.key}" title="Mở bộ dữ liệu này" class="${r.key === cur ? 'hl' : ''}">${r.short}</a></th>`))}</tr></thead>
    <tbody>${ROWS.map(([label, f]) => raw(f
      ? html`<tr style="cursor:default"><td class="k">${label}</td>${rows.map((r) => raw(html`<td class="r">${f(r)}</td>`))}</tr>`
      : html`<tr class="grp"><td colspan="${rows.length + 1}">${label}</td></tr>`))}</tbody></table></div>`;

  // ---------- theo mùa
  let seasonHtml = '';
  if (seasons.length >= 2 && S) {
    const many = seasons.length > 4;                    // theo tháng: nhãn gọn, bố cục 1 cột
    const labs = seasons.map((r) => (many ? r.short.split(' · ')[0] : r.short));
    const MO = many ? d.monthly : null;
    const weekendDots = MO?.thu_ngay_lay_mau ? Object.entries(MO.thu_ngay_lay_mau).filter(([, t]) => t === 'T7' || t === 'CN').map(([k]) => k) : [];
    const first = seasons[0], peak = seasons.reduce((a, b) => (b.routes > a.routes ? b : a));
    const dRoutes = peak.routes / first.routes - 1, dAirports = peak.airports / first.airports - 1;
    const dots = S.dots;
    const short = Object.fromEntries(seasons.map((r, i) => [r.date, many ? r.short.replace(' · ', ' – ') : labs[i]]));
    const jl = Object.fromEntries(seasons.map((r, i) => [r.date, labs[i]]));
    const jac = Object.fromEntries(dots.map((a) => [jl[a], Object.fromEntries(dots.map((b) => [jl[b], S.route_jaccard[a][b]]))]));
    const pairs = dots.flatMap((a, i) => dots.slice(i + 1).map((b) => [a, b, S.route_jaccard[a][b]]));
    const minP = pairs.reduce((x, y) => (y[2] < x[2] ? y : x)), maxP = pairs.reduce((x, y) => (y[2] > x[2] ? y : x));
    const lastRank = (rr) => rr[rr.length - 1] ?? 99;   // hub vắng mặt ở đợt cuối xếp xuống dưới
    const hubs = Object.entries(S.hub_degree_rank).sort((a, b) => lastRank(a[1]) - lastRank(b[1]));
    const xy = (key, scale = 1) => seasons.map((r, i) => [i, r[key] * scale]);
    const xf = (v) => labs[v] ?? '';

    seasonHtml = html`
    <h2 style="margin:22px 0 4px;font-size:22px">Mạng thay đổi theo ${seasons.length > 4 ? 'tháng' : 'mùa'}</h2>
    <p class="sub" style="margin:0 0 12px">${seasons.length} đợt, mỗi đợt là một ngày đại diện (OpenSky: 12 khung /flights/all + 20 hub). Cùng quy trình làm sạch 7 bước.</p>
    <div class="grid2">
      <section class="card">
        <h3>Quy mô mạng theo ${seasons.length > 4 ? 'tháng' : 'mùa'}</h3>
        <p class="sub">Đông nhất: ${peak.short} – +${pct(dRoutes)} tuyến, +${pct(dAirports)} sân bay so với ${first.short}</p>
        ${raw(groupedBars({ labels: labs, series: [
          { name: 'Số tuyến', color: cssVar('--c0'), values: seasons.map((r) => r.routes) },
          { name: 'Số sân bay', color: cssVar('--c1'), values: seasons.map((r) => r.airports) },
        ], w: 520, h: 250 }))}
      </section>
      <section class="card">
        <h3>Chỉ số cấu trúc theo ${seasons.length > 4 ? 'tháng' : 'mùa'}</h3>
        <p class="sub">Modularity và độ dài đường đi gần như không đổi → lõi mạng ổn định</p>
        ${raw(lineChart({ series: [
          { name: 'Modularity Q', points: xy('modularity'), color: cssVar('--c6') },
          { name: 'Phân cụm TB', points: xy('avg_clustering'), color: cssVar('--c2') },
          { name: 'Mật độ × 100', points: xy('density', 100), color: cssVar('--route') },
          { name: 'Độ dài đường đi TB ÷ 10', points: xy('avg_path_length', 0.1), color: cssVar('--c3'), dash: '4 3' },
        ], xFmt: xf, yFmt: (v) => fmt(v, 1), yMin: 0, yMax: 1, w: 520, h: 250 }))}
      </section>
    </div>
    ${MO ? raw(html`<div class="grid2">
      <section class="card">
        <h3>Trung bình theo mùa</h3>
        <p class="sub">Gộp các tháng cùng mùa (Đông: 1–2, Xuân: 3–5, Hè: 6–8, Thu: 9–10)</p>
        <table class="tbl"><thead><tr><th>Mùa</th><th class="r">Chuyến</th><th class="r">Tuyến</th><th class="r">Sân bay</th><th class="r">Q</th><th class="r">Cộng đồng</th></tr></thead>
        <tbody>${['Đông', 'Xuân', 'Hè', 'Thu'].filter((m) => MO.trung_binh_theo_mua[m]).map((m) => { const x = MO.trung_binh_theo_mua[m];
          return raw(html`<tr style="cursor:default"><td>${m}</td><td class="r">${fmtInt(x.chuyen)}</td><td class="r">${fmtInt(x.tuyen)}</td><td class="r">${fmtInt(x.san_bay)}</td><td class="r">${fmt(x.Q_louvain, 3)}</td><td class="r">${fmt(x.so_cong_dong, 1)}</td></tr>`); })}</tbody></table>
      </section>
      <section class="card">
        <h3>Nhận xét theo tháng</h3>
        <p class="insight">Nhiều tuyến nhất: <b>${short[MO.cao_diem.tuyen]}</b>; ít nhất: <b>${short[MO.thap_diem.tuyen]}</b> – biên độ <b>${fmt(MO['bien_do_%'].tuyen, 1)}%</b> số tuyến, ${fmt(MO['bien_do_%'].chuyen, 1)}% số chuyến.</p>
        <p class="insight">Hai tháng liên tiếp giống nhau trung bình <b>${fmt(MO.jaccard_TB_lien_tiep, 3)}</b> (Jaccard); <b>${fmtInt(MO.tuyen_moi_thang)}</b> tuyến (${pct(MO.tuyen_moi_thang / MO.tuyen_bat_ky_thang)}) bay mọi tháng, còn ${fmt(MO['tuyen_chi_1_thang_%'], 1)}% tuyến chỉ xuất hiện đúng 1 tháng.</p>
        ${weekendDots.length ? raw(html`<p class="insight">Lưu ý: ngày lấy mẫu của ${weekendDots.map((x) => short[x]).join(', ')} rơi vào <b>cuối tuần</b> nên số chuyến thấp hơn xu hướng mùa – hiệu ứng ngày trong tuần lớn ngang hiệu ứng mùa.</p>`) : ''}
      </section>
    </div>`) : ''}
    <div class="${many ? '' : 'grid3'}" style="${many ? 'display:grid;gap:16px' : ''}">
      <section class="card">
        <h3>Độ giống tập tuyến (Jaccard)</h3>
        <p class="sub">${fmtInt(S.routes_every_dot)} / ${fmtInt(S.routes_any_dot)} tuyến (${pct(S.routes_every_dot / S.routes_any_dot)}) có mặt ở mọi đợt</p>
        ${raw(heat(jac, labs, many ? 2 : 3))}
        <p class="insight">Khác nhau nhất: <b>${short[minP[0]]} ↔ ${short[minP[1]]}</b> (${fmt(minP[2], 3)}); giống nhau nhất: <b>${short[maxP[0]]} ↔ ${short[maxP[1]]}</b> (${fmt(maxP[2], 3)}).</p>
      </section>
      <section class="card">
        <h3>Thứ hạng hub theo Degree</h3>
        <p class="sub">Xanh: tăng hạng so với đợt trước · đỏ: giảm hạng</p>
        <table class="tbl rank-tbl"><thead><tr><th>Hub</th>${labs.map((l) => raw(html`<th class="c">${l}</th>`))}</tr></thead>
        <tbody>${hubs.map(([h, rr]) => raw(html`<tr data-code="${h}"><td class="code">${h}</td>${rr.map((r, i) => {
          const prev = i ? rr[i - 1] : null;
          const cls = prev == null || r == null || prev == null ? '' : r < prev ? 'up' : r > prev ? 'down' : '';
          return raw(html`<td class="c ${cls}">${r ?? '–'}</td>`);
        })}</tr>`))}</tbody></table>
      </section>
      <section class="card">
        <h3>Tuyến chỉ xuất hiện ở một đợt</h3>
        <p class="sub">Top theo số chuyến trong ngày lấy mẫu</p>
        <div style="${many ? 'columns:4 220px;column-gap:24px' : ''}">${raw(dots.map((dt) => html`<div style="break-inside:avoid"><h4 style="margin:10px 0 2px;font-size:14px">${short[dt]}</h4><ul class="slist">${(S.seasonal_only_routes_top[dt] || []).slice(0, many ? 3 : 5).map(([r, n]) => {
          const bad = r.split(' – ').find((c) => MISASSIGNED[c]);
          return raw(html`<li><span><b>${r}</b>${bad ? raw(html`<span class="flag" title="${MISASSIGNED[bad]}">gán nhầm sân bay</span>`) : ''}</span><span>${n}</span></li>`);
        })}</ul></div>`).join(''))}</div>
      </section>
    </div>`;
  }

  // ---------- toàn cầu vs Việt Nam
  let vnHtml = '';
  if (world && vn) {
    const toPts = (arr) => (arr || []).map(([x, y]) => [x * 100, y * 100]);
    const after = (arr, k) => arr.find(([x]) => x * vn.airports >= k - 1e-9) || arr[arr.length - 1];
    const vnCut = after(vn.rob_degree, 2);
    const worldCut = world.rob_degree.reduce((best, p) => (Math.abs(p[0] - vnCut[0]) < Math.abs(best[0] - vnCut[0]) ? p : best));
    vnHtml = html`
    <h2 style="margin:22px 0 4px;font-size:22px">Mạng toàn cầu và mạng nội địa Việt Nam</h2>
    <p class="sub" style="margin:0 0 12px">Hai mạng chênh nhau khoảng 70 lần về số sân bay, gần 200 lần về số tuyến, nhưng được phân tích bằng cùng một bộ độ đo.</p>
    <div class="grid2">
      <section class="card">
        <h3>Độ bền khi tấn công theo Degree</h3>
        <p class="sub">% sân bay còn trong thành phần liên thông lớn nhất</p>
        ${raw(lineChart({ series: [
          { name: `Toàn cầu (${fmtInt(world.airports)} sân bay)`, points: toPts(world.rob_degree), color: cssVar('--c0') },
          { name: `Nội địa VN (${vn.airports} sân bay)`, points: toPts(vn.rob_degree), color: cssVar('--route') },
          { name: 'VN – ngẫu nhiên', points: toPts(vn.rob_random), color: cssVar('--ok'), dash: '4 3' },
        ], xLabel: '% sân bay bị loại', yLabel: '% còn trong GCC', yMin: 0, yMax: 100, hline: 50, xFmt: (v) => fmt(v, 0) + '%', w: 520, h: 250 }))}
      </section>
      <section class="card">
        <h3>Nhận xét</h3>
        <p class="insight">Mạng Việt Nam <b>dày gấp ${fmt(vn.density / world.density, 0)} lần</b> (mật độ ${fmt(vn.density, 3)} so với ${fmt(world.density, 4)}) và đi giữa hai sân bay bất kỳ chỉ mất <b>${fmt(vn.avg_path_length, 2)} chặng</b> (toàn cầu ${fmt(world.avg_path_length, 2)}).</p>
        <p class="insight">Cấu trúc <b>hai trục</b>: ${vn.top_degree.slice(0, 2).join(' và ')} nối với gần như mọi sân bay, nên assortativity rất âm (${fmt(vn.assortativity, 3)}) – sân bay nhỏ chỉ nối với hub.</p>
        <p class="insight">Modularity chỉ <b>${fmt(vn.modularity, 3)}</b> (toàn cầu ${fmt(world.modularity, 3)}): mạng nội địa gần như không chia cộng đồng rõ – mọi cụm đều đi qua HAN/SGN. Đây là lý do cần thêm các hướng phân tích khác ngoài phát hiện cộng đồng.</p>
        <p class="insight">Đóng 2 sân bay lớn nhất (${vn.top_degree.slice(0, 2).join(', ')}, tức ${pct(vnCut[0])} số sân bay) thì mạng nội địa chỉ còn <b>${pct(vnCut[1])}</b> sân bay liên thông. Mạng toàn cầu khi mất ${pct(worldCut[0])} hub còn <b>${pct(worldCut[1])}</b>: tính theo tỉ lệ, mạng toàn cầu vỡ nhanh hơn vì phụ thuộc vào ít hub trung chuyển liên vùng, còn các sân bay vừa của Việt Nam (DAD, CXR, PQC…) vẫn nối trực tiếp với nhau. Nhưng chỉ 2 sân bay đã gánh gần một nửa mạng nội địa.</p>
      </section>
    </div>`;
  }

  // ---------- nội địa VN theo ngày: ngày thường vs cuối tuần
  let dailyHtml = '';
  const V = d.vn_daily;
  if (V && V.days?.length >= 2) {
    const TH = ['T2', 'T3', 'T4', 'T5', 'T6', 'T7', 'CN'];
    const dd = V.days;
    const dl = dd.map((x) => `${x.ngay.slice(8, 10)}/${x.ngay.slice(5, 7)}`);   // màu cột đã cho biết ngày thường / cuối tuần
    const tb = V.trung_binh || {}, wd = tb['Ngày thường'], we = tb['Cuối tuần'];
    const ch = V['chenh_lech_%'] || {};
    const up = (V.tuyen_tang_cuoi_tuan || []).filter((r) => r.chenh > 0).slice(0, 5);
    const down = (V.tuyen_giam_cuoi_tuan || []).filter((r) => r.chenh < 0).slice(0, 5);
    const cell = (o, k, dec) => (o && o[k] != null ? fmt(o[k], dec) : '–');
    const ROWS2 = [['Chuyến bay / ngày', 'chuyen', 0], ['Chuyến HAN – SGN', 'chuyen_HAN_SGN', 0], ['Số tuyến', 'tuyen', 1],
      ['Mật độ', 'mat_do', 3], ['Độ dài đường đi TB', 'do_dai_duong_di_TB', 3], ['Phân cụm TB', 'phan_cum_TB', 3],
      ['Assortativity', 'assortativity', 3], ['Modularity Q', 'Q_louvain', 3], ['Tỉ lệ huỷ', 'ti_le_huy', 3]];
    dailyHtml = html`
    <h2 style="margin:22px 0 4px;font-size:22px">Mạng nội địa theo ngày: ngày thường và cuối tuần</h2>
    <p class="sub" style="margin:0 0 12px">${dd.length} ngày dữ liệu ACV đầy đủ, cùng tập ngày với phần phân tích chính (${V.so_ngay?.['Ngày thường'] || 0} ngày thường, ${V.so_ngay?.['Cuối tuần'] || 0} ngày cuối tuần) · ${V.tuyen_moi_ngay}/${V.tuyen_bat_ky_ngay} tuyến bay mọi ngày</p>
    <div class="grid2">
      <section class="card">
        <h3>Số chuyến nội địa mỗi ngày</h3>
        <p class="sub">Xanh: ngày thường · cam: cuối tuần</p>
        ${raw(barChart({ labels: dl, values: dd.map((x) => x.chuyen), color: dd.map((x) => (x.loai_ngay === 'Cuối tuần' ? cssVar('--c1') : cssVar('--c0'))), w: 520, h: 240 }))}
      </section>
      <section class="card">
        <h3>Trung bình theo loại ngày</h3>
        <table class="tbl"><thead><tr><th>Chỉ số</th><th class="r">Ngày thường</th><th class="r">Cuối tuần</th><th class="r">Chênh</th></tr></thead>
        <tbody>${ROWS2.map(([lab, k, dec]) => raw(html`<tr style="cursor:default"><td>${lab}</td><td class="r">${cell(wd, k, dec)}</td><td class="r">${cell(we, k, dec)}</td><td class="r">${ch[k] != null ? (ch[k] > 0 ? '+' : '') + fmt(ch[k], 1) + '%' : '–'}</td></tr>`))}</tbody></table>
        <p class="note">Tỉ lệ huỷ chỉ tính cho ngày đã được cào lại vào hôm sau (trạng thái cuối cùng).</p>
      </section>
    </div>
    ${up.length || down.length ? raw(html`<div class="grid2">
      <section class="card"><h3>Tuyến tăng chuyến vào cuối tuần</h3><p class="sub">Chuyến/ngày: cuối tuần − ngày thường</p>
        ${raw(hbars(up.map((r) => ({ label: r.tuyen, value: r.chenh, color: cssVar('--c1') })), (v) => '+' + fmt(v, 1)))}</section>
      <section class="card"><h3>Tuyến giảm chuyến vào cuối tuần</h3><p class="sub">Chuyến/ngày: cuối tuần − ngày thường</p>
        ${raw(hbars(down.map((r) => ({ label: r.tuyen, value: -r.chenh, color: cssVar('--c0') })), (v) => '−' + fmt(v, 1)))}</section>
    </div>`) : ''}`;
  }

  ctx.board.innerHTML = html`
  <div class="board-inner">
    <div class="bhead"><div>
      <p class="eyebrow">Phân tích so sánh</p>
      <h1>So sánh các mạng đường bay</h1>
      <p>${rows.length} bộ dữ liệu tự thu thập: mạng toàn cầu (OpenSky), mạng nội địa Việt Nam và Việt Nam – quốc tế (ACV), ${rows.filter((r) => r.season).length} tháng đại diện; phần theo thời gian dùng đủ ${seasons.length} tháng. Nhấp tên cột để mở bộ dữ liệu đó.</p>
    </div></div>
    <section class="card">${raw(table)}</section>
    ${raw(seasonHtml)}
    ${raw(vnHtml)}
    ${raw(dailyHtml)}
  </div>`;

  $$('[data-ds]', ctx.board).forEach((a) => a.addEventListener('click', (e) => {
    e.preventDefault();
    const sel = document.getElementById('dsSelect');
    sel.value = a.dataset.ds;
    sel.dispatchEvent(new Event('change'));
    setTimeout(() => ctx.go('#/overview'), 0);
  }));
  $$('.rank-tbl tr[data-code]', ctx.board).forEach((tr) => tr.addEventListener('click', () => ctx.go(`#/airport/${tr.dataset.code}`)));
}
