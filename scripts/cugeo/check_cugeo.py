"""cuGeo's own small check: its published taxi/building tutorial query, all 100 rows against its expected file."""
import json
from collections import Counter
from pathlib import Path

import cugeo.geometry as geo

b = geo.build_identity()
print("library", b.library, "| SDK", b.cuda_sdk.version, b.cuda_sdk.provider, b.cuda_sdk.profile)
root = Path("/opt/cugeo/src/cugeo-geometry/crates/execution/tests/fixtures/spatialbench-q8-local-files")
tables = {n: geo.table_from_file(root / f"{n}.parquet") for n in ("trip", "building")}
result = geo.sql((root / "q8.sql").read_text(), tables=tables)
records = json.loads((root / "q8-expected.json").read_text())["rows"]
assert Counter(result.rows) == Counter(tuple(r[c] for c in result.columns) for r in records)
keys = [(-r[2], r[0]) for r in result.rows]
assert keys == sorted(keys)
print("PASS: all", len(result.rows), "expected rows match")
