"""
Cao du lieu TUYEN BAY NOI DIA mot quoc gia tu OpenSky Network REST API.

Voi moi san bay co chuyen bay thuong mai cua quoc gia (OurAirports: medium/large, scheduled_service = yes):
    GET /api/flights/departure   (chuyen cat canh)          moi lan toi da 2 ngay
    GET /api/flights/arrival     (chuyen ha canh, --arrivals)
Du lieu JSON tho luu nguyen van: raw_domestic/<CC>/<dep|arr>_<ICAO>_<ngay>.json

Vi du:
  python crawl_domestic.py --country JP --start 2026-10-08 --dry-run          # chi in ke hoach + so credit
  python crawl_domestic.py --country JP --start 2026-10-08 --arrivals
  python crawl_domestic.py --country US --top 40 --start 2026-01-14,2026-04-15,2026-07-15,2026-10-08
  python crawl_domestic.py --country VN --start 2026-10-08 --arrivals          # kiem chung vung phu Viet Nam

--top N : chi lay N san bay ban ron nhat (xep theo so chuyen trong out/flights_clean.csv neu co).
Chi phi: moi lan goi ~30 credit; tai khoan thuong 4.000 credit/ngay (~130 lan goi).
Het han muc (429) -> hom sau chay lai, script tu bo qua file da tai.
Can crawl_opensky.py, credentials.json, raw/airports.csv cung thu muc.
"""
import argparse, json, os, time, datetime as dt
import pandas as pd


def airports_of(country, top=0):
    a = pd.read_csv("raw/airports.csv", low_memory=False)
    a = a[(a.iso_country == country) & a.type.isin(["medium_airport", "large_airport"]) & (a.scheduled_service == "yes")]
    a = a[a.ident.str.match(r"^[A-Z]{4}$")]
    rank = {}
    if os.path.exists("out/flights_clean.csv"):        # xep theo luu luong da quan sat
        f = pd.read_csv("out/flights_clean.csv", usecols=["estDepartureAirport", "estArrivalAirport"])
        rank = pd.concat([f.estDepartureAirport, f.estArrivalAirport]).value_counts().to_dict()
    a = a.assign(obs=a.ident.map(rank).fillna(0), big=(a.type == "large_airport").astype(int))
    a = a.sort_values(["obs", "big"], ascending=False)
    return list(a.ident.head(top) if top else a.ident)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--country", required=True, help="Ma ISO 2 ky tu: VN, JP, US, ...")
    ap.add_argument("--start", required=True, help="YYYY-MM-DD; nhieu dot cach nhau dau phay (theo thang/mua)")
    ap.add_argument("--days", type=int, default=2, help="so ngay moi dot (boi so cua 2)")
    ap.add_argument("--arrivals", action="store_true", help="lay them /flights/arrival")
    ap.add_argument("--top", type=int, default=0, help="chi lay N san bay ban ron nhat (0 = tat ca)")
    ap.add_argument("--out", default="raw_domestic")
    ap.add_argument("--sleep", type=float, default=1.0)
    ap.add_argument("--dry-run", action="store_true", help="chi in ke hoach va uoc tinh credit")
    a = ap.parse_args()
    cc = a.country.upper()
    icaos = airports_of(cc, a.top)
    starts = [s.strip() for s in a.start.split(",") if s.strip()]
    kinds = ["departure"] + (["arrival"] if a.arrivals else [])
    chunks = max(1, a.days // 2)
    calls = len(icaos) * len(starts) * len(kinds) * chunks
    print(f"{cc}: {len(icaos)} san bay x {len(starts)} dot x {chunks} khoi 2 ngay x {len(kinds)} loai = {calls} lan goi")
    print(f"  uoc tinh {calls * 30:,} credit ~ {calls * 30 / 4000:.1f} ngay han muc (tai khoan thuong)")
    print("  san bay:", ", ".join(icaos[:25]) + (" ..." if len(icaos) > 25 else ""))
    if a.dry_run:
        return

    from crawl_opensky import Client
    cr = json.load(open("credentials.json", encoding="utf-8-sig"))
    c = Client(cr.get("clientId") or cr.get("client_id"), cr.get("clientSecret") or cr.get("client_secret"))
    out = os.path.join(a.out, cc); os.makedirs(out, exist_ok=True)
    done = total = 0
    for s in starts:
        t0 = int(dt.datetime.strptime(s, "%Y-%m-%d").replace(tzinfo=dt.timezone.utc).timestamp())
        for ch in range(chunks):
            b = t0 + ch * 2 * 86400; e = b + 2 * 86400 - 1
            day = dt.datetime.fromtimestamp(b, dt.timezone.utc).strftime("%Y-%m-%d")
            for icao in icaos:
                for kind in kinds:
                    done += 1
                    fn = os.path.join(out, f"{kind[:3]}_{icao}_{day}.json")
                    if os.path.exists(fn):
                        total += len(json.load(open(fn, encoding="utf-8"))); continue
                    data, h = c.get(f"/flights/{kind}", {"airport": icao, "begin": b, "end": e})
                    json.dump(data, open(fn, "w", encoding="utf-8"))
                    total += len(data)
                    print(f"[{done:4d}/{calls}] {day} {icao} {kind:9s} +{len(data):5d} | tong {total:7d} "
                          f"| credit con {h.get('X-Rate-Limit-Remaining', '?')}")
                    time.sleep(a.sleep)
    print(f"\nXONG. {total} ban ghi tho trong {out}/")
    print(f"Tiep theo: python pipeline_domestic.py --country {cc}   (va analyze_seasonal.py --domestic {cc} neu cao nhieu dot)")


if __name__ == "__main__":
    main()
