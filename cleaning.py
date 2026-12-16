"""
Ham lam sach DUNG CHUNG (cung 7 buoc voi process_opensky.py) cho moi bo du lieu cao them:
theo mua (raw_season/...), noi dia (raw_domestic/...).
"""
import glob, json, re
import pandas as pd

PAT = re.compile(r"^[A-Z]{3}\d")


def load_airports(raw_dir="raw"):
    ap = pd.read_csv(f"{raw_dir}/airports.csv", keep_default_na=False, na_values=[""], low_memory=False)
    ct = pd.read_csv(f"{raw_dir}/countries.csv", keep_default_na=False, na_values=[""])
    ap = ap[ap.type.isin(["large_airport", "medium_airport"])]
    ap = ap.merge(ct[["code", "name"]].rename(columns={"code": "iso_country", "name": "country"}), on="iso_country", how="left")
    return ap.drop_duplicates("ident").set_index("ident")


def load_records(files):
    rows, bad = [], 0
    for f in files:
        try:
            rows += json.load(open(f, encoding="utf-8")) or []
        except (json.JSONDecodeError, OSError):
            bad += 1
    if bad:
        print(f"  bo qua {bad} file hong")
    return pd.DataFrame(rows)


def clean(df, ap, country=None, verbose=True):
    """7 buoc lam sach; country = ma ISO 2 ky tu -> chi giu chuyen NOI DIA nuoc do."""
    log = []
    def step(name, before, after, note=""):
        log.append({"step": name, "before": int(before), "removed": int(before - after), "after": int(after), "note": note})
        if verbose:
            print(f"  {name:<58} {before:>8} -> {after:>8}")
    if df.empty:
        return df, log
    for c in ["callsign", "estDepartureAirport", "estArrivalAirport", "icao24"]:
        df[c] = df[c].astype("string").str.strip().str.upper().replace({"": pd.NA})
    for c in ["firstSeen", "lastSeen", "estDepartureAirportHorizDistance", "estArrivalAirportHorizDistance"]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    n = len(df); df = df.drop_duplicates(subset=["icao24", "firstSeen"])
    step("1. Loai ban ghi trung lap", n, len(df), "chuyen co trong ca /departure va /arrival hoac /all")
    n = len(df); df = df.dropna(subset=["estDepartureAirport", "estArrivalAirport"])
    step("2. Loai chuyen thieu san bay di hoac den", n, len(df), "ADS-B khong bat duoc luc cat/ha canh")
    n = len(df); df = df[df.estDepartureAirport != df.estArrivalAirport]
    step("3. Loai chuyen di = den", n, len(df))
    n = len(df); df = df[(df.estDepartureAirportHorizDistance.fillna(1e9) <= 20000) & (df.estArrivalAirportHorizDistance.fillna(1e9) <= 20000)]
    step("4. Loai chuyen cach san bay > 20 km", n, len(df))
    df = df.assign(duration_min=(df.lastSeen - df.firstSeen) / 60)
    n = len(df); df = df[df.duration_min.between(15, 1200)]
    step("5. Loai thoi gian bay < 15 phut hoac > 20 gio", n, len(df))
    keep = ap if country is None else ap[ap.iso_country == country]
    n = len(df); df = df[df.estDepartureAirport.isin(keep.index) & df.estArrivalAirport.isin(keep.index)]
    step("6. Chi giu san bay medium/large" + (f" trong {country} (chuyen NOI DIA)" if country else ""), n, len(df))
    n = len(df); df = df[df.callsign.fillna("").str.match(PAT)]
    step("7. Chi giu chuyen cua hang hang khong (callsign AAA123)", n, len(df))
    df = df.assign(airline=df.callsign.str[:3],
                   day=pd.to_datetime(df.firstSeen, unit="s").dt.strftime("%Y-%m-%d"),
                   month=pd.to_datetime(df.firstSeen, unit="s").dt.strftime("%Y-%m"))
    return df, log


def nodes_edges(df, ap):
    e = df.groupby(["estDepartureAirport", "estArrivalAirport"]).agg(
        weight=("icao24", "size"), airlines=("airline", "nunique")).reset_index()
    e.columns = ["src_id", "dst_id", "weight", "airlines"]
    used = sorted(set(e.src_id) | set(e.dst_id))
    nodes = ap.loc[used].reset_index()[["ident", "name", "municipality", "country", "iata_code", "latitude_deg", "longitude_deg", "type"]]
    nodes.columns = ["id", "name", "city", "country", "iata", "lat", "lon", "type"]
    nodes["iata"] = nodes.iata.fillna(nodes.id)
    nodes["city"] = nodes.city.fillna(nodes.name)
    return nodes, e
