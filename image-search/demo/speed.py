"""The speed test: the same work by HeavyDB alone and by HeavyDB with cuGeo, one after the other. Only reads database heavyai.

The browser picks a task and a size by number. The whole test holds the shared turn, so map clicks and agent calls are told
that a speed test is running. Based on scripts/heavydb-cugeo/demo, which stays as it is.
"""
import json
import os
import threading
import time
from pathlib import Path

import shapely

from engine import my_turn
from tiles import connect

HERE = Path(__file__).resolve().parent
SIZES = [(100_000, "100,000"), (1_000_000, "1 million"), (4_000_000, "4 million"), (9_634_452, "9.6 million")]
TASKS = [("buffer", "Draw 10 m around every building"), ("clip", "Cut buildings to neighborhood outlines")]
# The _f tables hold the same rows in about 50 pieces: HeavyDB alone uses one processor thread per piece.
SQL = {
    ("buffer", "plain"): "SELECT COUNT(*), SUM(ST_Area(ST_Buffer(g, 10.0))) FROM b{n}_f",
    ("clip", "plain"): "SELECT COUNT(*), SUM(ST_Area(ST_Intersection(b.g, z.g)))\nFROM b{n}_f b, z{n} z\nWHERE ST_Intersects(b.g, z.g)",
    ("buffer", "cugeo"): "SELECT COUNT(*), SUM(ST_Area(geom)) FROM TABLE(\n  tf_cugeo_st_buffer_by_id(\n    CURSOR(SELECT id, g FROM b{n}), 10.0, 8))",
    ("clip", "cugeo"): "SELECT COUNT(*), SUM(ST_Area(geom)) FROM TABLE(\n  tf_cugeo_st_intersection_join(\n    CURSOR(SELECT id, g FROM b{n}),\n"
                       "    CURSOR(SELECT id, g FROM z{n})))",
}
PER_ROW = 3000                                           # bytes HeavyDB holds per building, both copies: about 27 GB for all
X, Y, HALF = 584150, 4507320, 260                        # lower Manhattan, where neighborhoods meet; in every size


def choices():
    """What the page offers. The expected times come from speed-facts.json, measured earlier on this computer."""
    f = HERE / "speed-facts.json"
    cap = int(os.environ.get("CUGEO_OWNED_DEVICE_BYTES") or 0)
    return {"threads": os.cpu_count(), "cap_gb": round(cap / 2**30, 1), "tasks": TASKS, "sizes": SIZES, "sql": {f"{t}-{e}": s for (t, e), s in SQL.items()},
            "earlier": json.loads(f.read_text(encoding="utf-8")) if f.exists() else None}


class Stopped(Exception):
    pass


def free_gb():
    """Ordinary memory that programs can still get, in GB."""
    with open("/proc/meminfo") as f:
        return int(next(line for line in f if line.startswith("MemAvailable")).split()[1]) / 2**20


class Speed:
    def __init__(self, after=lambda: None):
        """after: called when a big test has made HeavyDB forget its tables, to get the map search ready again."""
        self.lock, self.job, self.h, self.stop_asked, self.after = threading.Lock(), None, None, False, after

    def start(self, task, size):
        with self.lock:
            if self.job and self.job["running"]:
                raise RuntimeError("A speed test is already running.")
            need, free = SIZES[size][0] * PER_ROW / 2**30 + 2, free_gb()
            if free < need:
                raise RuntimeError(f"Not started: this size needs about {need:.0f} GB of free memory, and {free:.0f} GB is free. Pick a smaller size, or close other programs.")
            self.stop_asked = False
            self.job = {"id": (self.job["id"] + 1 if self.job else 1), "task": task, "size": size, "running": True, "phase": "waiting",
                        "since": time.perf_counter(), "results": {}, "shapes": None, "stopping": False, "end": None, "error": None}
            threading.Thread(target=self._work, args=(self.job,), daemon=True).start()
        return self.state()

    def state(self):
        j = self.job
        if not j:
            return {"running": False, "id": 0}
        return {**{k: v for k, v in j.items() if k not in ("since", "shapes")}, "drawn": j["shapes"] is not None,
                "elapsed": round(time.perf_counter() - j["since"], 3) if j["running"] else None}

    def shapes(self):
        if not self.job or not self.job["shapes"]:
            raise ValueError("There are no shapes yet. Run a test first.")
        return self.job["shapes"]

    def stop(self):
        """Ask HeavyDB to end the query. Repeated until it lands, because a query still being planned ignores it."""
        j = self.job
        if j and j["running"] and not self.stop_asked:
            self.stop_asked = j["stopping"] = True
            threading.Thread(target=self._cancel, args=(j,), daemon=True).start()
        return self.state()

    def _cancel(self, j):
        other = None
        while j["running"]:
            try:
                other = other or connect("heavyai")
                if self.h:
                    other.client.interrupt(self.h.session, other.session)
            except Exception:
                other = None
            time.sleep(0.5)
        if other:
            other.close()

    def _phase(self, j, name):
        if self.stop_asked:
            raise Stopped
        j["since"], j["phase"] = time.perf_counter(), name

    def _ask(self, sql):
        """One query. Its columns, or Stopped when it was cancelled."""
        if self.stop_asked:
            raise Stopped
        try:
            r = self.h.sql(sql)
        except Exception as e:
            text = str(getattr(e, "error_msg", e))
            raise (Stopped() if self.stop_asked else RuntimeError(text[:300])) from e
        if self.stop_asked:
            raise Stopped
        return [c.data.int_col or c.data.real_col or c.data.str_col or [] for c in r.row_set.columns]

    def _work(self, j):
        task, (n, words) = TASKS[j["task"]][0], SIZES[j["size"]]
        try:
            self.h = connect("heavyai")                  # HeavyDB's own part on the CPU for both; cuGeo works on the GPU
            with my_turn(self.h, f"A speed test is running ({task}, {words} buildings). Try again when it has finished."):
                try:
                    self._phase(j, "warming")
                    for t in (f"b{n}", f"b{n}_f", f"z{n}")[:3 if task == "clip" else 2]:
                        self._ask(f"SELECT MAX(id), SUM(ST_Area(g)) FROM {t}")
                    for e in ("cugeo", "plain"):
                        self._ask(SQL[task, e].format(n=SIZES[0][0]))
                    for e in ("cugeo", "plain"):
                        self._phase(j, e)
                        t = time.perf_counter()
                        rows, area = self._ask(SQL[task, e].format(n=n))
                        j["results"] = {**j["results"], e: {"seconds": round(time.perf_counter() - t, 3), "rows": rows[0], "area_m2": area[0]}}
                    self._phase(j, "drawing")
                    j["shapes"] = self._shapes(task, n)
                    end = "done"
                except Stopped:
                    end = "stopped"
                except Exception as e:                   # caught here: HeavyDB's errors cannot pass through a `with`
                    end, j["error"] = "failed", str(e)
        except Exception as e:
            end, j["error"] = "failed", str(getattr(e, "error_msg", e))[:300]
        h, self.h = self.h, None
        try:
            if n > 1_000_000:                            # or HeavyDB keeps the tables, and the computer can run out of memory
                j["phase"], j["since"] = "tidying", time.perf_counter()
                h.client.clear_cpu_memory(h.session)
                self.after()
            h.close()
        except Exception:
            pass
        j["end"], j["phase"], j["running"] = end, "ended", False

    def _shapes(self, task, n):
        """What both ways make of the buildings in one 520 m square, and how far the two are apart."""
        at = f"ST_XMin(g) BETWEEN {X - HALF} AND {X + HALF} AND ST_YMin(g) BETWEEN {Y - HALF} AND {Y + HALF}"
        pick, zone = f"CURSOR(SELECT id, g FROM b{n} WHERE {at})", []
        i, g = self._ask(f"SELECT id, g FROM b{n} WHERE {at}")
        if task == "buffer":
            plain = self._ask(f"SELECT id, ST_Buffer(g, 10.0) FROM b{n}_f WHERE {at}")
            cugeo = self._ask(f"SELECT id, geom FROM TABLE(tf_cugeo_st_buffer_by_id({pick}, 10.0, 8))")
        else:
            near = f"ST_XMin(g) < {X + HALF} AND ST_XMax(g) > {X - HALF} AND ST_YMin(g) < {Y + HALF} AND ST_YMax(g) > {Y - HALF}"
            zone = self._ask(f"SELECT id, g FROM z{n} WHERE {near}")[1]
            plain = self._ask(f"SELECT b.id, z.id, ST_Intersection(b.g, z.g) FROM b{n}_f b, z{n} z WHERE ST_Intersects(b.g, z.g) AND " + at.replace("(g)", "(b.g)"))
            cugeo = self._ask(f"SELECT left_id, right_id, geom FROM TABLE(tf_cugeo_st_intersection_join({pick}, CURSOR(SELECT id, g FROM z{n})))")
        a, b = ({tuple(k): s for *k, s in zip(*c[:-1], shapely.from_wkt([w or None for w in c[-1]]))} for c in (plain, cugeo))
        off = max((shapely.area(shapely.symmetric_difference(a[k], b[k])) for k in a.keys() & b.keys() if a[k] and b[k]), default=0.0)
        return {"task": task, "size": n, "wide": 2 * HALF, "count": len(i), "same_ids": a.keys() == b.keys(), "pairs": len(a), "worst_m2": off,
                "buildings": rings(shapely.from_wkt(g)), "zones": rings(shapely.from_wkt(zone)), "plain": rings(a.values()), "cugeo": rings(b.values())}


def rings(shapes):
    """Outlines in metres from the lower left corner of the square, as [[ring, ...], ...]."""
    out = []
    for g in shapes:
        for p in getattr(g, "geoms", [g]) if g is not None else []:
            if p.geom_type == "Polygon" and not p.is_empty:
                out.append([[[round(x - X + HALF, 2), round(y - Y + HALF, 2)] for x, y in r.coords] for r in (p.exterior, *p.interiors)])
    return out
