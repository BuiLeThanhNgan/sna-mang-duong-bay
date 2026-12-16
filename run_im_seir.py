"""
TRUC CHINH - THUC NGHIEM QUYET DINH: mo hinh lan truyen KHONG CO tap RR (khong ap dung RIS truc tiep duoc).

Mo hinh SEIR META-QUAN THE tren mang duong bay (ngau nhien, theo ngay):
  - Moi san bay i la mot quan the N_i = 200.000 nguoi (vung dan cu quanh san bay), trang thai S, E, I, R.
  - Lay nhiem tai cho:   S -> E  ~ Binomial(S, 1 - exp(-b * I / N)),  b = 0,5/ngay
    Ủ benh:              E -> I  ~ Binomial(E, sigma),  sigma = 1/3  (u benh TB 3 ngay)
    Khoi:                I -> R  ~ Binomial(I, gamma),  gamma = 1/5  (R0 = b/gamma = 2,5)
  - Di chuyen: moi ngay tren tuyen u->v co T_uv = (so chuyen/ngay) x 150 hanh khach;
    so nguoi nhiem di theo ~ Binomial(T_uv, I_u / N_u) va tro thanh ca I nhap khau o v.
  - Muc tieu: f(S) = so san bay ky vong co O DICH HINH THANH (tich luy >= 20 ca) trong T = 30 ngay,
    khi bung phat dong thoi 20 ca o moi san bay trong S. (Bai toan "kich ban xau nhat" de dien tap ung pho.)
  Mo hinh co ngưỡng tich luy, thoi gian u benh va gioi han thoi gian -> KHONG phai mo hinh kich hoat (triggering)
  -> khong co cach sinh tap RR chinh xac; RIS chi dung duoc tren MO HINH THAY THE (IC hieu chinh).

Phuong phap:
  - Degree, PageRank, Ngau nhien
  - RIS-proxy: RIS tren IC thay the, beta_IC hieu chinh de sigma_IC khop f_SEIR (chon trong luoi)
  - CELF day du tren SEIR (Monte Carlo) - chi chay tren mang VN (166 nut) va toan cau voi ngan sach thoi gian
  - CC-CELF, CC-CELF+ (de xuat): ung vien = cong dong + tham lam RR tren mo hinh thay the; CELF bang mo phong SEIR THAT
Danh gia lai moi tap bang 300 lan mo phong SEIR doc lap. 3 hat giong cho phuong phap ngau nhien.
Chay: python run_im_seir.py -> out_influence/im_seir.json, fig_im_seir.png
"""
import json, time, math
import numpy as np, pandas as pd, networkx as nx, scipy.sparse as sp
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from sna_influence import ICGraph, community_candidates
from collections import defaultdict


class RRIndex:
    def __init__(self, g, theta, seed):
        rng = np.random.default_rng(seed); self.n = g.n; self.theta = theta
        self.sets = [np.fromiter(g.rr_set(rng), dtype=np.int32) for _ in range(theta)]
        inv = defaultdict(list)
        for i, s in enumerate(self.sets):
            for v in s: inv[int(v)].append(i)
        self.inv = {v: np.array(l, dtype=np.int32) for v, l in inv.items()}

    def f(self, S):
        cov = np.zeros(self.theta, dtype=bool)
        for v in S:
            if v in self.inv: cov[self.inv[v]] = True
        return self.n * cov.sum() / self.theta, cov

    def upper_bound(self, S, k):
        fs, cov = self.f(S)
        gains = sorted((int((~cov[ids]).sum()) for v, ids in self.inv.items() if v not in set(S)), reverse=True)[:k]
        return fs, fs + self.n * sum(gains) / self.theta

    def greedy(self, k, restrict=None):
        cov = np.zeros(self.theta, dtype=bool); S = []
        pool = list(self.inv) if restrict is None else [v for v in restrict if v in self.inv]
        for _ in range(k):
            best = max(pool, key=lambda v: (~cov[self.inv[v]]).sum() if v not in S else -1)
            S.append(best); cov[self.inv[best]] = True
        return S



OUT = "out_influence"; K = 5; R_SEL = 40; R_EVAL = 300; T_DAYS = 30; THR = 20; I0 = 20
POP = 200_000; B, SIG, GAM, SEATS = 0.5, 1 / 3, 1 / 5, 150


class SEIR:
    def __init__(self, edges, days):
        self.nodes = sorted(set(edges.src_id) | set(edges.dst_id)); self.idx = {v: i for i, v in enumerate(self.nodes)}
        self.n = len(self.nodes)
        e = edges[edges.src_id != edges.dst_id]
        self.src = np.array([self.idx[x] for x in e.src_id]); self.dst = np.array([self.idx[x] for x in e.dst_id])
        self.trav = np.maximum(1, np.round(e.weight.values / days * SEATS)).astype(np.int64)
        self.M = sp.csr_matrix((np.ones(len(self.dst)), (np.arange(len(self.dst)), self.dst)), shape=(len(self.dst), self.n))

    def run(self, seeds, R, seed):
        rng = np.random.default_rng(seed); n = self.n
        S = np.full((R, n), POP, dtype=np.int64); E = np.zeros_like(S); I = np.zeros_like(S); cum = np.zeros_like(S)
        if len(seeds):
            I[:, seeds] = I0; S[:, seeds] -= I0; cum[:, seeds] = I0
        for _ in range(T_DAYS):
            frac = I[:, self.src] / POP
            exp_ = rng.binomial(np.broadcast_to(self.trav, frac.shape), np.clip(frac, 0, 1))
            imp = np.asarray((self.M.T @ exp_.T).T).astype(np.int64)
            newE = rng.binomial(S, 1 - np.exp(-B * I / POP)); newI = rng.binomial(E, SIG); rec = rng.binomial(I, GAM)
            S -= newE; E += newE - newI; I += newI - rec + imp; cum += newI + imp
        return (cum >= THR).sum(1).mean()


def lazy_greedy(model, k, cand, R, seed):
    t = time.time(); ev = 0; base = 0.0
    heap = []
    for v in cand:
        heap.append([model.run([v], R, seed), v, 0]); ev += 1
    heap.sort(key=lambda x: -x[0]); S = []; cur = 0.0
    for it in range(1, k + 1):
        while True:
            g, v, last = heap[0]
            if last == it: break
            heap[0][0] = model.run(S + [v], R, seed) - cur; heap[0][2] = it; ev += 1
            heap.sort(key=lambda x: -x[0])
        g, v, _ = heap.pop(0); S.append(v); cur += g
    return S, time.time() - t, ev


def experiment(name, edges, days, full_celf):
    print(f"\n== {name}", flush=True)
    m = SEIR(edges, days); ic_idx = None
    G = nx.Graph()
    for a, b_, w in zip(edges.src_id, edges.dst_id, edges.weight):
        if a != b_: G.add_edge(a, b_, weight=G[a][b_]["weight"] + w if G.has_edge(a, b_) else w)
    ev = lambda S: round(float(m.run([m.idx[v] for v in S], R_EVAL, 4242)), 2)
    rows = {}
    def put(meth, sets, secs, evals=None, extra=None):
        vals = [ev(S) for S in sets]
        rows[meth] = {"f_TB": round(float(np.mean(vals)), 2), "f_SD": round(float(np.std(vals)), 2), "giay_TB": round(float(np.mean(secs)), 2),
                      "danh_gia": evals, "tap": [str(x) for x in sets[0]], **(extra or {})}
        print(f"   {meth:<24} f={rows[meth]['f_TB']:7.2f} +- {rows[meth]['f_SD']:5.2f}  {rows[meth]['giay_TB']:7.1f}s  {rows[meth]['tap']}", flush=True)
    deg = sorted(G, key=lambda v: -G.degree(v, weight="weight"))[:K]; put("Degree (lưu lượng)", [deg], [0])
    pr = nx.pagerank(G, weight="weight"); put("PageRank", [sorted(pr, key=lambda v: -pr[v])[:K]], [0])
    rnd = np.random.default_rng(0); put("Ngẫu nhiên", [list(rnd.choice(m.nodes, K, replace=False)) for _ in range(3)], [0, 0, 0])
    # hieu chinh mo hinh IC thay the: chon beta sao cho sigma_IC(top-degree) gan f_SEIR(top-degree) nhat
    target = rows["Degree (lưu lượng)"]["f_TB"]; best = None
    for bic in [0.002, 0.005, 0.01, 0.02, 0.05, 0.1, 0.2]:
        g = ICGraph(edges, days, bic); s_ic = g.mc_spread([g.idx[v] for v in deg], 300, seed=1)
        if best is None or abs(s_ic - target) < abs(best[1] - target): best = (bic, s_ic)
    bic = best[0]; g = ICGraph(edges, days, bic); print(f"   IC thay the: beta = {bic} (sigma_IC = {best[1]:.1f}, f_SEIR = {target})", flush=True)
    ris = []
    for s in [0, 1, 2]:
        t = time.time(); S, _, _ = g.ris_greedy(K, 20000, seed=s); ris.append((S, time.time() - t))
    put("RIS trên IC thay thế", [r[0] for r in ris], [r[1] for r in ris], 20000, {"beta_IC": bic})
    if full_celf:
        S, sec, e_ = lazy_greedy(m, K, list(range(m.n)), R_SEL, 0); put("CELF (SEIR)", [[m.nodes[i] for i in S]], [sec], e_)
    cand, _ = community_candidates(G, 5, min_size=5, seed=42)
    S, sec, e_ = lazy_greedy(m, K, [m.idx[c] for c in cand], R_SEL, 0)
    put("CC-CELF (SEIR)", [[m.nodes[i] for i in S]], [sec], e_, {"ung_vien": len(cand)})
    runs = []
    for s in [0, 1, 2]:
        t = time.time()
        pilot = RRIndex(g, 2000, seed=1000 + s).greedy(3 * K)
        cset = list(dict.fromkeys([m.idx[c] for c in cand] + [m.idx[g.nodes[p]] for p in pilot]))
        S, _, e_ = lazy_greedy(m, K, cset, R_SEL, s); runs.append(([m.nodes[i] for i in S], time.time() - t, e_, len(cset)))
    put("CC-CELF+ (đề xuất)", [r[0] for r in runs], [r[1] for r in runs], runs[0][2], {"ung_vien": runs[0][3]})
    return {"n": m.n, "routes": len(m.src), "beta_IC_thay_the": bic, "methods": rows}


res = {"setup": {"K": K, "T_ngay": T_DAYS, "nguong_o_dich": THR, "ca_ban_dau": I0, "dan_so": POP, "b": B, "sigma": SIG, "gamma": GAM,
                 "R0": B / GAM, "ghe_moi_chuyen": SEATS, "R_chon": R_SEL, "R_danh_gia": R_EVAL}}
vi = pd.read_csv("out_acv_intl/edges_weighted.csv"); DV = len(json.load(open("out_acv_intl/gateways.json", encoding="utf-8"))["days"])
we = pd.read_csv("out/edges_weighted.csv"); Gw = nx.Graph(); Gw.add_edges_from(zip(we.src_id, we.dst_id))
gcc = max(nx.connected_components(Gw), key=len); we = we[we.src_id.isin(gcc) & we.dst_id.isin(gcc)]
wn = pd.read_csv("out/nodes.csv"); lab = dict(zip(wn.id, wn.iata.fillna(wn.id)))
res["VN mở rộng"] = experiment("VN mở rộng", vi, DV, True)
json.dump(res, open(f"{OUT}/im_seir.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
res["Toàn cầu"] = experiment("Toàn cầu", we, 3, True)
for v in res["Toàn cầu"]["methods"].values(): v["tap"] = [lab.get(int(x), x) if x.lstrip("-").isdigit() else x for x in v["tap"]]
json.dump(res, open(f"{OUT}/im_seir.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)

C = {"Degree (lưu lượng)": "#2a78d6", "PageRank": "#e0a800", "Ngẫu nhiên": "#adb5bd", "RIS trên IC thay thế": "#7b2cbf",
     "CELF (SEIR)": "#c8102e", "CC-CELF (SEIR)": "#74c69d", "CC-CELF+ (đề xuất)": "#0b6e4f"}
fig, ax = plt.subplots(1, 2, figsize=(13, 4.3))
for a, net in zip(ax, ["VN mở rộng", "Toàn cầu"]):
    M_ = res[net]["methods"]; ms = [k for k in C if k in M_]
    a.bar(range(len(ms)), [M_[k]["f_TB"] for k in ms], yerr=[M_[k]["f_SD"] for k in ms], color=[C[k] for k in ms], capsize=3)
    for i, k in enumerate(ms): a.text(i, M_[k]["f_TB"] + .3, f"{M_[k]['giay_TB']:.0f}s", ha="center", fontsize=7)
    a.set_xticks(range(len(ms))); a.set_xticklabels(ms, rotation=25, ha="right", fontsize=8)
    a.set_title(f"{net}: số sân bay có ổ dịch trong {T_DAYS} ngày (k = {K})", fontsize=10); a.spines[["top", "right"]].set_visible(False); a.grid(axis="y", alpha=.3)
plt.tight_layout(); plt.savefig(f"{OUT}/fig_im_seir.png", dpi=160); plt.close()
print("done")
