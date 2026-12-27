"""Shared pieces: read GeoNeMo's fingerprint store, and talk to HeavyDB.

GeoNeMo's pipeline writes <db-uri>/<table>/manifest.json and parts/*.parquet. Each row is one image tile with a
1,024-value `vector` of length 1, its pixel offset in the scene (chip_row, chip_col) and its centre.
"""
import json
import os
import re
import sys
from pathlib import Path

import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq
import pyproj

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts", "cugeo"))
from heavy_cugeo import HeavyDB                          # noqa: E402  (the existing client, only imported)

DIM = 1024
PIXEL = 10.0                                             # metres


def read_store(path):
    """Return (payload table, float32 matrix) for the fragments the manifest names, in manifest order."""
    root = Path(path)
    man = json.loads((root / "manifest.json").read_text())
    if man["vector_dim"] != DIM:
        raise ValueError(f"expected {DIM} values per fingerprint, the store has {man['vector_dim']}")
    parts, vecs = [], []
    for name in man["fragments"]:
        t = pq.read_table(root / "parts" / name)
        v = t["vector"].combine_chunks()
        if v.null_count or v.type.list_size != DIM:
            raise ValueError(f"bad vector column in {name}")
        vecs.append(v.flatten().to_numpy(zero_copy_only=False).reshape(-1, DIM).astype(np.float32))
        parts.append(t.drop_columns(["vector"]))
    t = pa.concat_tables(parts, promote_options="default")
    m = np.concatenate(vecs)
    if len(t) != man["rows"] or not np.isfinite(m).all():
        raise ValueError("row count or values do not match the manifest")
    return t, m


def scene_grid(source_id):
    """(EPSG code, x of the left edge, y of the top edge) of the 10 m grid, from the scene's own metadata."""
    root = Path(os.environ.get("SCENE_DIR") or Path(source_id).parent)    # the kit keeps the metadata elsewhere
    found = list(root.glob("GRANULE/*/MTD_TL.xml"))
    if len(found) != 1:
        raise ValueError(f"expected one MTD_TL.xml beside {source_id}, found {len(found)}")
    xml = found[0].read_text()
    epsg = int(re.search(r"<HORIZONTAL_CS_CODE>EPSG:(\d+)<", xml).group(1))
    geo = re.search(r'<Geoposition resolution="10">\s*<ULX>(-?\d+)</ULX>\s*<ULY>(-?\d+)</ULY>', xml)
    return epsg, float(geo.group(1)), float(geo.group(2))


def boxes(row, col, size, ulx, uly):
    x0 = ulx + PIXEL * col
    y1 = uly - PIXEL * row
    return x0, y1 - PIXEL * size, x0 + PIXEL * size, y1


def to_lonlat(epsg):
    return pyproj.Transformer.from_crs(epsg, 4326, always_xy=True)


def connect(db, gpu=False):
    """Open a session. CPU mode unless gpu=True, so that nothing uses the GPU by accident."""
    h = HeavyDB(port=int(os.environ.get("HEAVY_PORT", "6294")), db=db)
    h.set_device(gpu)
    return h


def literal(v):
    """A fingerprint as a HeavyDB array literal; 9 digits give back the same float32."""
    return "{" + ",".join(f"{float(x):.9g}" for x in v) + "}"


def to_columns(table):
    """A pyarrow table as HeavyDB columns. Its Arrow loader refuses arrays; load_table_binary_columnar takes them."""
    from heavydb.thrift.ttypes import TColumn, TColumnData

    out = []
    for c in table.columns:
        c, no = c.combine_chunks(), [False] * len(c)
        if pa.types.is_list(c.type):
            w = len(c.values) // max(len(c), 1)
            flat, inner = c.flatten().to_pylist(), [False] * w
            d = TColumnData(arr_col=[TColumn(TColumnData(real_col=flat[i * w:(i + 1) * w]), inner)
                                     for i in range(len(c))])
        elif pa.types.is_floating(c.type):
            d = TColumnData(real_col=c.to_pylist())
        elif pa.types.is_string(c.type):
            d = TColumnData(str_col=c.to_pylist())
        else:                                            # integers, and timestamps as seconds since 1970
            d = TColumnData(int_col=c.cast(pa.int64()).to_pylist())
        out.append(TColumn(d, no))
    return out


def rows(result):
    """Columns of a query result as lists."""
    out = []
    for c in result.row_set.columns:
        d = c.data
        out.append(d.int_col or d.real_col or d.str_col or [])
    return out
