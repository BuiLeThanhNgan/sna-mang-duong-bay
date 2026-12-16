"""
SO SANH THUAT TOAN LOUVAIN TU CAI DAT (my_algorithms.louvain) VOI NETWORKX.

    python compare_louvain.py                      # dung out/edges_weighted.csv (mang toan cau)
    python compare_louvain.py --edges out_acv/edges_weighted.csv --name "Noi dia VN"

Louvain co tinh ngau nhien (thu tu duyet dinh) nen hai ban cai dat KHONG cho cung mot phan hoach
voi cung seed. So sanh dung la: chay nhieu seed, so modularity Q, so cong dong, do giong phan hoach (NMI).
Ket qua: ext_out/louvain_compare.csv, ext_out/louvain_compare.png
"""
import argparse, os, time, statistics as st
import pandas as pd, networkx as nx
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import my_algorithms as my


def load(path):
    e = pd.read_csv(path)
    adj = {}
    for r in e[["src_id", "dst_id", "weight"]].itertuples(index=False):
        adj.setdefault(r.src_id, {})
        adj[r.src_id][r.dst_id] = adj[r.src_id].get(r.dst_id, 0) + r.weight
        adj.setdefault(r.dst_id, {})
    U = my.undirected(adj)
    G = nx.Graph(); G.add_nodes_from(U)
    G.add_weighted_edges_from((a, b, w) for a in U for b, w in U[a].items())
    gcc = max(nx.connected_components(G), key=len)          # Louvain tren thanh phan lien thong lon nhat
    return {u: dict(U[u]) for u in gcc}, G.subgraph(gcc).copy()


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--edges", default="out/edges_weighted.csv")
    p.add_argument("--name", default="Toan cau")
    p.add_argument("--seeds", type=int, default=20)
    a = p.parse_args()
    U, G = load(a.edges)
    rows = []
    for seed in range(a.seeds):
        t = time.perf_counter(); C = my.louvain(U, seed=seed); t1 = time.perf_counter() - t
        t = time.perf_counter(); N = nx.community.louvain_communities(G, weight="weight", seed=seed); t2 = time.perf_counter() - t
        rows.append({"seed": seed, "Q_tu_viet": my.modularity(U, C), "Q_networkx": nx.community.modularity(G, N, weight="weight"),
                     "so_cd_tu_viet": len(C), "so_cd_networkx": len(N), "NMI": my.nmi(C, N),
                     "giay_tu_viet": t1, "giay_networkx": t2,
                     "sai_so_Q": abs(my.modularity(U, C) - nx.community.modularity(G, C, weight="weight"))})
    R = pd.DataFrame(rows)
    os.makedirs("ext_out", exist_ok=True)
    tag = "" if a.edges == "out/edges_weighted.csv" else "_" + "".join(ch for ch in a.name if ch.isalnum())
    R.to_csv(f"ext_out/louvain_compare{tag}.csv", index=False)
    s = lambda c: f"{R[c].mean():.4f} ± {R[c].std():.4f}"
    print(f"== {a.name}: {G.number_of_nodes()} dinh, {G.number_of_edges()} canh, {a.seeds} seed")
    print(f"  Q tu viet : {s('Q_tu_viet')}   (max {R.Q_tu_viet.max():.4f})")
    print(f"  Q NetworkX: {s('Q_networkx')}   (max {R.Q_networkx.max():.4f})")
    print(f"  so cong dong: tu viet {R.so_cd_tu_viet.min()}-{R.so_cd_tu_viet.max()}, NetworkX {R.so_cd_networkx.min()}-{R.so_cd_networkx.max()}")
    print(f"  NMI trung binh giua hai phan hoach: {R.NMI.mean():.3f}")
    print(f"  sai so khi tinh Q cua cung mot phan hoach (tu viet vs NetworkX): {R.sai_so_Q.max():.1e}")
    print(f"  thoi gian TB: tu viet {R.giay_tu_viet.mean():.3f}s, NetworkX {R.giay_networkx.mean():.3f}s")

    fig, ax = plt.subplots(1, 2, figsize=(11, 3.6))
    ax[0].plot(R.seed, R.Q_tu_viet, "o-", label="Tự cài đặt", color="#c2185b")
    ax[0].plot(R.seed, R.Q_networkx, "s--", label="NetworkX", color="#2a78d6")
    ax[0].set_xlabel("seed"); ax[0].set_ylabel("Modularity Q"); ax[0].legend(frameon=False)
    ax[0].set_title(f"Modularity theo seed – {a.name}")
    ax[1].hist(R.NMI, bins=10, color="#6250d6"); ax[1].set_xlabel("NMI giữa hai phân hoạch"); ax[1].set_ylabel("Số seed")
    ax[1].set_title("Độ giống phân hoạch (1 = trùng hoàn toàn)")
    for x in ax:
        x.spines["top"].set_visible(False); x.spines["right"].set_visible(False)
    plt.tight_layout(); plt.savefig(f"ext_out/louvain_compare{tag}.png", dpi=160); plt.close()


if __name__ == "__main__":
    main()
