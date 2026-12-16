"""Thu vien dung chung cho truc chinh (trich tu run_im_v3.py va run_im_seir.py): RRIndex, CC-CELF+, SEIR, lazy greedy."""
import time, math, random
from collections import defaultdict
import numpy as np, pandas as pd, networkx as nx, scipy.sparse as sp
from sna_influence import ICGraph, community_candidates
R_SEL = 200
K = 10
POP, B, SIG, GAM, SEATS = 200_000, 0.5, 1 / 3, 1 / 5, 150
T_DAYS, THR, I0 = 30, 20, 20
# ----------------------------------------------------------------- xay dung do thi
def social_edges(path):
    d = pd.read_csv(path); d.columns = ["a", "b"]; d = d[d.a != d.b]
    e = pd.concat([d.rename(columns={"a": "src_id", "b": "dst_id"}), d.rename(columns={"a": "dst_id", "b": "src_id"})])
    e = e.drop_duplicates(); e["weight"] = 1.0
    return e


def wc_ic(e):
    g = ICGraph(e, 1, 1.0)
    indeg = np.array([nb.size for nb in g.in_nb], dtype=float)
    g.out_p = [1.0 / indeg[nb] if nb.size else np.array([]) for nb in g.out_nb]
    g.in_p = [np.full(nb.size, 1.0 / indeg[i]) for i, nb in enumerate(g.in_nb)]
    return g


def uniform_ic(e, p):
    g = ICGraph(e, 1, 1.0)
    g.out_p = [np.full(nb.size, p) for nb in g.out_nb]; g.in_p = [np.full(nb.size, p) for nb in g.in_nb]
    return g


# ----------------------------------------------------------------- RR va ham phu
class RRIndex:
    def __init__(self, g, theta, seed):
        rng = np.random.default_rng(seed); self.n = g.n; self.theta = theta
        self.sets = [np.fromiter(g.rr_set(rng), dtype=np.int32) for _ in range(theta)]
        inv = defaultdict(list)
        for i, s in enumerate(self.sets):
            for v in s: inv[int(v)].append(i)
        self.inv = {v: np.array(l, dtype=np.int32) for v, l in inv.items()}

    def f(self, S):
        cov = np.zeros(self.theta, dtype=bool)
        for v in S:
            if v in self.inv: cov[self.inv[v]] = True
        return self.n * cov.sum() / self.theta, cov

    def upper_bound(self, S, k):
        fs, cov = self.f(S)
        gains = sorted((int((~cov[ids]).sum()) for v, ids in self.inv.items() if v not in set(S)), reverse=True)[:k]
        return fs, fs + self.n * sum(gains) / self.theta

    def greedy(self, k, restrict=None):
        cov = np.zeros(self.theta, dtype=bool); S = []
        pool = list(self.inv) if restrict is None else [v for v in restrict if v in self.inv]
        for _ in range(k):
            best = max(pool, key=lambda v: (~cov[self.inv[v]]).sum() if v not in S else -1)
            S.append(best); cov[self.inv[best]] = True
        return S


def cc_plus(g, k, m=5, theta0=2000, R=R_SEL, seed=0, min_size=5):
    """DE XUAT CC-CELF+: ung vien = cong dong (m nut/cong dong) + 3k nut dau cua tham lam tren tap RR thi diem."""
    t = time.time()
    cand_c, lv = community_candidates(g.G, m_per_comm=m, min_size=min_size, seed=42)
    pilot = RRIndex(g, theta0, seed=1000 + seed).greedy(3 * k)
    cand = list(dict.fromkeys([g.idx[c] for c in cand_c] + pilot))
    S, _, info = g.greedy_celf(k, R, seed=seed, candidates=[g.nodes[c] for c in cand])
    return S, time.time() - t, info["evaluations"], len(cand)


def single_discount(g, k):
    deg = {v: d for v, d in g.G.degree()}; S = []; adj = g.G
    dd = dict(deg)
    for _ in range(k):
        v = max((x for x in dd if x not in S), key=lambda x: dd[x]); S.append(v)
        for u in adj[v]:
            if u not in S: dd[u] -= 1
    return S



class SEIR:
    def __init__(self, edges, days):
        self.nodes = sorted(set(edges.src_id) | set(edges.dst_id)); self.idx = {v: i for i, v in enumerate(self.nodes)}
        self.n = len(self.nodes)
        e = edges[edges.src_id != edges.dst_id]
        self.src = np.array([self.idx[x] for x in e.src_id]); self.dst = np.array([self.idx[x] for x in e.dst_id])
        self.trav = np.maximum(1, np.round(e.weight.values / days * SEATS)).astype(np.int64)
        self.M = sp.csr_matrix((np.ones(len(self.dst)), (np.arange(len(self.dst)), self.dst)), shape=(len(self.dst), self.n))

    def run(self, seeds, R, seed):
        rng = np.random.default_rng(seed); n = self.n
        S = np.full((R, n), POP, dtype=np.int64); E = np.zeros_like(S); I = np.zeros_like(S); cum = np.zeros_like(S)
        if len(seeds):
            I[:, seeds] = I0; S[:, seeds] -= I0; cum[:, seeds] = I0
        for _ in range(T_DAYS):
            frac = I[:, self.src] / POP
            exp_ = rng.binomial(np.broadcast_to(self.trav, frac.shape), np.clip(frac, 0, 1))
            imp = np.asarray((self.M.T @ exp_.T).T).astype(np.int64)
            newE = rng.binomial(S, 1 - np.exp(-B * I / POP)); newI = rng.binomial(E, SIG); rec = rng.binomial(I, GAM)
            S -= newE; E += newE - newI; I += newI - rec + imp; cum += newI + imp
        return (cum >= THR).sum(1).mean()


def lazy_greedy(model, k, cand, R, seed):
    t = time.time(); ev = 0; base = 0.0
    heap = []
    for v in cand:
        heap.append([model.run([v], R, seed), v, 0]); ev += 1
    heap.sort(key=lambda x: -x[0]); S = []; cur = 0.0
    for it in range(1, k + 1):
        while True:
            g, v, last = heap[0]
            if last == it: break
            heap[0][0] = model.run(S + [v], R, seed) - cur; heap[0][2] = it; ev += 1
            heap.sort(key=lambda x: -x[0])
        g, v, _ = heap.pop(0); S.append(v); cur += g
    return S, time.time() - t, ev


