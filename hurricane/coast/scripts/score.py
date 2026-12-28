"""Score every ready square while the fetch is still going. Writes parts of scores3/ with id row, tile, score, cover and the
1,024-number feature (float16). Starts again where it stopped: buildings already in a part are skipped."""
import os, sys, time, json, glob; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pyarrow.parquet as pq, shapely
from concurrent.futures import ProcessPoolExecutor
from coast import *
CD = os.environ.get("COAST_CROPS3", D + "crops3/"); OUT = os.environ.get("COAST_SCORES3", D + "scores3/"); BS = int(os.environ.get("COAST_BATCH", "128")); clock = lambda: time.clock_gettime(time.CLOCK_MONOTONIC_RAW)
b = pq.read_table(D + "data/b.parquet", columns=["lon", "lat", "deg"]); LO, LA = b["lon"].to_numpy(), b["lat"].to_numpy(); DEG = b["deg"].combine_chunks()
def load(f):
    z = np.load(f); k = z["fin"] > 0
    if not k.any(): return None
    i = z["i"][k]; return i, z["t"][k], z["ok"][k], z["fin"][k], z["px"][k], masks(shapely.from_wkb(DEG.take(i).to_numpy(zero_copy_only=False)), LO[i], LA[i])
if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True); m = load_scorer("old_keaton"); seen = np.zeros(len(LO), bool); old = glob.glob(OUT + "s*.npz")
    for f in old: seen[np.load(f)["i"]] = True
    part = len(old); ex = ProcessPoolExecutor(6); ex.submit(int, 1).result(); list(ex.map(int, range(12))); gpu = Gpu("coast"); run = clay(); files, buf, n, model, t0 = set(), [], 0, 0.0, clock(); last = 0
    def flush():
        global buf, part, n, model
        i, t, ok, fin, px, mk = [np.concatenate(v) for v in zip(*buf)]; buf = []; f = []
        for j in range(0, len(i), BS): q = clock(); f.append(run(px[j:j + BS], LO[i[j:j + BS]], LA[i[j:j + BS]], mk[j:j + BS])); model += clock() - q; gpu.rest()
        f = np.concatenate(f); np.savez(OUT + "part.npz", i=i, t=t, ok=ok, fin=fin, score=m.predict_proba(f)[:, 1].astype(np.float32), feat=f.astype(np.float16)); os.replace(OUT + "part.npz", OUT + f"s{part:05d}.npz"); part += 1; n += len(i)
    while True:
        end = os.path.exists(CD + "DONE.json"); new = sorted(f for f in glob.glob(CD + "[rm]*.npz") if ".part" not in f and f not in files)
        for a in range(0, len(new), 24):
            for x in ex.map(load, new[a:a + 24]):
                if x is None: continue
                k = ~seen[x[0]]; seen[x[0]] = True
                if k.any(): buf.append(tuple(v[k] for v in x))
                if sum(len(v[0]) for v in buf) >= 2048: flush()
            files.update(new[a:a + 24])
            if clock() - last > 60: last = clock(); print(f"[{clock() - t0:.0f} s] {n} scored, {n / max(model, 1e-9):.0f}/s of model time, {len(files)} files, max {gpu.maxc} C", flush=True)
        if not new:
            if end: break
            gpu.rest() if time.time() - gpu.b0 > 20 else None; time.sleep(5)
    if buf: flush()
    r = dict(kind=DEVICE + ", coast", squares=n, seconds_all=round(clock() - t0, 1), seconds_model=round(model, 1), per_s=round(n / max(model, 1e-9)), batch=BS, **gpu.end()); print(r); open(D + "data/score_log.jsonl", "a").write(json.dumps(r) + "\n")
