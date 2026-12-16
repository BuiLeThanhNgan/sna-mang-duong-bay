"""
LAM SACH + PHAN TICH MANG DUONG BAY NOI DIA VIET NAM tu du lieu ACV (raw_acv/, do crawl_acv.py cao).

Chay:  python process_acv.py
Ket qua: out_acv/
  flights_clean.csv, nodes.csv, edges_weighted.csv, cleaning_log.json   (du lieu sach)
  airport_metrics.csv, results.json, network.gexf, fig_*.png            (phan tich day du nhu do an chinh)
  vn_summary.json, fig_vn_routes.png, fig_vn_airlines.png               (thong ke rieng cho Viet Nam)
Can file analysis_core.py (trong goi SNA_MoRong) cung thu muc.
"""
import glob, json, os, re, unicodedata
from collections import Counter
import pandas as pd

# 22 cang hang khong ACV: IATA, ICAO, ten, thanh pho, vi do, kinh do  (nguon: OurAirports)
VN_AIRPORTS = [
    ("SGN", "VVTS", "Tan Son Nhat International Airport", "Hồ Chí Minh", 10.8188, 106.652),
    ("HAN", "VVNB", "Noi Bai International Airport", "Hà Nội", 21.2212, 105.807),
    ("DAD", "VVDN", "Da Nang International Airport", "Đà Nẵng", 16.0439, 108.199),
    ("CXR", "VVCR", "Cam Ranh International Airport", "Nha Trang", 11.9982, 109.219),
    ("PQC", "VVPQ", "Phu Quoc International Airport", "Phú Quốc", 10.1698, 103.9935),
    ("HPH", "VVCI", "Cat Bi International Airport", "Hải Phòng", 20.8174, 106.7243),
    ("VII", "VVVH", "Vinh Airport", "Vinh", 18.7376, 105.671),
    ("HUI", "VVPB", "Phu Bai International Airport", "Huế", 16.4006, 107.7041),
    ("VCA", "VVCT", "Can Tho International Airport", "Cần Thơ", 10.0834, 105.7094),
    ("DLI", "VVDL", "Lien Khuong Airport", "Đà Lạt", 11.7506, 108.367),
    ("BMV", "VVBM", "Buon Ma Thuot Airport", "Buôn Ma Thuột", 12.6683, 108.12),
    ("UIH", "VVPC", "Phu Cat Airport", "Quy Nhơn", 13.955, 109.042),
    ("THD", "VVTX", "Tho Xuan Airport", "Thanh Hóa", 19.9017, 105.4678),
    ("VDH", "VVDH", "Dong Hoi Airport", "Đồng Hới", 17.515, 106.5906),
    ("PXU", "VVPK", "Pleiku Airport", "Pleiku", 14.0045, 108.017),
    ("TBB", "VVTH", "Dong Tac Airport", "Tuy Hòa", 13.0496, 109.334),
    ("VCL", "VVCA", "Chu Lai Airport", "Chu Lai", 15.4033, 108.706),
    ("VCS", "VVCS", "Con Dao Airport", "Côn Đảo", 8.7318, 106.633),
    ("CAH", "VVCM", "Ca Mau Airport", "Cà Mau", 9.1777, 105.1778),
    ("DIN", "VVDB", "Dien Bien Phu Airport", "Điện Biên", 21.3975, 103.008),
    ("VKG", "VVRG", "Rach Gia Airport", "Rạch Giá", 9.958, 105.1324),
    ("VDO", "VVVD", "Van Don International Airport", "Vân Đồn", 21.1207, 107.4154),
]
ALIASES = {  # cac cach viet ten thanh pho thuong gap -> IATA (so khop sau khi bo dau, chu thuong)
    "SGN": ["ho chi minh", "tp ho chi minh", "tp. ho chi minh", "sai gon", "tan son nhat"],
    "HAN": ["ha noi", "noi bai"], "DAD": ["da nang"], "CXR": ["nha trang", "cam ranh", "khanh hoa"],
    "PQC": ["phu quoc"], "HPH": ["hai phong"], "VII": ["vinh", "nghe an"], "HUI": ["hue", "thua thien hue", "phu bai"],
    "VCA": ["can tho"], "DLI": ["da lat", "lam dong", "lien khuong"], "BMV": ["buon ma thuot", "buon me thuot", "dak lak"],
    "UIH": ["quy nhon", "phu cat", "binh dinh"], "THD": ["thanh hoa", "tho xuan"], "VDH": ["dong hoi", "quang binh"],
    "PXU": ["pleiku", "gia lai"], "TBB": ["tuy hoa", "phu yen"], "VCL": ["chu lai", "quang nam"], "VCS": ["con dao"],
    "CAH": ["ca mau"], "DIN": ["dien bien", "dien bien phu"], "VKG": ["rach gia", "kien giang"], "VDO": ["van don", "quang ninh"],
}
AIRLINES = {"VN": "Vietnam Airlines", "VJ": "Vietjet Air", "QH": "Bamboo Airways", "VU": "Vietravel Airlines",
            "BL": "Pacific Airlines", "0V": "VASCO"}


def norm(s):
    s = unicodedata.normalize("NFD", str(s)).encode("ascii", "ignore").decode().lower()
    return re.sub(r"\s+", " ", s.replace("đ", "d")).strip(" .")


def load_raw():
    rows = []
    for f in glob.glob("raw_acv/*/*.json"):
        m = re.search(r"([0-9]{4}-[0-9]{2}-[0-9]{2})[\\/]+([A-Z]{3})_(departure|arrival)_p(\d+)(?:_lay(\d{8}))?\.json$", f)
        if not m:
            continue
        try:
            j = json.load(open(f, encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            continue
        data = j.get("data") if isinstance(j, dict) else j
        for r in data or []:
            if isinstance(r, dict):
                rows.append({**r, "ngay_bay": m.group(1), "san_bay": m.group(2), "loai": m.group(3),
                             "lay_ngay": m.group(5) or "00000000"})
    return pd.DataFrame(rows)


def main():
    raw = load_raw()
    if raw.empty:
        raise SystemExit("Chua co du lieu trong raw_acv/. Chay crawl_acv.py truoc.")
    raw_n = len(raw)
    print(f"Doc {raw_n} ban ghi tho, {raw.ngay_bay.nunique()} ngay bay, {raw.san_bay.nunique()} san bay")
    log = []
    def step(name, before, after, note=""):
        log.append({"step": name, "before": int(before), "removed": int(before - after), "after": int(after), "note": note})
        print(f"  {name:<62} {before:>7} -> {after:>7}")

    df = raw.copy()
    for c in ["soHieuChuyenBay", "route", "hangBay", "trangThai"]:
        df[c] = df.get(c, pd.Series(dtype=str)).fillna("").astype(str).str.strip()
    # so hieu: bo khoang trang va ky tu thua (vd "VJ281." -> "VJ281")
    df["fn"] = df.soHieuChuyenBay.str.upper().str.replace(r"[^A-Z0-9]", "", regex=True)
    df["t_di"] = pd.to_datetime(df.get("orderSOBT_Time"), errors="coerce")
    df["t_den"] = pd.to_datetime(df.get("orderSIBT_Time"), errors="coerce")
    # Luu y: API tra ca chuyen di lan chuyen den trong cung mot danh sach; ban ghi co orderSOBT la ban ghi
    # phia san bay di, co orderSIBT la phia san bay den -> khong dua vao ten file de phan biet di/den.

    # 1. Loai trung lap do cao lap lai (moi ngay bay duoc cao 2 lan) -> giu ban moi nhat
    n = len(df)
    df = df.sort_values("lay_ngay").drop_duplicates(subset=["fn", "route", "t_di", "t_den"], keep="last")
    step("1. Loai ban ghi trung (cao lap lai; cung chuyen o 2 san bay)", n, len(df), "moi ngay bay cao 2 lan; giu ban moi nhat")
    # 2. Thieu thong tin
    n = len(df); df = df[(df.fn != "") & df.route.str.contains("-") & (df.t_di.notna() | df.t_den.notna())]
    step("2. Loai ban ghi thieu so hieu / chang bay / gio bay", n, len(df))
    # 3. Chi giu chuyen thuong mai co so hieu IATA hop le (loai chuyen thue, truc thang: 00xxx, CHxxx...)
    n = len(df)
    df = df[df.fn.str.match(r"^(?!00)[A-Z0-9]{2}\d{1,4}[A-Z]?$") & df.hangBay.str.match(r"^[A-Z0-9]{2}$")]
    step("3. Chi giu chuyen thuong mai (so hieu IATA hop le)", n, len(df), "loai 00xxx, CHxxx: chuyen thue chuyen / truc thang")
    df = df.assign(hangBay=df.fn.str[:2])
    # 4. Tach chang bay, anh xa ten thanh pho -> ma san bay, chi giu noi dia
    parts = df.route.str.split(r"\s+[-–]\s+", n=1, expand=True)
    df["tp_di"], df["tp_den"] = parts[0].str.strip(), parts[1].str.strip()
    city2code = {norm(a): code for code, al in ALIASES.items() for a in al}
    for code, *_, city, _, _ in VN_AIRPORTS:
        city2code.setdefault(norm(city), code)
        city2code.setdefault(norm(code), code)          # chang bay ghi bang ma IATA
    df["di"] = df.tp_di.map(lambda x: city2code.get(norm(x)))
    df["den"] = df.tp_den.map(lambda x: city2code.get(norm(x)))
    intl = df[df.di.isna() | df.den.isna()]
    intl_routes = Counter(intl.drop_duplicates(["fn", "route", "t_di", "t_den"]).route).most_common(20)
    unmapped = Counter(c for c in pd.concat([intl.tp_di, intl.tp_den]) if norm(c) not in city2code).most_common(12)
    n = len(df); df = df[df.di.notna() & df.den.notna() & (df.di != df.den)]
    step("4. Chi giu chuyen NOI DIA (ca 2 dau la san bay Viet Nam)", n, len(df), f"{len(intl)} ban ghi quoc te tach rieng")
    # 5. Ghep ban ghi phia di + phia den thanh MOT chuyen bay: khoa = so hieu + chang + ngay khoi hanh
    dur = (df.t_den - df.t_di).dt.total_seconds().div(60)
    route_med = dur[dur.between(20, 300)].groupby([df.di, df.den]).median()
    est = df.apply(lambda r: r.t_den - pd.Timedelta(minutes=float(route_med.get((r.di, r.den), 100))) if pd.isna(r.t_di) else r.t_di, axis=1)
    df["ngay_di"] = pd.to_datetime(est).dt.strftime("%Y-%m-%d")
    df["phia"] = (df.t_di.notna().map({True: "D", False: ""}) + df.t_den.notna().map({True: "A", False: ""}))
    df["st"] = df.trangThai.map(norm)
    def merge(g):
        t_di = g.t_di.dropna().min(); t_den = g.t_den.dropna().max()
        st = g.st.tolist()
        da_bay = any(re.search(r"\b(da dong|da cat canh|da ha canh|dang bay)\b", x) for x in st)
        huy = (not da_bay) and any(re.search(r"\b(huy|cancel)", x) for x in st)
        return pd.Series({"t_di": t_di, "t_den": t_den, "airline": g.hangBay.iloc[0], "route": g.route.iloc[0],
                          "status": "Đã hủy chuyến" if huy else g.sort_values("lay_ngay").trangThai.iloc[-1],
                          "huy": huy, "phia": "".join(sorted(set("".join(g.phia))))})
    n = len(df)
    flights = df.groupby(["fn", "di", "den", "ngay_di"], sort=False).apply(merge, include_groups=False).reset_index()
    both = int((flights.phia == "AD").sum())
    step("5. Ghep ban ghi phia di + phia den thanh chuyen bay duy nhat", n, len(flights),
         f"{both} chuyen co du lieu ca 2 san bay; {len(flights) - both} chuyen chi co 1 phia")
    # Luu ca chuyen bi huy de phan tich theo ngay (analyze_acv_daily.py)
    os.makedirs("out_acv", exist_ok=True)
    flights.assign(t_di=flights.t_di.astype(str), t_den=flights.t_den.astype(str)).to_csv(
        "out_acv/flights_all.csv", index=False, encoding="utf-8")
    # 6. Loai chuyen bi huy (tinh ti le huy tren chuyen bay noi dia duy nhat)
    cancel_by_airline = flights.groupby("airline").huy.mean().round(4).to_dict()
    cancel_total = float(flights.huy.mean())
    n = len(flights); flights = flights[~flights.huy].copy()
    step("6. Loai chuyen bay bi huy", n, len(flights), f"ti le huy chung {cancel_total:.1%}")
    status_all = df.trangThai.value_counts().to_dict()
    # 7. Chi giu NGAY DAY DU: bo ngay bay chi co vai file (lan cao bi ngat giua chung, vd 18/11) va chuyen
    #    "tran" sang ngay chua cao (vd 12/11, 19/11). Nguong: >= 70% trung vi so chuyen/ngay.
    per_day = flights.groupby("ngay_di").size()
    full_days = sorted(d for d in per_day.index if per_day[d] >= 0.7 * per_day.median())
    # Ngay cao lan cuoi chi duoc lay o dang "hom nay" (chua co trang thai cuoi: huy/da bay) -> chua day du, bo ra.
    try:
        last_crawl = [l[:10] for l in open("raw_acv/crawl_log.txt", encoding="utf-8") if l[:4].isdigit()][-1]
        full_days = [d for d in full_days if d < last_crawl]
    except (OSError, IndexError):
        pass
    n = len(flights); flights = flights[flights.ngay_di.isin(full_days)].copy()
    dropped = {d: int(per_day[d]) for d in per_day.index if d not in full_days}
    step("7. Chi giu ngay bay day du (>= 70% trung vi so chuyen/ngay)", n, len(flights),
         "bo ngay le: " + ", ".join(f"{d} ({v} chuyen)" for d, v in dropped.items()))
    print("  Trang thai (ban ghi):", ", ".join(f"{k}: {v}" for k, v in list(status_all.items())[:8]))
    print("  Ten diem den khong thuoc VN (kiem tra xem co san bay VN nao bi sot):", ", ".join(c for c, _ in unmapped))

    icao = {r[0]: r[1] for r in VN_AIRPORTS}
    flights["t_di"] = pd.to_datetime(flights.t_di).fillna(
        pd.to_datetime(flights.t_den) - pd.Timedelta(minutes=100))
    flights["t_den"] = pd.to_datetime(flights.t_den).fillna(flights.t_di + pd.Timedelta(minutes=100))
    to_utc = lambda s: ((s - pd.Timedelta(hours=7)) - pd.Timestamp("1970-01-01")).dt.total_seconds().astype("int64")
    out = pd.DataFrame({
        "icao24": flights.fn, "callsign": flights.fn,
        "estDepartureAirport": flights.di.map(icao), "estArrivalAirport": flights.den.map(icao),
        "firstSeen": to_utc(flights.t_di), "lastSeen": to_utc(flights.t_den),
        "airline": flights.airline, "status": flights.status, "route": flights.route,
        "ngay": flights.ngay_di, "gio_khoi_hanh": flights.t_di.dt.strftime("%H:%M"),
        "nguon": flights.phia.map({"AD": "ca_2_phia", "D": "chi_phia_di", "A": "chi_phia_den"}),
    })

    nodes = pd.DataFrame([{"id": ic, "iata": ia, "name": nm, "city": ct, "country": "Viet Nam", "lat": la, "lon": lo,
                           "type": "airport"} for ia, ic, nm, ct, la, lo in VN_AIRPORTS])
    used = set(out.estDepartureAirport) | set(out.estArrivalAirport)
    nodes = nodes[nodes.id.isin(used)].reset_index(drop=True)
    edges = out.groupby(["estDepartureAirport", "estArrivalAirport"]).agg(
        weight=("icao24", "size"), airlines=("airline", "nunique")).reset_index()
    edges.columns = ["src_id", "dst_id", "weight", "airlines"]

    from analysis_core import analyze
    period = [out.ngay.min(), out.ngay.max()]
    res = analyze(nodes, edges, out, log, "out_acv", "Nội địa Việt Nam (ACV)", raw_n, period=period)

    # Thong ke rieng cho Viet Nam
    iata = dict(zip(nodes.id, nodes.iata))
    rt = out.assign(a=out.estDepartureAirport.map(iata), b=out.estArrivalAirport.map(iata))
    rt["tuyen"] = rt.apply(lambda r: " – ".join(sorted([r.a, r.b])), axis=1)
    summary = {
        "raw_records": raw_n, "flight_days": sorted(raw.ngay_bay.unique().tolist()), "analysed_days": full_days, "dropped_days": dropped, "domestic_flights": len(out),
        "international_records": int(len(intl)), "unmapped_place_names_top": unmapped, "international_flights_unique": int(intl.drop_duplicates(["fn", "route", "t_di", "t_den"]).shape[0]), "top_international_routes": intl_routes,
        "airline_share": {AIRLINES.get(k, k): int(v) for k, v in out.airline.value_counts().items()},
        "cancel_rate_total": round(cancel_total, 4),
        "cancel_rate_by_airline": {AIRLINES.get(k, k): v for k, v in cancel_by_airline.items()},
        "status_counts_records": status_all,
        "top_routes": rt.tuyen.value_counts().head(15).to_dict(),
        "flights_per_day": out.ngay.value_counts().sort_index().to_dict(),
        "busiest_hours": out.gio_khoi_hanh.str[:2].value_counts().sort_index().to_dict(),
        "source_match": out.nguon.value_counts().to_dict(),
        "cleaning": log,
    }
    json.dump(summary, open("out_acv/vn_summary.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    _vn_figures(out, nodes, edges, summary)
    print(f"\nXONG out_acv/: {res['nodes']} san bay, {res['undirected_edges']} tuyen, {len(out)} chuyen noi dia; "
          f"APL {res['avg_path_length']}, Q {res['modularity_louvain']}")


def _vn_figures(out, nodes, edges, summary):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    info = nodes.set_index("id")
    fig, ax = plt.subplots(figsize=(6.5, 10))
    U = {}
    for s, d, w in edges[["src_id", "dst_id", "weight"]].itertuples(index=False):
        k = tuple(sorted((s, d))); U[k] = U.get(k, 0) + w
    wmax = max(U.values())
    for (a, b), w in sorted(U.items(), key=lambda x: x[1]):
        ax.plot([info.at[a, "lon"], info.at[b, "lon"]], [info.at[a, "lat"], info.at[b, "lat"]],
                color="#c2185b", lw=0.4 + 6 * w / wmax, alpha=0.25 + 0.6 * w / wmax, zorder=1)
    deg = Counter()
    for a, b in U:
        deg[a] += 1; deg[b] += 1
    ax.scatter(info.lon, info.lat, s=[30 + 25 * deg[i] for i in info.index], color="#2a78d6", edgecolors="white", zorder=2)
    for i, r in info.iterrows():
        ax.annotate(r.iata, (r.lon, r.lat), xytext=(5, 3), textcoords="offset points", fontsize=9, fontweight="bold")
    ax.set_aspect(1.05); ax.set_xlabel("Kinh độ"); ax.set_ylabel("Vĩ độ")
    vn = lambda x: f"{x:,}".replace(",", ".")
    ax.set_title(f"Mạng bay nội địa Việt Nam (ACV)\n{len(info)} sân bay, {len(U)} tuyến, {vn(len(out))} chuyến")
    plt.tight_layout(); plt.savefig("out_acv/fig_vn_routes.png", dpi=160); plt.close()
    sh = summary["airline_share"]
    fig, ax = plt.subplots(figsize=(7, 3.5))
    ax.barh(list(sh)[::-1], list(sh.values())[::-1], color="#2a78d6")
    ax.set_xlabel("Số chuyến nội địa"); ax.set_title("Thị phần chuyến bay nội địa theo hãng")
    plt.tight_layout(); plt.savefig("out_acv/fig_vn_airlines.png", dpi=160); plt.close()


if __name__ == "__main__":
    main()
