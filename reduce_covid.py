"""
Rut gon du lieu OpenSky 2019-2020 (raw_covid/flightlist_*.csv.gz) thanh bang canh nho:
dem so chuyen theo cap (san bay di, san bay den) cho tung thang.
Chay trong thu muc SNA_DoAn_OpenSky:   python reduce_covid.py
Ket qua: raw_covid/edges_201912.csv, raw_covid/edges_202001.csv (vai MB), gui lai cho Claude.
"""
import glob, os
import pandas as pd

for f in sorted(glob.glob("raw_covid/flightlist_*.csv.gz")):
    tag = os.path.basename(f)[11:17]          # 201912 / 202001
    parts = []
    for ch in pd.read_csv(f, usecols=["origin", "destination", "day"], chunksize=1_000_000):
        ch = ch.dropna(subset=["origin", "destination"])
        ch = ch[ch.origin != ch.destination]
        ch["day"] = ch["day"].astype(str).str[:10]
        parts.append(ch.groupby(["origin", "destination", "day"]).size().rename("n").reset_index())
        print(f, "...", sum(len(p) for p in parts), flush=True)
    d = pd.concat(parts).groupby(["origin", "destination", "day"], as_index=False).n.sum()
    out = f"raw_covid/edges_{tag}.csv"
    d.to_csv(out, index=False)
    print("XONG", out, len(d), "dong,", int(d.n.sum()), "chuyen")
