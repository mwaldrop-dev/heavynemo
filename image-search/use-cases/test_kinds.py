"""The test described in method.md. CPU only. Usage: test_kinds.py STORE_DIR BIG_BUILDINGS.npy OUT.json"""
import json
import os
import re
import sys
from multiprocessing import Pool
from pathlib import Path

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
import numpy as np                                       # noqa: E402
import shapely                                           # noqa: E402

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from score import change                                 # noqa: E402
from tiles import PIXEL, read_store, scene_grid, to_lonlat  # noqa: E402

SEED, SPLITS, EXAMPLES, DRAWS, TOP = 20261226, 20, 10, 20, 100
SOLAR = re.compile(r"solar|csg|hybrid|^ffp|mount hope|middletown ny|westtown ny", re.I)
FUEL = {"Linden Cogeneration Plant", "Linden Generating Station", "Arthur Kill Power Plant", "Union County Resource Recovery Facility",
        "Valley Energy Center", "Bayonne Energy Center", "Newark Energy Center", "Covanta Essex Company", "Kearny Generating Station",
        "Bergen Generating Station", "Con Edison East River Generating Station", "Wheelabrator Westchester", "Bowline Point Power Plant",
        "Ravenswood Generating Station", "Kennedy International Airport Cogen", "Astoria Generating Station", "New York Power Authority",
        "Astoria Energy Combined Cycle Plant"}


def load(store, big):
    """Squares (left/top pixel), their adjusted fingerprints, and the sites of each kind as (x pixel, y pixel, area, name)."""
    t, v = read_store(store)
    w = change(v, 1).astype(np.float32)
    epsg, ulx, uly = scene_grid(t["source_id"][0].as_py())
    row, col = (t[c].to_numpy().astype(np.int64) for c in ("chip_row", "chip_col"))
    size, tr = int(t["chip_size"][0].as_py()), to_lonlat(epsg)
    kinds = {}
    for s in json.loads((HERE / "known_sites.json").read_text(encoding="utf-8")):
        k, n = s["kind"], s["name"] or ""
        if k == "power_plant":
            k = "fuel_plant" if n in FUEL else "solar" if SOLAR.search(n) else None
        if k:
            x, y = tr.transform(s["lon"], s["lat"], direction="INVERSE")
            kinds.setdefault(k, []).append(((x - ulx) / PIXEL, (uly - y) / PIXEL, s["area_m2"] or 0, n))
    b = np.load(big)
    a, c = shapely.STRtree(shapely.points(b[:, 2:])).query(shapely.points(b[:, 2:]), predicate="dwithin", distance=300)
    up = list(range(len(b)))

    def top(i):
        while up[i] != i:
            i = up[i]
        return i
    for i, j in zip(a, c):
        up[top(i)] = top(j)
    groups = {}
    for i in range(len(b)):
        groups.setdefault(top(i), []).append(i)
    kinds["very_large_buildings"] = [((m[0] - ulx) / PIXEL, (uly - m[1]) / PIXEL, float(b[g, 1].sum()), "")
                                     for g in groups.values() if len(g) >= 3 for m in [b[g, 2:].mean(0)]]
    return row, col, size, w, kinds


def under(row, col, size, x, y):
    """The square whose centre is closest to a point, or -1 if none holds it."""
    d = np.maximum(np.abs(col + size / 2 - x), np.abs(row + size / 2 - y))
    i = int(np.argmin(d))
    return i if d[i] <= size / 2 else -1


def ranked(order, free, row, col, size, count):
    """The first `count` free squares, none overlapping a better one."""
    free, out = free.copy(), []
    for i in order:
        if free[i]:
            out.append(i)
            if len(out) == count:
                break
            free &= (np.abs(row - row[i]) >= size) | (np.abs(col - col[i]) >= size)
    return np.array(out, dtype=np.int64)


def outside(taken, row, col, size):
    free = np.ones(len(row), bool)
    for i in taken:
        free &= (np.abs(row - row[i]) >= size) | (np.abs(col - col[i]) >= size)
    return free


def splits(kind, P, home):
    """The same splits for the test, the picture check and the demo's examples."""
    r = np.random.default_rng([SEED, sum(map(ord, kind))])
    for _ in range(SPLITS):
        o = r.permutation(len(P))
        half = len(P) // 2
        yield o[:half], o[half:], r


def one(kind):
    P = np.array([s[:3] for s in D[4][kind]])
    row, col, size, w = D[:4]
    home = np.array([under(row, col, size, *p[:2]) for p in P])
    P, home = P[home >= 0], home[home >= 0]
    inside = (P[:, 0] >= col[:, None]) & (P[:, 0] < col[:, None] + size) & (P[:, 1] >= row[:, None]) & (P[:, 1] < row[:, None] + size)
    res = {n: [] for n in ("single", "averaged", "largest", "random")}
    test_n = []

    def score(order, free, held, held_in):
        s = ranked(order, free, row, col, size, TOP)
        hit = inside[np.ix_(s, held)]
        return [hit[:25].any(1).mean(), hit[:50].any(1).mean(), hit.any(0).sum() / max(held_in, 1)]
    for train, held, r in splits(kind, P, home):
        ex = train[:EXAMPLES]
        big = train[np.argsort(-P[train, 2], kind="stable")][:EXAMPLES]
        blocked = inside[:, train].any(1)
        for name, e in (("averaged", ex), ("largest", big)):
            if name == "largest" and P[:, 2].max() == 0:
                continue
            free = outside(home[e], row, col, size) & ~blocked
            left = inside[np.ix_(free, held)].any(0).sum()
            q = w[home[e]].mean(0)
            res[name].append(score(np.argsort(-(w @ q), kind="stable"), free, held, left))
            if name == "averaged":
                test_n.append(int(left))
                res["single"].append(np.mean([score(np.argsort(-(w @ w[home[i]]), kind="stable"), free, held, left) for i in e], 0).tolist())
                res["random"].append(np.mean([score(r.permutation(len(row)), free, held, left) for _ in range(DRAWS)], 0).tolist())
    out = {"kind": kind, "sites": len(P), "examples": min(EXAMPLES, len(P) // 2), "scored": float(np.mean(test_n))}
    for n, v in res.items():
        if v:
            v = np.array(v)
            out[n] = {k: [round(float(f(v[:, i])), 4) for f in (np.mean, np.min, np.max)] for i, k in enumerate(("top25", "top50", "found100"))}
    a, z = out["averaged"]["top25"][0], out["random"]["top25"][0]
    out["passes"] = bool(a >= 3 * z and a >= min(25, out["scored"]) / 25 / 3)
    return out


if __name__ == "__main__":
    D = load(*sys.argv[1:3])
    with Pool(8) as p:                                   # forked, so the fingerprints are shared
        out = p.map(one, sorted(D[4], key=lambda k: -len(D[4][k])), chunksize=1)
    Path(sys.argv[3]).write_text(json.dumps(out, indent=1))
    f = lambda v: f"{v[0]:4.0%} ({v[1]:.0%}-{v[2]:.0%})"
    print(f"{'kind':22s} sites  top25: single | averaged | largest | random || top50: averaged | random || found in 100: averaged | random")
    for o in out:
        print(f"{o['kind']:22s} {o['sites']:4d}  {f(o['single']['top25'])} | {f(o['averaged']['top25'])} | {f(o['largest']['top25']) if 'largest' in o else '-'} | "
              f"{f(o['random']['top25'])} || {f(o['averaged']['top50'])} | {o['random']['top50'][0]:.0%} || {f(o['averaged']['found100'])} | {o['random']['found100'][0]:.0%}"
              f"  {'PASS' if o['passes'] else 'fail'}")
