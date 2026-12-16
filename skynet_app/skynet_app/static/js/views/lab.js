// Nghiên cứu: kết quả thực nghiệm các topic của học phần (đọc static/research/research.json).
import { esc, html, raw } from '../util.js';

let cache = null;

export async function renderLab(ctx) {
  ctx.setWide(true);
  if (!cache) {
    const r = await fetch('/static/research/research.json', { cache: 'no-cache' });
    if (!r.ok) { ctx.board.innerHTML = '<p class="msg">Chưa có dữ liệu thực nghiệm (static/research/research.json).</p>'; return; }
    cache = await r.json();
  }
  const R = cache;
  const card = (t) => html`
    <article class="topic${t.main ? ' main' : ''}">
      <div class="topic-h"><span class="no">TOPIC ${t.no}</span><h3>${t.title}</h3>${t.main ? raw('<span class="star">TRỤC CHÍNH</span>') : ''}</div>
      <div class="topic-b">
        <p><b>Câu hỏi:</b> ${t.question}</p>
        <p><b>Đề xuất:</b> ${t.proposal}</p>
        <div class="chips-k">${raw(t.kpis.map((k) => `<div><small>${esc(k[0])}</small>${esc(k[1])}</div>`).join(''))}</div>
        ${raw((t.imgs || (t.img ? [t.img] : [])).map((im) => `<img loading="lazy" src="/static/research/${esc(im)}" alt="${esc(t.title)}">`).join(''))}
        ${t.demo ? raw(`<a class="btn sm" href="${esc(t.demo)}" style="align-self:flex-start">▶ Thử trên trang Dịch bệnh</a>`) : ''}
        <p class="verdict">${raw(t.verdict)}</p>
        ${t.fail ? raw(`<p class="verdict fail"><b>Trường hợp thất bại:</b> ${t.fail}</p>`) : ''}
      </div>
    </article>`;
  ctx.board.innerHTML = html`
  <div class="board-inner">
    <div class="bhead"><div>
      <p class="eyebrow">Phòng thí nghiệm</p>
      <h1>Các bài toán nâng cao</h1>
      <p>${R.intro}</p>
    </div></div>
    <div class="lab-intro">${raw(R.pills.map((p) => `<span class="pill">${p}</span>`).join(''))}</div>
    <div class="lab-grid">${raw([...R.topics].sort((a, b) => (b.main ? 1 : 0) - (a.main ? 1 : 0)).map(card).join(''))}</div>
    <p class="note" style="margin-top:16px">${R.note}</p>
  </div>`;
}
