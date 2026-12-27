"""Buildings over 10,000 m2, from the demo's own table. CPU session. Usage: big_buildings.py OUT.npy (HeavyDB on port 6294)"""
import sys
from pathlib import Path

import numpy as np

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from tiles import connect                                # noqa: E402

t = connect("imagery").arrow("SELECT id, area, ST_X(ST_Centroid(g)) AS x, ST_Y(ST_Centroid(g)) AS y FROM demo_buildings WHERE area >= 10000")
np.save(sys.argv[1], np.column_stack([t[c].to_numpy() for c in ("id", "area", "x", "y")]))
print(len(t), "buildings over 10,000 m2")
