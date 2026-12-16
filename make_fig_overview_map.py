"""Ban do tong quan cho slide: mang OpenSky (xanh) + mang Viet Nam - quoc te ACV (cam) + o phong to noi dia VN."""
import json, sys
import numpy as np, pandas as pd
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.collections import LineCollection, PolyCollection

LAND = sys.argv[1] if len(sys.argv) > 1 else "land.geojson"
geo = json.load(open(LAND))
polys = []
for f in geo["features"]:
    g = f["geometry"]
    if not g: continue
    for poly in ([g["coordinates"]] if g["type"] == "Polygon" else g["coordinates"]):
        a = np.array(poly[0])
        if np.ptp(a[:, 0]) < 300: polys.append(a)
wn = pd.read_csv("out/nodes.csv"); we = pd.read_csv("out/edges_weighted.csv")
xy = {r.id: (r.lon, r.lat) for r in wn.itertuples()}
vn = pd.read_csv("out_acv_intl/nodes.csv"); ve = pd.read_csv("out_acv_intl/edges_weighted.csv")
vxy = {r.iata: (r.lon, r.lat) for r in vn.itertuples()}
VN = set(vn[vn.country.isin(["Viet Nam", "Vietnam"])].iata)
dn = pd.read_csv("out_acv/nodes.csv"); de = pd.read_csv("out_acv/edges_weighted.csv")
dxy = {r.id: (r.lon, r.lat, r.iata) for r in dn.itertuples()}

SEA, LANDC, BORDER = "#DCE8F1", "#F7F5F0", "#C7CFD8"
fig = plt.figure(figsize=(20, 9.4), dpi=160)
ax = fig.add_axes([0, 0, 0.72, 1]); ax.set_facecolor(SEA)
ax.add_collection(PolyCollection(polys, facecolor=LANDC, edgecolor=BORDER, linewidth=0.3))
segs = [[xy[a], xy[b]] for a, b, w in zip(we.src_id, we.dst_id, we.weight) if a in xy and b in xy and abs(xy[a][0] - xy[b][0]) < 180 and w >= 3]
ax.add_collection(LineCollection(segs, colors="#2F6FB0", linewidths=0.25, alpha=0.18))
deg = pd.concat([we.src_id, we.dst_id]).value_counts()
ax.scatter([xy[i][0] for i in deg.index if i in xy], [xy[i][1] for i in deg.index if i in xy],
           s=[2 + np.sqrt(deg[i]) * 1.2 for i in deg.index if i in xy], c="#2F6FB0", alpha=0.55, lw=0, label=f"OpenSky: {len(wn):,} sân bay".replace(",", "."))
isegs = [[vxy[a], vxy[b]] for a, b in zip(ve.src_id, ve.dst_id) if a in vxy and b in vxy and ((a in VN) != (b in VN)) and abs(vxy[a][0] - vxy[b][0]) < 180]
ax.add_collection(LineCollection(isegs, colors="#E8891C", linewidths=0.7, alpha=0.55))
fo = [a for a in vxy if a not in VN]
ax.scatter([vxy[a][0] for a in fo], [vxy[a][1] for a in fo], s=10, c="#E8891C", lw=0, label=f"ACV: {len(fo)} sân bay nước ngoài nối với Việt Nam")
ax.scatter([vxy[a][0] for a in VN], [vxy[a][1] for a in VN], s=22, c="#C8102E", lw=0, label=f"{len(VN)} sân bay Việt Nam (ACV)", zorder=5)
for code in ["ORD", "ATL", "LHR", "FRA", "IST", "ICN", "BKK", "SIN"]:
    m = wn[wn.iata == code]
    p = (m.lon.iloc[0], m.lat.iloc[0]) if len(m) else vxy.get(code)
    if p: ax.annotate(code, p, xytext=(4, 4), textcoords="offset points", fontsize=11, fontweight="bold", color="#0E1B2C")
ax.set_xlim(-170, 180); ax.set_ylim(-50, 75); ax.set_aspect(1.15, adjustable="datalim"); ax.set_xticks([]); ax.set_yticks([]); [s.set_visible(False) for s in ax.spines.values()]
ax.legend(loc="lower left", fontsize=12, frameon=True, facecolor="white", framealpha=0.9)
# o phong to Viet Nam
ax2 = fig.add_axes([0.735, 0.02, 0.255, 0.9]); ax2.set_facecolor(SEA)
ax2.add_collection(PolyCollection(polys, facecolor=LANDC, edgecolor=BORDER, linewidth=0.5))
dd = pd.concat([de.src_id, de.dst_id]).value_counts()
ax2.add_collection(LineCollection([[dxy[a][:2], dxy[b][:2]] for a, b in zip(de.src_id, de.dst_id)], colors="#C8102E", linewidths=0.6, alpha=0.3))
for i, (x, y, c) in dxy.items():
    ax2.scatter(x, y, s=20 + dd.get(i, 1) * 9, c="#C8102E", lw=0.6, edgecolor="white", zorder=5)
    ax2.annotate(c, (x, y), xytext=(5, 2), textcoords="offset points", fontsize=11, fontweight="bold", color="#0E1B2C")
ax2.set_xlim(101.5, 110.5); ax2.set_ylim(8, 23.6); ax2.set_aspect(1.05, adjustable="datalim"); ax2.set_xticks([]); ax2.set_yticks([])
ax2.set_title("Mạng nội địa (ACV): 19 sân bay, 53 tuyến", fontsize=14, color="#0E1B2C")
for s_ in ax2.spines.values(): s_.set_color("#9AA8B6")
plt.savefig("out_slides/fig_overview_map.png", dpi=160, facecolor="white"); print("ok")
