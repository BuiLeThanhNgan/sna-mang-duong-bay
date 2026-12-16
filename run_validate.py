"""
KIEM CHUNG VA DO NHAY CHO TRUC CHINH (bo sung truoc bao ve).
  python run_validate.py edist   -> (A) Khoang cach hieu dung (Brockmann & Helbing, Science 2013):
        D_mn = 1 - ln P_mn, P_mn = ty le luu luong tu m sang n; khoang cach hieu dung = duong ngan nhat theo D.
        So sanh ngay hinh thanh o dich (SEIR) voi khoang cach hieu dung, so chang bay va khoang cach dia ly.
  python run_validate.py sens    -> (B) Do nhay kich ban ORD + LHR theo R0 (1,5 / 2,5 / 3,5) x so ghe (100 / 150 / 200).
  python run_validate.py ablate  -> (C) Tach thanh phan CC-CELF+: chi cong dong (CC-CELF), chi RR thi diem, ca hai.
Ket qua: out_influence/validate_<phan>.json; python run_validate.py fig -> fig_validate.png
"""
import json, sys, time
import numpy as np, pandas as pd, networkx as nx
from scipy.stats import spearmanr, pearsonr

PART = sys.argv[1] if len(sys.argv) > 1 else "edist"
POP, SIG, GAM, THR, I0 = 200_000, 1 / 3, 1 / 5, 20, 20


# ---------------- mang ghep (giong run_import_vn.py)
def combined():
    wn = pd.read_csv("out/nodes.csv"); code = dict(zip(wn.id, wn.iata.fillna(wn.id)))
    we = pd.read_csv("out/edges_weighted.csv")
    we = pd.DataFrame({"a": we.src_id.map(code), "b": we.dst_id.map(code), "w": we.weight / 3})
    vn = pd.read_csv("out_acv_intl/nodes.csv"); VN = set(vn[vn.country.isin(["Viet Nam", "Vietnam"])].iata)
    ND = len(json.load(open("out_acv_intl/gateways.json", encoding="utf-8"))["days"])
    ve = pd.read_csv("out_acv_intl/edges_weighted.csv"); ve = pd.DataFrame({"a": ve.src_id, "b": ve.dst_id, "w": ve.weight / ND})
    we = we[~(we.a.isin(VN) | we.b.isin(VN))]
    E = pd.concat([we, ve]).groupby(["a", "b"], as_index=False).w.sum(); E = E[E.a != E.b]
    xy = {}
    for _, r in pd.concat([wn[["iata", "lat", "lon"]], vn[["iata", "lat", "lon"]]]).dropna().iterrows():
        xy[r.iata] = (r.lat, r.lon)
    return E, VN, xy


class Sim:
    def __init__(self, E, seats=150):
        self.nodes = sorted(set(E.a) | set(E.b)); self.idx = {v: i for i, v in enumerate(self.nodes)}; self.n = len(self.nodes)
        self.src = E.a.map(self.idx).to_numpy(); self.dst = E.b.map(self.idx).to_numpy()
        self.trav = np.maximum(1, np.round(E.w.to_numpy() * seats)).astype(np.int64)

    def run(self, seeds, T, R, r0=2.5, seed=2026):
        rng = np.random.default_rng(seed); b = r0 * GAM; n = self.n
        S = np.full((R, n), POP, dtype=np.int64); Ex = np.zeros_like(S); I = np.zeros_like(S); cum = np.zeros_like(S)
        sid = [self.idx[s] for s in seeds]; I[:, sid] = I0; S[:, sid] -= I0; cum[:, sid] = I0
        day = np.full((R, n), -1, dtype=np.int16); day[:, sid] = 0
        flat = (self.dst[None, :] + n * np.arange(R)[:, None]).ravel()
        for t in range(1, T + 1):
            frac = np.clip(I[:, self.src] / POP, 0, 1)
            ex = rng.binomial(np.broadcast_to(self.trav, frac.shape), frac)
            imp = np.bincount(flat, weights=ex.ravel(), minlength=R * n).reshape(R, n).astype(np.int64)
            nE = rng.binomial(S, 1 - np.exp(-b * I / POP)); nI = rng.binomial(Ex, SIG); rc = rng.binomial(I, GAM)
            S -= nE; Ex += nE - nI; I += nI - rc + imp; cum += nI + imp
            day[(cum >= THR) & (day < 0)] = t
        return day


def hav(a, b):
    la1, lo1, la2, lo2 = map(np.radians, [a[0], a[1], b[0], b[1]])
    h = np.sin((la2 - la1) / 2) ** 2 + np.cos(la1) * np.cos(la2) * np.sin((lo2 - lo1) / 2) ** 2
    return 2 * 6371 * np.arcsin(np.sqrt(h))


def r2(x, y): return float(pearsonr(x, y)[0] ** 2)


OUT = f"out_influence/validate_{PART}.json"
if PART == "edist":
    E, VN, xy = combined(); sim = Sim(E)
    G = nx.DiGraph()
    out = E.groupby("a").w.sum()
    for a, b, w in E.itertuples(index=False):
        G.add_edge(a, b, d=1 - np.log(w / out[a]))
    res = {"setup": {"T": 120, "R": 200, "nguong_p": 0.5, "san_bay": sim.n}, "nguon": {}}
    for src in ["ORD", "LHR", "ICN", "BKK"]:
        t = time.time(); day = sim.run([src], 120, 200)
        p = (day >= 0).mean(0); keep = [i for i in range(sim.n) if p[i] >= 0.5 and sim.nodes[i] != src]
        ta = {sim.nodes[i]: float(day[:, i][day[:, i] >= 0].mean()) for i in keep}
        de = nx.single_source_dijkstra_path_length(G, src, weight="d")
        hop = nx.single_source_shortest_path_length(G, src)
        nodes = [v for v in ta if v in de and v in xy and src in xy]
        T_ = np.array([ta[v] for v in nodes]); D = np.array([de[v] for v in nodes])
        H = np.array([hop[v] for v in nodes]); GEO = np.array([hav(xy[src], xy[v]) for v in nodes])
        vnn = [i for i, v in enumerate(nodes) if v in VN]
        k, c = np.polyfit(D, T_, 1)
        row = {"so_san_bay": len(nodes),
               "R2_hieu_dung": round(r2(D, T_), 3), "spearman_hieu_dung": round(float(spearmanr(D, T_)[0]), 3),
               "R2_so_chang": round(r2(H, T_), 3), "spearman_so_chang": round(float(spearmanr(H, T_)[0]), 3),
               "R2_dia_ly": round(r2(GEO, T_), 3), "spearman_dia_ly": round(float(spearmanr(GEO, T_)[0]), 3),
               "toc_do_hieu_dung_ngay_moi_don_vi": round(float(k), 2), "chan": round(float(c), 2),
               "VN": {"so": len(vnn), "spearman_hieu_dung": round(float(spearmanr(D[vnn], T_[vnn])[0]), 3) if len(vnn) > 3 else None,
                      "spearman_dia_ly": round(float(spearmanr(GEO[vnn], T_[vnn])[0]), 3) if len(vnn) > 3 else None},
               "diem": [[v, round(float(d), 3), round(float(tt), 1), round(float(g)), int(h)] for v, d, tt, g, h in zip(nodes, D, T_, GEO, H)]}
        res["nguon"][src] = row
        print(src, {k: v for k, v in row.items() if k != "diem"}, f"{time.time() - t:.0f}s", flush=True)
        json.dump(res, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

elif PART == "sens":
    E, VN, xy = combined()
    GATE = {"HAN", "SGN"}; TOUR = {"DAD", "PQC", "CXR"}
    base_order = None; res = {"setup": {"nguon": ["ORD", "LHR"], "T": 150, "R": 150}, "luoi": []}
    for seats in [150, 100, 200]:
        sim = Sim(E, seats); vn_idx = [sim.idx[v] for v in sorted(VN) if v in sim.idx]
        for r0 in [2.5, 1.5, 3.5]:
            t = time.time(); day = sim.run(["ORD", "LHR"], 150, 150, r0=r0)
            dv = day[:, vn_idx]; reach = (dv >= 0).any(1)
            fd = [int(dv[r][dv[r] >= 0].min()) for r in range(dv.shape[0]) if reach[r]]
            gate = {}
            for r in range(dv.shape[0]):
                if reach[r]:
                    m = dv[r][dv[r] >= 0].min()
                    for j in np.nonzero(dv[r] == m)[0]: gate[sim.nodes[vn_idx[j]]] = gate.get(sim.nodes[vn_idx[j]], 0) + 1
            mean = {sim.nodes[i]: (float(day[:, i][day[:, i] >= 0].mean()) if (day[:, i] >= 0).any() else np.nan) for i in vn_idx}
            g = np.nanmean([mean[a] for a in GATE]); tr = np.nanmean([mean[a] for a in TOUR if a in mean])
            dom = np.nanmean([v for a, v in mean.items() if a not in GATE | TOUR])
            order = [a for a in sorted(mean) if not np.isnan(mean[a])]
            if base_order is None: base_order = mean
            common = [a for a in order if not np.isnan(base_order.get(a, np.nan))]
            rho = float(spearmanr([mean[a] for a in common], [base_order[a] for a in common])[0])
            row = {"R0": r0, "ghe": seats, "p_toi_VN": round(float(reach.mean()), 3),
                   "ngay_dau_VN_TB": round(float(np.mean(fd)), 1) if fd else None,
                   "cua_ngo_HAN_SGN": round(sum(v for a, v in gate.items() if a in GATE) / max(1, sum(gate.values())), 3),
                   "tre_quoc_te_du_lich": round(float(tr - g), 1), "tre_noi_dia": round(float(dom - g), 1),
                   "spearman_thu_tu_so_voi_goc": round(rho, 3), "so_SB_VN_co_o_dich": round(float((dv >= 0).sum(1).mean()), 1)}
            res["luoi"].append(row); print(row, f"{time.time() - t:.0f}s", flush=True)
            json.dump(res, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

elif PART == "ablate":
    from sna_influence import ICGraph, community_candidates
    from im_lib import RRIndex, SEIR, lazy_greedy
    we = pd.read_csv("out/edges_weighted.csv")
    vi = pd.read_csv("out_acv_intl/edges_weighted.csv"); DV = len(json.load(open("out_acv_intl/gateways.json", encoding="utf-8"))["days"])
    res = {"setup": {"seeds": [0, 1, 2], "R_chon_IC": 200, "R_danh_gia": 300, "k_IC": 10, "k_SEIR": 5}, "mang": {}}
    for name, mk, days, beta in [("Toàn cầu – IC", we, 3, 0.01), ("VN mở rộng – IC", vi, DV, 0.05)]:
        g = ICGraph(mk, days, beta); K = 10
        cand_c, _ = community_candidates(g.G, 5, min_size=5, seed=42); cc = [g.idx[c] for c in cand_c]
        rows = {}
        for s in [0, 1, 2]:
            t = time.time(); pilot = RRIndex(g, 2000, seed=1000 + s).greedy(3 * K); tp = time.time() - t
            variants = {"Chỉ RR thí điểm (không CELF)": (pilot[:K], None),
                        "Chỉ cộng đồng (CC-CELF)": (None, cc),
                        "Chỉ RR thí điểm + CELF": (None, pilot),
                        "CC-CELF+ (cộng đồng + RR)": (None, list(dict.fromkeys(cc + pilot)))}
            for v, (S0, cand) in variants.items():
                t = time.time()
                if S0 is not None: S = [g.nodes[i] for i in S0]; sec = tp
                else:
                    S, _, _ = g.greedy_celf(K, 200, seed=s, candidates=[g.nodes[c] for c in cand]); sec = time.time() - t + (tp if v != "Chỉ cộng đồng (CC-CELF)" else 0)
                sig = g.mc_spread([g.idx[x] for x in S], 300, seed=777)
                rows.setdefault(v, []).append((float(sig), sec, len(cand) if cand else K))
            print(name, s, {k: round(v[-1][0], 2) for k, v in rows.items()}, flush=True)
        res["mang"][name] = {v: {"sigma_TB": round(float(np.mean([x[0] for x in r])), 2), "sigma_sd": round(float(np.std([x[0] for x in r])), 2),
                                 "giay_TB": round(float(np.mean([x[1] for x in r])), 1), "ung_vien": r[0][2]} for v, r in rows.items()}
        json.dump(res, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    # SEIR toan cau k = 5
    m = SEIR(we, 3); gi = ICGraph(we, 3, 0.1); K = 5
    cand_c, _ = community_candidates(gi.G, 5, min_size=5, seed=42); cc = [m.idx[c] for c in cand_c]
    rows = {}
    for s in [0, 1, 2]:
        pilot = [m.idx[gi.nodes[p]] for p in RRIndex(gi, 2000, seed=1000 + s).greedy(3 * K)]
        for v, cand in {"Chỉ cộng đồng (CC-CELF)": cc, "Chỉ RR thí điểm + CELF": pilot, "CC-CELF+ (cộng đồng + RR)": list(dict.fromkeys(cc + pilot))}.items():
            S, sec, _ = lazy_greedy(m, K, cand, 40, s)
            rows.setdefault(v, []).append((float(m.run(S, 300, 4242)), sec, len(cand)))
        print("SEIR", s, {k: round(v[-1][0], 1) for k, v in rows.items()}, flush=True)
    res["mang"]["Toàn cầu – SEIR"] = {v: {"sigma_TB": round(float(np.mean([x[0] for x in r])), 2), "sigma_sd": round(float(np.std([x[0] for x in r])), 2),
                                         "giay_TB": round(float(np.mean([x[1] for x in r])), 1), "ung_vien": r[0][2]} for v, r in rows.items()}
    json.dump(res, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("done")
