"""Danh mục các bộ dữ liệu (mạng toàn cầu, nội địa Việt Nam, 4 mùa) và trang so sánh.

Mỗi bộ nằm trong data/datasets/<key>/ (xem tools/build_datasets.py). Mạng được
nạp lười (lazy) ở lần đầu người dùng chọn, sau đó giữ trong bộ nhớ.
"""
from __future__ import annotations

import json
import threading

import pandas as pd

from .config import COMPARE_DIR, DATASETS_DIR, DEFAULT_DATASET, FILES, dataset_files
from .network import AirNetwork, NotFound, with_provenance


class Registry:
    def __init__(self, preloaded: AirNetwork | None = None):
        self._infos = {}
        if DATASETS_DIR.exists():
            for d in sorted(DATASETS_DIR.iterdir()):
                f = d / "dataset.json"
                if f.exists() and (d / "results.json").exists():
                    with open(f, encoding="utf-8") as fh:
                        info = json.load(fh)
                    info["key"] = d.name
                    with_provenance(info)
                    self._infos[d.name] = info
        self._nets: dict[str, AirNetwork] = {}
        self._lock = threading.Lock()
        if preloaded is not None:
            self._nets[preloaded.info.get("key", DEFAULT_DATASET)] = preloaded
            self._infos.setdefault(preloaded.info.get("key", DEFAULT_DATASET), preloaded.info)
        if not self._infos and FILES["results"].exists():
            self._infos[DEFAULT_DATASET] = {"key": DEFAULT_DATASET, "label": "Toàn cầu"}

    # ------------------------------------------------------------------
    def keys(self) -> list:
        return sorted(self._infos, key=lambda k: (self._infos[k].get("order", 99), k))

    @property
    def default_key(self) -> str:
        return DEFAULT_DATASET if DEFAULT_DATASET in self._infos else self.keys()[0]

    def get(self, key: str | None) -> AirNetwork:
        key = key or self.default_key
        if key not in self._infos:
            raise NotFound(f"Không có bộ dữ liệu '{key}'")
        if key not in self._nets:
            with self._lock:
                if key not in self._nets:
                    self._nets[key] = AirNetwork(dataset_files(key))
        return self._nets[key]

    def _results(self, key) -> dict:
        net = self._nets.get(key)
        if net is not None:
            return net.results
        with open(dataset_files(key)["results"], encoding="utf-8") as f:
            return json.load(f)

    # ------------------------------------------------------------------
    def catalog(self) -> dict:
        items = []
        for k in self.keys():
            info, r = self._infos[k], self._results(k)
            items.append({
                **{x: info.get(x) for x in ("key", "label", "short", "group", "source", "scope",
                                            "season", "date", "desc", "featured")},
                "airports": r["nodes"], "routes": r["undirected_edges"], "loaded": k in self._nets,
            })
        return {"default": self.default_key, "items": items}

    @staticmethod
    def _top(r, metric, n=3):
        """Top sân bay theo một độ đo (hỗ trợ cả hai định dạng results.json)."""
        if "top" in r and metric in r["top"]:
            return r["top"][metric][:n]
        if "tops" in r and metric in r["tops"]:
            return [x["iata"] for x in r["tops"][metric][:n]]
        return []

    def compare(self) -> dict:
        rows = []
        for k in self.keys():
            info, r = self._infos[k], self._results(k)
            rows.append({
                "key": k, "label": info.get("label", k), "short": info.get("short", k),
                "group": info.get("group", ""), "source": info.get("source", ""),
                "season": info.get("season"), "date": info.get("date"),
                "raw_records": r["raw_records"], "clean_flights": r["clean_flights"],
                "airports": r["nodes"], "routes": r["undirected_edges"], "airlines": r["airlines"],
                "density": r["density_undirected"], "avg_degree": r["avg_degree"],
                "avg_path_length": r["avg_path_length"], "diameter": r["diameter"],
                "avg_clustering": r["avg_clustering"], "random_clustering": r["random_clustering"],
                "assortativity": r["assortativity"], "reciprocity": r["reciprocity"],
                "gcc_ratio": r["gcc_ratio"], "modularity": r["modularity_louvain"],
                "n_communities": r["louvain_n"], "powerlaw_alpha": r.get("powerlaw_alpha"),
                "top_degree": self._top(r, "degree"), "top_betweenness": self._top(r, "betweenness"),
                "top_pagerank": self._top(r, "pagerank"),
                "rob_degree": r.get("rob_degree"), "rob_random": r.get("rob_random"),
            })
        out = {"rows": rows, "season": None}
        f = COMPARE_DIR / "season_compare.json"
        if f.exists():
            with open(f, encoding="utf-8") as fh:
                out["season"] = json.load(fh)
        f = COMPARE_DIR / "season_summary.csv"   # đủ 10 tháng, kể cả tháng không nạp thành bộ dữ liệu riêng
        if f.exists():
            m = pd.read_csv(f, encoding="utf-8-sig")
            out["months"] = [{
                "date": r.dot, "short": f"T{int(r.dot[5:7])} · {r.mua}", "season": r.mua,
                "routes": int(r.tuyen), "airports": int(r.san_bay), "modularity": float(r.Q_louvain),
                "avg_clustering": float(r.phan_cum_TB), "density": float(r.mat_do),
                "avg_path_length": float(r.do_dai_duong_di_TB)} for r in m.itertuples()]
        f = COMPARE_DIR / "monthly_summary.json"
        if f.exists():
            with open(f, encoding="utf-8") as fh:
                out["monthly"] = json.load(fh)
        f = COMPARE_DIR / "vn_weekday_weekend.json"
        if f.exists():
            with open(f, encoding="utf-8") as fh:
                out["vn_daily"] = json.load(fh)
            out["vn_daily"]["days"] = pd.read_csv(COMPARE_DIR / "vn_daily_summary.csv", encoding="utf-8-sig") \
                .astype(object).where(lambda x: x.notna(), None).to_dict("records")
        vn = DATASETS_DIR / "vn" / "vn_summary.json"
        if vn.exists():
            with open(vn, encoding="utf-8") as fh:
                out["vn_summary"] = json.load(fh)
        return out
