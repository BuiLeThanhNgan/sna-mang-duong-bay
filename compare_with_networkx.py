"""
So sanh thuat toan TU CAI DAT (my_algorithms.py) voi thu vien NetworkX tren du lieu that.
Chay:  python compare_with_networkx.py   (doc out/nodes.csv, out/edges_weighted.csv)
Ket qua: ext_out/compare_algorithms.csv va in bang ra man hinh.
"""
import os, time, json
import pandas as pd, networkx as nx
from scipy.stats import spearmanr
import my_algorithms as my

os.makedirs("ext_out", exist_ok=True)
e = pd.read_csv("out/edges_weighted.csv")

# Do thi co huong (trong so = so chuyen) va vo huong, giu thanh phan lien thong lon nhat
adj_d = {}
for s, d, w in e[["src_id", "dst_id", "weight"]].itertuples(index=False):
    adj_d.setdefault(s, {})[d] = int(w)
    adj_d.setdefault(d, {})
adj_u_all = my.undirected(adj_d)
gcc = my.connected_components(adj_u_all)[0]
adj_u = {v: {u: w for u, w in adj_u_all[v].items() if u in gcc} for v in gcc}

G = nx.DiGraph()
G.add_weighted_edges_from(e[["src_id", "dst_id", "weight"]].itertuples(index=False))
U = nx.Graph(); U.add_nodes_from(adj_u)
U.add_edges_from((a, b) for a in adj_u for b in adj_u[a])

rows = []
def compare(name, mine_fn, nx_fn, scalar=False):
    t = time.perf_counter(); mine = mine_fn(); t1 = time.perf_counter() - t
    t = time.perf_counter(); ref = nx_fn(); t2 = time.perf_counter() - t
    if scalar:
        err = abs(mine - ref); rho = None; top = None
        print(f"{name:28s} tu viet={mine:.6f}  networkx={ref:.6f}  |sai so|={err:.2e}")
    else:
        keys = list(ref)
        a = [mine[k] for k in keys]; b = [ref[k] for k in keys]
        err = max(abs(x - y) for x, y in zip(a, b)); rho = spearmanr(a, b)[0]
        top = sorted(keys, key=mine.get, reverse=True)[:10] == sorted(keys, key=ref.get, reverse=True)[:10]
        print(f"{name:28s} sai so lon nhat={err:.2e}  Spearman={rho:.6f}  top10 trung={top}  "
              f"thoi gian {t1:6.2f}s vs {t2:6.2f}s")
    rows.append({"do_do": name, "sai_so_lon_nhat": err, "spearman": rho, "top10_trung": top,
                 "giay_tu_viet": round(t1, 3), "giay_networkx": round(t2, 3)})

print(f"Do thi: {len(adj_d)} nut co huong, GCC vo huong {len(adj_u)} nut\n")
compare("Density (GCC)", lambda: my.density(adj_u), lambda: nx.density(U), scalar=True)
ps = {}
compare("Average path length", lambda: ps.setdefault("p", my.path_statistics(adj_u))["avg_path_length"],
        lambda: nx.average_shortest_path_length(U), scalar=True)
compare("Diameter", lambda: ps["p"]["diameter"], lambda: nx.diameter(U), scalar=True)
compare("Degree centrality", lambda: my.degree_centrality(adj_u), lambda: nx.degree_centrality(U))
compare("Closeness", lambda: my.closeness(adj_u), lambda: nx.closeness_centrality(U))
compare("Betweenness (Brandes)", lambda: my.brandes_betweenness(adj_u), lambda: nx.betweenness_centrality(U))
compare("Eigenvector", lambda: my.eigenvector(adj_u), lambda: nx.eigenvector_centrality(U, max_iter=1000))
compare("PageRank (co trong so)", lambda: my.pagerank(adj_d), lambda: nx.pagerank(G, weight="weight"))
hm = {}
compare("HITS hub", lambda: hm.setdefault("h", my.hits(adj_d))[0], lambda: nx.hits(G, max_iter=1000)[0])
compare("HITS authority", lambda: hm["h"][1], lambda: nx.hits(G, max_iter=1000)[1])
cl = {}
compare("Clustering cuc bo", lambda: cl.setdefault("c", my.clustering(adj_u))[0], lambda: nx.clustering(U))
compare("Average clustering", lambda: cl["c"][1], lambda: nx.average_clustering(U), scalar=True)
comms = nx.community.louvain_communities(nx.Graph([(a, b, {"weight": w}) for a in adj_u for b, w in adj_u[a].items()]), weight="weight", seed=42)
WU = nx.Graph(); WU.add_weighted_edges_from((a, b, w) for a in adj_u for b, w in adj_u[a].items())
compare("Modularity (phan hoach Louvain)", lambda: my.modularity(adj_u, comms), lambda: nx.community.modularity(WU, comms, weight="weight"), scalar=True)
compare("Transitivity", lambda: cl["c"][2], lambda: nx.transitivity(U), scalar=True)

df = pd.DataFrame(rows)
df.to_csv("ext_out/compare_algorithms.csv", index=False)
json.dump(ps["p"]["hist"], open("ext_out/path_hist_my.json", "w"))
print("\nDa luu ext_out/compare_algorithms.csv")
