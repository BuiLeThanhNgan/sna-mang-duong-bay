"""
TOPIC 5 - PHAT HIEN CONG DONG TRONG MANG DONG.
  Baseline: Louvain doc lap tung ngay, Leiden doc lap tung ngay.
  De xuat : Leiden tren do thi LAM MUOT theo thoi gian S_t = alpha*A_t + (1-alpha)*S_{t-1}  (rang buoc on dinh, y tuong evolutionary
            clustering - Chakrabarti 2006) + THEO DOI DANH TINH cong dong bang Jaccard de phat hien su kien (tach, nhap, sinh, mat).
  Danh gia: (1) mang tong hop co nhan that (SBM dong co su kien tach/nhap) - NMI voi nhan that, phat hien su kien;
            (2) du lieu ACV theo ngay - Q tren anh chup, NMI ngay-ngay (on dinh), thoi gian chay.
Chay: python run_dynamic.py -> out_temporal/dynamic.json, fig_dyn_*.png
"""
import json, time, itertools, os
import numpy as np, pandas as pd, networkx as nx, igraph as ig, leidenalg as la
from sklearn.metrics import normalized_mutual_info_score as NMI, adjusted_rand_score as ARI
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt

OUT = "out_temporal"; os.makedirs(OUT, exist_ok=True)


def to_ig(G, nodes):
    idx = {v: i for i, v in enumerate(nodes)}
    g = ig.Graph(n=len(nodes), edges=[(idx[u], idx[v]) for u, v in G.edges()])
    g.es["weight"] = [float(d.get("weight", 1)) for *_, d in G.edges(data=True)]
    return g


def leiden(G, nodes, seed=0):
    g = to_ig(G, nodes)
    p = la.find_partition(g, la.ModularityVertexPartition, weights="weight", seed=seed)
    return {nodes[i]: c for c, mem in enumerate(p) for i in mem}


def louvain(G, nodes, seed=0):
    return {v: i for i, c in enumerate(nx.community.louvain_communities(G, weight="weight", seed=seed)) for v in c}


def modularity(G, part):
    comms = {}
    for v, c in part.items():
        if v in G: comms.setdefault(c, set()).add(v)
    return nx.community.modularity(G, list(comms.values()), weight="weight")


def smooth_seq(snaps, alpha):
    S = None; out = []
    for A in snaps:
        if S is None: S = nx.Graph(A)
        else:
            T = nx.Graph()
            for u, v, d in S.edges(data=True): T.add_edge(u, v, weight=(1 - alpha) * d["weight"])
            for u, v, d in A.edges(data=True):
                T.add_edge(u, v, weight=T[u][v]["weight"] + alpha * d["weight"] if T.has_edge(u, v) else alpha * d["weight"])
            S = T
        out.append(S)
    return out


def track(parts, thr=0.3):
    """Theo doi danh tinh cong dong giua 2 thoi diem lien tiep bang Jaccard; tra ve danh sach su kien moi buoc."""
    events = []
    for t in range(1, len(parts)):
        A, B = {}, {}
        for v, c in parts[t - 1].items(): A.setdefault(c, set()).add(v)
        for v, c in parts[t].items(): B.setdefault(c, set()).add(v)
        A = {k: v for k, v in A.items() if len(v) >= 3}; B = {k: v for k, v in B.items() if len(v) >= 3}
        J = {(a, b): len(A[a] & B[b]) / len(A[a] | B[b]) for a in A for b in B}
        succ = {a: [b for b in B if J[(a, b)] >= thr] for a in A}
        pred = {b: [a for a in A if J[(a, b)] >= thr] for b in B}
        ev = {"tiep_tuc": 0, "tach": 0, "nhap": 0, "sinh": 0, "mat": 0}
        for a, s in succ.items():
            if not s: ev["mat"] += 1
            elif len(s) > 1: ev["tach"] += 1
        for b, p in pred.items():
            if not p: ev["sinh"] += 1
            elif len(p) > 1: ev["nhap"] += 1
            elif len(succ[p[0]]) == 1: ev["tiep_tuc"] += 1
        events.append(ev)
    return events


def adaptive(snaps, seed=0, alpha=0.5, tau=0.85):
    """DE XUAT (ban thich nghi): lam muot nhu tren, nhung neu phan hoach doc lap cua ngay t lech manh khoi phan hoach lam muot
    (NMI < tau) thi coi la co SU KIEN -> dat lai bo nho (S_t = A_t). Giu on dinh khi mang it doi, phan ung nhanh khi co thay doi that."""
    S = None; out = []
    for A in snaps:
        nodes = sorted(A); ind = leiden(A, nodes, seed)
        if S is None: S = nx.Graph(A); out.append(ind); continue
        T = nx.Graph()
        for u, v, d in S.edges(data=True): T.add_edge(u, v, weight=(1 - alpha) * d["weight"])
        for u, v, d in A.edges(data=True):
            T.add_edge(u, v, weight=T[u][v]["weight"] + alpha * d["weight"] if T.has_edge(u, v) else alpha * d["weight"])
        sm = {v: c for v, c in leiden(T, sorted(T), seed).items() if v in A}
        if NMI([ind[v] for v in nodes], [sm[v] for v in nodes]) < tau:
            S = nx.Graph(A); out.append(ind)            # su kien: reset bo nho
        else:
            S = T; out.append(sm)
    return out


METHODS = {
    "Louvain độc lập": lambda snaps, nodes, s: [louvain(A, sorted(A), s) for A in snaps],
    "Leiden độc lập": lambda snaps, nodes, s: [leiden(A, sorted(A), s) for A in snaps],
    "Leiden làm mượt (đề xuất)": lambda snaps, nodes, s: [{v: c for v, c in leiden(S, sorted(S), s).items() if v in A}
                                                          for S, A in zip(smooth_seq(snaps, 0.5), snaps)],
    "Làm mượt thích nghi (thử nghiệm)": lambda snaps, nodes, s: adaptive(snaps, s),
}
res = {}

# ============================================================ (1) mang tong hop co nhan that
rng = np.random.default_rng(0)
T = 12; n_per = 30; base = [n_per] * 4
truth, snaps = [], []
for t in range(T):
    sizes = base if t < 6 else [n_per, n_per, n_per // 2, n_per // 2, n_per]     # t = 6: cong dong 2 TACH doi
    if t >= 9: sizes = [n_per * 2, n_per // 2, n_per // 2, n_per]               # t = 9: cong dong 0 va 1 NHAP lai
    k = len(sizes); P = np.full((k, k), 0.03); np.fill_diagonal(P, 0.30)
    G = nx.stochastic_block_model(sizes, P.tolist(), seed=int(rng.integers(1e9)))
    for u, v in G.edges(): G[u][v]["weight"] = 1.0
    lab = {}
    for c, members in enumerate(G.graph["partition"]):
        for v in members: lab[v] = c
    truth.append(lab); snaps.append(G)
syn = {}
for m, f in METHODS.items():
    t0 = time.time(); P = f(snaps, None, 0); sec = time.time() - t0
    nmi = [round(NMI([truth[t][v] for v in sorted(truth[t])], [P[t][v] for v in sorted(truth[t])]), 3) for t in range(T)]
    ari = [round(ARI([truth[t][v] for v in sorted(truth[t])], [P[t][v] for v in sorted(truth[t])]), 3) for t in range(T)]
    cons = [round(NMI([P[t - 1][v] for v in sorted(P[t])], [P[t][v] for v in sorted(P[t])]), 3) for t in range(1, T)]
    ev = track(P)
    syn[m] = {"NMI_truth": nmi, "ARI_truth": ari, "NMI_TB": round(float(np.mean(nmi)), 3), "ARI_TB": round(float(np.mean(ari)), 3),
              "NMI_lien_tiep": cons, "events": ev, "seconds": round(sec, 3),
              "phat_hien_tach_t6": ev[5]["tach"] > 0, "phat_hien_nhap_t9": ev[8]["nhap"] > 0,
              "su_kien_gia": int(sum(e["tach"] + e["nhap"] + e["sinh"] + e["mat"] for i, e in enumerate(ev) if i not in (5, 8)))}
    print(m, syn[m]["NMI_TB"], syn[m]["ARI_TB"], "tach", syn[m]["phat_hien_tach_t6"], "nhap", syn[m]["phat_hien_nhap_t9"], "gia", syn[m]["su_kien_gia"])
res["synthetic"] = {"setup": "SBM dong 120 nut, 12 thoi diem, 4 cong dong, p_trong = 0,30, p_ngoai = 0,03; t=6 tach, t=9 nhap", "methods": syn}

# ============================================================ (2) du lieu ACV theo ngay
ICAO2IATA = {"VVTS": "SGN", "VVNB": "HAN", "VVDN": "DAD", "VVCR": "CXR", "VVPQ": "PQC", "VVCI": "HPH", "VVVH": "VII", "VVPB": "HUI",
             "VVCT": "VCA", "VVDL": "DLI", "VVBM": "BMV", "VVPC": "UIH", "VVTX": "THD", "VVDH": "VDH", "VVPK": "PXU", "VVTH": "TBB",
             "VVCA": "VCL", "VVCS": "VCS", "VVCM": "CAH", "VVDB": "DIN", "VVRG": "VKG", "VVVD": "VDO"}
ext = pd.read_csv("out_acv_intl/flights_clean.csv")[["di", "den", "ngay"]]
DAYS = sorted(ext.ngay.unique())
def g_of(f):
    G = nx.Graph()
    for (a, b), w in f.assign(u=f[["di", "den"]].min(axis=1), v=f[["di", "den"]].max(axis=1)).groupby(["u", "v"]).size().items():
        G.add_edge(a, b, weight=float(w))
    return G
snaps = [g_of(ext[ext.ngay == d]) for d in DAYS]
real = {}
for m, f in METHODS.items():
    runs = []
    for s in range(10):
        t0 = time.time(); P = f(snaps, None, s); runs.append((P, time.time() - t0))
    P0 = runs[0][0]
    q = [round(modularity(A, P0[t]), 4) for t, A in enumerate(snaps)]
    cons = []
    for t in range(1, len(snaps)):
        common = sorted(set(P0[t - 1]) & set(P0[t]))
        cons.append(round(NMI([P0[t - 1][v] for v in common], [P0[t][v] for v in common]), 3))
    seedstab = [np.mean([NMI([runs[a][0][t][v] for v in sorted(snaps[t])], [runs[b][0][t][v] for v in sorted(snaps[t])])
                         for a, b in itertools.combinations(range(10), 2)]) for t in range(len(snaps))]
    real[m] = {"Q_ngay": q, "Q_TB": round(float(np.mean(q)), 4), "NMI_lien_tiep": cons, "NMI_lien_tiep_TB": round(float(np.mean(cons)), 3),
               "on_dinh_seed_TB": round(float(np.mean(seedstab)), 3), "seconds_TB": round(float(np.mean([r[1] for r in runs])), 3),
               "events": track(P0), "so_cong_dong": [len(set(p.values())) for p in P0]}
    print(m, real[m]["Q_TB"], real[m]["NMI_lien_tiep_TB"], real[m]["on_dinh_seed_TB"], real[m]["so_cong_dong"])
res["acv_daily"] = {"days": DAYS, "network": "Viet Nam mo rong (noi dia + quoc te), moi ngay 1 anh chup", "methods": real}
# do nhay alpha
alpha_s = {}
for a in [0.2, 0.35, 0.5, 0.7, 0.9, 1.0]:
    P = [{v: c for v, c in leiden(S, sorted(S), 0).items() if v in A} for S, A in zip(smooth_seq(snaps, a), snaps)]
    q = np.mean([modularity(A, P[t]) for t, A in enumerate(snaps)])
    c = np.mean([NMI([P[t - 1][v] for v in sorted(set(P[t - 1]) & set(P[t]))], [P[t][v] for v in sorted(set(P[t - 1]) & set(P[t]))]) for t in range(1, len(P))])
    alpha_s[str(a)] = {"Q_TB": round(float(q), 4), "NMI_lien_tiep_TB": round(float(c), 3)}
res["alpha_sensitivity"] = alpha_s; print(alpha_s)
json.dump(res, open(f"{OUT}/dynamic.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1, default=str)

# ---- hinh
C = {"Louvain độc lập": "#2a78d6", "Leiden độc lập": "#eb6834", "Leiden làm mượt (đề xuất)": "#0b6e4f", "Làm mượt thích nghi (thử nghiệm)": "#c8102e"}
fig, ax = plt.subplots(1, 3, figsize=(13, 3.8))
for m, d in syn.items():
    ax[0].plot(range(T), d["NMI_truth"], marker="o", ms=3, color=C[m], label=m)
for x in (6, 9): ax[0].axvline(x, color="#999", ls=":")
ax[0].set_title("Mạng tổng hợp: NMI với nhãn thật\n(t = 6 tách, t = 9 nhập)", fontsize=9); ax[0].set_ylim(0, 1.05); ax[0].set_xlabel("thời điểm")
for m, d in real.items():
    ax[1].plot(range(1, len(DAYS)), d["NMI_lien_tiep"], marker="o", ms=3, color=C[m], label=m)
ax[1].set_title("ACV: NMI giữa hai ngày liên tiếp (ổn định)", fontsize=9); ax[1].set_ylim(0, 1.05)
ax[1].set_xticks(range(1, len(DAYS))); ax[1].set_xticklabels([d[8:10] + "/" + d[5:7] for d in DAYS[1:]], fontsize=7)
xs = [float(a) for a in alpha_s]
ax[2].plot(xs, [alpha_s[a]["Q_TB"] for a in alpha_s], marker="o", color="#2a78d6", label="Q trung bình (chất lượng)")
ax[2].plot(xs, [alpha_s[a]["NMI_lien_tiep_TB"] for a in alpha_s], marker="s", color="#0b6e4f", label="NMI liên tiếp (ổn định)")
ax[2].set_xlabel("α (α = 1: không làm mượt)"); ax[2].set_title("Đánh đổi chất lượng – ổn định theo α", fontsize=9); ax[2].legend(fontsize=7)
ax[0].legend(fontsize=7)
for a_ in ax: a_.grid(alpha=.3); a_.spines[["top", "right"]].set_visible(False)
plt.tight_layout(); plt.savefig(f"{OUT}/fig_dyn.png", dpi=160); plt.close()
print("done")
