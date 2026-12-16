"""
PHAN TICH MANG NOI DIA VIET NAM THEO NGAY - so sanh NGAY THUONG va CUOI TUAN (du lieu ACV).

Chay sau process_acv.py (can out_acv/flights_all.csv va thu muc raw_acv/):
    python analyze_acv_daily.py
Ket qua: out_acv_daily/
    daily_summary.csv        chi so mang tung ngay (so chuyen, tuyen, mat do, APL, Q, ti le huy...)
    weekday_weekend.json     trung binh ngay thuong vs cuoi tuan, tuyen tang/giam manh nhat, Jaccard
    fig_daily_trend.png      so chuyen + ti le huy theo ngay
    fig_week_compare.png     phan bo theo gio, tuyen thay doi nhieu nhat, chi so cau truc
    fig_daily_jaccard.png    do giong tap tuyen giua cac ngay

Ngay "day du": ngay bay co thu muc trong raw_acv/ va so chuyen >= 70% trung vi (bo ngay le o hai dau).
Ti le huy chi tinh cho ngay da duoc cao lai vao ngay hom sau (trang thai cuoi cung).
"""
import glob, json, os, re
import numpy as np, pandas as pd, networkx as nx
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

OUT = "out_acv_daily"
THU = ["Thứ Hai", "Thứ Ba", "Thứ Tư", "Thứ Năm", "Thứ Sáu", "Thứ Bảy", "Chủ Nhật"]
AIRLINES = {"VN": "Vietnam Airlines", "VJ": "Vietjet Air", "QH": "Bamboo Airways", "VU": "Vietravel Airlines",
            "0V": "VASCO", "BL": "Pacific Airlines", "9G": "Sun PhuQuoc Airways"}
vn = lambda x, d=1: f"{x:,.{d}f}".replace(",", "X").replace(".", ",").replace("X", ".")


def day_status():
    """Ngay bay nao da duoc cao lai vao hom sau (trang thai chuyen bay da chot)."""
    final = {}
    for d in sorted(os.path.basename(p.rstrip("/\\")) for p in glob.glob("raw_acv/*/") if re.search(r"\d{4}-\d{2}-\d{2}", p)):
        nxt = (pd.Timestamp(d) + pd.Timedelta(days=1)).strftime("%Y%m%d")
        final[d] = any(f"_lay{nxt}" in f or re.search(r"_lay(\d{8})", f) and re.search(r"_lay(\d{8})", f).group(1) > nxt
                       for f in glob.glob(f"raw_acv/{d}/*.json"))
    return final


def net_metrics(f):
    G = nx.Graph()
    for (a, b), w in f.groupby(["di", "den"]).size().items():
        G.add_edge(a, b, weight=G[a][b]["weight"] + w if G.has_edge(a, b) else w)
    L = G.subgraph(max(nx.connected_components(G), key=len)).copy()
    comms = nx.community.louvain_communities(L, weight="weight", seed=42)
    bc = nx.betweenness_centrality(L)
    deg = dict(G.degree())
    return G, {"san_bay": G.number_of_nodes(), "tuyen": G.number_of_edges(), "mat_do": round(nx.density(G), 4),
               "bac_TB": round(2 * G.number_of_edges() / G.number_of_nodes(), 2),
               "do_dai_duong_di_TB": round(nx.average_shortest_path_length(L), 3),
               "phan_cum_TB": round(nx.average_clustering(G), 3),
               "assortativity": round(nx.degree_assortativity_coefficient(G), 3),
               "Q_louvain": round(nx.community.modularity(L, comms, weight="weight"), 3),
               "top_degree": ", ".join(sorted(deg, key=lambda v: (-deg[v], v))[:3]),
               "top_betweenness": ", ".join(sorted(bc, key=lambda v: (-bc[v], v))[:3])}


def main():
    src = "out_acv/flights_all.csv"
    if not os.path.exists(src):
        raise SystemExit("Chua co out_acv/flights_all.csv -> chay python process_acv.py (ban moi) truoc.")
    fa = pd.read_csv(src)
    fa["huy"] = fa.huy.astype(str).str.lower().eq("true")
    final = day_status()
    fa = fa[fa.ngay_di.isin(final)]                       # bo chuyen "tran" sang ngay chua cao
    cnt = fa[~fa.huy].groupby("ngay_di").size()
    days = sorted(d for d in cnt.index if cnt[d] >= 0.7 * cnt.median())
    # dung dung tap ngay cua phan tich chinh (vn_summary.json: 13 ngay, bo ngay cao cuoi chua chot)
    if os.path.exists("out_acv/vn_summary.json"):
        keep = set(json.load(open("out_acv/vn_summary.json", encoding="utf-8"))["analysed_days"])
        days = [d for d in days if d in keep]
    if len(days) < 2:
        raise SystemExit(f"Can it nhat 2 ngay day du (hien co: {days}). Doi crawl_acv.py chay them.")
    os.makedirs(OUT, exist_ok=True)

    rows, routes = [], {}
    for d in days:
        all_d = fa[fa.ngay_di == d]
        f = all_d[~all_d.huy]
        G, m = net_metrics(f)
        wd = pd.Timestamp(d).weekday()
        r = {"ngay": d, "thu": THU[wd], "loai_ngay": "Cuối tuần" if wd >= 5 else "Ngày thường",
             "chuyen": len(f), "chuyen_HAN_SGN": int(((f.di.isin(["HAN", "SGN"])) & (f.den.isin(["HAN", "SGN"]))).sum()),
             **m, "ti_le_huy": round(all_d.huy.mean(), 4) if final[d] else None, "trang_thai_chot": final[d]}
        for k, v in f.airline.value_counts().items():
            r[f"hang_{AIRLINES.get(k, k)}"] = int(v)
        rows.append(r)
        routes[d] = f.assign(t=f.apply(lambda x: " – ".join(sorted([x.di, x.den])), axis=1)).t.value_counts()
    S = pd.DataFrame(rows)
    S.to_csv(f"{OUT}/daily_summary.csv", index=False, encoding="utf-8-sig")

    # ---- Ngay thuong vs cuoi tuan
    keys = ["chuyen", "chuyen_HAN_SGN", "san_bay", "tuyen", "mat_do", "bac_TB", "do_dai_duong_di_TB",
            "phan_cum_TB", "assortativity", "Q_louvain", "ti_le_huy"]
    grp = S.groupby("loai_ngay")[keys].mean().round(4)
    clean = lambda df: df.astype(object).where(df.notna(), None)
    cmp_ = {"so_ngay": S.loai_ngay.value_counts().to_dict(), "trung_binh": clean(grp).to_dict(orient="index")}
    if {"Ngày thường", "Cuối tuần"} <= set(grp.index):
        ch = ((grp.loc["Cuối tuần"] / grp.loc["Ngày thường"] - 1) * 100).round(1)
        cmp_["chenh_lech_%"] = {k: (None if pd.isna(v) else v) for k, v in ch.items()}
    R = pd.DataFrame(routes).fillna(0)
    wk = [d for d in days if pd.Timestamp(d).weekday() >= 5]
    wkd = [d for d in days if pd.Timestamp(d).weekday() < 5]
    if wk and wkd:
        diff = pd.DataFrame({"ngay_thuong": R[wkd].mean(axis=1), "cuoi_tuan": R[wk].mean(axis=1)})
        diff["chenh"] = diff.cuoi_tuan - diff.ngay_thuong
        diff = diff[(diff.ngay_thuong + diff.cuoi_tuan) >= 4]
        cmp_["tuyen_tang_cuoi_tuan"] = diff.sort_values("chenh", ascending=False).head(8).round(1).reset_index(names="tuyen").to_dict("records")
        cmp_["tuyen_giam_cuoi_tuan"] = diff.sort_values("chenh").head(8).round(1).reset_index(names="tuyen").to_dict("records")
    sets = {d: set(R.index[R[d] > 0]) for d in days}
    jac = pd.DataFrame([[len(sets[a] & sets[b]) / len(sets[a] | sets[b]) for b in days] for a in days], index=days, columns=days)
    every = set.intersection(*sets.values())
    cmp_["jaccard"] = jac.round(3).to_dict()
    cmp_["tuyen_moi_ngay"] = len(every)
    cmp_["tuyen_bat_ky_ngay"] = len(set.union(*sets.values()))
    json.dump(cmp_, open(f"{OUT}/weekday_weekend.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1, default=str)

    # ---- Hinh 1: so chuyen va ti le huy theo ngay
    lab = [f"{['T2', 'T3', 'T4', 'T5', 'T6', 'T7', 'CN'][pd.Timestamp(d).weekday()]}\n{d[8:10]}/{d[5:7]}" for d in days]
    col = ["#eb6834" if pd.Timestamp(d).weekday() >= 5 else "#2a78d6" for d in days]
    fig, ax = plt.subplots(figsize=(max(7, 0.9 * len(days) + 3), 4))
    ax.bar(lab, S.chuyen, color=col)
    for i, v in enumerate(S.chuyen):
        ax.text(i, v + 5, str(v), ha="center", fontsize=9)
    ax.set_ylabel("Số chuyến nội địa (đã bay)")
    ax2 = ax.twinx()
    ax2.plot(lab, S.ti_le_huy.astype(float) * 100, "o-", color="#b42318")
    ax2.set_ylabel("Tỉ lệ huỷ (%)", color="#b42318"); ax2.set_ylim(0, max(25, (S.ti_le_huy.astype(float).max() or 0) * 130))
    ax.set_title("Mạng nội địa theo ngày (xanh: ngày thường, cam: cuối tuần)")
    for s_ in ("top",):
        ax.spines[s_].set_visible(False); ax2.spines[s_].set_visible(False)
    plt.tight_layout(); plt.savefig(f"{OUT}/fig_daily_trend.png", dpi=160); plt.close()

    # ---- Hinh 2: so sanh ngay thuong / cuoi tuan
    fig, axes = plt.subplots(1, 2, figsize=(13, 4.2))
    fl = fa[~fa.huy & fa.ngay_di.isin(days)].copy()
    fl["gio"] = pd.to_datetime(fl.t_di, errors="coerce").dt.hour
    fl["cuoi_tuan"] = pd.to_datetime(fl.ngay_di).dt.weekday >= 5
    for flag, name, c in [(False, "Ngày thường", "#2a78d6"), (True, "Cuối tuần", "#eb6834")]:
        nd = len(wk if flag else wkd)
        if nd:
            h = fl[fl.cuoi_tuan == flag].gio.value_counts().reindex(range(24), fill_value=0) / nd
            axes[0].plot(range(24), h.values, "o-", ms=3, color=c, label=f"{name} ({nd} ngày)")
    axes[0].set_xticks(range(0, 24, 2)); axes[0].set_xlabel("Giờ khởi hành"); axes[0].set_ylabel("Số chuyến TB / ngày")
    axes[0].legend(frameon=False); axes[0].set_title("Phân bố chuyến bay theo giờ")
    if wk and wkd:
        top = pd.concat([pd.DataFrame(cmp_["tuyen_tang_cuoi_tuan"]).head(6), pd.DataFrame(cmp_["tuyen_giam_cuoi_tuan"]).head(6)])
        top = top.drop_duplicates("tuyen").sort_values("chenh")
        axes[1].barh(top.tuyen, top.chenh, color=["#eb6834" if v > 0 else "#2a78d6" for v in top.chenh])
        axes[1].axvline(0, color="#888", lw=0.8)
        axes[1].set_xlabel("Cuối tuần − ngày thường (chuyến/ngày)"); axes[1].set_title("Tuyến thay đổi nhiều nhất vào cuối tuần")
    else:
        axes[1].text(0.5, 0.5, "Cần có cả ngày thường và cuối tuần", ha="center", va="center"); axes[1].axis("off")
    for a in axes:
        a.spines["top"].set_visible(False); a.spines["right"].set_visible(False)
    plt.tight_layout(); plt.savefig(f"{OUT}/fig_week_compare.png", dpi=160); plt.close()

    # ---- Hinh 3: Jaccard giua cac ngay
    fig, ax = plt.subplots(figsize=(0.7 * len(days) + 2.5, 0.6 * len(days) + 2))
    ax.imshow(jac.values, cmap="Blues", vmin=min(0.5, jac.values.min()), vmax=1)
    short = [x.replace("\n", " ") for x in lab]
    ax.set_xticks(range(len(days)), short, rotation=45, ha="right"); ax.set_yticks(range(len(days)), short)
    for i in range(len(days)):
        for j in range(len(days)):
            ax.text(j, i, vn(jac.values[i, j], 2), ha="center", va="center", fontsize=8,
                    color="white" if jac.values[i, j] > 0.85 else "black")
    ax.set_title(f"Jaccard tập tuyến giữa các ngày\n{len(every)}/{cmp_['tuyen_bat_ky_ngay']} tuyến có mặt mọi ngày")
    plt.tight_layout(); plt.savefig(f"{OUT}/fig_daily_jaccard.png", dpi=160); plt.close()

    pd.set_option("display.width", 200)
    print(S[["ngay", "thu", "chuyen", "san_bay", "tuyen", "mat_do", "do_dai_duong_di_TB", "Q_louvain", "ti_le_huy"]].to_string(index=False))
    print("\nTrung binh theo loai ngay:\n", grp[["chuyen", "tuyen", "mat_do", "ti_le_huy"]].to_string())
    print(f"\nTuyen co mat moi ngay: {len(every)} / {cmp_['tuyen_bat_ky_ngay']}  ->  {OUT}/")


if __name__ == "__main__":
    main()
