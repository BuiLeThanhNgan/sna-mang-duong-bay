"""
TOPIC 3 - TOI DA HOA ANH HUONG: so sanh day du theo yeu cau Final project.
  Phuong phap: CELF (day du), CC-CELF (DE XUAT: loc ung vien theo cong dong), RIS, Degree, PageRank, Betweenness, Ngau nhien.
  Mo hinh lan truyen: IC va LT.  Mang: Toan cau (OpenSky, 1.395 nut) va Viet Nam mo rong (ACV, 160 nut).
  Danh gia: do lan truyen ky vong theo ngan sach k (Monte Carlo doc lap, R_eval), thoi gian chay, so lan danh gia,
            do nhay tham so (beta cua IC, m cua CC-CELF).
Chay: python run_im_v2.py   -> out_influence/im_v2.json, fig_im2_*.png
"""
import json, time, os
import numpy as np, pandas as pd, networkx as nx
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from sna_influence import ICGraph, LTGraph, community_candidates

OUT = "out_influence"; os.makedirs(OUT, exist_ok=True)
K = 10; R_SEL = 200; R_EVAL = 500
COL = {"CELF": "#c8102e", "CC-CELF (đề xuất)": "#0b6e4f", "RIS": "#7b2cbf", "Degree": "#2a78d6", "PageRank": "#e0a800",
       "Betweenness": "#eb6834", "Ngẫu nhiên": "#adb5bd"}


def evaluate(g, S):
    return [round(g.mc_spread([g.idx[v] for v in S[:i]], R_EVAL, seed=12345), 2) for i in range(1, len(S) + 1)]


def run(name, edges, days, model, beta, theta):
    g = ICGraph(edges, days, beta) if model == "IC" else LTGraph(edges, days)
    out = {"n": g.n, "model": model, "beta": beta if model == "IC" else None, "methods": {}}
    def rec(m, S, sec, ev=None):
        out["methods"][m] = {"set": S, "curve": evaluate(g, S), "seconds": round(sec, 2), "evaluations": ev}
        print(f"   {m:<20} {sec:7.1f}s  sigma(K)={out['methods'][m]['curve'][-1]}")
    t = time.time(); S, _, info = g.greedy_celf(K, R_SEL, seed=0); rec("CELF", S, time.time() - t, info["evaluations"])
    t = time.time(); cand, lv = community_candidates(g.G, m_per_comm=5)
    S, _, info = g.greedy_celf(K, R_SEL, seed=0, candidates=cand); rec("CC-CELF (đề xuất)", S, time.time() - t, info["evaluations"])
    out["cc_candidates"] = len(cand); out["n_communities"] = len(lv)
    t = time.time(); S, _, info = g.ris_greedy(K, theta, seed=0); rec("RIS", S, time.time() - t, theta)
    t = time.time(); H = g.heuristic_sets(K, None); sec_h = time.time() - t
    for m in ["Degree", "PageRank", "Betweenness"]: rec(m, H[m], sec_h)
    rnd = np.random.default_rng(0)
    rand_curves = [evaluate(g, list(rnd.choice(g.nodes, K, replace=False))) for _ in range(5)]
    out["methods"]["Ngẫu nhiên"] = {"set": "TB 5 tap", "curve": [round(float(x), 2) for x in np.mean(rand_curves, axis=0)], "seconds": 0}
    return out


wn = pd.read_csv("out/nodes.csv"); we = pd.read_csv("out/edges_weighted.csv")
Gw = nx.Graph(); Gw.add_edges_from(zip(we.src_id, we.dst_id)); gcc = max(nx.connected_components(Gw), key=len)
we = we[we.src_id.isin(gcc) & we.dst_id.isin(gcc)]
lab = dict(zip(wn.id, wn.iata.fillna(wn.id)))
vi = pd.read_csv("out_acv_intl/edges_weighted.csv"); DAYS_VI = len(json.load(open("out_acv_intl/gateways.json", encoding="utf-8"))["days"])

res = {"setup": {"K": K, "R_chon": R_SEL, "R_danh_gia": R_EVAL, "IC": "p_uv = 1 - exp(-beta * chuyen/ngay)",
                 "LT": "b_uv = w_uv / tong w vao v, nguong ~ U(0,1)", "CC-CELF": "m = 5 nut bac trong so cao nhat moi cong dong Louvain"}}
for key, name, E, days, beta, theta in [("world", "Toàn cầu", we, 3, 0.01, 30000), ("vn", "Việt Nam mở rộng", vi, DAYS_VI, 0.05, 20000)]:
    for model in ["IC", "LT"]:
        print(f"\n== {name} / {model}")
        r = run(name, E, days, model, beta, theta)
        if key == "world":
            for m in r["methods"].values():
                if isinstance(m["set"], list): m["set"] = [lab.get(v, v) for v in m["set"]]
        res[f"{key}_{model}"] = r

# do nhay: beta (IC) va m (CC-CELF) tren mang toan cau
print("\n== Do nhay")
sens = {"beta": {}, "m": {}}
for b in [0.005, 0.01, 0.02]:
    g = ICGraph(we, 3, b); row = {}
    for m, f in [("RIS", lambda: g.ris_greedy(K, 30000)[0]), ("CC-CELF (đề xuất)", lambda: g.greedy_celf(K, R_SEL, candidates=community_candidates(g.G, 5)[0])[0]),
                 ("Degree", lambda: g.heuristic_sets(K)["Degree"])]:
        t = time.time(); S = f(); row[m] = {"sigma": round(g.mc_spread([g.idx[v] for v in S], R_EVAL, seed=12345), 2), "seconds": round(time.time() - t, 2)}
    sens["beta"][str(b)] = row; print("  beta", b, row)
g = ICGraph(we, 3, 0.01)
for m in [1, 3, 5, 10, 20]:
    t = time.time(); cand, _ = community_candidates(g.G, m); S = g.greedy_celf(K, R_SEL, candidates=cand)[0]
    sens["m"][str(m)] = {"candidates": len(cand), "sigma": round(g.mc_spread([g.idx[v] for v in S], R_EVAL, seed=12345), 2), "seconds": round(time.time() - t, 2)}
    print("  m", m, sens["m"][str(m)])
res["sensitivity_world_IC"] = sens
json.dump(res, open(f"{OUT}/im_v2.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1, default=str)

# hinh: 2x2 duong lan truyen + cot thoi gian
fig, axs = plt.subplots(2, 2, figsize=(11, 7.5))
for ax, key, title in zip(axs.flat, ["world_IC", "world_LT", "vn_IC", "vn_LT"],
                          ["Toàn cầu – IC (β = 0,01)", "Toàn cầu – LT", "VN mở rộng – IC (β = 0,05)", "VN mở rộng – LT"]):
    for m, d in res[key]["methods"].items():
        ax.plot(range(1, K + 1), d["curve"], color=COL[m], label=m, lw=2.2 if m in ("CELF", "CC-CELF (đề xuất)", "RIS") else 1.2,
                ls="--" if m == "Ngẫu nhiên" else "-", marker="o" if m == "CC-CELF (đề xuất)" else None, ms=4)
    ax.set_title(title, fontsize=10); ax.grid(alpha=.3); ax.spines[["top", "right"]].set_visible(False)
    ax.set_xlabel("Ngân sách k"); ax.set_ylabel("σ(S) – số nút bị ảnh hưởng")
axs[0, 0].legend(fontsize=7)
plt.tight_layout(); plt.savefig(f"{OUT}/fig_im2_curves.png", dpi=160); plt.close()
fig, ax = plt.subplots(figsize=(8, 3.6))
ms = ["CELF", "CC-CELF (đề xuất)", "RIS"]; x = np.arange(4); w = 0.26
for i, m in enumerate(ms):
    v = [res[k]["methods"][m]["seconds"] for k in ["world_IC", "world_LT", "vn_IC", "vn_LT"]]
    ax.bar(x + (i - 1) * w, v, w, color=COL[m], label=m)
    for xi, vi in zip(x, v): ax.text(xi + (i - 1) * w, vi * 1.08, f"{vi:.1f}", ha="center", fontsize=7)
ax.set_yscale("log"); ax.set_xticks(x); ax.set_xticklabels(["Toàn cầu IC", "Toàn cầu LT", "VN IC", "VN LT"])
ax.set_ylabel("Thời gian chạy (giây, thang log)"); ax.legend(fontsize=8); ax.spines[["top", "right"]].set_visible(False)
ax.set_title("Chi phí tính toán chọn k = 10 nguồn")
plt.tight_layout(); plt.savefig(f"{OUT}/fig_im2_runtime.png", dpi=160); plt.close()
print("done")
