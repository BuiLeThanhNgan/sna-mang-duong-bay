# SkyNet Explorer – Ứng dụng demo phân tích mạng đường bay

Ứng dụng web minh hoạ đồ án **Phân tích mạng xã hội**, gồm 6 bộ dữ liệu tự thu thập, chọn ở ô
**bộ dữ liệu** trên thanh trên cùng:

| Bộ | Nguồn | Quy mô |
|---|---|---|
| Toàn cầu (08–10/10/2026) | OpenSky Network REST API | 249.021 bản ghi → 79.840 chuyến; 1.402 sân bay, 10.460 tuyến |
| Nội địa Việt Nam (13–14/11/2026) | API lịch bay ACV (acv.vn) | 8.737 bản ghi → 1.656 chuyến; 19 sân bay, 50 tuyến |
| 4 mùa (15/01, 15/04, 15/07, 15/10/2026) | OpenSky Network | 285.581 bản ghi; 991–1.158 sân bay mỗi đợt |

Trang **So sánh** đặt các mạng cạnh nhau: bảng chỉ số, thay đổi theo mùa (Jaccard tập tuyến,
thứ hạng hub, tuyến chỉ có ở một mùa) và so sánh mạng toàn cầu với mạng nội địa.

## Chạy nhanh (Windows)
1. Cài Python 3.10+ (tick “Add Python to PATH”).
2. Nháy đúp `run.bat`. Trình duyệt tự mở `http://127.0.0.1:5000`.

Hoặc chạy thủ công:
```
pip install -r requirements.txt
python app.py              # --port 8000 để đổi cổng, --no-browser để không tự mở trình duyệt
```
Kiểm thử API: `python -m pytest -q`

## Chức năng
| Trang | Nội dung | Kiến thức SNA |
|---|---|---|
| Tổng quan | KPI toàn mạng, phễu làm sạch, phân phối bậc log–log, độ dài đường đi, cộng đồng, hãng bay, độ bền, so sánh thuật toán | density, APL, diameter, clustering, power-law, modularity |
| Sân bay | Hồ sơ: 10 độ đo + thứ hạng, vai trò (hub / cầu nối / điểm đến), mạng ego, hãng khai thác, điểm bay thẳng | degree, betweenness, closeness, eigenvector, PageRank, HITS, ego network |
| Tìm đường | k phương án (thuật toán Yen), ít chặng hoặc ngắn nhất theo km, tránh sân bay, đếm số đường ngắn nhất σ | BFS, Dijkstra, shortest path |
| Xếp hạng | Top N theo độ đo, lọc cộng đồng / quốc gia, Δ so với degree, cầu nối bất thường, tải CSV | centrality |
| Cộng đồng | Mật độ nội bộ, conductance, hub, cửa ngõ liên vùng, liên kết giữa cộng đồng | Louvain, modularity |
| Độ bền mạng | Loại sân bay theo chiến lược hoặc đóng cửa sân bay cụ thể; GCC, số thành phần, cặp còn nối được, đường cong | robustness, connected components |
| So sánh | Bảng chỉ số 6 mạng, biểu đồ theo mùa, Jaccard, thứ hạng hub, toàn cầu ↔ Việt Nam | temporal network, robustness |
| Phương pháp | Pipeline dữ liệu, thuật toán, danh sách API | |

Mọi trang đều chạy trên bộ dữ liệu đang chọn. Mở thẳng một bộ bằng `http://127.0.0.1:5000/?ds=vn`.
URL có thể chia sẻ, ví dụ `#/route/HAN/JFK?mode=km&avoid=ICN`, `#/airport/HAN`, `#/sim?strategy=degree&n=126`.

## Kiến trúc
```
static/          Giao diện: HTML, CSS, JavaScript (ES modules), bản đồ Leaflet + Natural Earth (chạy offline)
  js/api.js        gọi REST API (có cache)
  js/map.js        bản đồ, cung vòng lớn, tô màu cộng đồng / betweenness
  js/views/*.js    7 trang chức năng
app.py           Flask REST API (tầng giao tiếp)
sna/network.py   Lớp AirNetwork: NetworkX + pandas (tầng phân tích)
sna/config.py    Đường dẫn, tên cộng đồng, danh mục độ đo
sna/datasets.py  Danh mục bộ dữ liệu (nạp lười) + dữ liệu trang So sánh
data/datasets/<bộ>/  Đầu ra pipeline cho từng bộ (nodes, edges, metrics, results, dataset.json)
data/compare/    season_compare.json, season_summary.csv (analyze_seasonal.py)
tools/build_datasets.py  Đóng gói kết quả phân tích mới vào data/datasets
tests/           Kiểm thử pytest cho API
```

## REST API
| Endpoint | Mô tả |
|---|---|
| `GET /api/datasets` | Danh mục bộ dữ liệu |
| `GET /api/compare` | Dữ liệu trang So sánh |
| `GET /api/meta` | Chỉ số toàn mạng |
| `GET /api/geo` | Toạ độ sân bay và cạnh |
| `GET /api/search?q=` | Tìm sân bay |
| `GET /api/airport/<code>` | Hồ sơ sân bay |
| `GET /api/route?from=&to=&mode=hops\|km&avoid=&k=` | Tìm đường |
| `GET /api/ranking?metric=&community=&country=&limit=` | Xếp hạng (`/api/ranking.csv` để tải) |
| `GET /api/community/<id>` | Thống kê cộng đồng |
| `GET /api/simulate?strategy=&n=&closed=` | Mô phỏng loại bỏ sân bay |
| `GET /api/curve?strategy=` | Đường cong độ bền |

Mọi endpoint (trừ `/api/datasets`, `/api/compare`) nhận thêm `?ds=<bộ>`: `world` (mặc định), `vn`,
`s2026-01-15`, `s2026-04-15`, `s2026-07-15`, `s2026-10-15`. Lỗi trả về JSON `{"error": "..."}` với mã 400 / 404.

## Nguồn dữ liệu
- OpenSky Network – `/flights/all`, `/flights/departure` (08–10/10/2026, UTC)
- OurAirports – danh mục sân bay
- Natural Earth (gói world-atlas) – nền bản đồ; Leaflet 1.9.4
- ACV – API lịch bay `acv.vn/api/proxy` (22 cảng hàng không, cào hằng ngày)

## Cập nhật dữ liệu mới
Sau khi cào thêm (ví dụ ACV thêm nhiều ngày) và chạy lại phân tích, đóng gói vào ứng dụng
(chạy ở thư mục đồ án `SNA_DoAn_OpenSky`):
```
python process_acv.py                                   # -> out_acv/
python analyze_seasonal.py --full                       # -> out_season/<đợt>/
python analyze_monthly.py                               # xu hướng theo tháng (nếu cào > 4 đợt)
python analyze_acv_daily.py                             # -> out_acv_daily/ (ngày thường – cuối tuần)
python skynet_app/tools/build_datasets.py --vn out_acv --seasons out_season --vn-daily out_acv_daily --airports raw/airports.csv
```
Khi có hơn 4 đợt, nhóm "Theo mùa" tự đổi thành "Theo tháng". Trang So sánh tự thêm phần
"Mạng nội địa theo ngày" khi có dữ liệu `--vn-daily`.
