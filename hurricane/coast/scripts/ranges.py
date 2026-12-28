"""Fetch only the photo blocks that are needed: exact byte ranges go into a sparse file in memory, and GDAL reads that file as usual."""
import os, io, tempfile, threading, numpy as np, rasterio, urllib3, tifffile, warnings
from rasterio.windows import from_bounds
from rasterio.enums import Resampling
from coast import MX, MY
HOST = os.environ.get("COAST_URL", "https://noaa-eri-pds.s3.amazonaws.com/"); GAP = 65536; count = [0, 0]; lock = threading.Lock()
pool = urllib3.PoolManager(num_pools=4, maxsize=256, retries=urllib3.Retry(6, backoff_factor=.5, status_forcelist=[500, 502, 503, 504]), timeout=urllib3.Timeout(connect=10, read=60))
def get(key, a, b):
    r = pool.request("GET", HOST + key, headers={"Range": f"bytes={a}-{b-1}"})
    if r.status != 206: raise IOError(f"{key} {r.status}")
    with lock: count[0] += len(r.data); count[1] += 1
    return r.data
class Head(io.RawIOBase):
    """Read-only view of the start of a remote file, grown when the parser asks for more"""
    def __init__(s, key, size): s.key, s.size, s.p, s.b = key, size, 0, get(key, 0, min(size, 131072))
    def seekable(s): return True
    def readable(s): return True
    def tell(s): return s.p
    def seek(s, o, w=0): s.p = o if w == 0 else s.p + o if w == 1 else s.size + o; return s.p
    def read(s, n=-1):
        n = s.size - s.p if n < 0 else n; e = min(s.size, s.p + n)
        if e > 8_000_000: raise IOError("photo index is not at the start of the file")
        while e > len(s.b): s.b += get(s.key, len(s.b), min(s.size, max(e, 2 * len(s.b))))
        r = s.b[s.p:e]; s.p = e; return r
    def readinto(s, m): r = s.read(len(m)); m[:len(r)] = r; return len(r)
def index(key, size, lev):
    """header bytes, and offset and length of every block at a read level (None = full)"""
    h = Head(key, size)
    with tifffile.TiffFile(h) as t: q = t.pages[0 if lev is None else lev + 1]; return h.b, np.array(q.dataoffsets, np.int64), np.array(q.databytecounts, np.int64), q.imagewidth, q.imagelength
def wins(lon, lat, tr): return [from_bounds(x - 20 / MX(y), y - 20 / MY, x + 20 / MX(y), y + 20 / MY, tr) for x, y in zip(lon, lat)]
def blocks(W, w, h):
    nx = (w + 511) // 512; c = set()
    for v in W:
        # 3 pixels wider on each side: resampling and rounding can touch the next block, which would otherwise be missing
        for y in range(max(0, int(v.row_off - 3)) // 512, min(h - 1, int(v.row_off + v.height + 3)) // 512 + 1):
            c.update(y * nx + x for x in range(max(0, int(v.col_off - 3)) // 512, min(w - 1, int(v.col_off + v.width + 3)) // 512 + 1))
    return np.array(sorted(c), np.int64)
def read_exact(key, size, bounds, lon, lat, lev):
    head, off, cnt, w, h = index(key, size, lev); W = wins(lon, lat, rasterio.transform.from_bounds(*bounds, w, h)); c = blocks(W, w, h)
    o = c[np.argsort(off[c])]; o = o[cnt[o] > 0]; runs = []
    for a, n in zip(off[o].tolist(), cnt[o].tolist()):
        if runs and a - runs[-1][1] < GAP: runs[-1][1] = max(runs[-1][1], a + n)
        else: runs.append([a, a + n])
    out = np.zeros((len(lon), 3, 128, 128), np.uint8); ok = np.zeros(len(lon), np.float32)
    with tempfile.NamedTemporaryFile(dir="/dev/shm", suffix=".tif") as f:
        f.truncate(size); f.write(head)
        for a, b in runs: f.seek(max(0, a - 8)); f.write(get(key, max(0, a - 8), min(size, b + 8)))
        f.flush()
        with rasterio.Env(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR", GDAL_NUM_THREADS=1), rasterio.open(f.name, **({} if lev is None else dict(overview_level=lev))) as d:
            for i, v in enumerate(wins(lon, lat, d.transform)):
                ins = v.col_off >= 0 and v.row_off >= 0 and v.col_off + v.width <= d.width and v.row_off + v.height <= d.height
                a = d.read([1, 2, 3, 4], window=v, out_shape=(4, 128, 128), resampling=Resampling.average, boundless=not ins, **({} if ins else dict(fill_value=0))); out[i] = a[:3]; ok[i] = (a[3] > 127).mean()
    return out, ok
def read_part(key, size, bounds, lon, lat, lev):
    """Like read_exact, but a square may hang over the tile's edge: only the cells of its 128 x 128 grid that lie wholly in the tile are filled.
    Returns uint8 [n,3,128,128] and bool [n,128,128], true where there is a picture."""
    head, off, cnt, w, h = index(key, size, lev); c = blocks(wins(lon, lat, rasterio.transform.from_bounds(*bounds, w, h)), w, h); o = c[np.argsort(off[c])]; o = o[cnt[o] > 0]; runs = []
    for a, n in zip(off[o].tolist(), cnt[o].tolist()):
        if runs and a - runs[-1][1] < GAP: runs[-1][1] = max(runs[-1][1], a + n)
        else: runs.append([a, a + n])
    out = np.zeros((len(lon), 3, 128, 128), np.uint8); al = np.zeros((len(lon), 128, 128), bool)
    def cells(o_, s, n):
        """first and last whole cell inside [0, n]"""
        q = s / 128; return max(0, int(np.ceil(-o_ / q - 1e-9))), min(128, int(np.floor((n - o_) / q + 1e-9)))
    with tempfile.NamedTemporaryFile(dir="/dev/shm", suffix=".tif") as f:
        f.truncate(size); f.write(head)
        for a, b in runs: f.seek(max(0, a - 8)); f.write(get(key, max(0, a - 8), min(size, b + 8)))
        f.flush()
        with rasterio.Env(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR", GDAL_NUM_THREADS=1), rasterio.open(f.name, **({} if lev is None else dict(overview_level=lev))) as d:
            for i, v in enumerate(wins(lon, lat, d.transform)):
                (x0, x1), (y0, y1) = cells(v.col_off, v.width, d.width), cells(v.row_off, v.height, d.height)
                if x1 <= x0 or y1 <= y0: continue
                if (x0, x1, y0, y1) != (0, 128, 0, 128):
                    qx, qy = v.width / 128, v.height / 128; a, b = max(0.0, v.col_off + x0 * qx), max(0.0, v.row_off + y0 * qy)
                    v = rasterio.windows.Window(a, b, min(d.width - a, (x1 - x0) * qx), min(d.height - b, (y1 - y0) * qy))
                z = d.read([1, 2, 3, 4], window=v, out_shape=(4, y1 - y0, x1 - x0), resampling=Resampling.average); out[i, :, y0:y1, x0:x1] = z[:3]; al[i, y0:y1, x0:x1] = z[3] > 127
    return out, al
