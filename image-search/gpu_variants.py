"""Which way of writing the search really runs on the GPU? HeavyDB falls back to the CPU without telling the client,
so each form is judged by the server log. Usage: gpu_variants.py STORE_DIR DATABASE TILE_ID"""
import statistics
import sys
import time

import numpy as np

from judge import judge
from tiles import connect, literal, read_store, rows

LOG = "/opt/heavydb-cugeo-pr1115/data/log/heavydb.INFO"
_, v = read_store(sys.argv[1])
q = int(sys.argv[3])
exact = v.astype(float) @ v[q].astype(float)
nums = literal(v[q])[1:-1].split(",")
tail = "FROM image_tiles ORDER BY s DESC LIMIT 50"
forms = {
    "literal {...}": f"SELECT tile_id, DOT_PRODUCT(fingerprint, {{{','.join(nums)}}}) AS s {tail}",
    "literal first": f"SELECT tile_id, DOT_PRODUCT({{{','.join(nums)}}}, fingerprint) AS s {tail}",
    "one-row subquery": f"""SELECT t.tile_id, DOT_PRODUCT(t.fingerprint, p.f) AS s
        FROM image_tiles t, (SELECT fingerprint AS f FROM image_tiles WHERE tile_id = {q}) p ORDER BY s DESC LIMIT 50""",
    "loop join hint": f"""SELECT /*+ loop_join_inner_table_max_num_rows(100000), allow_loop_join */ t.tile_id,
        DOT_PRODUCT(t.fingerprint, p.fingerprint) AS s
        FROM image_tiles t, image_tiles p WHERE p.tile_id = {q} ORDER BY s DESC LIMIT 50""",
}
for gpu in (False, True):
    db = connect(sys.argv[2], gpu)
    for name, sql in forms.items():
        with open(LOG) as log:
            log.seek(0, 2)
            ms = []
            try:
                for r in range(8):
                    t = time.perf_counter()
                    res = db.sql(sql)
                    ms.append(1000 * (time.perf_counter() - t))
                ids, s = rows(res)[:2]
                ok = judge(ids, s, exact, 50)
                note = f"median {statistics.median(ms[1:]):.0f} ms (first {ms[0]:.0f}); right {ok[0]}, same order {ok[1]}"
            except Exception as e:
                note = "failed: " + str(getattr(e, "error_msg", e))[:200]
            new = log.read()
        fell = "Retrying current query step" in new or "Failed to generate PTX" in new
        print(f"{'GPU' if gpu else 'CPU'} mode, {name}: {note}{'; FELL BACK TO CPU' if fell else ''}", flush=True)
    db.close()
