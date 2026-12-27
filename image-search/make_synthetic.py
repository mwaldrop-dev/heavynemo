"""Write a made-up fingerprint store in GeoNeMo's layout, to test the loader without a GPU.

Usage: make_synthetic.py SCENE.SAFE OUT_DIR [ROWS]
Tile positions are real positions in the scene; the fingerprints are random and mean nothing.
"""
import json
import sys
from pathlib import Path

import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq

from tiles import DIM, PIXEL, scene_grid, to_lonlat

safe, out, n = Path(sys.argv[1]).resolve(), Path(sys.argv[2]), int(sys.argv[3]) if len(sys.argv) > 3 else 1000
meta = safe / "MTD_MSIL2A.xml"
epsg, ulx, uly = scene_grid(str(meta))
size, per_row = 128, 10980 // 128
rng = np.random.default_rng(7)
pick = np.sort(rng.choice(per_row * per_row, n, replace=False))
row, col = (pick // per_row) * size, (pick % per_row) * size
lon, lat = to_lonlat(epsg).transform(ulx + PIXEL * (col + size / 2), uly - PIXEL * (row + size / 2))
# 20 loose groups, so that the ranking has near and far matches as real fingerprints would.
v = rng.normal(size=(20, DIM))[rng.integers(0, 20, n)] + 0.6 * rng.normal(size=(n, DIM))
v = (v / np.linalg.norm(v, axis=1, keepdims=True)).astype(np.float32)

(out / "parts").mkdir(parents=True, exist_ok=False)
names = []
for i, s in enumerate(range(0, n, 64)):                  # the pipeline writes one part per batch of 64
    k = slice(s, min(s + 64, n))
    m = k.stop - k.start
    t = pa.table({
        "chip_id": [f"synthetic:r{r}_c{c}_s{size}" for r, c in zip(row[k], col[k])],
        "text": [""] * m, "source_id": [str(meta)] * m, "source_name": [meta.name] * m,
        "content_type": ["sentinel-2-chip"] * m, "page_number": np.arange(k.start, k.stop),
        "metadata_json": [json.dumps({"tile_id": "18TWL"})] * m,
        "center_lat": lat[k], "center_lon": lon[k], "chip_row": row[k], "chip_col": col[k],
        "chip_size": np.full(m, size), "gsd": np.full(m, 10.0), "view": ["10m"] * m,
        "sensing_time": ["2026-11-20T15:55:49.024Z"] * m,
        "vector": pa.FixedSizeListArray.from_arrays(pa.array(v[k].ravel()), DIM)})
    names.append(f"part-{i:04d}.parquet")
    pq.write_table(t, out / "parts" / names[-1])
(out / "manifest.json").write_text(json.dumps(
    {"vector_dim": DIM, "metric": "sqeuclidean", "rows": n, "parts": len(names), "fragments": names,
     "generation": "synthetic"}, indent=2))
print(f"{n} made-up tiles in {out}")
