"""
MANG DUONG BAY MO RONG (5.000-10.000 nut theo yeu cau): gop 10 ngay theo thang (raw_season/),
GIU CA SAN BAY NHO (hang khong chung), roi lay loi 2-core cua thanh phan lien thong lon nhat.

  python process_extended.py            -> out_ext/  (cung dinh dang voi out/, app SkyNet doc duoc)

Khac quy trinh chinh (cleaning.py) o 2 buoc:
  6'. giu san bay small/medium/large (bo heliport, san bay dong cua, san bay khong co trong OurAirports)
  7'. khong loc callsign hang hang khong (giu ca may bay tu nhan, taxi hang khong, bay huan luyen lien san bay)
  8.  chi giu loi 2-core cua thanh phan lien thong lon nhat: bo san bay chi noi voi 1 san bay khac
      (thuong la chuyen le, nhieu ADS-B) -> mang 8.745 nut.
"""
import glob, json
import pandas as pd, networkx as nx
from cleaning import load_records, nodes_edges
from analysis_core import analyze

ap = pd.read_csv("raw/airports.csv", keep_default_na=False, na_values=[""], low_memory=False)
ct = pd.read_csv("raw/countries.csv", keep_default_na=False, na_values=[""])
ap = ap[ap.type.isin(["large_airport", "medium_airport", "small_airport"])]
ap = ap.merge(ct[["code", "name"]].rename(columns={"code": "iso_country", "name": "country"}), on="iso_country", how="left")
ap = ap.drop_duplicates("ident").set_index("ident")

files = sorted(glob.glob("raw_season/*/*.json"))
df = load_records(files)
raw_n = len(df)
print("ban ghi tho:", raw_n, "tu", len(files), "file")

log = []
def step(name, before, after, note=""):
    log.append({"step": name, "before": int(before), "removed": int(before - after), "after": int(after), "note": note})
    print(f"  {name:<62} {before:>8} -> {after:>8}")

for c in ["callsign", "estDepartureAirport", "estArrivalAirport", "icao24"]:
    df[c] = df[c].astype("string").str.strip().str.upper().replace({"": pd.NA})
for c in ["firstSeen", "lastSeen", "estDepartureAirportHorizDistance", "estArrivalAirportHorizDistance"]:
    df[c] = pd.to_numeric(df[c], errors="coerce")
n = len(df); df = df.drop_duplicates(subset=["icao24", "firstSeen"]); step("1. Loai ban ghi trung lap", n, len(df))
n = len(df); df = df.dropna(subset=["estDepartureAirport", "estArrivalAirport"]); step("2. Loai chuyen thieu san bay di hoac den", n, len(df))
n = len(df); df = df[df.estDepartureAirport != df.estArrivalAirport]; step("3. Loai chuyen di = den", n, len(df))
n = len(df); df = df[(df.estDepartureAirportHorizDistance.fillna(1e9) <= 20000) & (df.estArrivalAirportHorizDistance.fillna(1e9) <= 20000)]
step("4. Loai chuyen cach san bay > 20 km", n, len(df))
df = df.assign(duration_min=(df.lastSeen - df.firstSeen) / 60)
n = len(df); df = df[df.duration_min.between(15, 1200)]; step("5. Loai thoi gian bay < 15 phut hoac > 20 gio", n, len(df))
n = len(df); df = df[df.estDepartureAirport.isin(ap.index) & df.estArrivalAirport.isin(ap.index)]
step("6. Giu san bay small/medium/large (bo heliport, san bay dong cua)", n, len(df), "giu ca san bay nho - hang khong chung")
df = df.assign(airline=df.callsign.fillna("").str.extract(r"^([A-Z]{3})\d", expand=False).fillna("GA"),
               day=pd.to_datetime(df.firstSeen, unit="s").dt.strftime("%Y-%m-%d"),
               month=pd.to_datetime(df.firstSeen, unit="s").dt.strftime("%Y-%m"))
step("7. Giu moi loai chuyen bay (hang hang khong + hang khong chung)", len(df), len(df), "callsign khong dang AAA123 gan nhan GA")
U = nx.Graph(); U.add_edges_from(zip(df.estDepartureAirport, df.estArrivalAirport))
U = U.subgraph(max(nx.connected_components(U), key=len)).copy()
K = nx.k_core(U, 2)
n = len(df); df = df[df.estDepartureAirport.isin(K) & df.estArrivalAirport.isin(K)]
step("8. Loi 2-core cua thanh phan lien thong lon nhat", n, len(df), f"{U.number_of_nodes()} -> {K.number_of_nodes()} san bay")

nodes, edges = nodes_edges(df, ap)
print("nut:", len(nodes), "canh co huong:", len(edges))
res = analyze(nodes, edges, df, log, "out_ext", "Mang duong bay mo rong (10 ngay 15/01-15/10/2026, ca san bay nho)", raw_n,
              period=[str(pd.to_datetime(df.firstSeen.min(), unit="s")), str(pd.to_datetime(df.lastSeen.max(), unit="s"))])
print({k: res[k] for k in ["nodes", "undirected_edges", "avg_path_length", "diameter", "avg_clustering", "modularity_louvain", "louvain_n", "powerlaw_alpha"]})
