"""
Crawler du lieu chuyen bay tu OpenSky Network REST API (https://opensky-network.org)
Endpoint: GET /api/flights/all?begin=<unix>&end=<unix>   (moi cua so toi da 2 gio)

Cach dung:
  1. Dang ky tai khoan mien phi tai https://opensky-network.org  -> Account -> tao API client
     (lay client_id va client_secret).
  2. pip install requests
  3. python crawl_opensky.py --client-id XXX --client-secret YYY --start 2026-10-03 --days 3
     (khong co client id: chay an danh, han muc rat thap, co the bi tu choi)

Du lieu thô duoc luu NGUYEN VAN vao thu muc raw/ (moi cua so 2 gio = 1 file JSON),
khong xu ly gi. Chay lai lenh se bo qua cac file da tai (resume duoc).
Luu y: OpenSky chi co du lieu flights tu ngay hom truoc tro ve truoc.
"""
import argparse, json, os, sys, time, datetime as dt
import requests

API = "https://opensky-network.org/api"
TOKEN_URL = "https://auth.opensky-network.org/auth/realms/opensky-network/protocol/openid-connect/token"
WINDOW = 2 * 3600  # gioi han cua /flights/all


class Client:
    def __init__(self, cid, secret):
        self.cid, self.secret = cid, secret
        self.token, self.exp = None, 0
        self.s = requests.Session()

    def headers(self):
        if not self.cid:
            return {}
        if time.time() > self.exp - 120:
            r = self.s.post(TOKEN_URL, data={"grant_type": "client_credentials",
                                             "client_id": self.cid, "client_secret": self.secret}, timeout=30)
            r.raise_for_status()
            j = r.json()
            self.token, self.exp = j["access_token"], time.time() + j.get("expires_in", 1800)
            print("  [auth] da lay token moi")
        return {"Authorization": f"Bearer {self.token}"}

    def get(self, path, params, retries=5):
        for k in range(retries):
            try:
                r = self.s.get(API + path, params=params, headers=self.headers(), timeout=120)
            except requests.RequestException as e:
                print(f"  loi mang: {e}; thu lai sau {2**k*5}s"); time.sleep(2**k * 5); continue
            if r.status_code == 200:
                return r.json(), r.headers
            if r.status_code == 404:          # khong co chuyen bay trong cua so
                return [], r.headers
            if r.status_code == 429:          # het credit
                wait = r.headers.get("X-Rate-Limit-Retry-After-Seconds")
                print(f"  HET HAN MUC API (429). Chay lai sau {wait or '?'} giay; du lieu da tai van duoc giu.")
                sys.exit(2)
            if r.status_code in (401, 403):
                print(f"  bi tu choi ({r.status_code}): kiem tra client_id/secret."); sys.exit(1)
            print(f"  HTTP {r.status_code}; thu lai sau {2**k*5}s"); time.sleep(2**k * 5)
        raise RuntimeError("Qua so lan thu lai")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--client-id", default=os.getenv("OPENSKY_CLIENT_ID"))
    ap.add_argument("--client-secret", default=os.getenv("OPENSKY_CLIENT_SECRET"))
    ap.add_argument("--test", action="store_true", help="Chay thu: lay 1 khung 2 gio, in 3 ban ghi mau, khong luu file")
    ap.add_argument("--start", required=True, help="Ngay bat dau (UTC), YYYY-MM-DD")
    ap.add_argument("--days", type=int, default=3)
    ap.add_argument("--out", default="raw")
    ap.add_argument("--sleep", type=float, default=1.0, help="Nghi giua 2 request (lich su voi may chu)")
    a = ap.parse_args()
    # Tu doc credentials.json (tai tu trang Account cua OpenSky) neu dat cung thu muc
    if not a.client_id and os.path.exists("credentials.json"):
        cr = json.load(open("credentials.json", encoding="utf-8-sig"))
        a.client_id = cr.get("clientId") or cr.get("client_id")
        a.client_secret = cr.get("clientSecret") or cr.get("client_secret")
        print("Da doc khoa API tu credentials.json, client id:", a.client_id)
    if not a.client_id:
        print("CANH BAO: khong co khoa API -> chay an danh, han muc rat thap.")
    os.makedirs(a.out, exist_ok=True)
    c = Client(a.client_id, a.client_secret)
    t0 = int(dt.datetime.strptime(a.start, "%Y-%m-%d").replace(tzinfo=dt.timezone.utc).timestamp())
    if a.test:
        print("CHAY THU: lay chuyen bay tu 00:00 den 02:00 UTC ngay", a.start)
        data, h = c.get("/flights/all", {"begin": t0, "end": t0 + WINDOW})
        print(f"OK! Nhan duoc {len(data)} ban ghi. Credit con lai: {h.get('X-Rate-Limit-Remaining', '?')}")
        for r in data[:3]:
            print(json.dumps(r, ensure_ascii=False))
        print("Ket noi thanh cong. Bo tham so --test de cao that.")
        return
    total, log = 0, []
    for i in range(a.days * 24 * 3600 // WINDOW):
        b = t0 + i * WINDOW; e = b + WINDOW
        fn = os.path.join(a.out, f"flights_{b}.json")
        tag = dt.datetime.fromtimestamp(b, dt.timezone.utc).strftime("%Y-%m-%d %H:%M")
        if os.path.exists(fn):
            n = len(json.load(open(fn, encoding="utf-8"))); total += n
            print(f"{tag}  da co ({n} ban ghi)"); continue
        data, h = c.get("/flights/all", {"begin": b, "end": e})
        json.dump(data, open(fn, "w", encoding="utf-8"))
        total += len(data)
        left = h.get("X-Rate-Limit-Remaining", "?")
        print(f"{tag}  +{len(data):6d} ban ghi | tong {total:7d} | credit con lai {left}")
        log.append({"window_begin": b, "records": len(data), "fetched_at": int(time.time())})
        time.sleep(a.sleep)
    with open(os.path.join(a.out, "crawl_log.json"), "a", encoding="utf-8") as f:
        f.write(json.dumps({"start": a.start, "days": a.days, "windows": log}) + "\n")
    print(f"\nXONG. Tong {total} ban ghi thô trong thu muc {a.out}/")

    # Bang tra cuu san bay (chi dung de gan toa do/quoc gia cho ma ICAO)
    for name in ["airports.csv", "countries.csv"]:
        p = os.path.join(a.out, name)
        if not os.path.exists(p):
            url = "https://davidmegginson.github.io/ourairports-data/" + name
            print("Tai bang tra cuu", url)
            open(p, "wb").write(requests.get(url, timeout=120).content)


if __name__ == "__main__":
    main()
