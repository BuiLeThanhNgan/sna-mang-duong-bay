"""
PIPELINE DAY DU cho MANG NOI DIA mot quoc gia (dap ung cac yeu cau do an):
  du lieu tho (>= 20.000 ban ghi) -> lam sach 7 buoc -> do thi -> 10 do do -> Louvain/LPA/Greedy
  -> do ben -> hinh + file Gephi -> du lieu cho ung dung SkyNet.

Nguon du lieu:
  python pipeline_domestic.py --country JP                 # tu raw_domestic/JP/ (crawl_domestic.py)
  python pipeline_domestic.py --country US --from-existing # loc tu raw/ + raw_dep/ da cao truoc do
Ket qua: out_domestic/<CC>/  (xem analysis_core.py)
"""
import argparse, glob
from cleaning import load_airports, load_records, clean, nodes_edges
from analysis_core import analyze


def main():
    ap_ = argparse.ArgumentParser()
    ap_.add_argument("--country", required=True)
    ap_.add_argument("--from-existing", action="store_true")
    a = ap_.parse_args()
    cc = a.country.upper()
    files = (sorted(glob.glob("raw/flights_*.json")) + sorted(glob.glob("raw_dep/dep_*.json"))) if a.from_existing \
        else sorted(glob.glob(f"raw_domestic/{cc}/*.json"))
    if not files:
        raise SystemExit(f"Khong co du lieu tho cho {cc}. Chay crawl_domestic.py truoc, hoac them --from-existing.")
    ap = load_airports()
    raw = load_records(files)
    print(f"{cc}: {len(files)} file, {len(raw)} ban ghi tho")
    # chan doan vung phu: chuyen cham san bay trong nuoc nhung thieu dau con lai
    in_cc = set(ap[ap.iso_country == cc].index)
    if not raw.empty:
        dep_in = raw.estDepartureAirport.isin(in_cc); arr_in = raw.estArrivalAirport.isin(in_cc)
        print(f"  vung phu: {int((dep_in | arr_in).sum())} ban ghi cham {cc}; thieu san bay den {int((dep_in & raw.estArrivalAirport.isna()).sum())}, "
              f"thieu san bay di {int((arr_in & raw.estDepartureAirport.isna()).sum())}")
    df, log = clean(raw, ap, country=cc)
    if len(df) < 50:
        raise SystemExit(f"Chi con {len(df)} chuyen noi dia sau lam sach: vung phu ADS-B khong du de dung mang {cc}.")
    nodes, edges = nodes_edges(df, ap)
    res = analyze(nodes, edges, df, log, f"out_domestic/{cc}", f"Nội địa {cc}", len(raw))
    print(f"\nXONG out_domestic/{cc}: {res['nodes']} san bay, {res['undirected_edges']} tuyen, {res['clean_flights']} chuyen; "
          f"APL {res['avg_path_length']}, Q {res['modularity_louvain']}")


if __name__ == "__main__":
    main()
