"""Decode red, green and blue once on the GPU and keep the scene as an 8-bit picture, so chips and maps need no GPU later.

Usage: scene_rgb.py SCENE.SAFE OUT.npy   (same stretch as GeoNeMo's render_matches.py; about 360 MB)
"""
import sys

import cupy as cp
import numpy as np
from cugeo.raster import open as open_raster

out = None
with open_raster(sys.argv[1] + "/MTD_MSIL2A.xml") as product, cp.cuda.Stream(non_blocking=True) as stream:
    for i, band in enumerate(("B04", "B03", "B02")):
        with product.open_band(band, resolution_metres=10) as r:
            raw = cp.empty((r.height, r.width), dtype="uint16")
            r.read(1, out=raw, backend="nvjpeg2k", overview_policy="base")
            stream.synchronize()
            host = raw.get()
        if out is None:
            out = np.lib.format.open_memmap(sys.argv[2], "w+", np.uint8, (*host.shape, 3))
        # Every 16-bit value has one 8-bit answer, so a table does the stretch.
        lut = (np.clip((np.arange(65536, dtype=np.float32) - 1000) / 2500, 0, 1) ** 0.6 * 255).astype(np.uint8)
        out[..., i] = lut[host]
out.flush()
print("scene picture", out.shape)
