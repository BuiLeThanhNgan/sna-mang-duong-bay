"""
Đóng gói các bộ dữ liệu đã phân tích vào ứng dụng (data/datasets/<key>/).

Mỗi bộ cần 6 file do analysis.py / analysis_core.py sinh ra:
    nodes.csv, edges_weighted.csv, airport_metrics.csv, results.json,
    cleaning_log.json, flights_clean.csv
và một file dataset.json (tên hiển thị, nhóm, mô tả, tên cộng đồng).

Ví dụ (chạy ở thư mục gốc dự án SNA_DoAn_OpenSky):
    python skynet_app/tools/build_datasets.py \
        --world out --vn out_acv --seasons out_season --airports raw/airports.csv
Bỏ tham số nào thì bộ đó giữ nguyên.
"""
import argparse
import json
import shutil
from collections import Counter
from pathlib import Path

import pandas as pd

APP = Path(__file__).resolve().parent.parent
DST = APP / "data" / "datasets"
FILES = ["nodes.csv", "edges_weighted.csv", "airport_metrics.csv", "results.json",
         "cleaning_log.json", "flights_clean.csv"]
SEASON_VI = {1: "Đông", 2: "Đông", 3: "Xuân", 4: "Xuân", 5: "Xuân", 6: "Hè", 7: "Hè", 8: "Hè",
             9: "Thu", 10: "Thu", 11: "Thu", 12: "Đông"}
CONTINENT_VI = {"NA": "Bắc Mỹ", "SA": "Nam Mỹ", "EU": "Châu Âu", "AS": "Châu Á",
                "OC": "Châu Đại Dương", "AF": "Châu Phi", "AN": "Nam Cực"}
COUNTRY_VI = {"United States": "Mỹ", "Canada": "Canada", "Japan": "Nhật Bản", "Australia": "Úc",
              "Brazil": "Brazil", "Mexico": "Mexico", "China": "Trung Quốc", "India": "Ấn Độ",
              "Portugal": "Bồ Đào Nha", "Spain": "Tây Ban Nha", "Norway": "Na Uy", "Greece": "Hy Lạp",
              "New Zealand": "New Zealand", "Indonesia": "Indonesia", "Philippines": "Philippines",
              "United Kingdom": "Anh", "Italy": "Ý", "France": "Pháp", "Germany": "Đức",
              "Türkiye": "Thổ Nhĩ Kỳ", "Turkey": "Thổ Nhĩ Kỳ", "Colombia": "Colombia",
              "Argentina": "Argentina", "Chile": "Chile", "Russia": "Nga", "Viet Nam": "Việt Nam"}
# Tên cộng đồng mạng nội địa Việt Nam: đặt theo sân bay hub của cụm
VN_REGION = {"HAN": "Cụm Hà Nội (miền Bắc)", "SGN": "Cụm TP.HCM (miền Nam)", "DAD": "Cụm Đà Nẵng (miền Trung)"}


def community_names(src: Path, continent: dict, vn=False) -> dict:
    """Tự đặt tên cộng đồng từ thành phần quốc gia / châu lục và hub lớn nhất."""
    m = pd.read_csv(src / "airport_metrics.csv", keep_default_na=False, na_values=[""])
    names, used = {}, Counter()
    for cid, grp in m[m.community >= 0].groupby("community"):
        hubs = list(grp.sort_values("degree", ascending=False).iata.head(2))
        if vn:
            base = next((VN_REGION[h] for h in hubs if h in VN_REGION), f"Cụm {hubs[0]}")
        else:
            cnt = grp.country.value_counts()
            top, share = cnt.index[0], cnt.iloc[0] / len(grp)
            if share >= 0.6:
                base = COUNTRY_VI.get(top, top)
            else:
                cont = Counter(continent.get(i, "") for i in grp.id).most_common(1)[0][0]
                base = CONTINENT_VI.get(cont, "Liên vùng")
        used[base] += 1
        names[int(cid)] = f"{base} · {'/'.join(hubs)}"
    return names


def intl_names(src: Path) -> dict:
    """Ten cong dong cho mang Viet Nam mo rong: theo san bay Viet Nam dan dau va cac nuoc chiem nhieu nhat."""
    m = pd.read_csv(src / "airport_metrics.csv", keep_default_na=False, na_values=[""])
    vi = {"China": "Trung Quốc", "India": "Ấn Độ", "Japan": "Nhật", "Russia": "Nga", "South Korea": "Hàn Quốc",
          "Kazakhstan": "Kazakhstan", "Malaysia": "Malaysia", "Australia": "Úc", "Cambodia": "Campuchia",
          "Thailand": "Thái Lan", "Taiwan": "Đài Loan", "Germany": "Đức", "Singapore": "Singapore"}
    names = {}
    for cid, g in m[m.community >= 0].groupby("community"):
        vn = list(g[g.country == "Viet Nam"].sort_values("degree", ascending=False).iata.head(3))
        fo = [vi.get(c, c) for c in g[g.country != "Viet Nam"].country.value_counts().index[:2]]
        head = "Cửa ngõ Hà Nội" if vn and vn[0] == "HAN" else "Cửa ngõ TP.HCM" if vn and vn[0] == "SGN" else \
            ("Cụm du lịch biển " + "/".join(vn)) if vn else "Cụm nước ngoài"
        names[int(cid)] = f"{head} · {', '.join(fo)}"
    return names


def install(key, src: Path, meta: dict, continent: dict, vn=False):
    out = DST / key
    out.mkdir(parents=True, exist_ok=True)
    for f in FILES:
        shutil.copy2(src / f, out / f)
    meta = {"key": key, **meta}
    if "community_names" not in meta:
        meta["community_names"] = community_names(src, continent, vn)
    json.dump(meta, open(out / "dataset.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    r = json.load(open(src / "results.json", encoding="utf-8"))
    print(f"  {key:14s} {r['nodes']:5d} sân bay {r['undirected_edges']:6d} tuyến  <- {src}")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--world", help="thư mục kết quả mạng toàn cầu (out/)")
    p.add_argument("--vn", help="thư mục kết quả ACV (out_acv/)")
    p.add_argument("--seasons", help="thư mục out_season/ (chạy analyze_seasonal.py --full)")
    p.add_argument("--vn-intl", help="thu muc out_acv_intl/ (process_acv_intl.py): mang Viet Nam noi dia + quoc te")
    p.add_argument("--vn-daily", help="thư mục out_acv_daily/ (analyze_acv_daily.py): so sánh ngày thường – cuối tuần")
    p.add_argument("--crawl-log", default="raw_acv/crawl_log.txt", help="nhật ký cào ACV (lấy ngày cào đầu/cuối)")
    p.add_argument("--airports", default="raw/airports.csv")
    a = p.parse_args()
    continent = {}
    if a.world or a.seasons:                     # chỉ cần bảng châu lục khi đặt tên cộng đồng mạng toàn cầu
        ap = pd.read_csv(a.airports, keep_default_na=False, na_values=[""], low_memory=False,
                         usecols=["ident", "continent"])
        continent = dict(zip(ap.ident, ap.continent))
    DST.mkdir(parents=True, exist_ok=True)

    if a.world:
        install("world", Path(a.world), {
            "label": "Toàn cầu · 08–10/10/2026", "short": "Toàn cầu", "group": "Mạng chính", "order": 0,
            "source": "OpenSky Network", "scope": "world", "featured": ["HAN", "JFK"],
            "crawl_text": "12/10/2026", "api": "OpenSky REST /flights/all + /departure",
            "days": 3, "period_text": "08–10/10/2026",
            "desc": "Mạng chính của đồ án: 3 ngày dữ liệu OpenSky (/flights/all + /flights/departure của 87 hub).",
            "community_names": {0: "Châu Âu", 1: "Mỹ – miền Đông & Trung", 2: "Mỹ – miền Tây",
                                3: "Châu Á – Trung Đông", 4: "Canada", 5: "Úc – New Zealand",
                                6: "Mỹ Latinh", 7: "Bồ Đào Nha (nội địa)"}}, continent)
    acv_crawl = {}
    if Path(a.crawl_log).exists():
        ts = [l[:10] for l in open(a.crawl_log, encoding="utf-8") if l[:4].isdigit()]
        if ts:
            fmt = lambda d: f"{d[8:10]}/{d[5:7]}"
            acv_crawl = {"crawl_text": f"{fmt(ts[0])}–{fmt(ts[-1])}/{ts[-1][:4]}, 8:00 hằng ngày",
                         "api": "ACV POST acv.vn/api/proxy"}
    if a.vn:
        vs = Path(a.vn) / "vn_summary.json"
        vsum = json.load(open(vs, encoding="utf-8")) if vs.exists() else {}
        days = (vsum.get("analysed_days") or vsum["flight_days"] if vsum
                else sorted({str(x)[:10] for x in pd.read_csv(Path(a.vn) / "flights_clean.csv").ngay}))
        allday = pd.date_range(days[0], days[-1]).strftime("%Y-%m-%d")
        missing = [d for d in allday if d not in days]
        install("vn", Path(a.vn), {
            "label": f"Nội địa Việt Nam · {days[0][8:10]}/{days[0][5:7]}–{days[-1][8:10]}/{days[-1][5:7]}",
            "short": "Nội địa VN", "group": "Mạng nội địa", "order": 1, "source": "ACV (acv.vn)", "scope": "vn", **acv_crawl,
            "featured": ["HAN", "SGN"], "days": len(days),
            "missing": [f"{d[8:10]}/{d[5:7]}" for d in missing],
            "period_text": f"{days[0][8:10]}–{days[-1][8:10]}/{days[-1][5:7]}/{days[-1][:4]}",
            "desc": (f"Lịch bay chính thức của 22 cảng hàng không ACV, {len(days)} ngày đầy đủ; chỉ giữ chuyến nội địa."
                     + (" Thiếu ngày " + ", ".join(f"{d[8:10]}/{d[5:7]}" for d in missing) + " (máy không chạy lịch cào)." if missing else "")),
        }, continent, vn=True)
        if vs.exists():
            shutil.copy2(vs, DST / "vn" / "vn_summary.json")
    if a.vn_intl:
        g = json.load(open(Path(a.vn_intl) / "gateways.json", encoding="utf-8"))
        d = g["days"]
        install("vnintl", Path(a.vn_intl), {
            "label": f"Việt Nam – quốc tế · {d[0][8:10]}/{d[0][5:7]}–{d[-1][8:10]}/{d[-1][5:7]}",
            "short": "VN – quốc tế", "group": "Mạng nội địa", "order": 2, "source": "ACV (acv.vn)", "scope": "vnintl", **acv_crawl,
            "featured": ["HAN", "ICN"], "days": len(d), "period_text": f"{d[0][8:10]}–{d[-1][8:10]}/{d[-1][5:7]}/{d[-1][:4]}",
            "desc": f"Lịch bay ACV {len(d)} ngày: chuyến nội địa + chuyến quốc tế ({g['foreign_airports']} sân bay nước ngoài).",
            "community_names": intl_names(Path(a.vn_intl)),
        }, continent, vn=True)
        shutil.copy2(Path(a.vn_intl) / "gateways.json", DST / "vnintl" / "gateways.json")
    if a.seasons:
        root = Path(a.seasons)
        dirs = sorted(x for x in root.iterdir() if x.is_dir() and (x / "results.json").exists())
        monthly = len(dirs) > 4                      # > 4 dot: goi theo thang
        grp_name = "Theo tháng (toàn cầu, 1 ngày)" if monthly else "Theo mùa (toàn cầu, 1 ngày)"
        for old in DST.glob("s20*"):                 # xoa bo dot cu de khong sot dot da bo
            shutil.rmtree(old)
        for i, d in enumerate(dirs):
            mo = int(d.name[5:7])
            install(f"s{d.name}", d, {
                "label": (f"Tháng {mo} · mùa {SEASON_VI[mo].lower()} ({d.name[8:10]}/{d.name[5:7]}/{d.name[:4]})" if monthly
                          else f"Mùa {SEASON_VI[mo]} · {d.name[8:10]}/{d.name[5:7]}/{d.name[:4]}"),
                "short": f"T{mo} · {SEASON_VI[mo]}" if monthly else f"{SEASON_VI[mo]} {d.name[5:7]}/{d.name[2:4]}",
                "group": grp_name,
                "order": 10 + i, "source": "OpenSky Network", "scope": "world", "season": SEASON_VI[mo],
                "date": d.name, "featured": ["ORD", "AMS"], "days": 1,
                "crawl_text": "14/11/2026", "api": "OpenSky REST /flights/all",
                "period_text": f"{d.name[8:10]}/{d.name[5:7]}/{d.name[:4]}",
                "desc": f"Một ngày đại diện mùa {SEASON_VI[mo].lower()} ({d.name}): /flights/all 12 khung 2 giờ + 20 hub.",
            }, continent)
        cmp_dir = APP / "data" / "compare"
        cmp_dir.mkdir(parents=True, exist_ok=True)
        for f in ["season_compare.json", "season_summary.csv", "monthly_summary.json"]:
            if (root / f).exists():
                shutil.copy2(root / f, cmp_dir / f)
    if a.vn_daily:
        cmp_dir = APP / "data" / "compare"
        cmp_dir.mkdir(parents=True, exist_ok=True)
        for f in ["weekday_weekend.json", "daily_summary.csv"]:
            shutil.copy2(Path(a.vn_daily) / f, cmp_dir / f"vn_{f}")
        print("  vn_daily       <-", a.vn_daily)
    print("Xong ->", DST)


if __name__ == "__main__":
    main()
