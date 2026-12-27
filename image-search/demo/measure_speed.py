"""Run every speed test through the page, with the GPU's memory watched, and write speed-facts.json: the waits the page announces
and the earlier runs it lists. The page must be running and nobody else should use it.

Usage: measure_speed.py [PORT] [TASK-ROWS ...]   for example measure_speed.py 8770 buffer-100000 clip-9634452; default all
"""
import datetime
import json
import os
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
PORT = sys.argv[1] if len(sys.argv) > 1 else "8770"
peak = 0
SAFE = int(os.environ.get("GPU_MOST_MIB") or 7900)       # MiB in all; above this the test is cancelled


def ask(path, post=False):
    r = urllib.request.Request(f"http://127.0.0.1:{PORT}{path}", method="POST" if post else "GET", headers={"X-Speed-Test": "1"} if post else {})
    with urllib.request.urlopen(r) as f:
        return json.loads(f.read())


def watch():
    global peak
    while True:
        out = subprocess.run(["nvidia-smi", "-i", os.environ.get("GPU") or "0", "--query-gpu=memory.used", "--format=csv,noheader,nounits"], capture_output=True, text=True).stdout
        peak = max(peak, int(out.split()[0]))
        if int(out.split()[0]) > SAFE:
            ask("/speed/stop", True)
        time.sleep(0.1)


threading.Thread(target=watch, daemon=True).start()
c, path = ask("/speed/choices"), HERE / "speed-facts.json"
facts = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {"runs": {}}
bad = 0
for s, (rows, _) in enumerate(c["sizes"]):
    for t, (task, _) in enumerate(c["tasks"]):
        name = f"{task}-{rows}"
        if sys.argv[2:] and name not in sys.argv[2:]:
            continue
        time.sleep(1)
        peak, begin = 0, time.perf_counter()
        try:
            j = ask(f"/speed/start?task={t}&size={s}", True)
        except urllib.error.HTTPError as e:              # refused, for example because too little memory is free
            bad += 1
            print(name, "not run:", json.loads(e.read())["error"], flush=True)
            continue
        while j["running"]:
            time.sleep(0.2)
            j = ask("/speed/state")
        if j["end"] != "done":
            bad += 1
            print(name, j["end"], j["error"], "GPU peak", peak, flush=True)
            continue
        a, b, d = j["results"]["cugeo"], j["results"]["plain"], ask("/speed/shapes")
        off = abs(a["area_m2"] - b["area_m2"]) / b["area_m2"]
        same = a["rows"] == b["rows"] and off < 1e-6 and d["same_ids"]
        bad += not same
        facts["runs"][name] = {"cugeo": a["seconds"], "plain": b["seconds"], "all": round(time.perf_counter() - begin, 1), "gpu_peak_mib": peak}
        print(f"{name}: with cuGeo {a['seconds']:.2f} s, alone {b['seconds']:.2f} s, {b['seconds'] / a['seconds']:.1f} times; {'agree' if same else 'DIFFER'}: "
              f"{a['rows']:,} and {b['rows']:,} rows, area off by {off:.1e}, drawn shapes off by {d['worst_m2']:.1e} m2; in all {facts['runs'][name]['all']} s, GPU peak {peak} MiB", flush=True)
now = datetime.date.today()
facts["measured"] = f"measured on {now.day} {now:%B %Y} on this computer"
path.write_text(json.dumps(facts, indent=1), encoding="utf-8", newline="\n")
raise SystemExit(bool(bad))
