"""The only program of the live demo that uses the GPU. Loads Clay once, then scores one town for each line on standard input.
Reuses the coast run's code: the model, outline masks and scorer from coast-damage/handoff, and the Gpu watcher from coast-damage/scripts, which
stops this process above the memory or temperature limit and at a new GPU driver error in Windows' logs."""
import os, sys, json, time, importlib.util
out = os.fdopen(os.dup(1), "w", buffering=1); os.dup2(2, 1)                    # library messages go to the log, never into the answers
say = lambda **k: out.write(json.dumps(k) + "\n")
DATA = os.environ["HL_DATA"]; COAST = os.environ["HL_COAST"]; BATCH = 16       # 16 buildings, so 32 pictures, at a time
def load(name, path): s = importlib.util.spec_from_file_location(name, path); m = importlib.util.module_from_spec(s); s.loader.exec_module(m); return m
C = load("coast", COAST + "/handoff/scripts/coast.py"); W = load("coast_laptop", COAST + "/scripts/coast.py"); clock = lambda: time.clock_gettime(time.CLOCK_MONOTONIC_RAW)

class Gpu(W.Gpu):
    def stop(s, why): say(t="stop", why=why); super().stop(why)                # tell the page first; then the process ends
try: gpu = Gpu("live")
except (SystemExit, AssertionError) as e: say(t="stop", why=str(e)); sys.exit(9)
import numpy as np, shapely
t0 = clock(); run = C.clay(); M = C.load_scorer("state_both_dates")
run(np.zeros((2 * BATCH, 3, 128, 128), np.uint8), np.full(2 * BATCH, -83.5), np.full(2 * BATCH, 29.8), np.ones((2 * BATCH, 256), bool))      # first call is slow, so do it now
load_s = clock() - t0; say(t="ready", seconds=round(load_s, 1)); used, last = 0.0, 0.0

for line in sys.stdin:
    key = json.loads(line)["town"]
    if clock() - last >= 60: used = 0.0
    if used > 100: say(t="rest", seconds=round(60 - (clock() - last))); time.sleep(max(0, 60 - (clock() - last))); used = 0.0       # the coast run's rule: rest 60 s after 105 s of work
    gpu.maxc = gpu.maxm = 0; q0 = clock(); z = np.load(f"{DATA}/towns/{key}/squares.npz", allow_pickle=True)
    A, B, lo, la = z["august"], z["after"], z["lon"], z["lat"]; mk = C.masks(shapely.from_wkb(z["deg"]), lo, la); n = len(lo); read_s = clock() - q0; q1 = clock()
    for i in range(0, n, BATCH):
        s = slice(i, i + BATCH); k = len(lo[s])
        f = run(np.concatenate([B[s], A[s]]), np.r_[lo[s], lo[s]], np.r_[la[s], la[s]], np.concatenate([mk[s], mk[s]]))
        p = M.predict_proba(f)[:, 1]; after, august = p[:k], p[k:]; rank = after * (1 - august)
        say(t="scores", items=[[i + j, round(float(after[j]), 5), round(float(august[j]), 5), round(float(rank[j]), 5)] for j in range(k)], done=i + k, seconds=round(clock() - q1, 3))
    sec = clock() - q1; time.sleep(1.1)                                        # one more reading by the watcher, after the last batch
    say(t="scored", n=n, seconds=round(sec, 2), read=round(read_s, 2), max_c=gpu.maxc, max_mib=gpu.maxm)
    last = clock(); used += sec; gpu.events(); say(t="clean")                  # looks in Windows' logs; stops this process if there is a new driver error
