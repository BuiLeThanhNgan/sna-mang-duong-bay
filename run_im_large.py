"""
TRUC CHINH TREN MANG MO RONG (8.745 nut, out_ext/): toi da hoa lan truyen o quy mo 5.000-10.000 nut.
  (a) IC (beta = 0,01; trong so = chuyen/ngay tinh tren 10 ngay), k = 10:
      Degree, PageRank, CELF day du, CC-CELF, CC-CELF+ (de xuat), RIS. Ghi thoi gian chay.
  (b) SEIR meta-quan the, k = 5: Degree, PageRank, RIS tren IC thay the (beta = 0,1), CC-CELF+ (de xuat).
  Danh gia lai doc lap, 5 lo (batch) -> trung binh va khoang tin cay 95%.
Chay: python run_im_large.py  -> out_influence/im_ext_large.json
"""
import json, time, math
import numpy as np, pandas as pd, networkx as nx
from sna_influence import ICGraph, community_candidates
from im_lib import RRIndex, cc_plus, SEIR, lazy_greedy

OUT = "out_influence"; D = "out_ext"; DAYS = 10; K, KS = 10, 5
nodes = pd.read_csv(f"{D}/nodes.csv"); lab = dict(zip(nodes.id, nodes.iata.fillna(nodes.id)))
cty = dict(zip(nodes.id, nodes.country))
L = lambda v: str(lab.get(v, v))
e = pd.read_csv(f"{D}/edges_weighted.csv")
res = {"setup": {"n_nut": int(nodes.shape[0]), "K_IC": K, "K_SEIR": KS, "beta_IC": 0.01, "beta_IC_thay_the_SEIR": 0.1, "so_ngay": DAYS}}

def ci(vals):
    m = float(np.mean(vals)); h = 1.96 * float(np.std(vals, ddof=1)) / math.sqrt(len(vals))
    return round(m, 2), round(h, 2)

g = ICGraph(e, DAYS, 0.01); idx = g.idx
print("IC graph n =", g.n, flush=True)
def ev_ic(S):
    return ci([g.mc_spread([idx[v] for v in S], 100, seed=777 + b) for b in range(5)])

sets, secs = {}, {}
wdeg = dict(g.G.degree(weight="weight")); sets["Degree"] = sorted(wdeg, key=lambda v: -wdeg[v])[:K]
pr = nx.pagerank(g.G, weight="weight"); sets["PageRank"] = sorted(pr, key=lambda v: -pr[v])[:K]
t = time.time(); cand, _ = community_candidates(g.G, 5, min_size=5); S, _, info = g.greedy_celf(K, 100, seed=0, candidates=cand)
sets["CC-CELF"] = S; secs["CC-CELF"] = time.time() - t; print("CC-CELF", round(secs["CC-CELF"]), "s", flush=True)
t = time.time(); S, _, ev_n, nc = cc_plus(g, K, R=100, seed=0); sets["CC-CELF+ (đề xuất)"] = S; secs["CC-CELF+ (đề xuất)"] = time.time() - t
res["setup"]["ung_vien_CC_CELF_plus"] = nc; print("CC-CELF+", round(secs["CC-CELF+ (đề xuất)"]), "s, ung vien", nc, flush=True)
t = time.time(); S, _, _ = g.ris_greedy(K, 50000, seed=0); sets["RIS"] = S; secs["RIS"] = time.time() - t; print("RIS", round(secs["RIS"]), "s", flush=True)
t = time.time(); S, _, info = g.greedy_celf(K, 100, seed=0); sets["CELF đầy đủ"] = S; secs["CELF đầy đủ"] = time.time() - t
res["setup"]["CELF_so_lan_danh_gia"] = info.get("evaluations"); print("CELF", round(secs["CELF đầy đủ"]), "s", flush=True)

res["IC"] = {}
for k, S in sets.items():
    m, h = ev_ic(S)
    res["IC"][k] = {"sigma": m, "ci95": h, "giay": round(secs.get(k, 0), 1), "tap": [L(v) for v in S], "nuoc": [cty.get(v) for v in S]}
    print("IC", k, m, "+-", h, flush=True)
json.dump(res, open(f"{OUT}/im_ext_large.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)

# so khach: chuyen hang hang khong ~150 ghe, hang khong chung (GA) ~6 ghe -> quy doi "chuyen 150 ghe"
fl = pd.read_csv(f"{D}/flights_clean.csv", usecols=["estDepartureAirport", "estArrivalAirport", "airline"])
fl["w"] = np.where(fl.airline.eq("GA"), 6 / 150, 1.0)
es = fl.groupby(["estDepartureAirport", "estArrivalAirport"]).w.sum().reset_index()
es.columns = ["src_id", "dst_id", "weight"]
res["setup"]["ty_le_chuyen_GA"] = round(float(fl.airline.eq("GA").mean()), 3)
sm = SEIR(es, DAYS)
def ev_seir(S):
    return ci([float(sm.run([sm.idx[v] for v in S], 40, 4242 + b)) for b in range(5)])
gi = ICGraph(es, DAYS, 0.1)
ss, sec2 = {"Degree": sets["Degree"][:KS], "PageRank": sets["PageRank"][:KS]}, {}
t = time.time(); ss["RIS trên IC thay thế"] = gi.ris_greedy(KS, 50000, seed=0)[0]; sec2["RIS trên IC thay thế"] = time.time() - t
t = time.time()
pilot = RRIndex(gi, 2000, seed=1000).greedy(3 * KS)
cset = list(dict.fromkeys([sm.idx[c] for c in cand] + [sm.idx[gi.nodes[p]] for p in pilot]))
S, _, _ = lazy_greedy(sm, KS, cset, 30, 0); ss["CC-CELF+ (đề xuất)"] = [sm.nodes[i] for i in S]; sec2["CC-CELF+ (đề xuất)"] = time.time() - t
print("SEIR CC-CELF+", round(sec2["CC-CELF+ (đề xuất)"]), "s", flush=True)
res["SEIR"] = {}
for k, S in ss.items():
    m, h = ev_seir(S)
    res["SEIR"][k] = {"o_dich": m, "ci95": h, "giay": round(sec2.get(k, 0), 1), "tap": [L(v) for v in S], "nuoc": [cty.get(v) for v in S]}
    print("SEIR", k, m, "+-", h, flush=True)
json.dump(res, open(f"{OUT}/im_ext_large.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("done")
