"""THANH PHAN LIEN THONG YEU (WCC) / MANH (SCC) + cau truc bow-tie cho 3 mang (toan cau, noi dia VN, mo rong 8.745 nut),
va so thanh phan cua mang mo rong TRUOC buoc loi 2-core.  Chay: python run_components.py -> out_ext/components.json"""
import glob, json, collections
import pandas as pd, networkx as nx

lab = {}
for d in ["out", "out_acv", "out_ext"]:
    n = pd.read_csv(f"{d}/nodes.csv"); lab.update(dict(zip(n.id, n.iata.fillna(n.id))))
out = {}


def comp(name, e):
    G = nx.DiGraph(); G.add_weighted_edges_from(e[["src_id", "dst_id", "weight"]].itertuples(index=False))
    G.remove_edges_from(nx.selfloop_edges(G)); n = G.number_of_nodes()
    w = sorted(map(len, nx.weakly_connected_components(G)), reverse=True)
    sccs = list(nx.strongly_connected_components(G)); s = sorted(map(len, sccs), reverse=True)
    big = max(sccs, key=len); v0 = next(iter(big))
    OUT = (nx.descendants(G, v0) | {v0}) - big; IN = (nx.ancestors(G, v0) | {v0}) - big
    deg = dict(G.degree())
    out[name] = {"n": n, "m": G.number_of_edges(), "wcc_n": len(w), "wcc_top": w[:5], "wcc_ratio": round(w[0] / n, 4),
                 "scc_n": len(s), "scc_top": s[:5], "scc_ratio": round(s[0] / n, 4), "scc_size1": sum(1 for x in s if x == 1),
                 "bowtie": {"SCC": len(big), "IN": len(IN), "OUT": len(OUT), "khac": n - len(big) - len(IN) - len(OUT)},
                 "vd_IN": [str(lab.get(x, x)) for x in sorted(IN, key=lambda x: -deg[x])[:6]],
                 "vd_OUT": [str(lab.get(x, x)) for x in sorted(OUT, key=lambda x: -deg[x])[:6]]}
    print(name, out[name])


comp("world", pd.read_csv("out/edges_weighted.csv"))
comp("vn", pd.read_csv("out_acv/edges_weighted.csv"))
comp("ext", pd.read_csv("out_ext/edges_weighted.csv"))

# mang mo rong truoc loi 2-core (buoc 1-7 cua process_extended.py)
ap = pd.read_csv("raw/airports.csv", usecols=["ident", "type"], keep_default_na=False)
ok = set(ap[ap.type.isin(["small_airport", "medium_airport", "large_airport"])].ident)
rows = {}
for f in glob.glob("raw_season/*/*.json"):
    try: d = json.load(open(f, encoding="utf-8"))
    except Exception: continue
    if isinstance(d, dict): d = d.get("flights") or []
    for r in d:
        if isinstance(r, dict): rows[(r.get("icao24"), r.get("firstSeen"))] = r
U = nx.Graph()
for r in rows.values():
    a, b = (r.get("estDepartureAirport") or "").strip().upper(), (r.get("estArrivalAirport") or "").strip().upper()
    if not a or not b or a == b: continue
    if (r.get("estDepartureAirportHorizDistance") or 1e9) > 20000 or (r.get("estArrivalAirportHorizDistance") or 1e9) > 20000: continue
    dur = (r["lastSeen"] - r["firstSeen"]) / 60
    if dur < 15 or dur > 1200 or a not in ok or b not in ok: continue
    U.add_edge(a, b)
cs = sorted(map(len, nx.connected_components(U)), reverse=True)
out["ext_truoc_2core"] = {"nodes": U.number_of_nodes(), "components": len(cs), "gcc": cs[0], "sizes_other": dict(sorted(collections.Counter(cs[1:]).items()))}
json.dump(out, open("out_ext/components.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(out["ext_truoc_2core"])
