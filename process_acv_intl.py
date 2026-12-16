"""
MANG HANG KHONG VIET NAM MO RONG (NOI DIA + QUOC TE) tu du lieu ACV, va NOI VAO MANG TOAN CAU (OpenSky).

Chay sau process_acv.py (can raw_acv/, out_acv/flights_clean.csv, raw/airports.csv, out/ hoac du lieu mang toan cau):
    python process_acv_intl.py [--world out]
Ket qua: out_acv_intl/
    flights_intl.csv            chuyen quoc te da lam sach (1 dau Viet Nam, 1 dau nuoc ngoai)
    nodes.csv, edges_weighted.csv, airport_metrics.csv, results.json, network.gexf, fig_*.png
                                mang Viet Nam mo rong (noi dia + quoc te) - phan tich nhu mang chinh
    vn_airports_dom_intl.csv    moi san bay VN: so chuyen noi dia / quoc te, ti le quoc te, so diem den nuoc ngoai
    gateways.json               cua ngo quoc te, vung ket noi, ket qua noi vao mang toan cau
    fig_vn_intl_map.png, fig_vn_dom_intl.png
Luu y: ten thanh pho nuoc ngoai duoc gan voi SAN BAY CHINH cua thanh pho (vd Seoul -> ICN, Tokyo -> NRT).
"""
import argparse, json, os, re
from collections import Counter
import pandas as pd, networkx as nx
from process_acv import load_raw, norm, ALIASES, VN_AIRPORTS

# Ten thanh pho / san bay nuoc ngoai trong truong `route` cua ACV -> ma IATA san bay chinh
CITY_IATA = {
    "Seoul": "ICN", "Bangkok": "BKK", "Singapore": "SIN", "Kuala Lumpur": "KUL", "Hong Kong": "HKG",
    "Taipei": "TPE", "Shanghai": "PVG", "Guangzhou": "CAN", "Tokyo": "NRT", "Manila": "MNL", "Busan": "PUS",
    "Shenzhen": "SZX", "Macau": "MFM", "Siem Reap": "SAI", "Techo": "KTI", "Doha": "DOH", "New Delhi": "DEL",
    "Osaka": "KIX", "Bali (Denpasar)": "DPS", "Kaohsiung": "KHH", "Dubai": "DXB", "Jakarta": "CGK",
    "Mumbai": "BOM", "Kunming Changshui": "KMG", "Beijing": "PEK", "Chengdu": "CTU", "Nagoya": "NGO",
    "Istanbul": "IST", "Nanjing": "NKG", "Xiamen Gaoqi": "XMN", "Vientiane": "VTE", "Paris": "CDG",
    "Moscow": "SVO", "Melbourne": "MEL", "Phuket": "HKT", "Beijing Daxing": "PKX", "Sydney": "SYD",
    "Ahmedabad": "AMD", "Cheongju": "CJJ", "Taichung": "RMQ", "Frankfurt": "FRA", "Qingdao": "TAO",
    "Fukuoka": "FUK", "Yangon": "RGN", "Abu Dhabi": "AUH", "Hangzhou": "HGH", "Penang": "PEN", "Perth": "PER",
    "Anchorage": "ANC", "Luang Prabang": "LPQ", "Kolkata": "CCU", "Cebu": "CEB", "Johor Bahru": "JHB",
    "Chiang Mai": "CNX", "Almaty": "ALA", "Chongqing Jiangbei": "CKG", "London": "LHR", "Munich": "MUC",
    "Jinan": "TNA", "Bengaluru": "BLR", "Guilin": "KWL", "Daegu": "TAE", "Blagoveshchensk": "BQS",
    "Changsha": "CSX", "Wuhan": "WUH", "Novosibirsk": "OVB", "Ezhou Huahu": "EHU", "Copenhagen": "CPH",
    "Vladivostok": "VVO", "Hyderabad": "HYD", "Brisbane": "BNE", "San Francisco": "SFO", "Milan": "MXP",
    "Tashkent": "TAS", "Irkutsk": "IKT", "Guiyang": "KWE", "Kochi": "COK", "Fuzhou": "FOC", "Astana": "NQZ",
    "Clark": "CRK", "Ufa": "UFA", "Novokuznetsk": "NOZ", "Chennai": "MAA", "Khabarovsk": "KHV",
    "Shizuoka": "FSZ", "Enshi": "ENH", "Seletar": "XSP", "Heydar Aliyev": "GYD", "Xi'an": "XIY",
    "Kazan": "KZN", "Jeju": "CJU",
}
OUT = "out_acv_intl"
REGION_VI = {"KR": "Đông Bắc Á", "JP": "Đông Bắc Á", "CN": "Đông Bắc Á", "TW": "Đông Bắc Á", "HK": "Đông Bắc Á",
             "MO": "Đông Bắc Á", "TH": "Đông Nam Á", "SG": "Đông Nam Á", "MY": "Đông Nam Á", "PH": "Đông Nam Á",
             "KH": "Đông Nam Á", "LA": "Đông Nam Á", "ID": "Đông Nam Á", "MM": "Đông Nam Á", "BN": "Đông Nam Á",
             "IN": "Nam Á", "LK": "Nam Á", "BD": "Nam Á", "PK": "Nam Á", "AU": "Châu Đại Dương", "GU": "Châu Đại Dương",
             "MP": "Châu Đại Dương", "PG": "Châu Đại Dương", "QA": "Trung Đông", "AE": "Trung Đông", "BH": "Trung Đông",
             "SA": "Trung Đông", "JO": "Trung Đông", "IL": "Trung Đông", "IR": "Trung Đông", "TR": "Trung Đông",
             "RU": "Nga – Trung Á", "KZ": "Nga – Trung Á", "UZ": "Nga – Trung Á", "AZ": "Nga – Trung Á",
             "GE": "Nga – Trung Á", "TM": "Nga – Trung Á", "KG": "Nga – Trung Á", "MN": "Đông Bắc Á", "BT": "Nam Á",
             "NP": "Nam Á", "MV": "Nam Á", "ET": "Châu Phi", "US": "Bắc Mỹ", "CA": "Bắc Mỹ"}
EUROPE = "BY DE FR GB IT LU DK NL PL CZ NO RO MD AT CH BE ES PT FI SE HU GR IE".split()
REGION_VI.update({c: "Châu Âu" for c in EUROPE})


def main():
    ap_ = argparse.ArgumentParser()
    ap_.add_argument("--world", default="out", help="thu muc ket qua mang toan cau (nodes.csv, edges_weighted.csv, airport_metrics.csv)")
    a = ap_.parse_args()
    os.makedirs(OUT, exist_ok=True)
    apt = pd.read_csv("raw/airports.csv", keep_default_na=False, na_values=[""], low_memory=False)
    apt = apt[apt.iata_code.notna() & (apt.iata_code != "")]
    apt = apt.sort_values("type", key=lambda s: s.map({"large_airport": 0, "medium_airport": 1}).fillna(2))
    by_iata = apt.drop_duplicates("iata_code").set_index("iata_code")

    # ---- 1. Doc va lam sach (giong process_acv.py, buoc 1-3)
    raw = load_raw(); raw_n = len(raw); log = []
    def step(name, before, after, note=""):
        log.append({"step": name, "before": int(before), "removed": int(before - after), "after": int(after), "note": note})
        print(f"  {name:<62} {before:>7} -> {after:>7}")
    df = raw.copy()
    for c in ["soHieuChuyenBay", "route", "hangBay", "trangThai"]:
        df[c] = df.get(c, pd.Series(dtype=str)).fillna("").astype(str).str.strip()
    df["fn"] = df.soHieuChuyenBay.str.upper().str.replace(r"[^A-Z0-9]", "", regex=True)
    df["t_di"] = pd.to_datetime(df.get("orderSOBT_Time"), errors="coerce")
    df["t_den"] = pd.to_datetime(df.get("orderSIBT_Time"), errors="coerce")
    n = len(df); df = df.sort_values("lay_ngay").drop_duplicates(subset=["fn", "route", "t_di", "t_den"], keep="last")
    step("1. Loai ban ghi trung (cao lap lai)", n, len(df))
    n = len(df); df = df[(df.fn != "") & df.route.str.contains("-") & (df.t_di.notna() | df.t_den.notna())]
    step("2. Loai ban ghi thieu so hieu / chang bay / gio bay", n, len(df))
    n = len(df); df = df[df.fn.str.match(r"^(?!00)[A-Z0-9]{2}\d{1,4}[A-Z]?$") & df.hangBay.str.match(r"^[A-Z0-9]{2}$")]
    step("3. Chi giu chuyen thuong mai (so hieu IATA hop le)", n, len(df))
    df = df.assign(hangBay=df.fn.str[:2])

    # ---- 2. Anh xa 2 dau chang bay: san bay VN (22 cang ACV) hoac san bay nuoc ngoai
    vn = {norm(al): code for code, als in ALIASES.items() for al in als}
    for code, *_, city, _, _ in VN_AIRPORTS:
        vn.setdefault(norm(city), code); vn.setdefault(norm(code), code)
    vn_codes = {r[0] for r in VN_AIRPORTS}
    foreign = {norm(k): v for k, v in CITY_IATA.items()}
    def to_code(x):
        k = norm(x)
        if k in vn: return vn[k]
        if k in foreign: return foreign[k]
        x = x.strip().upper()
        return x if re.fullmatch(r"[A-Z]{3}", x) and x in by_iata.index else None
    parts = df.route.str.split(r"\s+[-–]\s+", n=1, expand=True)
    df["di"] = parts[0].fillna("").map(to_code); df["den"] = parts[1].fillna("").map(to_code)
    unknown = Counter(x for x, c in zip(pd.concat([parts[0], parts[1]]), pd.concat([df.di, df.den])) if c is None)
    n = len(df); df = df[df.di.notna() & df.den.notna() & (df.di != df.den)]
    step("4. Anh xa 2 dau chang bay ra ma san bay", n, len(df), "khong nhan ra: " + ", ".join(f"{k} ({v})" for k, v in unknown.most_common(6)))
    df["dom"] = df.di.isin(vn_codes) & df.den.isin(vn_codes)
    n = len(df); df = df[~df.dom & (df.di.isin(vn_codes) | df.den.isin(vn_codes))].copy()
    step("5. Chi giu chuyen QUOC TE (1 dau VN, 1 dau nuoc ngoai)", n, len(df), "chuyen noi dia lay tu out_acv/")

    # ---- 3. Ghep: chuyen quoc te chi co ban ghi o phia san bay Viet Nam; khoa = so hieu + chang + ngay (gio VN)
    df["t_vn"] = df.t_di.where(df.di.isin(vn_codes), df.t_den)
    df = df[df.t_vn.notna()]
    df["ngay"] = df.t_vn.dt.strftime("%Y-%m-%d")
    df["st"] = df.trangThai.map(norm)
    g = df.sort_values("lay_ngay").groupby(["fn", "di", "den", "ngay"], sort=False)
    fl = g.agg(airline=("hangBay", "first"), t_vn=("t_vn", "first"), status=("trangThai", "last"),
               sts=("st", lambda s: " | ".join(s))).reset_index()
    da_bay = fl.sts.str.contains(r"\b(?:da dong|da cat canh|da ha canh|dang bay)\b")
    fl["huy"] = ~da_bay & fl.sts.str.contains(r"\b(?:huy|cancel)")
    n = len(df); step("6. Gop thanh chuyen bay duy nhat", n, len(fl))
    cancel = float(fl.huy.mean())
    dom = pd.read_csv("out_acv/flights_clean.csv")
    days = sorted(dom.ngay.unique())                       # cung tap ngay day du voi mang noi dia
    n = len(fl); fl = fl[~fl.huy & fl.ngay.isin(days)].copy()
    step("7. Bo chuyen huy (%.1f%%) va ngay khong day du" % (cancel * 100), n, len(fl))
    fl.drop(columns=["sts"]).to_csv(f"{OUT}/flights_intl.csv", index=False, encoding="utf-8")

    # ---- 4. Mang Viet Nam mo rong = noi dia (out_acv) + quoc te
    icao_vn = {r[1]: r[0] for r in VN_AIRPORTS}
    d2 = pd.DataFrame({"di": dom.estDepartureAirport.map(icao_vn), "den": dom.estArrivalAirport.map(icao_vn),
                       "airline": dom.airline, "ngay": dom.ngay, "loai": "noi_dia"})
    i2 = fl[["di", "den", "airline", "ngay"]].assign(loai="quoc_te")
    allf = pd.concat([d2, i2], ignore_index=True)
    used = sorted(set(allf.di) | set(allf.den))
    vn_info = {r[0]: r for r in VN_AIRPORTS}
    rows = []
    for c in used:
        if c in vn_info:
            ia, ic, nm, ct, la, lo = vn_info[c]
            rows.append(dict(id=ia, iata=ia, name=nm, city=ct, country="Viet Nam", iso="VN", lat=la, lon=lo, type="airport"))
        else:
            r = by_iata.loc[c]
            rows.append(dict(id=c, iata=c, name=r["name"], city=r.municipality if isinstance(r.municipality, str) else r["name"],
                             country=r.iso_country, iso=r.iso_country, lat=r.latitude_deg, lon=r.longitude_deg, type=r.type))
    nodes = pd.DataFrame(rows)
    cname = pd.read_csv("raw/countries.csv", keep_default_na=False).set_index("code")["name"].to_dict()
    nodes["country"] = nodes.iso.map(lambda x: "Viet Nam" if x == "VN" else cname.get(x, x))
    edges = allf.groupby(["di", "den"]).agg(weight=("airline", "size"), airlines=("airline", "nunique")).reset_index()
    edges.columns = ["src_id", "dst_id", "weight", "airlines"]
    out = allf.assign(icao24=allf.airline + allf.index.astype(str), callsign=allf.airline,
                      estDepartureAirport=allf.di, estArrivalAirport=allf.den)
    from analysis_core import analyze
    res = analyze(nodes.drop(columns=["iso"]), edges, out, log, OUT, "Việt Nam mở rộng (nội địa + quốc tế, ACV)", raw_n,
                  period=[days[0], days[-1]])

    # ---- 5. Moi san bay VN: noi dia vs quoc te
    iso = dict(zip(nodes.id, nodes.iso))
    recs = []
    for c in sorted(vn_codes & set(used)):
        f_dom = allf[(allf.loai == "noi_dia") & ((allf.di == c) | (allf.den == c))]
        f_int = allf[(allf.loai == "quoc_te") & ((allf.di == c) | (allf.den == c))]
        dest = set(f_int.di) | set(f_int.den); dest.discard(c)
        recs.append({"san_bay": c, "chuyen_noi_dia": len(f_dom), "chuyen_quoc_te": len(f_int),
                     "ti_le_quoc_te": round(len(f_int) / max(1, len(f_dom) + len(f_int)), 4),
                     "diem_den_noi_dia": len((set(f_dom.di) | set(f_dom.den)) - {c}), "diem_den_quoc_te": len(dest),
                     "so_nuoc": len({iso[x] for x in dest})})
    T = pd.DataFrame(recs).sort_values("chuyen_quoc_te", ascending=False)
    T.to_csv(f"{OUT}/vn_airports_dom_intl.csv", index=False, encoding="utf-8-sig")

    # ---- 6. Cua ngo quoc te va vung ket noi
    ext = pd.concat([fl.di.where(~fl.di.isin(vn_codes)), fl.den.where(~fl.den.isin(vn_codes))]).dropna()
    gw = ext.value_counts()
    reg = ext.map(lambda x: REGION_VI.get(iso.get(x), "Khác")).value_counts()
    cty = ext.map(lambda x: nodes.set_index("id").country.get(x)).value_counts()

    # ---- 7. Noi vao mang toan cau OpenSky: thay phan Viet Nam (phu song thua) bang du lieu ACV
    bridge = {}
    W = a.world
    if os.path.exists(f"{W}/edges_weighted.csv"):
        wn = pd.read_csv(f"{W}/nodes.csv"); we = pd.read_csv(f"{W}/edges_weighted.csv")
        wid2iata = dict(zip(wn.id, wn.iata))
        Gw = nx.Graph()
        for s, t, w in zip(we.src_id, we.dst_id, we.weight):
            u, v = wid2iata.get(s, s), wid2iata.get(t, t)
            if u == v: continue
            Gw.add_edge(u, v, weight=Gw[u][v]["weight"] + w if Gw.has_edge(u, v) else w)
        Gw = Gw.subgraph(max(nx.connected_components(Gw), key=len)).copy()
        n_days_world = 3; n_days_acv = len(days)
        before_vn = {c: Gw.degree(c) for c in vn_codes if c in Gw}
        G = Gw.copy()
        G.remove_edges_from([(u, v) for u, v in G.edges if u in vn_codes and v in vn_codes])
        add = allf.assign(a=allf[["di", "den"]].min(axis=1), b=allf[["di", "den"]].max(axis=1)).groupby(["a", "b"]).size()
        foreign_in_world = sum(1 for x in set(gw.index) if x in Gw)
        for (u, v), w in add.items():
            w = w * n_days_world / n_days_acv                 # quy ve cung so ngay voi mang toan cau
            G.add_edge(u, v, weight=G[u][v]["weight"] + w if G.has_edge(u, v) else w)
        G = G.subgraph(max(nx.connected_components(G), key=len)).copy()
        wm = pd.read_csv(f"{W}/airport_metrics.csv", keep_default_na=False, na_values=[""])
        wcomm = dict(zip(wm.iata, wm.community))
        comms = nx.community.louvain_communities(G, weight="weight", seed=42)
        cid = {v: i for i, c in enumerate(comms) for v in c}
        Q = nx.community.modularity(G, comms, weight="weight")
        # dat ten cong dong moi theo cong dong cu chiem da so (mang toan cau)
        names = json.load(open("community_names_world.json", encoding="utf-8")) if os.path.exists("community_names_world.json") else {}
        def cname_(i):
            old = Counter(wcomm.get(v) for v in comms[i] if v in wcomm).most_common(1)
            return names.get(str(int(old[0][0])), f"cong dong {int(old[0][0])}") if old and old[0][0] is not None and old[0][0] == old[0][0] else "moi"
        vn_comm = Counter(cid[c] for c in vn_codes if c in cid)
        deg = dict(G.degree()); bc = nx.betweenness_centrality(G, k=min(400, len(G)), seed=42, weight=None)
        rank = lambda d, c: 1 + sum(1 for v in d if d[v] > d[c])
        same = [v for v in comms[vn_comm.most_common(1)[0][0]]]
        bridge = {
            "world_gcc_nodes": Gw.number_of_nodes(), "combined_nodes": G.number_of_nodes(), "combined_edges": G.number_of_edges(),
            "vn_degree_in_opensky": before_vn, "foreign_gateways_found_in_world": foreign_in_world, "foreign_gateways": int(len(gw)),
            "modularity_combined": round(Q, 3), "n_communities": len(comms),
            "vn_airports_community": {c: cname_(cid[c]) for c in sorted(vn_codes) if c in cid},
            "vn_main_community_size": len(same),
            "vn_main_community_top": sorted(same, key=lambda v: -deg[v])[:15],
            "rank_in_combined": {c: {"degree": deg[c], "degree_rank": rank(deg, c), "betweenness_rank": rank(bc, c), "of": G.number_of_nodes()}
                                 for c in ["SGN", "HAN", "DAD", "CXR", "PQC"] if c in G},
            "compare_hubs_degree": {h: deg.get(h) for h in ["BKK", "SIN", "KUL", "HKG", "ICN", "TPE", "MNL", "CGK", "NRT", "PVG"] if h in deg},
            "note": "Mang toan cau OpenSky 08-10/10/2026 (3 ngay); canh trong Viet Nam thay bang du lieu ACV, trong so quy ve 3 ngay.",
        }
    summary = {"raw_records": raw_n, "days": days, "intl_flights": int(len(fl)), "dom_flights": int(len(dom)),
               "intl_share": round(len(fl) / (len(fl) + len(dom)), 4), "intl_cancel_rate": round(cancel, 4),
               "foreign_airports": int(len(gw)), "countries": int(cty.size),
               "top_gateways": {k: int(v) for k, v in gw.head(15).items()},
               "regions": {k: int(v) for k, v in reg.items()}, "countries_top": {k: int(v) for k, v in cty.head(12).items()},
               "airports": T.to_dict("records"), "network": {k: res[k] for k in ["nodes", "undirected_edges", "avg_path_length",
               "diameter", "avg_clustering", "modularity_louvain", "louvain_n", "assortativity"]},
               "bridge_world": bridge, "cleaning": log}
    json.dump(summary, open(f"{OUT}/gateways.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1, default=str)
    _figures(T, nodes, edges, gw, reg, vn_codes)
    print(json.dumps({k: v for k, v in summary.items() if k not in ("airports", "cleaning")}, ensure_ascii=False, indent=1, default=str))


def _figures(T, nodes, edges, gw, reg, vn_codes):
    import matplotlib; matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    # Hinh 1: noi dia vs quoc te tung san bay
    t = T.sort_values("chuyen_noi_dia", ascending=True)
    fig, ax = plt.subplots(figsize=(8, 6))
    ax.barh(t.san_bay, t.chuyen_noi_dia, color="#2a78d6", label="Nội địa")
    ax.barh(t.san_bay, t.chuyen_quoc_te, left=t.chuyen_noi_dia, color="#eb6834", label="Quốc tế")
    for i, (_, r) in enumerate(t.iterrows()):
        if r.chuyen_quoc_te:
            ax.text(r.chuyen_noi_dia + r.chuyen_quoc_te + 20, i, f"{r.ti_le_quoc_te:.0%} QT", va="center", fontsize=8)
    ax.set_xlabel("Số chuyến (đi + đến, 7 ngày)"); ax.legend(loc="lower right"); ax.spines[["top", "right"]].set_visible(False)
    ax.set_title("Chuyến nội địa và quốc tế tại các sân bay Việt Nam (ACV)")
    plt.tight_layout(); plt.savefig(f"{OUT}/fig_vn_dom_intl.png", dpi=160); plt.close()
    # Hinh 2: ban do tuyen quoc te tu Viet Nam
    pos = nodes.set_index("id")[["lon", "lat"]]
    fig, ax = plt.subplots(figsize=(11, 7.5))
    mx = edges.weight.max()
    for s_, d, w in zip(edges.src_id, edges.dst_id, edges.weight):
        intl = not (s_ in vn_codes and d in vn_codes)
        ax.plot([pos.lon[s_], pos.lon[d]], [pos.lat[s_], pos.lat[d]], color="#eb6834" if intl else "#2a78d6",
                alpha=(0.12 + 0.5 * w / mx) if intl else 0.7, lw=(0.3 + 2.0 * w / mx) if intl else 1.2, zorder=1 if intl else 2)
    tot = Counter()
    for s_, d, w in zip(edges.src_id, edges.dst_id, edges.weight):
        tot[s_] += w; tot[d] += w
    mt = max(tot.values())
    for c, (lo, la) in pos.iterrows():
        isvn = c in vn_codes
        ax.scatter(lo, la, s=6 + 220 * (tot[c] / mt) ** 0.7, color="#c8102e" if isvn else "#333", zorder=3,
                   edgecolor="white", lw=0.5, alpha=0.9)
    lab = [c for c in gw.index[:14]] + ["HAN", "SGN", "DAD", "CXR", "PQC"]
    for c in lab:
        lo, la = pos.lon[c], pos.lat[c]
        if 55 <= lo <= 160 and -45 <= la <= 62:
            ax.annotate(c, (lo, la), xytext=(4, 3), textcoords="offset points", fontsize=8,
                        fontweight="bold" if c in vn_codes else "normal", color="#c8102e" if c in vn_codes else "#222", zorder=4)
    ax.set_xlim(55, 160); ax.set_ylim(-45, 62); ax.set_aspect("equal")
    ax.set_title("Mạng hàng không Việt Nam mở rộng (ACV, 7 ngày)\nđỏ: sân bay Việt Nam · cam: tuyến quốc tế · xanh: tuyến nội địa", fontsize=11)
    ax.set_xlabel("Kinh độ"); ax.set_ylabel("Vĩ độ"); ax.spines[["top", "right"]].set_visible(False)
    plt.tight_layout(); plt.savefig(f"{OUT}/fig_vn_intl_map.png", dpi=160); plt.close()
    # Hinh 3: vung ket noi
    fig, ax = plt.subplots(figsize=(7, 3.6))
    r = reg.sort_values()
    ax.barh(r.index, r.values, color="#eb6834"); ax.spines[["top", "right"]].set_visible(False)
    for i, v in enumerate(r.values): ax.text(v + 10, i, f"{v / r.sum():.0%}", va="center", fontsize=8)
    ax.set_xlabel("Số chuyến quốc tế (7 ngày)"); ax.set_title("Chuyến quốc tế của Việt Nam theo khu vực")
    plt.tight_layout(); plt.savefig(f"{OUT}/fig_vn_regions.png", dpi=160); plt.close()


if __name__ == "__main__":
    main()
