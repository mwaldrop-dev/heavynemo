"""Put this machine's loading times in facts.json, which "How it works" shows.   image_facts.py PREPARE_LOG STORE_DIR

The fingerprints came with the kit, so the time to make them stays the laptop's, and the page says so."""
import datetime
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "image-search"))
from score import change                                 # noqa: E402
from tiles import read_store                             # noqa: E402

path = HERE / "image-search/demo/facts.json"
facts, log = json.loads(path.read_text(encoding="utf-8")), Path(sys.argv[1]).read_text()
for key, table in (("load_tiles_s", "demo_tiles"), ("load_cells_s", "demo_tile_cells"), ("load_buildings_s", "demo_buildings")):
    facts[key] = float(re.search(rf"^{table}: .* rows, ([\d.]+) s", log, re.M)[1])
_, v = read_store(sys.argv[2])
t = time.time()
change(v, 1)
facts["adjust_s"] = round(time.time() - t, 1)
gpu = subprocess.run(["nvidia-smi", "-i", os.environ.get("GPU") or "0", "--query-gpu=name", "--format=csv,noheader"], capture_output=True, text=True, check=True).stdout.strip()
day = datetime.date.today()
facts["measured"] = (f"Steps 2 to 4 were measured on 26 December 2026 on the laptop this demo was built on (NVIDIA RTX 5000 Ada). "
                     f"Steps 5 and 6 were measured on {day.day} {day:%B %Y} on this computer ({gpu})")
path.write_text(json.dumps(facts, indent=1) + "\n", encoding="utf-8")
print("facts.json:", {k: facts[k] for k in ("adjust_s", "load_tiles_s", "load_cells_s", "load_buildings_s")})
