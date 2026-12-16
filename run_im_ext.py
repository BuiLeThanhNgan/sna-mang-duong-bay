"""
CAC BIEN THE TOI UU ANH HUONG (dua tren tap RR - Reverse Influence Sampling):
  TOPIC 15 - Ngan sach va chi phi khong dong nhat (Budgeted IM)
  TOPIC 16 - Toi da hoa anh huong co xet da dang cong dong (Diversity-aware IM)
  TOPIC 12 - Toi da hoa anh huong tren mang DA LOP (moi hang bay la mot lop)
Chay: python run_im_ext.py -> out_influence/im_ext.json, fig_budget.png, fig_diversity.png, fig_multiplex.png
"""
import json, math, time, os
from collections import defaultdict
import numpy as np, pandas as pd, networkx as nx
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from sna_influence import ICGraph

OUT = "out_influence"; os.makedirs(OUT, exist_ok=True)
res = {}
we = pd.read_csv("out/edges_weighted.csv"); wn = pd.read_csv("out/nodes.csv")
Gu = nx.Graph(); Gu.add_edges_from(zip(we.src_id, we.dst_id)); gcc = max(nx.connected_components(Gu), key=len)
we = we[we.src_id.isin(gcc) & we.dst_id.isin(gcc)]
lab = dict(zip(wn.id, wn.iata.fillna(wn.id)))
g = ICGraph(we, 3, 0.01)
THETA = 60000
rng = np.random.default_rng(0)
t0 = time.time(); RR = [g.rr_set(rng) for _ in range(THETA)]; t_rr = time.time() - t0
cover = defaultdict(set)
for i, s in enumerate(RR):
    for v in s: cover[v].add(i)
est = lambda S: g.n * len(set().union(*[cover[v] for v in S])) / THETA if S else 0.0
mc = lambda S, R=400: g.mc_spread(list(S), R, seed=99)
print(f"RR sets: {THETA} in {t_rr:.1f}s")

# ============================================================ TOPIC 15: ngan sach
wdeg = dict(g.G.degree(weight="weight"))
mean_w = np.mean(list(wdeg.values()))
cost = {g.idx[v]: max(0.2, wdeg[v] / mean_w) for v in g.G}          # chi phi ~ luu luong chuyen bay (chuan hoa, toi thieu 0,2)
cost_arr = np.array([cost.get(i, 1.0) for i in range(g.n)])


def greedy_budget(B, ratio):
    S, covd, spent = [], set(), 0.0
    cand = set(cover)
    while True:
        best, bv = None, -1
        for v in cand:
            if spent + cost_arr[v] > B + 1e-9: continue
            gain = len(cover[v] - covd)
            val = gain / cost_arr[v] if ratio else gain
            if val > bv: best, bv = v, val
        if best is None or bv <= 0: break
        S.append(best); covd |= cover[best]; spent += cost_arr[best]; cand.discard(best)
    return S


def swap_improve(S, B, iters=2):
    """DE XUAT: tinh chinh CEF bang hoan doi 1-1 (bo 1 nut, them 1 nut chua chon) khi tang uoc luong anh huong va van trong ngan sach."""
    S = list(S); cur = est(S)
    pool = sorted(cover, key=lambda v: -len(cover[v]) / cost_arr[v])[:300]
    for _ in range(iters):
        improved = False
        for i in range(len(S)):
            rest = S[:i] + S[i + 1:]; spent = sum(cost_arr[x] for x in rest); base = set().union(*[cover[x] for x in rest]) if rest else set()
            best, bv = None, cur
            for v in pool:
                if v in S or spent + cost_arr[v] > B + 1e-9: continue
                val = g.n * len(base | cover[v]) / THETA
                if val > bv + 1e-9: best, bv = v, val
            if best is not None:
                S = rest + [best]; cur = bv; improved = True
        if not improved: break
    # lap day ngan sach con du
    spent = sum(cost_arr[x] for x in S); covd = set().union(*[cover[x] for x in S])
    for v in sorted(cover, key=lambda v: -len(cover[v] - covd) / cost_arr[v]):
        if v not in S and spent + cost_arr[v] <= B:
            S.append(v); spent += cost_arr[v]; covd |= cover[v]
    return S


budget = {"cost_model": "c(v) = max(0,2; bac trong so / bac trong so TB) - san bay cang dong chuyen cang ton chi phi can thiep",
          "budgets": {}}
for B in [2, 5, 10, 20]:
    t = time.time(); U = greedy_budget(B, False); tu = time.time() - t
    t = time.time(); R_ = greedy_budget(B, True); tr = time.time() - t
    BoB = U if est(U) >= est(R_) else R_
    t = time.time(); SW = swap_improve(BoB, B); ts = time.time() - t + tu + tr
    dc = sorted(g.G, key=lambda v: -g.G.degree(v) / cost[g.idx[v]])
    DC, sp = [], 0.0
    for v in dc:
        if sp + cost[g.idx[v]] <= B: DC.append(g.idx[v]); sp += cost[g.idx[v]]
    DG, sp = [], 0.0
    for v in sorted(g.G, key=lambda v: -g.G.degree(v)):
        if sp + cost[g.idx[v]] <= B: DG.append(g.idx[v]); sp += cost[g.idx[v]]
    row = {}
    for name, S, sec in [("Tham lam theo lợi ích biên", U, tu), ("Tham lam lợi ích/chi phí (CEF)", R_, tr), ("Tốt nhất của hai (bảo đảm)", BoB, tu + tr),
                         ("CEF + hoán đổi (đề xuất)", SW, ts), ("Degree/chi phí", DC, 0.0), ("Degree (bỏ qua chi phí)", DG, 0.0)]:
        s = mc(S); row[name] = {"sigma": round(s, 2), "so_nut": len(S), "chi_phi": round(float(sum(cost_arr[x] for x in S)), 2),
                                "sigma_tren_chi_phi": round(s / max(1e-9, sum(cost_arr[x] for x in S)), 2), "giay": round(sec, 2),
                                "tap": [lab.get(g.nodes[x], g.nodes[x]) for x in S][:12]}
    budget["budgets"][str(B)] = row
    print("B", B, {k: (v["sigma"], v["so_nut"]) for k, v in row.items()})
res["budget"] = budget

# ============================================================ TOPIC 16: da dang cong dong
comms = nx.community.louvain_communities(g.G, weight="weight", seed=42)
comms = [c for c in comms if len(c) >= 5]
cid = {g.idx[v]: i for i, c in enumerate(comms) for v in c}
csize = np.array([len(c) for c in comms])
rr_comm = np.array([cid.get(next(iter(s)) if False else -1, -1) for s in RR])   # placeholder (thay ben duoi)
# goc cua moi RR set: ICGraph.rr_set tra ve set co chua root; can root -> tao lai RR co luu root
rng = np.random.default_rng(1); RR2, roots = [], []
for _ in range(THETA):
    root = int(rng.integers(g.n)); seen = {root}; fr = [root]
    while fr:
        nx_ = []
        for u in fr:
            nb = g.in_nb[u]
            if nb.size == 0: continue
            for v in nb[rng.random(nb.size) < g.in_p[u]]:
                v = int(v)
                if v not in seen: seen.add(v); nx_.append(v)
        fr = nx_
    RR2.append(seen); roots.append(root)
cov2 = defaultdict(set)
for i, s in enumerate(RR2):
    for v in s: cov2[v].add(i)
root_c = np.array([cid.get(r, -1) for r in roots])
cnt_c = np.bincount(root_c[root_c >= 0], minlength=len(comms))
TAU = 0.03


def f_div(covd, lam):
    idx = np.fromiter(covd, dtype=int) if covd else np.array([], dtype=int)
    spread = g.n * len(covd) / THETA
    cc = root_c[idx]; cc = cc[cc >= 0]
    frac = np.bincount(cc, minlength=len(comms)) / np.maximum(cnt_c, 1)          # ti le moi cong dong bi anh huong (uoc luong)
    D = np.minimum(frac, TAU).sum() / (TAU * len(comms))                          # do phu bao hoa: submodular, don dieu
    return (1 - lam) * spread / g.n + lam * D, spread, frac


def greedy_div(k, lam):
    S, covd = [], set()
    cand = set(sorted(cov2, key=lambda v: -len(cov2[v]))[:400])
    for c in comms:                                  # dam bao moi cong dong co ung vien
        cand |= {g.idx[v] for v in sorted(c, key=lambda v: -g.G.degree(v))[:10] if g.idx[v] in cov2}
    cand = list(cand)
    for _ in range(k):
        base = f_div(covd, lam)[0]
        best = max((v for v in cand if v not in S), key=lambda v: f_div(covd | cov2[v], lam)[0] - base)
        S.append(best); covd |= cov2[best]
    return S


def comm_eval(S, R=300):
    rng_ = np.random.default_rng(5); tot = np.zeros(len(comms)); reach = 0.0
    for _ in range(R):
        act = g.simulate(list(S), rng_)
        c = np.array([cid.get(a, -1) for a in act]); c = c[c >= 0]
        tot += np.bincount(c, minlength=len(comms)); reach += len(act)
    frac = tot / R / csize
    return {"sigma": round(reach / R, 2), "so_cong_dong_tiep_can": int((tot / R >= 1).sum()), "so_cong_dong": len(comms),
            "phu_nho_nhat": round(float(frac.min()), 4), "phu_TB": round(float(frac.mean()), 4),
            "gini": round(float(np.abs(frac[:, None] - frac[None, :]).sum() / (2 * len(frac) ** 2 * frac.mean() + 1e-12)), 3)}


div = {"objective": f"f(S) = (1-lambda)*sigma(S)/n + lambda * sum_c min(sigma_c(S)/|c|, {TAU}) / ({TAU}*C) - don dieu, submodular (cat nguong cua ham phu)",
       "K": 10, "lambdas": {}}
for lam in [0.0, 0.3, 0.6, 0.9]:
    t = time.time(); S = greedy_div(10, lam); sec = time.time() - t
    r = comm_eval(S); r["giay"] = round(sec, 2); r["tap"] = [lab.get(g.nodes[x], g.nodes[x]) for x in S]
    div["lambdas"][str(lam)] = r; print("lam", lam, r)
rr_ = sorted(range(len(comms)), key=lambda i: -csize[i])
RB = []                                                      # heuristic: xoay vong moi cong dong lay nut bac cao nhat
order = {i: sorted(comms[i], key=lambda v: -g.G.degree(v)) for i in rr_}
j = 0
while len(RB) < 10:
    i = rr_[j % len(rr_)]; pos = j // len(rr_)
    if pos < len(order[i]): RB.append(g.idx[order[i][pos]])
    j += 1
div["round_robin_cong_dong"] = comm_eval(RB)
div["degree"] = comm_eval([g.idx[v] for v in sorted(g.G, key=lambda v: -g.G.degree(v))[:10]])
res["diversity"] = div

# ============================================================ TOPIC 12: da lop theo hang bay
fl = pd.read_csv("out_acv_intl/flights_clean.csv")
DAYS = fl.ngay.nunique()
main_layers = ["VJ", "VN", "9G", "VU", "0V", "BL"]
fl["lop"] = fl.airline.where(fl.airline.isin(main_layers), "Hãng nước ngoài")
LAYERS = main_layers + ["Hãng nước ngoài"]
E = fl.groupby(["lop", "di", "den"]).size().reset_index(name="w")
airports = sorted(set(fl.di) | set(fl.den)); A = len(airports); aid = {a: i for i, a in enumerate(airports)}
sup = {}
for l in LAYERS:
    for a in set(E[E.lop == l].di) | set(E[E.lop == l].den): sup[(a, l)] = len(sup)
sn = len(sup); s_air = np.array([aid[a] for (a, l) in sup])


def build(beta, delta):
    out_nb = defaultdict(list); in_nb = defaultdict(list)
    for l, a, b, w in zip(E.lop, E.di, E.den, E.w):
        p = 1 - math.exp(-beta * w / DAYS); u, v = sup[(a, l)], sup[(b, l)]
        out_nb[u].append((v, p)); in_nb[v].append((u, p))
    by_air = defaultdict(list)
    for (a, l), i in sup.items(): by_air[a].append(i)
    for a, nodes_ in by_air.items():                    # ghep lop: chuyen tiep giua cac hang tai cung san bay voi xac suat delta
        for u in nodes_:
            for v in nodes_:
                if u != v: out_nb[u].append((v, delta)); in_nb[v].append((u, delta))
    return out_nb, in_nb, by_air


def sim_air(seeds_air, out_nb, by_air, rng):
    act = np.zeros(sn, bool); fr = [i for a in seeds_air for i in by_air[airports[a]]]; act[fr] = True
    while fr:
        nxt = []
        for u in fr:
            for v, p in out_nb[u]:
                if not act[v] and rng.random() < p: act[v] = True; nxt.append(v)
        fr = nxt
    return np.unique(s_air[act]), act


def mc_air(S, out_nb, by_air, R=300):
    rng_ = np.random.default_rng(11); tot = 0; lay = 0
    for _ in range(R):
        a, act = sim_air(S, out_nb, by_air, rng_); tot += len(a)
        lay += len({l for (x, l), i in sup.items() if act[i]})
    return tot / R, lay / R


def ris_air(k, in_nb, by_air, theta=20000, seed=0):
    """DE XUAT: RIS tren sieu do thi (san bay, hang): tap RR cua mot SAN BAY dich = tap san bay co the kich hoat bat ky lop nao cua no."""
    rng_ = np.random.default_rng(seed); cov = defaultdict(set)
    for t in range(theta):
        a = int(rng_.integers(A)); fr = list(by_air[airports[a]]); seen = set(fr)
        while fr:
            nxt = []
            for u in fr:
                for v, p in in_nb[u]:
                    if v not in seen and rng_.random() < p: seen.add(v); nxt.append(v)
            fr = nxt
        for x in {int(s_air[i]) for i in seen}: cov[x].add(t)
    S, covd = [], set()
    for _ in range(k):
        v = max(cov, key=lambda x: len(cov[x] - covd)); S.append(v); covd |= cov[v]
    return S


agg = fl.groupby(["di", "den"]).size().reset_index(name="weight").rename(columns={"di": "src_id", "den": "dst_id"})
ga = ICGraph(agg, DAYS, 0.05)
deg_layer = lambda l: [aid[a] for a, _ in sorted(nx.Graph([(a, b) for a, b in zip(E[E.lop == l].di, E[E.lop == l].den)]).degree(), key=lambda x: -x[1])]
Gagg = nx.Graph(); Gagg.add_edges_from(zip(agg.src_id, agg.dst_id))
mux = {"layers": LAYERS, "n_airports": A, "n_supra_nodes": sn, "deltas": {}}
K = 5
for delta in [0.05, 0.2, 0.5, 1.0]:
    out_nb, in_nb, by_air = build(0.05, delta)
    t = time.time(); S_mux = ris_air(K, in_nb, by_air); t_mux = time.time() - t
    S_agg = [aid[ga.nodes[v]] for v in ga.ris_greedy(K, 20000)[0][:0]] or [aid[x] for x in ga.ris_greedy(K, 20000)[0]]
    cand = {"Degree lớp lớn nhất (VJ)": deg_layer("VJ")[:K],
            "Degree mạng gộp": [aid[a] for a, _ in sorted(Gagg.degree(), key=lambda x: -x[1])[:K]],
            "RIS trên mạng gộp (bỏ qua lớp)": S_agg,
            "RIS đa lớp (đề xuất)": S_mux}
    row = {}
    for nm, S in cand.items():
        s, l = mc_air(S, out_nb, by_air)
        row[nm] = {"san_bay_tiep_can": round(s, 2), "so_lop_bi_anh_huong": round(l, 2), "tap": [airports[x] for x in S]}
    row["RIS đa lớp (đề xuất)"]["giay"] = round(t_mux, 2)
    mux["deltas"][str(delta)] = row; print("delta", delta, {k: v["san_bay_tiep_can"] for k, v in row.items()})
res["multiplex"] = mux
json.dump(res, open(f"{OUT}/im_ext.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1, default=str)

# ---------------- hinh
fig, ax = plt.subplots(1, 3, figsize=(15, 4))
Bs = list(budget["budgets"])
for nm, c in [("Tham lam theo lợi ích biên", "#2a78d6"), ("Tham lam lợi ích/chi phí (CEF)", "#eb6834"), ("Tốt nhất của hai (bảo đảm)", "#7b2cbf"),
              ("CEF + hoán đổi (đề xuất)", "#0b6e4f"), ("Degree/chi phí", "#e0a800"), ("Degree (bỏ qua chi phí)", "#adb5bd")]:
    ax[0].plot([float(b) for b in Bs], [budget["budgets"][b][nm]["sigma"] for b in Bs], marker="o", color=c, label=nm, lw=2.2 if "đề xuất" in nm else 1.3)
ax[0].set_xlabel("Ngân sách B"); ax[0].set_ylabel("σ(S)"); ax[0].set_title("Topic 15 – Ngân sách, chi phí không đồng nhất", fontsize=10); ax[0].legend(fontsize=7)
L = list(div["lambdas"])
ax[1].plot([float(l) for l in L], [div["lambdas"][l]["sigma"] for l in L], marker="o", color="#2a78d6", label="σ(S)")
ax2 = ax[1].twinx(); ax2.plot([float(l) for l in L], [div["lambdas"][l]["phu_nho_nhat"] * 100 for l in L], marker="s", color="#0b6e4f", label="Độ phủ cộng đồng nhỏ nhất (%)")
ax[1].set_xlabel("λ (trọng số đa dạng)"); ax[1].set_ylabel("σ(S)"); ax2.set_ylabel("Độ phủ nhỏ nhất (%)")
ax[1].set_title("Topic 16 – Đánh đổi lan truyền và đa dạng cộng đồng", fontsize=10); ax[1].legend(loc="lower left", fontsize=7); ax2.legend(loc="upper right", fontsize=7)
D = list(mux["deltas"]); x = np.arange(len(D)); w = 0.2
for i, (nm, c) in enumerate([("Degree lớp lớn nhất (VJ)", "#e0a800"), ("Degree mạng gộp", "#2a78d6"), ("RIS trên mạng gộp (bỏ qua lớp)", "#7b2cbf"), ("RIS đa lớp (đề xuất)", "#0b6e4f")]):
    ax[2].bar(x + (i - 1.5) * w, [mux["deltas"][d][nm]["san_bay_tiep_can"] for d in D], w, color=c, label=nm)
ax[2].set_xticks(x); ax[2].set_xticklabels([f"δ = {d}" for d in D]); ax[2].set_ylabel("Số sân bay bị ảnh hưởng")
ax[2].set_title("Topic 12 – Đa lớp theo hãng bay (k = 5)", fontsize=10); ax[2].legend(fontsize=7)
for a in ax: a.grid(alpha=.3); a.spines[["top"]].set_visible(False)
plt.tight_layout(); plt.savefig(f"{OUT}/fig_im_ext.png", dpi=160); plt.close()
print("done")
