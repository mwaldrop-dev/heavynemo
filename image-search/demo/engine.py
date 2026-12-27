"""The look-alike search itself, shared by the demo page and the agent tools. Only whole numbers go into the SQL."""
import fcntl
import json
import os
import re
import sys
import threading
import time
from collections import OrderedDict
from contextlib import contextmanager
from pathlib import Path

import numpy as np

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from queries import (CANDIDATES, CASES, METRES, TILES, inside_sql, known_sql, near_cells, nearby_sql, pairs_sql, pick, reach_for,  # noqa: E402
                     scores_sql, search_sql, zones_sql)
from tiles import PIXEL, connect, rows, scene_grid, to_lonlat  # noqa: E402

SCENE = 10980                                            # pixels along a side
# The page and the agent tools must use the same file, so set TURN_LOCK for both or for neither.
TURN = os.environ.get("TURN_LOCK") or "/opt/geonemo-search/demo-run/turn.lock"
# Only read, to show how long cuGeo itself took. Missing is fine: the page then says so.
LOG = os.environ.get("HEAVY_LOG") or "/opt/heavydb-cugeo-pr1115/data/log/heavydb.INFO"
REVIEW = 25                                              # squares in a use case's list: as many as were tested
KEEP = 10                                                # clicks remembered for "How it works"
WAIT = 45                                                # seconds to wait for a turn before giving up


def running(h, session=None):
    """Queries HeavyDB is working on in imagery, or in any database for a given session. Never this session's own, and only
    those the login may see. The speed test works in another database, so it is found by its session.
    A session without a query is listed too, with every field empty."""
    return [q for q in h.client.get_queries_info(h.session)
            if q.query_session_id != h.session and (q.db_name and q.query_session_id == session if session else q.db_name == "imagery")]


@contextmanager
def my_turn(h, note=""):
    """One query at a time across the demo page and the agent tools: their GPU memory would add up past the limit.

    The lock goes when its process ends, whatever the reason. The file then still names the HeavyDB session that was
    working, so the next process cancels that session's query and waits until HeavyDB no longer lists it.

    With a note (the speed test), others are told so at once instead of being kept waiting."""
    f = os.fdopen(os.open(TURN, os.O_RDWR | os.O_CREAT, 0o600), "r+")
    end = time.monotonic() + WAIT
    try:
        while True:
            try:
                fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except BlockingIOError:
                f.seek(0)
                busy = f.read().partition("\n")[2]
                if busy:
                    raise RuntimeError(busy) from None
                if time.monotonic() > end:
                    raise RuntimeError("Another query is still running. Try again in a moment.") from None
                time.sleep(0.05)
        f.seek(0)
        left = f.read().partition("\n")[0].strip()
        while running(h, None) if not left else running(h, left):
            if left:
                h.client.interrupt(left, h.session)
            if time.monotonic() > end:
                raise RuntimeError("HeavyDB is still busy with an earlier query. Try again in a moment.")
            time.sleep(0.3)
        f.seek(0)
        f.truncate()
        f.write(h.session + ("\n" + note if note else ""))
        f.flush()
        try:
            yield
        finally:
            f.seek(0)
            f.truncate()
            f.flush()
    finally:
        f.close()


class Engine:
    """Look-alikes and building counts from database imagery. `login(gpu)` opens a HeavyDB session."""

    def __init__(self, safe, login=lambda gpu: connect("imagery", gpu)):
        self.login, self.conn = login, {}
        self.lock = threading.Lock()
        self.epsg, self.ulx, self.uly = scene_grid(safe + "/MTD_MSIL2A.xml")
        with my_turn(self.ready()):
            self._read_tiles()
        self.area = None
        self.clicks, self.count = OrderedDict(), 0
        self.examples = []
        for e in json.loads((HERE / "examples.json").read_text()):
            t = self.tile_near(e["lon"], e["lat"])
            if t is not None:
                self.examples.append({"name": e["name"], "tile": t})
        f = HERE / "use-cases.json"
        u = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {"listing": "points", "cases": []}
        self.cases, self.listing = u["cases"], u["listing"]

    def _read_tiles(self):
        r, _ = self.run("SELECT tile_id, chip_row, chip_col, lon, lat FROM demo_tiles ORDER BY tile_id")
        i, self.row, self.col, self.lon, self.lat = (np.array(c) for c in rows(r)[:5])
        assert (i == np.arange(len(i))).all()
        r, _ = self.run("SELECT COUNT(*) FROM demo_tile_cells WHERE tile_id = 0")
        self.size = 64 * int(round(rows(r)[0][0] ** 0.5))

    def ready(self):
        """An open GPU session, a new one if the old one no longer answers."""
        for attempt in (0, 1):
            try:
                if True not in self.conn:
                    self.conn[True] = self.login(True)
                self.conn[True].client.get_queries_info(self.conn[True].session)
                return self.conn[True]
            except Exception as e:
                self.conn.pop(True, None)
                if attempt:
                    raise RuntimeError("HeavyDB is not answering on port 6294") from e

    def run(self, sql, gpu=True):
        """Result and milliseconds. Connects again once if the connection was lost."""
        for attempt in (0, 1):
            try:
                if gpu not in self.conn:
                    self.conn[gpu] = self.login(gpu)
                t = time.perf_counter()
                r = self.conn[gpu].sql(sql)
                return r, 1000 * (time.perf_counter() - t)
            except Exception as e:
                if isinstance(e, (OSError, EOFError)) or type(e).__name__ == "TTransportException":
                    self.conn.pop(gpu, None)
                    if attempt:
                        raise RuntimeError("HeavyDB is not answering on port 6294") from e
                    continue
                raise RuntimeError(str(getattr(e, "error_msg", e))[:300]) from e

    def load_areas(self):
        with self.lock, my_turn(self.ready()):
            self._load_areas()

    def _load_areas(self):
        """Footprint of every building near the scene, by id. Read once, when first needed."""
        if self.area is None:
            b = self.login(False)
            t = b.arrow("SELECT id, area FROM demo_buildings")
            b.close()
            a = np.zeros(int(t["id"].to_numpy().max()) + 1)
            a[t["id"].to_numpy()] = t["area"].to_numpy()
            self.area = a

    def tile_at(self, x, y):
        """The tile whose centre is closest to a pixel, if it covers the pixel."""
        d = np.maximum(np.abs(self.col + self.size / 2 - x), np.abs(self.row + self.size / 2 - y))
        i = int(np.argmin(d))
        return i if d[i] <= self.size / 2 else None

    def tile_near(self, lon, lat):
        x, y = to_lonlat(self.epsg).transform(lon, lat, direction="INVERSE")
        return self.tile_at((x - self.ulx) / PIXEL, (self.uly - y) / PIXEL) if np.isfinite([x, y]).all() else None

    def spot(self, i):
        return {"tile": int(i), "row": int(self.row[i]), "col": int(self.col[i]),
                "lat": round(float(self.lat[i]), 4), "lon": round(float(self.lon[i]), 4)}

    def search(self, i, count=50, metres=METRES):
        """The `count` best matches of tile i, the buildings in them, and (unless metres is None) those within metres."""
        with self.lock, my_turn(self.ready()):
            return self._search(i, count, metres)

    def search_case(self, k, count=REVIEW, metres=METRES):
        """The `count` best matches of use case k: the same search, asked with the average of its examples, which are left out."""
        with self.lock, my_turn(self.ready()):
            return self._search(k, count, metres, self.cases[k])

    def _search(self, i, count, metres, case=None):
        begin, where, own = time.perf_counter(), CASES if case else TILES, case["examples"] if case else [i]
        sql1 = search_sql(i, CANDIDATES, where)
        r, ms1 = self.run(sql1)
        ids, sim = rows(r)[:2]
        score = dict(zip(ids, sim))
        t = time.perf_counter()
        kept = pick(ids, self.row, self.col, self.size, own, count)
        ms_pick = 1000 * (time.perf_counter() - t)
        click = {"tile": i, "where": where, "own": own, "ids": [int(x) for x in ids], "kept": kept, "metres": metres}
        r, ms2 = self.run(inside_sql(kept))
        found = {t: (n, a) for t, n, a in zip(*rows(r)[:3])}
        out = {
            "chosen": None if case else self.spot(i), "size": self.size,
            "matches": [{**self.spot(t), "similarity": round(score[t], 4), "buildings": int(found.get(t, (0, 0))[0]),
                         "footprint_m2": round(found.get(t, (0, 0))[1])} for t in kept],
            "inside": {"buildings": int(sum(v[0] for v in found.values())), "footprint_m2": round(sum(v[1] for v in found.values()))},
            "steps": [{"name": "Find look-alike tiles", "ms": round(ms1, 1), "sql": sql1},
                      {"name": "Count buildings in them", "ms": round(ms2, 1), "sql": inside_sql(kept)}]}
        if metres is not None:
            self._load_areas()
            cells = near_cells(kept, self.row, self.col, self.size, reach_for(metres))
            sql3 = (pairs_sql if case else nearby_sql)(kept, cells, metres)
            click["log"] = log_size()
            r, ms3 = self.run(sql3)
            t = time.perf_counter()
            near = np.array(rows(r)[-1], dtype=np.int64)
            if case:                                     # one row per square and building: count per square, then each building once
                left, n = np.unique(np.array(rows(r)[0], dtype=np.int64), return_counts=True)
                per = dict(zip(left.tolist(), n.tolist()))
                for m in out["matches"]:
                    m["near"] = per.get(m["tile"], 0)
                near = np.unique(near)
            out["nearby"] = {"buildings": len(near), "footprint_m2": round(float(self.area[near].sum()))}
            click.update(cells=cells, near=near, ms_near=ms3, ms_sum=1000 * (time.perf_counter() - t))
            out["steps"].append({"name": f"Buildings within {metres:g} m (cuGeo)", "ms": round(ms3, 1),
                                 "sql": re.sub(r"cell IN \([\d,]+\)", f"cell IN (... {len(cells)} cells near the matches)", sql3)})
            if case:
                sql4 = known_sql(i, kept)
                r, ms4 = self.run(sql4)
                c = r.row_set.columns
                have = dict(zip(c[0].data.int_col, zip(c[1].data.int_col, c[2].data.real_col, c[3].data.str_col, c[4].data.str_col, c[5].data.real_col)))
                for m in out["matches"]:
                    m["known"], m["covered"], m["site"], m["main"], m["main_covered"] = have[m["tile"]]
                out["steps"].append({"name": "Look up the map's outlines", "ms": round(ms4, 1), "sql": sql4})
                out["case"] = {"id": i, **case, "listing": self.listing, "examples": [self.spot(e) for e in own]}
            self.count += 1
            self.clicks[self.count] = click
            while len(self.clicks) > KEEP:
                self.clicks.popitem(last=False)
            out["click"] = self.count
            walked = click["ids"].index(kept[-1]) + 1 if kept else len(ids)
            out["how"] = {"returned": len(ids), "walked": walked, "ms_pick": round(ms_pick, 1), "ms_sum": round(click["ms_sum"], 1),
                          "cells_inside": len(kept) * (self.size // 64) ** 2, "metres": metres,
                          "ms_all": round(1000 * (time.perf_counter() - begin), 1)}
        return out

    # "How it works": asked for only while that view is open, for one remembered click, and never counted in the click's time.

    def load_places(self):
        """Grid cell and picture position (40 m dots) of every building, by id. For the page only, once, before it is ready."""
        with self.lock, my_turn(self.ready()):
            b = self.login(False)
            t = b.arrow("SELECT id, cell, ST_X(ST_Centroid(g)) AS x, ST_Y(ST_Centroid(g)) AS y FROM demo_buildings")
            b.close()
        i = t["id"].to_numpy()
        self.cell = np.full(int(i.max()) + 1, -1, np.int32)
        self.cell[i] = t["cell"].to_numpy()
        self.loaded, side = len(i), SCENE // 4
        self.dot = np.full(len(self.cell), -1, np.int32)
        c = np.floor((t["x"].to_numpy() - self.ulx) / (4 * PIXEL)).astype(np.int64)
        r = np.floor((self.uly - t["y"].to_numpy()) / (4 * PIXEL)).astype(np.int64)
        ok = (c >= 0) & (c < side) & (r >= 0) & (r < side)
        self.dot[i[ok]] = (r * side + c)[ok]

    def remembered(self, click):
        c = self.clicks.get(click)
        if c is None:
            raise ValueError("That search is no longer kept. Pick the spot again.")
        return c

    def ask(self, sql, gpu):
        with self.lock, my_turn(self.ready()):
            return self.run(sql, gpu)

    def fingerprint(self, click):
        """The 1,024 stored numbers of the clicked square."""
        c = self.remembered(click)
        if "print" not in c:
            sql = f"SELECT fingerprint FROM {c['where'][0]} WHERE {c['where'][1]} = {int(c['tile'])}"
            r, ms = self.ask(sql, False)
            c["print"] = {"values": [round(v, 5) for v in r.row_set.columns[0].data.arr_col[0].data.real_col], "ms": round(ms, 1), "sql": sql}
        return c["print"]

    def scores(self, click):
        """The likeness of every square, as a grid that follows the picture (null: no square there), and which were skipped."""
        c = self.remembered(click)
        if "scores" not in c:
            sql = scores_sql(c["tile"], c["where"])
            r, ms = self.ask(sql, True)
            ids, sim = rows(r)[:2]
            side = (SCENE - self.size) // 64 + 1
            grid = np.full(side * side, np.nan)
            i = np.asarray(ids, dtype=np.int64)
            grid[self.row[i] // 64 * side + self.col[i] // 64] = sim
            walked, kept = c["ids"][:c["ids"].index(c["kept"][-1]) + 1] if c["kept"] else c["ids"], set(c["kept"])
            c["scores"] = {"side": side, "grid": [None if np.isnan(v) else round(float(v), 4) for v in grid], "rows": len(i), "ms": round(ms, 1), "sql": sql,
                           "walked": [{"row": int(self.row[t]), "col": int(self.col[t]), "is": "kept" if t in kept else "own" if t in c["own"] else "dropped"}
                                      for t in walked]}
        return c["scores"]

    def zones(self, click):
        """The areas cuGeo draws around the matches, in picture pixels: the same call as inside the click's query."""
        c = self.remembered(click)
        if "zones" not in c:
            sql = zones_sql(c["kept"], c["metres"])
            r, ms = self.ask(sql, True)
            shapes = []
            for text in r.row_set.columns[1].data.str_col:
                rings = [np.array([p.split() for p in ring.split(",")], dtype=float) for ring in re.findall(r"[\d.][^()]*", text)]
                shapes.append([[[round((x - self.ulx) / PIXEL, 1), round((self.uly - y) / PIXEL, 1)] for x, y in ring] for ring in rings])
            c["zones"] = {"shapes": shapes, "corners": sum(len(ring) for s in shapes for ring in s), "ms": round(ms, 1), "sql": sql, **self.parts(click)}
        return c["zones"]

    def parts(self, click):
        """How the click's own 500 m query spent its time, from the two lines cuGeo's bridge wrote in HeavyDB's log then."""
        c = self.remembered(click)
        if "parts" not in c:
            c["parts"] = {"cugeo": cugeo_log(c["log"], len(c["kept"]), len(c["near"])), "ms_near": round(c["ms_near"], 1)}
        return c["parts"]

    def places(self, click):
        """Masks over the building ids: read near the matches, and found by cuGeo."""
        c = self.remembered(click)
        wanted = np.zeros(int(self.cell.max()) + 2, bool)   # the last place stands for cell -1, no building
        wanted[c["cells"]] = True
        return np.flatnonzero(wanted[self.cell]), c["near"]

    def buildings(self, click):
        read, near = self.places(click)
        return {"loaded": self.loaded, "read": len(read), "found": len(near), "cells": len(self.remembered(click)["cells"]), **self.parts(click)}

    def dots(self, click):
        """Picture of those buildings, one dot per 40 m: 0 none, 1 read, 2 found."""
        side = SCENE // 4
        m = np.zeros(side * side, np.uint8)
        for value, ids in enumerate(self.places(click), 1):
            at = self.dot[ids]
            m[at[at >= 0]] = value
        return m.reshape(side, side)


def log_size():
    try:
        return os.stat(LOG).st_size
    except OSError:
        return None


def cugeo_log(start, squares, found):
    """Milliseconds and rows of the first buffer and join after `start`, or None if they are not there or do not fit the click."""
    if start is None:
        return None
    try:
        with open(LOG, encoding="utf-8", errors="replace") as f:
            f.seek(start)
            text = f.read(4_000_000)
    except OSError:
        return None
    out = {}
    for name, key in (("buffer by id", "buffer"), ("intersection join", "join")):
        m = re.search(rf"cuGeo {name}: rows (\d+) .*?ms: (.*)", text)
        if not m:
            return None
        w = m[2].split()
        t = dict(zip(w[::2], map(float, w[1::2])))
        # marshal, filter and write are the bridge's own work on the CPU; the others move data to the GPU, work there, and move it back.
        cpu = sum(t[k] for k in ("marshal", "filter", "write"))
        out[key] = {"rows": int(m[1]), "gpu_ms": round(sum(t.values()) - cpu, 1), "bridge_ms": round(cpu, 1)}
    return out if out["buffer"]["rows"] == squares and out["join"]["rows"] >= found else None
