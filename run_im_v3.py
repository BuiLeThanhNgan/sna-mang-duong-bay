"""
TRUC CHINH CUA DO AN (Topic 3 + 17): TOI DA HOA ANH HUONG - danh gia sau.
  1. Nhieu mang: 2 mang duong bay (Toan cau OpenSky, VN mo rong ACV) + 2 MANG XA HOI THAT
     (LastFM Asia 7.624 nut; Facebook page-page 22.470 nut - Rozemberczki et al. 2019/2021).
     Mang xa hoi: IC Weighted Cascade (p_uv = 1/indeg(v)) va LT (b_uv = 1/indeg(v)) - thiet lap chuan trong tai lieu IM.
  2. DE XUAT CAI TIEN tu phan tich that bai CC-CELF:  CC-CELF+ = loc ung vien HAI NGUON
        (a) m nut bac cao nhat moi cong dong Louvain (cau truc)
        (b) 3k nut dau tien cua tham lam phu toi da tren tap RR NHO (theta0 = 2.000, "lay mau thi diem")
     roi CELF (Monte Carlo) tren tap ung vien. (b) giu lai cac nut "rim" ma (a) bo sot tren mang hinh sao.
  3. CAN TREN THEO DU LIEU (online bound, Leskovec et al. 2007) tren uoc luong RR doc lap (theta_b lon):
        OPT <= f(S) + tong k loi ich bien lon nhat f(v|S)     (dung vi f la ham phu - don dieu, submodular)
     -> ty le xap xi DUOC CHUNG NHAN cua tung phuong phap: f(S) / min_S UB(S).
  4. KIEM TRA submodular/don dieu bang Monte Carlo doc lap: ty le vi pham do NHIEU theo R
     -> giai thich vi sao CELF (co bao dam ly thuyet) van chon sai khi sigma chi duoc uoc luong.
  5. Kha nang mo rong: thoi gian theo n tren do thi Barabasi-Albert.
  6. Lap lai 3 hat giong cho cac phuong phap ngau nhien (TB +- do lech chuan).
Chay: python run_im_v3.py  -> out_influence/im_v3.json, fig_im3_*.png
"""
import json, time, os, math, random
from collections import defaultdict
import numpy as np, pandas as pd, networkx as nx
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from sna_influence import ICGraph, LTGraph, community_candidates

OUT = "out_influence"; K = 10; R_SEL = 200; R_EVAL = 500; THETA_B = 60000; SEEDS = [0, 1, 2]
rng_py = random.Random(0)


# ----------------------------------------------------------------- xay dung do thi
def social_edges(path):
    d = pd.read_csv(path); d.columns = ["a", "b"]; d = d[d.a != d.b]
    e = pd.concat([d.rename(columns={"a": "src_id", "b": "dst_id"}), d.rename(columns={"a": "dst_id", "b": "src_id"})])
    e = e.drop_duplicates(); e["weight"] = 1.0
    return e


def wc_ic(e):
    g = ICGraph(e, 1, 1.0)
    indeg = np.array([nb.size for nb in g.in_nb], dtype=float)
    g.out_p = [1.0 / indeg[nb] if nb.size else np.array([]) for nb in g.out_nb]
    g.in_p = [np.full(nb.size, 1.0 / indeg[i]) for i, nb in enumerate(g.in_nb)]
    return g


def uniform_ic(e, p):
    g = ICGraph(e, 1, 1.0)
    g.out_p = [np.full(nb.size, p) for nb in g.out_nb]; g.in_p = [np.full(nb.size, p) for nb in g.in_nb]
    return g


# ----------------------------------------------------------------- RR va ham phu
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


def cc_plus(g, k, m=5, theta0=2000, R=R_SEL, seed=0, min_size=5):
    """DE XUAT CC-CELF+: ung vien = cong dong (m nut/cong dong) + 3k nut dau cua tham lam tren tap RR thi diem."""
    t = time.time()
    cand_c, lv = community_candidates(g.G, m_per_comm=m, min_size=min_size, seed=42)
    pilot = RRIndex(g, theta0, seed=1000 + seed).greedy(3 * k)
    cand = list(dict.fromkeys([g.idx[c] for c in cand_c] + pilot))
    S, _, info = g.greedy_celf(k, R, seed=seed, candidates=[g.nodes[c] for c in cand])
    return S, time.time() - t, info["evaluations"], len(cand)


def single_discount(g, k):
    deg = {v: d for v, d in g.G.degree()}; S = []; adj = g.G
    dd = dict(deg)
    for _ in range(k):
        v = max((x for x in dd if x not in S), key=lambda x: dd[x]); S.append(v)
        for u in adj[v]:
            if u not in S: dd[u] -= 1
    return S


def run_net(name, g, celf=True, theta=30000):
    print(f"\n== {name}: n = {g.n}", flush=True)
    rows = {}; idx = g.idx
    def ev(S): return round(g.mc_spread([idx[v] for v in S], R_EVAL, seed=12345), 2)
    def put(m, sets, secs, evals=None, extra=None):
        sig = [ev(S) for S in sets]
        rows[m] = {"sigma_TB": round(float(np.mean(sig)), 2), "sigma_SD": round(float(np.std(sig)), 2), "giay_TB": round(float(np.mean(secs)), 2),
                   "danh_gia": evals, "tap": [str(x) for x in sets[0]], **(extra or {})}
        print(f"   {m:<26} sigma={rows[m]['sigma_TB']:8.2f} +- {rows[m]['sigma_SD']:5.2f}   {rows[m]['giay_TB']:7.1f}s", flush=True)
        return sets
    t = time.time(); deg = [v for v, _ in sorted(g.G.degree(), key=lambda x: -x[1])[:K]]; put("Degree", [deg], [time.time() - t])
    t = time.time(); sd = single_discount(g, K); put("SingleDiscount", [sd], [time.time() - t])
    t = time.time(); pr = nx.pagerank(g.G, weight="weight"); prs = sorted(pr, key=lambda v: -pr[v])[:K]; put("PageRank", [prs], [time.time() - t])
    rnd = np.random.default_rng(0); put("Ngẫu nhiên", [list(rnd.choice(g.nodes, K, replace=False)) for _ in range(3)], [0, 0, 0])
    S_all = {}
    if celf:
        t = time.time(); S, _, info = g.greedy_celf(K, R_SEL, seed=0); S_all["CELF"] = put("CELF", [S], [time.time() - t], info["evaluations"])
    t = time.time(); cand, _ = community_candidates(g.G, 5, min_size=5); S, _, info = g.greedy_celf(K, R_SEL, seed=0, candidates=cand)
    S_all["CC-CELF"] = put("CC-CELF", [S], [time.time() - t], info["evaluations"], {"ung_vien": len(cand)})
    res = [cc_plus(g, K, seed=s) for s in SEEDS]
    S_all["CC-CELF+ (đề xuất)"] = put("CC-CELF+ (đề xuất)", [r[0] for r in res], [r[1] for r in res], res[0][2], {"ung_vien": res[0][3]})
    ris = []
    for s in SEEDS:
        t = time.time(); S, _, _ = g.ris_greedy(K, theta, seed=s); ris.append((S, time.time() - t))
    S_all["RIS"] = put("RIS", [r[0] for r in ris], [r[1] for r in ris], theta)
    # can tren theo du lieu tren tap RR doc lap
    t = time.time(); B = RRIndex(g, THETA_B, seed=999)
    ub = {}
    for m, v in rows.items():
        raw = [x for x in v["tap"]]
        S = []
        for x in raw:
            key = x if x in idx else (int(x) if x.lstrip("-").isdigit() and int(x) in idx else None)
            if key is not None: S.append(idx[key])
        fS, U = B.upper_bound(S, K); ub[m] = (fS, U)
    opt_ub = min(U for _, U in ub.values())
    for m, (fS, U) in ub.items():
        rows[m]["f_RR"] = round(fS, 2); rows[m]["can_tren_rieng"] = round(U, 2); rows[m]["ti_le_chung_nhan"] = round(fS / opt_ub, 3)
    print(f"   can tren OPT <= {opt_ub:.2f}  ({time.time() - t:.1f}s)", flush=True)
    return {"n": g.n, "m": g.G.number_of_edges(), "can_tren_OPT": round(opt_ub, 2), "methods": rows}


res = {"setup": {"K": K, "R_chon": R_SEL, "R_danh_gia": R_EVAL, "theta_can_tren": THETA_B, "hat_giong": SEEDS,
                 "de_xuat": "CC-CELF+: ung vien = 5 nut/cong dong Louvain + 3k nut dau cua tham lam tren 2.000 tap RR; CELF tren ung vien"}}

# ---------------- 1. mang duong bay + mang xa hoi
we = pd.read_csv("out/edges_weighted.csv"); Gw = nx.Graph(); Gw.add_edges_from(zip(we.src_id, we.dst_id))
gcc = max(nx.connected_components(Gw), key=len); we = we[we.src_id.isin(gcc) & we.dst_id.isin(gcc)]
wn = pd.read_csv("out/nodes.csv"); lab = dict(zip(wn.id, wn.iata.fillna(wn.id)))
vi = pd.read_csv("out_acv_intl/edges_weighted.csv"); DV = len(json.load(open("out_acv_intl/gateways.json", encoding="utf-8"))["days"])
lf = social_edges("data_social/lastfm_edges.csv"); fb = social_edges("data_social/edges_facebook_edges.csv")
NETS = [("Toàn cầu – IC", lambda: ICGraph(we, 3, 0.01), True, 30000),
        ("VN mở rộng – IC", lambda: ICGraph(vi, DV, 0.05), True, 20000),
        ("Toàn cầu – LT", lambda: LTGraph(we, 3), True, 30000),
        ("LastFM – IC (WC)", lambda: wc_ic(lf), False, 30000),
        ("LastFM – LT", lambda: LTGraph(lf, 1), False, 30000),
        ("Facebook – IC (WC)", lambda: wc_ic(fb), False, 30000)]
res["nets"] = {}
for name, mk, celf, th in NETS:
    g = mk(); r = run_net(name, g, celf, th)
    if name.startswith("Toàn cầu"):
        for v in r["methods"].values(): v["tap"] = [lab.get(int(x), x) if str(x).lstrip("-").isdigit() else x for x in v["tap"]]
    res["nets"][name] = r
    json.dump(res, open(f"{OUT}/im_v3.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1, default=str)

# ---------------- 2. kiem tra submodular bang Monte Carlo doc lap (mang toan cau IC)
print("\n== Kiem tra submodular / don dieu (Monte Carlo doc lap)", flush=True)
g = ICGraph(we, 3, 0.01); deg = [g.idx[v] for v, _ in sorted(g.G.degree(), key=lambda x: -x[1])[:60]]
rr = np.random.default_rng(5); tuples = []
for _ in range(40):
    pool = list(rr.choice(deg, 8, replace=False)); B_ = pool[:5]; A_ = B_[:2]; v = pool[7]
    tuples.append((A_, B_, v))
chk = {}
for R in [50, 200, 1000]:
    viol_sub = viol_mono = 0; t = time.time()
    for j, (A_, B_, v) in enumerate(tuples):
        s = lambda S, o: g.mc_spread(S, R, seed=10_000 * R + 10 * j + o)
        gA = s(A_ + [v], 0) - s(A_, 1); gB = s(B_ + [v], 2) - s(B_, 3)
        viol_sub += gA < gB; viol_mono += gB < 0
    chk[str(R)] = {"vi_pham_submodular_%": round(100 * viol_sub / len(tuples), 1), "vi_pham_don_dieu_%": round(100 * viol_mono / len(tuples), 1), "giay": round(time.time() - t, 1)}
    print("  R =", R, chk[str(R)], flush=True)
# uoc luong RR: ham phu -> 0 vi pham theo dinh nghia
Bx = RRIndex(g, 20000, 3); vs = 0
for A_, B_, v in tuples:
    gA = Bx.f(A_ + [v])[0] - Bx.f(A_)[0]; gB = Bx.f(B_ + [v])[0] - Bx.f(B_)[0]; vs += gA < gB - 1e-9
chk["RR_20000"] = {"vi_pham_submodular_%": round(100 * vs / len(tuples), 1), "ghi_chu": "uoc luong RR la ham phu -> submodular dung theo dinh nghia"}
res["kiem_tra_submodular"] = chk

# ---------------- 3. kha nang mo rong (Barabasi-Albert, IC p = 0,05)
print("\n== Kha nang mo rong", flush=True)
sc = {}
for n in [1000, 2000, 5000, 10000]:
    G = nx.barabasi_albert_graph(n, 3, seed=1)
    e = pd.DataFrame([(a, b) for a, b in G.edges()] + [(b, a) for a, b in G.edges()], columns=["src_id", "dst_id"]); e["weight"] = 1.0
    g = uniform_ic(e, 0.05); row = {}
    if n <= 2000:
        t = time.time(); g.greedy_celf(K, 100, seed=0); row["CELF"] = round(time.time() - t, 1)
    t = time.time(); cand, _ = community_candidates(g.G, 5, min_size=5); g.greedy_celf(K, 100, seed=0, candidates=cand); row["CC-CELF"] = round(time.time() - t, 1)
    t = time.time(); cc_plus(g, K, R=100); row["CC-CELF+ (đề xuất)"] = round(time.time() - t, 1)
    t = time.time(); g.ris_greedy(K, 20000); row["RIS"] = round(time.time() - t, 1)
    sc[str(n)] = row; print("  n =", n, row, flush=True)
res["mo_rong"] = sc
json.dump(res, open(f"{OUT}/im_v3.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1, default=str)

# ---------------- hinh
C = {"CELF": "#c8102e", "CC-CELF": "#74c69d", "CC-CELF+ (đề xuất)": "#0b6e4f", "RIS": "#7b2cbf", "Degree": "#2a78d6",
     "SingleDiscount": "#5aa9e6", "PageRank": "#e0a800", "Ngẫu nhiên": "#adb5bd"}
nets = list(res["nets"]); fig, ax = plt.subplots(1, 3, figsize=(17, 4.6))
ms = list(C); w = 0.1; x = np.arange(len(nets))
for i, m in enumerate(ms):
    vals = [res["nets"][n]["methods"].get(m, {}).get("ti_le_chung_nhan", np.nan) for n in nets]
    ax[0].bar(x + (i - 3.5) * w, vals, w, color=C[m], label=m)
ax[0].set_xticks(x); ax[0].set_xticklabels(nets, rotation=25, ha="right", fontsize=8); ax[0].set_ylim(0, 1.02)
ax[0].axhline(1 - 1 / math.e, ls="--", c="k", lw=.8); ax[0].text(len(nets) - .6, 1 - 1 / math.e + .01, "1 − 1/e", fontsize=8)
ax[0].set_title("Tỉ lệ xấp xỉ được chứng nhận f(S) / cận trên OPT", fontsize=10); ax[0].legend(fontsize=7, ncol=2, loc="lower left")
Rs = [k for k in chk if k.isdigit()]
ax[1].plot([int(r) for r in Rs], [chk[r]["vi_pham_submodular_%"] for r in Rs], "o-", c="#c8102e", label="vi phạm submodular")
ax[1].plot([int(r) for r in Rs], [chk[r]["vi_pham_don_dieu_%"] for r in Rs], "s-", c="#2a78d6", label="vi phạm đơn điệu")
ax[1].set_xscale("log"); ax[1].set_xlabel("Số lần Monte Carlo R"); ax[1].set_ylabel("% bộ (A ⊂ B, v) vi phạm"); ax[1].legend(fontsize=8)
ax[1].set_title("Nhiễu Monte Carlo phá vỡ tính submodular của ước lượng", fontsize=10)
for m in ["CELF", "CC-CELF", "CC-CELF+ (đề xuất)", "RIS"]:
    pts = [(int(n), r[m]) for n, r in sc.items() if m in r]
    ax[2].plot(*zip(*pts), "o-", c=C[m], label=m)
ax[2].set_xscale("log"); ax[2].set_yscale("log"); ax[2].set_xlabel("Số nút n (Barabási–Albert)"); ax[2].set_ylabel("Thời gian (s)")
ax[2].set_title("Khả năng mở rộng", fontsize=10); ax[2].legend(fontsize=8)
for a in ax: a.spines[["top", "right"]].set_visible(False); a.grid(alpha=.25)
plt.tight_layout(); plt.savefig(f"{OUT}/fig_im3.png", dpi=160); plt.close()
print("done")
