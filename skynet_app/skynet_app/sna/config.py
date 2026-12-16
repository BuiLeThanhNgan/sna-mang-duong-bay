"""Cấu hình chung: đường dẫn dữ liệu, tên cộng đồng, danh mục độ đo."""
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
STATIC_DIR = BASE_DIR / "static"

DATASETS_DIR = DATA_DIR / "datasets"
COMPARE_DIR = DATA_DIR / "compare"
DEFAULT_DATASET = "world"


def dataset_files(key: str) -> dict:
    """Đường dẫn 6 file dữ liệu của một bộ (data/datasets/<key>/)."""
    d = DATASETS_DIR / key
    return {
        "nodes": d / "nodes.csv",
        "edges": d / "edges_weighted.csv",
        "metrics": d / "airport_metrics.csv",
        "results": d / "results.json",
        "cleaning": d / "cleaning_log.json",
        "flights": d / "flights_clean.csv",
        "info": d / "dataset.json",
    }


# Giữ tương thích: FILES = bộ dữ liệu mặc định (mạng toàn cầu)
FILES = dataset_files(DEFAULT_DATASET)

# Tên mặc định cho 8 cộng đồng lớn của mạng toàn cầu (Louvain, seed = 42);
# các bộ khác lấy tên từ dataset.json (tools/build_datasets.py tự đặt).
COMMUNITY_NAMES = {
    0: "Châu Âu",
    1: "Mỹ – miền Đông & Trung",
    2: "Mỹ – miền Tây",
    3: "Châu Á – Trung Đông",
    4: "Canada",
    5: "Úc – New Zealand",
    6: "Mỹ Latinh",
    7: "Bồ Đào Nha (nội địa)",
}

# Các độ đo trung tâm được hỗ trợ ở API xếp hạng.
METRICS = {
    "degree": ("Degree", "Số sân bay bay thẳng (bậc vô hướng)"),
    "in_degree": ("In-degree", "Số sân bay có chuyến bay đến"),
    "out_degree": ("Out-degree", "Số sân bay có chuyến bay đi"),
    "betweenness": ("Betweenness", "Mức độ nằm trên đường ngắn nhất giữa các cặp sân bay"),
    "closeness": ("Closeness", "Nghịch đảo khoảng cách trung bình tới mọi sân bay"),
    "eigenvector": ("Eigenvector", "Kết nối với những sân bay cũng quan trọng"),
    "pagerank": ("PageRank", "Xác suất dừng chân của hành khách bước ngẫu nhiên (có trọng số)"),
    "hub": ("HITS – Hub", "Sân bay gửi chuyến tới nhiều authority"),
    "authority": ("HITS – Authority", "Sân bay nhận chuyến từ nhiều hub"),
    "clustering": ("Clustering", "Mật độ liên kết giữa các láng giềng"),
}

STRATEGIES = {
    "random": "Ngẫu nhiên (sự cố)",
    "degree": "Tấn công theo Degree",
    "betweenness": "Tấn công theo Betweenness",
    "pagerank": "Tấn công theo PageRank",
}

EARTH_RADIUS_KM = 6371.0088
