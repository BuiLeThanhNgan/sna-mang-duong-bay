"""
THUC NGHIEM: TOI UU ANH HUONG (Influence Maximization) VA CHAN LAN TRUYEN (Influence Blocking)
tren mang Viet Nam mo rong (ACV, noi dia + quoc te) va mang toan cau (OpenSky).

Chay:  python run_influence.py        (can out/, out_acv_intl/ ; xem sna_influence.py)
Ket qua: out_influence/  results.json + hinh fig_im_*.png, fig_block_*.png
"""
import json, os, time
import numpy as np, pandas as pd, networkx as nx
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from sna_influence import ICGraph

OUT = "out_influence"; os.makedirs(OUT, exist_ok=True)
K = 10; R = 300; BETA = 0.05
VN = ["SGN", "HAN", "DAD", "CXR", "PQC", "HPH", "VII", "HUI", "VCA", "DLI", "BMV", "UIH", "THD", "VDH", "PXU", "TBB",
      "VCL", "VCS", "CAH", "DIN", "VKG", "VDO"]
COL = {"Tham lam CELF": "#c8102e", "RIS": "#7b2cbf", "Degree": "#2a78d6", "Bậc có trọng số": "#1b998b",
       "Betweenness": "#eb6834", "PageRank": "#e0a800", "Cầu nối cộng đồng": "#6c757d", "Ngẫu nhiên": "#adb5bd"}
res = {"model": {"type": "Independent Cascade, do thi co huong", "p_uv": "1 - exp(-beta * so chuyen/ngay)", "beta": BETA,
                 "K": K, "R_monte_carlo": R}}


def curve(g, S, R=R):
    return [g.mc_spread([g.idx[v] for v in S[:i]], R, seed=1) for i in range(1, len(S) + 1)]


def im_experiment(name, edges, days, label, cand=None, theta=20000, betas=(0.02, 0.05, 0.1), beta=BETA):
    print(f"\n=== Toi uu anh huong: {name}")
    g = ICGraph(edges, days, beta)
    lv = nx.community.louvain_communities(g.G, weight="weight", seed=42)
    t0 = time.time(); S_g, _, info_g = g.greedy_celf(K, R, seed=0, candidates=cand); print("  CELF", S_g, info_g)
    S_r, est_r, info_r = g.ris_greedy(K, theta, seed=0); print("  RIS ", S_r, info_r)
    heur = g.heuristic_sets(K, lv)
    sets = {"Tham lam CELF": S_g, "RIS": S_r, **heur}
    curves = {k: curve(g, v) for k, v in sets.items()}      # danh gia LAI tat ca bang cung bo Monte Carlo (seed khac) -> cong bang
    sens = {}
    for b in betas:                                          # do nhay theo beta: CELF tren tap ung vien nho de nhanh
        gb = ICGraph(edges, days, b)
        Sb, _, _ = gb.ris_greedy(K, theta, seed=0)
        hb = gb.heuristic_sets(K, lv)
        sens[str(b)] = {"RIS": round(gb.mc_spread([gb.idx[v] for v in Sb], R, seed=1), 2),
                        **{k: round(gb.mc_spread([gb.idx[v] for v in hb[k]], R, seed=1), 2) for k in ["Degree", "Betweenness", "PageRank"]},
                        "n": gb.n}
    lab = lambda S: [label.get(v, v) for v in S]
    out = {"n_nodes": g.n, "n_edges_directed": int(sum(len(x) for x in g.out_nb)),
           "sets": {k: lab(v) for k, v in sets.items()},
           "spread_curve": {k: [round(x, 2) for x in v] for k, v in curves.items()},
           "spread_at_K_pct": {k: round(100 * v[-1] / g.n, 1) for k, v in curves.items()},
           "celf": info_g, "ris": info_r, "ris_estimate": [round(x, 2) for x in est_r],
           "overlap_celf_ris": len(set(S_g) & set(S_r)), "beta_sensitivity": sens,
           "candidates": "tat ca" if cand is None else f"top {len(cand)} theo bac", "beta": beta}
    # hinh
    fig, ax = plt.subplots(figsize=(7.5, 4.4))
    for k, v in curves.items():
        ax.plot(range(1, K + 1), v, marker="o" if k in ("Tham lam CELF", "RIS") else ".", lw=2.2 if k in ("Tham lam CELF", "RIS") else 1.2,
                color=COL[k], label=k, ls="-" if k != "Ngẫu nhiên" else "--")
    ax.set_xlabel("Số sân bay nguồn k"); ax.set_ylabel("Số sân bay bị ảnh hưởng (kỳ vọng)")
    ax.set_title(f"Tối ưu ảnh hưởng – {name} (IC, β = {beta})"); ax.grid(alpha=.3); ax.legend(fontsize=8, ncol=2)
    ax.spines[["top", "right"]].set_visible(False)
    plt.tight_layout(); plt.savefig(f"{OUT}/fig_im_{'world' if name.startswith('Toàn') else 'vn'}.png", dpi=160); plt.close()
    return out


# ---------------------------------------------------------------- du lieu
vi = pd.read_csv("out_acv_intl/edges_weighted.csv"); days_vi = len(json.load(open("out_acv_intl/gateways.json", encoding="utf-8"))["days"])
wn = pd.read_csv("out/nodes.csv"); we = pd.read_csv("out/edges_weighted.csv")
wlab = dict(zip(wn.id, wn.iata.fillna(wn.id)))
# mang toan cau: giu thanh phan lien thong lon nhat
Gw = nx.Graph(); Gw.add_edges_from(zip(we.src_id, we.dst_id)); gcc = max(nx.connected_components(Gw), key=len)
we = we[we.src_id.isin(gcc) & we.dst_id.isin(gcc)]
deg_w = pd.concat([we.src_id, we.dst_id]).value_counts()

res["vn_extended"] = im_experiment("Việt Nam mở rộng", vi, days_vi, {})
res["world"] = im_experiment("Toàn cầu", we, 3, wlab, cand=list(deg_w.index[:300]), theta=30000, betas=(0.005, 0.01, 0.02, 0.05), beta=0.01)

# ---------------------------------------------------------------- chan lan truyen: chon k san bay VN de sang loc
print("\n=== Chan lan truyen (Viet Nam mo rong)")
g = ICGraph(vi, days_vi, BETA)
vn_mask = np.array([v in VN for v in g.nodes])
foreign = [v for v in g.nodes if v not in VN]
# nguon dich: 1 san bay nuoc ngoai, xac suat ti le voi so chuyen toi Viet Nam (cang nhieu khach, cang de du nhap)
fw = vi[vi.src_id.isin(foreign) | vi.dst_id.isin(foreign)].assign(f=lambda d: np.where(d.src_id.isin(foreign), d.src_id, d.dst_id)) \
    .groupby("f").weight.sum()
f_idx = np.array([g.idx[v] for v in fw.index]); f_p = (fw / fw.sum()).values
sampler = lambda rng: [int(rng.choice(f_idx, p=f_p))]
cand_vn = [v for v in VN if v in g.idx]
KB = 6
B_g, curve_g, info_b = g.block_greedy(KB, sampler, cand_vn, R=R, seed=0, count_mask=vn_mask)
print("  greedy", B_g, [round(x, 2) for x in curve_g], info_b)
Gv = g.G.subgraph(cand_vn)
intl = {v: sum(w for u, w in ((u, g.G[v][u]["weight"]) for u in g.G[v]) if u not in VN) for v in cand_vn}
top = lambda d: [v for v, _ in sorted(d.items(), key=lambda x: (-x[1], x[0]))]
deg_all = dict(g.G.degree()); bc_all = nx.betweenness_centrality(g.G)
strategies = {"Tham lam CELF": B_g,
              "Nhiều chuyến quốc tế nhất": top(intl)[:KB],
              "Degree": top({v: deg_all[v] for v in cand_vn})[:KB],
              "Betweenness": top({v: bc_all[v] for v in cand_vn})[:KB],
              "Ngẫu nhiên (TB 20 lần)": None}
bcurves = {k: [round(g.block_eval(v[:i], sampler, R, seed=7, count_mask=vn_mask), 3) for i in range(0, KB + 1)] for k, v in strategies.items() if v}
rs = [list(np.random.default_rng(100 + j).choice(cand_vn, KB, replace=False)) for j in range(20)]
bcurves["Ngẫu nhiên (TB 20 lần)"] = [round(float(np.mean([g.block_eval(r[:i], sampler, 100, seed=7, count_mask=vn_mask) for r in rs])), 3) for i in range(0, KB + 1)]
strategies["Ngẫu nhiên (TB 20 lần)"] = "20 tap ngau nhien"
res["blocking"] = {"scenario": "Dich bung phat o 1 san bay nuoc ngoai (xac suat ti le so chuyen toi VN); chon k san bay VN de sang loc "
                               "(chan hoan toan); muc tieu: giam ky vong so san bay VN bi anh huong",
                   "n_vn_airports": int(vn_mask.sum()), "K": KB, "sets": strategies, "curves": bcurves, "greedy_info": info_b,
                   "top_sources": {k: round(float(v), 3) for k, v in (fw / fw.sum()).sort_values(ascending=False).head(8).items()}}
fig, ax = plt.subplots(figsize=(7.5, 4.4))
bcol = {"Tham lam CELF": "#c8102e", "Nhiều chuyến quốc tế nhất": "#eb6834", "Degree": "#2a78d6", "Betweenness": "#1b998b", "Ngẫu nhiên (TB 20 lần)": "#adb5bd"}
for k, v in bcurves.items():
    ax.plot(range(0, KB + 1), v, marker="o", color=bcol[k], label=k, lw=2.2 if k == "Tham lam CELF" else 1.3, ls="--" if k.startswith("Ngẫu") else "-")
ax.set_xlabel("Số sân bay Việt Nam được sàng lọc (k)"); ax.set_ylabel("Số sân bay VN bị ảnh hưởng (kỳ vọng)")
ax.set_title("Chặn lan truyền từ nước ngoài vào Việt Nam (IC, β = %.2f)" % BETA); ax.grid(alpha=.3); ax.legend(fontsize=8)
ax.spines[["top", "right"]].set_visible(False)
plt.tight_layout(); plt.savefig(f"{OUT}/fig_block_vn.png", dpi=160); plt.close()

json.dump(res, open(f"{OUT}/results.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1, default=str)
print(json.dumps({k: (v if k != "world" and k != "vn_extended" else {x: v[x] for x in ["sets", "spread_at_K_pct", "celf", "ris", "overlap_celf_ris", "beta_sensitivity"]}) for k, v in res.items()},
                 ensure_ascii=False, indent=1, default=str))
