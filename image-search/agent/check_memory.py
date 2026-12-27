"""GPU memory of all programs for growing distances, smallest first. Stops asking for more once a step passes LIMIT.

A guard ends the demo HeavyDB if the whole GPU passes STOP, so run this only when with-server.sh started that server.
Usage: check_memory.py SERVER_PID
"""
import os
import signal
import subprocess
import sys
import threading
import time
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / "demo"), str(HERE.parent)]
from engine import Engine                                # noqa: E402

LIMIT, STOP = 7000, 8200                                 # MiB
pid, peak, done = int(sys.argv[1]), [0], threading.Event()


def used():
    return int(subprocess.run(["nvidia-smi", "--query-gpu=memory.used", "--format=csv,noheader,nounits"], capture_output=True, text=True).stdout)


def guard():
    while not done.is_set():
        peak[0] = max(peak[0], used())
        if peak[0] > STOP:
            os.kill(pid, signal.SIGKILL)
            print(f"GUARD: {peak[0]} MiB, server ended", flush=True)
            os._exit(2)
        time.sleep(0.05)


threading.Thread(target=guard, daemon=True).start()
e = Engine(str(next(iter(sorted(Path("/opt/geonemo-search/data/scenes").glob("*.SAFE"))))))
print("server started:", used(), "MiB", flush=True)
for metres in [None, 1, 100, 250, 500, 750, 1000, 1250, 1500, 2000]:
    for x in e.examples:
        peak[0] = 0
        d = e.search(x["tile"], 50, metres)
        time.sleep(0.15)
        n = d["nearby"]["buildings"] if metres else 0
        print(f"{metres} m, {x['name']}: {n:,} buildings, peak {peak[0]} MiB, after {used()} MiB, {d['steps'][-1]['ms']:.0f} ms", flush=True)
        if peak[0] > LIMIT:
            print("stopping here")
            done.set()
            raise SystemExit
done.set()
