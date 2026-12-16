"""
TOI UU ANH HUONG VA CHAN LAN TRUYEN TREN MANG DUONG BAY - cac thuat toan xap xi.

Mo hinh lan truyen: Independent Cascade (IC) tren do thi CO HUONG.
  Xac suat lan truyen qua canh u->v trong 1 "dot": p_uv = 1 - exp(-beta * w_uv)
  w_uv = so chuyen bay TRUNG BINH MOI NGAY tu u den v (tuyen cang nhieu chuyen, cang de lan).
  Dien giai: moi chuyen bay la mot co hoi doc lap mang mam benh / su co; beta = xac suat lan theo 1 chuyen.

Thuat toan:
  - mc_spread       : uoc luong sigma(S) bang Monte Carlo
  - greedy_celf     : tham lam + CELF (lazy evaluation), bao dam (1 - 1/e) vi sigma(.) don dieu, submodular (Kempe et al. 2003)
  - ris_greedy      : Reverse Influence Sampling (Borgs et al. 2014; Tang et al. 2014) - (1 - 1/e - eps) voi so tap RR du lon,
                      nhanh hon nhieu tren mang lon
  - heuristics      : degree, weighted degree, betweenness, PageRank, ngau nhien, cau noi cong dong
  - block_greedy    : chon k nut chan (khong nhiem, khong lay) de giam lan truyen tu nguon cho truoc
"""
import math, time, random
from collections import defaultdict
import numpy as np, pandas as pd, networkx as nx


class ICGraph:
    def __init__(self, edges: pd.DataFrame, days: float, beta: float, label=None):
        """edges: src_id, dst_id, weight (tong so chuyen trong `days` ngay). label: dict id -> nhan hien thi"""
        self.nodes = sorted(set(edges.src_id) | set(edges.dst_id))
        self.idx = {v: i for i, v in enumerate(self.nodes)}
        self.n = len(self.nodes)
        self.label = label or {v: v for v in self.nodes}
        self.beta = beta
        out = defaultdict(list); inn = defaultdict(list)
        for s, d, w in zip(edges.src_id, edges.dst_id, edges.weight):
            if s == d: continue
            p = 1.0 - math.exp(-beta * w / days)
            out[self.idx[s]].append((self.idx[d], p)); inn[self.idx[d]].append((self.idx[s], p))
        self.out_nb = [np.array([x for x, _ in out[i]], dtype=np.int32) for i in range(self.n)]
        self.out_p = [np.array([p for _, p in out[i]]) for i in range(self.n)]
        self.in_nb = [np.array([x for x, _ in inn[i]], dtype=np.int32) for i in range(self.n)]
        self.in_p = [np.array([p for _, p in inn[i]]) for i in range(self.n)]
        G = nx.Graph()
        for s, d, w in zip(edges.src_id, edges.dst_id, edges.weight):
            if s != d:
                G.add_edge(s, d, weight=G[s][d]["weight"] + w if G.has_edge(s, d) else w)
        self.G = G

    # ------------------------------------------------------------- mo phong
    def simulate(self, seeds, rng, blocked=None):
        act = np.zeros(self.n, dtype=bool)
        if blocked is not None: act[blocked] = True          # nut bi chan: coi nhu "da danh dau", khong nhiem, khong lay
        seeds = [s for s in seeds if blocked is None or not blocked[s]]
        frontier = list(seeds); act[seeds] = True
        reached = list(seeds)
        while frontier:
            nxt = []
            for u in frontier:
                nb = self.out_nb[u]
                if nb.size == 0: continue
                hit = nb[(rng.random(nb.size) < self.out_p[u]) & ~act[nb]]
                if hit.size:
                    act[hit] = True; nxt.extend(hit.tolist()); reached.extend(hit.tolist())
            frontier = nxt
        return reached

    def mc_spread(self, seeds, R=300, seed=0, blocked=None, count_mask=None):
        rng = np.random.default_rng(seed); tot = 0.0
        for _ in range(R):
            r = self.simulate(seeds, rng, blocked)
            tot += len(r) if count_mask is None else int(count_mask[r].sum())
        return tot / R

    # ------------------------------------------------------------- tham lam + CELF
    def greedy_celf(self, k, R=300, seed=0, candidates=None):
        cand = list(range(self.n)) if candidates is None else [self.idx[c] for c in candidates]
        t0 = time.time(); evals = 0
        heap = []
        for v in cand:
            heap.append([self.mc_spread([v], R, seed), v, 0]); evals += 1
        heap.sort(key=lambda x: -x[0])
        S, cur, gains = [], 0.0, []
        for it in range(1, k + 1):
            while True:
                g, v, last = heap[0]
                if last == it:                                  # da cap nhat trong vong nay -> chon
                    break
                heap[0][0] = self.mc_spread(S + [v], R, seed) - cur; heap[0][2] = it; evals += 1
                heap.sort(key=lambda x: -x[0])
            g, v, _ = heap.pop(0)
            S.append(v); cur += g; gains.append(cur)
        return [self.nodes[v] for v in S], gains, {"seconds": round(time.time() - t0, 2), "evaluations": evals}

    # ------------------------------------------------------------- RIS
    def rr_set(self, rng):
        root = int(rng.integers(self.n))
        seen = {root}; frontier = [root]
        while frontier:
            nxt = []
            for u in frontier:
                nb = self.in_nb[u]
                if nb.size == 0: continue
                for v in nb[rng.random(nb.size) < self.in_p[u]]:
                    v = int(v)
                    if v not in seen:
                        seen.add(v); nxt.append(v)
            frontier = nxt
        return seen

    def ris_greedy(self, k, theta=20000, seed=0):
        t0 = time.time(); rng = np.random.default_rng(seed)
        rr = [self.rr_set(rng) for _ in range(theta)]
        cover = defaultdict(set)
        for i, s in enumerate(rr):
            for v in s: cover[v].add(i)
        covered = set(); S = []; est = []
        for _ in range(k):
            v = max(cover, key=lambda x: len(cover[x] - covered))
            S.append(v); covered |= cover[v]; est.append(self.n * len(covered) / theta)
        return [self.nodes[v] for v in S], est, {"seconds": round(time.time() - t0, 2), "rr_sets": theta,
                                                 "avg_rr_size": round(float(np.mean([len(s) for s in rr])), 2)}

    # ------------------------------------------------------------- heuristic
    def heuristic_sets(self, k, communities=None, seed=0):
        G = self.G
        deg = dict(G.degree()); wdeg = dict(G.degree(weight="weight"))
        bc = nx.betweenness_centrality(G, k=min(500, G.number_of_nodes()), seed=seed)
        pr = nx.pagerank(G, weight="weight")
        top = lambda d: [v for v, _ in sorted(d.items(), key=lambda x: (-x[1], x[0]))[:k]]
        out = {"Degree": top(deg), "Bậc có trọng số": top(wdeg), "Betweenness": top(bc), "PageRank": top(pr)}
        if communities:                                         # cau noi cong dong: nut co nhieu lang gieng o cong dong khac
            cid = {v: i for i, c in enumerate(communities) for v in c}
            part = {v: sum(1 for u in G[v] if cid.get(u) != cid.get(v)) for v in G}
            out["Cầu nối cộng đồng"] = top(part)
        rnd = random.Random(seed); out["Ngẫu nhiên"] = rnd.sample(sorted(G.nodes), k)
        return out

    # ------------------------------------------------------------- chan lan truyen
    def block_greedy(self, k, seed_sampler, candidates, R=300, seed=0, count_mask=None):
        """Chon k nut trong `candidates` de chan, toi thieu ky vong so nut bi nhiem (dem theo count_mask).
        seed_sampler(rng) -> danh sach nut nguon (nguon dich ngau nhien moi lan mo phong).
        Ham giam lan truyen KHONG bao dam submodular -> tham lam o day la heuristic (khong co bao dam (1-1/e))."""
        t0 = time.time(); evals = 0
        cand = [self.idx[c] for c in candidates]
        def spread(block_idx):
            rng = np.random.default_rng(seed); b = np.zeros(self.n, dtype=bool); b[block_idx] = True; tot = 0.0
            for _ in range(R):
                r = self.simulate(seed_sampler(rng), rng, b)
                tot += len(r) if count_mask is None else int(count_mask[r].sum())
            return tot / R
        base = spread([]); evals += 1
        B, cur, curve = [], base, [base]
        heap = [[base - spread([v]), v, 0] for v in cand]; evals += len(cand)
        heap.sort(key=lambda x: -x[0])
        for it in range(1, k + 1):
            while True:
                g, v, last = heap[0]
                if last == it: break
                heap[0][0] = cur - spread(B + [v]); heap[0][2] = it; evals += 1
                heap.sort(key=lambda x: -x[0])
            g, v, _ = heap.pop(0); B.append(v); cur -= g; curve.append(cur)
        return [self.nodes[v] for v in B], curve, {"seconds": round(time.time() - t0, 2), "evaluations": evals}

    def block_eval(self, blocked_ids, seed_sampler, R=300, seed=0, count_mask=None):
        rng = np.random.default_rng(seed); b = np.zeros(self.n, dtype=bool)
        for v in blocked_ids:
            if v in self.idx: b[self.idx[v]] = True
        tot = 0.0
        for _ in range(R):
            r = self.simulate(seed_sampler(rng), rng, b)
            tot += len(r) if count_mask is None else int(count_mask[r].sum())
        return tot / R


# ===================================================================== mo hinh Linear Threshold (LT)
class LTGraph(ICGraph):
    """Linear Threshold: b_uv = w_uv / tong trong so vao v; nguong theta_v ~ U(0,1). v kich hoat khi tong b tu lang gieng da kich hoat >= theta_v."""
    def __init__(self, edges, days, label=None):
        super().__init__(edges, days, beta=1.0, label=label)
        inn = defaultdict(list)
        for s, d, w in zip(edges.src_id, edges.dst_id, edges.weight):
            if s != d: inn[self.idx[d]].append((self.idx[s], float(w)))
        self.in_b = {}
        for v, lst in inn.items():
            tot = sum(w for _, w in lst)
            for u, w in lst: self.in_b[(u, v)] = w / tot

    def simulate(self, seeds, rng, blocked=None):
        th = rng.random(self.n); acc = np.zeros(self.n)
        act = np.zeros(self.n, dtype=bool)
        if blocked is not None: act[blocked] = True
        seeds = [s for s in seeds if blocked is None or not blocked[s]]
        act[seeds] = True; frontier = list(seeds); reached = list(seeds)
        while frontier:
            nxt = []
            for u in frontier:
                for v in self.out_nb[u]:
                    v = int(v)
                    if act[v]: continue
                    acc[v] += self.in_b[(u, v)]
                    if acc[v] >= th[v]:
                        act[v] = True; nxt.append(v); reached.append(v)
            frontier = nxt
        return reached

    def rr_set(self, rng):
        """RR set cho LT (live-edge): moi nut chon toi da 1 canh vao, voi xac suat b_uv -> duong di nguoc ngau nhien."""
        v = int(rng.integers(self.n)); seen = {v}
        while True:
            nb = self.in_nb[v]
            if nb.size == 0: break
            bs = np.array([self.in_b[(int(u), v)] for u in nb]); r = rng.random()
            cs = np.cumsum(bs)
            if r >= cs[-1]: break
            u = int(nb[np.searchsorted(cs, r, side="right")])
            if u in seen: break
            seen.add(u); v = u
        return seen


def community_candidates(G, m_per_comm=5, min_size=3, seed=42):
    """PHUONG PHAP DE XUAT - loc ung vien theo cong dong cho CELF (CC-CELF).
    Y tuong: nguon toi uu thuong nam o cac cong dong KHAC NHAU (tranh trung lap vung anh huong).
    Lay m nut co bac trong so cao nhat trong MOI cong dong Louvain (cong dong >= min_size nut)
    -> so ung vien ~ m * so cong dong, nho hon nhieu so voi n -> CELF chay nhanh hon."""
    lv = nx.community.louvain_communities(G, weight="weight", seed=seed)
    wdeg = dict(G.degree(weight="weight")); cand = []
    for c in lv:
        if len(c) < min_size: continue
        cand += sorted(c, key=lambda v: -wdeg[v])[:m_per_comm]
    return cand, lv
