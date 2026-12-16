"""
Phan tich DAY DU theo yeu cau do an cho mot mang duong bay bat ky (the gioi, noi dia, theo mua).
Dung chung cho pipeline_domestic.py va analyze_seasonal.py.

Dau ra (thu muc out_dir) - cung dinh dang voi analysis.py nen ung dung SkyNet doc duoc:
  nodes.csv, edges_weighted.csv, flights_clean.csv, cleaning_log.json
  airport_metrics.csv  (degree, in/out, betweenness, closeness, eigenvector, pagerank, hub, authority, clustering, community)
  results.json         (density, path length, diameter, clustering, HITS, modularity 3 thuat toan, do ben...)
  network.gexf         (mo bang Gephi: da co mau cong dong, kich thuoc theo degree, toa do dia ly)
  fig_*.png            (phan phoi bac, top do do, ban do cong dong, do ben)
"""
import json, math, os, random
from collections import Counter
import numpy as np, pandas as pd, networkx as nx
from scipy.stats import spearmanr
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

PAL = [(42, 120, 214), (235, 104, 52), (27, 175, 122), (237, 161, 0), (232, 123, 164),
       (0, 131, 0), (98, 80, 214), (227, 73, 72), (0, 163, 184), (140, 86, 75)]
plt.rcParams.update({"font.size": 10, "axes.spines.top": False, "axes.spines.right": False})


def _powerlaw_alpha(degs, kmin):
    x = np.array([d for d in degs if d >= kmin], float)
    return float(1 + len(x) / np.sum(np.log(x / (kmin - 0.5)))) if len(x) > 10 else None


def _robust(L, order, steps=30, max_frac=0.3):
    N, g0, out = L.number_of_nodes(), L.number_of_nodes(), []
    for i in range(steps + 1):
        k = int(round(N * max_frac * i / steps))
        H = L.subgraph(set(L) - set(order[:k]))
        g = max((len(c) for c in nx.connected_components(H)), default=0)
        out.append([k / N, g / g0])
    return out


def analyze(nodes, edges, flights, log, out_dir, title, raw_records, period=None):
    os.makedirs(out_dir, exist_ok=True)
    nodes.to_csv(f"{out_dir}/nodes.csv", index=False)
    edges.to_csv(f"{out_dir}/edges_weighted.csv", index=False)
    flights.to_csv(f"{out_dir}/flights_clean.csv", index=False)
    json.dump(log, open(f"{out_dir}/cleaning_log.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    info = nodes.set_index("id")

    G = nx.DiGraph()
    G.add_nodes_from(nodes.id)
    G.add_weighted_edges_from(edges[["src_id", "dst_id", "weight"]].itertuples(index=False))
    U = nx.Graph(); U.add_nodes_from(G)
    for a, b, w in G.edges(data="weight"):
        U.add_edge(a, b, weight=U[a][b]["weight"] + w if U.has_edge(a, b) else w)
    comps = sorted(nx.connected_components(U), key=len, reverse=True)
    L = U.subgraph(comps[0]).copy()
    n, m = U.number_of_nodes(), U.number_of_edges()
    k_avg = 2 * m / n

    # ---------------- do do cap nut
    print("  tinh do do trung tam ...")
    bc = nx.betweenness_centrality(L)
    cl = nx.closeness_centrality(L)
    ev = nx.eigenvector_centrality(L, max_iter=2000)
    pr = nx.pagerank(G, weight="weight")
    hub, auth = nx.hits(G, max_iter=2000)
    clus = nx.clustering(U)
    # ---------------- cong dong: so sanh 3 thuat toan
    lv = sorted(nx.community.louvain_communities(L, weight="weight", seed=42), key=len, reverse=True)
    lpa = list(nx.community.asyn_lpa_communities(L, weight="weight", seed=42))
    gr = list(nx.community.greedy_modularity_communities(L, weight="weight"))
    Q = lambda c: round(nx.community.modularity(L, c, weight="weight"), 4)
    cid = {v: i for i, c in enumerate(lv) for v in c}

    m_df = nodes[["id", "iata", "name", "city", "country", "lat", "lon"]].copy()
    m_df["degree"] = m_df.id.map(dict(U.degree()))
    m_df["in_degree"] = m_df.id.map(dict(G.in_degree()))
    m_df["out_degree"] = m_df.id.map(dict(G.out_degree()))
    for k, d in [("betweenness", bc), ("closeness", cl), ("eigenvector", ev), ("pagerank", pr),
                 ("hub", hub), ("authority", auth), ("clustering", clus)]:
        m_df[k] = m_df.id.map(d).fillna(0)
    m_df["community"] = m_df.id.map(cid).fillna(-1).astype(int)
    m_df.sort_values("degree", ascending=False).to_csv(f"{out_dir}/airport_metrics.csv", index=False)

    # ---------------- do do toan mang
    print("  tinh do do toan mang ...")
    hist, ecc = Counter(), {}
    for s, d in nx.all_pairs_shortest_path_length(L):
        ecc[s] = max(d.values())
        hist.update(v for t, v in d.items() if t != s)
    apl = sum(k * c for k, c in hist.items()) / sum(hist.values())
    a, b = max(ecc, key=ecc.get), None
    dist_a = nx.single_source_shortest_path_length(L, a); b = max(dist_a, key=dist_a.get)
    diam_path = [info.at[v, "iata"] for v in nx.shortest_path(L, a, b)]
    p = 2 * m / (n * (n - 1))
    ranks = m_df.set_index("id")[["degree", "betweenness"]].rank(ascending=False)
    anomaly = (ranks.degree - ranks.betweenness).sort_values(ascending=False)
    keys = ["degree", "betweenness", "closeness", "eigenvector", "pagerank", "hub", "authority"]
    sp = {f"{a}~{b}": round(spearmanr(m_df[a], m_df[b])[0], 3) for i, a in enumerate(keys) for b in keys[i + 1:]}
    order_deg = sorted(L, key=lambda v: -L.degree(v)); order_bc = sorted(L, key=lambda v: -bc[v])
    order_rnd = list(L); random.Random(42).shuffle(order_rnd)
    degs = [d for _, d in U.degree()]
    kmin = 5 if sum(d >= 5 for d in degs) > 50 else 2
    res = {
        "title": title, "raw_records": int(raw_records), "clean_flights": int(len(flights)),
        "nodes": n, "undirected_edges": m, "unique_directed_edges": G.number_of_edges(),
        "airlines": int(flights.airline.nunique()), "period_utc": period or [str(pd.to_datetime(flights.firstSeen.min(), unit="s")), str(pd.to_datetime(flights.lastSeen.max(), unit="s"))],
        "density_undirected": round(p, 5), "density_directed": round(nx.density(G), 5), "avg_degree": round(k_avg, 2),
        "avg_path_length": round(apl, 3), "diameter": max(ecc.values()), "radius": min(ecc.values()),
        "diameter_path": diam_path,
        "avg_clustering": round(nx.average_clustering(U), 4), "transitivity": round(nx.transitivity(U), 4),
        "random_clustering": round(p, 5), "random_apl_est": round(math.log(n) / math.log(k_avg), 3) if k_avg > 1 else None,
        "assortativity": round(nx.degree_assortativity_coefficient(U), 4), "reciprocity": round(nx.reciprocity(G), 4),
        "gcc_size": L.number_of_nodes(), "gcc_ratio": round(L.number_of_nodes() / n, 4), "n_components": len(comps),
        "modularity_louvain": Q(lv), "louvain_n": len(lv), "modularity_lpa": Q(lpa), "lpa_n": len(lpa),
        "modularity_greedy": Q(gr), "greedy_n": len(gr),
        "powerlaw_alpha": _powerlaw_alpha(degs, kmin), "powerlaw_kmin": kmin,
        "steps": log,
        "degree_dist": dict(sorted(Counter(degs).items())), "path_hist": dict(sorted(hist.items())),
        "communities": [{"id": i, "size": len(c), "hubs": [info.at[v, "iata"] for v in sorted(c, key=lambda v: -L.degree(v))[:6]],
                         "countries": Counter(info.loc[list(c), "country"]).most_common(3)} for i, c in enumerate(lv)],
        "top": {k: list(m_df.sort_values(k, ascending=False).iata.head(10)) for k in keys + ["clustering"]},
        "bridge_anomaly": [{"iata": info.at[v, "iata"], "d_rank": float(ranks.at[v, "degree"]), "b_rank": float(ranks.at[v, "betweenness"])}
                           for v in anomaly.index[:10] if ranks.at[v, "betweenness"] <= 50],
        "spearman": sp,
        "rob_random": _robust(L, order_rnd), "rob_degree": _robust(L, order_deg), "rob_betw": _robust(L, order_bc),
    }
    json.dump(res, open(f"{out_dir}/results.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    # ---------------- GEXF cho Gephi (mau cong dong, kich thuoc theo degree, toa do kinh/vi do)
    dmax = max(degs) or 1
    for v in U:
        r = info.loc[v]; c = PAL[cid[v] % len(PAL)] if v in cid else (150, 160, 170)
        U.nodes[v].update(label=str(r.iata), iata=str(r.iata), city=str(r.city), country=str(r.country),
                          community=int(cid.get(v, -1)), degree=int(U.degree(v)), betweenness=float(bc.get(v, 0)),
                          viz={"color": {"r": c[0], "g": c[1], "b": c[2], "a": 1.0}, "size": float(4 + 50 * (U.degree(v) / dmax) ** 0.6),
                               "position": {"x": float(r.lon) * 20, "y": float(r.lat) * 20, "z": 0.0}})
    nx.write_gexf(U, f"{out_dir}/network.gexf")

    # ---------------- hinh
    _figures(res, m_df, U, cid, info, out_dir, title)
    return res


def _figures(res, m_df, U, cid, info, out_dir, title):
    vn = lambda x, d=2: f"{x:.{d}f}".replace(".", ",")
    # 1. phan phoi bac log-log
    dd = res["degree_dist"]
    fig, ax = plt.subplots(figsize=(6, 4))
    ax.loglog([k for k in dd if k > 0], [dd[k] for k in dd if k > 0], "o", ms=4, color="#2a78d6")
    ax.set_xlabel("Bậc k"); ax.set_ylabel("Số sân bay")
    ax.set_title(f"{title}: phân phối bậc (α ≈ {vn(res['powerlaw_alpha'] or 0)})")
    plt.tight_layout(); plt.savefig(f"{out_dir}/fig_degree_dist.png", dpi=160); plt.close()
    # 2. top 10 theo 4 do do
    fig, axes = plt.subplots(1, 4, figsize=(15, 4))
    for ax, k in zip(axes, ["degree", "betweenness", "closeness", "pagerank"]):
        t = m_df.nlargest(10, k)
        ax.barh(t.iata[::-1], t[k][::-1], color="#c2185b"); ax.set_title(k.capitalize())
    plt.suptitle(f"{title}: top 10 sân bay theo độ đo trung tâm"); plt.tight_layout()
    plt.savefig(f"{out_dir}/fig_top_centrality.png", dpi=160); plt.close()
    # 3. ban do cong dong
    fig, ax = plt.subplots(figsize=(11, 7))
    lat0 = np.mean([info.at[v, "lat"] for v in U])
    for a, b in U.edges():
        ax.plot([info.at[a, "lon"], info.at[b, "lon"]], [info.at[a, "lat"], info.at[b, "lat"]], color="#7a8896", lw=0.3, alpha=0.15, zorder=1)
    ax.scatter([info.at[v, "lon"] for v in U], [info.at[v, "lat"] for v in U], s=[8 + 6 * U.degree(v) ** 0.8 for v in U],
               c=[np.array(PAL[cid[v] % len(PAL)]) / 255 if v in cid else (0.6, 0.6, 0.6) for v in U], edgecolors="white", lw=0.4, zorder=2)
    for v in m_df.nlargest(15, "degree").id:
        ax.annotate(info.at[v, "iata"], (info.at[v, "lon"], info.at[v, "lat"]), fontsize=8, fontweight="bold", xytext=(3, 3), textcoords="offset points")
    ax.set_aspect(1 / math.cos(math.radians(lat0)))
    ax.set_title(f"{title}: {res['nodes']} sân bay, {res['undirected_edges']} tuyến · Louvain {res['louvain_n']} cộng đồng, Q = {vn(res['modularity_louvain'], 3)}")
    ax.set_xlabel("Kinh độ"); ax.set_ylabel("Vĩ độ")
    plt.tight_layout(); plt.savefig(f"{out_dir}/fig_map_communities.png", dpi=160); plt.close()
    # 4. do ben
    fig, ax = plt.subplots(figsize=(6.5, 4))
    for k, lab, col in [("rob_random", "Ngẫu nhiên", "#1baf7a"), ("rob_betw", "Theo Betweenness", "#eda100"), ("rob_degree", "Theo Degree", "#c2185b")]:
        x, y = zip(*res[k]); ax.plot(np.array(x) * 100, np.array(y) * 100, lw=2, color=col, label=lab)
    ax.axhline(50, color="#7a8896", ls=":", lw=1)
    ax.set_xlabel("% sân bay bị loại"); ax.set_ylabel("% còn trong GCC"); ax.legend(frameon=False)
    ax.set_title(f"{title}: độ bền mạng"); plt.tight_layout(); plt.savefig(f"{out_dir}/fig_robustness.png", dpi=160); plt.close()
