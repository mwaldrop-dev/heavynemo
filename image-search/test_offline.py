"""Checks that need neither a GPU nor a HeavyDB server. Usage: test_offline.py STORE_DIR ROWS.arrow

ROWS.arrow is what load_tiles.py --dry-run wrote for the same store.
"""
import sys

import numpy as np
import pyarrow as pa
import shapely

from judge import judge
from tiles import DIM, literal, read_store, to_columns

t, v = read_store(sys.argv[1])
with pa.memory_map(sys.argv[2]) as f:
    o = pa.ipc.open_file(f).read_all()
n = len(t)

# Loader output
assert len(o) == n and o["tile_id"].to_pylist() == list(range(n))
f = o["fingerprint"].combine_chunks()
assert (np.diff(f.offsets.to_numpy()) == DIM).all()
w = f.values.to_numpy().reshape(n, DIM)
assert w.dtype == np.float32 and np.abs(np.linalg.norm(w.astype(float), axis=1) - 1).max() < 1e-6
assert np.array_equal(w, v), "fingerprints changed on the way"
g = shapely.from_wkt(o["footprint"].to_pylist())
assert shapely.is_valid(g).all() and shapely.is_ccw(shapely.get_exterior_ring(g)).all()
assert np.allclose(shapely.area(g), (10.0 * t["chip_size"].to_numpy()) ** 2)
assert o["chip_id"].to_pylist() == t["chip_id"].to_pylist()
# Columns as they go to HeavyDB, taken through the real wire format and back. The last slice is a short one.
from thrift.protocol import TBinaryProtocol              # noqa: E402
from thrift.transport import TTransport                  # noqa: E402

s = n - 137
cols = to_columns(o.slice(s).combine_chunks())
for name, c in zip(o.column_names, cols):
    buf = TTransport.TMemoryBuffer()
    c.write(TBinaryProtocol.TBinaryProtocolAccelerated(buf))
    back = type(c)()
    back.read(TBinaryProtocol.TBinaryProtocolAccelerated(TTransport.TMemoryBuffer(buf.getvalue())))
    assert back == c and len(back.nulls) == n - s, name
    if name == "fingerprint":
        got = np.array([x.data.real_col for x in back.data.arr_col], dtype=np.float32)
        assert np.array_equal(got, v[s:]), "fingerprints changed in the wire format"
    if name == "tile_id":
        assert back.data.int_col == list(range(s, n))
    if name == "sensed":
        assert back.data.int_col[0] == int(np.datetime64(t["sensing_time"][s].as_py()[:19], "s").astype(int))
print("loader rows and columns: ok")

# A fingerprint written as SQL text reads back as the same float32 values
assert np.array_equal(np.array(literal(v[0])[1:-1].split(","), dtype=np.float32), v[0])
print("array literal: ok")

# The judge accepts a float32 ranking and rejects damaged ones
v64 = v / np.linalg.norm(v.astype(float), axis=1, keepdims=True)
for q in (0, n // 2, n - 1):
    exact = v64 @ v64[q]
    s = v @ v[q]
    ids = np.argsort(-s, kind="stable")[:50]
    assert judge(ids, s[ids], exact, 50)[0]
    assert ids[0] == q
    wrong = ids.copy()
    wrong[10] = np.argsort(-exact)[-1]
    assert not judge(wrong, exact[wrong], exact, 50)[0], "missed a wrong tile"
    assert not judge(ids[::-1], s[ids[::-1]], exact, 50)[0], "missed a reversed order"
    assert not judge(ids, s[ids] + 1e-4, exact, 50)[0], "missed wrong scores"
    assert not judge(ids[:49], s[ids[:49]], exact, 50)[0], "missed a short result"
print("checker: accepts the right ranking, rejects four kinds of damage")
