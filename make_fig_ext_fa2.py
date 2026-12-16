"""Hinh kieu Gephi (ForceAtlas2, mau cong dong Louvain, kich thuoc ~ sqrt(degree)) cho mang mo rong 8.745 nut.
Chay: python make_fig_ext_fa2.py -> out_ext/fig_fa2_communities.png (+ toa do vao network_fa2.gexf de mo bang Gephi)"""
import json, numpy as np, pandas as pd, networkx as nx
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
from matplotlib.collections import LineCollection
from fa2_modified import ForceAtlas2
D = "out_ext"
m = pd.read_csv(f"{D}/airport_metrics.csv"); e = pd.read_csv(f"{D}/edges_weighted.csv")
G = nx.Graph()
for a, b, w in e[["src_id", "dst_id", "weight"]].itertuples(index=False):
    G.add_edge(a, b, weight=G[a][b]["weight"] + w if G.has_edge(a, b) else w)
fa = ForceAtlas2(outboundAttractionDistribution=True, linLogMode=False, adjustSizes=False, edgeWeightInfluence=0.5,
                 jitterTolerance=1.0, barnesHutOptimize=True, barnesHutTheta=1.2, scalingRatio=4.0, strongGravityMode=False,
                 gravity=1.0, verbose=False)
import os
if os.path.exists(f"{D}/network_fa2.gexf") and os.environ.get("FA2_RERUN") != "1":
    H = nx.read_gexf(f"{D}/network_fa2.gexf"); pos = {v: (H.nodes[v]["viz"]["position"]["x"], H.nodes[v]["viz"]["position"]["y"]) for v in H}
else:
    pos = fa.forceatlas2_networkx_layout(G, pos=None, iterations=1200)
P = np.array([pos[v] for v in G]); idx = {v: i for i, v in enumerate(G)}
cid = dict(zip(m.id, m.community)); lab = dict(zip(m.id, m.iata)); deg = dict(G.degree())
PAL = ["#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e87ba4", "#008300", "#6250d6", "#e34948", "#00a3b8", "#8c564b",
       "#9aa5b1", "#b5651d", "#4b0082", "#7cb342", "#c2185b", "#455a64"]
col = [PAL[cid.get(v, 99) % len(PAL)] if cid.get(v, 99) < len(PAL) else "#c8ced6" for v in G]
fig, ax = plt.subplots(figsize=(13, 11), facecolor="white")
segs = [(P[idx[a]], P[idx[b]]) for a, b in G.edges()]
ax.add_collection(LineCollection(segs, colors="#9aa5b1", linewidths=0.15, alpha=0.18, zorder=1))
s = np.array([2 + 0.9 * deg[v] ** 0.75 for v in G])
ax.scatter(P[:, 0], P[:, 1], s=s, c=col, linewidths=0, alpha=0.9, zorder=2)
for v in sorted(G, key=lambda x: -deg[x])[:25]:
    ax.text(*P[idx[v]], str(lab.get(v, v)), fontsize=8, fontweight="bold", ha="center", va="center", zorder=3)
r = json.load(open(f"{D}/results.json", encoding="utf-8"))
names = {0: "Mỹ – miền Đông", 1: "Châu Âu", 2: "Mỹ – Texas & miền Nam", 3: "Mỹ – Thượng Trung Tây", 4: "Mỹ – miền Tây",
         5: "Mỹ – Đông Bắc", 6: "Tây Bắc TBD", 7: "Mỹ – Florida", 8: "Úc – New Zealand", 9: "Châu Á – Trung Đông"}
for k, nm in names.items():
    ax.scatter([], [], s=40, c=PAL[k], label=f"{nm} ({r['communities'][k]['size']:,})".replace(",", "."))
ax.legend(loc="upper left", fontsize=8.5, frameon=False, ncol=2)
ax.set_title(f"Mạng mở rộng {G.number_of_nodes():,}".replace(",", ".") + f" sân bay – bố cục ForceAtlas2, màu = cộng đồng Louvain (Q = {r['modularity_louvain']:.3f})".replace(".", ","), fontsize=11)
ax.set_axis_off(); ax.autoscale(); plt.tight_layout(); plt.savefig(f"{D}/fig_fa2_communities.png", dpi=170); plt.close()
for v in G:
    G.nodes[v].update(label=str(lab.get(v, v)), community=int(cid.get(v, -1)), degree=int(deg[v]),
                      viz={"position": {"x": float(pos[v][0]), "y": float(pos[v][1]), "z": 0.0},
                           "color": dict(zip("rgb", [int(PAL[cid.get(v, 0) % len(PAL)][i:i + 2], 16) for i in (1, 3, 5)]), a=1.0),
                           "size": float(2 + deg[v] ** 0.6)})
nx.write_gexf(G, f"{D}/network_fa2.gexf")
print("ok")
