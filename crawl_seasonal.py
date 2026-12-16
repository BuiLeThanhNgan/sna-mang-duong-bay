"""
Cao du lieu TOAN CAU theo THANG / theo MUA tu OpenSky Network REST API.

Moi dot (mot ngay mau) gom:
  - /api/flights/all        : 12 khung 2 gio phu tron 24 gio (chuyen ngan, nam tron trong khung)
  - /api/flights/departure  : N hub lon (--hubs N), bo sung chuyen duong dai > 2 gio
Luu: raw_season/<YYYY-MM-DD>/flights_<ts>.json va dep_<ICAO>.json

Vi du:
  python crawl_seasonal.py --preset seasons --year 2026 --dry-run   # 4 mua: 15/01, 15/04, 15/07, 15/10
  python crawl_seasonal.py --preset months  --year 2026 --hubs 20     # 12 thang, ngay 15 moi thang
  python crawl_seasonal.py --dates 2026-01-14,2026-07-15 --hubs 30

Chi phi: moi lan goi ~30 credit; tai khoan thuong 4.000 credit/ngay (~130 lan goi).
LUU Y: chay thu --test o crawl_opensky.py voi mot ngay cu truoc, vi API REST co the khong
con du lieu qua xa trong qua khu.
"""
import argparse, json, os, time, datetime as dt

TOP_HUBS = ["KATL", "KORD", "KDFW", "KDEN", "EGLL", "LFPG", "EHAM", "EDDF", "OMDB", "LTFM",
            "KLAX", "KJFK", "RKSI", "VHHH", "WSSS", "RJTT", "OTHH", "LEMD", "VTBS", "YSSY",
            "KSFO", "KSEA", "CYYZ", "EDDM", "LIRF", "SBGR", "VIDP", "VVNB", "VVTS", "PANC",
            "KMIA", "KEWR", "LEBL", "LSZH", "RCTP", "RJAA", "WMKK", "NZAA", "MMMX", "FAOR"]
PRESETS = {"seasons": ["01-15", "04-15", "07-15", "10-15"],
           "months": [f"{m:02d}-15" for m in range(1, 13)]}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dates", help="YYYY-MM-DD cach nhau dau phay")
    ap.add_argument("--preset", choices=PRESETS, help="seasons (4 dot) hoac months (12 dot)")
    ap.add_argument("--year", type=int, default=2026)
    ap.add_argument("--hubs", type=int, default=20, help="so hub lay /flights/departure moi dot (0 = bo qua)")
    ap.add_argument("--out", default="raw_season")
    ap.add_argument("--sleep", type=float, default=1.0)
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    dates = [d.strip() for d in a.dates.split(",")] if a.dates else [f"{a.year}-{md}" for md in PRESETS[a.preset or "seasons"]]
    today = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d")
    dates = [d for d in dates if d < today]
    hubs = TOP_HUBS[: a.hubs]
    per = 12 + len(hubs)
    calls = per * len(dates)
    print(f"{len(dates)} dot: {', '.join(dates)}")
    print(f"Moi dot {per} lan goi (12 khung /all + {len(hubs)} hub) -> tong {calls} lan goi "
          f"~ {calls * 30:,} credit ~ {calls * 30 / 4000:.1f} ngay han muc")
    if a.dry_run:
        return

    from crawl_opensky import Client, WINDOW
    cr = json.load(open("credentials.json", encoding="utf-8-sig"))
    c = Client(cr.get("clientId") or cr.get("client_id"), cr.get("clientSecret") or cr.get("client_secret"))
    total = 0
    for d in dates:
        out = os.path.join(a.out, d); os.makedirs(out, exist_ok=True)
        t0 = int(dt.datetime.strptime(d, "%Y-%m-%d").replace(tzinfo=dt.timezone.utc).timestamp())
        jobs = [(f"flights_{t0 + i * WINDOW}.json", "/flights/all", {"begin": t0 + i * WINDOW, "end": t0 + (i + 1) * WINDOW})
                for i in range(12)]
        jobs += [(f"dep_{h}.json", "/flights/departure", {"airport": h, "begin": t0, "end": t0 + 86400 - 1}) for h in hubs]
        for fn, path, params in jobs:
            p = os.path.join(out, fn)
            if os.path.exists(p):
                total += len(json.load(open(p, encoding="utf-8"))); continue
            data, h = c.get(path, params)
            json.dump(data, open(p, "w", encoding="utf-8"))
            total += len(data)
            print(f"{d} {fn:28s} +{len(data):6d} | tong {total:7d} | credit con {h.get('X-Rate-Limit-Remaining', '?')}")
            time.sleep(a.sleep)
    print(f"\nXONG. {total} ban ghi tho trong {a.out}/  ->  python analyze_seasonal.py")


if __name__ == "__main__":
    main()
