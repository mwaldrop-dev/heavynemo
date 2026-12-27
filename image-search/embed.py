"""Run `cugeo-pipeline pipeline ...` with a hard GPU memory cap, and record time and peak GPU memory.

Usage: embed.py REPORT.json <arguments of cugeo-pipeline pipeline>
GeoNeMo's own source is not changed; two of its functions are replaced in memory:
  - bands are decoded one at a time and kept in main memory until they are converted
  - cog_values converts in strips. The original holds four 1.9 GB arrays at once; by calculation it would peak near 8.5 GB.
The arithmetic is the same. Caps: 3 GB for CuPy, 2.5 GB for PyTorch (CUPY_GB, TORCH_GB change them).
"""
import json
import os
import subprocess
import sys
import threading
import time

os.environ["CUPY_GPU_MEMORY_LIMIT"] = str(int(float(os.environ.get("CUPY_GB", "3")) * 2**30))
TORCH_GB = float(os.environ.get("TORCH_GB", "2.5"))
STOP_GB = float(os.environ.get("STOP_GB", "8.0"))        # whole GPU, all processes; the run ends itself above this

report, args = sys.argv[1], sys.argv[2:]


def used_gb():
    r = subprocess.run(["/usr/lib/wsl/lib/nvidia-smi", "--query-gpu=memory.used", "--format=csv,noheader,nounits"],
                       capture_output=True, text=True, check=True)
    return float(r.stdout.split()[0]) / 1024


state = {"before_gb": used_gb(), "peak_gb": 0.0, "over": False}


def watch():
    while True:
        g = used_gb()
        state["peak_gb"] = max(state["peak_gb"], g)
        if g > STOP_GB:
            print(f"GPU memory {g:.1f} GB is over the {STOP_GB} GB stop line; ending the run", file=sys.stderr, flush=True)
            state["over"] = True
            save(3)
            os._exit(3)
        time.sleep(0.2)


def save(code):
    json.dump({**state, "args": args, "seconds": time.time() - t0, "exit": code}, open(report, "w"), indent=1)


t0 = time.time()
threading.Thread(target=watch, daemon=True).start()

import cupy as cp                                        # noqa: E402
import numpy as np                                       # noqa: E402
import torch                                             # noqa: E402

torch.cuda.set_per_process_memory_fraction(TORCH_GB * 2**30 / torch.cuda.get_device_properties(0).total_memory)

from cugeo.pipeline import cli, clay_reference, sentinel_l2a  # noqa: E402


def read(self, indexes):
    host = np.empty((len(indexes), self.height, self.width), dtype="uint16")
    band = cp.empty((self.height, self.width), dtype="uint16")
    for i, index in enumerate(indexes):
        self.readers[index - 1].read(1, out=band, backend="nvjpeg2k", overview_policy="base")
        cp.cuda.get_current_stream().synchronize()
        host[i] = band.get()
    return host


def cog_values(pixels, offsets, quantification, *, nodata=None, strip=1024):
    out = cp.empty(pixels.shape, dtype=cp.float32)
    missing = [0] * len(offsets) if nodata is None else nodata
    for b in range(len(pixels)):
        for y in range(0, pixels.shape[1], strip):
            raw = cp.asarray(pixels[b, y:y + strip])
            scaled = (raw.astype(cp.float32) + cp.float32(offsets[b])) * (10000 / quantification)
            out[b, y:y + strip] = cp.where(raw != missing[b], cp.maximum(scaled, 1), 0)
    return out


if os.environ.get("CHECK_CONVERSION") == "1":            # compare with GeoNeMo's own function on a small array
    p = np.random.default_rng(0).integers(0, 12000, (2, 300, 300), dtype=np.uint16)
    p[:, :20] = 0
    ours = cog_values(p, [-1000.0, -1000.0], 10000.0, nodata=[0, 0], strip=64)
    theirs = clay_reference.cog_values(cp.asarray(p), [-1000.0, -1000.0], 10000.0, nodata=[0, 0])
    assert ours.dtype == theirs.dtype and bool((ours == theirs).all()), "strip conversion differs"
    print("strip conversion matches GeoNeMo's own")

sentinel_l2a._RasterSpectralView.read = read
clay_reference.cog_values = cog_values
code = 0
try:
    cli.app(["--no-log-file", "pipeline", *args], standalone_mode=False)
except SystemExit as e:
    code = int(e.code or 0)
except Exception as e:                                   # click's Exit and real errors
    code = getattr(e, "exit_code", 1)
    print(f"{type(e).__name__}: {e}", file=sys.stderr)
state["torch_peak_gb"] = torch.cuda.max_memory_allocated() / 2**30
state["cupy_pool_gb"] = cp.get_default_memory_pool().total_bytes() / 2**30
save(code)
print(f"{time.time() - t0:.1f} s; GPU {state['before_gb']:.1f} GB before, peak {state['peak_gb']:.1f} GB (all processes)")
raise SystemExit(code)
