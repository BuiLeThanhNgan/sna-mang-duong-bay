"""
KIEM TRA DO BEN CUA TRUC CHINH THEO MUA: chay lai bai toan toi da hoa lan truyen tren 10 mang theo thang
(ngay 15 cua thang 1..10/2026, OpenSky) de tra loi: ket luan co phu thuoc thoi diem lay mau 3 ngay thang 10 khong?
  (a) Mo hinh IC (beta = 0,01, trong so = chuyen/ngay), k = 10: Degree, PageRank, CC-CELF, CC-CELF+ (de xuat), RIS.
      Danh gia lai bang 300 lan Monte Carlo doc lap. Thu tu phuong phap qua cac thang.
  (b) Mo hinh dich benh SEIR, k = 5: Degree, PageRank, RIS tren IC thay the (beta = 0,1 nhu muc 12.1.10), CC-CELF+ (de xuat).
  (c) On dinh tap nguon: Jaccard giua tap nguon cac thang; san bay xuat hien thuong xuyen nhat.
Chay: python run_im_season.py  -> out_influence/im_season.json, fig_im_season.png
"""
import json, os, time, glob
import numpy as np, pandas as pd, networkx as nx
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from sna_influence import ICGraph, community_candidates
from im_lib import RRIndex, cc_plus, SEIR, lazy_greedy

OUT = "out_influence"; K, KS = 10, 5; R_EVAL = 300; R_SEIR_SEL = 30; R_SEIR_EVAL = 150
months = sorted(d for d in glob.glob("out_season/2026-*") if os.path.exists(f"{d}/edges_weighted.csv"))
lab_all = {}
for d in months:
    if os.path.exists(f"{d}/nodes.csv"):
        n = pd.read_csv(f"{d}/nodes.csv"); lab_all.update(dict(zip(n.id, n.iata.fillna(n.id))))
for f in ["out/nodes.csv"]:
    if os.path.exists(f):
        n = pd.read_csv(f); lab_all.update(dict(zip(n.id, n.iata.fillna(n.id))))
L = lambda v: str(lab_all.get(v, v))

res = {"setup": {"K_IC": K, "K_SEIR": KS, "beta_IC": 0.01, "beta_IC_thay_the_SEIR": 0.1, "R_danh_gia": R_EVAL}, "months": {}}
for d in months:
    m = os.path.basename(d); t0 = time.time()
    e = pd.read_csv(f"{d}/edges_weighted.csv")
    G = nx.Graph(); G.add_edges_from(zip(e.src_id, e.dst_id)); gcc = max(nx.connected_components(G), key=len)
    e = e[e.src_id.isin(gcc) & e.dst_id.isin(gcc)]
    g = ICGraph(e, 1, 0.01); idx = g.idx
    ev = lambda S: round(g.mc_spread([idx[v] for v in S], R_EVAL, seed=777), 2)
    row = {"n": g.n, "tuyen": g.G.number_of_edges(), "IC": {}, "SEIR": {}}
    wdeg = dict(g.G.degree(weight="weight"))
    sets = {"Degree": sorted(wdeg, key=lambda v: -wdeg[v])[:K]}
    pr = nx.pagerank(g.G, weight="weight"); sets["PageRank"] = sorted(pr, key=lambda v: -pr[v])[:K]
    tt = time.time(); cand, _ = community_candidates(g.G, 5, min_size=5); S, _, _ = g.greedy_celf(K, 100, seed=0, candidates=cand); sets["CC-CELF"] = S; t_cc = time.time() - tt
    tt = time.time(); S, _, _, _ = cc_plus(g, K, R=100, seed=0); sets["CC-CELF+ (đề xuất)"] = S; t_ccp = time.time() - tt
    tt = time.time(); S, _, _ = g.ris_greedy(K, 20000, seed=0); sets["RIS"] = S; t_ris = time.time() - tt
    secs = {"CC-CELF": t_cc, "CC-CELF+ (đề xuất)": t_ccp, "RIS": t_ris}
    for k, S in sets.items():
        row["IC"][k] = {"sigma": ev(S), "giay": round(secs.get(k, 0), 1), "tap": [L(v) for v in S]}
    # SEIR
    sm = SEIR(e, 1)
    evs = lambda S: round(float(sm.run([sm.idx[v] for v in S], R_SEIR_EVAL, 4242)), 2)
    gi = ICGraph(e, 1, 0.1)
    ss = {"Degree": sets["Degree"][:KS], "PageRank": sets["PageRank"][:KS]}
    tt = time.time(); ss["RIS trên IC thay thế"] = gi.ris_greedy(KS, 20000, seed=0)[0]; ts_ris = time.time() - tt
    tt = time.time()
    pilot = RRIndex(gi, 2000, seed=1000).greedy(3 * KS)
    cset = list(dict.fromkeys([sm.idx[c] for c in cand] + [sm.idx[gi.nodes[p]] for p in pilot]))
    S, _, _ = lazy_greedy(sm, KS, cset, R_SEIR_SEL, 0); ss["CC-CELF+ (đề xuất)"] = [sm.nodes[i] for i in S]; ts_ccp = time.time() - tt
    sec2 = {"RIS trên IC thay thế": ts_ris, "CC-CELF+ (đề xuất)": ts_ccp}
    for k, S in ss.items():
        row["SEIR"][k] = {"o_dich": evs(S), "giay": round(sec2.get(k, 0), 1), "tap": [L(v) for v in S]}
    res["months"][m] = row
    print(m, f"n={g.n}", {k: v["sigma"] for k, v in row["IC"].items()}, {k: v["o_dich"] for k, v in row["SEIR"].items()}, f"{time.time() - t0:.0f}s", flush=True)
    json.dump(res, open(f"{OUT}/im_season.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)

# ---------------- tong hop
M = list(res["months"])
def jacc(a, b): a, b = set(a), set(b); return len(a & b) / len(a | b)
summ = {"IC": {}, "SEIR": {}}
for mod, key in [("IC", "sigma"), ("SEIR", "o_dich")]:
    meths = list(res["months"][M[0]][mod])
    for k in meths:
        vals = [res["months"][m][mod][k][key] for m in M]
        tapl = [res["months"][m][mod][k]["tap"] for m in M]
        js = [jacc(tapl[i], tapl[j]) for i in range(len(M)) for j in range(i + 1, len(M))]
        from collections import Counter
        cnt = Counter(v for t in tapl for v in t)
        summ[mod][k] = {"TB": round(float(np.mean(vals)), 2), "min": min(vals), "max": max(vals),
                        "jaccard_TB": round(float(np.mean(js)), 3), "hay_chon": cnt.most_common(8)}
    # ti so so voi tot nhat moi thang va so thang thang
    best = {m: max(res["months"][m][mod][k][key] for k in meths) for m in M}
    for k in meths:
        summ[mod][k]["ti_le_so_voi_tot_nhat_TB"] = round(float(np.mean([res["months"][m][mod][k][key] / best[m] for m in M])), 3)
        summ[mod][k]["so_thang_tot_nhat"] = sum(res["months"][m][mod][k][key] >= best[m] - 1e-9 for m in M)
ic = summ["IC"]
summ["IC_thu_tu"] = {"CC-CELF+ >= CC-CELF (so thang)": sum(res["months"][m]["IC"]["CC-CELF+ (đề xuất)"]["sigma"] >= res["months"][m]["IC"]["CC-CELF"]["sigma"] - 0.5 for m in M),
                     "CC-CELF+ > Degree": sum(res["months"][m]["IC"]["CC-CELF+ (đề xuất)"]["sigma"] > res["months"][m]["IC"]["Degree"]["sigma"] for m in M),
                     "RIS >= CC-CELF+": sum(res["months"][m]["IC"]["RIS"]["sigma"] >= res["months"][m]["IC"]["CC-CELF+ (đề xuất)"]["sigma"] for m in M)}
summ["SEIR_thu_tu"] = {"CC-CELF+ > RIS thay the": sum(res["months"][m]["SEIR"]["CC-CELF+ (đề xuất)"]["o_dich"] > res["months"][m]["SEIR"]["RIS trên IC thay thế"]["o_dich"] for m in M),
                       "CC-CELF+ >= PageRank": sum(res["months"][m]["SEIR"]["CC-CELF+ (đề xuất)"]["o_dich"] >= res["months"][m]["SEIR"]["PageRank"]["o_dich"] - 0.5 for m in M),
                       "CC-CELF+ >= Degree": sum(res["months"][m]["SEIR"]["CC-CELF+ (đề xuất)"]["o_dich"] >= res["months"][m]["SEIR"]["Degree"]["o_dich"] - 0.5 for m in M)}
res["tong_hop"] = summ
json.dump(res, open(f"{OUT}/im_season.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(json.dumps(summ, ensure_ascii=False, indent=1)[:3000])

# ---------------- hinh
C = {"Degree": "#2a78d6", "PageRank": "#e0a800", "CC-CELF": "#74c69d", "CC-CELF+ (đề xuất)": "#0b6e4f", "RIS": "#7b2cbf", "RIS trên IC thay thế": "#7b2cbf"}
xs = [int(m[5:7]) for m in M]
fig, ax = plt.subplots(1, 2, figsize=(14, 4.3))
for k in res["months"][M[0]]["IC"]:
    ax[0].plot(xs, [res["months"][m]["IC"][k]["sigma"] for m in M], "o-", c=C[k], label=k, lw=2.4 if "đề xuất" in k else 1.5)
for k in res["months"][M[0]]["SEIR"]:
    ax[1].plot(xs, [res["months"][m]["SEIR"][k]["o_dich"] for m in M], "o-", c=C[k], label=k, lw=2.4 if "đề xuất" in k else 1.5)
ax[0].set_title("Mô hình IC (k = 10): độ lan truyền kỳ vọng σ(S) theo tháng", fontsize=10); ax[1].set_title("Mô hình SEIR (k = 5): số sân bay có ổ dịch trong 30 ngày", fontsize=10)
for a in ax:
    a.set_xlabel("Tháng (ngày 15, năm 2026)"); a.set_xticks(xs); a.legend(fontsize=8); a.grid(alpha=.3); a.spines[["top", "right"]].set_visible(False)
plt.tight_layout(); plt.savefig(f"{OUT}/fig_im_season.png", dpi=160); plt.close()
print("done")
