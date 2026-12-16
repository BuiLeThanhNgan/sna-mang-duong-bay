"""Dự đoán liên kết và gợi ý (trang "Gợi ý" của ứng dụng).

Dự đoán liên kết trên đồ thị vô hướng U (sân bay – tuyến bay thẳng): một cặp sân bay CHƯA có tuyến được chấm điểm
theo cấu trúc lân cận; điểm cao = khả năng mở tuyến mới cao.
  - CN  (Common Neighbors)        |N(u) ∩ N(v)|
  - JC  (Jaccard)                 |N(u) ∩ N(v)| / |N(u) ∪ N(v)|
  - AA  (Adamic–Adar)             Σ_{w ∈ N(u) ∩ N(v)} 1 / log k_w
  - RA  (Resource Allocation)     Σ_{w ∈ N(u) ∩ N(v)} 1 / k_w
  - PA  (Preferential Attachment) k_u · k_v
Đánh giá: ẩn ngẫu nhiên 10% số tuyến, chấm điểm tuyến bị ẩn (dương) và cùng số cặp không có tuyến (âm) trên đồ thị còn lại
-> AUC và Average Precision. Với mạng toàn cầu còn kiểm chứng theo thời gian: tuyến được dự đoán từ 3 ngày tháng 10 có xuất
hiện trong 10 mạng theo tháng hay không.

Gợi ý cho một sân bay:
  - Điểm đến mới nên mở: top-k cặp (u, v) chưa có tuyến theo phương pháp đã chọn (mặc định RA).
  - Sân bay tương tự: Jaccard giữa tập điểm đến của hai sân bay (lọc cộng tác: "sân bay có mạng tuyến giống nhau").
"""
from __future__ import annotations

import math
import random
import threading
from collections import defaultdict

import numpy as np
import networkx as nx

METHODS = {"RA": "Resource Allocation", "AA": "Adamic–Adar", "CN": "Common Neighbors", "JC": "Jaccard", "PA": "Preferential Attachment"}


def _scores(nb, deg, u, v, method):
    cn = nb[u] & nb[v]
    if method == "CN":
        return float(len(cn))
    if method == "JC":
        un = len(nb[u] | nb[v])
        return len(cn) / un if un else 0.0
    if method == "AA":
        return float(sum(1 / math.log(deg[w]) for w in cn if deg[w] > 1))
    if method == "RA":
        return float(sum(1 / deg[w] for w in cn if deg[w] > 0))
    if method == "PA":
        return float(deg[u] * deg[v])
    raise ValueError("Phương pháp không hợp lệ: " + method)


def _auc(pos, neg):
    """AUC = P(điểm dương > điểm âm), hoà tính 1/2 (thống kê Mann–Whitney)."""
    s = np.concatenate([pos, neg])
    # hạng trung bình cho các giá trị bằng nhau
    order = np.argsort(s, kind="mergesort"); ss = s[order]; ranks = np.empty(len(s))
    i = 0
    while i < len(ss):
        j = i
        while j + 1 < len(ss) and ss[j + 1] == ss[i]:
            j += 1
        ranks[order[i:j + 1]] = (i + j) / 2 + 1; i = j + 1
    n1, n0 = len(pos), len(neg)
    return float((ranks[:n1].sum() - n1 * (n1 + 1) / 2) / (n1 * n0))


def _ap(pos, neg):
    y = np.r_[np.ones(len(pos)), np.zeros(len(neg))]; s = np.r_[pos, neg]
    o = np.argsort(-s, kind="mergesort"); y = y[o]
    hits = np.cumsum(y); prec = hits / np.arange(1, len(y) + 1)
    return float((prec * y).sum() / y.sum())


class LinkPredictor:
    def __init__(self, net, registry=None):
        self.net = net
        self.U = net.U
        self.nb = {v: set(self.U[v]) for v in self.U}
        self.deg = {v: len(s) for v, s in self.nb.items()}
        self.registry = registry
        self._eval = None
        self._future = None
        self._lock = threading.Lock()

    # ------------------------------------------------------------------ một sân bay
    def candidates(self, u):
        c = set()
        for w in self.nb[u]:
            c |= self.nb[w]
        c.discard(u)
        return c - self.nb[u]

    def predict_for(self, u, method="RA", k=15):
        by = self.net.by_id
        cand = self.candidates(u)
        if method == "PA":                       # PA không cần láng giềng chung: xét mọi sân bay
            cand = set(self.U) - self.nb[u] - {u}
        sc = sorted(((_scores(self.nb, self.deg, u, v, method), v) for v in cand), key=lambda x: (-x[0], x[1]))[:k]
        fut = self.future_routes()
        out = []
        a = by.loc[u]
        for s, v in sc:
            b = by.loc[v]
            cn = sorted(self.nb[u] & self.nb[v], key=lambda w: -self.deg[w])
            out.append({"code": b.iata, "id": v, "city": b.city_short, "country": b.country, "score": round(s, 4),
                        "common": [by.at[w, "iata"] for w in cn[:5]], "n_common": len(cn),
                        "km": round(_hav(a.lat, a.lon, b.lat, b.lon)), "same_comm": int(a.community) == int(b.community),
                        "seen_later": (tuple(sorted((u, v))) in fut) if fut is not None else None})
        return out

    def similar(self, u, k=10):
        """Sân bay có tập điểm đến giống u nhất (Jaccard), kèm các điểm đến chung."""
        by = self.net.by_id
        seen = defaultdict(int)
        for w in self.nb[u]:
            for x in self.nb[w]:
                if x != u:
                    seen[x] += 1
        res = []
        for x, _ in sorted(seen.items(), key=lambda t: -t[1])[:400]:
            inter = self.nb[u] & self.nb[x]
            if not inter:
                continue
            j = len(inter) / len(self.nb[u] | self.nb[x])
            res.append((j, x, inter))
        res.sort(key=lambda t: -t[0])
        return [{"code": by.at[x, "iata"], "city": by.at[x, "city_short"], "country": by.at[x, "country"],
                 "jaccard": round(j, 3), "shared": len(inter), "degree": self.deg[x],
                 "only_x": [by.at[w, "iata"] for w in sorted(self.nb[x] - self.nb[u], key=lambda w: -self.deg[w])[:4]]}
                for j, x, inter in res[:k]]

    # ------------------------------------------------------------------ đánh giá
    def evaluate(self, frac=0.1, max_pos=3000, seed=42):
        with self._lock:
            if self._eval is not None:
                return self._eval
        n_hold = min(max_pos, max(1, int(self.U.number_of_edges() * frac)))
        reps = 1 if n_hold >= 300 else 30          # mạng nhỏ: lặp nhiều lần chia ngẫu nhiên rồi lấy trung bình
        acc = {m: {"auc": [], "ap": []} for m in METHODS}
        for r in range(reps):
            for m, v in self._one_split(frac, max_pos, seed + r).items():
                acc[m]["auc"].append(v[0]); acc[m]["ap"].append(v[1])
        out = {"held_out": n_hold, "negatives": n_hold, "frac": frac, "repeats": reps, "methods": {
            m: {"name": METHODS[m], "auc": round(float(np.mean(a["auc"])), 4), "auc_sd": round(float(np.std(a["auc"])), 4),
                "ap": round(float(np.mean(a["ap"])), 4)} for m, a in acc.items()}}
        out["temporal"] = self.temporal_check()
        with self._lock:
            self._eval = out
        return out

    def _one_split(self, frac, max_pos, seed):
        rng = random.Random(seed)
        edges = [tuple(e) for e in self.U.edges()]
        rng.shuffle(edges)
        hold = edges[:min(max_pos, max(1, int(len(edges) * frac)))]
        nb = {v: set(s) for v, s in self.nb.items()}
        for a, b in hold:
            nb[a].discard(b); nb[b].discard(a)
        deg = {v: len(s) for v, s in nb.items()}
        nodes = list(self.U); neg = set(); E = {tuple(sorted(e)) for e in edges}
        while len(neg) < len(hold):
            a, b = rng.choice(nodes), rng.choice(nodes)
            if a != b and tuple(sorted((a, b))) not in E:
                neg.add(tuple(sorted((a, b))))
        neg = list(neg); res = {}
        for m in METHODS:
            p = np.array([_scores(nb, deg, a, b, m) for a, b in hold]); n = np.array([_scores(nb, deg, a, b, m) for a, b in neg])
            res[m] = (_auc(p, n), _ap(p, n))
        return res

    # ------------------------------------------------------------------ kiểm chứng theo thời gian (mạng toàn cầu)
    def future_routes(self):
        """Tập tuyến (cặp ICAO) xuất hiện trong 10 mạng theo tháng – chỉ dùng cho mạng toàn cầu 3 ngày."""
        if self._future is not None or self.registry is None or self.net.info.get("key") != "world":
            return self._future
        import pandas as pd
        from .config import DATASETS_DIR
        fut = set(); self._n_months = 0
        for d in sorted(DATASETS_DIR.glob("s2026-*")):
            f = d / "edges_weighted.csv"
            if f.exists():
                e = pd.read_csv(f, usecols=["src_id", "dst_id"])
                fut |= {tuple(sorted(p)) for p in zip(e.src_id, e.dst_id)}; self._n_months += 1
        self._future = fut or None
        return self._future

    def temporal_check(self, top=200):
        fut = self.future_routes()
        if not fut:
            return None
        nodes = [v for v in self.U if self.deg[v] > 0]
        # điểm RA cho mọi cặp cách 2 bước, lấy top theo RA
        best = []
        for u in nodes:
            for v in self.candidates(u):
                if u < v:
                    best.append((_scores(self.nb, self.deg, u, v, "RA"), u, v))
        best.sort(key=lambda t: -t[0])
        top_pairs = best[:top]
        hit = sum(1 for _, u, v in top_pairs if (u, v) in fut)
        rnd = random.Random(1).sample(best, min(top, len(best)))
        base = sum(1 for _, u, v in rnd if (u, v) in fut)
        return {"top": top, "hit_top": hit, "hit_random_2hop": base, "n_months": getattr(self, "_n_months", 0)}


def _hav(la1, lo1, la2, lo2):
    p = math.pi / 180
    a = math.sin((la2 - la1) * p / 2) ** 2 + math.cos(la1 * p) * math.cos(la2 * p) * math.sin((lo2 - lo1) * p / 2) ** 2
    return 2 * 6371 * math.asin(math.sqrt(a))


_models: dict = {}


def predictor_for(net, registry=None) -> LinkPredictor:
    k = net.info.get("key")
    if k not in _models:
        _models[k] = LinkPredictor(net, registry)
    return _models[k]
