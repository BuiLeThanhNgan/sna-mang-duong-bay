HƯỚNG DẪN CHẠY LẠI TOÀN BỘ ĐỒ ÁN – MẠNG ĐƯỜNG BAY (SNA)
Thư mục: SNA_DoAn_OpenSky\SNA_DoAn_OpenSky   (Python 3.10+; pip install -r skynet_app\skynet_app\requirements.txt
           cùng pandas numpy networkx matplotlib python-igraph leidenalg gensim scikit-learn)

1. THU THẬP DỮ LIỆU
   - Mạng toàn cầu (OpenSky, cần credentials.json):  python crawl_opensky.py ; python crawl_departures.py
   - Theo tháng:                                        python crawl_seasonal.py
   - Việt Nam (ACV, chạy tự động hằng ngày lúc 8:00 bằng Task Scheduler "SNA_ACV_crawl"):  python crawl_acv.py
     -> dữ liệu thô ở raw_acv\<ngày bay>\..., nhật ký raw_acv\crawl_log.txt

2. LÀM SẠCH VÀ PHÂN TÍCH CƠ BẢN
   python process_opensky.py ; python analysis.py           -> out\
   python analyze_monthly.py                                -> out_season\
   python process_acv.py                                    -> out_acv\       (mạng nội địa)
   python analyze_acv_daily.py                              -> out_acv_daily\ (theo ngày)
   python process_acv_intl.py --world out                   -> out_acv_intl\  (Việt Nam – quốc tế)

3. THỰC NGHIỆM (Chương 12 – 13)
   TRỤC CHÍNH (tối đa hoá / ngăn chặn lan truyền):
     python run_im_v2.py        -> out_influence\im_v2.json     (CELF, CC-CELF, RIS; IC/LT)
     python run_im_v3.py        -> out_influence\im_v3.json     (CC-CELF+, cận trên, kiểm tra submodular, mở rộng)  ~25 phút
     python run_im_seir.py      -> out_influence\im_seir.json   (mô hình dịch bệnh SEIR)                            ~20 phút
     python make_fig_im3.py     -> vẽ lại Hình trục chính (chỉ mạng đường bay)
     python run_im_season.py    -> out_influence\im_season.json (kiểm tra trục chính trên 10 mạng theo tháng) ~7 phút
     python run_import_vn.py    -> out_influence\import_vn.json (dịch từ ORD/LHR/ICN/BKK lan vào sân bay Việt Nam) ~3 phút
                                   sau đó chép import_vn.json vào skynet_app\skynet_app\static\research\
     python run_validate.py edist ; python run_validate.py sens ; python run_validate.py ablate ; python make_fig_validate.py
                                -> out_influence\validate_*.json (khoảng cách hiệu dụng, độ nhạy R0/số ghế, tách thành phần CC-CELF+) ~10 phút
     python validate_airports.py -> out_influence\validate_airports.json (số chuyến ACV so với số khách thật theo sân bay)
     python reduce_covid.py ; python run_covid_validate.py -> out_influence\covid_validate.json (thử kiểm chứng COVID-19 2020, cần raw_covid\flightlist_*.csv.gz)
     python run_influence.py    -> out_influence\results.json   (ngăn chặn lan truyền vào Việt Nam)
   MẠNG MỞ RỘNG 8.745 NÚT (yêu cầu 5.000–10.000 nút, Chương 15):
     python process_extended.py -> out_ext\        (gộp 10 ngày raw_season, giữ cả sân bay nhỏ, lõi 2-core)  ~13 phút
     python run_im_large.py     -> out_influence\im_ext_large.json (IC + SEIR, khoảng tin cậy 95%)          ~12 phút
     python run_components.py   -> out_ext\components.json (thành phần liên thông yếu/mạnh, bow-tie)        ~2 phút
     python make_fig_ext_fa2.py -> out_ext\fig_fa2_communities.png + network_fa2.gexf (bố cục ForceAtlas2, mở bằng Gephi) ~5 phút (pip install fa2_modified)
                                   dùng thư mục raw_season\ (nếu chưa có thì giải nén raw_season.zip)
   KHÁC:
     python run_temporal.py ; python run_dynamic.py ; python run_lp_v2.py     -> out_temporal\
     python run_cd_static.py    -> out_cd\
     python run_lp_static.py ; python run_multilayer.py                       -> out_temporal\
     python run_im_ext.py       -> out_influence\im_ext.json

4. CẬP NHẬT ỨNG DỤNG
   python build_research.py skynet_app\skynet_app        (trang Nghiên cứu)
   cd skynet_app\skynet_app
   REM chép out_ext\{nodes,edges_weighted,airport_metrics,results,cleaning_log,flights_clean} vào data\datasets\ext\ (đã có sẵn)
   python tools\build_datasets.py --vn ..\..\out_acv --vn-daily ..\..\out_acv_daily --vn-intl ..\..\out_acv_intl --crawl-log ..\..\raw_acv\crawl_log.txt --airports ..\..\raw\airports.csv
   python app.py              -> mở http://127.0.0.1:5000  (Ctrl+F5 nếu giao diện chưa đổi)

Ghi chú: mọi số liệu trong báo cáo được lấy tự động từ các file .json ở trên, nên chạy lại bước 2–3 là báo cáo và ứng dụng cập nhật theo.
