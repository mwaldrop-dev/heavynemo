"""Shared parts: photo windows over HTTP, the Clay model, GPU limits."""
import os, time, json, subprocess, threading, warnings, numpy as np
warnings.filterwarnings("ignore")
# Settings, all from the environment, so that the same code runs on another machine
E = os.environ.get
D = E("COAST_DATA", "/opt/coast-damage/"); RES = E("COAST_RESULTS", "/mnt/c/HeavyNemo Project/coast-damage/results/")
GPU_GB = float(E("COAST_GPU_GB", "8.8"))                  # whole GPU, all programs: stop above this
TORCH_GB = float(E("COAST_TORCH_GB", "5")); CUGEO_GB = float(E("COAST_CUGEO_GB", "8"))
BURST = float(E("COAST_BURST", "105")); REST = float(E("COAST_REST", "60"))   # seconds of GPU work, then of rest; REST=0 turns pauses off
MAX_C = float(E("COAST_MAX_C", "85")); MAX_PX = float(E("COAST_MAX_PIXEL_M", "0.31"))
CKPT = E("CLAY_CKPT", "/opt/geonemo-search/cache/huggingface/hub/models--made-with-clay--Clay/snapshots/*/v1.5/clay-v1.5.ckpt")
PS = "/mnt/c/Windows/System32/WindowsPowerShell/v1.0/powershell.exe"          # only on Windows with WSL
SMI = E("NVIDIA_SMI", "/usr/lib/wsl/lib/nvidia-smi" if os.path.exists("/usr/lib/wsl/lib/nvidia-smi") else "nvidia-smi")
URL = "/vsicurl/https://noaa-eri-pds.s3.amazonaws.com/"
GDAL = dict(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR", CPL_VSIL_CURL_ALLOWED_EXTENSIONS=".tif", GDAL_HTTP_MAX_RETRY="6", GDAL_HTTP_RETRY_DELAY="1", GDAL_HTTP_TIMEOUT="60",
            GDAL_HTTP_MERGE_CONSECUTIVE_RANGES="YES", GDAL_HTTP_MULTIPLEX="YES", GDAL_CACHEMAX=10000, CPL_VSIL_CURL_CACHE_SIZE=400000000, GDAL_NUM_THREADS="1")
MX = lambda lat: 111320 * np.cos(np.radians(lat)); MY = 110900.0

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
    from rasterio.windows import Window, from_bounds
    from rasterio.enums import Resampling
    out = np.zeros((len(lon), 3, 128, 128), np.uint8); ok = np.zeros(len(lon), np.float32)
    with rasterio.open(URL + key, **({} if lev is None else dict(overview_level=lev))) as d:
        hx, hy = 20 / MX(lat), 20 / MY
        W = [from_bounds(x - a, y - hy, x + a, y + hy, d.transform) for x, y, a in zip(lon, lat, hx)]
        need = {}                                         # fetch each 512 px block once, neighbours in one request
        for w in W:
            for r in range(max(0, int(w.row_off) // 512), min(d.height - 1, int(w.row_off + w.height)) // 512 + 1):
                need.setdefault(r, set()).update(range(max(0, int(w.col_off) // 512), min(d.width - 1, int(w.col_off + w.width)) // 512 + 1))
        for r, cs in need.items():
            cs = sorted(cs); s = p = cs[0]
            for c in cs[1:] + [None]:
                if c is None or c > p + 1:
                    win = Window(s * 512, r * 512, min(d.width, (p + 1) * 512) - s * 512, min(d.height, (r + 1) * 512) - r * 512)
                    d.read(1, window=win); s = c
                p = c
        for i, w in enumerate(W):
            inside = w.col_off >= 0 and w.row_off >= 0 and w.col_off + w.width <= d.width and w.row_off + w.height <= d.height
            a = d.read([1, 2, 3, 4], window=w, out_shape=(4, 128, 128), resampling=Resampling.average, boundless=not inside, **({} if inside else dict(fill_value=0)))
            out[i] = a[:3]; ok[i] = (a[3] > 127).mean()
    return out, ok

def clay(device="cuda", cap_gb=TORCH_GB):
    import torch, glob
    from claymodel.finetune.embedder.factory import EmbeddingEncoder
    if device == "cuda": torch.cuda.set_per_process_memory_fraction(cap_gb * 2**30 / torch.cuda.get_device_properties(0).total_memory)
    m = EmbeddingEncoder(img_size=128, patch_size=8, dim=1024, depth=24, heads=16, dim_head=64, mlp_ratio=4)
    f = glob.glob(CKPT)[0]
    sd = torch.load(f, map_location="cpu", weights_only=False, mmap=True)["state_dict"]
    r = m.load_state_dict({k[14:]: v for k, v in sd.items() if k.startswith("model.encoder.")}, strict=False); print("weights: missing", r.missing_keys, "unexpected", r.unexpected_keys)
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

class Gpu:
    """At most `burst` seconds of GPU work, then 60 s rest and a look at Windows' logs. Logs every second; stops above 85 C."""
    STOP = D + "GPU_STOP.txt"
    def __init__(s, name, burst=BURST):
        if os.path.exists(s.STOP): raise SystemExit("GPU_STOP.txt exists: " + open(s.STOP).read())
        u = s.smi(); assert float(u[1]) < 600, f"GPU already in use: {u}"
        s.t0 = s.b0 = time.time(); s.burst = burst; s.busy = 0.0; s.maxc = s.maxm = 0; s.bursts = 1
        s.log = open(RES + f"gpulog_{name}.csv", "a"); threading.Thread(target=s.watch, daemon=True).start()
    def smi(s):
        return subprocess.run([SMI, "--query-gpu=temperature.gpu,memory.used,power.draw,clocks.gr,utilization.gpu", "--format=csv,noheader,nounits"], capture_output=True, text=True, timeout=20, check=True).stdout.strip().split(", ")
    def watch(s):
        while True:
            try:
                v = s.smi(); s.maxc = max(s.maxc, float(v[0])); s.maxm = max(s.maxm, float(v[1])); s.log.write(time.strftime("%F %T,") + ",".join(v) + "\n"); s.log.flush(); os.fsync(s.log.fileno())
                if float(v[0]) > MAX_C or float(v[1]) > GPU_GB * 1024: s.stop(f"limit passed: {v}")
            except Exception as e: s.stop(f"nvidia-smi failed: {e}")
            time.sleep(1)
    def stop(s, why):
        open(s.STOP, "w").write(time.strftime("%F %T ") + why + "\n"); print("GPU STOP:", why, flush=True); os._exit(9)
    @staticmethod
    def windows(since):
        """'n=0' if Windows logged no driver error since then. Windows files old crash reports again now and then: a report is left out only
        if every crash file it names is dated more than 10 minutes before `since`. One without a readable date counts."""
        ps = f"$t=(Get-Date).AddSeconds(-{int(time.time() - since) + 60}); $o=$t.AddMinutes(-10); $a=@(Get-WinEvent -FilterHashtable @{{LogName='System';StartTime=$t}} -ErrorAction SilentlyContinue | ? {{$_.ProviderName -match 'nvlddmkm|^Display$'}}); $all=@(Get-WinEvent -FilterHashtable @{{LogName='Application';ProviderName='Windows Error Reporting';StartTime=$t}} -ErrorAction SilentlyContinue | ? {{$_.Message -match 'LiveKernelEvent'}}); $b=@($all | ? {{ $m=@([regex]::Matches($_.Message,'-(\\d{{8}}-\\d{{4}})(-\\d+)?\\.dmp')); $m.Count -eq 0 -or @($m | ? {{ [datetime]::ParseExact($_.Groups[1].Value,'yyyyMMdd-HHmm',$null) -ge $o }}).Count -gt 0 }}); 'n='+($a.Count+$b.Count)+' old='+($all.Count-$b.Count)"
        return subprocess.run([PS, "-NoProfile", "-Command", ps], capture_output=True, text=True, timeout=60).stdout if os.path.exists(PS) else "n=0 "
    def events(s):
        r = s.windows(s.t0)
        x = subprocess.run("dmesg | grep -ciE 'xid|gpu.*(hang|lost)'", shell=True, capture_output=True, text=True).stdout.strip()
        if not r.startswith("n=0 ") or x != "0": s.stop(f"driver event or no answer from the log: {r.strip()} dmesg {x}")
    def rest(s, force=False):
        """Call between batches."""
        if REST and (time.time() - s.b0 > s.burst or force):
            s.busy += time.time() - s.b0; s.events(); time.sleep(REST); s.b0 = time.time(); s.bursts += 1
    def end(s):
        s.busy += time.time() - s.b0; s.events(); return dict(gpu_seconds=round(s.busy, 1), bursts=s.bursts, max_c=s.maxc, max_mib=s.maxm)
