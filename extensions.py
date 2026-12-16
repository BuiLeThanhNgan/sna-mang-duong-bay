"""
SAU HUONG PHAN TICH MO RONG (ngoai phat hien cong dong) tren mang duong bay.
Chay:  python extensions.py            (doc out/nodes.csv, out/edges_weighted.csv, out/flights_clean.csv)
       python extensions.py --only sir (chay mot huong)
Ket qua: ext_out/*.json, ext_out/*.png

  1. linkpred : Du doan lien ket (tuyen bay moi) - CN, Jaccard, Adamic-Adar, Resource Allocation, PA
  2. sir      : Mo phong lan truyen dich benh SIR + so sanh chien luoc dong cua san bay
  3. core     : Phan ra k-core va he so rich-club
  4. airline  : Mang hai phia hang bay - san bay, chieu thanh mang canh tranh giua cac hang
  5. holes    : Lo hong cau truc (Burt): constraint, effective size
  6. temporal : Mang theo thoi gian (theo ngay / theo dot cao)
"""
import argparse, json, os, random, math
from collections import Counter, defaultdict
import numpy as np, pandas as pd, networkx as nx
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

OUT = "ext_out"
os.makedirs(OUT, exist_ok=True)
plt.rcParams.update({"font.size": 10, "axes.spines.top": False, "axes.spines.right": False})
C = {"blue": "#2a78d6", "orange": "#eb6834", "green": "#1baf7a", "red": "#c2185b", "gray": "#7a8896", "purple": "#6250d6"}

nodes = pd.read_csv("out/nodes.csv").set_index("id")
edges = pd.read_csv("out/edges_weighted.csv")
IATA = lambda v: nodes.at[v, "iata"] if isinstance(nodes.at[v, "iata"], str) else v


def build():
    G = nx.DiGraph()
    G.add_weighted_edges_from(edges[["src_id", "dst_id", "weight"]].itertuples(index=False))
    U = nx.Graph()
    for a, b, w in G.edges(data="weight"):
        U.add_edge(a, b, weight=U[a][b]["weight"] + w if U.has_edge(a, b) else w)
    L = U.subgraph(max(nx.connected_components(U), key=len)).copy()
    return G, U, L


def save(name, obj):
    json.dump(obj, open(f"{OUT}/{name}.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1, default=float)


# ============================================================ 1. DU DOAN LIEN KET
def link_prediction(L, frac=0.1, seed=42):
    rng = random.Random(seed)
    E = list(L.edges())
    rng.shuffle(E)
    k = int(len(E) * frac)
    test, train_edges = E[:k], E[k:]
    T = nx.Graph(); T.add_nodes_from(L); T.add_edges_from(train_edges)
    nodes_l = list(L)
    # mau am: cap khong co canh trong do thi goc
    neg = set()
    while len(neg) < k:
        a, b = rng.sample(nodes_l, 2)
        if not L.has_edge(a, b):
            neg.add((a, b))
    neg = list(neg)
    methods = {
        "Common Neighbors": lambda P: [(u, v, len(list(nx.common_neighbors(T, u, v)))) for u, v in P],
        "Jaccard": lambda P: list(nx.jaccard_coefficient(T, P)),
        "Adamic-Adar": lambda P: list(nx.adamic_adar_index(T, P)),
        "Resource Allocation": lambda P: list(nx.resource_allocation_index(T, P)),
        "Preferential Attachment": lambda P: list(nx.preferential_attachment(T, P)),
    }
    res = {}
    for name, f in methods.items():
        pos = np.array([s for *_, s in f(test)], float)
        ng = np.array([s for *_, s in f(neg)], float)
        # AUC = xac suat diem cua mot canh that > diem cua mot cap ngau nhien (tinh ca hoa = 0.5)
        auc = ((pos[:, None] > ng[None, :]).mean() + 0.5 * (pos[:, None] == ng[None, :]).mean())
        # Precision@k: trong k cap diem cao nhat (giua canh bi an + mau am), bao nhieu la canh that
        lab = np.r_[np.ones(len(pos)), np.zeros(len(ng))]
        sc = np.r_[pos, ng] + np.random.default_rng(seed).random(len(lab)) * 1e-9
        top = np.argsort(-sc)[: len(pos)]
        res[name] = {"AUC": round(float(auc), 4), "Precision@k": round(float(lab[top].mean()), 4)}
        print(f"  {name:24s} AUC={auc:.4f}  Precision@{len(pos)}={lab[top].mean():.4f}")
    # Tuyen tiem nang tren TOAN mang: cap chua noi, diem Resource Allocation cao nhat
    cand = set()
    for v in L:
        for u in L[v]:
            for w in L[u]:
                if w != v and not L.has_edge(v, w) and v < w:
                    cand.add((v, w))
    def km(a, b):
        p1, p2 = math.radians(nodes.at[a, "lat"]), math.radians(nodes.at[b, "lat"])
        dl = math.radians(nodes.at[b, "lon"] - nodes.at[a, "lon"])
        return 6371 * 2 * math.asin(math.sqrt(math.sin((p2 - p1) / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2))
    cand = {(a, b) for a, b in cand if km(a, b) >= 300}   # bo cap cung mot vung do thi (vd EWR-JFK)
    scored = sorted(nx.resource_allocation_index(L, cand), key=lambda x: -x[2])[:20]
    best = [{"tuyen": f"{IATA(a)} – {IATA(b)}", "thanh_pho": f"{nodes.at[a,'city']} – {nodes.at[b,'city']}",
             "km": round(km(a, b)), "RA": round(s, 3), "lang_gieng_chung": len(list(nx.common_neighbors(L, a, b)))} for a, b, s in scored]
    save("1_link_prediction", {"test_edges": k, "results": res, "top_new_routes": best})

    fig, ax = plt.subplots(figsize=(7, 3.6))
    names = list(res); auc = [res[n]["AUC"] for n in names]
    ax.barh(names, auc, color=C["blue"]); ax.axvline(0.5, color=C["gray"], ls="--", lw=1)
    for i, v in enumerate(auc):
        ax.text(v + 0.005, i, f"{v:.3f}".replace(".", ","), va="center")
    ax.set_xlim(0.4, 1.02); ax.set_xlabel("AUC (0,5 = đoán ngẫu nhiên)")
    ax.set_title(f"Dự đoán liên kết: ẩn {k} tuyến (10%), đánh giá AUC"); ax.invert_yaxis()
    plt.tight_layout(); plt.savefig(f"{OUT}/1_link_prediction.png", dpi=160); plt.close()
    return res


# ============================================================ 2. LAN TRUYEN SIR
def sir_runs(L, seed_node, beta, gamma=0.25, runs=60, removed=(), steps=60, rng_seed=1):
    """SIR roi rac theo ngay. Xac suat lay qua canh u-v moi ngay: 1 - exp(-beta * w_uv / w_mean)."""
    rng = np.random.default_rng(rng_seed)
    H = L.subgraph(set(L) - set(removed))
    if seed_node not in H:
        return None
    wmean = np.mean([w for *_, w in H.edges(data="weight")])
    nbrs = {v: [(u, 1 - math.exp(-beta * d["weight"] / wmean)) for u, d in H[v].items()] for v in H}
    n = H.number_of_nodes()
    curves, finals, arrival = [], [], defaultdict(list)
    for r in range(runs):
        state = {v: 0 for v in H}; state[seed_node] = 1
        infected = {seed_node}; curve = [1]; t_inf = {seed_node: 0}
        for t in range(1, steps + 1):
            new = set()
            for v in infected:
                for u, p in nbrs[v]:
                    if state[u] == 0 and rng.random() < p:
                        new.add(u)
            rec = {v for v in infected if rng.random() < gamma}
            for u in new:
                state[u] = 1; t_inf[u] = t
            for v in rec:
                state[v] = 2
            infected = (infected - rec) | new
            curve.append(sum(1 for s in state.values() if s >= 1))
        curves.append(curve); finals.append(curve[-1] / n)
        for v, t in t_inf.items():
            arrival[v].append(t)
    return {"curve": np.mean(curves, 0) / len(L), "final": float(np.mean(finals)), "arrival": arrival, "n": n}


def sir(L, bc, beta=0.2, K=50):
    seeds = {"ORD": "KORD", "HAN": "VVNB", "LHR": "EGLL", "SYD": "YSSY"}
    out = {"beta": beta, "gamma": 0.25, "closed": K,
           "note": "Moi buoc = 1 ngay; xac suat lay qua tuyen ti le voi so chuyen; ket qua trung binh 60 lan."}
    t_at = lambda c, x: int(np.argmax(c >= x)) if (c >= x).any() else None
    fig, axes = plt.subplots(1, 2, figsize=(11, 4))
    for (code, v), col in zip(seeds.items(), [C["red"], C["blue"], C["green"], C["orange"]]):
        r = sir_runs(L, v, beta)
        out[f"seed_{code}"] = {"final_share": round(r["final"], 3), "days_to_25pct": t_at(r["curve"], .25),
                               "days_to_50pct": t_at(r["curve"], .5)}
        axes[0].plot(r["curve"] * 100, color=col, lw=2, label=f"Khởi phát tại {code}")
        if code == "HAN":
            arr = {IATA(k): float(np.mean(t)) for k, t in r["arrival"].items() if len(t) >= 30}
            out["seed_HAN"]["earliest_arrivals"] = {k: round(x, 1) for k, x in sorted(arr.items(), key=lambda x: x[1])[1:16]}
    axes[0].set_xlabel("Ngày"); axes[0].set_ylabel("% sân bay đã nhiễm"); axes[0].legend(frameon=False)
    axes[0].set_title("Lan truyền SIR theo nơi khởi phát")
    deg = dict(L.degree()); strengths = dict(L.degree(weight="weight"))
    rng = random.Random(7)
    pick = lambda d: [x for x in sorted(d, key=d.get, reverse=True) if x != "VVNB"][:K]
    strategies = {"Không can thiệp": [], "Ngẫu nhiên": rng.sample([x for x in L if x != "VVNB"], K),
                  "Theo Degree": pick(deg), "Theo Betweenness": pick(bc), "Theo số chuyến": pick(strengths)}
    out["interventions_seed_HAN"] = {}
    for (name, rem), col in zip(strategies.items(), [C["gray"], C["green"], C["orange"], C["red"], C["purple"]]):
        r = sir_runs(L, "VVNB", beta, removed=rem)
        out["interventions_seed_HAN"][name] = {"final_share": round(r["final"], 3), "days_to_25pct": t_at(r["curve"], .25)}
        axes[1].plot(r["curve"] * 100, color=col, lw=2, label=f"{name}: {r['final']*100:.0f}%".replace(".", ","))
    axes[1].set_xlabel("Ngày"); axes[1].set_ylabel("% sân bay đã nhiễm")
    axes[1].set_title(f"Đóng {K} sân bay trước khi dịch bùng phát tại HAN"); axes[1].legend(frameon=False, fontsize=8)
    plt.tight_layout(); plt.savefig(f"{OUT}/2_sir.png", dpi=160); plt.close()
    save("2_sir", out)
    print("  ", {k: v for k, v in out.items() if k.startswith(("seed", "interv"))})


# ============================================================ 3. K-CORE & RICH-CLUB
def core_richclub(L):
    H = nx.Graph(L.edges())
    core = nx.core_number(H)
    kmax = max(core.values())
    inner = sorted((v for v, c in core.items() if c == kmax), key=lambda v: -H.degree(v))
    dist = Counter(core.values())
    rc = nx.rich_club_coefficient(H, normalized=False)
    R = nx.random_reference(H, niter=2, seed=3) if False else None
    # chuan hoa bang mang ngau nhien giu nguyen bac (double edge swap)
    Hr = H.copy(); nx.double_edge_swap(Hr, nswap=4 * H.number_of_edges(), max_tries=10**7, seed=3)
    rcr = nx.rich_club_coefficient(Hr, normalized=False)
    ks = [k for k in sorted(rc) if k in rcr and rcr[k] > 0 and k <= 150]
    rho = {k: rc[k] / rcr[k] for k in ks}
    out = {"max_core": kmax, "core_size": len(inner), "core_members": [IATA(v) for v in inner],
           "core_countries": Counter(nodes.loc[inner, "country"]).most_common(10),
           "core_distribution": dict(sorted(dist.items())),
           "rich_club_rho": {k: round(rho[k], 3) for k in ks if k % 10 == 0}}
    save("3_kcore_richclub", out)
    fig, axes = plt.subplots(1, 2, figsize=(11, 3.8))
    axes[0].bar(list(dist), list(dist.values()), color=C["blue"])
    axes[0].set_xlabel("Chỉ số core k"); axes[0].set_ylabel("Số sân bay"); axes[0].set_title(f"Phân rã k-core (lõi trong cùng: k = {kmax}, {len(inner)} sân bay)")
    axes[1].plot(ks, [rc[k] for k in ks], color=C["red"], lw=2, label="Mạng thật φ(k)")
    axes[1].plot(ks, [rcr[k] for k in ks], color=C["gray"], lw=2, ls="--", label="Mạng ngẫu nhiên cùng bậc")
    ax2 = axes[1].twinx(); ax2.plot(ks, [rho[k] for k in ks], color=C["orange"], lw=1.5, label="ρ = φ / φ_rand")
    ax2.axhline(1, color=C["orange"], lw=0.8, ls=":"); ax2.set_ylabel("ρ(k)")
    axes[1].set_xlabel("Bậc k"); axes[1].set_ylabel("Hệ số rich-club φ(k)"); axes[1].set_title("Rich-club: các hub có nối chặt với nhau?")
    h1, l1 = axes[1].get_legend_handles_labels(); h2, l2 = ax2.get_legend_handles_labels()
    axes[1].legend(h1 + h2, l1 + l2, frameon=False, fontsize=8, loc="upper left")
    plt.tight_layout(); plt.savefig(f"{OUT}/3_kcore_richclub.png", dpi=160); plt.close()
    print(f"   max core {kmax}, {len(inner)} san bay; rho(k=50)={rho.get(50, float('nan')):.2f}")
    return core


# ============================================================ 4. MANG HANG BAY - SAN BAY
def airline_network():
    f = pd.read_csv("out/flights_clean.csv", usecols=["estDepartureAirport", "estArrivalAirport", "airline"])
    cnt = f.airline.value_counts()
    keep = cnt[cnt >= 50].index
    f = f[f.airline.isin(keep)]
    inc = defaultdict(Counter)
    for a, d, al in f.itertuples(index=False):
        inc[al][a] += 1; inc[al][d] += 1
    B = nx.Graph()
    for al, c in inc.items():
        B.add_node(al, bipartite=0)
        for ap, w in c.items():
            B.add_node(ap, bipartite=1); B.add_edge(al, ap, weight=w)
    airlines = list(inc)
    P = nx.bipartite.overlap_weighted_projected_graph(B, airlines, jaccard=True)
    P.remove_edges_from([(a, b) for a, b, w in P.edges(data="weight") if w < 0.05])
    P.remove_nodes_from([v for v in list(P) if P.degree(v) == 0])
    comms = sorted(nx.community.louvain_communities(P, weight="weight", seed=42), key=len, reverse=True)
    pairs = sorted(P.edges(data="weight"), key=lambda x: -x[2])[:15]
    dc = nx.degree_centrality(P); bc = nx.betweenness_centrality(P, weight=None)
    out = {"airlines": len(airlines), "airline_min_flights": 50, "bipartite_edges": B.number_of_edges(),
           "projection_edges": P.number_of_edges(), "density": round(nx.density(P), 4),
           "most_similar_pairs_jaccard": [{"cap": f"{a} – {b}", "jaccard": round(w, 3)} for a, b, w in pairs],
           "airports_per_airline_top": {al: len(inc[al]) for al in sorted(inc, key=lambda x: -len(inc[x]))[:10]},
           "central_airlines_betweenness": [k for k in sorted(bc, key=bc.get, reverse=True)[:10]],
           "communities": [sorted(c, key=lambda x: -cnt[x])[:8] for c in comms[:8]],
           "modularity": round(nx.community.modularity(P, comms, weight="weight"), 3)}
    save("4_airline_network", out)
    fig, ax = plt.subplots(figsize=(9, 7))
    pos = nx.spring_layout(P, weight="weight", seed=3, k=0.25)
    cid = {v: i for i, c in enumerate(comms) for v in c}
    pal = list(C.values()) + ["#e87ba4", "#008300", "#eda100"]
    strong = [(a, b) for a, b, w in P.edges(data="weight") if w >= 0.2]
    nx.draw_networkx_edges(P, pos, edgelist=strong, alpha=0.12, width=0.6, ax=ax)
    nx.draw_networkx_nodes(P, pos, node_size=[15 + cnt[v] / 12 for v in P], node_color=[pal[cid[v] % len(pal)] for v in P], ax=ax, linewidths=0.5, edgecolors="white")
    for v in sorted(P, key=lambda x: -cnt[x])[:24]:
        ax.annotate(v, pos[v], fontsize=8, fontweight="bold", xytext=(5, 4), textcoords="offset points")
    from matplotlib.lines import Line2D
    regions = ["Châu Âu", "Mỹ", "Châu Á – Thái Bình Dương", "Mỹ Latinh"]
    ax.legend([Line2D([], [], marker="o", ls="", color=pal[i]) for i in range(min(4, len(comms)))],
              [f"{regions[i]}: {', '.join(sorted(comms[i], key=lambda x: -cnt[x])[:4])}" for i in range(min(4, len(comms)))],
              frameon=False, loc="lower left", fontsize=8)
    ax.set_title(f"Mạng hãng bay chiếu từ mạng hai phía hãng–sân bay ({P.number_of_nodes()} hãng, cạnh = Jaccard sân bay chung ≥ 0,2)")
    ax.axis("off"); plt.tight_layout(); plt.savefig(f"{OUT}/4_airline_network.png", dpi=160); plt.close()
    print(f"   {len(airlines)} hang, {len(comms)} nhom, Q={out['modularity']}")


# ============================================================ 5. LO HONG CAU TRUC
def structural_holes(L, bc):
    H = nx.Graph(L.edges())
    es = nx.effective_size(H)
    cons = nx.constraint(H)
    df = pd.DataFrame({"iata": [IATA(v) for v in H], "degree": [H.degree(v) for v in H],
                       "effective_size": [es[v] for v in H], "constraint": [cons[v] for v in H],
                       "betweenness": [bc[v] for v in H]})
    df["efficiency"] = df.effective_size / df.degree
    df = df[df.degree >= 5]
    from scipy.stats import spearmanr
    out = {"top_brokers_low_constraint": df.nsmallest(12, "constraint")[["iata", "degree", "constraint", "effective_size"]].round(3).to_dict("records"),
           "spearman_constraint_vs_betweenness": round(spearmanr(df.constraint, df.betweenness)[0], 3),
           "spearman_effsize_vs_betweenness": round(spearmanr(df.effective_size, df.betweenness)[0], 3),
           "high_efficiency_brokers": df[df.degree >= 15].nlargest(10, "efficiency")[["iata", "degree", "efficiency"]].round(3).to_dict("records")}
    save("5_structural_holes", out)
    fig, ax = plt.subplots(figsize=(7, 4.5))
    ax.scatter(df.constraint, df.betweenness, s=8 + df.degree / 2, color=C["blue"], alpha=0.5)
    lab = df.nlargest(8, "betweenness").reset_index(drop=True)
    for i, r in lab.iterrows():
        ax.annotate(r.iata, (r.constraint, r.betweenness), fontsize=8, fontweight="bold",
                    xytext=(18 + 22 * (i % 4), -10 - 14 * (i // 4)), textcoords="offset points",
                    arrowprops=dict(arrowstyle="-", color=C["gray"], lw=0.5))
    ax.set_xscale("log"); ax.set_yscale("log")
    ax.set_xlabel("Constraint (Burt) – càng thấp càng là môi giới"); ax.set_ylabel("Betweenness")
    ax.set_title(f"Lỗ hổng cấu trúc: Spearman(constraint, betweenness) = {out['spearman_constraint_vs_betweenness']}".replace(".", ","))
    plt.tight_layout(); plt.savefig(f"{OUT}/5_structural_holes.png", dpi=160); plt.close()
    print("  ", out["top_brokers_low_constraint"][:5])


# ============================================================ 6. MANG THEO THOI GIAN
def temporal():
    f = pd.read_csv("out/flights_clean.csv", usecols=["firstSeen", "estDepartureAirport", "estArrivalAirport"])
    f["day"] = pd.to_datetime(f.firstSeen, unit="s").dt.strftime("%Y-%m-%d")
    f["hour"] = pd.to_datetime(f.firstSeen, unit="s").dt.hour
    vc = f.day.value_counts()
    # chi so sanh cac ngay co cung nguon du lieu (ngay cuoi chi co /flights/all, thieu /flights/departure)
    days = sorted(d for d, n in vc.items() if n >= 0.7 * vc.max())
    partial = sorted(d for d, n in vc.items() if 1000 < n < 0.7 * vc.max())
    snaps, rows = {}, []
    for d in days:
        g = f[f.day == d]
        S = nx.Graph(); S.add_edges_from(zip(g.estDepartureAirport, g.estArrivalAirport))
        S.remove_edges_from(nx.selfloop_edges(S))
        Lc = S.subgraph(max(nx.connected_components(S), key=len))
        bc = nx.betweenness_centrality(Lc, k=300, seed=1)
        snaps[d] = set(frozenset(e) for e in S.edges())
        rows.append({"ngay": d, "chuyen": len(g), "san_bay": S.number_of_nodes(), "tuyen": S.number_of_edges(),
                     "mat_do": round(nx.density(S), 4), "phan_cum": round(nx.average_clustering(S), 3),
                     "GCC": Lc.number_of_nodes(), "top_betweenness": [IATA(v) for v in sorted(bc, key=bc.get, reverse=True)[:5]]})
    jac = {f"{a} vs {b}": round(len(snaps[a] & snaps[b]) / len(snaps[a] | snaps[b]), 3)
           for i, a in enumerate(days) for b in days[i + 1:]}
    allr = set.union(*snaps.values()); persist = set.intersection(*snaps.values())
    out = {"snapshots": rows, "route_jaccard": jac, "routes_any_day": len(allr), "routes_every_day": len(persist),
           "persistent_share": round(len(persist) / len(allr), 3),
           
           "excluded_partial_days": partial,
           "note": "Ngay bi loai chi co du lieu /flights/all (khong co /flights/departure) nen khong so sanh duoc. Du lieu hien co qua ngan; dung analyze_seasonal.py voi du lieu cao theo thang/mua de so sanh theo mua."}
    save("6_temporal", out)
    fig, axes = plt.subplots(1, 2, figsize=(11, 3.6))
    ff = f[f.day.isin(days)]
    rc = Counter(frozenset(p) for p in zip(ff.estDepartureAirport, ff.estArrivalAirport))
    bins = [(2, 2, "2"), (3, 5, "3–5"), (6, 10, "6–10"), (11, 10**9, ">10")]
    share = [100 * np.mean([r in persist for r, c in rc.items() if lo <= c <= hi]) for lo, hi, _ in bins]
    axes[0].bar([b[2] for b in bins], share, color=C["blue"])
    for i, v in enumerate(share):
        axes[0].text(i, v, f"{v:.0f}%", ha="center", va="bottom", fontsize=8)
    axes[0].set_xlabel("Số chuyến trên tuyến trong 2 ngày (tuyến có ≥ 2 chuyến)"); axes[0].set_ylabel("% tuyến lặp lại mọi ngày")
    axes[0].set_title("Tuyến ít chuyến thường chỉ xuất hiện thoáng qua")
    lab = [r["ngay"][5:] for r in rows]
    axes[1].bar(lab, [r["tuyen"] for r in rows], color=C["orange"])
    for i, r in enumerate(rows):
        axes[1].text(i, r["tuyen"], f"{r['tuyen']:,}".replace(",", "."), ha="center", va="bottom", fontsize=8)
    axes[1].set_title(f"Số tuyến mỗi ngày; {out['persistent_share']*100:.0f}% tuyến lặp lại ở mọi ngày".replace(".", ","))
    axes[1].set_ylabel("Số tuyến")
    plt.tight_layout(); plt.savefig(f"{OUT}/6_temporal.png", dpi=160); plt.close()
    print("  ", rows, jac)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--only", default="")
    a = ap.parse_args()
    G, U, L = build()
    todo = a.only.split(",") if a.only else ["linkpred", "sir", "core", "airline", "holes", "temporal"]
    bc = None
    if {"sir", "holes"} & set(todo):
        bc = nx.betweenness_centrality(L)
    for t in todo:
        print(f"== {t}")
        {"linkpred": lambda: link_prediction(L), "sir": lambda: sir(L, bc), "core": lambda: core_richclub(L),
         "airline": airline_network, "holes": lambda: structural_holes(L, bc), "temporal": temporal}[t]()
