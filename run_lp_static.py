"""
TOPIC 2 - DU DOAN LIEN KET BANG HOC BIEU DIEN DO THI (Graph Representation Learning), nhieu mang.
  Baseline : Common Neighbors, Jaccard, Adamic-Adar, Preferential Attachment; Node2Vec + LR;
             GAE va VGAE (Kipf & Welling 2016) - tu cai dat bang numpy (bo ma hoa GCN 2 lop, giai ma tich vo huong, Adam).
  De xuat  : LAI GAE + DO DO CAU TRUC: hoi quy logistic tren [diem GAE, CN, AA, PA] - ket hop bieu dien hoc duoc voi tin hieu cuc bo.
  Kiem soat ro ri: chia canh 85/5/10 (train/val/test), MOI dac trung va bieu dien chi tinh tren do thi train; mo hinh lai hoc tren tap val.
  Mat can bang lop: danh gia o ti le am:duong 1:1 va 1:10.  Chi so: AUC, AP, Precision@K.
  Mang: Toan cau (OpenSky), VN mo rong (ACV), Les Miserables (mang xa hoi chuan).
Chay: python run_lp_static.py -> out_temporal/lp_static.json, fig_lp_static.png
"""
import json, math, random, time
import numpy as np, pandas as pd, networkx as nx, scipy.sparse as sp
from gensim.models import Word2Vec
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import roc_auc_score, average_precision_score
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt

OUT = "out_temporal"


def load(path):
    e = pd.read_csv(path); G = nx.Graph()
    for s, d in zip(e.src_id, e.dst_id):
        if s != d: G.add_edge(s, d)
    return G.subgraph(max(nx.connected_components(G), key=len)).copy()


def split(G, seed):
    rng = random.Random(seed); E = list(G.edges()); rng.shuffle(E)
    T = nx.Graph(); T.add_nodes_from(G); te, va, tr = [], [], []
    nt, nv = int(0.10 * len(E)), int(0.05 * len(E))
    # giu cay khung trong train de khong co dinh co lap
    span = set(map(frozenset, nx.minimum_spanning_edges(G, data=False)))
    for e in E:
        if frozenset(e) in span: tr.append(e)
        elif len(te) < nt: te.append(e)
        elif len(va) < nv: va.append(e)
        else: tr.append(e)
    T.add_edges_from(tr)
    nodes = list(G); es = set(map(frozenset, G.edges()))
    def neg(k):
        out = set()
        while len(out) < k:
            u, v = rng.sample(nodes, 2)
            if frozenset((u, v)) not in es: out.add((u, v))
        return list(out)
    return T, te, va, neg(10 * len(te)), neg(len(va))


def heur(T, pairs):
    cn = [len(list(nx.common_neighbors(T, u, v))) for u, v in pairs]
    jac = [p for _, _, p in nx.jaccard_coefficient(T, pairs)]
    aa = [p for _, _, p in nx.adamic_adar_index(T, pairs)]
    pa = [math.log1p(p) for _, _, p in nx.preferential_attachment(T, pairs)]
    return {"Common Neighbors": np.array(cn, float), "Jaccard": np.array(jac), "Adamic–Adar": np.array(aa), "Preferential Attachment": np.array(pa)}


def node2vec(T, seed=0, dim=32):
    rnd = random.Random(seed); walks = []
    nodes = list(T)
    for _ in range(10):
        rnd.shuffle(nodes)
        for s in nodes:
            w = [s]
            for _ in range(19):
                nb = list(T[w[-1]])
                if not nb: break
                w.append(rnd.choice(nb))
            walks.append([str(x) for x in w])
    m = Word2Vec(walks, vector_size=dim, window=5, min_count=0, sg=1, workers=1, seed=seed, epochs=5)
    return {v: m.wv[str(v)] for v in T}


class GAE:
    """GAE / VGAE tu cai dat: Z = A_hat ReLU(A_hat W0) W1 (dac trung dau vao = ma tran don vi)."""
    def __init__(self, T, variational=False, h=32, d=16, seed=0, lr=0.01, epochs=200):
        self.nodes = list(T); self.idx = {v: i for i, v in enumerate(self.nodes)}; n = len(self.nodes)
        A = nx.to_scipy_sparse_array(T, nodelist=self.nodes, format="csr") + sp.eye(n)
        dinv = sp.diags(1 / np.sqrt(np.asarray(A.sum(1)).ravel())); self.Ah = (dinv @ A @ dinv).tocsr()
        r = np.random.default_rng(seed); g = lambda a, b: r.normal(0, math.sqrt(2 / (a + b)), (a, b))
        self.P = {"W0": g(n, h), "W1": g(h, d)}
        if variational: self.P["Ws"] = g(h, d) * 0.1
        self.var = variational; self.r = r; self.lr = lr; self.epochs = epochs
        self.m = {k: np.zeros_like(v) for k, v in self.P.items()}; self.v = {k: np.zeros_like(v) for k, v in self.P.items()}
        self.E = np.array([(self.idx[u], self.idx[v]) for u, v in T.edges()]); self.n = n
        self.fit()

    def forward(self, train=True):
        P0 = self.Ah @ self.P["W0"]; H = np.maximum(P0, 0); AH = self.Ah @ H
        mu = AH @ self.P["W1"]
        if not self.var: return mu, (P0, H, AH, None, None)
        ls = np.clip(AH @ self.P["Ws"], -5, 3); eps = self.r.normal(size=mu.shape) if train else 0
        return mu + eps * np.exp(ls), (P0, H, AH, ls, eps)

    def fit(self):
        for ep in range(1, self.epochs + 1):
            Z, (P0, H, AH, ls, eps) = self.forward(True)
            neg = self.r.integers(0, self.n, size=self.E.shape)
            pairs = np.vstack([self.E, neg]); y = np.r_[np.ones(len(self.E)), np.zeros(len(neg))]
            s = (Z[pairs[:, 0]] * Z[pairs[:, 1]]).sum(1); p = 1 / (1 + np.exp(-s))
            g = (p - y) / len(y)
            dZ = np.zeros_like(Z)
            np.add.at(dZ, pairs[:, 0], g[:, None] * Z[pairs[:, 1]]); np.add.at(dZ, pairs[:, 1], g[:, None] * Z[pairs[:, 0]])
            grads = {}
            if self.var:
                mu = AH @ self.P["W1"]; sd = np.exp(ls)
                dmu = dZ + mu / (self.n * self.n); dls = dZ * eps * sd - (1 - sd ** 2) / (self.n * self.n)
                grads["W1"] = AH.T @ dmu; grads["Ws"] = AH.T @ dls
                dAH = dmu @ self.P["W1"].T + dls @ self.P["Ws"].T
            else:
                grads["W1"] = AH.T @ dZ; dAH = dZ @ self.P["W1"].T
            dH = self.Ah @ dAH; dP0 = dH * (P0 > 0); grads["W0"] = self.Ah @ dP0
            for k in self.P:                                     # Adam
                self.m[k] = 0.9 * self.m[k] + 0.1 * grads[k]; self.v[k] = 0.999 * self.v[k] + 0.001 * grads[k] ** 2
                mh = self.m[k] / (1 - 0.9 ** ep); vh = self.v[k] / (1 - 0.999 ** ep)
                self.P[k] -= self.lr * mh / (np.sqrt(vh) + 1e-8)
        self.Z = self.forward(False)[0]

    def score(self, pairs):
        return np.array([1 / (1 + math.exp(-float(self.Z[self.idx[u]] @ self.Z[self.idx[v]]))) for u, v in pairs])


def p_at_k(y, s):
    k = int(y.sum()); return float(y[np.argsort(-s)[:k]].mean())


NETS = {"Toàn cầu": load("out/edges_weighted.csv"), "VN mở rộng": load("out_acv_intl/edges_weighted.csv"),
        "Les Misérables": nx.les_miserables_graph()}
res = {}
for name, G in NETS.items():
    print(f"== {name}: {G.number_of_nodes()} dinh, {G.number_of_edges()} canh")
    acc = {}
    for seed in range(3):
        T, te, va, neg_te, neg_va = split(G, seed)
        H_va = heur(T, va + neg_va); H_te = heur(T, te + neg_te)
        y_va = np.r_[np.ones(len(va)), np.zeros(len(neg_va))]
        S = dict(H_te); times = {}
        t = time.time(); z = node2vec(T, seed); times["Node2Vec + LR"] = time.time() - t
        fv = np.array([z[u] * z[v] for u, v in va + neg_va]); ft = np.array([z[u] * z[v] for u, v in te + neg_te])
        S["Node2Vec + LR"] = LogisticRegression(max_iter=2000).fit(fv, y_va).predict_proba(ft)[:, 1]
        t = time.time(); gae = GAE(T, False, seed=seed); times["GAE"] = time.time() - t; S["GAE"] = gae.score(te + neg_te)
        t = time.time(); vg = GAE(T, True, seed=seed); times["VGAE"] = time.time() - t; S["VGAE"] = vg.score(te + neg_te)
        Xv = np.c_[gae.score(va + neg_va), H_va["Common Neighbors"], H_va["Adamic–Adar"], H_va["Preferential Attachment"]]
        Xt = np.c_[S["GAE"], H_te["Common Neighbors"], H_te["Adamic–Adar"], H_te["Preferential Attachment"]]
        sc = StandardScaler().fit(Xv)
        S["Lai GAE + cấu trúc (đề xuất)"] = LogisticRegression(max_iter=2000).fit(sc.transform(Xv), y_va).predict_proba(sc.transform(Xt))[:, 1]
        y10 = np.r_[np.ones(len(te)), np.zeros(len(neg_te))]
        k1 = len(te) + len(te)                                                  # ti le 1:1 = lay len(te) am dau tien
        for m, s in S.items():
            a = acc.setdefault(m, {"AUC": [], "AP_1:1": [], "AP_1:10": [], "P@K_1:10": [], "giay": []})
            a["AUC"].append(roc_auc_score(y10, s))
            a["AP_1:1"].append(average_precision_score(y10[:k1], s[:k1])); a["AP_1:10"].append(average_precision_score(y10, s))
            a["P@K_1:10"].append(p_at_k(y10, s)); a["giay"].append(times.get(m, 0.0))
    res[name] = {"n": G.number_of_nodes(), "m": G.number_of_edges(),
                 "methods": {m: {k: round(float(np.mean(v)), 4) for k, v in a.items()} for m, a in acc.items()}}
    for m, a in res[name]["methods"].items(): print(f"   {m:<32} AUC={a['AUC']:.3f} AP1:1={a['AP_1:1']:.3f} AP1:10={a['AP_1:10']:.3f} P@K={a['P@K_1:10']:.3f}")
json.dump(res, open(f"{OUT}/lp_static.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)

ms = list(next(iter(res.values()))["methods"]); x = np.arange(len(ms)); w = 0.27
fig, ax = plt.subplots(1, 2, figsize=(14, 4))
for i, (n, c) in enumerate(zip(res, ["#2a78d6", "#eb6834", "#7b2cbf"])):
    ax[0].bar(x + (i - 1) * w, [res[n]["methods"][m]["AUC"] for m in ms], w, color=c, label=n)
    ax[1].bar(x + (i - 1) * w, [res[n]["methods"][m]["AP_1:10"] for m in ms], w, color=c, label=n)
for a, t in [(ax[0], "AUC"), (ax[1], "Average Precision (âm:dương = 10:1)")]:
    a.set_xticks(x); a.set_xticklabels(ms, rotation=30, ha="right", fontsize=7.5); a.set_ylim(0, 1.05); a.set_title(t, fontsize=10)
    a.grid(axis="y", alpha=.3); a.spines[["top", "right"]].set_visible(False)
ax[0].legend(fontsize=8); plt.suptitle("Topic 2 – Dự đoán liên kết trên ba mạng (chia 85/5/10, trung bình 3 lần chia)", fontsize=11)
plt.tight_layout(); plt.savefig(f"{OUT}/fig_lp_static.png", dpi=160); plt.close()
print("done")
