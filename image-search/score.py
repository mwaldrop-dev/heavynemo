"""Score fingerprint variants on the fixed list of known places (sites.json).

Usage: score.py NAME=STORE_DIR [NAME=STORE_DIR ...] [--json FILE]
Each site is used once as the clicked spot. Matches that overlap the clicked tile, or a better match, are dropped, as a
person would see them. Another site of the same kind counts as found when a shown match has its centre within 960 m
(east-west and north-south) of the site. Reported: share of sites found in the top 15 and top 50, and median rank.
Changes tried on each store: none; subtract the mean fingerprint; also remove the strongest 1, 3 or 8 common directions.
"""
import json
import sys
from pathlib import Path

import numpy as np

from tiles import PIXEL, read_store, scene_grid, to_lonlat

NEAR, LIMIT = 960.0, 3000
sites = json.loads((Path(__file__).parent / "sites.json").read_text())


def unit(m):
    return m / np.linalg.norm(m, axis=1, keepdims=True)


def change(v, k):
    """k=None: as is. k=0: subtract the mean. k>0: also remove the k strongest directions."""
    v = v.astype(np.float64)
    if k is None:
        return unit(v)
    c = v - v.mean(0)
    if k:
        w, e = np.linalg.eigh(c.T @ c)
        top = e[:, -k:]
        c = c - (c @ top) @ top.T
    return unit(c)


def shown(sim, x, y, size, q, limit=LIMIT):
    """Tiles in the order a person sees them: best first, none overlapping the clicked tile or an earlier one."""
    free = (np.abs(x - x[q]) >= size) | (np.abs(y - y[q]) >= size)
    out = []
    for i in np.argsort(-sim, kind="stable"):
        if free[i]:
            out.append(i)
            if len(out) == limit:
                break
            near = (np.abs(x - x[i]) < size) & (np.abs(y - y[i]) < size)
            free[near] = False
    return np.array(out)


def main():
    args = [a for a in sys.argv[1:] if "=" in a]
    results = []
    for a in args:
        name, path = a.split("=", 1)
        t, v = read_store(path)
        epsg, ulx, uly = scene_grid(t["source_id"][0].as_py())
        size = int(t["chip_size"][0].as_py()) * PIXEL
        x = ulx + PIXEL * t["chip_col"].to_numpy() + size / 2
        y = uly - PIXEL * t["chip_row"].to_numpy() - size / 2
        P = {g: {n: to_lonlat(epsg).transform(p[1], p[0], direction="INVERSE") for n, p in d.items()} for g, d in sites.items()}
        for k in (None, 0, 1, 3, 8):
            w = change(v, k)
            ranks, detail = {}, {}
            for g, d in P.items():
                ranks[g] = []
                for n, (sx, sy) in d.items():
                    q = int(np.argmin(np.maximum(np.abs(x - sx), np.abs(y - sy))))
                    if max(abs(x[q] - sx), abs(y[q] - sy)) > size / 2 + 1:
                        raise SystemExit(f"no tile at {g} {n}")
                    s = shown(w @ w[q], x, y, size, q)
                    for m, (ox, oy) in d.items():
                        if m == n:
                            continue
                        hit = np.flatnonzero((np.abs(x[s] - ox) <= NEAR) & (np.abs(y[s] - oy) <= NEAR))
                        r = int(hit[0]) + 1 if len(hit) else LIMIT + 1
                        ranks[g].append(r)
                        detail[f"{g}: {n} -> {m}"] = r
            every = np.concatenate([ranks[g] for g in ranks])
            res = {"store": name, "tiles": len(v), "change": {None: "as is", 0: "minus mean"}.get(k, f"minus mean and {k}"),
                   "top15": float((every <= 15).mean()), "top50": float((every <= 50).mean()), "median_rank": float(np.median(every)),
                   "pairs": len(every), "by_kind": {g: [int((np.array(r) <= 15).sum()), int((np.array(r) <= 50).sum()), len(r),
                                                       float(np.median(r))] for g, r in ranks.items()}, "ranks": detail}
            results.append(res)
            kinds = "  ".join(f"{g.split()[0][:6]} {b[0]}/{b[1]}/{b[2]}" for g, b in res["by_kind"].items())
            print(f"{name:8s} {res['change']:18s} top15 {res['top15']:4.0%}  top50 {res['top50']:4.0%}  median {res['median_rank']:5.0f}   {kinds}",
                  flush=True)
    if "--json" in sys.argv:
        Path(sys.argv[sys.argv.index("--json") + 1]).write_text(json.dumps(results, indent=1))


if __name__ == "__main__":
    main()
