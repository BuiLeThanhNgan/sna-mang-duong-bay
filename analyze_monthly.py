"""
PHAN TICH XU HUONG THEO THANG cua mang toan cau (chay SAU analyze_seasonal.py).

    python crawl_seasonal.py --dates 2026-02-15,2026-03-15,... --hubs 20   # cao them thang
    python analyze_seasonal.py --full                                       # chi so tung dot
    python analyze_monthly.py                                               # file nay

Doc out_season/season_summary.csv + season_compare.json, ket qua o out_season/:
    monthly_summary.json        thang cao diem / thap diem, bien do mua vu, thay doi thang-thang,
                                Jaccard 2 thang lien tiep, do on dinh tuyen, trung binh theo mua
    fig_month_trend.png         quy mo (chi so 100 = thang dau) va chi so cau truc theo thang
    fig_month_stability.png     Jaccard 2 thang lien tiep + so thang moi tuyen xuat hien
    fig_month_hub_rank.png      bang nhiet thu hang Degree cua cac hub theo thang
"""
import json
import numpy as np, pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

D = "out_season/"
MUA = {12: "Đông", 1: "Đông", 2: "Đông", 3: "Xuân", 4: "Xuân", 5: "Xuân", 6: "Hè", 7: "Hè", 8: "Hè",
       9: "Thu", 10: "Thu", 11: "Thu"}
vn = lambda x, d=1: f"{x:,.{d}f}".replace(",", "X").replace(".", ",").replace("X", ".")


def main():
    S = pd.read_csv(D + "season_summary.csv", dtype={"dot": str}).sort_values("dot").reset_index(drop=True)
    C = json.load(open(D + "season_compare.json", encoding="utf-8"))
    if len(S) < 3:
        raise SystemExit("Can it nhat 3 thang. Chay crawl_seasonal.py them roi analyze_seasonal.py.")
    S["thang"] = S["dot"].str[5:7].astype(int)
    S["mua"] = S.thang.map(MUA)
    lab = [f"T{m}" for m in S.thang]
    dots = list(S["dot"])

    size = ["chuyen", "tuyen", "san_bay", "hang_bay"]
    peak = {k: dots[int(S[k].idxmax())] for k in size}
    low = {k: dots[int(S[k].idxmin())] for k in size}
    amp = {k: round(100 * (S[k].max() - S[k].min()) / S[k].mean(), 1) for k in size}
    mom = {k: [None] + [round(100 * (S[k][i] / S[k][i - 1] - 1), 1) for i in range(1, len(S))] for k in size}
    jac_next = [C["route_jaccard"][dots[i]][dots[i + 1]] for i in range(len(dots) - 1)]
    by_season = S.groupby("mua")[["chuyen", "tuyen", "san_bay", "mat_do", "do_dai_duong_di_TB", "phan_cum_TB",
                                  "Q_louvain", "so_cong_dong"]].mean().round(4)
    pres = {int(k): v for k, v in C.get("route_presence_hist", {}).items()}
    tot = sum(pres.values()) or 1
    out = {
        "thang": dots, "cao_diem": peak, "thap_diem": low, "bien_do_%": amp,
        "thay_doi_thang_truoc_%": mom,
        "jaccard_2_thang_lien_tiep": dict(zip([f"{a}→{b}" for a, b in zip(dots, dots[1:])], jac_next)),
        "jaccard_TB_lien_tiep": round(float(np.mean(jac_next)), 3),
        "tuyen_moi_thang": C["routes_every_dot"], "tuyen_bat_ky_thang": C["routes_any_dot"],
        "so_thang_tuyen_xuat_hien": pres,
        "tuyen_chi_1_thang_%": round(100 * pres.get(1, 0) / tot, 1),
        "trung_binh_theo_mua": by_season.to_dict(orient="index"),
        "khoang_chi_so": {k: [float(S[k].min()), float(S[k].max())] for k in
                          ["mat_do", "do_dai_duong_di_TB", "phan_cum_TB", "Q_louvain", "so_cong_dong"]},
    }
    json.dump(out, open(D + "monthly_summary.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    # ---- Hinh 1: xu huong
    fig, axes = plt.subplots(1, 2, figsize=(14, 4.4))
    for k, name, c in [("chuyen", "Chuyến bay", "#2a78d6"), ("tuyen", "Tuyến", "#c2185b"),
                       ("san_bay", "Sân bay", "#eb6834"), ("hang_bay", "Hãng bay", "#1baf7a")]:
        axes[0].plot(lab, 100 * S[k] / S[k].iloc[0], "o-", color=c, label=name)
    axes[0].axhline(100, color="#999", lw=0.8, ls="--")
    axes[0].set_ylabel(f"Chỉ số (100 = {lab[0]})"); axes[0].legend(frameon=False, ncol=2)
    axes[0].set_title("Quy mô mạng theo tháng")
    for k, name, c, sc in [("Q_louvain", "Modularity Q", "#6250d6", 1), ("phan_cum_TB", "Phân cụm TB", "#1baf7a", 1),
                           ("mat_do", "Mật độ × 100", "#c2185b", 100), ("do_dai_duong_di_TB", "Độ dài đường đi ÷ 5", "#eb6834", 0.2)]:
        axes[1].plot(lab, S[k] * sc, "o-", color=c, label=name)
    axes[1].set_ylim(0, 1); axes[1].legend(frameon=False, fontsize=8, ncol=2); axes[1].set_title("Chỉ số cấu trúc theo tháng")
    # to nen theo mua
    for ax in axes:
        for i, m in enumerate(S.mua):
            ax.axvspan(i - 0.5, i + 0.5, color={"Đông": "#dbe9f6", "Xuân": "#e3f4e8", "Hè": "#fdebd9", "Thu": "#f6e3ec"}[m],
                       alpha=0.5, lw=0, zorder=0)
        ax.spines["top"].set_visible(False); ax.spines["right"].set_visible(False)
    plt.tight_layout(); plt.savefig(D + "fig_month_trend.png", dpi=160); plt.close()

    # ---- Hinh 2: on dinh tuyen
    fig, axes = plt.subplots(1, 2, figsize=(13, 4))
    pair = [f"{a}→{b}" for a, b in zip(lab, lab[1:])]
    axes[0].plot(pair, jac_next, "o-", color="#2a78d6")
    for i, v in enumerate(jac_next):
        axes[0].text(i, v + 0.005, vn(v, 3), ha="center", fontsize=8)
    axes[0].set_ylabel("Jaccard"); axes[0].set_title("Độ giống tập tuyến giữa 2 tháng liên tiếp")
    axes[0].tick_params(axis="x", rotation=30)
    ks = sorted(pres)
    axes[1].bar([str(k) for k in ks], [pres[k] for k in ks], color="#6250d6")
    for i, k in enumerate(ks):
        axes[1].text(i, pres[k], f"{vn(100 * pres[k] / tot, 1)}%", ha="center", va="bottom", fontsize=8)
    axes[1].set_xlabel(f"Số tháng tuyến xuất hiện (trên {len(S)})"); axes[1].set_ylabel("Số tuyến")
    axes[1].set_title("Độ ổn định của tuyến bay")
    for ax in axes:
        ax.spines["top"].set_visible(False); ax.spines["right"].set_visible(False)
    plt.tight_layout(); plt.savefig(D + "fig_month_stability.png", dpi=160); plt.close()

    # ---- Hinh 3: thu hang hub
    H = pd.DataFrame(C["hub_degree_rank"], index=dots).T
    H = H.loc[H.mean(axis=1).sort_values().index]
    fig, ax = plt.subplots(figsize=(0.75 * len(dots) + 2.5, 0.38 * len(H) + 1.5))
    ax.imshow(H.values.astype(float), cmap="YlGnBu_r", vmin=1, vmax=max(15, np.nanmax(H.values.astype(float))))
    ax.set_xticks(range(len(dots)), lab); ax.set_yticks(range(len(H)), H.index)
    for i in range(len(H)):
        for j in range(len(dots)):
            v = H.values[i, j]
            ax.text(j, i, "–" if v is None or pd.isna(v) else int(v), ha="center", va="center", fontsize=8,
                    color="white" if (v is not None and not pd.isna(v) and v <= 4) else "black")
    ax.set_title("Thứ hạng Degree của các hub theo tháng")
    plt.tight_layout(); plt.savefig(D + "fig_month_hub_rank.png", dpi=160); plt.close()

    print(S[["dot", "mua", "chuyen", "san_bay", "tuyen", "mat_do", "do_dai_duong_di_TB", "Q_louvain", "so_cong_dong"]].to_string(index=False))
    print(f"\nCao diem (so tuyen): {peak['tuyen']} | thap diem: {low['tuyen']} | bien do {amp['tuyen']}%")
    print(f"Jaccard TB 2 thang lien tiep: {out['jaccard_TB_lien_tiep']} | tuyen co mat moi thang: "
          f"{C['routes_every_dot']}/{C['routes_any_dot']} | tuyen chi 1 thang: {out['tuyen_chi_1_thang_%']}%")
    print(f"-> {D}monthly_summary.json, fig_month_*.png")


if __name__ == "__main__":
    main()
