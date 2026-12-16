"""
Cao BO SUNG chuyen bay duong dai tu OpenSky: GET /api/flights/departure
Ly do: /flights/all chi tra ve chuyen bay nam tron trong khung 2 gio, nen thieu
moi chuyen bay > 2 gio (xuyen luc dia). Script nay lay TAT CA chuyen cat canh
tu cac san bay trung tam lon trong 2 ngay, khong gioi han do dai chuyen bay.

Cach dung (cung thu muc voi crawl_opensky.py va credentials.json):
  python crawl_departures.py --start 2026-10-08
Moi san bay = 1 lan goi (~30 credit). Het han muc (429) -> hom sau chay lai, tu bo qua phan da tai.
"""
import argparse, json, os, time, datetime as dt
from crawl_opensky import Client

# San bay trung tam lon theo khu vuc (ma ICAO). Uu tien chau A / Viet Nam truoc.
HUBS = [
    # Viet Nam & Dong Nam A
    "VVTS", "VVNB", "VVDN", "WSSS", "VTBS", "VTBD", "WMKK", "RPLL", "WIII",
    # Dong A
    "VHHH", "RCTP", "RKSI", "RJTT", "RJAA", "RJBB", "ZBAA", "ZSPD", "ZGGG",
    # Trung Dong
    "OMDB", "OMAA", "OTHH", "OERK", "OEJN", "LLBG",
    # Nam A
    "VIDP", "VABB", "VOBL", "VOMM", "OPKC",
    # Chau Uc
    "YSSY", "YMML", "YBBN", "NZAA",
    # Chau Phi
    "HAAB", "HECA", "FAOR", "DNMM", "HKJK", "GMMN",
    # Chau Au
    "EGLL", "EGKK", "LFPG", "EHAM", "EDDF", "EDDM", "LEMD", "LEBL", "LIRF",
    "LSZH", "LOWW", "ENGM", "EFHK", "EIDW", "LPPT", "LTFM", "LGAV",
    # Nga
    "UUEE", "UUDD",
    # Bac My
    "KATL", "KORD", "KDFW", "KDEN", "KLAX", "KJFK", "KSFO", "KSEA", "KMIA",
    "KEWR", "KIAH", "KBOS", "KLAS", "KMCO", "PANC", "PHNL",
    "CYYZ", "CYVR", "CYUL", "CYYC",
    # Mỹ Latinh
    "MMMX", "MMUN", "SBGR", "SBGL", "SCEL", "SAEZ", "SKBO", "SPJC", "MPTO",
]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--start", required=True, help="Ngay bat dau (UTC), YYYY-MM-DD; lay 2 ngay")
    ap.add_argument("--out", default="raw_dep")
    ap.add_argument("--sleep", type=float, default=1.0)
    a = ap.parse_args()
    cr = json.load(open("credentials.json", encoding="utf-8-sig"))
    c = Client(cr.get("clientId") or cr.get("client_id"), cr.get("clientSecret") or cr.get("client_secret"))
    os.makedirs(a.out, exist_ok=True)
    b = int(dt.datetime.strptime(a.start, "%Y-%m-%d").replace(tzinfo=dt.timezone.utc).timestamp())
    e = b + 2 * 86400 - 1
    total = 0
    for i, icao in enumerate(HUBS, 1):
        fn = os.path.join(a.out, f"dep_{icao}.json")
        if os.path.exists(fn):
            n = len(json.load(open(fn, encoding="utf-8"))); total += n
            print(f"[{i:3d}/{len(HUBS)}] {icao}  da co ({n})"); continue
        data, h = c.get("/flights/departure", {"airport": icao, "begin": b, "end": e})
        json.dump(data, open(fn, "w", encoding="utf-8"))
        total += len(data)
        longest = max(((r["lastSeen"] - r["firstSeen"]) / 3600 for r in data), default=0)
        print(f"[{i:3d}/{len(HUBS)}] {icao}  +{len(data):5d} chuyen | dai nhat {longest:4.1f} gio | tong {total:6d} | credit con {h.get('X-Rate-Limit-Remaining', '?')}")
        time.sleep(a.sleep)
    print(f"\nXONG. Tong {total} ban ghi trong thu muc {a.out}/")


if __name__ == "__main__":
    main()
