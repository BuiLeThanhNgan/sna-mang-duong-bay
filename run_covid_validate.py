"""
THU KIEM CHUNG VOI DICH THAT (COVID-19 dau nam 2020) - ket qua dung trong muc 12.2.5 (d).
Du lieu:
  - OpenSky "Crowdsourced air traffic data 2020" (Zenodo), thang 12/2019 va 01/2020, rut gon bang reduce_covid.py
    -> raw_covid/edges_201912.csv, edges_202001.csv (origin, destination, [day], n).
  - Ngay ca xac nhan dau tien theo nuoc: JHU CSSE time_series_covid19_confirmed_global.csv -> raw_covid/first_case_jhu.csv.
(1) Do phu: so chuyen cham Trung Quoc / Viet Nam / Vu Han (ZHHH) -> khong the dung nguon Vu Han.
(2) Nguon thay the: o dich Lombardy (Y), phat hien 21/02/2020, nguon = LIMC, LIML, LIME.
    Khoang cach hieu dung (Brockmann & Helbing 2013) toi cac nuoc chau Au co ca dau tien 21/02-15/03/2020,
    so voi khoang cach dia ly va so chang bay (Spearman).
Chay: python run_covid_validate.py -> out_influence/covid_validate.json
"""
import json
import numpy as np, pandas as pd, networkx as nx
from scipy.stats import spearmanr

ap = pd.read_csv("raw/airports.csv", usecols=["ident", "iso_country", "latitude_deg", "longitude_deg"])
cn = pd.read_csv("raw/countries.csv"); c2n = dict(zip(cn.code, cn.name)); cont = dict(zip(cn.code, cn.continent))
C = dict(zip(ap.ident, ap.iso_country)); XY = {r.ident: (r.latitude_deg, r.longitude_deg) for r in ap.itertuples()}
fc = pd.to_datetime(pd.read_csv("raw_covid/first_case_jhu.csv", index_col=0)["first"])
fc.index = [{"US": "United States", "Taiwan*": "Taiwan", "Korea, South": "South Korea", "Czechia": "Czech Republic"}.get(i, i) for i in fc.index]
SRC = ["LIMC", "LIML", "LIME"]; D0 = pd.Timestamp("2020-02-21"); CUT = 23   # den 15/03/2020


def hav(a, b):
    la1, lo1, la2, lo2 = map(np.radians, [a[0], a[1], b[0], b[1]])
    h = np.sin((la2 - la1) / 2) ** 2 + np.cos(la1) * np.cos(la2) * np.sin((lo2 - lo1) / 2) ** 2
    return 2 * 6371 * np.arcsin(np.sqrt(h))


res = {}
for t in ["201912", "202001"]:
    e = pd.read_csv(f"raw_covid/edges_{t}.csv").groupby(["origin", "destination"], as_index=False).n.sum()
    co, cd = e.origin.map(C), e.destination.map(C)
    cov = {"tong_chuyen": int(e.n.sum()), "cham_Trung_Quoc": int(e[(co == "CN") | (cd == "CN")].n.sum()),
           "cham_Viet_Nam": int(e[(co == "VN") | (cd == "VN")].n.sum()), "cham_Vu_Han": int(e[(e.origin == "ZHHH") | (e.destination == "ZHHH")].n.sum())}
    e = e[e.origin.isin(C) & e.destination.isin(C) & (e.origin != e.destination)]
    out = e.groupby("origin").n.sum(); G = nx.DiGraph()
    for a, b, n in e.itertuples(index=False): G.add_edge(a, b, d=1 - np.log(n / out[a]))
    for s in SRC:
        if s in G: G.add_edge("SRC", s, d=0)
    de = nx.single_source_dijkstra_path_length(G, "SRC", weight="d"); hop = nx.single_source_shortest_path_length(G, "SRC")
    rows = {}
    for v, d in de.items():
        if v == "SRC" or v in SRC or C[v] == "IT" or cont.get(C[v]) != "EU": continue
        nm = c2n.get(C[v])
        if nm not in fc.index: continue
        r = rows.setdefault(nm, {"D": np.inf, "km": np.inf, "hop": 99})
        r["D"] = min(r["D"], d); r["km"] = min(r["km"], hav(XY["LIMC"], XY[v])); r["hop"] = min(r["hop"], hop[v] - 1)
    df = pd.DataFrame(rows).T.astype(float); df["ngay"] = [(fc[c] - D0).days for c in df.index]
    k = df[(df.ngay >= 0) & (df.ngay <= CUT)]
    res[t] = {"do_phu": cov, "so_nuoc": len(k),
              "spearman_D_eff": round(float(spearmanr(k.D, k.ngay)[0]), 3), "spearman_dia_ly": round(float(spearmanr(k.km, k.ngay)[0]), 3),
              "spearman_so_chang": round(float(spearmanr(k.hop, k.ngay)[0]), 3)}
    print(t, res[t])
json.dump(res, open("out_influence/covid_validate.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
