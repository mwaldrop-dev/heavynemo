"""Web server for the look-alike demo. Listens on 127.0.0.1:8770 only (DEMO_PORT changes the port).

Usage: server.py SCENE_RGB.npy SAFE_DIR   (HeavyDB must be running on port 6294 with the tables from prepare.py)
The browser may send only whole numbers: a tile id, a pixel position in the scene, a use case, or the number of a speed test choice. No SQL and no text reach HeavyDB.
"""
import csv
import io
import json
import os
import re
import signal
import sys
import time
from collections import OrderedDict
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import numpy as np
from PIL import Image

sys.dont_write_bytecode = True
from engine import SCENE, Engine                         # noqa: E402
from speed import SIZES, TASKS, Speed, choices           # noqa: E402

HERE = Path(__file__).resolve().parent
PORT, BACK = int(os.environ.get("DEMO_PORT") or 8770), 2745                             # BACK: background picture, 40 m a pixel

rgb = np.load(sys.argv[1], mmap_mode="r")
demo = Engine(sys.argv[2])
demo.load_areas()
demo.load_places()
done = OrderedDict()                                     # the last use case answers, for saving as a file
speed = Speed(after=lambda: demo.search(demo.examples[0]["tile"]))
FILES = {f"/{n}": f"text/{k}; charset=utf-8" for n, k in (("how.js", "javascript"), ("cases.js", "javascript"), ("cases.css", "css"), ("speed.js", "javascript"), ("sources.js", "javascript"), ("theme.css", "css"), ("how.css", "css"), ("speed.css", "css"))}
facts = json.loads((HERE / "facts.json").read_text(encoding="utf-8"))


def jpeg(a, size=None, quality=85):
    im = Image.fromarray(np.asarray(a))
    if size:
        im = im.resize((size, size), Image.LANCZOS)
    b = io.BytesIO()
    im.save(b, "JPEG", quality=quality)
    return b.getvalue()


back = jpeg(np.asarray(Image.fromarray(np.asarray(rgb)).resize((BACK, BACK), Image.BOX)))


def chip(i):
    r, c = demo.row[i], demo.col[i]
    return rgb[r:r + demo.size, c:c + demo.size]


def colour(name):
    h = re.search(rf"--{name}:#([0-9a-f]{{6}})", (HERE / "theme.css").read_text(encoding="utf-8"))[1]
    return [int(h[i:i + 2], 16) for i in (0, 2, 4)]


DOTS = [0, 0, 0, *colour("read"), *colour("found")]


def dots(click):
    """The buildings near the matches as a see-through picture: read (pale) and found (orange)."""
    im = Image.fromarray(demo.dots(click))
    im.putpalette(DOTS)
    b = io.BytesIO()
    im.save(b, "PNG", transparency=bytes([0, 150, 255]), compress_level=2)
    return b.getvalue()


WHY = {"/why/fingerprint": demo.fingerprint, "/why/scores": demo.scores, "/why/zones": demo.zones, "/why/buildings": demo.buildings}


KNOWN = {"points": {2: "known site in this square", 1: "known site close by", 0: "no known site in this square (points only)"},
         "outlines": {2: "on the map", 1: "on the map", 0: "not on this map: check"}}


def cell(v):
    """A spreadsheet must not read a name from the map as a formula."""
    return "'" + v if isinstance(v, str) and v[:1] in ("=", "+", "-", "@", "\t", "\r") else v


def table(d):
    """A use case's list as CSV, with the dates and credits on every row so they stay with it."""
    f, c = io.StringIO(), d["case"]
    w = csv.writer(f)
    w.writerow(["rank", "use_case", "latitude", "longitude", "square_width_m", "likeness", "map_check", "share_of_square_covered_by_outlines", "name_on_map", "map_mostly_lists", "buildings_inside",
                "buildings_inside_or_within_500_m", "picture_date", "status", "credits"])
    for n, m in enumerate(d["matches"], 1):
        w.writerow([cell(v) for v in (n, c["name"], m["lat"], m["lon"], d["size"] * 10, m["similarity"], KNOWN[c["listing"]][m["known"]], round(m["covered"], 3), m["site"], m["main"], m["buildings"], m["near"],
                    facts["taken"], "Lead to check, found by likeness in a satellite picture; not a finding",
                    "Contains modified Copernicus Sentinel data 2026; places and buildings: OpenStreetMap contributors, Overture Maps Foundation")])
    return f.getvalue().encode("utf-8-sig")


def number(q, name, top):
    v = q.get(name, [])
    if len(v) != 1 or not re.fullmatch(r"\d{1,6}", v[0], re.ASCII) or int(v[0]) >= top:
        raise ValueError(f"{name} must be a whole number from 0 to {top - 1}")
    return int(v[0])


class Handler(BaseHTTPRequestHandler):
    def reply(self, code, body, kind="application/json", cache=False, save=None):
        if not isinstance(body, bytes):
            body = json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("X-Content-Type-Options", "nosniff")
        if save:
            self.send_header("Content-Disposition", f'attachment; filename="{save}"')
        self.send_header("Content-Security-Policy", "default-src 'self'; style-src 'self' 'unsafe-inline'; script-src 'self' 'unsafe-inline'")
        self.send_header("Cache-Control", "max-age=3600" if cache else "no-store")
        self.end_headers()
        self.wfile.write(body)

    def own(self):
        """Refuse requests that reach this address under another name."""
        if self.headers.get("Host") in (f"127.0.0.1:{PORT}", f"localhost:{PORT}"):
            return True
        self.reply(403, {"error": f"open this page as http://127.0.0.1:{PORT}"})

    def do_POST(self):
        """Start or cancel a speed test. The extra header keeps other websites from doing it: browsers do not let them send it."""
        if not self.own():
            return
        if self.headers.get("X-Speed-Test") != "1":
            return self.reply(403, {"error": "only the demo page may do this"})
        u = urlparse(self.path)
        try:
            q = parse_qs(u.query, max_num_fields=4)
            if u.path == "/speed/start":
                self.reply(200, speed.start(number(q, "task", len(TASKS)), number(q, "size", len(SIZES))))
            elif u.path == "/speed/stop":
                self.reply(200, speed.stop())
            else:
                self.reply(404, {"error": "not found"})
        except ValueError as e:
            self.reply(400, {"error": str(e)})
        except RuntimeError as e:
            self.reply(409, {"error": str(e)})

    def do_GET(self):
        if not self.own():
            return
        u = urlparse(self.path)
        try:
            q = parse_qs(u.query, max_num_fields=4)
            if u.path == "/":
                self.reply(200, (HERE / "page.html").read_bytes(), "text/html; charset=utf-8")
            elif u.path in FILES:
                self.reply(200, (HERE / u.path[1:]).read_bytes(), FILES[u.path])
            elif u.path == "/sources":
                self.reply(200, json.loads((HERE / "sources.json").read_text(encoding="utf-8")))
            elif u.path == "/about":
                self.reply(200, {**facts, "tiles": len(demo.row), "buildings": demo.loaded, "sample": demo.spot(demo.examples[0]["tile"]),
                                 "sample_name": demo.examples[0]["name"], "cases": demo.cases})
            elif u.path in WHY:
                self.reply(200, WHY[u.path](number(q, "click", 1_000_000)))
            elif u.path == "/speed/choices":
                self.reply(200, choices())
            elif u.path == "/speed/state":
                self.reply(200, speed.state())
            elif u.path == "/speed/shapes":
                self.reply(200, speed.shapes())
            elif u.path == "/why/buildings.png":
                self.reply(200, dots(number(q, "click", 1_000_000)), "image/png")
            elif u.path == "/scene.jpg":
                self.reply(200, back, "image/jpeg", True)
            elif u.path == "/start":
                self.reply(200, {"examples": demo.examples, "cases": demo.cases, "tiles": len(demo.row), "size": demo.size, "scene": SCENE})
            elif u.path == "/chip":
                i = number(q, "tile", len(demo.row))
                self.reply(200, jpeg(chip(i), 256), "image/jpeg", True)
            elif u.path == "/case":
                d = {**demo.search_case(number(q, "case", len(demo.cases))), "named": True, "ms_find": 0}
                done[d["click"]] = d
                while len(done) > 10:
                    done.popitem(last=False)
                self.reply(200, d)
            elif u.path == "/case.csv":
                d = done.get(number(q, "click", 1_000_000))
                if d is None:
                    raise ValueError("That list is no longer kept. Ask the question again.")
                self.reply(200, table(d), "text/csv; charset=utf-8", save=f"{d['case']['key']}-leads.csv")
            elif u.path == "/search":
                t = time.perf_counter()
                i = number(q, "tile", len(demo.row)) if "tile" in q else demo.tile_at(number(q, "x", SCENE), number(q, "y", SCENE))
                if i is None:
                    return self.reply(200, {"empty": "The satellite picture has no data at that spot. Pick another one."})
                ms = 1000 * (time.perf_counter() - t)
                self.reply(200, {**demo.search(i), "named": "tile" in q, "ms_find": round(ms, 2)})
            else:
                self.reply(404, {"error": "not found"})
        except ValueError as e:
            self.reply(400, {"error": str(e)})
        except RuntimeError as e:
            self.reply(503, {"error": str(e)})

    def log_message(self, *a):
        pass


def end(*_):
    """Do not leave a long speed test running in HeavyDB when the page is stopped."""
    speed.stop()
    until = time.monotonic() + 5
    while speed.state()["running"] and time.monotonic() < until:
        time.sleep(0.1)
    os._exit(0)


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, end)
    print("warming up", flush=True)
    demo.search(demo.examples[0]["tile"])
    print(f"ready: http://127.0.0.1:{PORT}", flush=True)
    ThreadingHTTPServer(("127.0.0.1", PORT), Handler).serve_forever()
