"""
TOPIC 2 - DU DOAN LIEN KET THEO THOI GIAN (du lieu ACV, moi ngay 1 anh chup).
  Bai toan: dung cac ngay < t du doan cap san bay CO chuyen bay vao ngay t.  Chia theo thoi gian -> khong ro ri du lieu tuong lai.
  Baseline: Common Neighbors, Jaccard, Adamic-Adar, Resource Allocation, Preferential Attachment, Tan suat lich su,
            Node2Vec (p = q = 1) + Logistic Regression (dac trung Hadamard).
  De xuat : Ket hop dac trung cau truc + tan suat lich su -> Logistic Regression; bien the them Node2Vec de kiem tra (ablation).
            Bo phan loai hoc tren ngay t-1 (dac trung tinh tu cac ngay < t-1), danh gia tren ngay t.
  Lay mau am: cap khong co chuyen ngay t, ti le 5:1; them danh gia rieng TUYEN MOI (chua tung xuat hien) - truong hop kho.
  Chi so: AUC, Average Precision, Precision@K (K = so tuyen that).
Chay: python run_lp_v2.py -> out_temporal/lp_v2.json, fig_lp_v2.png
"""
import json, itertools, os, random
import numpy as np, pandas as pd, networkx as nx
from gensim.models import Word2Vec
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import roc_auc_score, average_precision_score
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt

OUT = "out_temporal"
ICAO2IATA = {"VVTS": "SGN", "VVNB": "HAN", "VVDN": "DAD", "VVCR": "CXR", "VVPQ": "PQC", "VVCI": "HPH", "VVVH": "VII", "VVPB": "HUI",
             "VVCT": "VCA", "VVDL": "DLI", "VVBM": "BMV", "VVPC": "UIH", "VVTX": "THD", "VVDH": "VDH", "VVPK": "PXU", "VVTH": "TBB",
             "VVCA": "VCL", "VVCS": "VCS", "VVCM": "CAH", "VVDB": "DIN", "VVRG": "VKG", "VVVD": "VDO"}
dom = pd.read_csv("out_acv/flights_clean.csv")
dom = pd.DataFrame({"a": dom.estDepartureAirport.map(ICAO2IATA), "b": dom.estArrivalAirport.map(ICAO2IATA), "ngay": dom.ngay})
ext = pd.read_csv("out_acv_intl/flights_clean.csv")[["di", "den", "ngay"]].rename(columns={"di": "a", "den": "b"})
DAYS = sorted(dom.ngay.unique())
key = lambda u, v: (u, v) if u < v else (v, u)


def graph(f):
    G = nx.Graph()
    for (a, b), w in f.assign(u=f[["a", "b"]].min(axis=1), v=f[["a", "b"]].max(axis=1)).groupby(["u", "v"]).size().items():
        G.add_edge(a, b, weight=float(w))
    return G


def node2vec(G, dim=32, walks=10, length=20, seed=0):
    rnd = random.Random(seed); seqs = []
    nodes = list(G)
    for _ in range(walks):
        rnd.shuffle(nodes)
        for s in nodes:
            w = [s]
            for _ in range(length - 1):
                nb = list(G[w[-1]])
                if not nb: break
                ws = [G[w[-1]][x]["weight"] for x in nb]
                w.append(rnd.choices(nb, weights=ws)[0])
            seqs.append(w)
    m = Word2Vec(seqs, vector_size=dim, window=5, min_count=0, sg=1, workers=1, seed=seed, epochs=5)
    return {v: m.wv[v] for v in G}


def features(F, days_hist, pairs, emb=True):
    G = graph(F[F.ngay.isin(days_hist)])
    hist = {}
    for d in days_hist:
        for e in graph(F[F.ngay == d]).edges: hist[key(*e)] = hist.get(key(*e), 0) + 1
    ok = [(u, v) for u, v in pairs if u in G and v in G]
    cn = {p: len(list(nx.common_neighbors(G, *p))) for p in ok}
    jac = {(u, v): s for u, v, s in nx.jaccard_coefficient(G, ok)}
    aa = {(u, v): s for u, v, s in nx.adamic_adar_index(G, ok)}
    ra = {(u, v): s for u, v, s in nx.resource_allocation_index(G, ok)}
    pa = {(u, v): s for u, v, s in nx.preferential_attachment(G, ok)}
    X = pd.DataFrame({"Common Neighbors": [cn.get(p, 0) for p in pairs], "Jaccard": [jac.get(p, 0) for p in pairs],
                      "Adamic–Adar": [aa.get(p, 0) for p in pairs], "Resource Allocation": [ra.get(p, 0) for p in pairs],
                      "Preferential Attachment": [np.log1p(pa.get(p, 0)) for p in pairs],
                      "Tần suất lịch sử": [hist.get(key(*p), 0) / len(days_hist) for p in pairs]})
    E = None
    if emb:
        z = node2vec(G); d = len(next(iter(z.values())))
        E = np.array([z[u] * z[v] if u in z and v in z else np.zeros(d) for u, v in pairs])
    return X, E, hist


def sample(F, d, rng, ratio=5):
    Gt = graph(F[F.ngay == d]); nodes = sorted(set(F.a) | set(F.b))
    pos = sorted(key(*e) for e in Gt.edges)
    ps = set(pos); allp = [p for p in itertools.combinations(nodes, 2) if p not in ps]
    neg = [allp[i] for i in rng.choice(len(allp), min(len(allp), ratio * len(pos)), replace=False)]
    return pos + neg, np.array([1] * len(pos) + [0] * len(neg))


def p_at_k(y, s):
    k = int(y.sum()); order = np.argsort(-np.asarray(s)); return float(y[order[:k]].mean())


rows = []
for name, F in [("noi_dia", dom), ("mo_rong", ext)]:
    rng = np.random.default_rng(0)
    for t in range(4, len(DAYS)):
        d_tr, d_te = DAYS[t - 1], DAYS[t]
        P_tr, y_tr = sample(F, d_tr, rng); X_tr, E_tr, _ = features(F, DAYS[:t - 1], P_tr)
        P_te, y_te = sample(F, d_te, rng); X_te, E_te, hist = features(F, DAYS[:t], P_te)
        scores = {c: X_te[c].values for c in X_te.columns}
        sc = StandardScaler().fit(E_tr)
        lr = LogisticRegression(max_iter=2000).fit(sc.transform(E_tr), y_tr); scores["Node2Vec + LR"] = lr.predict_proba(sc.transform(E_te))[:, 1]
        C_tr = np.hstack([X_tr.values, E_tr]); C_te = np.hstack([X_te.values, E_te]); sc2 = StandardScaler().fit(C_tr)
        lr2 = LogisticRegression(max_iter=2000, C=0.5).fit(sc2.transform(C_tr), y_tr)
        scores["Kết hợp + Node2Vec"] = lr2.predict_proba(sc2.transform(C_te))[:, 1]
        sc3 = StandardScaler().fit(X_tr.values)
        lr3 = LogisticRegression(max_iter=2000).fit(sc3.transform(X_tr.values), y_tr)
        scores["Kết hợp cấu trúc + lịch sử (đề xuất)"] = lr3.predict_proba(sc3.transform(X_te.values))[:, 1]
        new = np.array([key(*p) not in hist for p in P_te])     # cap chua tung co chuyen trong lich su
        for m, s in scores.items():
            r = {"mang": name, "ngay": d_te, "phuong_phap": m, "AUC": roc_auc_score(y_te, s), "AP": average_precision_score(y_te, s),
                 "P@K": p_at_k(y_te, s), "so_duong": int(y_te.sum()), "tuyen_moi": int((new & (y_te == 1)).sum())}
            if (new & (y_te == 1)).sum() >= 2:
                r["AUC_tuyen_moi"] = roc_auc_score(y_te[new], np.asarray(s)[new])
            rows.append(r)
R = pd.DataFrame(rows); R.to_csv(f"{OUT}/lp_v2_daily.csv", index=False, encoding="utf-8-sig")
summ = R.groupby(["mang", "phuong_phap"])[["AUC", "AP", "P@K", "AUC_tuyen_moi"]].mean().round(4)
print(summ.to_string())
out = {"setup": __doc__.strip().splitlines()[1:9], "summary": {m: summ.loc[m].to_dict(orient="index") for m in ["noi_dia", "mo_rong"]},
       "new_routes": R.groupby("mang").tuyen_moi.sum().to_dict() if False else {m: int(R[(R.mang == m) & (R.phuong_phap == "Jaccard")].tuyen_moi.sum()) for m in ["noi_dia", "mo_rong"]}}
json.dump(out, open(f"{OUT}/lp_v2.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1, default=lambda x: None if x != x else x)

order = ["Tần suất lịch sử", "Preferential Attachment", "Adamic–Adar", "Resource Allocation", "Common Neighbors", "Jaccard", "Node2Vec + LR", "Kết hợp cấu trúc + lịch sử (đề xuất)", "Kết hợp + Node2Vec"]
fig, ax = plt.subplots(1, 2, figsize=(12, 3.8), sharey=True)
for i, (m, t_) in enumerate([("noi_dia", "Nội địa (19 sân bay)"), ("mo_rong", "VN mở rộng (160 sân bay)")]):
    s = summ.loc[m].reindex(order); x = np.arange(len(order)); w = 0.27
    for j, (c, col) in enumerate([("AUC", "#2a78d6"), ("AP", "#eb6834"), ("P@K", "#0b6e4f")]):
        ax[i].bar(x + (j - 1) * w, s[c], w, color=col, label=c)
    ax[i].set_xticks(x); ax[i].set_xticklabels(order, rotation=30, ha="right", fontsize=7); ax[i].set_title(t_, fontsize=10)
    ax[i].set_ylim(0, 1.05); ax[i].grid(axis="y", alpha=.3); ax[i].spines[["top", "right"]].set_visible(False)
ax[0].legend(fontsize=8); plt.suptitle("Dự đoán tuyến có chuyến bay ngày hôm sau (chia theo thời gian)", fontsize=11)
plt.tight_layout(); plt.savefig(f"{OUT}/fig_lp_v2.png", dpi=160); plt.close()
print(out["new_routes"])
