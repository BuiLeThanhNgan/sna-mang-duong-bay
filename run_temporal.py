"""
THUC NGHIEM THEO THOI GIAN tren du lieu ACV (moi ngay = 1 anh chup mang):
  (A) Cong dong theo ngay: Louvain moi ngay, do on dinh qua cac seed, NMI giua cac ngay va voi mang tong hop.
  (B) Du doan lien ket theo thoi gian: dung cac ngay TRUOC de du doan tuyen co chuyen bay vao ngay SAU.
Chay:  python run_temporal.py   (can out_acv/flights_clean.csv, out_acv_intl/flights_clean.csv)
Ket qua: out_temporal/
"""
import json, os, itertools, math
import numpy as np, pandas as pd, networkx as nx
from sklearn.metrics import normalized_mutual_info_score as NMI, roc_auc_score
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt

OUT = "out_temporal"; os.makedirs(OUT, exist_ok=True)
ICAO2IATA = {"VVTS": "SGN", "VVNB": "HAN", "VVDN": "DAD", "VVCR": "CXR", "VVPQ": "PQC", "VVCI": "HPH", "VVVH": "VII", "VVPB": "HUI",
             "VVCT": "VCA", "VVDL": "DLI", "VVBM": "BMV", "VVPC": "UIH", "VVTX": "THD", "VVDH": "VDH", "VVPK": "PXU", "VVTH": "TBB",
             "VVCA": "VCL", "VVCS": "VCS", "VVCM": "CAH", "VVDB": "DIN", "VVRG": "VKG", "VVVD": "VDO"}
dom = pd.read_csv("out_acv/flights_clean.csv")
dom = pd.DataFrame({"a": dom.estDepartureAirport.map(ICAO2IATA), "b": dom.estArrivalAirport.map(ICAO2IATA), "ngay": dom.ngay})
ext = pd.read_csv("out_acv_intl/flights_clean.csv")[["di", "den", "ngay"]].rename(columns={"di": "a", "den": "b"})
DAYS = sorted(dom.ngay.unique())
THU = ["T2", "T3", "T4", "T5", "T6", "T7", "CN"]
dlab = lambda d: f"{THU[pd.Timestamp(d).weekday()]} {d[8:10]}/{d[5:7]}"


def graph(f):
    G = nx.Graph()
    for (a, b), w in f.assign(u=f[["a", "b"]].min(axis=1), v=f[["a", "b"]].max(axis=1)).groupby(["u", "v"]).size().items():
        G.add_edge(a, b, weight=int(w))
    return G


def louvain_labels(G, seed, nodes):
    c = nx.community.louvain_communities(G, weight="weight", seed=seed)
    m = {v: i for i, cc in enumerate(c) for v in cc}
    return [m.get(v, -1) for v in nodes], nx.community.modularity(G, c, weight="weight"), len(c)


res = {"days": DAYS}
# ============================================================ (A) cong dong theo ngay
for name, F in [("noi_dia", dom), ("mo_rong", ext)]:
    Gall = graph(F); nodes_all = sorted(Gall)
    ref = {}
    for s in range(20):
        ref[s] = louvain_labels(Gall, s, nodes_all)[0]
    stab_all = np.mean([NMI(ref[a], ref[b]) for a, b in itertools.combinations(range(20), 2)])
    rows, parts = [], {}
    for d in DAYS:
        G = graph(F[F.ngay == d]); nodes = sorted(G)
        labs = [louvain_labels(G, s, nodes) for s in range(20)]
        stab = np.mean([NMI(labs[a][0], labs[b][0]) for a, b in itertools.combinations(range(20), 2)])
        lab0, q0, n0 = labs[0]
        parts[d] = dict(zip(nodes, lab0))
        common = [v for v in nodes if v in Gall]
        nmi_ref = NMI([parts[d][v] for v in common], [ref[0][nodes_all.index(v)] for v in common])
        rows.append({"ngay": d, "thu": dlab(d), "san_bay": G.number_of_nodes(), "tuyen": G.number_of_edges(),
                     "Q": round(q0, 4), "so_cong_dong": n0, "Q_TB_20seed": round(float(np.mean([x[1] for x in labs])), 4),
                     "on_dinh_NMI_20seed": round(float(stab), 3), "NMI_voi_mang_tong_hop": round(float(nmi_ref), 3)})
    cons = []
    for d1, d2 in zip(DAYS, DAYS[1:]):
        common = sorted(set(parts[d1]) & set(parts[d2]))
        cons.append({"tu": d1, "den": d2, "NMI": round(float(NMI([parts[d1][v] for v in common], [parts[d2][v] for v in common])), 3)})
    res[f"community_{name}"] = {"aggregate_nodes": Gall.number_of_nodes(), "aggregate_stability_NMI": round(float(stab_all), 3),
                                "daily": rows, "consecutive_NMI": cons}
    pd.DataFrame(rows).to_csv(f"{OUT}/community_daily_{name}.csv", index=False, encoding="utf-8-sig")

fig, ax = plt.subplots(1, 2, figsize=(11, 3.8))
for i, (name, title) in enumerate([("noi_dia", "Mạng nội địa (19 sân bay)"), ("mo_rong", "Mạng VN mở rộng (nội địa + quốc tế)")]):
    r = pd.DataFrame(res[f"community_{name}"]["daily"]); c = pd.DataFrame(res[f"community_{name}"]["consecutive_NMI"])
    ax[i].plot(r.thu, r.Q, marker="o", color="#2a78d6", label="Modularity Q")
    ax[i].plot(r.thu, r.on_dinh_NMI_20seed, marker="s", color="#1b998b", label="Ổn định (NMI 20 seed)")
    ax[i].plot(r.thu, r.NMI_voi_mang_tong_hop, marker="^", color="#eb6834", label="NMI với mạng tổng hợp")
    ax[i].plot(c.den.map(dlab), c.NMI, marker="d", color="#c8102e", ls="--", label="NMI với ngày trước")
    ax[i].set_ylim(0, 1.05); ax[i].set_title(title, fontsize=10); ax[i].tick_params(axis="x", labelsize=7, rotation=45)
    ax[i].grid(alpha=.3); ax[i].spines[["top", "right"]].set_visible(False)
ax[1].legend(fontsize=7, loc="lower left")
plt.suptitle("Cấu trúc cộng đồng theo ngày (Louvain)", fontsize=11); plt.tight_layout()
plt.savefig(f"{OUT}/fig_community_daily.png", dpi=160); plt.close()

# ============================================================ (B) du doan lien ket theo thoi gian
def scores(Gtr, pairs, hist, n_hist):
    UG = nx.Graph(Gtr)
    out = {}
    out["Common Neighbors"] = [len(list(nx.common_neighbors(UG, u, v))) if u in UG and v in UG else 0 for u, v in pairs]
    ok = [(u, v) for u, v in pairs if u in UG and v in UG]
    jac = {(u, v): p for u, v, p in nx.jaccard_coefficient(UG, ok)}
    aa = {(u, v): p for u, v, p in nx.adamic_adar_index(UG, ok)}
    ra = {(u, v): p for u, v, p in nx.resource_allocation_index(UG, ok)}
    pa = {(u, v): p for u, v, p in nx.preferential_attachment(UG, ok)}
    for nm, d in [("Jaccard", jac), ("Adamic–Adar", aa), ("Resource Allocation", ra), ("Preferential Attachment", pa)]:
        out[nm] = [d.get((u, v), 0) for u, v in pairs]
    out["Tần suất lịch sử"] = [hist.get(tuple(sorted((u, v))), 0) / n_hist for u, v in pairs]   # baseline thoi gian
    return out


lp = []
rng = np.random.default_rng(0)
for name, F in [("noi_dia", dom), ("mo_rong", ext)]:
    for t in range(3, len(DAYS)):                           # can >= 3 ngay lich su
        train_days, d = DAYS[:t], DAYS[t]
        Ftr = F[F.ngay.isin(train_days)]; Gtr = graph(Ftr)
        hist = {}
        for dd in train_days:
            for e in graph(F[F.ngay == dd]).edges: hist[tuple(sorted(e))] = hist.get(tuple(sorted(e)), 0) + 1
        Gte = graph(F[F.ngay == d])
        nodes = sorted(set(Gtr) | set(Gte))
        pos = [tuple(sorted(e)) for e in Gte.edges]
        allp = [(u, v) for u, v in itertools.combinations(nodes, 2)]
        neg_all = [p for p in allp if p not in set(pos)]
        neg = [neg_all[i] for i in rng.choice(len(neg_all), min(len(neg_all), 5 * len(pos)), replace=False)]
        pairs = pos + neg; y = [1] * len(pos) + [0] * len(neg)
        sc = scores(Gtr, pairs, hist, len(train_days))
        row = {"mang": name, "ngay_du_doan": d, "so_ngay_lich_su": t, "tuyen_that": len(pos),
               "tuyen_moi_chua_tung_co": int(sum(1 for p in pos if p not in hist))}
        for k, v in sc.items(): row[k] = round(roc_auc_score(y, v), 4)
        # tuyen MOI (chua tung xuat hien): chi danh gia cau truc
        newp = [p for p in pos if p not in hist]
        if newp:
            negn = [p for p in neg if p not in hist]
            scn = scores(Gtr, newp + negn, hist, len(train_days))
            row["AUC_tuyen_moi_AA"] = round(roc_auc_score([1] * len(newp) + [0] * len(negn), scn["Adamic–Adar"]), 4)
            row["AUC_tuyen_moi_RA"] = round(roc_auc_score([1] * len(newp) + [0] * len(negn), scn["Resource Allocation"]), 4)
        lp.append(row)
LP = pd.DataFrame(lp); LP.to_csv(f"{OUT}/link_prediction_daily.csv", index=False, encoding="utf-8-sig")
metrics = ["Tần suất lịch sử", "Common Neighbors", "Jaccard", "Adamic–Adar", "Resource Allocation", "Preferential Attachment"]
res["link_prediction"] = {"setup": "Du doan tuyen co chuyen vao ngay t tu cac ngay 1..t-1; am = cap san bay khong co chuyen ngay t (lay mau 5:1); AUC",
                          "mean_auc": {n: {m: round(float(LP[LP.mang == n][m].mean()), 4) for m in metrics} for n in ["noi_dia", "mo_rong"]},
                          "new_routes_total": {n: int(LP[LP.mang == n].tuyen_moi_chua_tung_co.sum()) for n in ["noi_dia", "mo_rong"]},
                          "new_routes_auc_AA": {n: (round(float(LP[LP.mang == n].AUC_tuyen_moi_AA.dropna().mean()), 4)
                                                   if "AUC_tuyen_moi_AA" in LP and LP[LP.mang == n].AUC_tuyen_moi_AA.notna().any() else None)
                                                for n in ["noi_dia", "mo_rong"]},
                          "daily": lp}
fig, ax = plt.subplots(figsize=(8, 3.8))
x = np.arange(len(metrics)); w = 0.38
for i, (n, lab, c) in enumerate([("noi_dia", "Nội địa", "#2a78d6"), ("mo_rong", "VN mở rộng", "#eb6834")]):
    v = [res["link_prediction"]["mean_auc"][n][m] for m in metrics]
    ax.bar(x + (i - .5) * w, v, w, color=c, label=lab)
    for xi, vi in zip(x, v): ax.text(xi + (i - .5) * w, vi + .01, f"{vi:.2f}", ha="center", fontsize=7)
ax.set_xticks(x); ax.set_xticklabels(metrics, fontsize=8, rotation=15); ax.set_ylim(0, 1.08); ax.axhline(0.5, color="#999", ls=":")
ax.set_ylabel("AUC trung bình"); ax.set_title("Dự đoán tuyến có chuyến bay vào ngày hôm sau (dữ liệu ACV)")
ax.legend(fontsize=8); ax.spines[["top", "right"]].set_visible(False)
plt.tight_layout(); plt.savefig(f"{OUT}/fig_link_prediction_temporal.png", dpi=160); plt.close()

json.dump(res, open(f"{OUT}/results.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1, default=str)
print(json.dumps({k: v for k, v in res.items() if k != "link_prediction"}, ensure_ascii=False, indent=1, default=str)[:3000])
print(json.dumps({k: v for k, v in res["link_prediction"].items() if k != "daily"}, ensure_ascii=False, indent=1))

# ============================================================ (C) kiem dinh y nghia cua cong dong: so voi mo hinh rong
def null_test(G, n=50, seed=0):
    """So Q (khong trong so, chi cau truc) cua mang that voi mang ngau nhien GIU NGUYEN BAC (configuration model qua double edge swap).
    Q that > Q ngau nhien co y nghia -> cau truc cong dong khong phai do phan bo bac tao ra."""
    U = nx.Graph(G.edges())
    best = lambda H: max(nx.community.modularity(H, nx.community.louvain_communities(H, seed=s)) for s in range(5))
    q_real = best(U); qs = []
    rnd = np.random.default_rng(seed)
    for i in range(n):
        H = U.copy()
        nx.double_edge_swap(H, nswap=4 * H.number_of_edges(), max_tries=10 ** 6, seed=int(rnd.integers(1e9)))
        qs.append(best(H))
    qs = np.array(qs)
    return {"Q_thuc": round(q_real, 4), "Q_ngau_nhien_TB": round(float(qs.mean()), 4), "Q_ngau_nhien_SD": round(float(qs.std()), 4),
            "z": round(float((q_real - qs.mean()) / (qs.std() + 1e-12)), 2), "p_mot_phia": round(float((np.sum(qs >= q_real) + 1) / (n + 1)), 4)}
res["null_model"] = {"phuong_phap": "Q khong trong so; 50 mang ngau nhien giu nguyen bac (double edge swap); Louvain lay Q tot nhat trong 5 seed",
                     "noi_dia": null_test(graph(dom)), "mo_rong": null_test(graph(ext))}
json.dump(res, open(f"{OUT}/results.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1, default=str)
print(json.dumps(res["null_model"], ensure_ascii=False, indent=1))
