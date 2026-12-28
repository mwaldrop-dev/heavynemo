"""How much can be seen in each fetched square: brightness and contrast (grey values, 0 to 255). No GPU, no scores.
Contrast = distance between the 5th and 95th percentile, after a 4x4 average so that camera noise does not count."""
import os, sys, glob; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from concurrent.futures import ProcessPoolExecutor
import numpy as np, pandas as pd
from coast import D
def one(f):
    z = np.load(f); k = z["fin"] == 1
    if not k.any(): return None
    p = z["px"][k].astype(np.float32).mean(1); p = p.reshape(len(p), 32, 4, 32, 4).mean((2, 4)).reshape(len(p), -1); q = np.percentile(p, [5, 50, 95], axis=1)
    return pd.DataFrame(dict(i=z["i"][k], t=z["t"][k], mid=q[1], contrast=q[2] - q[0]))
if __name__ == "__main__":
    with ProcessPoolExecutor(10) as ex: x = pd.concat([r for r in ex.map(one, sorted(glob.glob(D + "crops3/[rm]*.npz")), chunksize=4) if r is not None])
    T = pd.read_parquet(D + "data/tiles2.parquet"); x["flight"] = T.flight.values[x.t.values]; x.to_parquet(D + "data/seeing.parquet")
    x["flat"] = x.contrast < 15; x["dark"] = (x.mid < 30) & ~x.flat
    g = x.groupby("flight"); o = pd.DataFrame(dict(whole=g.size(), flat=g.flat.sum(), flat_pct=(100 * g.flat.mean()).round(1), dark=g.dark.sum(), dark_pct=(100 * g.dark.mean()).round(1), contrast_mid=g.contrast.median().round())); print(o.to_string()); print("all", len(x), "flat", int(x.flat.sum()), "dark", int(x.dark.sum()), "under 10:", int((x.contrast < 10).sum()), "under 20:", int((x.contrast < 20).sum()))
