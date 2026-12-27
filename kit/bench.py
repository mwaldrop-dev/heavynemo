"""Time buffer and clip with and without cuGeo, and compare with the laptop.   bench.py [ROWS|all ...]

Every query adds up the areas of the result, so the answers can be checked against each other and the laptop's.
The first run of each query loads its data and is dropped. Results go to results/<GPU>-<time>.json.
Settings: ONLY=cugeo skips plain HeavyDB; LABEL names the results.
"""
import glob
import json
import os
import re
import statistics
import subprocess
import sys
import threading
import time

from heavy_cugeo import HeavyDB

KIT = os.environ["KIT"]
ALL = 9634452
sizes = [ALL if s == "all" else int(s) for s in sys.argv[1:]] or [100000, 1000000, ALL]
sys.path.insert(0, os.path.join(KIT, "scripts", "heavydb-cugeo", "demo"))
from demo import SQL  # noqa: E402  the same queries as the demo page


def smi(what):
    return subprocess.check_output(["nvidia-smi", "-i", os.environ.get("GPU", "0"), "--query-gpu=" + what,
                                    "--format=csv,noheader,nounits"], text=True).strip()


def stages(since):
    """The last line that cuGeo's side logged after that point: milliseconds for each stage."""
    log = max(glob.glob(os.path.join(os.environ["DB_DIR"], "log", "heavydb.INFO*")), key=os.path.getmtime)
    with open(log, errors="replace") as f:
        f.seek(since if os.path.getsize(log) >= since else 0)
        lines = [x for x in f if "; ms: marshal" in x]
    return {k: float(v) for k, v in re.findall(r"([a-z]+) ([\d.e+-]+)", lines[-1].split("cuGeo ")[1])} if lines else {}


def log_size():
    return max((os.path.getsize(p) for p in glob.glob(os.path.join(os.environ["DB_DIR"], "log", "heavydb.INFO"))), default=0)


gpu = smi("name")
out = {"gpu": gpu, "driver": smi("driver_version"), "gpu_mib": int(smi("memory.total")), "cpu_threads": os.cpu_count(),
       "cpu": next((x.split(":")[1].strip() for x in open("/proc/cpuinfo") if x.startswith("model name")), "?"),
       "batch_rows": os.environ.get("CUGEO_BATCH_ROWS", "250000"), "results": {}}
peak, busy = [0], [True]


def watch():
    while busy[0]:
        peak[0] = max(peak[0], int(smi("memory.used")))
        time.sleep(0.3)


db = HeavyDB(port=6294)
base = json.load(open(os.path.join(KIT, "laptop-results.json"))) if os.path.exists(os.path.join(KIT, "laptop-results.json")) else {"results": {}}
threading.Thread(target=watch, daemon=True).start()
wrong = False
print(f"{gpu}, {os.cpu_count()} CPU threads\n{'':28}{'seconds':>9}{'laptop':>9}{'times faster':>14}")
for n in sizes:
    for op in ("buffer", "clip"):
        for engine in ("cugeo", "plain")[:1 if os.environ.get("ONLY") == "cugeo" else 2]:
            runs = (1 if n > 1_000_000 else 2) if engine == "plain" else 3
            times, since, detail = [], log_size(), {}
            for _ in range(runs + 1):
                t = time.perf_counter()
                area = db.scalar(SQL[op, engine].format(n=n))
                times.append(time.perf_counter() - t)
            key = f"{op} {engine} {n}"
            out["results"][key] = r = {"seconds": statistics.median(times[1:]), "runs": times, "area": area}
            if engine == "cugeo":
                time.sleep(0.3)
                r["stages_ms"] = stages(since)
            then = base["results"].get(key)
            print(f"{op + ', ' + engine:16}{n:>12,}{r['seconds']:9.2f}" +
                  (f"{then['seconds']:9.2f}{then['seconds'] / r['seconds']:14.1f}" if then else ""), flush=True)
            same = [x["results"].get(f"{op} {e} {n}") for x in (out, base) for e in ("cugeo", "plain")]
            if any(s and abs(s["area"] / area - 1) > 1e-6 for s in same):
                wrong = True
                print("   WRONG: this area differs from another run's:", [s and s["area"] for s in same])
busy[0] = False
out["gpu_peak_mib"] = peak[0]
os.makedirs(os.path.join(KIT, "results"), exist_ok=True)
path = os.path.join(KIT, "results", f"{re.sub(r'[^A-Za-z0-9]+', '-', os.environ.get('LABEL', gpu))}-{time.strftime('%Y%m%d-%H%M%S')}.json")
json.dump(out, open(path, "w"), indent=1)
print(f"Peak GPU memory in use, all programs: {peak[0] / 1024:.1f} GB. Saved {path}")
sys.exit(wrong)
