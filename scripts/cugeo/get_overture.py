"""Download one area of Overture Maps (buildings and administrative areas) from its public bucket.

Only the parquet row groups that touch the area, and only the columns listed, are read. Rows are then cut to those whose
bounding box centre is in the area. Data: (c) OpenStreetMap contributors, Overture Maps Foundation, ODbL 1.0.
Usage: get_overture.py OUTDIR [xmin ymin xmax ymax]      default area: New York metro region
"""
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor

import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.parquet as pq
from pyarrow import fs

RELEASE = "2026-12-16.0"
ROOT = f"overturemaps-us-west-2/release/{RELEASE}"
OUT = sys.argv[1]
X0, Y0, X1, Y1 = map(float, sys.argv[2:6]) if len(sys.argv) > 5 else (-75.6, 38.9, -71.8, 42.1)
LAYERS = {"buildings": ("theme=buildings/type=building", ["id", "geometry", "bbox"]),
          "divisions": ("theme=divisions/type=division_area",
                        ["id", "geometry", "bbox", "subtype", "class", "country", "region", "names"])}
s3 = fs.S3FileSystem(anonymous=True, region="us-west-2", connect_timeout=20, request_timeout=120)


def groups(info):
    m = pq.ParquetFile(s3.open_input_file(info.path)).metadata
    names = [m.row_group(0).column(c).path_in_schema for c in range(m.num_columns)]
    ix = [names.index("bbox." + k) for k in ("xmin", "xmax", "ymin", "ymax")]
    hit = []
    for g in range(m.num_row_groups):
        a, b, c, d = (m.row_group(g).column(i).statistics for i in ix)
        if a.min <= X1 and b.max >= X0 and c.min <= Y1 and d.max >= Y0:
            hit.append((info.path, g, m))
    return hit


def read(job, cols):
    path, g, meta = job
    for attempt in range(4):
        try:
            t = pq.ParquetFile(s3.open_input_file(path), metadata=meta, pre_buffer=True).read_row_group(g, columns=cols)
            break
        except OSError:
            if attempt == 3:
                raise
            time.sleep(2 ** attempt)
    b = t["bbox"].combine_chunks()
    x = pc.divide(pc.add(pc.struct_field(b, "xmin").cast("float64"), pc.struct_field(b, "xmax").cast("float64")), 2.0)
    y = pc.divide(pc.add(pc.struct_field(b, "ymin").cast("float64"), pc.struct_field(b, "ymax").cast("float64")), 2.0)
    keep = pc.and_(pc.and_(pc.greater_equal(x, X0), pc.less(x, X1)), pc.and_(pc.greater_equal(y, Y0), pc.less(y, Y1)))
    return t.filter(keep)


os.makedirs(OUT, exist_ok=True)
for name, (theme, cols) in LAYERS.items():
    t0 = time.time()
    infos = [i for i in s3.get_file_info(fs.FileSelector(f"{ROOT}/{theme}")) if i.is_file]
    with ThreadPoolExecutor(16) as ex:
        jobs = [j for h in ex.map(groups, infos) for j in h]
        parts, rows = [], 0
        dest = os.path.join(OUT, f"{name}.parquet")
        writer = None
        for i, t in enumerate(ex.map(lambda j: read(j, cols), jobs)):
            t = t.replace_schema_metadata(None)
            writer = writer or pq.ParquetWriter(dest + ".part", t.schema, compression="zstd")
            writer.write_table(t)
            rows += t.num_rows
            if i % 50 == 49:
                print(f"  {name}: {i + 1}/{len(jobs)} groups, {rows:,} rows, {time.time() - t0:.0f} s", flush=True)
        writer.close()
    os.replace(dest + ".part", dest)
    print(f"{name}: {rows:,} rows, {os.path.getsize(dest) / 1e6:.0f} MB, {time.time() - t0:.0f} s", flush=True)
