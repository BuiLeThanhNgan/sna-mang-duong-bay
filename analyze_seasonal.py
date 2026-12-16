"""
SO SANH MANG DUONG BAY GIUA CAC DOT (thang / mua) - phan tich mang theo thoi gian.

Nguon:
  python analyze_seasonal.py                    # raw_season/<YYYY-MM-DD>/ (tu crawl_seasonal.py)
  python analyze_seasonal.py --domestic JP      # raw_domestic/JP/, gom theo thang trong ten file
  them --full de chay phan tich day du (analysis_core) cho tung dot vao out_season/<dot>/
Ket qua: out_season/[<CC>_]season_summary.csv, season_compare.json, fig_season_*.png
"""
import argparse, glob, json, os, re
from collections import Counter, defaultdict
import numpy as np, pandas as pd, networkx as nx
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from cleaning import load_airports, load_records, clean, nodes_edges

SEASON = {12: "Đông", 1: "Đông", 2: "Đông", 3: "Xuân", 4: "Xuân", 5: "Xuân",
          6: "Hè", 7: "Hè", 8: "Hè", 9: "Thu", 10: "Thu", 11: "Thu"}


def snapshots(domestic):
    groups = defaultdict(list)
    if domestic:
        for f in glob.glob(f"raw_domestic/{domestic}/*.json"):
            m = re.search(r"_(\d{4}-\d{2})-\d{2}\.json$", f)
            if m:
                groups[m.group(1)].append(f)
    else:
        for d in sorted(glob.glob("raw_season/*/")):
            groups[os.path.basename(d.rstrip("/\\"))] = glob.glob(os.path.join(d, "*.json"))
    return dict(sorted(groups.items()))


def metrics(df, ap, label):
    nodes, e = nodes_edges(df, ap)
    # Dung do thi giong het analysis_core.py (cung thu tu nut/canh) de Louvain (seed 42)
    # cho cung ket qua voi ung dung SkyNet va phan tich day du tung dot.
    G = nx.DiGraph(); G.add_nodes_from(nodes.id)
    G.add_weighted_edges_from(e[["src_id", "dst_id", "weight"]].itertuples(index=False))
    U = nx.Graph(); U.add_nodes_from(G)
    for s, d, w in G.edges(data="weight"):
        U.add_edge(s, d, weight=U[s][d]["weight"] + w if U.has_edge(s, d) else w)
    L = U.subgraph(sorted(nx.connected_components(U), key=len, reverse=True)[0]).copy()
    bc = nx.betweenness_centrality(L)
    comms = nx.community.louvain_communities(L, weight="weight", seed=42)
    iata = nodes.set_index("id").iata
    deg = dict(U.degree())
    apl = nx.average_shortest_path_length(L) if L.number_of_nodes() <= 1500 else None
    row = {"dot": label, "chuyen": len(df), "san_bay": U.number_of_nodes(), "tuyen": U.number_of_edges(),
           "hang_bay": df.airline.nunique(), "mat_do": round(nx.density(U), 5), "bac_TB": round(2 * U.number_of_edges() / U.number_of_nodes(), 2),
           "do_dai_duong_di_TB": round(apl, 3) if apl else None, "phan_cum_TB": round(nx.average_clustering(U), 3),
           "GCC_%": round(100 * L.number_of_nodes() / U.number_of_nodes(), 1),
           "Q_louvain": round(nx.community.modularity(L, comms, weight="weight"), 3), "so_cong_dong": len(comms),
           "top_degree": ", ".join(iata[v] for v in sorted(deg, key=deg.get, reverse=True)[:3]),
           "top_betweenness": ", ".join(iata[v] for v in sorted(bc, key=bc.get, reverse=True)[:3])}
    routes = {frozenset((iata[a], iata[b])): w for a, b, w in U.edges(data="weight")}
    ranks = {iata[v]: r + 1 for r, v in enumerate(sorted(deg, key=deg.get, reverse=True))}
    return row, routes, ranks


def main():
    ap_ = argparse.ArgumentParser()
    ap_.add_argument("--domestic", help="ma nuoc, doc raw_domestic/<CC>/")
    ap_.add_argument("--full", action="store_true", help="chay phan tich day du cho tung dot")
    a = ap_.parse_args()
    cc = a.domestic.upper() if a.domestic else None
    groups = snapshots(cc)
    if len(groups) < 2:
        raise SystemExit("Can it nhat 2 dot du lieu (vd 2 mua). Chay crawl_seasonal.py hoac crawl_domestic.py voi nhieu --start.")
    ap = load_airports()
    os.makedirs("out_season", exist_ok=True)
    pre = f"out_season/{cc + '_' if cc else ''}"
    rows, R, K = [], {}, {}
    for label, files in groups.items():
        print(f"== Dot {label}: {len(files)} file")
        raw = load_records(files)
        df, log = clean(raw, ap, country=cc, verbose=False)
        if len(df) < 50:
            print(f"   bo qua: chi {len(df)} chuyen sau lam sach"); continue
        row, routes, ranks = metrics(df, ap, label)
        row["ban_ghi_tho"] = len(raw)
        mo = int(label[5:7]) if re.match(r"\d{4}-\d{2}", label) else None
        row["mua"] = SEASON.get(mo, "")
        rows.append(row); R[label] = routes; K[label] = ranks
        print("  ", {k: row[k] for k in ["chuyen", "san_bay", "tuyen", "mat_do", "do_dai_duong_di_TB", "Q_louvain", "top_degree"]})
        if a.full:
            from analysis_core import analyze
            n_, e_ = nodes_edges(df, ap)
            analyze(n_, e_, df, log, f"{pre}{label}", f"{'Nội địa ' + cc if cc else 'Toàn cầu'} {label}", len(raw))
    labels = [r["dot"] for r in rows]
    summ = pd.DataFrame(rows); summ.to_csv(pre + "season_summary.csv", index=False)

    # Do on dinh tuyen: Jaccard tap tuyen giua cac dot; tuyen chi co o mot dot (tuyen theo mua)
    jac = pd.DataFrame(index=labels, columns=labels, dtype=float)
    for x in labels:
        for y in labels:
            jac.loc[x, y] = len(R[x].keys() & R[y].keys()) / len(R[x].keys() | R[y].keys())
    every = set.intersection(*(set(R[x]) for x in labels))
    only = {x: sorted(((" – ".join(sorted(r)), w) for r, w in R[x].items()
                       if all(r not in R[y] for y in labels if y != x)), key=lambda t: -t[1])[:10] for x in labels}
    hubs = sorted({h for x in labels for h, r in K[x].items() if r <= 10})
    rank_tab = {h: [K[x].get(h) for x in labels] for h in hubs}
    out = {"dots": labels, "route_jaccard": jac.round(3).to_dict(), "routes_every_dot": len(every),
           "routes_any_dot": len(set().union(*(set(R[x]) for x in labels))),
           "seasonal_only_routes_top": only, "hub_degree_rank": rank_tab,
           # so dot moi tuyen xuat hien (1..N) -> do on dinh tuyen (dung cho analyze_monthly.py)
           "route_presence_hist": {str(k): v for k, v in sorted(Counter(
               sum(r in R[x] for x in labels) for r in set().union(*(set(R[x]) for x in labels))).items())}}
    json.dump(out, open(pre + "season_compare.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1, default=str)

    # Hinh
    fig, axes = plt.subplots(1, 3, figsize=(16, 4.2))
    x = np.arange(len(labels))
    axes[0].bar(x - 0.2, summ.tuyen, 0.4, color="#2a78d6", label="Số tuyến")
    axes[0].bar(x + 0.2, summ.san_bay, 0.4, color="#eb6834", label="Số sân bay")
    axes[0].set_xticks(x, labels, rotation=30); axes[0].legend(frameon=False); axes[0].set_title("Quy mô mạng theo đợt")
    ax2 = axes[1]
    ax2.plot(labels, summ.mat_do * 100, "o-", color="#c2185b", label="Mật độ × 100")
    ax2.plot(labels, summ.phan_cum_TB, "s-", color="#1baf7a", label="Phân cụm TB")
    ax2.plot(labels, summ.Q_louvain, "^-", color="#6250d6", label="Modularity Q")
    ax2.tick_params(axis="x", rotation=30); ax2.legend(frameon=False, fontsize=8); ax2.set_title("Cấu trúc mạng theo đợt")
    im = axes[2].imshow(jac.values.astype(float), cmap="Blues", vmin=0, vmax=1)
    axes[2].set_xticks(range(len(labels)), labels, rotation=30); axes[2].set_yticks(range(len(labels)), labels)
    for i in range(len(labels)):
        for j in range(len(labels)):
            axes[2].text(j, i, f"{jac.values[i, j]:.2f}".replace(".", ","), ha="center", va="center", fontsize=8,
                         color="white" if jac.values[i, j] > 0.6 else "black")
    axes[2].set_title("Jaccard tập tuyến giữa các đợt")
    plt.suptitle(f"So sánh {'mạng nội địa ' + cc if cc else 'mạng toàn cầu'} giữa các đợt"); plt.tight_layout()
    plt.savefig(pre + "fig_season_compare.png", dpi=160); plt.close()
    # Bump chart thu hang hub
    fig, ax = plt.subplots(figsize=(7, 5))
    for h, rr in rank_tab.items():
        ax.plot(labels, [r if r else np.nan for r in rr], "o-", lw=1.5)
        last = next((r for r in reversed(rr) if r), None)
        if last:
            ax.annotate(h, (len(labels) - 1, last), xytext=(5, 0), textcoords="offset points", fontsize=8, va="center")
    ax.invert_yaxis(); ax.set_ylabel("Hạng theo Degree"); ax.set_title("Thứ hạng hub qua các đợt")
    plt.tight_layout(); plt.savefig(pre + "fig_season_hub_rank.png", dpi=160); plt.close()
    print(summ.to_string(index=False))
    print(f"\nTuyen co mat o moi dot: {len(every)} / {out['routes_any_dot']}  ->  {pre}season_*.csv/json/png")


if __name__ == "__main__":
    main()
