"""SkyNet Explorer – ứng dụng web demo cho đồ án Phân tích mạng xã hội.

Kiến trúc 3 tầng:
    static/ (HTML + CSS + JavaScript, bản đồ Leaflet)
        |  fetch JSON
    app.py  (Flask REST API)                <- tầng giao tiếp
        |
    sna/network.py (NetworkX, pandas)       <- tầng phân tích
        |
    data/  (kết quả crawl + làm sạch + analysis.py)

Chạy:  python app.py   rồi mở http://127.0.0.1:5000
"""
from __future__ import annotations

import argparse
import csv
import io
import logging
import mimetypes
import time
import webbrowser
from threading import Thread, Timer

from flask import Flask, Response, jsonify, request, send_from_directory

from sna import AirNetwork, NotFound
from sna.datasets import Registry
from sna.config import STATIC_DIR
from sna.epidemic import model_for
from sna.linkpred import METHODS, predictor_for

logging.basicConfig(level=logging.INFO, format="%(asctime)s  %(levelname)-7s %(message)s")
log = logging.getLogger("skynet")

# Trên Windows, registry đôi khi gán .js = text/plain khiến trình duyệt chặn ES module.
mimetypes.add_type("application/javascript", ".js")
mimetypes.add_type("text/css", ".css")
mimetypes.add_type("application/json", ".json")


def create_app(net: AirNetwork | None = None, registry: Registry | None = None) -> Flask:
    app = Flask(__name__, static_folder=str(STATIC_DIR), static_url_path="/static")
    app.json.ensure_ascii = False
    app.json.sort_keys = False

    reg = registry or Registry(preloaded=net)
    t0 = time.perf_counter()
    default = reg.get(None)        # nạp sẵn mạng mặc định (toàn cầu); các bộ khác nạp khi được chọn
    log.info("Đã nạp mạng '%s': %d sân bay, %d tuyến (%.1fs). Có %d bộ dữ liệu: %s",
             default.info["key"], default.U.number_of_nodes(), default.U.number_of_edges(),
             time.perf_counter() - t0, len(reg.keys()), ", ".join(reg.keys()))
    app.config["REGISTRY"] = reg

    def net_():
        """Mạng ứng với tham số ?ds=<key> (mặc định: toàn cầu)."""
        return reg.get(request.args.get("ds"))

    # ---------------------------------------------------------------- xử lý lỗi
    @app.errorhandler(NotFound)
    def _not_found(e):
        return jsonify(error=str(e)), 404

    @app.errorhandler(ValueError)
    def _bad_request(e):
        return jsonify(error=str(e)), 400

    def arg_int(name, default, lo, hi):
        try:
            v = int(request.args.get(name, default))
        except (TypeError, ValueError):
            raise ValueError(f"Tham số '{name}' phải là số nguyên")
        return max(lo, min(hi, v))

    def arg_list(name):
        raw = request.args.get(name, "")
        return [x.strip() for x in raw.split(",") if x.strip()]

    # ---------------------------------------------------------------- giao diện
    @app.get("/")
    def index():
        return send_from_directory(STATIC_DIR, "index.html")

    # ---------------------------------------------------------------- REST API
    @app.get("/api/health")
    def health():
        net = net_()
        return jsonify(status="ok", dataset=net.info["key"],
                       airports=net.U.number_of_nodes(), routes=net.U.number_of_edges())

    @app.get("/api/datasets")
    def datasets():
        return jsonify(reg.catalog())

    @app.get("/api/compare")
    def compare():
        return jsonify(reg.compare())

    @app.get("/api/meta")
    def meta():
        net = net_()
        return jsonify(net.meta())

    @app.get("/api/geo")
    def geo():
        net = net_()
        return jsonify(net.geo())

    @app.get("/api/search")
    def search():
        net = net_()
        return jsonify(net.search(request.args.get("q", ""), arg_int("limit", 10, 1, 50)))

    @app.get("/api/airport/<code>")
    def airport(code):
        net = net_()
        return jsonify(net.airport(code))

    @app.get("/api/route")
    def route():
        net = net_()
        return jsonify(net.route(
            request.args.get("from", ""), request.args.get("to", ""),
            mode=request.args.get("mode", "hops"), avoid=arg_list("avoid"),
            k=arg_int("k", 3, 1, 5)))

    @app.get("/api/ranking")
    def ranking():
        net = net_()
        comm = request.args.get("community")
        return jsonify(net.ranking(
            request.args.get("metric", "betweenness"), arg_int("limit", 25, 1, 200),
            country=request.args.get("country") or None,
            community=int(comm) if comm not in (None, "") else None))

    @app.get("/api/ranking.csv")
    def ranking_csv():
        net = net_()
        metric = request.args.get("metric", "betweenness")
        data = net.ranking(metric, arg_int("limit", 200, 1, 2000),
                           country=request.args.get("country") or None)
        buf = io.StringIO()
        w = csv.writer(buf)
        w.writerow(["rank", "iata", "name", "city", "country", "degree", f"{metric}_value"])
        for r in data["rows"]:
            w.writerow([r["rank"], r["code"], r["name"], r["city"], r["country"], r["degree"], r["value"]])
        return Response("﻿" + buf.getvalue(), mimetype="text/csv",
                        headers={"Content-Disposition": f"attachment; filename=ranking_{metric}.csv"})

    @app.get("/api/countries")
    def countries():
        net = net_()
        return jsonify(net.countries())

    @app.get("/api/community/<int:cid>")
    def community(cid):
        net = net_()
        return jsonify(net.community(cid))

    @app.get("/api/simulate")
    def simulate():
        net = net_()
        return jsonify(net.simulate(
            request.args.get("strategy", "degree"), arg_int("n", 100, 0, 5000),
            seed=arg_int("seed", 42, 0, 10**6), closed=arg_list("closed")))

    @app.get("/api/curve")
    def curve():
        net = net_()
        return jsonify(net.curve(request.args.get("strategy", "degree"),
                                 seed=arg_int("seed", 42, 0, 10**6)))

    def epi_args():
        try:
            r0 = float(request.args.get("r0", 2.5))
        except ValueError:
            raise ValueError("Tham số 'r0' phải là số")
        return arg_int("days", 30, 5, 60), round(min(5.0, max(1.1, r0)), 2)

    @app.get("/api/epidemic")
    def epidemic():
        net = net_()
        codes = arg_list("seeds")[:8]
        if not codes:
            raise ValueError("Chọn ít nhất 1 sân bay bùng phát dịch")
        ids = [net.resolve(c) for c in codes]
        T, r0 = epi_args()
        out = model_for(net).summary(ids, T, r0)
        out.update(seeds=[net.by_id.at[i, "iata"] for i in ids], days=T, r0=r0, n=model_for(net).n)
        return jsonify(out)

    @app.get("/api/linkpred")
    def linkpred():
        net = net_()
        code = (request.args.get("code") or "").strip()
        if not code:
            raise ValueError("Thiếu mã sân bay")
        u = net.resolve(code)
        method = (request.args.get("method") or "RA").upper()
        if method not in METHODS:
            raise ValueError("Phương pháp phải là một trong " + ", ".join(METHODS))
        lp = predictor_for(net, reg)
        b = net.by_id.loc[u]
        return jsonify(code=b.iata, city=b.city_short, country=b.country, degree=lp.deg[u], method=method,
                       method_name=METHODS[method], predictions=lp.predict_for(u, method, arg_int("k", 15, 1, 50)),
                       similar=lp.similar(u, arg_int("ks", 10, 1, 30)))

    @app.get("/api/linkpred/eval")
    def linkpred_eval():
        net = net_()
        return jsonify(predictor_for(net, reg).evaluate())

    @app.get("/api/epidemic/presets")
    def epidemic_presets():
        net = net_()
        T, r0 = epi_args()
        return jsonify(model_for(net).presets(T, r0))

    # tính sẵn tập tham chiếu của mạng mặc định để lần mở trang đầu tiên không phải chờ
    Thread(target=lambda: model_for(default).presets(30, 2.5), daemon=True).start()
    return app


def main():
    p = argparse.ArgumentParser(description="SkyNet Explorer – demo SNA mạng đường bay")
    p.add_argument("--host", default="127.0.0.1")
    p.add_argument("--port", type=int, default=5000)
    p.add_argument("--no-browser", action="store_true", help="không tự mở trình duyệt")
    a = p.parse_args()
    app = create_app()
    url = f"http://{a.host}:{a.port}"
    log.info("SkyNet Explorer đang chạy tại %s  (Ctrl+C để dừng)", url)
    if not a.no_browser:
        Timer(1.2, lambda: webbrowser.open(url)).start()
    app.run(host=a.host, port=a.port, debug=False)


if __name__ == "__main__":
    main()
