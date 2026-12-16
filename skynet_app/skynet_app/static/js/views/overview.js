// Tổng quan: bảng điều khiển các chỉ số toàn mạng (dùng toàn màn hình).
import { barChart, hbars, lineChart } from '../charts.js';
import { commColor, cssVar, fmt, fmtInt, html, pct, raw } from '../util.js';
import { svgMap, geoData } from '../map.js';
import { mount as mount3d } from '../globe3d.js';

const STEP_EXT = ['Bỏ bản ghi trùng lặp', 'Bỏ chuyến thiếu sân bay đi/đến', 'Bỏ chuyến đi = đến', 'Bỏ chuyến cách sân bay > 20 km',
  'Bỏ thời gian bay < 15 phút hoặc > 20 giờ', 'Giữ sân bay nhỏ, vừa, lớn', 'Giữ mọi loại chuyến (hãng + hàng không chung)', 'Lõi 2-core của thành phần liên thông lớn nhất'];
const STEP_VI = [
  'Loại bản ghi trùng lặp (icao24 + firstSeen)',
  'Loại chuyến thiếu sân bay đi/đến',
  'Loại chuyến có sân bay đi = đến',
  'Loại chuyến cách sân bay > 20 km',
  'Loại chuyến < 15 phút hoặc > 20 giờ',
  'Chỉ giữ sân bay cỡ trung bình / lớn',
  'Chỉ giữ chuyến thương mại (callsign hãng)',
];
const STEP_ACV = [
  'Loại bản ghi trùng (cào lặp lại; cùng chuyến ở 2 sân bay)',
  'Loại bản ghi thiếu số hiệu / chặng bay / giờ bay',
  'Chỉ giữ chuyến thương mại (số hiệu IATA hợp lệ)',
  'Chỉ giữ chuyến nội địa (cả 2 đầu là sân bay Việt Nam)',
  'Ghép phía đi + phía đến thành một chuyến bay',
  'Loại chuyến bay bị huỷ',
  'Chỉ giữ ngày bay đầy đủ (bỏ ngày cào bị ngắt / thiếu)',
];
const STEP_INTL = [
  'Loại bản ghi trùng (cào lặp lại)',
  'Loại bản ghi thiếu số hiệu / chặng bay / giờ bay',
  'Chỉ giữ chuyến thương mại (số hiệu IATA hợp lệ)',
  'Ánh xạ 2 đầu chặng bay ra mã sân bay (VN + nước ngoài)',
  'Tách chuyến quốc tế (1 đầu VN, 1 đầu nước ngoài)',
  'Gộp thành chuyến bay duy nhất',
  'Bỏ chuyến huỷ và ngày không đầy đủ',
];
const pctVi = (v) => fmt(v * 100, 1) + '%';

export function renderOverview(ctx) {
  ctx.setWide(true);
  const m = ctx.meta, k = m.kpi;
  const ddist = Object.entries(m.degree_dist).map(([d, c]) => [+d, c]).filter(([d]) => d > 0);
  const ph = Object.entries(m.path_hist).map(([d, c]) => [+d, c]);
  const totalPairs = ph.reduce((s, [, c]) => s + c, 0);
  const rob = m.robustness;
  const toPts = (arr) => arr.map(([x, y]) => [x * 100, y * 100]);
  const comms = m.communities.slice(0, 9);
  const steps = m.cleaning;
  const maxBefore = steps[0].before;

  const algos = [
    ['Louvain', k.n_communities, k.modularity],
    ['Label Propagation', k.lpa_n, k.modularity_lpa],
    ['Greedy (CNM)', k.greedy_n, k.modularity_greedy],
  ];
  const best = Math.max(...algos.map((a) => a[2]));
  const ds = m.dataset || {};
  const isVN = ds.scope === 'vn';
  const isIntl = ds.scope === 'vnintl';
  const STEPS = isVN ? STEP_ACV : isIntl ? STEP_INTL : ds.key === 'ext' ? STEP_EXT : STEP_VI;
  const [fa, fb] = ds.featured || ['HAN', 'JFK'];
  const title = isIntl ? 'Hàng không Việt Nam kết nối thế giới' : isVN ? 'Mạng đường bay nội địa Việt Nam'
    : ds.season ? `Mạng đường bay toàn cầu – mùa ${ds.season.toLowerCase()}` : 'Mạng lưới đường bay thế giới';
  const src = isIntl
    ? html`Lịch bay ACV ${ds.period_text} (${ds.days} ngày): ${fmtInt(m.extra?.vn_intl?.dom_flights)} chuyến nội địa + ${fmtInt(m.extra?.vn_intl?.intl_flights)} chuyến quốc tế tới ${m.extra?.vn_intl?.foreign_airports} sân bay của ${m.extra?.vn_intl?.countries} quốc gia. Đây là cầu nối giữa mạng nội địa và mạng toàn cầu.`
    : isVN
    ? html`Lịch bay chính thức của Tổng công ty Cảng hàng không Việt Nam (ACV, <code>acv.vn/api/proxy</code>), ngày bay ${ds.period_text} (${ds.days} ngày đầy đủ${ds.missing?.length ? ', thiếu ' + ds.missing.join(', ') : ''}); làm sạch qua ${steps.length} bước, chỉ giữ chuyến có cả hai đầu là sân bay Việt Nam.`
    : html`Dữ liệu thu thập qua OpenSky Network REST API từ ${k.period[0].slice(0, 10)} đến ${k.period[1].slice(0, 10)} (UTC), làm sạch qua ${steps.length} bước, mô hình hoá thành đồ thị có hướng: mỗi nút là một sân bay, mỗi cạnh là một tuyến có chuyến bay thực tế.`;
  const vs = isVN ? m.extra?.vn_summary : null;
  const gi = isIntl ? m.extra?.vn_intl : null;
  const bw = gi?.bridge_world;

  ctx.board.innerHTML = html`
  <div class="board-inner">
    <div class="bhead">
      <div>
        <p class="eyebrow">Đồ án Phân tích mạng xã hội · ${ds.source || 'OpenSky Network'}</p>
        <div class="bpass">
          <div><span class="plane">✈</span><div><span>Bộ dữ liệu</span><b>${ds.short || ds.label || ''}</b></div></div>
          <div><span>Ngày bay</span><b>${ds.period_text || ''}</b></div>
          <div><span>Ngày cào API</span><b>${ds.crawl_text || '–'}</b></div>
          <div><span>Nguồn API</span><b>${ds.api || ds.source || ''}</b></div>
          <div><span>Số ngày</span><b>${ds.days || ''}</b></div>
        </div>
        <h1>${title}</h1>
        <p>${raw(src)}</p>
      </div>
      <div class="btns">
        <a class="btn" href="#/route/${fa}/${fb}">Thử tìm đường ${fa} → ${fb}</a>
        <a class="btn ghost" href="#/airport/${fa}">Hồ sơ sân bay ${fa}</a>
        <a class="btn ghost" href="#/compare">So sánh các mạng</a>
      </div>
    </div>

    <dl class="kpi-row">
      <div class="kcard"><dt>Bản ghi thu thập</dt><dd>${fmtInt(k.raw_records)}</dd><small>→ ${fmtInt(k.clean_flights)} chuyến sạch</small></div>
      <div class="kcard"><dt>Sân bay (nút)</dt><dd>${fmtInt(k.airports)}</dd><small>GCC: ${fmtInt(k.gcc_size)} (${pct(k.gcc_ratio)})</small></div>
      <div class="kcard"><dt>Tuyến (cạnh vô hướng)</dt><dd>${fmtInt(k.routes)}</dd><small>${fmtInt(k.directed_routes)} cạnh có hướng</small></div>
      <div class="kcard"><dt>Mật độ</dt><dd>${fmt(k.density, 4)}</dd><small>bậc trung bình ${fmt(k.avg_degree, 1)}</small></div>
      <div class="kcard"><dt>Độ dài đường đi TB</dt><dd>${fmt(k.avg_path_length, 2)}</dd><small>ngẫu nhiên ≈ ${fmt(k.random_apl, 2)} · đường kính ${k.diameter}</small></div>
      <div class="kcard"><dt>Hệ số phân cụm TB</dt><dd>${fmt(k.avg_clustering, 3)}</dd><small><b>gấp ${fmt(k.avg_clustering / k.random_clustering, 0)} lần</b> mạng ngẫu nhiên</small></div>
      <div class="kcard"><dt>Modularity (Louvain)</dt><dd>${fmt(k.modularity, 3)}</dd><small>${k.n_communities} cộng đồng</small></div>
      <div class="kcard"><dt>Số mũ luật lũy thừa α</dt><dd>${fmt(k.powerlaw_alpha, 2)}</dd><small>k_min = ${k.powerlaw_kmin} · assortativity ${fmt(k.assortativity, 3)}</small></div>
    </dl>

    <section class="card ovmap-card">
      <h3>Bản đồ mạng đường bay</h3>
      <p class="sub">${fmtInt(k.airports)} sân bay theo toạ độ thật · màu = cộng đồng Louvain · cỡ chấm = số điểm bay thẳng · đường = ${isVN ? 'mọi tuyến' : 'các tuyến đông chuyến nhất'}</p>
      <div class="maptabs" role="group" aria-label="Kiểu bản đồ"><button type="button" data-mode="3d">Bản đồ 3D</button><button type="button" data-mode="2d">Bản đồ 2D</button></div>
      <div class="ov3d" id="ov3d"></div>
      <div id="ov2d">${raw(svgMap())}
      <div class="ovmap-legend">${raw(comms.slice(0, 8).map((c) => html`<span><i style="background:${commColor(c.id)}"></i>${c.name}</span>`).join(''))}</div></div>
    </section>

    <div class="grid2">
      <section class="card">
        <h3>Quy trình làm sạch dữ liệu</h3>
        <p class="sub">Số bản ghi còn lại sau mỗi bước (phần gạch đỏ là số bị loại)</p>
        <div class="funnel">
          <div class="fstep"><span><b>Dữ liệu thô</b> (${fmtInt(steps[0].before)})</span><span class="bar"><i style="width:100%"></i></span><span class="v">${fmtInt(steps[0].before)}</span></div>
          ${steps.map((s, i) => raw(html`<div class="fstep" title="${s.note || ''}"><span>${i + 1}. ${STEPS[i] || s.step}</span>
            <span class="bar"><i style="width:${(s.after / maxBefore) * 100}%"></i><s style="left:${(s.after / maxBefore) * 100}%;width:${(s.removed / maxBefore) * 100}%"></s></span>
            <span class="v">${fmtInt(s.after)}<small>−${fmtInt(s.removed)}</small></span></div>`))}
        </div>
      </section>
      <section class="card">
        <h3>Phân phối bậc (thang log–log)</h3>
        <p class="sub">${isIntl ? 'Mạng hình sao: vài sân bay Việt Nam nối tới hàng trăm điểm nước ngoài chỉ có 1 kết nối' : isVN ? 'Mạng nhỏ (ít sân bay): 2 hub HAN, SGN nối gần như mọi nơi, phần lớn sân bay chỉ nối vài điểm → cấu trúc hub-and-spoke' : 'Đuôi dài: rất nhiều sân bay ít kết nối, rất ít hub cực lớn → mạng phi tỉ lệ'}</p>
        ${raw(lineChart({ series: [{ points: ddist, color: cssVar('--c0'), dots: true, r: 2.6 }], logX: true, logY: true,
          xLabel: 'Bậc k (số điểm bay thẳng)', yLabel: 'Số sân bay', xFmt: (v) => fmtInt(v), yFmt: (v) => fmtInt(v), yMin: 1 }))}
      </section>
    </div>

    <div class="grid3">
      <section class="card">
        <h3>Phân phối độ dài đường đi</h3>
        <p class="sub">${pct((ph.filter(([d]) => d <= 4).reduce((s, [, c]) => s + c, 0)) / totalPairs)} cặp sân bay nối được trong ≤ 4 chặng</p>
        ${raw(barChart({ labels: ph.map(([d]) => d), values: ph.map(([, c]) => c / totalPairs * 100), color: cssVar('--c0'),
          xLabel: 'Số chặng', yLabel: '% cặp sân bay', yFmt: (v) => fmt(v, 0), valueLabels: false, w: 380, h: 250 }))}
      </section>
      <section class="card">
        <h3>Quy mô cộng đồng</h3>
        <p class="sub">Louvain, Q = ${fmt(k.modularity, 3)}</p>
        ${raw(hbars(comms.map((c) => ({ label: c.name, value: c.size, color: commColor(c.id) }))))}
      </section>
      <section class="card">
        <h3>Hãng bay nhiều chuyến nhất</h3>
        <p class="sub">${fmtInt(k.airlines)} hãng trong dữ liệu sạch</p>
        ${raw(hbars(m.top_airlines.slice(0, 9).map((a) => ({ label: a.name, value: a.flights, color: cssVar('--c6') }))))}
      </section>
    </div>

    ${gi ? raw(html`<div class="grid2">
      <section class="card">
        <h3>Nội địa và quốc tế tại từng sân bay</h3>
        <p class="sub">Tỉ lệ chuyến quốc tế (đi + đến) · cả nước ${pctVi(gi.intl_share)} chuyến là quốc tế</p>
        ${raw(hbars(gi.airports.filter((a) => a.chuyen_quoc_te > 0).map((a) => ({
          label: `${a.san_bay} (${fmtInt(a.chuyen_quoc_te)} QT)`, value: a.ti_le_quoc_te * 100,
          color: cssVar('--c1') })), (v) => fmt(v, 0) + '%'))}
        <p class="note">${gi.airports.filter((a) => !a.chuyen_quoc_te).length} sân bay còn lại chỉ bay nội địa.</p>
      </section>
      <section class="card">
        <h3>Cửa ngõ quốc tế của Việt Nam</h3>
        <p class="sub">Sân bay nước ngoài có nhiều chuyến tới Việt Nam nhất (${ds.days} ngày)</p>
        ${raw(hbars(Object.entries(gi.top_gateways).slice(0, 10).map(([c, n]) => ({ label: c, value: n, color: cssVar('--c6') }))))}
      </section>
    </div>
    <div class="grid2">
      <section class="card">
        <h3>Chuyến quốc tế theo khu vực</h3>
        <p class="sub">Đông Bắc Á và Đông Nam Á chiếm phần lớn</p>
        ${raw(hbars(Object.entries(gi.regions).map(([r, n]) => ({ label: r, value: n, color: cssVar('--c1') }))))}
      </section>
      ${bw && bw.combined_nodes ? raw(html`<section class="card">
        <h3>Gắn vào mạng toàn cầu (OpenSky)</h3>
        <p class="sub">Thay phần Việt Nam (OpenSky phủ sóng thưa) bằng dữ liệu ACV rồi chạy lại Louvain</p>
        <p>Mạng ghép: <b>${fmtInt(bw.combined_nodes)}</b> sân bay, <b>${fmtInt(bw.combined_edges)}</b> tuyến, Q = <b>${fmt(bw.modularity_combined, 3)}</b>, ${bw.n_communities} cộng đồng.
        ${bw.foreign_gateways_found_in_world}/${bw.foreign_gateways} sân bay nước ngoài nối với Việt Nam đã có sẵn trong mạng toàn cầu.</p>
        <p>Toàn bộ ${Object.keys(bw.vn_airports_community).length} sân bay Việt Nam rơi vào cộng đồng <b>${Object.values(bw.vn_airports_community)[0]}</b>
        (${bw.vn_main_community_size} sân bay), cùng ${bw.vn_main_community_top.filter((c) => !['HAN', 'SGN', 'PQC', 'CXR', 'DAD'].includes(c)).slice(0, 8).join(', ')}.</p>
        <p class="note">Không xếp hạng toàn cầu: dữ liệu Việt Nam (ACV) đầy đủ hơn nhiều so với các nước được OpenSky phủ sóng thưa, nên thứ hạng của HAN/SGN sẽ bị thổi phồng.</p>
      </section>`) : ''}
    </div>`) : ''}

    ${vs ? raw(html`<div class="grid2">
      <section class="card">
        <h3>Tỉ lệ huỷ chuyến theo hãng</h3>
        <p class="sub">Trên toàn bộ lịch bay ACV (cả quốc tế) · trung bình ${pctVi(vs.cancel_rate_total)}</p>
        ${raw(hbars(Object.entries(vs.cancel_rate_by_airline).filter(([, v]) => v > 0).sort((a, b) => b[1] - a[1])
          .map(([a, v]) => ({ label: a, value: v * 100, color: cssVar('--warn') })), (v) => fmt(v, 1) + '%'))}
        <p class="note">Nguồn: trường <code>trangThai</code> = "Đã huỷ chuyến" trong dữ liệu ACV.</p>
      </section>
      <section class="card">
        <h3>Đường bay quốc tế đông nhất qua cảng ACV</h3>
        <p class="sub">${fmtInt(vs.international_records)} bản ghi quốc tế được tách riêng, không đưa vào mạng nội địa</p>
        ${raw(hbars(vs.top_international_routes.slice(0, 8).map(([r, n]) => ({ label: r, value: n, color: cssVar('--c6') }))))}
      </section>
    </div>`) : ''}

    <div class="grid2">
      <section class="card">
        <h3>Độ bền mạng khi loại bỏ sân bay</h3>
        <p class="sub">Tỉ lệ sân bay còn trong thành phần liên thông lớn nhất</p>
        ${raw(lineChart({ series: [
          { name: 'Ngẫu nhiên', points: toPts(rob.random), color: cssVar('--ok') },
          { name: 'Theo Betweenness', points: toPts(rob.betweenness), color: cssVar('--amber') },
          { name: 'Theo Degree', points: toPts(rob.degree), color: cssVar('--warn') },
        ], xLabel: '% sân bay bị loại', yLabel: '% còn trong GCC', yMin: 0, yMax: 100, hline: 50, xFmt: (v) => fmt(v, 0) + '%' }))}
        <p class="note"><a href="#/sim">Mở trình mô phỏng →</a></p>
      </section>
      <section class="card">
        <h3>So sánh thuật toán phát hiện cộng đồng</h3>
        <p class="sub">Chọn Louvain vì có modularity cao nhất và hỗ trợ trọng số</p>
        <table class="tbl cmp"><thead><tr><th>Thuật toán</th><th class="r">Số cộng đồng</th><th class="r">Modularity Q</th></tr></thead>
        <tbody>${algos.map(([n, c, q]) => raw(html`<tr class="${q === best ? 'best' : ''}"><td>${n}</td><td class="r">${c}</td><td class="r">${fmt(q, 3)}</td></tr>`))}</tbody></table>
        <div class="sec">
          <h3>Đường kính mạng = ${k.diameter} chặng</h3>
          <div class="dpath">${m.diameter_path.map((s, i) => raw(html`${i ? raw('<em>→</em>') : ''}<span class="chip">${s}</span>`))}</div>
        </div>
      </section>
    </div>
  </div>`;
  setupMap(ctx);
}

const MODE_KEY = 'skynet-ovmap';
const SEEDS = { world: ['ORD', 'LHR'], vnintl: ['ICN'], vn: ['SGN'] };

function setupMap(ctx) {
  const box = ctx.board.querySelector('.ovmap-card');
  if (!box) return;
  const d3 = box.querySelector('#ov3d'), d2 = box.querySelector('#ov2d');
  const scope = ctx.meta.dataset?.scope === 'vn' ? 'vn' : ctx.meta.dataset?.scope === 'vnintl' ? 'vnintl' : 'world';
  const show = async (mode) => {
    box.querySelectorAll('[data-mode]').forEach((b) => b.setAttribute('aria-pressed', String(b.dataset.mode === mode)));
    try { localStorage.setItem(MODE_KEY, mode); } catch { /* bỏ qua */ }
    d2.hidden = mode === '3d'; d3.hidden = mode !== '3d';
    if (mode !== '3d' || d3.dataset.ready) return;
    d3.dataset.ready = '1';
    try {
      const seeds = SEEDS[scope].filter((c) => geoData().nodes.some((n) => n.code === c));
      await mount3d(d3, geoData(), { scope, seeds, days: scope === 'world' ? 40 : 30,
        epidemic: (s, days) => ctx.api.epidemic(s, days, 2.5) });
    } catch (e) {
      console.error(e);
      ctx.toast('Không mở được bản đồ 3D, chuyển về 2D', true);
      delete d3.dataset.ready; show('2d');
    }
  };
  box.querySelectorAll('[data-mode]').forEach((b) => b.addEventListener('click', () => show(b.dataset.mode)));
  let mode = '3d';
  try { mode = localStorage.getItem(MODE_KEY) || '3d'; } catch { /* bỏ qua */ }
  show(mode);
}
