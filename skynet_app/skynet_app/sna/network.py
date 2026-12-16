"""Lớp dịch vụ phân tích mạng đường bay (tầng nghiệp vụ của ứng dụng demo).

Dữ liệu đầu vào là kết quả của pipeline:
    crawl_opensky.py / crawl_departures.py  ->  process_opensky.py  ->  analysis.py

- Các độ đo tốn kém (betweenness, closeness, eigenvector, PageRank, HITS,
  clustering, Louvain) được đọc từ airport_metrics.csv do analysis.py tính sẵn.
- Các truy vấn tương tác (tìm đường, mạng ego, mô phỏng đóng cửa sân bay,
  thống kê cộng đồng) được tính trực tiếp bằng NetworkX khi người dùng gọi API.
"""
from __future__ import annotations

import json
import math
import random
from collections import Counter, defaultdict
from functools import lru_cache
from itertools import islice

import networkx as nx
import pandas as pd

from .airlines import airline_name
from .config import COMMUNITY_NAMES, DEFAULT_DATASET, EARTH_RADIUS_KM, FILES, METRICS, STRATEGIES


class NotFound(LookupError):
    """Không tìm thấy sân bay / cộng đồng được yêu cầu."""


def haversine_km(lat1, lon1, lat2, lon2) -> float:
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * EARTH_RADIUS_KM * math.asin(math.sqrt(a))


def short_city(city) -> str:
    """'Paris (Roissy-en-France, Val-d'Oise)' -> 'Paris'."""
    if not isinstance(city, str) or not city:
        return ""
    return city.split(" (")[0]


# Nguồn API và ngày cào thực tế của từng bộ dữ liệu (hiển thị trên thẻ lên máy bay ở Tổng quan).
CRAWL = {"world": ("12/10/2026", "OpenSky REST /flights/all + /departure"),
         "month": ("14/11/2026", "OpenSky REST /flights/all"),
         "vn": ("hằng ngày 8:00 từ 14/11/2026", "ACV POST acv.vn/api/proxy")}


def with_provenance(info: dict) -> dict:
    """Bổ sung crawl_text / api nếu dataset.json chưa có (tương thích bộ dữ liệu cũ)."""
    sc = str(info.get("scope", "world"))
    kind = "vn" if sc.startswith("vn") else ("month" if info.get("date") else "world")
    c, api = CRAWL[kind]
    info.setdefault("crawl_text", c)
    info.setdefault("api", api)
    return info


class AirNetwork:
    """Đồ thị mạng đường bay cùng các truy vấn phân tích."""

    def __init__(self, files: dict = FILES):
        self.info = {"key": DEFAULT_DATASET, "label": "Toàn cầu", "scope": "world"}
        info_path = files.get("info")
        if info_path is not None and info_path.exists():
            with open(info_path, encoding="utf-8") as f:
                self.info.update(json.load(f))
        self.info = with_provenance(self.info)
        names = self.info.get("community_names")
        self.comm_names = {int(k): v for k, v in names.items()} if names else dict(COMMUNITY_NAMES)
        self.extra = {}
        if info_path is not None and (info_path.parent / "vn_summary.json").exists():
            with open(info_path.parent / "vn_summary.json", encoding="utf-8") as f:
                self.extra["vn_summary"] = json.load(f)
        if info_path is not None and (info_path.parent / "gateways.json").exists():
            with open(info_path.parent / "gateways.json", encoding="utf-8") as f:
                self.extra["vn_intl"] = json.load(f)
        self._load(files)
        self._build_graphs()
        self._index_airlines(files["flights"])
        self._precompute()

    # ------------------------------------------------------------------ nạp dữ liệu
    def _load(self, files):
        self.metrics = pd.read_csv(files["metrics"], keep_default_na=False, na_values=[""])
        self.edges = pd.read_csv(files["edges"])
        with open(files["results"], encoding="utf-8") as f:
            self.results = json.load(f)
        with open(files["cleaning"], encoding="utf-8") as f:
            self.cleaning = json.load(f)

        types = pd.read_csv(files["nodes"], usecols=["id", "type"])
        self.metrics = self.metrics.merge(types, on="id", how="left")
        m = self.metrics
        m["iata"] = m["iata"].fillna(m["id"]).astype(str)
        m["city_short"] = m["city"].map(short_city)
        m["community"] = m["community"].astype(int)
        self.by_id = m.set_index("id", drop=False)
        # Mã hiển thị (IATA, nếu thiếu thì ICAO) -> mã ICAO dùng làm khoá đồ thị
        self.code_to_id = {c.upper(): i for c, i in zip(m["iata"], m["id"])}
        self.code_to_id.update({i.upper(): i for i in m["id"]})

        # Hạng có xét đồng hạng (phương pháp 'min'): hai sân bay bằng điểm cùng hạng
        self.ranks = pd.DataFrame(index=m["id"])
        for key in METRICS:
            self.ranks[key] = (
                m.set_index("id")[key].rank(ascending=False, method="min").astype(int)
            )

    def _build_graphs(self):
        G = nx.DiGraph()
        for r in self.metrics.itertuples(index=False):
            G.add_node(r.id)
        for s, d, w, a in self.edges[["src_id", "dst_id", "weight", "airlines"]].itertuples(index=False):
            G.add_edge(s, d, weight=int(w), airlines=int(a))
        self.G = G

        # Đồ thị vô hướng: trọng số = tổng chuyến hai chiều, km = khoảng cách vòng lớn
        U = nx.Graph()
        U.add_nodes_from(G.nodes)
        for s, d, data in G.edges(data=True):
            if U.has_edge(s, d):
                U[s][d]["flights"] += data["weight"]
            else:
                a, b = self.by_id.loc[s], self.by_id.loc[d]
                U.add_edge(s, d, flights=data["weight"],
                           km=haversine_km(a.lat, a.lon, b.lat, b.lon))
        self.U = U
        self.gcc = max(nx.connected_components(U), key=len)

    def _index_airlines(self, flights_path):
        """Đếm số chuyến theo (sân bay đi, sân bay đến, hãng)."""
        f = pd.read_csv(flights_path,
                        usecols=["estDepartureAirport", "estArrivalAirport", "airline"])
        self.n_flights = len(f)
        grp = f.groupby(["estDepartureAirport", "estArrivalAirport", "airline"]).size()
        route_air = defaultdict(Counter)
        airport_air = defaultdict(Counter)
        for (dep, arr, al), n in grp.items():
            key = (dep, arr) if dep < arr else (arr, dep)
            route_air[key][al] += n
            airport_air[dep][al] += n
            airport_air[arr][al] += n
        self.route_airlines = route_air
        self.airport_airlines = airport_air
        self.airline_totals = f["airline"].value_counts()

    def _precompute(self):
        m = self.by_id
        self.attack_order = {
            k: list(m.sort_values(k, ascending=False)["id"]) for k in ("degree", "betweenness", "pagerank")
        }

    # ------------------------------------------------------------------ tiện ích
    def resolve(self, code: str) -> str:
        if not code:
            raise NotFound("Thiếu mã sân bay")
        node = self.code_to_id.get(code.strip().upper())
        if node is None:
            raise NotFound(f"Không có sân bay '{code}' trong mạng đang xem"
                           + (". Sân bay Việt Nam có đủ ở bộ 'Nội địa VN' (OpenSky phủ sóng thưa ở Việt Nam)"
                              if not str(self.info.get("scope", "")).startswith("vn") else ""))
        return node

    def brief(self, node: str) -> dict:
        r = self.by_id.loc[node]
        return {
            "id": node, "code": r.iata, "name": r["name"], "city": r.city_short,
            "country": r.country, "lat": round(float(r.lat), 4), "lon": round(float(r.lon), 4),
            "degree": int(r.degree), "community": int(r.community),
        }

    def community_name(self, cid: int) -> str:
        if cid < 0:
            return "Ngoài thành phần chính"
        return self.comm_names.get(cid, f"Cộng đồng {cid}")

    def _airline_list(self, counter: Counter, limit=8):
        return [{"code": c, "name": airline_name(c), "flights": int(n)}
                for c, n in counter.most_common(limit)]

    # ------------------------------------------------------------------ tổng quan
    @lru_cache(maxsize=1)
    def meta(self) -> dict:
        r = self.results
        comm_sizes = Counter(self.metrics["community"])
        communities = []
        for c in sorted(comm_sizes, key=lambda c: -comm_sizes[c]):
            info = next((x for x in r["communities"] if x["id"] == c), {})
            communities.append({
                "id": int(c), "name": self.community_name(int(c)), "size": comm_sizes[c],
                "hubs": info.get("hubs", [])[:5],
            })
        return {
            "dataset": {k: v for k, v in self.info.items() if k != "community_names"},
            "kpi": {
                "raw_records": r["raw_records"], "clean_flights": r["clean_flights"],
                "airports": r["nodes"], "routes": r["undirected_edges"],
                "directed_routes": r["unique_directed_edges"], "airlines": r["airlines"],
                "density": r["density_undirected"], "avg_degree": r["avg_degree"],
                "avg_path_length": r["avg_path_length"], "diameter": r["diameter"],
                "radius": r["radius"], "avg_clustering": r["avg_clustering"],
                "transitivity": r["transitivity"], "random_clustering": r["random_clustering"],
                "random_apl": r["random_apl_est"], "assortativity": r["assortativity"],
                "reciprocity": r["reciprocity"], "gcc_size": r["gcc_size"],
                "gcc_ratio": r["gcc_ratio"], "components": r["n_components"],
                "modularity": r["modularity_louvain"], "n_communities": r["louvain_n"],
                "modularity_lpa": r["modularity_lpa"], "lpa_n": r["lpa_n"],
                "modularity_greedy": r["modularity_greedy"], "greedy_n": r["greedy_n"],
                "powerlaw_alpha": r["powerlaw_alpha"], "powerlaw_kmin": r["powerlaw_kmin"],
                "period": r["period_utc"],
            },
            "cleaning": r["steps"],
            "degree_dist": {int(k): v for k, v in r["degree_dist"].items()},
            "path_hist": {int(k): v for k, v in r["path_hist"].items()},
            "diameter_path": r["diameter_path"],
            "communities": communities,
            "top_airlines": [{"code": c, "name": airline_name(c), "flights": int(n)}
                             for c, n in self.airline_totals.head(12).items()],
            "spearman": r.get("spearman"),
            "robustness": {"random": r["rob_random"], "degree": r["rob_degree"],
                           "betweenness": r["rob_betw"]},
            "metrics": {k: {"label": v[0], "desc": v[1]} for k, v in METRICS.items()},
            "strategies": STRATEGIES,
            "extra": self.extra,
        }

    @lru_cache(maxsize=1)
    def geo(self) -> dict:
        """Dữ liệu tối giản cho bản đồ: toạ độ, bậc, cộng đồng, danh sách cạnh."""
        m = self.metrics
        nodes = [[r.iata, round(r.lat, 3), round(r.lon, 3), int(r.degree), int(r.community),
                  round(float(r.betweenness), 6), r.city_short, r.country]
                 for r in m.itertuples(index=False)]
        idx = {i: k for k, i in enumerate(m["id"])}
        edges = []
        for s, d, data in self.U.edges(data=True):
            edges += [idx[s], idx[d], data["flights"]]
        return {"nodes": nodes, "edges": edges}

    def search(self, q: str, limit: int = 10) -> list:
        q = (q or "").strip().lower()
        if not q:
            return []
        m = self.metrics
        code = m["iata"].str.lower()
        score = (
            (code == q) * 100 + (m["id"].str.lower() == q) * 90
            + code.str.startswith(q) * 40
            + m["city"].str.lower().str.contains(q, regex=False, na=False) * 20
            + m["name"].str.lower().str.contains(q, regex=False, na=False) * 10
            + m["country"].str.lower().str.contains(q, regex=False, na=False) * 5
        )
        hit = m[score > 0].assign(_s=score[score > 0]).sort_values(["_s", "degree"], ascending=False)
        return [self.brief(i) for i in hit["id"].head(limit)]

    # ------------------------------------------------------------------ hồ sơ sân bay
    def airport(self, code: str) -> dict:
        node = self.resolve(code)
        r = self.by_id.loc[node]
        neigh = []
        for nb in self.U.neighbors(node):
            e = self.U[node][nb]
            key = (node, nb) if node < nb else (nb, node)
            neigh.append({
                **self.brief(nb), "flights": e["flights"], "km": round(e["km"]),
                "outbound": self.G.has_edge(node, nb), "inbound": self.G.has_edge(nb, node),
                "airlines": self._airline_list(self.route_airlines.get(key, Counter()), 3),
            })
        neigh.sort(key=lambda x: (-x["flights"], x["code"]))
        n_total = len(self.metrics)
        countries = Counter(x["country"] for x in neigh)
        ego = self.U.subgraph([node, *self.U.neighbors(node)])
        return {
            **self.brief(node),
            "type": {"large_airport": "Sân bay lớn", "medium_airport": "Sân bay trung bình"}.get(
                r.type, "Cảng hàng không"),
            "flights": int(sum(x["flights"] for x in neigh)),
            "in_degree": int(r.in_degree), "out_degree": int(r.out_degree),
            "metrics": {k: float(r[k]) for k in METRICS},
            "ranks": {k: int(self.ranks.at[node, k]) for k in METRICS},
            "n_airports": n_total,
            "community_name": self.community_name(int(r.community)),
            "in_gcc": node in self.gcc,
            "international_share": round(
                sum(1 for x in neigh if x["country"] != r.country) / max(len(neigh), 1), 3),
            "countries": countries.most_common(8), "n_countries": len(countries),
            "ego": {"nodes": ego.number_of_nodes(), "edges": ego.number_of_edges(),
                    "density": round(nx.density(ego), 4)},
            "airlines": self._airline_list(self.airport_airlines.get(node, Counter()), 10),
            "neighbors": neigh,
            "role": self._role(node),
        }

    def _role(self, node) -> str:
        """Diễn giải vai trò dựa trên chênh lệch hạng Degree và Betweenness."""
        d, b = self.ranks.at[node, "degree"], self.ranks.at[node, "betweenness"]
        # Ngưỡng hạng tỉ lệ theo quy mô mạng (30 / 100 / 250 ứng với mạng 1.402 sân bay)
        f = len(self.metrics) / 1402
        t1, t2, t3 = max(2, round(30 * f)), max(3, round(100 * f)), max(4, round(250 * f))
        if d <= t1 and b <= t1:
            return ("Trung tâm toàn cầu" if self.info.get("scope") == "world" else "Trung tâm của mạng") + \
                ": vừa nhiều kết nối, vừa giữ vai trò trung chuyển."
        if b < d * 0.5 and b <= t2:
            return "Cầu nối chiến lược: betweenness cao hơn hẳn so với số kết nối."
        if d <= t2 and b > d * 1.6:
            return "Trung tâm khu vực: nhiều kết nối nhưng ít khi là điểm trung chuyển liên vùng."
        if d <= t3 and b > d * 1.6:
            return ("Điểm đến khu vực: có nhiều đường bay thẳng nhưng hạng betweenness thấp hơn hẳn, "
                    "hành khách đi xa thường phải nối chuyến qua hub khác.")
        if self.by_id.at[node, "degree"] <= 2:
            return "Sân bay ngoại vi: phụ thuộc vào một hoặc hai tuyến."
        return "Sân bay khu vực."

    # ------------------------------------------------------------------ tìm đường
    def route(self, src: str, dst: str, mode: str = "hops", avoid=(), k: int = 3) -> dict:
        s, t = self.resolve(src), self.resolve(dst)
        if s == t:
            raise ValueError("Điểm đi và điểm đến phải khác nhau")
        avoid_ids = {self.resolve(a) for a in avoid if a}
        avoid_ids -= {s, t}
        H = self.U.subgraph(set(self.U) - avoid_ids) if avoid_ids else self.U
        weight = "km" if mode == "km" else None

        if not nx.has_path(H, s, t):
            return {"found": False, "src": self.brief(s), "dst": self.brief(t),
                    "avoid": [self.brief(a) for a in avoid_ids], "paths": []}

        k = max(1, min(k, 5))
        # Chế độ "ít chặng": lấy thêm ứng viên rồi ưu tiên (số chặng, km) để phương án hợp lý hơn
        pool = 25 if weight is None else k
        paths = []
        for p in islice(nx.shortest_simple_paths(H, s, t, weight=weight), pool):
            legs = []
            for a, b in zip(p, p[1:]):
                e = H[a][b]
                key = (a, b) if a < b else (b, a)
                legs.append({"from": self.by_id.at[a, "iata"], "to": self.by_id.at[b, "iata"],
                             "km": round(e["km"]), "flights": e["flights"],
                             "airlines": self._airline_list(self.route_airlines.get(key, Counter()), 3)})
            paths.append({
                "stops": [self.brief(n) for n in p],
                "legs": legs, "hops": len(p) - 1,
                "km": round(sum(l["km"] for l in legs)),
                "min_flights": min(l["flights"] for l in legs),
            })
        paths = sorted(paths, key=lambda p: (p["hops"], p["km"]))[:k]

        hops_len = nx.shortest_path_length(H, s, t)
        direct = haversine_km(*self.by_id.loc[s, ["lat", "lon"]], *self.by_id.loc[t, ["lat", "lon"]])
        return {
            "found": True, "mode": mode, "src": self.brief(s), "dst": self.brief(t),
            "avoid": [self.brief(a) for a in avoid_ids],
            "min_hops": hops_len,
            "n_shortest": self._count_shortest(H, s, t),
            "direct_km": round(direct),
            "paths": paths,
        }

    @staticmethod
    def _count_shortest(H, s, t) -> int:
        """Đếm số đường đi ngắn nhất (theo số chặng) bằng BFS - cùng ý tưởng σ_st trong betweenness."""
        sigma, dist, frontier = {s: 1}, {s: 0}, [s]
        while frontier and t not in dist:
            nxt = []
            for u in frontier:
                for v in H.neighbors(u):
                    if v not in dist:
                        dist[v] = dist[u] + 1
                        sigma[v] = 0
                        nxt.append(v)
                    if dist[v] == dist[u] + 1:
                        sigma[v] += sigma[u]
            frontier = nxt
        return sigma.get(t, 0)

    # ------------------------------------------------------------------ xếp hạng
    def ranking(self, metric="betweenness", limit=25, country=None, community=None) -> dict:
        if metric not in METRICS:
            raise ValueError(f"Độ đo không hợp lệ: {metric}")
        m = self.metrics
        if country:
            m = m[m["country"].str.lower() == country.lower()]
        if community is not None:
            m = m[m["community"] == int(community)]
        m = m.sort_values(metric, ascending=False).head(limit)
        rows = [{**self.brief(r.id), "value": float(getattr(r, metric)),
                 "rank": int(self.ranks.at[r.id, metric]),
                 "rank_degree": int(self.ranks.at[r.id, "degree"]),
                 "rank_betweenness": int(self.ranks.at[r.id, "betweenness"])}
                for r in m.itertuples(index=False)]
        return {"metric": metric, "label": METRICS[metric][0], "desc": METRICS[metric][1],
                "rows": rows, "bridges": self.results.get("bridge_anomaly", [])[:8]}

    def countries(self) -> list:
        c = self.metrics.groupby("country").agg(n=("id", "size"), deg=("degree", "sum"))
        return [{"country": k, "airports": int(v.n)} for k, v in
                c.sort_values("deg", ascending=False).iterrows()]

    # ------------------------------------------------------------------ cộng đồng
    def community(self, cid: int) -> dict:
        cid = int(cid)
        members = self.metrics[self.metrics["community"] == cid]
        if members.empty:
            raise NotFound(f"Không có cộng đồng {cid}")
        ids = set(members["id"])
        internal = external = 0
        ext_targets, bridge_nodes = Counter(), Counter()
        for u in ids:
            for v in self.U.neighbors(u):
                if v in ids:
                    internal += 1
                else:
                    external += 1
                    ext_targets[int(self.by_id.at[v, "community"])] += 1
                    bridge_nodes[u] += 1
        internal //= 2
        n = len(ids)
        top = members.sort_values("degree", ascending=False)
        return {
            "id": cid, "name": self.community_name(cid), "size": n,
            "internal_edges": internal, "external_edges": external,
            "density": round(2 * internal / (n * (n - 1)), 4) if n > 1 else 0,
            "conductance": round(external / (2 * internal + external), 4) if internal + external else 0,
            "countries": Counter(members["country"]).most_common(8),
            "hubs": [self.brief(i) for i in top["id"].head(12)],
            "gateways": [{**self.brief(i), "external": n_ext} for i, n_ext in bridge_nodes.most_common(8)],
            "links": [{"id": c, "name": self.community_name(c), "edges": e}
                      for c, e in ext_targets.most_common(8)],
            "members": [self.brief(i)["code"] for i in top["id"]],
        }

    # ------------------------------------------------------------------ độ bền mạng
    def _state(self, removed: set) -> dict:
        H = self.U.subgraph(set(self.U) - removed)
        comps = sorted((len(c) for c in nx.connected_components(H)), key=lambda x: -x)
        n0 = self.U.number_of_nodes()
        g0 = len(self.gcc)  # chuẩn hoá theo GCC ban đầu, giống analysis.py
        pairs0 = n0 * (n0 - 1)
        reach = sum(c * (c - 1) for c in comps) / pairs0 if pairs0 else 0
        return {"gcc": comps[0] if comps else 0, "gcc_ratio": (comps[0] / g0) if comps else 0,
                "components": len(comps), "isolated": sum(1 for c in comps if c == 1),
                "reachable_pairs": reach}

    def _order(self, strategy, seed):
        if strategy == "random":
            order = list(self.U.nodes)
            random.Random(seed).shuffle(order)
            return order
        if strategy not in self.attack_order:
            raise ValueError(f"Chiến lược không hợp lệ: {strategy}")
        return self.attack_order[strategy]

    def simulate(self, strategy="degree", n=100, seed=42, closed=()) -> dict:
        """Loại bỏ n sân bay theo chiến lược (+ danh sách đóng cửa tuỳ chọn)."""
        order = self._order(strategy, seed)
        n = max(0, min(int(n), len(order)))
        closed_ids = {self.resolve(c) for c in closed if c}
        removed = set(order[:n]) | closed_ids
        state = self._state(removed)

        H = self.U.subgraph(set(self.U) - removed)
        main = max(nx.connected_components(H), key=len) if H.number_of_nodes() else set()
        cut_off = sorted((v for v in H if v not in main),
                         key=lambda v: -self.by_id.at[v, "degree"])
        return {
            "strategy": strategy, "n": n, "seed": seed, **state,
            "removed": [self.brief(v)["code"] for v in order[:n]][:400],
            "closed": [self.brief(v) for v in closed_ids],
            "cut_off": [self.brief(v)["code"] for v in cut_off],
            "cut_off_top": [self.brief(v) for v in cut_off[:12]],
        }

    @lru_cache(maxsize=16)
    def curve(self, strategy="degree", max_frac=0.3, steps=30, seed=42) -> list:
        order = self._order(strategy, seed)
        N = len(order)
        out = []
        for i in range(steps + 1):
            k = int(round(N * max_frac * i / steps))
            s = self._state(set(order[:k]))
            out.append({"removed": k, "frac": k / N, "gcc_ratio": s["gcc_ratio"],
                        "components": s["components"]})
        return out
