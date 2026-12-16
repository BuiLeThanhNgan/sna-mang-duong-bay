// Khám phá cộng đồng (Louvain): quy mô, mật độ, conductance, hub, cửa ngõ, liên kết.
import { hbars } from '../charts.js';
import * as M from '../map.js';
import { commColor, fmt, fmtInt, html, raw } from '../util.js';

export async function renderCommunity(ctx, id) {
  ctx.setWide(false);
  M.reset();
  const meta = ctx.meta;
  const list = html`<div class="ccards">${meta.communities.map((c) => raw(html`
    <a class="ccard" href="#/community/${c.id}" style="--dot:${commColor(c.id)}" aria-current="${String(c.id) === String(id)}">
      <span class="sw"></span><span><b>${c.name}</b><small>Hub: ${c.hubs.slice(0, 4).join(', ') || '–'}</small></span>
      <span class="n">${fmtInt(c.size)}</span></a>`))}</div>`;

  if (id === undefined || id === '') {
    ctx.panel.innerHTML = html`
      <p class="eyebrow">Phát hiện cộng đồng</p>
      <h2 class="ptitle">${meta.kpi.n_communities} cộng đồng, Q = ${fmt(meta.kpi.modularity, 3)}</h2>
      <p class="lead">Thuật toán Louvain tối đa hoá modularity trên đồ thị vô hướng có trọng số (số chuyến). Các cộng đồng tìm được trùng khớp với vùng địa lý và thị trường hàng không.</p>
      ${raw(list)}`;
    M.world();
    return;
  }

  ctx.panel.innerHTML = '<div class="sk" style="height:40px"></div><div class="sk" style="height:200px"></div>';
  let c;
  try { c = await ctx.api.community(id); } catch (e) { ctx.toast(e.message, true); return; }
  if (ctx.stale()) return;

  ctx.panel.innerHTML = html`
    <p class="eyebrow"><a href="#/community" style="text-decoration:none">← Tất cả cộng đồng</a></p>
    <h2 class="ptitle" style="display:flex;gap:10px;align-items:center"><span style="width:14px;height:14px;border-radius:50%;background:${commColor(c.id)}"></span>${c.name}</h2>
    <p class="lead">Cộng đồng số ${c.id} · ${fmtInt(c.size)} sân bay</p>
    <dl class="kpis">
      <div class="kpi accent"><dt>Cạnh nội bộ</dt><dd>${fmtInt(c.internal_edges)}</dd></div>
      <div class="kpi"><dt>Cạnh ra ngoài</dt><dd>${fmtInt(c.external_edges)}</dd></div>
      <div class="kpi" title="Tỉ lệ cạnh có thật / cạnh có thể có trong cộng đồng"><dt>Mật độ nội bộ</dt><dd>${fmt(c.density, 4)}</dd><small>toàn mạng ${fmt(meta.kpi.density, 4)}</small></div>
      <div class="kpi" title="Tỉ lệ cạnh ra ngoài trên tổng bậc; càng thấp càng tách biệt"><dt>Conductance</dt><dd>${fmt(c.conductance, 3)}</dd><small>thấp = tách biệt rõ</small></div>
    </dl>
    <section class="sec"><h3>Hub lớn nhất <small>theo degree</small></h3>
      <div class="chips">${c.hubs.map((h) => raw(html`<a class="chip" href="#/airport/${h.code}"><b>${h.code}</b>${h.city} · ${h.degree}</a>`))}</div></section>
    <section class="sec"><h3>Cửa ngõ liên vùng <small>số cạnh ra ngoài</small></h3>
      ${raw(hbars(c.gateways.map((g) => ({ label: `${g.code} · ${g.city}`, value: g.external, color: commColor(c.id) }))))}</section>
    <section class="sec"><h3>Liên kết với cộng đồng khác</h3>
      ${raw(c.links.length ? hbars(c.links.map((l) => ({ label: l.name, value: l.edges, color: commColor(l.id) }))) : '<p class="note">Không có</p>')}</section>
    <section class="sec"><h3>Quốc gia</h3>
      ${raw(hbars(c.countries.map(([n, v]) => ({ label: n, value: v, color: 'var(--ink3)' }))))}</section>
    <section class="sec"><h3>Các cộng đồng khác</h3>${raw(list)}</section>`;

  // bản đồ: tô sáng thành viên + cạnh nội bộ
  M.focusOn(c.members);
  c.gateways.slice(0, 6).forEach((g) => { M.ring(g.code); M.label(g.code, g.code); });
  c.hubs.slice(0, 6).forEach((h) => M.label(h.code, h.code));
  M.setLegendExtra(html`<span class="ttl">Đang xem: ${c.name} · vòng hồng = cửa ngõ liên vùng</span>`);
  M.fit(c.members.slice(0, 120), 4);
}
