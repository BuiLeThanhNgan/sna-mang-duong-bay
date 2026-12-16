DO AN SNA - MANG LUOI DUONG BAY HANG KHONG (du lieu tu cao qua API OpenSky Network)

0) pip install requests pandas networkx matplotlib numpy scipy
1) Dat credentials.json (tai tu trang Account cua OpenSky) vao thu muc nay
2) CAO DU LIEU
   python crawl_opensky.py --start 2026-10-08 --test        (chay thu)
   python crawl_opensky.py --start 2026-10-08 --days 3      (-> raw/, 181.520 ban ghi)
   python crawl_departures.py --start 2026-10-08            (-> raw_dep/, 67.501 ban ghi)
3) XU LY DU LIEU:  python process_opensky.py   (-> out/flights_clean.csv, nodes.csv, edges_weighted.csv, cleaning_log.json)
4) PHAN TICH SNA:  python analysis.py          (-> out/airport_metrics.csv, results.json, air_network.gexf/.graphml)
5) VE HINH:        python figures.py           (-> out/fig*.png)
Ung dung minh hoa (ban day du): thu muc skynet_app/
  - Windows: nhay dup skynet_app/run.bat (tu cai thu vien, mo http://127.0.0.1:5000)
  - Hoac: cd skynet_app ; pip install -r requirements.txt ; python app.py
  - Kiem thu API: python -m pytest -q
  - Xem them skynet_app/README.md
Ban nhanh mot tep (khong can Python): mo out/skynet_explorer.html bang trinh duyet.
Ket qua trong out/ la tu du lieu cao ngay 08-10/10/2026.
