"""
DICH TU NUOC NGOAI LAN VAO MANG VIET NAM (mo hinh SEIR meta-quan the, nhu muc 12.1.10).
Mang ghep: mang toan cau OpenSky (08-10/10/2026) + toan bo tuyen noi dia va quoc te cua Viet Nam tu ACV
(bo canh OpenSky co dau o Viet Nam de khong tinh trung). Trong so = so chuyen trung binh moi ngay.
Kich ban nguon: Chicago (ORD), London (LHR), ORD + LHR, tap CC-CELF+ toan cau (ORD, LHR, LAX, ATL, FRA),
va de so sanh: Seoul (ICN), Bangkok (BKK) - hai cua ngo chau A dong khach nhat toi Viet Nam.
Do cho tung san bay Viet Nam: xac suat co o dich trong T ngay, ngay hinh thanh o dich trung binh,
va CUA NGO: san bay Viet Nam dau tien co o dich trong moi lan mo phong.
Chay: python run_import_vn.py -> out_influence/import_vn.json, fig_import_vn.png
"""
import json
from collections import Counter
import numpy as np, pandas as pd
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt

POP, B, SIG, GAM, SEATS, THR, I0 = 200_000, 0.5, 1 / 3, 1 / 5, 150, 20, 20
T = 60; R = 300
wn = pd.read_csv("out/nodes.csv"); code = dict(zip(wn.id, wn.iata.fillna(wn.id)))
we = pd.read_csv("out/edges_weighted.csv")
we = pd.DataFrame({"a": we.src_id.map(code), "b": we.dst_id.map(code), "w": we.weight / 3})
vn = pd.read_csv("out_acv_intl/nodes.csv"); VN = set(vn[vn.country.isin(["Viet Nam", "Vietnam"])].iata)
ND = len(json.load(open("out_acv_intl/gateways.json", encoding="utf-8"))["days"])
ve = pd.read_csv("out_acv_intl/edges_weighted.csv"); ve = pd.DataFrame({"a": ve.src_id, "b": ve.dst_id, "w": ve.weight / ND})
we = we[~(we.a.isin(VN) | we.b.isin(VN))]
E = pd.concat([we, ve]).groupby(["a", "b"], as_index=False).w.sum(); E = E[E.a != E.b]
nodes = sorted(set(E.a) | set(E.b)); idx = {v: i for i, v in enumerate(nodes)}; n = len(nodes)
src = E.a.map(idx).to_numpy(); dst = E.b.map(idx).to_numpy()
trav = np.maximum(1, np.round(E.w.to_numpy() * SEATS)).astype(np.int64)
vn_idx = [idx[v] for v in sorted(VN) if v in idx]
print(f"mang ghep: {n} san bay, {len(E)} chang; Viet Nam: {len(vn_idx)} san bay")


def run(seeds, seed=2026):
    rng = np.random.default_rng(seed)
    S = np.full((R, n), POP, dtype=np.int64); Ex = np.zeros_like(S); I = np.zeros_like(S); cum = np.zeros_like(S)
    sid = [idx[s] for s in seeds]; I[:, sid] = I0; S[:, sid] -= I0; cum[:, sid] = I0
    day = np.full((R, n), -1, dtype=np.int16); day[:, sid] = 0
    for t in range(1, T + 1):
        frac = np.clip(I[:, src] / POP, 0, 1)
        ex = rng.binomial(np.broadcast_to(trav, frac.shape), frac)
        flat = (dst[None, :] + n * np.arange(R)[:, None]).ravel()
        imp = np.bincount(flat, weights=ex.ravel(), minlength=R * n).reshape(R, n).astype(np.int64)
        nE = rng.binomial(S, 1 - np.exp(-B * I / POP)); nI = rng.binomial(Ex, SIG); rc = rng.binomial(I, GAM)
        S -= nE; Ex += nE - nI; I += nI - rc + imp; cum += nI + imp
        est = cum >= THR; day[est & (day < 0)] = t
    return day


SC = {"Chicago (ORD)": ["ORD"], "London (LHR)": ["LHR"], "ORD + LHR": ["ORD", "LHR"],
      "Tập CC-CELF+ toàn cầu": ["ORD", "LHR", "LAX", "ATL", "FRA"], "Seoul (ICN)": ["ICN"], "Bangkok (BKK)": ["BKK"]}
res = {"setup": {"T_ngay": T, "R": R, "nguong": THR, "mang_ghep_san_bay": n, "mang_ghep_chang": len(E), "ngay_ACV": ND}, "kich_ban": {}}
for nm, seeds in SC.items():
    day = run(seeds)
    dv = day[:, vn_idx]; reached = dv >= 0
    any_vn = reached.any(1)
    first = []
    for r in range(R):
        if any_vn[r]:
            row = dv[r]; m = row[row >= 0].min(); first += [nodes[vn_idx[j]] for j in np.nonzero(row == m)[0]]
    gate = Counter(first)
    per = {}
    for j, i in enumerate(vn_idx):
        d = dv[:, j]; p = float((d >= 0).mean())
        per[nodes[i]] = {"p": round(p, 3), "ngay_TB": round(float(d[d >= 0].mean()), 1) if p > 0 else None}
    first_day = [int(dv[r][dv[r] >= 0].min()) for r in range(R) if any_vn[r]]
    res["kich_ban"][nm] = {
        "nguon": seeds, "p_toi_VN": round(float(any_vn.mean()), 3),
        "ngay_dau_tien_TB": round(float(np.mean(first_day)), 1) if first_day else None,
        "ngay_dau_tien_trung_vi": float(np.median(first_day)) if first_day else None,
        "so_san_bay_VN_TB": round(float(reached.sum(1).mean()), 2),
        "cua_ngo": {k: round(v / max(1, len(first_day)), 3) for k, v in gate.most_common(6)},
        "san_bay": dict(sorted(per.items(), key=lambda x: -x[1]["p"]))}
    k = res["kich_ban"][nm]
    print(f"{nm:<24} P(toi VN)={k['p_toi_VN']:.2f} ngay dau={k['ngay_dau_tien_TB']} so SB VN={k['so_san_bay_VN_TB']} cua ngo={k['cua_ngo']}", flush=True)
json.dump(res, open("out_influence/import_vn.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)

# hinh: xac suat va ngay hinh thanh o dich cua cac san bay VN, theo kich ban
show = ["Chicago (ORD)", "London (LHR)", "ORD + LHR", "Seoul (ICN)"]
air = [a for a, v in res["kich_ban"]["ORD + LHR"]["san_bay"].items()][:19]
fig, ax = plt.subplots(1, 2, figsize=(15, 5.2)); y = np.arange(len(air)); h = 0.2
cols = ["#2a78d6", "#e0a800", "#c8102e", "#7b2cbf"]
for i, (nm, c) in enumerate(zip(show, cols)):
    sb = res["kich_ban"][nm]["san_bay"]
    ax[0].barh(y + (i - 1.5) * h, [sb[a]["p"] for a in air], h, color=c, label=nm)
    ax[1].barh(y + (i - 1.5) * h, [sb[a]["ngay_TB"] or np.nan for a in air], h, color=c, label=nm)
for a, t in [(ax[0], f"Xác suất có ổ dịch trong {T} ngày"), (ax[1], "Ngày hình thành ổ dịch trung bình")]:
    a.set_yticks(y); a.set_yticklabels(air, fontsize=8); a.invert_yaxis(); a.set_title(t, fontsize=10); a.grid(axis="x", alpha=.3)
    a.spines[["top", "right"]].set_visible(False)
ax[0].legend(fontsize=8, loc="lower right")
plt.suptitle("Dịch bùng phát ở nước ngoài lan vào các sân bay Việt Nam (SEIR, mạng toàn cầu + ACV)", fontsize=11)
plt.tight_layout(); plt.savefig("out_influence/fig_import_vn.png", dpi=160); plt.close()
print("done")
