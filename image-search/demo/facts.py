"""Write facts.json: the numbers about the preparation that "How it works" shows. No GPU, no server.

Usage: facts.py STORE_DIR EMBED_JSON SCORE_JSON
The load times were printed by prepare.py on 26 December 2026 and are entered here by hand. On another computer or scene, run
that computer's own preparation, put its times in LOADED, change MEASURED, and run this again.
"""
import json
import sys
import time
from pathlib import Path

import numpy as np

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from score import change                                 # noqa: E402
from tiles import read_store                             # noqa: E402

MEASURED = "Measured on 26 December 2026, on the laptop this demo was built on (NVIDIA RTX 5000 Ada)"
LOADED = {"load_tiles_s": 3.7, "load_cells_s": 0.1, "load_buildings_s": 4.9, "region_buildings": 9634452}

t, v = read_store(sys.argv[1])
embed = json.loads(Path(sys.argv[2]).read_text())
score = {r["change"]: r for r in json.loads(Path(sys.argv[3]).read_text()) if r["store"] == "overlap"}
size, step = int(t["chip_size"][0].as_py()), 64
start = time.time()
w = change(v, 1).astype(np.float32)
adjust = time.time() - start
a, b = np.random.default_rng(0).integers(0, len(v), (2, 200_000))
a, b = a[a != b], b[a != b]
pairs = {}
for name, m in (("before", v / np.linalg.norm(v, axis=1, keepdims=True)), ("after", w)):
    s = np.einsum("ij,ij->i", m[a], m[b])
    pairs[name] = {"middle": round(float(np.median(s)), 2), "low": round(float(np.percentile(s, 5)), 2), "high": round(float(np.percentile(s, 95)), 2),
                   "bins": np.histogram(s, 50, (-1, 1))[0].tolist()}
facts = {"measured": MEASURED, "taken": "20 November 2026", "positions": ((10980 - size) // step + 1) ** 2, "embed_s": round(embed["seconds"], 1),
         "adjust_s": round(adjust, 1), **LOADED, "pairs": pairs, "pairs_n": len(a),
         "found_before": round(100 * score["as is"]["top50"], 1), "found_after": round(100 * score["minus mean and 1"]["top50"], 1)}
(HERE / "facts.json").write_text(json.dumps(facts, indent=1) + "\n", encoding="utf-8")
print({k: v for k, v in facts.items() if k != "pairs"}, {k: {**v, "bins": sum(v["bins"])} for k, v in pairs.items()})
