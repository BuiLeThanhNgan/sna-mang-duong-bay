// Phương pháp: pipeline dữ liệu, thuật toán, danh sách REST API.
import { fmtInt, html, raw } from '../util.js';

const API = [
  ['GET /api/datasets', 'Danh mục bộ dữ liệu: toàn cầu, nội địa Việt Nam, 10 tháng'],
  ['GET /api/compare', 'Chỉ số của mọi bộ + so sánh theo mùa (Jaccard, thứ hạng hub)'],
  ['GET /api/meta?ds=', 'Chỉ số toàn mạng, phân phối bậc, độ dài đường đi, cộng đồng, nhật ký làm sạch'],
  ['GET /api/geo?ds=', 'Toạ độ sân bay và danh sách cạnh cho bản đồ'],
  ['GET /api/search?q=', 'Tìm sân bay theo mã IATA/ICAO, thành phố, quốc gia'],
  ['GET /api/airport/<code>', 'Hồ sơ: 10 độ đo, thứ hạng, vai trò, mạng ego, hãng bay, điểm bay thẳng'],
  ['GET /api/route?from=&to=&mode=&avoid=&k=', 'k đường ngắn nhất (Yen), theo số chặng hoặc km, tránh sân bay'],
  ['GET /api/ranking?metric=&community=&country=', 'Xếp hạng theo độ đo; /api/ranking.csv để tải CSV'],
  ['GET /api/community/<id>', 'Mật độ, conductance, hub, cửa ngõ liên vùng của cộng đồng'],
  ['GET /api/simulate?strategy=&n=&closed=', 'Loại n sân bay theo chiến lược + đóng cửa tuỳ chọn'],
  ['GET /api/curve?strategy=', 'Đường cong GCC khi loại 0–30% sân bay'],
];

const ALGOS = [
  ['Degree', 'Số láng giềng trực tiếp', 'G.degree()'],
  ['Betweenness', 'Σ σ<sub>st</sub>(v) / σ<sub>st</sub> – thuật toán Brandes O(nm)', 'nx.betweenness_centrality'],
  ['Closeness', '(n−1) / Σ d(v,u), chuẩn hoá Wasserman–Faust', 'nx.closeness_centrality'],
  ['Eigenvector', 'Vector riêng ứng với trị riêng lớn nhất của ma trận kề', 'nx.eigenvector_centrality'],
  ['PageRank', 'Bước ngẫu nhiên có trọng số, hệ số tắt d = 0,85', 'nx.pagerank(weight)'],
  ['HITS', 'Hub và authority lặp tương hỗ trên đồ thị có hướng', 'nx.hits'],
  ['Clustering', 'Tỉ lệ tam giác quanh một nút', 'nx.clustering'],
  ['Louvain', 'Tối đa hoá modularity theo hai pha, seed = 42', 'louvain_communities'],
  ['Tìm đường', 'BFS (số chặng), Dijkstra (km), Yen (k phương án)', 'nx.shortest_simple_paths'],
  ['Độ bền', 'Loại nút tĩnh theo thứ hạng ban đầu, đo GCC', 'nx.connected_components'],
  ['Tự cài đặt', 'BFS, Brandes, PageRank lặp luỹ thừa, HITS, modularity viết tay – sai số so với NetworkX dưới 10<sup>−9</sup>', 'my_algorithms.py'],
];

export function renderAbout(ctx) {
  ctx.setWide(true);
  const k = ctx.meta.kpi;
  ctx.board.innerHTML = html`
  <div class="board-inner">
    <div class="bhead"><div>
      <p class="eyebrow">Phương pháp</p>
      <h1>Từ API đến ứng dụng</h1>
      <p>Toàn bộ dữ liệu được tự thu thập từ nguồn chính thống – OpenSky Network REST API (OAuth2) cho mạng toàn cầu và theo mùa, API lịch bay của Tổng công ty Cảng hàng không Việt Nam (ACV) cho mạng nội địa – và tự xử lý; không dùng bộ dữ liệu làm sạch sẵn.</p>
    </div></div>

    <div class="pipeline" style="margin-bottom:14px">
      <div class="pstep"><h4>Thu thập</h4><p><code>crawl_opensky.py</code>, <code>crawl_departures.py</code>: mạng toàn cầu.<br><code>crawl_seasonal.py</code>: theo tháng (10 đợt).<br><code>crawl_acv.py</code>: 22 cảng ACV, chạy hằng ngày.</p></div>
      <div class="pstep"><h4>Làm sạch</h4><p><code>process_opensky.py</code> / <code>cleaning.py</code>: 7 bước; <code>process_acv.py</code>: 7 bước. Bộ đang xem: ${fmtInt(k.raw_records)} → ${fmtInt(k.clean_flights)} chuyến.</p></div>
      <div class="pstep"><h4>Mô hình hoá</h4><p>Đồ thị có hướng, trọng số = số chuyến. ${fmtInt(k.airports)} nút, ${fmtInt(k.directed_routes)} cạnh có hướng.</p></div>
      <div class="pstep"><h4>Phân tích</h4><p><code>analysis.py</code>, <code>analysis_core.py</code>: độ đo, cộng đồng, độ bền, GEXF; <code>analyze_seasonal.py</code>: so sánh theo mùa.</p></div>
      <div class="pstep"><h4>Ứng dụng</h4><p><code>app.py</code> (Flask + NetworkX) phục vụ REST API; giao diện Leaflet gọi API.</p></div>
    </div>

    <div class="grid2">
      <section class="card">
        <h3>Thuật toán sử dụng</h3><p class="sub">Thư viện NetworkX 3.x</p>
        <table class="tbl"><thead><tr><th>Độ đo / tác vụ</th><th>Ý nghĩa / công thức</th><th>Hàm</th></tr></thead>
        <tbody>${ALGOS.map(([a, b, c]) => raw(html`<tr style="cursor:default"><td><b>${a}</b></td><td>${raw(b)}</td><td><code>${c}</code></td></tr>`))}</tbody></table>
      </section>
      <section class="card">
        <h3>REST API của ứng dụng</h3><p class="sub">Trả về JSON, mã lỗi 400 / 404 kèm thông báo tiếng Việt</p>
        <table class="tbl api"><tbody>${API.map(([a, b]) => raw(html`<tr style="cursor:default"><td><code>${a}</code></td><td>${b}</td></tr>`))}</tbody></table>
        <div class="sec"><h3>Kiến trúc</h3>
          <p class="sub" style="margin:0">Trình duyệt (HTML/CSS/JS, Leaflet) ⇄ Flask REST API ⇄ lớp <code>AirNetwork</code> (NetworkX, pandas) ⇄ dữ liệu CSV/JSON đã xử lý. Có bộ kiểm thử <code>pytest</code> cho API.</p></div>
      </section>
    </div>

    <section class="card">
      <h3>Hạn chế của dữ liệu</h3>
      <ul style="margin:6px 0 0;padding-left:18px;color:var(--ink2)">
        <li>OpenSky dựa trên trạm thu ADS-B tình nguyện: vùng phủ dày ở Mỹ, châu Âu; thưa ở châu Á, gần như không có ở Trung Quốc, TP.HCM, Đà Nẵng.</li>
        <li><code>/flights/all</code> chỉ trả chuyến nằm trọn trong cửa sổ 2 giờ, nên chuyến dài được bổ sung từ 87 hub trong 2 ngày.</li>
        <li>Mạng toàn cầu phản ánh 3 ngày; mỗi đợt theo mùa chỉ là 1 ngày, nên tuyến tần suất thấp có thể không xuất hiện đúng ngày lấy mẫu.</li>
        <li>OpenSky ước lượng sân bay từ vị trí ADS-B gần nhất: một số ngày chuyến bay đến Changi, Lisbon bị gán cho sân bay quân sự lân cận (QPG, LPAR, LPMT).</li>
        <li>API ACV chỉ cho lấy hôm qua – hôm nay – ngày mai, nên mạng nội địa phải cào hằng ngày và tích luỹ dần.</li>
      </ul>
    </section>
  </div>`;
}
