"""Ve hinh cho run_validate.py: fig_validate_edist.png (khoang cach hieu dung) va fig_validate_robust.png (do nhay + tach thanh phan)."""
import json
import numpy as np
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt

O = "out_influence/"
ed = json.load(open(O + "validate_edist.json", encoding="utf-8"))
VN = set(json.load(open(O + "import_vn.json", encoding="utf-8"))["kich_ban"]["ORD + LHR"]["san_bay"])
fig, ax = plt.subplots(1, 3, figsize=(16, 4.6))
d = ed["nguon"]["ORD"]["diem"]
for a, (j, xl) in zip(ax[:2], [(1, "Khoảng cách hiệu dụng từ ORD (Brockmann & Helbing)"), (3, "Khoảng cách địa lý từ ORD (km)")]):
    x = np.array([p[j] for p in d]); y = np.array([p[2] for p in d]); m = np.array([p[0] in VN for p in d])
    a.scatter(x[~m], y[~m], s=7, c="#8aa4c8", alpha=.5, label="Sân bay khác")
    a.scatter(x[m], y[m], s=26, c="#c8102e", label="Sân bay Việt Nam", zorder=3)
    a.set_xlabel(xl); a.set_ylabel("Ngày hình thành ổ dịch (SEIR)"); a.grid(alpha=.3); a.spines[["top", "right"]].set_visible(False)
r = ed["nguon"]["ORD"]
ax[0].set_title(f"R² = {r['R2_hieu_dung']:.2f}; Spearman = {r['spearman_hieu_dung']:.2f} (VN: {r['VN']['spearman_hieu_dung']:.2f})".replace(".", ","), fontsize=10)
ax[1].set_title(f"R² = {r['R2_dia_ly']:.2f}; Spearman = {r['spearman_dia_ly']:.2f} (VN: {r['VN']['spearman_dia_ly']:.2f})".replace(".", ","), fontsize=10)
ax[0].legend(fontsize=8)
src = list(ed["nguon"]); w = 0.27; xs = np.arange(len(src))
for i, (k, lab, c) in enumerate([("spearman_hieu_dung", "Khoảng cách hiệu dụng", "#c8102e"), ("spearman_so_chang", "Số chặng bay", "#e0a800"), ("spearman_dia_ly", "Khoảng cách địa lý", "#2a78d6")]):
    ax[2].bar(xs + (i - 1) * w, [ed["nguon"][s][k] for s in src], w, color=c, label=lab)
ax[2].set_xticks(xs); ax[2].set_xticklabels(src); ax[2].set_ylim(0, 1); ax[2].set_ylabel("Hệ số Spearman với ngày có ổ dịch")
ax[2].set_title("Bốn nguồn bùng phát, 1.334 sân bay", fontsize=10); ax[2].legend(fontsize=8); ax[2].grid(axis="y", alpha=.3); ax[2].spines[["top", "right"]].set_visible(False)
plt.tight_layout(); plt.savefig(O + "fig_validate_edist.png", dpi=160); plt.close()

se = json.load(open(O + "validate_sens.json", encoding="utf-8"))["luoi"]
ab = json.load(open(O + "validate_ablate.json", encoding="utf-8"))["mang"]
fig, ax = plt.subplots(1, 2, figsize=(15, 4.6))
se = sorted(se, key=lambda r: (r["ghe"], r["R0"])); lab = [f"R0 {r['R0']}\n{r['ghe']} ghế".replace(".", ",") for r in se]; xs = np.arange(len(se))
ax[0].bar(xs - .27, [r["ngay_dau_VN_TB"] for r in se], .27, color="#c8102e", label="Ngày ổ dịch đầu tiên ở VN")
ax[0].bar(xs, [r["tre_quoc_te_du_lich"] for r in se], .27, color="#e0a800", label="Trễ của DAD/PQC/CXR sau cửa ngõ")
ax[0].bar(xs + .27, [r["tre_noi_dia"] for r in se], .27, color="#2a78d6", label="Trễ của sân bay chỉ nội địa")
ax[0].set_xticks(xs); ax[0].set_xticklabels(lab, fontsize=8); ax[0].set_ylabel("Ngày"); ax[0].legend(fontsize=8)
ax[0].set_title("Độ nhạy kịch bản ORD + LHR theo R0 và số ghế/chuyến", fontsize=10)
nets = list(ab); var = ["Chỉ cộng đồng (CC-CELF)", "Chỉ RR thí điểm + CELF", "CC-CELF+ (cộng đồng + RR)"]
cols = ["#74c69d", "#7b2cbf", "#0b6e4f"]; xs = np.arange(len(nets))
for i, (v, c) in enumerate(zip(var, cols)):
    best = [max(ab[n][q]["sigma_TB"] for q in var) for n in nets]
    vals = [ab[n][v]["sigma_TB"] / b * 100 for n, b in zip(nets, best)]
    ax[1].bar(xs + (i - 1) * .27, vals, .27, color=c, label=v)
    for x, val in zip(xs + (i - 1) * .27, vals): ax[1].text(x, val + 1, f"{val:.0f}", ha="center", fontsize=8)
ax[1].set_xticks(xs); ax[1].set_xticklabels(nets); ax[1].set_ylim(0, 115); ax[1].set_ylabel("% so với biến thể tốt nhất")
ax[1].set_title("Tách thành phần CC-CELF+ (trung bình 3 lần chạy)", fontsize=10); ax[1].legend(fontsize=8, loc="lower right")
for a in ax: a.grid(axis="y", alpha=.3); a.spines[["top", "right"]].set_visible(False)
plt.tight_layout(); plt.savefig(O + "fig_validate_robust.png", dpi=160); plt.close()
print("done")
