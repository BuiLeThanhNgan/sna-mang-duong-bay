"""Tong hop ket qua thuc nghiem -> skynet_app/static/research/research.json + hinh (trang Nghien cuu cua ung dung).
Chay: python build_research.py <thu muc skynet_app>"""
import json, shutil, sys, os
APP = sys.argv[1] if len(sys.argv) > 1 else "skynet_app/skynet_app"
D = os.path.join(APP, "static", "research"); os.makedirs(D, exist_ok=True)
J = lambda p: json.load(open(p, encoding="utf-8"))
f = lambda x, n=2: f"{x:,.{n}f}".replace(",", "X").replace(".", ",").replace("X", ".")
cd = J("out_cd/cd_static.json"); im = J("out_influence/im_v2.json"); ext = J("out_influence/im_ext.json")
blk = J("out_influence/results.json")["blocking"]; dy = J("out_temporal/dynamic.json"); tm = J("out_temporal/results.json")
ml = J("out_temporal/multilayer.json"); lps = J("out_temporal/lp_static.json"); lpt = J("out_temporal/lp_v2.json")
figs = {"fig_im3.png": "out_influence", "fig_im_seir.png": "out_influence", "fig_cd_static.png": "out_cd", "fig_im2_curves.png": "out_influence", "fig_im2_runtime.png": "out_influence", "fig_block_vn.png": "out_influence",
        "fig_im_ext.png": "out_influence", "fig_dyn.png": "out_temporal", "fig_multilayer.png": "out_temporal", "fig_lp_static.png": "out_temporal",
        "fig_lp_v2.png": "out_temporal"}
for k, v in figs.items(): shutil.copy2(os.path.join(v, k), os.path.join(D, k))

W = im["world_IC"]["methods"]; V = im["vn_IC"]["methods"]; cv = blk["curves"]
B = ext["budget"]["budgets"]; dv = ext["diversity"]; mx = ext["multiplex"]["deltas"]
S_ = dy["synthetic"]["methods"]; A_ = dy["acv_daily"]["methods"]
mc = ml["community"]; mlp = ml["link_prediction"]["summary"]
T = []
T.append({"no": 1, "title": "Phát hiện cộng đồng", "img": "fig_cd_static.png",
          "question": "Phương pháp nào cho cộng đồng chất lượng cao và ổn định trên các mạng có cấu trúc khác nhau?",
          "proposal": "Leiden đa độ phân giải chọn γ theo độ ổn định (NMI giữa nhiều lần chạy).",
          "kpis": [["NMI LFR μ=0,5 (đề xuất)", f(cd['LFR μ=0.5']['methods']['Leiden đa độ phân giải (đề xuất)']['NMI'], 3)],
                   ["NMI LFR μ=0,5 (Leiden)", f(cd['LFR μ=0.5']['methods']['Leiden']['NMI'], 3)],
                   ["Ổn định VN mở rộng", f"{f(cd['VN mở rộng']['methods']['Leiden đa độ phân giải (đề xuất)']['on_dinh'], 2)} vs {f(cd['VN mở rộng']['methods']['Leiden']['on_dinh'], 2)}"]],
          "verdict": f"Trên LFR khó (μ = 0,5) đề xuất tăng NMI khoảng {cd['LFR μ=0.5']['methods']['Leiden đa độ phân giải (đề xuất)']['NMI'] / cd['LFR μ=0.5']['methods']['Leiden']['NMI'] - 1:.0%} so với Leiden; trên mạng VN mở rộng độ ổn định đạt {f(cd['VN mở rộng']['methods']['Leiden đa độ phân giải (đề xuất)']['on_dinh'])} thay vì {f(cd['VN mở rộng']['methods']['Leiden']['on_dinh'])}. Trên mạng dễ, mọi phương pháp tương đương.",
          "fail": f"Trên mạng toàn cầu Q giảm nhẹ ({f(cd['Toàn cầu']['methods']['Leiden đa độ phân giải (đề xuất)']['Q'],3)} so với {f(cd['Toàn cầu']['methods']['Leiden']['Q'],3)}) vì γ được chọn ưu tiên ổn định; Label Propagation sụp về 1 cộng đồng trên mạng hình sao."})
T.append({"no": 2, "title": "Dự đoán liên kết (GAE/VGAE)", "img": "fig_lp_static.png",
          "question": "Biểu diễn nút học được có tốt hơn độ đo truyền thống không?",
          "proposal": "Lai GAE + độ đo cấu trúc (CN, AA, PA) bằng hồi quy logistic học trên tập kiểm định.",
          "kpis": [["AUC toàn cầu (đề xuất)", f(lps['Toàn cầu']['methods']['Lai GAE + cấu trúc (đề xuất)']['AUC'], 3)],
                   ["AUC toàn cầu (GAE)", f(lps['Toàn cầu']['methods']['GAE']['AUC'], 3)],
                   ["AP 1:10 VN mở rộng", f(lps['VN mở rộng']['methods']['Lai GAE + cấu trúc (đề xuất)']['AP_1:10'], 3)]],
          "verdict": "GAE vượt các độ đo truyền thống trên mạng toàn cầu; mô hình lai tốt nhất trên cả hai mạng đường bay (trên VN mở rộng chỉ nhỉnh Preferential Attachment rất ít).",
          "fail": "Trên Les Misérables, Adamic–Adar (0,978) vẫn nhỉnh hơn mô hình lai (0,964); VGAE kém GAE trên mạng nhỏ VN."})
v3 = J("out_influence/im_v3.json")["nets"]; PX = "CC-CELF+ (đề xuất)"
W3, V3, F3 = v3["Toàn cầu – IC"]["methods"], v3["VN mở rộng – IC"]["methods"], v3["Facebook – IC (WC)"]["methods"]
SE = J("out_influence/im_seir.json")["Toàn cầu"]["methods"]
T.append({"no": 3, "title": "Tối đa hoá ảnh hưởng · trục chính", "img": "fig_im3.png", "imgs": ["fig_im_seir.png", "fig_im3.png"], "demo": "#/epidemic", "main": True,
          "question": "Chọn k sân bay nguồn để một tác nhân (dịch bệnh, sự cố) lan rộng nhất, với chi phí tính toán thấp và chất lượng nghiệm kiểm chứng được?",
          "proposal": "CC-CELF+: ứng viên lấy từ hai nguồn (5 đỉnh/cộng đồng Louvain + 3k đỉnh đầu của tham lam trên 2.000 tập RR thí điểm), rồi CELF.",
          "kpis": [["VN mở rộng: CC-CELF → CC-CELF+", f"{f(V3['CC-CELF']['sigma_TB'],1)} → {f(V3[PX]['sigma_TB'],1)}"],
                   ["Toàn cầu: CELF → CC-CELF+", f"{f(W3['CELF']['sigma_TB'],1)} → {f(W3[PX]['sigma_TB'],1)} ({W3['CELF']['giay_TB'] / W3[PX]['giay_TB']:.0f}× nhanh)"],
                   ["Chứng nhận RIS (toàn cầu)", f"≥ {W3['RIS']['ti_le_chung_nhan']:.0%} tối ưu"],
                   ["SEIR toàn cầu: CC-CELF+ / CELF / RIS thay thế", f"{f(SE['CC-CELF+ (đề xuất)']['f_TB'],0)} / {f(SE['CELF (SEIR)']['f_TB'],0)} / {f(SE['RIS trên IC thay thế']['f_TB'],0)}"],
                   ["Kiểm tra 10 tháng (SEIR): CC-CELF+ tốt nhất", f"{J('out_influence/im_season.json')['tong_hop']['SEIR']['CC-CELF+ (đề xuất)']['so_thang_tot_nhat']}/10 tháng"],
                   ["SEIR: thời gian CELF → CC-CELF+", f"{f(SE['CELF (SEIR)']['giay_TB'],0)}s → {f(SE['CC-CELF+ (đề xuất)']['giay_TB'],0)}s"]],
          "verdict": "Mạng toàn cầu và mạng Việt Nam, mô hình IC/LT và mô hình dịch bệnh SEIR, 3 hạt giống. CC-CELF+ sửa được thất bại của CC-CELF trên mạng hình sao và ổn định nhất trong nhóm dựa trên mô phỏng; cận trên theo dữ liệu chứng nhận nghiệm gần tối ưu hơn nhiều so với bảo đảm 63%.",
          "fail": "Trên mô hình IC/LT, RIS vẫn tốt nhất và nhanh hơn hàng chục lần. Trên mô hình dịch bệnh SEIR (không có tập RR), RIS qua mô hình thay thế tụt mạnh còn CC-CELF+ ngang CELF; nhưng trên mạng VN nhỏ, CC-CELF+ không hơn được Degree."})
T.append({"no": 4, "title": "Ngăn chặn lan truyền", "img": "fig_block_vn.png",
          "question": "Đặt k điểm sàng lọc ở sân bay nào để chặn lan truyền từ nước ngoài vào Việt Nam?",
          "proposal": "Tham lam + CELF trên phân bố nguồn theo lưu lượng quốc tế.",
          "kpis": [["Không chặn", f(cv['Tham lam CELF'][0])], [f"k = 1 tham lam ({blk['sets']['Tham lam CELF'][0]})", f(cv['Tham lam CELF'][1])], [f"k = 1 heuristic ({blk['sets']['Degree'][0]})", f(cv['Degree'][1])]],
          "verdict": f"Một điểm sàng lọc nên đặt ở {blk['sets']['Tham lam CELF'][0]} (hub nội địa, −{1 - cv['Tham lam CELF'][1] / cv['Tham lam CELF'][0]:.0%}) thay vì {blk['sets']['Degree'][0]} (cửa ngõ quốc tế lớn nhất, −{1 - cv['Degree'][1] / cv['Degree'][0]:.0%}).",
          "fail": "Hàm giảm lan truyền không submodular nên tham lam không có bảo đảm (1 − 1/e); mạng nhỏ nên mọi chiến lược hội tụ từ k = 2."})
T.append({"no": 5, "title": "Cộng đồng trong mạng động", "img": "fig_dyn.png",
          "question": "Cộng đồng thay đổi thế nào theo ngày; làm sao vừa ổn định vừa phát hiện kịp sự kiện?",
          "proposal": "Leiden trên đồ thị làm mượt theo thời gian + theo dõi danh tính cộng đồng bằng Jaccard.",
          "kpis": [["NMI ngày–ngày (đề xuất)", f(A_['Leiden làm mượt (đề xuất)']['NMI_lien_tiep_TB'], 3)], ["NMI ngày–ngày (Leiden)", f(A_['Leiden độc lập']['NMI_lien_tiep_TB'], 3)],
                   ["NMI nhãn thật SBM", f(S_['Leiden làm mượt (đề xuất)']['NMI_TB'], 3)]],
          "verdict": f"Làm mượt tăng ổn định giữa các ngày khoảng {f(A_['Leiden làm mượt (đề xuất)']['NMI_lien_tiep_TB'] / A_['Leiden độc lập']['NMI_lien_tiep_TB'], 1)} lần mà Q gần như không đổi; ít sự kiện giả nhất trên mạng tổng hợp.",
          "fail": "Phát hiện sự kiện tách bị trễ; cộng đồng nội địa không có ý nghĩa thống kê so với mô hình rỗng (p = " + f(tm['null_model']['noi_dia']['p_mot_phia'], 2) + ")."})
T.append({"no": 11, "title": "Cộng đồng đa lớp theo hãng bay", "img": "fig_multilayer.png",
          "question": "Kết hợp các lớp hãng bay có cho cộng đồng tốt hơn từng lớp riêng?",
          "proposal": "Leiden multiplex với trọng số lớp học theo Q riêng × độ phủ của lớp.",
          "kpis": [["Ổn định (đề xuất)", f(mc['Multiplex, trọng số lớp học được (đề xuất)']['on_dinh'], 3)], ["Ổn định (gộp lớp)", f(mc['Gộp tất cả lớp']['on_dinh'], 3)],
                   ["NMI khi lớp VJ nhiễu 30%", f"{f(mc['Multiplex, trọng số lớp học được (đề xuất)']['NMI_khi_lop_VJ_nhieu_30'],2)} vs {f(mc['Gộp tất cả lớp']['NMI_khi_lop_VJ_nhieu_30'],2)}"]],
          "verdict": "Trọng số lớp học được cho phân hoạch gần như hoàn toàn ổn định và chịu nhiễu tốt hơn cách gộp lớp.",
          "fail": f"Q trên mạng gộp thấp hơn cách gộp lớp ({f(mc['Multiplex, trọng số lớp học được (đề xuất)']['Q_mang_gop'],3)} so với {f(mc['Gộp tất cả lớp']['Q_mang_gop'],3)}) vì giảm trọng số các lớp nhỏ (Sun PhuQuoc, Vietravel)."})
T.append({"no": 12, "title": "Tối đa hoá ảnh hưởng đa lớp", "img": "fig_im_ext.png",
          "question": "Chọn nguồn có tính đến từng hãng bay có tốt hơn mạng gộp?",
          "proposal": "RIS trên siêu đồ thị (sân bay, hãng) với xác suất chuyển hãng δ.",
          "kpis": [[f"δ = 0,05: đa lớp / gộp", f"{f(mx['0.05']['RIS đa lớp (đề xuất)']['san_bay_tiep_can'],1)} / {f(mx['0.05']['RIS trên mạng gộp (bỏ qua lớp)']['san_bay_tiep_can'],1)}"],
                   [f"δ = 1: đa lớp / gộp", f"{f(mx['1.0']['RIS đa lớp (đề xuất)']['san_bay_tiep_can'],1)} / {f(mx['1.0']['RIS trên mạng gộp (bỏ qua lớp)']['san_bay_tiep_can'],1)}"]],
          "verdict": "Khi hành khách ít chuyển hãng (δ nhỏ), chọn nguồn theo từng lớp tốt hơn mạng gộp.",
          "fail": f"Từ δ = {next(d for d in mx if mx[d]['RIS trên mạng gộp (bỏ qua lớp)']['san_bay_tiep_can'] >= mx[d]['RIS đa lớp (đề xuất)']['san_bay_tiep_can']).replace('.', ',')} trở lên, RIS trên mạng gộp tương đương hoặc nhỉnh hơn – mạng gần như một lớp."})
T.append({"no": 14, "title": "Dự đoán liên kết đa lớp và động", "img": "fig_multilayer.png",
          "question": "Lịch sử và các lớp khác giúp dự đoán (tuyến, hãng) ngày mai tốt đến đâu?",
          "proposal": "Hồi quy logistic: lịch sử suy giảm theo thời gian + lịch sử các lớp khác + cấu trúc.",
          "kpis": [["AUC (đề xuất)", f(mlp['Đa lớp + suy giảm theo thời gian (đề xuất)']['AUC'], 3)], ["AUC cặp mới (đề xuất)", f(mlp['Đa lớp + suy giảm theo thời gian (đề xuất)']['AUC_cap_moi'], 3)],
                   ["AUC cặp mới (cùng lớp)", f(mlp['LR đặc trưng cùng lớp']['AUC_cap_moi'], 3)]],
          "verdict": f"Thông tin từ các hãng khác giúp đoán cặp (tuyến, hãng) mới tốt hơn hẳn: AUC {f(mlp['Đa lớp + suy giảm theo thời gian (đề xuất)']['AUC_cap_moi'])} so với {f(mlp['LR đặc trưng cùng lớp']['AUC_cap_moi'])}.",
          "fail": "Recall@K không vượt tần suất lịch sử vì lịch bay lặp lại rất đều hằng ngày."})
T.append({"no": 15, "title": "Ngân sách & chi phí không đồng nhất", "img": "fig_im_ext.png",
          "question": "Khi chi phí can thiệp mỗi sân bay khác nhau, chọn tập nào tối ưu?",
          "proposal": "Tốt nhất của (tham lam, lợi ích/chi phí) rồi tinh chỉnh hoán đổi 1–1.",
          "kpis": [["B = 5: đề xuất", f(B['5']['CEF + hoán đổi (đề xuất)']['sigma'], 1)], ["B = 5: tham lam thường", f(B['5']['Tham lam theo lợi ích biên']['sigma'], 1)],
                   ["B = 5: Degree", f(B['5']['Degree (bỏ qua chi phí)']['sigma'], 1)]],
          "verdict": "Tính đến chi phí tăng lan truyền 1,5–2 lần với cùng ngân sách; hoán đổi cải thiện thêm tới 6%.",
          "fail": "Với ngân sách lớn (B = 20) hoán đổi không cải thiện được nghiệm lợi ích/chi phí."})
T.append({"no": 16, "title": "Ảnh hưởng có xét đa dạng cộng đồng", "img": "fig_im_ext.png",
          "question": "Chọn nguồn vừa lan rộng vừa phủ nhiều cộng đồng?",
          "proposal": "Hàm mục tiêu σ + độ phủ cộng đồng bão hoà (đơn điệu, submodular).",
          "kpis": [["λ = 0,6: σ / phủ tối thiểu", f"{f(dv['lambdas']['0.6']['sigma'],1)} / {f(dv['lambdas']['0.6']['phu_nho_nhat']*100,1)}%"],
                   ["λ = 0: σ / phủ tối thiểu", f"{f(dv['lambdas']['0.0']['sigma'],1)} / {f(dv['lambdas']['0.0']['phu_nho_nhat']*100,2)}%"],
                   ["Xoay vòng cộng đồng", f"{f(dv['round_robin_cong_dong']['sigma'],1)} / {f(dv['round_robin_cong_dong']['phu_nho_nhat']*100,1)}%"]],
          "verdict": "Chỉ mất khoảng 1% lan truyền để phủ đủ 8/8 cộng đồng; vượt chiến lược xoay vòng về σ.",
          "fail": "Chiến lược xoay vòng có độ phủ tối thiểu nhỉnh hơn một chút (5,8% so với 5,1%)."})
ck = J("out_influence/im_v3.json")["kiem_tra_submodular"]
T.append({"no": 17, "title": "Tối ưu submodular · trục chính", "img": "fig_im2_runtime.png", "main": True,
          "question": "Giảm chi phí chọn nguồn mà vẫn giữ chất lượng – với giả định lý thuyết được kiểm tra?",
          "proposal": "Trả lời 6 câu hỏi lý thuyết: hàm mục tiêu, đơn điệu, submodular, ràng buộc, bảo đảm, đánh đổi.",
          "kpis": [["Vi phạm submodular, MC R=50 / 200 / 1000", f"{f(ck['50']['vi_pham_submodular_%'],1)}% / {f(ck['200']['vi_pham_submodular_%'],1)}% / {f(ck['1000']['vi_pham_submodular_%'],1)}%"], ["Ước lượng RR (hàm phủ)", "0%"], ["Bảo đảm", "1 − 1/e; (1 − 1/e)/2"]],
          "verdict": "Tối đa hoá (IC, LT), đa dạng bão hoà: có bảo đảm (1 − 1/e); ngân sách: tốt nhất-của-hai ≥ (1 − 1/e)/2; chặn lan truyền: không submodular – tham lam chỉ là heuristic.",
          "fail": "Hàm σ thật submodular, nhưng ước lượng Monte Carlo mà CELF thực sự tối ưu thì không (7,5% vi phạm ở R = 200) – giải thích vì sao CELF có bảo đảm vẫn thua CC-CELF trên mạng toàn cầu."})
R = {"intro": "Thực nghiệm theo danh sách chủ đề của học phần trên dữ liệu tự thu thập (OpenSky, ACV). Mỗi thẻ: câu hỏi, đề xuất, chỉ số chính, kết luận và trường hợp thất bại.",
     "pills": ["Trục chính: <b>topic 3 + 17</b>", "<b>11</b> topic", "Dữ liệu tự thu thập: <b>OpenSky + ACV</b>", "Mô hình <b>IC/LT</b>", "Chia dữ liệu <b>theo thời gian</b>"],
     "topics": T, "note": "Chi tiết trong Chương 12–13 của báo cáo; mã nguồn: run_*.py trong thư mục đồ án."}
json.dump(R, open(os.path.join(D, "research.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("ok", len(T), "topic")
