"""Mô phỏng dịch bệnh SEIR meta-quần thể trên mạng đường bay (trang "Dịch bệnh" của ứng dụng).

Cùng mô hình với run_im_seir.py (Mục 12.1.10 của báo cáo):
  - mỗi sân bay là một quần thể POP người, trạng thái S – E – I – R, cập nhật theo ngày bằng phân phối nhị thức;
  - mỗi ngày trên tuyến u -> v có (số chuyến/ngày × 150) hành khách, số người nhiễm đi theo ~ Binomial(T_uv, I_u / N);
  - sân bay "có ổ dịch" khi số ca tích luỹ ≥ THR.
Mô phỏng R lần song song (vector hoá numpy, ma trận R × n).
"""
from __future__ import annotations

import json
import threading
import time

import numpy as np
import pandas as pd

from .config import DATA_DIR

POP, SEATS, THR, I0 = 200_000, 150, 20, 20
PRESET_FILE = DATA_DIR / "epidemic_presets.json"
METHOD_NOTE = {
    "CC-CELF+ (đề xuất)": "Ứng viên theo cộng đồng + lấy mẫu RR thí điểm, chọn bằng mô phỏng SEIR",
    "CELF (SEIR)": "Tham lam đầy đủ bằng mô phỏng SEIR – chậm nhất",
    "RIS trên IC thay thế": "RIS trên mô hình IC đã hiệu chỉnh (SEIR không có tập RR)",
    "PageRank": "5 sân bay PageRank cao nhất",
    "Degree (lưu lượng)": "5 sân bay đông chuyến nhất",
}


class Epidemic:
    def __init__(self, net):
        self.net = net
        e = net.edges[net.edges.src_id != net.edges.dst_id]
        self.nodes = sorted(set(e.src_id) | set(e.dst_id))
        self.idx = {v: i for i, v in enumerate(self.nodes)}
        self.n = len(self.nodes)
        days = max(1, int(net.info.get("days") or 1))
        self.src = e.src_id.map(self.idx).to_numpy()
        dst = e.dst_id.map(self.idx).to_numpy()
        # mạng mở rộng: cột seat_flights = số chuyến quy đổi 150 ghế (chuyến hàng không chung ~6 khách)
        w = e["seat_flights"] if "seat_flights" in e else e.weight
        self.trav = np.maximum(1, np.round(w.to_numpy() / days * SEATS)).astype(np.int64)
        self.R = 100 if self.n < 3000 else 25          # mạng lớn: ít lần lặp hơn để trang phản hồi nhanh
        self.dst = dst
        self._cache: dict = {}
        self._lock = threading.Lock()

    # ------------------------------------------------------------------ mô phỏng
    def run(self, seed_ids, T=30, R=None, r0=2.5, seed=4242):
        """Trả về (đường cong TB số ổ dịch theo ngày, sd cuối, ngày hình thành (R × n, -1 nếu không))."""
        R = R or self.R
        gam, sig = 1 / 5, 1 / 3
        b = r0 * gam
        rng = np.random.default_rng(seed)
        S = np.full((R, self.n), POP, dtype=np.int64)
        E = np.zeros_like(S); I = np.zeros_like(S); cum = np.zeros_like(S)
        sid = [self.idx[s] for s in seed_ids if s in self.idx]
        I[:, sid] = I0; S[:, sid] -= I0; cum[:, sid] = I0
        day = np.full((R, self.n), -1, dtype=np.int16); day[:, sid] = 0
        curve = [float((cum >= THR).sum(1).mean())]
        for t in range(1, T + 1):
            frac = np.clip(I[:, self.src] / POP, 0, 1)
            exp_ = rng.binomial(np.broadcast_to(self.trav, frac.shape), frac)
            flat = (self.dst[None, :] + self.n * np.arange(R)[:, None]).ravel()      # cộng dồn ca nhập khẩu theo sân bay đến
            imp = np.bincount(flat, weights=exp_.ravel(), minlength=R * self.n).reshape(R, self.n).astype(np.int64)
            newE = rng.binomial(S, 1 - np.exp(-b * I / POP)); newI = rng.binomial(E, sig); rec = rng.binomial(I, gam)
            S -= newE; E += newE - newI; I += newI - rec + imp; cum += newI + imp
            est = cum >= THR
            day[est & (day < 0)] = t
            curve.append(float(est.sum(1).mean()))
        final = (day >= 0).sum(1)
        return curve, float(final.std()), day

    def summary(self, seed_ids, T, r0):
        curve, sd, day = self.run(seed_ids, T=T, r0=r0)
        R = day.shape[0]
        reached = (day >= 0)
        p = reached.mean(0)
        code = lambda i: self.net.by_id.at[self.nodes[i], "iata"] if self.nodes[i] in self.net.by_id.index else self.nodes[i]
        rows = []
        for i in np.nonzero(p >= 0.02)[0]:
            d = day[:, i]
            cdf = [round(float((d[d >= 0] <= t).sum()) / R, 3) for t in range(T + 1)]
            rows.append({"code": code(i), "p": round(float(p[i]), 3), "day": round(float(d[d >= 0].mean()), 1), "cdf": cdf})
        rows.sort(key=lambda r: (-r["p"], r["day"]))
        return {"curve": [round(c, 2) for c in curve], "final": round(curve[-1], 2), "sd": round(sd, 2), "nodes": rows,
                "share": round(curve[-1] / self.n, 4)}

    # ------------------------------------------------------------------ tập nguồn tham chiếu
    def presets(self, T, r0):
        key = (T, r0)
        with self._lock:
            if key in self._cache:
                return self._cache[key]
        out = {}
        try:
            allp = json.load(open(PRESET_FILE, encoding="utf-8")).get(self.net.info.get("key"), {})
        except FileNotFoundError:
            allp = {}
        U = self.net.U
        wdeg = dict(U.degree(weight="flights"))
        sets = {"Degree (lưu lượng)": sorted(wdeg, key=lambda v: -wdeg[v])[:5]}
        secs = {k: v.get("giay") for k, v in allp.items()}
        sets.update({k: v["ids"] for k, v in allp.items() if k != "Degree (lưu lượng)"})
        if "PageRank" not in sets and "pagerank" in self.net.by_id:
            sets["PageRank"] = list(self.net.by_id.sort_values("pagerank", ascending=False).index[:5])
        for name, ids in sets.items():
            ids = [i for i in ids if i in self.idx]
            curve, sd, _ = self.run(ids, T=T, r0=r0)
            out[name] = {"codes": [self.net.by_id.at[i, "iata"] if i in self.net.by_id.index else i for i in ids],
                         "final": round(curve[-1], 2), "sd": round(sd, 2), "curve": [round(c, 2) for c in curve],
                         "note": METHOD_NOTE.get(name, ""), "seconds": secs.get(name)}
        with self._lock:
            self._cache[key] = out
        return out


_models: dict = {}


def model_for(net) -> Epidemic:
    k = net.info.get("key")
    if k not in _models:
        t = time.perf_counter(); _models[k] = Epidemic(net)
    return _models[k]
