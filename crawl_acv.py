"""
Cao LICH BAY NOI DIA VIET NAM tu trang chinh thuc cua Tong cong ty Cang hang khong Viet Nam (ACV)
  Trang: https://acv.vn/vi/<ma san bay>/chuyen-bay
  API ma trang web dung: POST https://acv.vn/api/proxy
      {"url": "/api/flights/search", "method": "POST",
       "body": {"flightDate": "YYYY-MM-DD", "pageIndex": 1, "pageSize": 15, "langCode": "vi",
                "departureStation": "SGN", "type": "departure"}}

Buoc 1 - KIEM TRA (bat buoc chay truoc, gui ket qua cho Claude):
    python crawl_acv.py --probe
Buoc 2 - CAO: API chi cho lay HOM QUA, HOM NAY, NGAY MAI (ngay cu hon tra ve 404)
  -> phai chay MOI NGAY (dat lich tu dong trong Task Scheduler, xem HUONG_DAN_ACV.txt).
    python crawl_acv.py                        # mac dinh: hom qua + hom nay, 22 san bay, ca di va den
    python crawl_acv.py --dates 2026-11-13,2026-11-14
Ket qua kiem tra (--probe, 14/11/2026): pageSize 100 hoat dong; chuyen den dung tham so arrivalStation;
truong du lieu: gioKhoiHanh, gioHaCanh, route ("Ho Chi Minh - Phu Quoc"), soHieuChuyenBay, hangBay,
nhaGa, gate, belt, trangThai, nhaGaDi, nhaGaDen, orderSOBT_Time, orderSIBT_Time.
Du lieu JSON tho luu nguyen van: raw_acv/<ngay bay>/<SAN_BAY>_<departure|arrival>_p<trang>_lay<ngay cao>.json
(cung mot ngay bay duoc cao 2 lan: hom do va hom sau -> ban sau co trang thai cuoi cung; khi lam sach giu ban moi nhat)
Lich su: nghi --sleep giay giua 2 lan goi; khong gui cookie; da co file thi bo qua (chay lai duoc).
"""
import argparse, datetime as dt, json, os, sys, time
import requests

PROXY = "https://acv.vn/api/proxy"
# 22 cang hang khong do ACV quan ly co chuyen bay thuong le (ma IATA)
AIRPORTS = ["SGN", "HAN", "DAD", "CXR", "PQC", "HPH", "VII", "HUI", "VCA", "DLI", "BMV", "UIH",
            "THD", "VDH", "PXU", "TBB", "VCL", "VCS", "CAH", "DIN", "VKG", "VDO"]
HEADERS = {"Content-Type": "application/json", "Accept": "application/json",
           "User-Agent": "Mozilla/5.0 (SNA student project; academic crawler)", "Origin": "https://acv.vn"}


def call(session, body, airport, retries=4):
    payload = {"url": "/api/flights/search", "method": "POST", "body": body}
    h = dict(HEADERS, Referer=f"https://acv.vn/vi/{airport.lower()}/chuyen-bay")
    for k in range(retries):
        try:
            r = session.post(PROXY, json=payload, headers=h, timeout=60)
            if r.status_code == 200:
                return r.json()
            if r.status_code == 404:          # ngay ngoai pham vi API cho phep -> khong co du lieu
                return {"success": False, "statusCode": 404, "data": []}
            print(f"   HTTP {r.status_code}; thu lai sau {5 * 2 ** k}s")
        except (requests.RequestException, ValueError) as e:
            print(f"   loi: {e}; thu lai sau {5 * 2 ** k}s")
        time.sleep(5 * 2 ** k)
    return None


def find_rows(obj):
    """Tim danh sach chuyen bay (list cac dict) nam o dau do trong JSON tra ve."""
    if isinstance(obj, list) and obj and all(isinstance(x, dict) for x in obj):
        return obj
    if isinstance(obj, dict):
        for v in obj.values():
            r = find_rows(v)
            if r is not None:
                return r
    if isinstance(obj, list):
        for v in obj:
            r = find_rows(v)
            if r is not None:
                return r
    return None


def body_for(date, airport, kind, page, size, arr_key="arrivalStation"):
    b = {"flightDate": date, "pageIndex": page, "pageSize": size, "langCode": "vi", "type": kind}
    b["departureStation" if kind == "departure" else arr_key] = airport
    return b


def probe(s):
    today = dt.date.today()
    print("== 1. Chuyen di SGN hom nay, trang 1 (giong trang web)")
    j = call(s, body_for(today.isoformat(), "SGN", "departure", 1, 15), "SGN")
    print("Khoa cap 1:", list(j.keys()) if isinstance(j, dict) else type(j))
    print("Phan 'data' (rut gon):", json.dumps(j.get("data") if isinstance(j, dict) else j, ensure_ascii=False)[:600])
    rows = find_rows(j) or []
    print(f"So chuyen trong trang: {len(rows)}")
    if rows:
        print("CHUYEN BAY MAU 1:\n" + json.dumps(rows[0], ensure_ascii=False, indent=1))
        if len(rows) > 1:
            print("CHUYEN BAY MAU 2:\n" + json.dumps(rows[1], ensure_ascii=False, indent=1))
    print("\n== 2. Thu pageSize = 100")
    j = call(s, body_for(today.isoformat(), "SGN", "departure", 1, 100), "SGN")
    print("So chuyen tra ve:", len(find_rows(j) or []))
    print("\n== 3. Thu chuyen DEN SGN voi cac ten tham so khac nhau")
    for key in ["arrivalStation", "departureStation", "station"]:
        b = {"flightDate": today.isoformat(), "pageIndex": 1, "pageSize": 15, "langCode": "vi", "type": "arrival", key: "SGN"}
        j = call(s, b, "SGN")
        rows = find_rows(j) or []
        print(f"   {key:16s}: {len(rows)} chuyen; mau: {json.dumps(rows[0], ensure_ascii=False)[:250] if rows else '-'}")
        time.sleep(1.5)
    print("\n== 4. Thu cac ngay trong qua khu / tuong lai (xem API cho lay bao xa)")
    for d in [1, 2, 7, 30, -1]:
        day = (today - dt.timedelta(days=d)).isoformat()
        j = call(s, body_for(day, "SGN", "departure", 1, 15), "SGN")
        print(f"   {day}: {len(find_rows(j) or [])} chuyen")
        time.sleep(1.5)
    print("\nXONG. Hay copy TOAN BO noi dung tren gui cho Claude.")


def crawl(s, dates, airports, size, sleep, arr_key):
    total = 0
    stamp = dt.date.today().strftime("%Y%m%d")
    for d in dates:
        out = os.path.join("raw_acv", d); os.makedirs(out, exist_ok=True)
        for ap in airports:
            for kind in ["departure", "arrival"]:
                page, n_ap = 1, 0
                while page <= 50:
                    fn = os.path.join(out, f"{ap}_{kind}_p{page}_lay{stamp}.json")
                    if os.path.exists(fn):
                        j = json.load(open(fn, encoding="utf-8"))
                    else:
                        j = call(s, body_for(d, ap, kind, page, size, arr_key), ap)
                        if j is None:
                            print(f"   {d} {ap} {kind}: loi, bo qua"); break
                        json.dump(j, open(fn, "w", encoding="utf-8"), ensure_ascii=False)
                        time.sleep(sleep)
                    rows = find_rows(j) or []
                    n_ap += len(rows)
                    if len(rows) < size:
                        break
                    page += 1
                total += n_ap
                print(f"{d} {ap} {kind:9s} {n_ap:4d} chuyen | tong {total}")
    with open(os.path.join("raw_acv", "crawl_log.txt"), "a", encoding="utf-8") as f:
        f.write(f"{dt.datetime.now().isoformat(timespec='seconds')}  ngay={','.join(dates)}  ban_ghi={total}\n")
    print(f"\nXONG. {total} ban ghi tho trong raw_acv/")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--probe", action="store_true", help="kiem tra cau truc API (chay truoc)")
    ap.add_argument("--dates", default="", help="YYYY-MM-DD,... (mac dinh: hom nay)")
    ap.add_argument("--airports", default=",".join(AIRPORTS))
    ap.add_argument("--page-size", type=int, default=100)
    ap.add_argument("--sleep", type=float, default=1.5)
    ap.add_argument("--arrival-key", default="arrivalStation", help="ten tham so san bay cho chuyen den (xem ket qua --probe)")
    a = ap.parse_args()
    os.chdir(os.path.dirname(os.path.abspath(__file__)))   # luon luu raw_acv/ canh file script (chay theo lich)
    s = requests.Session()
    if a.probe:
        return probe(s)
    today = dt.date.today()
    dates = [x.strip() for x in a.dates.split(",") if x.strip()] or [(today - dt.timedelta(days=1)).isoformat(), today.isoformat()]
    crawl(s, dates, [x.strip().upper() for x in a.airports.split(",") if x.strip()], a.page_size, a.sleep, a.arrival_key)


if __name__ == "__main__":
    main()
