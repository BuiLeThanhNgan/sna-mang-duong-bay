// Dự đoán liên kết + gợi ý: tuyến mới nên mở cho một sân bay, sân bay tương tự, độ chính xác của mô hình.
import { autocomplete } from '../autocomplete.js';
import * as M from '../map.js';
import { $, fmt, fmtInt, html, raw } from '../util.js';

const METHODS = [['RA', 'Resource Allocation'], ['AA', 'Adamic–Adar'], ['CN', 'Láng giềng chung'], ['JC', 'Jaccard'], ['PA', 'Preferential Attachment']];
const DESC = {
  RA: 'Σ 1/k_w trên các láng giềng chung w: láng giềng chung ít kết nối thì "đáng tin" hơn.',
  AA: 'Σ 1/log k_w trên các láng giềng chung – giống RA nhưng phạt hub nhẹ hơn.',
  CN: 'Số sân bay mà cả hai cùng bay thẳng tới.',
  JC: 'Số láng giềng chung chia cho tổng số láng giềng của hai sân bay.',
  PA: 'k_u · k_v: sân bay càng nhiều tuyến càng dễ mở thêm tuyến (không cần láng giềng chung).',
};

export async function renderRecommend(ctx, code, params) {
  ctx.setWide(false);
  M.reset();
  const method = (params.get('m') || 'RA').toUpperCase();
  const def = ctx.dataset?.featured?.[0] || 'HAN';
  code = (code || def).toUpperCase();
  const go = (c, m = method) => ctx.go(`#/recommend/${c}?m=${m}`);

  ctx.panel.innerHTML = html`
    <p class="eyebrow">Dự đoán liên kết · Gợi ý</p>
    <h2 class="ptitle">${code} nên mở tuyến mới tới đâu?</h2>
    <p class="lead">Chấm điểm mọi sân bay <b>chưa có</b> tuyến bay thẳng với ${code} theo cấu trúc lân cận trong mạng; điểm cao = khả năng có tuyến cao. Kèm các sân bay có mạng tuyến giống ${code} nhất.</p>
    <div class="row">
      <div class="field"><label for="rcAp">Sân bay</label><input id="rcAp" type="text" placeholder="VD: HAN, SGN, ORD"></div>
      <div class="field"><label for="rcM">Phương pháp</label><select id="rcM" class="inp">
        ${METHODS.map(([k, n]) => raw(html`<option value="${k}" ${k === method ? 'selected' : ''}>${n}</option>`))}</select></div>
    </div>
    <p class="note">${DESC[method] || ''}</p>
    <div id="rcOut"><div class="sk" style="height:320px"></div></div>
    <div id="rcEval"></div>`;
  autocomplete($('#rcAp', ctx.panel), (x) => go(x.code));
  $('#rcM', ctx.panel).addEventListener('change', (e) => go(code, e.target.value));

  let d;
  try { d = await ctx.api.linkpred(code, method); } catch (e) { ctx.toast(e.message, true); $('#rcOut', ctx.panel).innerHTML = ''; return; }
  if (ctx.stale()) return;
  const hasLater = d.predictions.some((p) => p.seen_later !== null);
  const max = d.predictions[0]?.score || 1;

  $('#rcOut', ctx.panel).innerHTML = html`
    <section class="sec"><h3>Tuyến mới tiềm năng <small>${d.method_name} · ${d.code} có ${d.degree} điểm bay thẳng</small></h3>
    <table class="tbl"><thead><tr><th class="r">#</th><th>Sân bay</th><th>Điểm</th><th class="r" title="Số láng giềng chung (rê chuột để xem)">Chung</th><th class="r">km</th>${hasLater ? raw('<th class="c" title="Tuyến này có xuất hiện trong các mạng theo tháng không">Về sau</th>') : ''}</tr></thead>
    <tbody>${d.predictions.map((p, i) => raw(html`<tr data-c="${p.code}">
      <td class="r">${i + 1}</td>
      <td><a href="#/airport/${p.code}"><b>${p.code}</b></a> ${p.city}<br><small class="muted">${p.country}${p.same_comm ? ' · cùng cộng đồng' : ''}</small></td>
      <td><span class="rcb"><i style="width:${Math.max(4, (100 * p.score) / max)}%"></i></span>${fmt(p.score, p.score >= 10 ? 0 : 3)}</td>
      <td class="r" title="Láng giềng chung: ${p.common.join(', ')}">${p.n_common}</td><td class="r">${fmtInt(p.km)}</td>
      ${hasLater ? raw(html`<td class="c">${p.seen_later ? '✓' : '–'}</td>`) : ''}</tr>`))}</tbody></table>
    ${hasLater ? raw('<p class="note">✓ = tuyến chưa có trong 3 ngày tháng 10 nhưng có xuất hiện trong mạng theo tháng – dự đoán đã "thành sự thật" ở thời điểm khác.</p>') : ''}
    </section>
    <section class="sec"><h3>Sân bay tương tự <small>Jaccard trên tập điểm đến</small></h3>
      <p class="note">Gợi ý kiểu "lọc cộng tác": sân bay có mạng tuyến giống ${d.code}; điểm đến họ có mà ${d.code} chưa có là ứng viên mở tuyến.</p>
      <table class="tbl"><thead><tr><th>Sân bay</th><th class="r">Jaccard</th><th class="r">Chung</th><th>Họ có, ${d.code} chưa có</th></tr></thead>
      <tbody>${d.similar.map((s) => raw(html`<tr><td><a href="#/recommend/${s.code}?m=${method}"><b>${s.code}</b></a> ${s.city}</td>
        <td class="r">${fmt(s.jaccard, 3)}</td><td class="r">${s.shared}</td><td>${s.only_x.join(', ') || '–'}</td></tr>`))}</tbody></table>
    </section>`;
  $('#rcOut', ctx.panel).querySelectorAll('tr[data-c]').forEach((tr) => tr.addEventListener('mouseenter', () => M.focusOn([d.code, tr.dataset.c])));

  // bản đồ: vòng ở sân bay gốc, đường nét đứt tới 10 dự đoán đầu
  M.ring(d.code); M.label(d.code, d.code);
  d.predictions.slice(0, 10).forEach((p, i) => { M.line(d.code, p.code, { dashArray: '6 5', weight: i < 3 ? 3 : 2, opacity: 0.85 }); M.label(p.code, `${i + 1}. ${p.code}`); });
  M.setLegendExtra(html`<span class="ttl">Nét đứt: 10 tuyến mới tiềm năng của ${d.code} (${d.method_name})</span>`);
  M.fit([d.code, ...d.predictions.slice(0, 10).map((p) => p.code)], 4);

  // đánh giá
  let ev;
  try { ev = await ctx.api.linkpredEval(); } catch { return; }
  if (ctx.stale()) return;
  const rows = Object.entries(ev.methods).sort((a, b) => b[1].auc - a[1].auc);
  const t = ev.temporal;
  $('#rcEval', ctx.panel).innerHTML = html`
    <section class="sec"><h3>Mô hình dự đoán có đáng tin? <small>ẩn ${fmtInt(ev.held_out)} tuyến (${Math.round(ev.frac * 100)}%)${ev.repeats > 1 ? `, TB ${ev.repeats} lần chia` : ''}</small></h3>
      <table class="tbl"><thead><tr><th>Phương pháp</th><th class="r">AUC</th><th class="r">AP</th></tr></thead>
      <tbody>${rows.map(([k, v]) => raw(html`<tr class="${k === method ? 'hl' : ''}"><td>${v.name}</td><td class="r"><b>${fmt(v.auc, 3)}</b>${v.auc_sd ? raw(html` <small class="muted">± ${fmt(v.auc_sd, 2)}</small>`) : ''}</td><td class="r">${fmt(v.ap, 3)}</td></tr>`))}</tbody></table>
      <p class="note">AUC = xác suất một tuyến bị ẩn được chấm điểm cao hơn một cặp không có tuyến (0,5 = đoán mò).${rows[0][0] === 'PA' ? ' Trên mạng hình sao, PA thắng vì tuyến mới gần như luôn nối vào hub.' : ''}</p>
      ${t ? raw(html`<p class="msg info">Kiểm chứng theo thời gian: trong ${t.top} cặp có điểm RA cao nhất (chưa có tuyến trong 3 ngày tháng 10), <b>${t.hit_top}</b> cặp xuất hiện trong ${t.n_months} mạng theo tháng, so với ${t.hit_random_2hop} cặp nếu chọn ngẫu nhiên – gấp ${t.hit_random_2hop ? fmt(t.hit_top / t.hit_random_2hop, 1) : '>' + t.hit_top} lần.</p>`) : ''}
    </section>`;
}
