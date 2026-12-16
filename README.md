# Phân tích mạng đường bay toàn cầu và Việt Nam

**Từ cấu trúc cộng đồng đến bài toán tối đa hoá và ngăn chặn lan truyền**

Đồ án môn *Phân tích mạng xã hội (Social Network Analysis)*, chương trình Thạc sĩ, Trường Đại học Công Thương TP. Hồ Chí Minh (HUIT).
Học viên: **Bùi Lê Thanh Ngân** · GVHD: Thầy **Phạm Nguyễn Huy Phương** · 12/2026

---

## Tóm tắt

Đồ án tự thu thập dữ liệu chuyến bay thật từ hai nguồn, mô hình hoá thành đồ thị (đỉnh = sân bay, cạnh = tuyến bay thẳng, trọng số = số chuyến/ngày) và phân tích:

- **Cấu trúc mạng**: thế giới nhỏ (3,29 chặng; phân cụm 0,414 ≈ 38 lần mạng ngẫu nhiên), phân phối bậc phi tỉ lệ, các sân bay trung tâm (ORD dẫn đầu; IST, ANC, AKL là cầu nối).
- **Cộng đồng**: Louvain cho Q = 0,588 với 11 cộng đồng trên mạng toàn cầu; mạng nội địa Việt Nam là hình sao hai trục HAN – SGN (Q = 0,061, assortativity −0,58).
- **Trục chính – lan truyền**: phương pháp **CC-CELF+** (ứng viên theo cộng đồng Louvain + ứng viên từ tập RR, rồi CELF). Trên mô hình IC, RIS tốt nhất; khi chuyển sang mô hình dịch **SEIR meta-quần thể**, CC-CELF+ đạt 458 sân bay có ổ dịch so với 132 của RIS, và giữ vững qua 10 mạng theo tháng.
- **Ngăn chặn dịch vào Việt Nam**: một điểm sàng lọc đặt ở **SGN** giảm 65% số sân bay bị ảnh hưởng (HAN: 43%); dịch từ ORD/LHR vào Việt Nam theo ba đợt.
- **Quy mô lớn**: trên mạng mở rộng 8.745 sân bay, các kết luận vẫn giữ (3,90 chặng, α ≈ 1,91, Q = 0,654); CC-CELF+ nhanh hơn CELF khoảng 54 lần và vẫn tốt nhất với SEIR (579 so với RIS 116).
- **Kiểm chứng**: quy luật khoảng cách hiệu dụng (Brockmann & Helbing 2013), số khách thật theo sân bay (Spearman 0,97), độ nhạy R0 × số ghế, ablation các thành phần CC-CELF+.

## Dữ liệu

| Bộ dữ liệu | Nguồn | Quy mô |
|---|---|---|
| Mạng toàn cầu | OpenSky Network API, 08–10/10/2026 | 1.402 sân bay, 10.460 tuyến |
| 10 mạng theo tháng | OpenSky, ngày 15 của tháng 1–10/2026 | 919 – 1.160 sân bay mỗi tháng |
| **Mạng mở rộng** (yêu cầu 5.000–10.000 nút) | OpenSky, gộp 10 ngày, gồm sân bay nhỏ và hàng không chung, lõi 2-core | **8.745 sân bay, 61.990 tuyến** |
| Mạng nội địa Việt Nam | Lịch bay ACV, 13 ngày (13–27/11/2026) | 19 sân bay, 53 tuyến, 11.291 chuyến |
| Việt Nam – quốc tế | Lịch bay ACV | 168 sân bay, 339 tuyến |

Dữ liệu thô (`raw*/`) không đưa lên repo vì dung lượng lớn; chạy các script `crawl_*.py` để tải lại. Repo chứa dữ liệu đã làm sạch và kết quả phân tích (`out*/`, `skynet_app/skynet_app/data/`).

## Cấu trúc thư mục

```
crawl_*.py              thu thập dữ liệu (OpenSky, ACV)
process_*.py            làm sạch, dựng đồ thị
analysis*.py, analyze_*.py   độ đo, cộng đồng, phân tích theo tháng / theo ngày
my_algorithms.py        tự cài đặt BFS, Brandes, PageRank, HITS, Louvain
run_im_*.py, im_lib.py, sna_influence.py   tối đa hoá / ngăn chặn lan truyền, SEIR
run_validate.py, validate_airports.py, run_covid_validate.py   kiểm chứng
process_extended.py, run_im_large.py, run_components.py, make_fig_ext_fa2.py   mạng mở rộng 8.745 nút, thành phần liên thông, hình Gephi (Chương 15)
out*/                   kết quả (CSV, JSON, hình)
project Gephi/          file Gephi
skynet_app/skynet_app/  ứng dụng web SkyNet Explorer (Flask + Leaflet + deck.gl)
README_CHAY_LAI.txt     thứ tự chạy lại toàn bộ đồ án
```

## Chạy ứng dụng demo SkyNet Explorer

```bash
cd skynet_app/skynet_app
pip install -r requirements.txt
python app.py            # mở http://127.0.0.1:5000
```

Ứng dụng chạy được không cần Internet (thư viện và ảnh nền bản đồ đã đóng gói trong `static/vendor`). Các trang: Tổng quan (bản đồ 2D/3D), Sân bay, Tìm đường, Xếp hạng, Cộng đồng, Độ bền, Dịch bệnh (lan truyền), **Gợi ý** (dự đoán liên kết: RA, Adamic–Adar, Jaccard, PA – tuyến mới tiềm năng và sân bay tương tự), So sánh, Nghiên cứu.

## Chạy lại phân tích

```bash
pip install pandas numpy networkx matplotlib python-igraph leidenalg scikit-learn requests
```

Xem thứ tự lệnh đầy đủ trong `README_CHAY_LAI.txt`. Để thu thập lại dữ liệu OpenSky, tạo `credentials.json` theo mẫu `credentials.example.json` (khoá API lấy ở trang Account của OpenSky). **Không đưa `credentials.json` lên GitHub** – file này đã có trong `.gitignore`.

## Nguồn dữ liệu và thư viện bên thứ ba

- **OpenSky Network** – dữ liệu chuyến bay, dùng cho mục đích nghiên cứu phi thương mại. Trích dẫn: M. Schäfer, M. Strohmeier, V. Lenders, I. Martinovic, M. Wilhelm. *Bringing Up OpenSky: A Large-scale ADS-B Sensor Network for Research*. IPSN 2014.
- **ACV – Tổng công ty Cảng hàng không Việt Nam** – lịch bay công khai trên acv.vn.
- **OurAirports** – danh mục sân bay (public domain).
- **Natural Earth**, **NASA Blue Marble / Black Marble** – nền bản đồ (public domain).
- **deck.gl** (MIT), **Leaflet** (BSD-2), **topojson-client** (ISC) – xem giấy phép kèm trong `static/vendor`.

## Trích dẫn

```
Bùi Lê Thanh Ngân (2026). Phân tích mạng đường bay toàn cầu và Việt Nam: từ cấu trúc cộng đồng
đến bài toán tối đa hoá và ngăn chặn lan truyền. Đồ án môn Phân tích mạng xã hội, HUIT.
```

## Giấy phép

Mã nguồn: MIT (xem `LICENSE`). Dữ liệu tuân theo điều khoản của nguồn gốc.
