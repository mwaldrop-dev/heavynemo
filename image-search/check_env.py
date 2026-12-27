"""Check the pipeline environment without the GPU: imports, versions, compiled features, the scene's bands."""
import json
import sys
from importlib.metadata import version

import cugeo.proj
import cugeo.raster
import torch
from claymodel.model import Encoder  # noqa: F401
from cugeo.pipeline import cli, sentinel_l2a  # noqa: F401

assert not torch.cuda.is_available(), "run with CUDA_VISIBLE_DEVICES empty"
for p in ("cugeo-proj", "cugeo-raster", "torch", "cupy-cuda13x", "cuvs-cu13", "nvidia-nvjpeg2k-cu13", "claymodel"):
    print(p, version(p))
caps = getattr(cugeo.raster, "capabilities", None)
if callable(caps):
    c = caps()
    c = c if isinstance(c, dict) else getattr(c, "__dict__", {"value": str(c)})
    print("raster:", json.dumps({k: c[k] for k in ("cuda", "nvjpeg2k") if k in c} or c, default=str)[:400])
with cugeo.raster.open(sys.argv[1]) as product:
    for band, res in [(b, 10) for b in sentinel_l2a.TEN_BANDS] + [(b, 20) for b in sentinel_l2a.TWENTY_BANDS]:
        with product.open_band(band, resolution_metres=res) as r:
            print(band, res, r.width, r.height, r.crs, r.nodata)
