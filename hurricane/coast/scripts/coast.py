"""Shared parts: settings, photo windows over HTTP, the Clay model, GPU limits, scorers as plain numbers.
Every setting comes from the environment; settings.env lists them."""
import os, time, subprocess, threading, warnings, numpy as np
warnings.filterwarnings("ignore")
E = os.environ.get; HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__))) + "/"
slash = lambda p: p.rstrip("/") + "/"
D = slash(E("COAST_DATA") or HERE + "work"); RES = slash(E("COAST_RESULTS") or HERE + "out"); SCORERS = slash(E("COAST_SCORERS") or HERE + "scorers")
for _p in (D + "data", D + "tmp", D + "scorers", RES): os.makedirs(_p, exist_ok=True)
DEVICE = E("COAST_DEVICE", "cuda")                        # cuda, or cpu for a small test
GPU_GB = float(E("COAST_GPU_GB", "20"))                   # whole GPU, all programs: stop above this
TORCH_GB = float(E("COAST_TORCH_GB", "8")); CUGEO_GB = float(E("COAST_CUGEO_GB", "8"))   # limits for each program
BURST = float(E("COAST_BURST", "105")); REST = float(E("COAST_REST", "0"))               # seconds of GPU work, then of rest; REST=0: no pauses
MAX_C = float(E("COAST_MAX_C", "85")); MAX_PX = float(E("COAST_MAX_PIXEL_M", "0.31"))
CKPT = E("CLAY_CKPT") or D + "clay/clay-v1.5.ckpt"; SMI = E("NVIDIA_SMI", "nvidia-smi")
URL = "/vsicurl/https://noaa-eri-pds.s3.amazonaws.com/"
GDAL = dict(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR", CPL_VSIL_CURL_ALLOWED_EXTENSIONS=".tif", GDAL_HTTP_MAX_RETRY="6", GDAL_HTTP_RETRY_DELAY="1", GDAL_HTTP_TIMEOUT="60",
            GDAL_HTTP_MERGE_CONSECUTIVE_RANGES="YES", GDAL_HTTP_MULTIPLEX="YES", GDAL_CACHEMAX=10000, CPL_VSIL_CURL_CACHE_SIZE=400000000, GDAL_NUM_THREADS="1")
MX = lambda lat: 111320 * np.cos(np.radians(lat)); MY = 110900.0          # metres in one degree

def net_bytes():
    return sum(int(l.split(":")[1].split()[0]) for l in open("/proc/net/dev").read().split("\n")[2:] if ":" in l and not l.strip().startswith("lo"))

def level(w, h, west, south, east, north):
    """Coarsest level whose pixels are at most MAX_PX metres on the ground: (None = full, 0 = half, ...), pixel size in metres"""
    px = max((north - south) / h * MY, (east - west) / w * MX((north + south) / 2)); n = 0
    while px * 2 ** (n + 1) <= MAX_PX: n += 1
    return (n - 1 if n else None), px * 2 ** n

def read_tile(key, lon, lat, lev=0):
    """40 m squares around the points: uint8 [n,3,128,128] and the share of each square that has a picture."""
    import rasterio
    from rasterio.windows import from_bounds
    from rasterio.enums import Resampling
    out = np.zeros((len(lon), 3, 128, 128), np.uint8); ok = np.zeros(len(lon), np.float32)
    with rasterio.open(URL + key, **({} if lev is None else dict(overview_level=lev))) as d:
        for i, (x, y, a, b) in enumerate(zip(lon, lat, 20 / MX(lat), np.full(len(lat), 20 / MY))):
            w = from_bounds(x - a, y - b, x + a, y + b, d.transform); inside = w.col_off >= 0 and w.row_off >= 0 and w.col_off + w.width <= d.width and w.row_off + w.height <= d.height
            z = d.read([1, 2, 3, 4], window=w, out_shape=(4, 128, 128), resampling=Resampling.average, boundless=not inside, **({} if inside else dict(fill_value=0))); out[i] = z[:3]; ok[i] = (z[3] > 127).mean()
    return out, ok

def clay(device=None, cap_gb=TORCH_GB):
    """The Clay v1.5 encoder as a function: squares, places and outline masks -> 1,024 numbers per building"""
    import torch
    from claymodel.finetune.embedder.factory import EmbeddingEncoder
    device = device or DEVICE
    if device == "cuda": torch.cuda.set_per_process_memory_fraction(min(1, cap_gb * 2**30 / torch.cuda.get_device_properties(0).total_memory))
    m = EmbeddingEncoder(img_size=128, patch_size=8, dim=1024, depth=24, heads=16, dim_head=64, mlp_ratio=4)
    sd = torch.load(CKPT, map_location="cpu", weights_only=False, mmap=True)["state_dict"]        # runs code stored in the file: only use the checked one (setup.sh)
    r = m.load_state_dict({k[14:]: v for k, v in sd.items() if k.startswith("model.encoder.")}, strict=False); assert not r.missing_keys and not r.unexpected_keys, r
    m = m.eval().to(device); keep = {}
    m.transformer.register_forward_hook(lambda _m, _i, o: keep.__setitem__("o", o[0] if isinstance(o, tuple) else o))
    mean = torch.tensor([89.96, 99.46, 89.51], device=device)[None, :, None, None]; std = torch.tensor([41.83, 36.96, 31.45], device=device)[None, :, None, None]
    w, h = 39 * 2 * np.pi / 52, 16 * 2 * np.pi / 24; tm = torch.tensor([np.sin(w), np.cos(w), np.sin(h), np.cos(h)], dtype=torch.float32, device=device)
    waves = torch.tensor([.635, .555, .465], device=device); gsd = torch.tensor(40 / 128, device=device)
    @torch.inference_mode()
    def run(px, lon, lat, mask):
        """px uint8 [n,3,128,128], mask bool [n,256] (rows from north) -> features [n,1024]"""
        n = len(px); la, lo = np.radians(lat), np.radians(lon)
        ll = torch.tensor(np.stack([np.sin(la), np.cos(la), np.sin(lo), np.cos(lo)], 1), dtype=torch.float32, device=device)
        x = (torch.from_numpy(px).to(device).float() - mean) / std
        m(dict(pixels=x, time=tm.expand(n, 4), latlon=ll, gsd=gsd, waves=waves)); p = keep["o"][:, 1:, :]
        k = torch.from_numpy(mask.astype(np.float32)).to(device)[:, :, None]
        return ((p * k).sum(1) / k.sum(1)).float().cpu().numpy()
    return run

def masks(geoms, lon, lat):
    """Patches whose centre is inside the outline; if none, the middle 2x2."""
    import shapely
    c = (np.arange(16) + .5) * 2.5 - 20; gx, gy = np.meshgrid(c, -c); gx, gy = gx.ravel(), gy.ravel()
    out = np.zeros((len(geoms), 256), bool); shapely.prepare(geoms)
    for i, g in enumerate(geoms): out[i] = shapely.contains_xy(g, lon[i] + gx / MX(lat[i]), lat[i] + gy / MY)
    mid = np.zeros((16, 16), bool); mid[7:9, 7:9] = True
    out[~out.any(1)] = mid.ravel(); return out

class Scorer:
    """Standard scaling and logistic regression from four arrays. Score near 1 = no building there now."""
    def __init__(s, path): z = np.load(path); s.mean, s.scale, s.coef, s.intercept = (z[k] for k in ("mean", "scale", "coef", "intercept"))
    def predict_proba(s, X): p = 1 / (1 + np.exp(-((X - s.mean) / s.scale @ s.coef + s.intercept))); return np.stack([1 - p, p], 1)
def load_scorer(name): return Scorer(SCORERS + name + ".npz")
def save_scorer(pipe, name):
    """a trained sklearn pipeline as numbers, in the work folder: the scorers that came with this folder are never overwritten"""
    np.savez(D + f"scorers/{name}.npz", mean=pipe[0].mean_, scale=pipe[0].scale_, coef=pipe[1].coef_[0], intercept=pipe[1].intercept_); print("saved", D + f"scorers/{name}.npz")

class Gpu:
    """Watches the GPU once a second, writes a log, stops above the memory or temperature limit, and pauses if asked to. Does nothing on the CPU."""
    STOP = D + "GPU_STOP.txt"
    def __init__(s, name, burst=BURST):
        s.on = DEVICE == "cuda"; s.t0 = s.b0 = time.time(); s.burst = burst; s.busy = 0.0; s.maxc = s.maxm = 0; s.bursts = 1
        if not s.on: return
        if os.path.exists(s.STOP): raise SystemExit("GPU_STOP.txt exists, read it and remove it: " + open(s.STOP).read())
        u = s.smi(); assert float(u[1]) < 1000, f"GPU already in use: {u}"
        s.log = open(RES + f"gpulog_{name}.csv", "a"); threading.Thread(target=s.watch, daemon=True).start()
    def smi(s):
        if not s.on: return None
        return subprocess.run([SMI, "-i", "0", "--query-gpu=temperature.gpu,memory.used,power.draw,clocks.gr,utilization.gpu", "--format=csv,noheader,nounits"], capture_output=True, text=True, timeout=20, check=True).stdout.strip().split(", ")
    def watch(s):
        while True:
            try:
                v = s.smi(); s.maxc = max(s.maxc, float(v[0])); s.maxm = max(s.maxm, float(v[1])); s.log.write(time.strftime("%F %T,") + ",".join(v) + "\n"); s.log.flush()
                if float(v[0]) > MAX_C or float(v[1]) > GPU_GB * 1024: s.stop(f"limit passed: {v}")
            except Exception as e: s.stop(f"nvidia-smi failed: {e}")
            time.sleep(1)
    def stop(s, why):
        open(s.STOP, "w").write(time.strftime("%F %T ") + why + "\n"); print("GPU STOP:", why, flush=True); os._exit(9)
    def rest(s, force=False):
        """Call between batches."""
        if s.on and REST and (time.time() - s.b0 > s.burst or force): s.busy += time.time() - s.b0; time.sleep(REST); s.b0 = time.time(); s.bursts += 1
    def end(s):
        s.busy += time.time() - s.b0; return dict(device=DEVICE, busy_seconds=round(s.busy, 1), bursts=s.bursts, max_c=s.maxc, max_mib=s.maxm)
