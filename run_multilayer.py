"""
MANG DA LOP THEO HANG BAY (du lieu ACV, mang VN mo rong; moi hang la mot lop, cac hang nuoc ngoai gop 1 lop):
  TOPIC 11 - Phat hien cong dong tren mang da lop.
     Baseline: Louvain tung lop; gop tat ca lop (mang tong hop); Leiden multiplex modularity (trong so lop bang nhau).
     De xuat : Leiden multiplex voi TRONG SO LOP HOC THEO DO HUU ICH: w_l ~ (Q cua lop l khi chay rieng) x (do phu nut cua lop),
               chuan hoa tong = so lop; lop nhieu nhieu (it cau truc) bi giam trong so.
     Danh gia: Q cua phan hoach tren tung lop va tren mang gop; NMI giua cac lop; on dinh 10 seed; KHA NANG CHIU NHIEU:
               thay 30% canh cua mot lop bang canh ngau nhien, do NMI voi phan hoach goc.
  TOPIC 14 - Du doan lien ket tren mang da lop va dong: du doan (cap san bay, hang) co chuyen vao ngay t.
     Baseline: tan suat lich su cung lop; cau truc cung lop (AA, PA); tong hop (bo qua lop).
     De xuat : hoi quy logistic tren: lich su cung lop co SUY GIAM THEO THOI GIAN (trong so e^{-(t-s)/tau}, "chu y theo thoi gian"),
               lich su cac lop khac tren cung cap, cau truc cung lop va lop gop.
     Chia theo thoi gian, AUC / AP / Recall@K, tach rieng cap (tuyen, hang) moi.
Chay: python run_multilayer.py -> out_temporal/multilayer.json, fig_multilayer.png
"""
import json, os, itertools, math, time
import numpy as np, pandas as pd, networkx as nx, igraph as ig, leidenalg as la
from sklearn.metrics import normalized_mutual_info_score as NMI, roc_auc_score, average_precision_score
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt

OUT = "out_temporal"
fl = pd.read_csv("out_acv_intl/flights_clean.csv")
MAIN = ["VJ", "VN", "9G", "VU", "0V", "BL"]
NAME = {"VJ": "Vietjet", "VN": "Vietnam Airlines", "9G": "Sun PhuQuoc", "VU": "Vietravel", "0V": "VASCO", "BL": "Pacific", "FOR": "Hãng nước ngoài"}
fl["lop"] = fl.airline.where(fl.airline.isin(MAIN), "FOR")
LAYERS = MAIN + ["FOR"]
fl["u"] = fl[["di", "den"]].min(axis=1); fl["v"] = fl[["di", "den"]].max(axis=1)
NODES = sorted(set(fl.u) | set(fl.v)); IDX = {a: i for i, a in enumerate(NODES)}
DAYS = sorted(fl.ngay.unique())
res = {"layers": {l: NAME[l] for l in LAYERS}}


def layer_graph(f):
    G = nx.Graph(); G.add_nodes_from(NODES)
    for (a, b), w in f.groupby(["u", "v"]).size().items(): G.add_edge(a, b, weight=float(w))
    return G


def to_ig(G):
    g = ig.Graph(n=len(NODES), edges=[(IDX[a], IDX[b]) for a, b in G.edges()])
    g.es["weight"] = [d["weight"] for *_, d in G.edges(data=True)]
    return g


def leiden_multi(Gs, weights, seed=0):
    gs = [to_ig(G) for G in Gs]
    parts = [la.RBConfigurationVertexPartition(g, weights="weight", resolution_parameter=1.0) for g in gs]
    opt = la.Optimiser(); opt.set_rng_seed(seed)
    opt.optimise_partition_multiplex(parts, layer_weights=list(weights))
    return list(parts[0].membership)


def mod(G, lab):
    H = G.subgraph([v for v in G if G.degree(v) > 0])
    if H.number_of_edges() == 0: return float("nan")
    comms = {}
    for v in H: comms.setdefault(lab[IDX[v]], set()).add(v)
    return nx.community.modularity(H, list(comms.values()), weight="weight")


# ============================================================ TOPIC 11
Gl = {l: layer_graph(fl[fl.lop == l]) for l in LAYERS}
Gagg = layer_graph(fl)
info = {}
for l in LAYERS:
    G = Gl[l]; H = G.subgraph([v for v in G if G.degree(v) > 0])
    c = nx.community.louvain_communities(H, weight="weight", seed=0)
    info[l] = {"san_bay": H.number_of_nodes(), "tuyen": H.number_of_edges(), "chuyen": int(G.size(weight="weight")),
               "Q_rieng": round(nx.community.modularity(H, c, weight="weight"), 4), "so_cong_dong": len(c)}
res["layer_stats"] = info
cov = np.array([info[l]["san_bay"] / len(NODES) for l in LAYERS]); qs = np.array([max(info[l]["Q_rieng"], 0.01) for l in LAYERS])
w_learn = qs * cov; w_learn = w_learn / w_learn.sum() * len(LAYERS)
res["learned_weights"] = {l: round(float(w), 3) for l, w in zip(LAYERS, w_learn)}


def labels_of(method, seed=0, layers=None):
    layers = layers or Gl
    if method == "Gộp tất cả lớp":
        G = nx.Graph(); G.add_nodes_from(NODES)
        for l in LAYERS:
            for a, b, d in layers[l].edges(data=True):
                G.add_edge(a, b, weight=G[a][b]["weight"] + d["weight"] if G.has_edge(a, b) else d["weight"])
        g = to_ig(G); p = la.find_partition(g, la.RBConfigurationVertexPartition, weights="weight", seed=seed)
        return list(p.membership)
    if method == "Multiplex, trọng số lớp bằng nhau":
        return leiden_multi([layers[l] for l in LAYERS], [1.0] * len(LAYERS), seed)
    if method == "Multiplex, trọng số lớp học được (đề xuất)":
        return leiden_multi([layers[l] for l in LAYERS], w_learn, seed)
    if method.startswith("Chỉ lớp "):
        l = method.split(" ")[-1]
        g = to_ig(layers[l]); return list(la.find_partition(g, la.RBConfigurationVertexPartition, weights="weight", seed=seed).membership)


METHODS = ["Chỉ lớp VJ", "Chỉ lớp VN", "Gộp tất cả lớp", "Multiplex, trọng số lớp bằng nhau", "Multiplex, trọng số lớp học được (đề xuất)"]
active = [IDX[v] for v in Gagg if Gagg.degree(v) > 0]
cd = {}
rng = np.random.default_rng(0)
for m in METHODS:
    t = time.time(); lab = labels_of(m); sec = time.time() - t
    qlay = {l: round(mod(Gl[l], lab), 4) for l in LAYERS}
    labs = [labels_of(m, s) for s in range(1, 8)]
    stab = np.mean([NMI([lab[i] for i in active], [x[i] for i in active]) for x in labs])
    # chiu nhieu: lop VJ bi thay 30% canh bang canh ngau nhien
    noisy = dict(Gl); G = Gl["VJ"].copy(); E = list(G.edges(data=True)); k = int(0.3 * len(E))
    for i in rng.choice(len(E), k, replace=False):
        a, b, d = E[i]; G.remove_edge(a, b)
        x, y = rng.choice(NODES, 2, replace=False); G.add_edge(x, y, weight=d["weight"])
    noisy["VJ"] = G
    labn = labels_of(m, 0, noisy)
    cd[m] = {"Q_mang_gop": round(mod(Gagg, lab), 4), "Q_TB_cac_lop": round(float(np.nanmean(list(qlay.values()))), 4), "Q_tung_lop": qlay,
             "so_cong_dong": len(set(lab[i] for i in active)), "on_dinh": round(float(stab), 3),
             "NMI_khi_lop_VJ_nhieu_30": round(float(NMI([lab[i] for i in active], [labn[i] for i in active])), 3), "giay": round(sec, 3)}
    print(m, {k: v for k, v in cd[m].items() if k != "Q_tung_lop"})
res["community"] = cd

# ============================================================ TOPIC 14
TAU = 2.0
def feats(hist_days, pairs):
    """pairs: list (u, v, lop). Dac trung tinh CHI tu cac ngay trong hist_days."""
    H = fl[fl.ngay.isin(hist_days)]
    T = len(hist_days); dpos = {d: i for i, d in enumerate(hist_days)}
    pres = {}
    for (u, v, l, d), _ in H.groupby(["u", "v", "lop", "ngay"]).size().items():
        pres.setdefault((u, v, l), []).append(dpos[d])
    any_l = {}
    for (u, v, l), ds in pres.items(): any_l.setdefault((u, v), set()).update(ds)
    Gs = {l: layer_graph(H[H.lop == l]) for l in LAYERS}; Ga = layer_graph(H)
    def aa(G, u, v):
        return sum(1 / math.log(G.degree(z)) for z in nx.common_neighbors(G, u, v) if G.degree(z) > 1) if G.has_node(u) and G.has_node(v) else 0
    X = []
    for u, v, l in pairs:
        ds = pres.get((u, v, l), [])
        freq = len(ds) / T
        decay = sum(math.exp(-(T - 1 - s) / TAU) for s in ds) / sum(math.exp(-(T - 1 - s) / TAU) for s in range(T))
        other = sum(len(pres.get((u, v, k), [])) for k in LAYERS if k != l) / (T * (len(LAYERS) - 1))
        anyl = len(any_l.get((u, v), ())) / T
        G = Gs[l]
        X.append([freq, decay, other, anyl, aa(G, u, v), math.log1p(G.degree(u) * G.degree(v)), aa(Ga, u, v), math.log1p(Ga.degree(u) * Ga.degree(v))])
    return np.array(X, dtype=float)


FN = ["Tần suất cùng lớp", "Lịch sử suy giảm theo thời gian", "Lịch sử các lớp khác", "Tuyến có ở bất kỳ lớp", "AA cùng lớp", "PA cùng lớp", "AA mạng gộp", "PA mạng gộp"]


def sample(d, rng, ratio=5):
    D = fl[fl.ngay == d]
    pos = sorted(set(zip(D.u, D.v, D.lop)))
    # am: cap (u,v,l) khong co chuyen ngay d; uu tien lay tu cac cap tung xuat hien o bat ky lop/ngay (am "kho") + ngau nhien
    allp = set(zip(fl.u, fl.v, fl.lop)); ps = set(pos)
    hard = [p for p in itertools.product(sorted(set(zip(fl.u, fl.v))), LAYERS) if (p[0][0], p[0][1], p[1]) not in ps]
    hard = [(a, b, l) for (a, b), l in hard]
    neg = [hard[i] for i in rng.choice(len(hard), min(len(hard), ratio * len(pos)), replace=False)]
    return pos + neg, np.array([1] * len(pos) + [0] * len(neg))


def rec_at_k(y, s):
    k = int(y.sum()); o = np.argsort(-s); return float(y[o[:k]].sum() / k)


rows = []
rng = np.random.default_rng(0)
for t in range(4, len(DAYS)):
    P_tr, y_tr = sample(DAYS[t - 1], rng); X_tr = feats(DAYS[:t - 1], P_tr)
    P_te, y_te = sample(DAYS[t], rng); X_te = feats(DAYS[:t], P_te)
    sc = StandardScaler().fit(X_tr)
    lr = LogisticRegression(max_iter=3000).fit(sc.transform(X_tr), y_tr)
    lr_s = LogisticRegression(max_iter=3000).fit(sc.transform(X_tr)[:, [0, 4, 5]], y_tr)   # chi dac trung cung lop (khong da lop, khong suy giam)
    S = {"Tần suất cùng lớp": X_te[:, 0], "AA cùng lớp": X_te[:, 4], "PA cùng lớp": X_te[:, 5],
         "Mạng gộp (bỏ qua lớp)": X_te[:, 3] + 1e-3 * X_te[:, 7],
         "LR đặc trưng cùng lớp": lr_s.predict_proba(sc.transform(X_te)[:, [0, 4, 5]])[:, 1],
         "Đa lớp + suy giảm theo thời gian (đề xuất)": lr.predict_proba(sc.transform(X_te))[:, 1]}
    hist = set(zip(fl[fl.ngay.isin(DAYS[:t])].u, fl[fl.ngay.isin(DAYS[:t])].v, fl[fl.ngay.isin(DAYS[:t])].lop))
    new = np.array([p not in hist for p in P_te])
    for m, s in S.items():
        r = {"ngay": DAYS[t], "phuong_phap": m, "AUC": roc_auc_score(y_te, s), "AP": average_precision_score(y_te, s), "Recall@K": rec_at_k(y_te, s),
             "so_duong": int(y_te.sum()), "cap_moi": int((new & (y_te == 1)).sum())}
        if (new & (y_te == 1)).sum() >= 2 and (new & (y_te == 0)).sum() >= 2: r["AUC_cap_moi"] = roc_auc_score(y_te[new], s[new])
        rows.append(r)
    coef = dict(zip(FN, np.round(lr.coef_[0], 3)))
R = pd.DataFrame(rows)
summ = R.groupby("phuong_phap")[["AUC", "AP", "Recall@K", "AUC_cap_moi"]].mean().round(4)
print(summ.to_string())
res["link_prediction"] = {"summary": summ.to_dict(orient="index"), "coef_last": coef, "new_pairs": int(R[R.phuong_phap == "AA cùng lớp"].cap_moi.sum()),
                          "negatives": "5 am : 1 duong, lay tu cap (tuyen da tung co, hang) khong bay ngay t -> am KHO"}
json.dump(res, open(f"{OUT}/multilayer.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1, default=lambda x: None if x != x else x)

# ---------------- hinh
fig, ax = plt.subplots(1, 3, figsize=(15, 4))
ax[0].bar([NAME[l] for l in LAYERS], [res["learned_weights"][l] for l in LAYERS], color="#0b6e4f")
ax[0].set_title("Trọng số lớp học được (đề xuất)", fontsize=10); ax[0].tick_params(axis="x", rotation=30, labelsize=8)
ms = METHODS; x = np.arange(len(ms))
ax[1].bar(x - 0.2, [cd[m]["on_dinh"] for m in ms], 0.4, color="#2a78d6", label="Ổn định (NMI 7 seed)")
ax[1].bar(x + 0.2, [cd[m]["NMI_khi_lop_VJ_nhieu_30"] for m in ms], 0.4, color="#eb6834", label="NMI khi lớp VJ nhiễu 30%")
ax[1].set_xticks(x); ax[1].set_xticklabels([m.replace("Multiplex, ", "MPX ") for m in ms], rotation=25, ha="right", fontsize=7)
ax[1].set_ylim(0, 1.05); ax[1].legend(fontsize=7); ax[1].set_title("Topic 11 – Cộng đồng đa lớp", fontsize=10)
mm = list(summ.index); x = np.arange(len(mm))
for i, (c, col) in enumerate([("AUC", "#2a78d6"), ("AP", "#eb6834"), ("Recall@K", "#0b6e4f")]):
    ax[2].bar(x + (i - 1) * 0.27, summ[c], 0.27, color=col, label=c)
ax[2].set_xticks(x); ax[2].set_xticklabels(mm, rotation=25, ha="right", fontsize=7); ax[2].set_ylim(0, 1.05); ax[2].legend(fontsize=7)
ax[2].set_title("Topic 14 – Dự đoán (tuyến, hãng) ngày hôm sau", fontsize=10)
for a in ax: a.grid(axis="y", alpha=.3); a.spines[["top", "right"]].set_visible(False)
plt.tight_layout(); plt.savefig(f"{OUT}/fig_multilayer.png", dpi=160); plt.close()
print("done")
