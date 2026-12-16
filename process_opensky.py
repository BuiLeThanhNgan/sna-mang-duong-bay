"""
Xu ly du lieu thô OpenSky -> do thi san bay.
Dau vao : raw/flights_*.json (tu crawl_opensky.py), raw/airports.csv, raw/countries.csv
Dau ra  : out/flights_clean.csv, out/nodes.csv, out/edges_weighted.csv, out/cleaning_log.json
"""
import glob, json, os, re
import pandas as pd

RAW, O = "raw/", "out/"
os.makedirs(O, exist_ok=True)
log = []
def step(name, before, after, note=""):
    log.append({"step": name, "before": int(before), "removed": int(before - after), "after": int(after), "note": note})
    print(f"{name:<55} {before:>8} -> {after:>8}  (-{before-after})")

# 1. Doc toan bo file thô
files = sorted(glob.glob(RAW + "flights_*.json")) + sorted(glob.glob("raw_dep/dep_*.json"))  # /flights/all + /flights/departure
rows = []
for f in files:
    try:
        rows += json.load(open(f, encoding="utf-8"))
    except json.JSONDecodeError:
        print("Bo qua file hong:", f)
df = pd.DataFrame(rows)
print(f"Doc {len(files)} file, {len(df)} ban ghi thô, {df.shape[1]} cot")
raw_n = len(df)
df.to_csv(O + "flights_raw_combined.csv", index=False)

# 2. Chuan hoa kieu & chuoi
for c in ["callsign", "estDepartureAirport", "estArrivalAirport", "icao24"]:
    df[c] = df[c].astype("string").str.strip().str.upper().replace({"": pd.NA})
for c in ["firstSeen", "lastSeen", "estDepartureAirportHorizDistance", "estArrivalAirportHorizDistance"]:
    df[c] = pd.to_numeric(df[c], errors="coerce")

n = len(df); df = df.drop_duplicates(subset=["icao24", "firstSeen"])
step("Loai ban ghi trung lap (cung may bay, cung gio cat canh)", n, len(df), "chuyen co trong ca 2 nguon /all va /departure")
n = len(df); df = df.dropna(subset=["estDepartureAirport", "estArrivalAirport"])
step("Loai chuyen thieu san bay di hoac den", n, len(df), "ADS-B khong bat duoc luc cat/ha canh")
n = len(df); df = df[df.estDepartureAirport != df.estArrivalAirport]
step("Loai chuyen di = den (bay vong, tap luyen)", n, len(df))
n = len(df); df = df[(df.estDepartureAirportHorizDistance.fillna(1e9) <= 20000) & (df.estArrivalAirportHorizDistance.fillna(1e9) <= 20000)]
step("Loai chuyen gan san bay khong tin cay (> 20 km)", n, len(df), "san bay chi la uoc luong gan nhat")
df["duration_min"] = (df.lastSeen - df.firstSeen) / 60
n = len(df); df = df[(df.duration_min >= 15) & (df.duration_min <= 20 * 60)]
step("Loai thoi gian bay bat thuong (< 15 phut hoac > 20 gio)", n, len(df))

# 3. Ghep bang tra cuu san bay (OurAirports)
ap = pd.read_csv(RAW + "airports.csv", keep_default_na=False, na_values=[""])
ct = pd.read_csv(RAW + "countries.csv", keep_default_na=False, na_values=[""])
ap = ap[ap.type.isin(["large_airport", "medium_airport"])]   # san bay thuong mai (bo duong bang nho, heliport)
ap = ap.merge(ct[["code", "name"]].rename(columns={"code": "iso_country", "name": "country"}), on="iso_country", how="left")
ap = ap.drop_duplicates("ident").set_index("ident")
n = len(df); df = df[df.estDepartureAirport.isin(ap.index) & df.estArrivalAirport.isin(ap.index)]
step("Chi giu san bay thuong mai (medium/large trong OurAirports)", n, len(df), "loai duong bang nho, heliport, san bay dong cua")

# 4. Chi giu chuyen bay thuong mai: callsign = ma hang ICAO (3 chu) + so hieu
pat = re.compile(r"^[A-Z]{3}\d")
df["airline"] = df.callsign.fillna("").str[:3]
n = len(df); df = df[df.callsign.fillna("").str.match(pat)]
step("Chi giu chuyen bay hang hang khong (callsign AAA123)", n, len(df), "loai may bay tu nhan, quan su")
clean_n = len(df)
df.to_csv(O + "flights_clean.csv", index=False)

# 5. Gop thanh canh co trong so
e = df.groupby(["estDepartureAirport", "estArrivalAirport"]).agg(flights=("icao24", "size"), airlines=("airline", "nunique")).reset_index()
e.columns = ["src_id", "dst_id", "weight", "airlines"]
e.to_csv(O + "edges_weighted.csv", index=False)
used = sorted(set(e.src_id) | set(e.dst_id))
nodes = ap.loc[used].reset_index()[["ident", "name", "municipality", "country", "iata_code", "latitude_deg", "longitude_deg", "type"]]
nodes.columns = ["id", "name", "city", "country", "iata", "lat", "lon", "type"]
nodes["iata"] = nodes.iata.fillna(nodes.id)          # khong co IATA thi dung ICAO
nodes["city"] = nodes.city.fillna(nodes.name)
nodes.to_csv(O + "nodes.csv", index=False)

summary = {"raw_files": len(files), "raw_records": raw_n, "clean_flights": clean_n, "directed_edges": len(e),
           "airports": len(nodes), "airlines": int(df.airline.nunique()),
           "period_utc": [str(pd.to_datetime(df.firstSeen.min(), unit="s")), str(pd.to_datetime(df.lastSeen.max(), unit="s"))],
           "steps": log}
json.dump(summary, open(O + "cleaning_log.json", "w", encoding="utf-8"), indent=1, ensure_ascii=False)
print(json.dumps({k: v for k, v in summary.items() if k != "steps"}, indent=1, ensure_ascii=False))
