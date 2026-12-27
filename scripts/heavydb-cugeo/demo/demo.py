"""Side-by-side demo: plain HeavyDB against HeavyDB with cuGeo, on real New York metro buildings.

On the laptop run start-demo.ps1; with the kit run demo.sh.
Then open http://localhost:8765. Every time shown is a live run of the SQL on the page.
"""
import json, os, signal, sys, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "cugeo"))
from heavy_cugeo import HeavyDB  # noqa: E402
import shapely  # noqa: E402

ROWS = (100000, 1000000, 9634452)
SQL = {
    # Plain HeavyDB reads the copy split into about 50 fragments, which lets it use every CPU core.
    ("buffer", "plain"): "SELECT SUM(ST_Area(ST_Buffer(g, 10.0))) FROM b{n}_f",
    ("clip", "plain"): "SELECT SUM(ST_Area(ST_Intersection(b.g, z.g)))\nFROM b{n}_f b, z{n} z\nWHERE ST_Intersects(b.g, z.g)",
    ("buffer", "cugeo"): "SELECT SUM(ST_Area(geom)) FROM TABLE(\n  tf_cugeo_st_buffer_by_id(\n    CURSOR(SELECT id, g FROM b{n}), 10.0, 8))",
    ("clip", "cugeo"): "SELECT SUM(ST_Area(geom)) FROM TABLE(\n  tf_cugeo_st_intersection_join(\n    CURSOR(SELECT id, g FROM b{n}),\n    CURSOR(SELECT id, g FROM z{n})))",
}
drawn = {}  # the map, once it has been read
ready = threading.Event()
lock = threading.Lock()  # one query at a time, so the two never compete


def run(op, engine, n):
    with lock:
        db = HeavyDB(port=6294)
        try:
            t = time.perf_counter()
            total = db.scalar(SQL[op, engine].format(n=n))
            return {"seconds": time.perf_counter() - t, "sum": total}
        finally:
            db.close()


def rings(wkts):
    out = []
    for g in shapely.from_wkt(wkts):
        for p in getattr(g, "geoms", [g]):
            if not p.is_empty:
                out.append([[[round(x, 1), round(y, 1)] for x, y in r.coords] for r in (p.exterior, *p.interiors)])
    return out


def shapes():
    """Buildings, neighbourhood outlines, buffers and clipped parts around one neighbourhood edge."""
    with lock:
        db = HeavyDB(port=6294)
        try:
            n, half, x, y = 1000000, 260, 584150, 4507320  # a spot where neighbourhoods meet
            box = f"ST_XMin(g) BETWEEN {x - half} AND {x + half} AND ST_YMin(g) BETWEEN {y - half} AND {y + half}"
            pick = f"CURSOR(SELECT id, g FROM b{n} WHERE {box})"
            zone = f"ST_XMin(g) < {x + half} AND ST_XMax(g) > {x - half} AND ST_YMin(g) < {y + half} AND ST_YMax(g) > {y - half}"

            def get(q):  # as text: ST_AsBinary on a table function's shapes stops the server
                return rings([v for v in db.sql(q).row_set.columns[0].data.str_col if v])
            return {"x": x, "y": y, "half": half,
                    "buildings": get(f"SELECT g FROM b{n} WHERE {box}"),
                    "zones": get(f"SELECT g FROM z{n} WHERE {zone}"),
                    "buffers": get(f"SELECT geom FROM TABLE(tf_cugeo_st_buffer_by_id({pick}, 10.0, 8))"),
                    "clipped": get(f"SELECT geom FROM TABLE(tf_cugeo_st_intersection_join({pick}, "
                                   f"CURSOR(SELECT id, g FROM z{n})))")}
        finally:
            db.close()


class Page(BaseHTTPRequestHandler):
    def reply(self, body, kind="application/json", code=200):
        self.send_response(code)
        self.send_header("Content-Type", kind)
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        url = urlparse(self.path)
        q = {k: v[0] for k, v in parse_qs(url.query).items()}
        try:
            if url.path == "/":
                return self.reply(open(os.path.join(HERE, "demo.html"), "rb").read(), "text/html; charset=utf-8")
            if url.path == "/sql":
                return self.reply(json.dumps({f"{o}-{e}": s for (o, e), s in SQL.items()}).encode())
            if url.path == "/shapes":
                return self.reply(json.dumps(drawn if ready.wait(120) else {"error": "warming up took too long"}).encode())
            if url.path == "/run" and (q.get("op"), q.get("engine")) in SQL and int(q.get("n", 0)) in ROWS:
                return self.reply(json.dumps(run(q["op"], q["engine"], int(q["n"]))).encode())
            self.reply(b'{"error":"not found"}', code=404)
        except Exception as e:  # shown on the page
            self.reply(json.dumps({"error": str(getattr(e, "error_msg", e))[:400]}).encode(), code=500)

    def log_message(self, *args):
        pass


def warm_up():
    # A first run also compiles the query and loads its data. Do that for both sides before anyone presses the button.
    drawn.update(shapes())
    for n in ROWS[:2]:
        for op, engine in SQL:
            run(op, engine, n)
    ready.set()


if __name__ == "__main__":
    signal.signal(signal.SIGINT, lambda *_: os._exit(0))  # stop at once, even while a query runs
    threading.Thread(target=warm_up, daemon=True).start()
    print("Demo at http://localhost:8765", flush=True)
    ThreadingHTTPServer(("127.0.0.1", 8765), Page).serve_forever()
