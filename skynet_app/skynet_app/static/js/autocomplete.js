// Ô tìm sân bay có gợi ý (dùng cho thanh tìm kiếm, tìm đường, mô phỏng).
import { api } from './api.js';
import { debounce, html } from './util.js';

export function autocomplete(input, onPick, { keepValue = false } = {}) {
  const host = input.parentElement;
  host.style.position ||= 'relative';
  const list = document.createElement('ul');
  list.className = 'ac';
  list.setAttribute('role', 'listbox');
  list.hidden = true;
  host.appendChild(list);
  let items = [], active = -1;

  const close = () => { list.hidden = true; active = -1; host.setAttribute?.('aria-expanded', 'false'); };
  const render = () => {
    if (!items.length) { list.innerHTML = '<li class="empty">Không tìm thấy sân bay phù hợp</li>'; return; }
    list.innerHTML = items.map((a, i) => html`<li role="option" data-i="${i}" aria-selected="${i === active}">
      <b>${a.code}</b><span>${a.city || a.name} · ${a.country}</span><small>${a.degree} tuyến</small></li>`).join('');
  };
  const pick = (a) => {
    input.value = keepValue ? `${a.code} – ${a.city || a.name}` : '';
    input.dataset.code = a.code;
    close();
    onPick(a);
  };

  const query = debounce(async () => {
    const q = input.value.trim();
    if (q.length < 2 && !/^[a-z]{1}$/i.test(q)) { close(); return; }
    try { items = await api.search(q, 8); } catch { items = []; }
    active = items.length ? 0 : -1;
    render();
    list.hidden = false;
    host.setAttribute?.('aria-expanded', 'true');
  }, 160);

  input.addEventListener('input', () => { delete input.dataset.code; query(); });
  input.addEventListener('keydown', (e) => {
    if (list.hidden) { if (e.key === 'Enter') query(); return; }
    if (e.key === 'ArrowDown') { active = Math.min(items.length - 1, active + 1); render(); e.preventDefault(); }
    else if (e.key === 'ArrowUp') { active = Math.max(0, active - 1); render(); e.preventDefault(); }
    else if (e.key === 'Enter') { if (items[active]) pick(items[active]); e.preventDefault(); }
    else if (e.key === 'Escape') close();
  });
  list.addEventListener('mousedown', (e) => {
    const li = e.target.closest('li[data-i]');
    if (li) { e.preventDefault(); pick(items[+li.dataset.i]); }
  });
  input.addEventListener('blur', () => setTimeout(close, 120));
}
