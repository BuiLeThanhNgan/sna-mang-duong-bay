"""Kiểm thử tự động cho REST API.  Chạy:  python -m pytest -q"""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from app import create_app  # noqa: E402


@pytest.fixture(scope="session")
def client():
    return create_app().test_client()


def test_health(client):
    d = client.get("/api/health").get_json()
    assert d["airports"] == 1402 and d["routes"] == 10460


def test_meta_matches_report(client):
    k = client.get("/api/meta").get_json()["kpi"]
    assert k["clean_flights"] == 79840
    assert round(k["avg_path_length"], 2) == 3.29
    assert k["n_communities"] == 11


def test_airport_profile_and_tie_aware_rank(client):
    d = client.get("/api/airport/HAN").get_json()
    assert d["degree"] == 43
    assert d["ranks"]["degree"] == 125          # khớp bảng trong báo cáo
    assert d["community_name"] == "Châu Á – Trung Đông"
    assert len(d["neighbors"]) == 43


def test_search(client):
    hits = client.get("/api/search?q=hanoi").get_json()
    assert hits[0]["code"] == "HAN"


def test_route_and_alternatives(client):
    d = client.get("/api/route?from=HAN&to=JFK&k=3").get_json()
    assert d["found"] and d["min_hops"] == d["paths"][0]["hops"]
    assert len(d["paths"]) == 3
    assert d["n_shortest"] >= 1


def test_route_avoid(client):
    base = client.get("/api/route?from=HAN&to=JFK").get_json()
    hub = base["paths"][0]["stops"][1]["code"]
    d = client.get(f"/api/route?from=HAN&to=JFK&avoid={hub}").get_json()
    assert all(s["code"] != hub for p in d["paths"] for s in p["stops"])


def test_ranking(client):
    d = client.get("/api/ranking?metric=degree&limit=3").get_json()
    assert d["rows"][0]["code"] == "ORD"


def test_simulation_collapse_near_9_percent(client):
    curve = client.get("/api/curve?strategy=degree").get_json()
    first_below_half = next(p for p in curve if p["gcc_ratio"] < 0.5)
    assert 0.085 <= first_below_half["frac"] <= 0.10


def test_errors(client):
    assert client.get("/api/airport/XXXX").status_code == 404
    assert client.get("/api/ranking?metric=foo").status_code == 400
    assert client.get("/api/route?from=HAN&to=HAN").status_code == 400


# ---------------------------------------------------------------- nhiều bộ dữ liệu
def test_datasets_catalog(client):
    d = client.get("/api/datasets").get_json()
    keys = [x["key"] for x in d["items"]]
    assert d["default"] == "world" and keys[:2] == ["world", "vn"]
    assert sum(1 for x in d["items"] if x.get("season")) >= 4


def test_vn_dataset(client):
    k = client.get("/api/meta?ds=vn").get_json()["kpi"]
    assert k["airports"] == 19 and k["routes"] == 50
    a = client.get("/api/airport/SGN?ds=vn").get_json()
    assert a["ranks"]["degree"] == 1
    r = client.get("/api/route?ds=vn&from=PQC&to=HPH").get_json()
    assert r["found"] and r["min_hops"] == 1


def test_season_dataset_and_compare(client):
    k = client.get("/api/meta?ds=s2026-07-15").get_json()["kpi"]
    assert k["airports"] == 1158 and k["routes"] == 5917
    c = client.get("/api/compare").get_json()
    assert len(c["rows"]) >= 6
    assert c["season"]["routes_every_dot"] == 1714          # 10 tháng: tuyến có mặt mọi tháng


def test_unknown_dataset(client):
    assert client.get("/api/meta?ds=khong-co").status_code == 404
