"""Ve lai Hinh 12.3 (truc chinh) chi voi cac cau hinh mang duong bay (chay sau run_im_v3.py)."""
import json, math, numpy as np
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
r = json.load(open('out_influence/im_v3.json', encoding='utf-8'))
C = {"Degree": "#2a78d6", "PageRank": "#e0a800", "CELF": "#c8102e", "CC-CELF": "#74c69d", "CC-CELF+ (đề xuất)": "#0b6e4f", "RIS": "#7b2cbf"}
nets = ["Toàn cầu – IC", "VN mở rộng – IC", "Toàn cầu – LT"]
fig, ax = plt.subplots(1, 3, figsize=(16, 4.4)); x = np.arange(len(nets)); w = 0.13
for i, m in enumerate(C):
    ax[0].bar(x + (i - 2.5) * w, [r['nets'][n]['methods'][m]['ti_le_chung_nhan'] for n in nets], w, color=C[m], label=m)
ax[0].set_xticks(x); ax[0].set_xticklabels(nets, fontsize=9); ax[0].set_ylim(0, 1.02); ax[0].axhline(1 - 1 / math.e, ls='--', c='k', lw=.8)
ax[0].text(2.35, 1 - 1 / math.e + .015, '1 − 1/e', fontsize=8); ax[0].set_title('Tỉ lệ xấp xỉ được chứng nhận f(S) / cận trên OPT', fontsize=10); ax[0].legend(fontsize=7, ncol=2, loc='lower left')
ck = r['kiem_tra_submodular']; Rs = [k for k in ck if k.isdigit()]
ax[1].plot([int(k) for k in Rs], [ck[k]['vi_pham_submodular_%'] for k in Rs], 'o-', c='#c8102e', label='vi phạm submodular')
ax[1].plot([int(k) for k in Rs], [ck[k]['vi_pham_don_dieu_%'] for k in Rs], 's-', c='#2a78d6', label='vi phạm đơn điệu')
ax[1].set_xscale('log'); ax[1].set_xlabel('Số lần Monte Carlo R'); ax[1].set_ylabel('% bộ (A ⊂ B, v) vi phạm'); ax[1].legend(fontsize=8)
ax[1].set_title('Nhiễu Monte Carlo phá vỡ tính submodular (mạng toàn cầu)', fontsize=10)
sc = r['mo_rong']
for m in ["CELF", "CC-CELF", "CC-CELF+ (đề xuất)", "RIS"]:
    pts = [(int(n), v[m]) for n, v in sc.items() if m in v]; ax[2].plot(*zip(*pts), 'o-', c=C[m], label=m)
ax[2].set_xscale('log'); ax[2].set_yscale('log'); ax[2].set_xlabel('Số nút n (đồ thị Barabási–Albert)'); ax[2].set_ylabel('Thời gian (s)'); ax[2].set_title('Khả năng mở rộng', fontsize=10); ax[2].legend(fontsize=8)
for a in ax: a.spines[['top', 'right']].set_visible(False); a.grid(alpha=.25)
plt.tight_layout(); plt.savefig('out_influence/fig_im3.png', dpi=160); plt.close(); print('ok')
