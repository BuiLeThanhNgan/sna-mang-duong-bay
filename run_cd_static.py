"""
TOPIC 1 - PHAT HIEN CONG DONG (mang tinh): chat luong va do on dinh tren mang co / khong co nhan.
  SOTA/baseline: Louvain, Leiden, Girvan-Newman (mang nho), Spectral Clustering, Label Propagation.
  De xuat    : Leiden DA DO PHAN GIAI chon gamma theo DO ON DINH (Stability-selected multi-resolution Leiden):
               quet gamma, moi gamma chay nhieu seed, chon gamma co NMI trung binh giua cac lan chay cao nhat
               (trong cac gamma cho Q >= 95% Q tot nhat) -> phan hoach vua chat luong vua on dinh, khong can biet so cong dong.
  Mang co nhan : Zachary Karate (2 nhom that), LFR benchmark (mu = 0,1 / 0,3 / 0,5).
  Mang khong nhan: noi dia VN, VN mo rong, toan cau.
  Chi so: Modularity Q, NMI, ARI (khi co nhan), on dinh (NMI giua 10 seed), thoi gian.
Chay: python run_cd_static.py -> out_cd/cd_static.json, fig_cd_*.png
"""
import json, os, time, itertools, warnings
import numpy as np, pandas as pd, networkx as nx, igraph as ig, leidenalg as la
from sklearn.metrics import normalized_mutual_info_score as NMI, adjusted_rand_score as ARI
from sklearn.cluster import SpectralClustering
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
warnings.filterwarnings("ignore")
OUT = "out_cd"; os.makedirs(OUT, exist_ok=True)


def to_ig(G):
    nodes = list(G); idx = {v: i for i, v in enumerate(nodes)}
    g = ig.Graph(n=len(nodes), edges=[(idx[u], idx[v]) for u, v in G.edges()])
    g.es["weight"] = [float(d.get("weight", 1.0)) for *_, d in G.edges(data=True)]
    return g, nodes


def lab_from(comms, nodes):
    m = {v: i for i, c in enumerate(comms) for v in c}
    return [m[v] for v in nodes]


def leiden(G, seed=0, gamma=1.0):
    g, nodes = to_ig(G)
    p = la.find_partition(g, la.RBConfigurationVertexPartition, weights="weight", resolution_parameter=gamma, seed=seed)
    return [{nodes[i] for i in c} for c in p]


def louvain(G, seed=0): return nx.community.louvain_communities(G, weight="weight", seed=seed)
def lpa(G, seed=0): return list(nx.community.asyn_lpa_communities(G, weight="weight", seed=seed))


def girvan_newman(G, seed=0):
    best, bq = None, -1
    for comms in itertools.islice(nx.community.girvan_newman(G), 0, 12):
        q = nx.community.modularity(G, comms, weight="weight")
        if q > bq: best, bq = [set(c) for c in comms], q
    return best


def spectral(G, seed=0, k=None):
    nodes = list(G)
    if k is None:                                              # chon k theo khoang cach tri rieng (eigengap) cua Laplacian chuan hoa
        L = nx.normalized_laplacian_matrix(G, weight="weight").toarray()
        ev = np.sort(np.linalg.eigvalsh(L))[:min(20, len(nodes) - 1)]
        k = int(np.argmax(np.diff(ev[1:])) + 2)
    A = nx.to_numpy_array(G, nodelist=nodes, weight="weight")
    lab = SpectralClustering(n_clusters=k, affinity="precomputed", random_state=seed, assign_labels="discretize").fit_predict(A + 1e-9)
    comms = {}
    for v, l in zip(nodes, lab): comms.setdefault(l, set()).add(v)
    return list(comms.values())


def stability_leiden(G, seed=0, gammas=(0.3, 0.5, 0.7, 0.85, 1.0, 1.2, 1.5, 2.0, 2.5, 3.0), runs=8):
    """DE XUAT: chon gamma theo on dinh. Tra ve phan hoach tot nhat (theo Q) cua gamma duoc chon."""
    nodes = list(G); table = []
    for gm in gammas:
        parts = [leiden(G, seed + r, gm) for r in range(runs)]
        labs = [lab_from(p, nodes) for p in parts]
        stab = np.mean([NMI(labs[a], labs[b]) for a, b in itertools.combinations(range(runs), 2)])
        qs = [nx.community.modularity(G, p, weight="weight") for p in parts]
        table.append((gm, stab, max(qs), parts[int(np.argmax(qs))]))
    qbest = max(t[2] for t in table)
    ok = [t for t in table if t[2] >= 0.95 * qbest]
    gm, stab, q, part = max(ok, key=lambda t: (round(t[1], 3), t[2]))
    stability_leiden.last = {"gamma": gm, "scan": [{"gamma": t[0], "on_dinh": round(t[1], 3), "Q": round(t[2], 4)} for t in table]}
    return part


METHODS = {"Louvain": louvain, "Leiden": leiden, "Label Propagation": lpa, "Spectral": spectral,
           "Girvan–Newman": girvan_newman, "Leiden đa độ phân giải (đề xuất)": stability_leiden}


def run_net(name, G, truth=None, gn=True):
    res = {"n": G.number_of_nodes(), "m": G.number_of_edges(), "methods": {}}
    nodes = list(G)
    for m, f in METHODS.items():
        if m == "Girvan–Newman" and not gn: continue
        t0 = time.time(); P = f(G, 0); sec = time.time() - t0
        lab = lab_from(P, nodes)
        stab = None
        if m != "Girvan–Newman":
            labs = [lab_from(f(G, s), nodes) for s in range(1, 6)]
            stab = round(float(np.mean([NMI(lab, l) for l in labs])), 3)
        r = {"Q": round(nx.community.modularity(G, P, weight="weight"), 4), "k": len(P), "on_dinh": stab, "giay": round(sec, 3)}
        if truth is not None:
            tl = [truth[v] for v in nodes]
            r["NMI"] = round(NMI(tl, lab), 3); r["ARI"] = round(ARI(tl, lab), 3)
        if m.startswith("Leiden đa"): r["gamma"] = stability_leiden.last["gamma"]; r["quet_gamma"] = stability_leiden.last["scan"]
        res["methods"][m] = r
        print(f"  {name:<18} {m:<32} Q={r['Q']:.3f} k={r['k']:<3} NMI={r.get('NMI','-')} ARI={r.get('ARI','-')} on_dinh={stab} {sec:.2f}s")
    return res


out = {}
K = nx.karate_club_graph()
for u, v in K.edges(): K[u][v]["weight"] = 1.0
out["Karate"] = run_net("Karate", K, {v: int(K.nodes[v]["club"] != "Mr. Hi") for v in K})
for mu in [0.1, 0.3, 0.5]:
    G = nx.LFR_benchmark_graph(500, 2.5, 1.5, mu, average_degree=10, max_degree=40, min_community=20, max_community=80, seed=7)
    G.remove_edges_from(nx.selfloop_edges(G))
    for u, v in G.edges(): G[u][v]["weight"] = 1.0
    truth = {}
    for i, c in enumerate({frozenset(G.nodes[v]["community"]) for v in G}):
        for v in c: truth[v] = i
    out[f"LFR μ={mu}"] = run_net(f"LFR mu={mu}", G, truth, gn=False)

ICAO = {"VVTS": "SGN", "VVNB": "HAN", "VVDN": "DAD", "VVCR": "CXR", "VVPQ": "PQC", "VVCI": "HPH", "VVVH": "VII", "VVPB": "HUI", "VVCT": "VCA",
        "VVDL": "DLI", "VVBM": "BMV", "VVPC": "UIH", "VVTX": "THD", "VVDH": "VDH", "VVPK": "PXU", "VVTH": "TBB", "VVCA": "VCL", "VVCS": "VCS",
        "VVCM": "CAH", "VVDB": "DIN", "VVRG": "VKG", "VVVD": "VDO"}
def from_edges(e):
    G = nx.Graph()
    for s, d, w in zip(e.src_id, e.dst_id, e.weight):
        if s == d: continue
        G.add_edge(s, d, weight=G[s][d]["weight"] + w if G.has_edge(s, d) else float(w))
    return G.subgraph(max(nx.connected_components(G), key=len)).copy()
out["Nội địa VN"] = run_net("Noi dia VN", from_edges(pd.read_csv("out_acv/edges_weighted.csv")))
out["VN mở rộng"] = run_net("VN mo rong", from_edges(pd.read_csv("out_acv_intl/edges_weighted.csv")))
out["Toàn cầu"] = run_net("Toan cau", from_edges(pd.read_csv("out/edges_weighted.csv")), gn=False)
json.dump(out, open(f"{OUT}/cd_static.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)

# hinh: NMI tren mang co nhan + Q/on dinh tren mang thuc
C = {"Louvain": "#2a78d6", "Leiden": "#eb6834", "Label Propagation": "#e0a800", "Spectral": "#7b2cbf", "Girvan–Newman": "#6c757d",
     "Leiden đa độ phân giải (đề xuất)": "#0b6e4f"}
fig, ax = plt.subplots(1, 3, figsize=(14, 3.9))
labn = ["Karate", "LFR μ=0.1", "LFR μ=0.3", "LFR μ=0.5"]; x = np.arange(len(labn)); w = 0.13
for i, m in enumerate(C):
    ax[0].bar(x + (i - 2.5) * w, [out[n]["methods"].get(m, {}).get("NMI", 0) for n in labn], w, color=C[m], label=m)
ax[0].set_xticks(x); ax[0].set_xticklabels(labn, fontsize=8); ax[0].set_title("NMI với nhãn thật", fontsize=10); ax[0].set_ylim(0, 1.05)
real = ["Nội địa VN", "VN mở rộng", "Toàn cầu"]; x = np.arange(3)
for i, m in enumerate(C):
    ax[1].bar(x + (i - 2.5) * w, [out[n]["methods"].get(m, {}).get("Q", 0) for n in real], w, color=C[m])
    ax[2].bar(x + (i - 2.5) * w, [out[n]["methods"].get(m, {}).get("on_dinh") or 0 for n in real], w, color=C[m])
for a, t in [(ax[1], "Modularity Q trên mạng thật"), (ax[2], "Độ ổn định (NMI giữa các seed)")]:
    a.set_xticks(x); a.set_xticklabels(real, fontsize=8); a.set_title(t, fontsize=10); a.set_ylim(0, 1.05)
for a in ax: a.grid(axis="y", alpha=.3); a.spines[["top", "right"]].set_visible(False)
ax[0].legend(fontsize=6.5, loc="lower left")
plt.tight_layout(); plt.savefig(f"{OUT}/fig_cd_static.png", dpi=160); plt.close()
print("done")
