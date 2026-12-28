"""Clay features of saved squares: features.py IN.npz OUT.npz, on COAST_DEVICE. Goes on where it stopped."""
import os, sys, time
import numpy as np, shapely, pyarrow.parquet as pq, torch
from coast import *
torch.set_num_threads(int(os.environ.get('COAST_CPU_THREADS', os.cpu_count()))); z = np.load(sys.argv[1]); ids = z["id"]; deg = pq.read_table(D + "data/b.parquet", columns=["id", "deg"]).to_pandas().set_index("id").deg.loc[ids]; m = masks(shapely.from_wkb(deg.values), z["lon"], z["lat"]); gpu = Gpu("features"); run = clay(); px, lo, la = z["px"], z["lon"], z["lat"]; out = sys.argv[2]; f = np.zeros((len(ids), 1024), np.float16); n0 = 0
if os.path.exists(out): w = np.load(out); n0 = int(w["n"]); f[:n0] = w["feat"][:n0]
t = time.time()
for i in range(n0, len(ids), 32):
    f[i:i + 32] = run(px[i:i + 32], lo[i:i + 32], la[i:i + 32], m[i:i + 32]); gpu.rest()
    if (i // 32) % 20 == 19 or i + 32 >= len(ids): np.savez(out + ".part.npz", id=ids, feat=f, n=min(i + 32, len(ids))); os.replace(out + ".part.npz", out); print(min(i + 32, len(ids)), "of", len(ids), round((min(i + 32, len(ids)) - n0) / (time.time() - t), 2), "a second", flush=True)
print(gpu.end())
