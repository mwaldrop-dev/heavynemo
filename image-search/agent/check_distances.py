"""Other distances than the page's 500 m: HeavyDB and cuGeo against GEOS. Run with the demo's environment, server on 6294."""
import sys
from pathlib import Path

import numpy as np
import shapely

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / "demo"), str(HERE.parent), str(HERE.parent.parent / "scripts" / "cugeo")]
from engine import Engine                                # noqa: E402
from heavy_cugeo import hex_to_binary                    # noqa: E402
from queries import CANDIDATES, near_cells, nearby_exact, nearby_sql, pick, reach_for, search_sql  # noqa: E402
from tiles import connect, rows                          # noqa: E402

e = Engine(str(next(iter(sorted(Path("/opt/geonemo-search/data/scenes").glob("*.SAFE"))))))
cpu, bad = connect("imagery"), 0
for tile, distances in ((25464, (1, 100, 2000)), (23368, (1000, 2000))):
    kept = pick(rows(e.run(search_sql(tile, CANDIDATES))[0])[0], e.row, e.col, e.size, tile, 50)
    wide = ",".join(map(str, near_cells(kept, e.row, e.col, e.size, reach_for(max(distances)) + 3)))
    b = cpu.arrow(f"SELECT id, ST_AsBinary(g) AS g FROM demo_buildings WHERE cell IN ({wide})")
    g = shapely.from_wkb(hex_to_binary(b["g"]).combine_chunks().to_numpy(zero_copy_only=False))
    for m in distances:
        r, ms = e.run(nearby_sql(kept, near_cells(kept, e.row, e.col, e.size, reach_for(m)), m))
        got = set(rows(r)[0])
        want = set(b["id"].to_numpy()[nearby_exact(np.array(kept), e.row, e.col, e.size, e.ulx, e.uly, g, m)].tolist())
        bad += got != want
        print(f"tile {tile}, {m} m: HeavyDB+cuGeo {len(got):,}, GEOS {len(want):,}, only in one {len(got ^ want)}, {ms:.0f} ms", flush=True)
raise SystemExit(bool(bad))
