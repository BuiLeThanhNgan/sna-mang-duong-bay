"""
DOI CHIEU VOI DU LIEU THAT: san luong hanh khach theo san bay (Wikipedia "List of the busiest airports in Vietnam",
nam 2025; TBB nam 2024) so voi so chuyen/ngay (den + di) cua mang ACV. Kiem tra gia dinh trong so = so chuyen.
Chay: python validate_airports.py -> out_influence/validate_airports.json
"""
import json
import numpy as np, pandas as pd
from scipy.stats import spearmanr, pearsonr

REAL = {"SGN": 42_139_459, "HAN": 33_000_000, "DAD": 15_100_000, "CXR": 7_300_000, "PQC": 6_000_000,
        "HPH": 2_441_523, "VCA": 1_140_000, "VCS": 676_125, "TBB": 432_219, "VDO": 81_000, "CAH": 38_500, "VKG": 9_536}
YEAR = {k: 2025 for k in REAL}; YEAR.update({"TBB": 2024, "VDO": 2024, "CAH": 2024, "VKG": 2024})
ND = len(json.load(open("out_acv_intl/gateways.json", encoding="utf-8"))["days"])
e = pd.read_csv("out_acv_intl/edges_weighted.csv")
deg = e.groupby("src_id").weight.sum().add(e.groupby("dst_id").weight.sum(), fill_value=0) / ND
M = [a for a in REAL if a in deg]
x = np.array([deg[a] for a in M]); y = np.array([REAL[a] for a in M], float); k = y / 365 / x
res = {"nguon": "Wikipedia – List of the busiest airports in Vietnam (2025; TBB 2024)", "ngay_ACV": ND,
       "khong_co_trong_mang": [a for a in REAL if a not in deg],
       "san_bay": {a: {"chuyen_ngay": round(float(deg[a]), 1), "khach_nam": REAL[a], "nam": YEAR[a], "khach_moi_chuyen": round(float(k[i]))} for i, a in enumerate(M)},
       "spearman": round(float(spearmanr(x, y)[0]), 3), "R2": round(float(pearsonr(x, y)[0] ** 2), 3),
       "R2_log": round(float(pearsonr(np.log(x), np.log(y))[0] ** 2), 3), "khach_moi_chuyen_trung_vi": round(float(np.median(k)))}
json.dump(res, open("out_influence/validate_airports.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print({kk: v for kk, v in res.items() if kk != "san_bay"})
