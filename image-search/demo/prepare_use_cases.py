"""Load the use cases into HeavyDB (port 6294, database imagery) and write use-cases.json for the page and the agent tools.

Usage: prepare_use_cases.py STORE_DIR BIG_BUILDINGS.npy   (after prepare.py; needs use-cases/results.json from the test)
Tables made (each replaced if it exists; no other table is touched):
  demo_use_cases  use_case, fingerprint FLOAT[1024]    the mean of ten example squares, scaled to length 1
  demo_known      use_case, tile_id, known (2 = outlines of the kind cover at least 1% of the square), covered, name, and what the map lists most there
The examples are those of split 1 of the test (use-cases/method.md), so the page asks exactly what was judged by eye.

Needs use-cases/overture (fetch.sh), and results-outlines.json (test_outlines.py).
"""
import json
import sys
from pathlib import Path

import numpy as np
import pyarrow as pa
import shapely

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent), str(HERE.parent / "use-cases")]
import outlines as O                                     # noqa: E402
import test_kinds as T                                   # noqa: E402
from tiles import DIM, PIXEL, connect, read_store, scene_grid, to_columns  # noqa: E402

LISTING = "outlines"
READER = "imagery_reader"                                # the agent tools' login, which may only read
CASES = [
    {"key": "quarry", "kind": "quarry", "way": "averaged", "name": "Quarries", "one": "quarry",
     "question": "Where are the quarries, and how many buildings are near them?",
     "who": "County planners, and state mining and environment offices", "eye": [21, 2, 2], "totals": True},
    {"key": "industrial", "kind": "industrial", "way": "largest", "name": "Industrial areas", "one": "industrial area",
     "question": "Where are the large industrial areas, and what is built around them?",
     "who": "City planning, zoning and economic development", "eye": [21, 1, 3], "totals": True},
    {"key": "farmland", "kind": "farmland", "way": "largest", "name": "Farmland", "one": "farmland",
     "question": "Where is the open farmland?", "who": "County agriculture and farmland preservation offices", "eye": [25, 0, 0], "totals": False},
    {"key": "golf", "kind": "golf_course", "way": "averaged", "name": "Golf courses", "one": "golf course",
     "question": "Where are the large golf courses?", "who": "Parks, open space and water planners", "eye": [25, 0, 0], "totals": False},
]

if __name__ == "__main__":
    row, col, size, w, kinds = T.load(*sys.argv[1:3])
    tested = {r["kind"]: r for r in json.loads((HERE.parent / "use-cases" / "results.json").read_text())}
    tested2 = json.loads((HERE.parent / "use-cases" / "results-outlines.json").read_text())
    epsg, ulx, uly = scene_grid(read_store(sys.argv[1])[0]["source_id"][0].as_py())
    squares = shapely.box(ulx + PIXEL * col, uly - PIXEL * (row + size), ulx + PIXEL * (col + size), uly - PIXEL * row)
    sub, cls, names, g = O.land_use(epsg)
    # What the map lists most of in each square: the class with the largest total outline area.
    q, i = shapely.STRtree(g).query(squares, predicate="intersects")
    part, label = shapely.area(shapely.intersection(squares[q], g[i])), np.array([str(x).replace("_", " ") for x in cls])
    words, code = np.unique(label, return_inverse=True)
    total = np.zeros((len(squares), len(words)))
    np.add.at(total, (q, code[i]), part)
    top = total.argmax(1)
    main_share = np.minimum(total.max(1) / shapely.area(squares), 1)
    main = [words[k] if v >= O.LEAST else "" for k, v in zip(top, main_share)]
    prints, known, out = [], [], []
    for n, c in enumerate(CASES):
        P = np.array([s[:3] for s in kinds[c["kind"]]])
        home = np.array([T.under(row, col, size, *p[:2]) for p in P])
        P, home = P[home >= 0], home[home >= 0]
        train, _, _ = next(T.splits(c["kind"], P, home))
        ex = train[:T.EXAMPLES] if c["way"] == "averaged" else train[np.argsort(-P[train, 2], kind="stable")][:T.EXAMPLES]
        q = w[home[ex]].astype(np.float64).mean(0)
        prints.append((q / np.linalg.norm(q)).astype(np.float32))
        m = np.flatnonzero(O.of_kind(c["kind"], sub, cls))
        share, best = O.coverage(squares, g[m])
        for t in range(len(row)):
            on = share[t] >= O.LEAST
            known.append((n, t, 2 if on else 0, float(share[t]), names[m[best[t]]] if on else "", main[t], float(main_share[t])))
        r = tested[c["kind"]]
        out.append({**{k: c[k] for k in ("key", "name", "one", "question", "who", "way", "eye", "totals")}, "examples": [int(i) for i in home[ex]],
                    "sites": r["sites"], "scored": round(r["scored"]), "hits": r[c["way"]]["top25"], "hits_outlines": tested2[c["kind"]]["hits"], "random_outlines": tested2[c["kind"]]["random"], "hits_averaged": r["averaged"]["top25"],
                    "hits_one": r["single"]["top25"][0], "random": r["random"]["top25"][0], "found100": r[c["way"]]["found100"][0]})
    db = connect("imagery")

    def fill(name, ddl, data):
        db.sql(f"DROP TABLE IF EXISTS {name}")
        db.sql(f"CREATE TABLE {name} ({ddl})")
        db.client.load_table_binary_columnar(db.session, name, to_columns(data), data.column_names)
        got = db.scalar(f"SELECT COUNT(*) FROM {name}")
        if got != len(data):
            raise SystemExit(f"{name}: {got} of {len(data)} rows")
        if READER in db.client.get_users(db.session):
            db.sql(f"GRANT SELECT ON TABLE {name} TO {READER}")
        print(f"{name}: {got:,} rows")

    ids = pa.array(np.arange(len(CASES), dtype=np.int32))
    fill("demo_use_cases", f"use_case INTEGER, fingerprint FLOAT[{DIM}]", pa.table({"use_case": ids, "fingerprint": pa.ListArray.from_arrays(
        np.arange(0, (len(CASES) + 1) * DIM, DIM, dtype=np.int32), pa.array(np.concatenate(prints)))}))
    u, t, k, a, s, l, z = zip(*known)
    fill("demo_known", "use_case INTEGER, tile_id INTEGER, known INTEGER, covered DOUBLE, name TEXT ENCODING DICT(32), main_use TEXT ENCODING DICT(32), main_covered DOUBLE",
         pa.table({"use_case": pa.array(u, pa.int32()), "tile_id": pa.array(t, pa.int32()), "known": pa.array(k, pa.int32()), "covered": pa.array(a, pa.float64()),
                   "name": pa.array(s, pa.string()), "main_use": pa.array(l, pa.string()), "main_covered": pa.array(z, pa.float64())}))
    db.close()
    (HERE / "use-cases.json").write_text(json.dumps({"listing": LISTING, "source": "Overture Maps, release 2026-12-16.0", "splits": T.SPLITS, "cases": out}, indent=1), encoding="utf-8")
    print("use-cases.json written")
