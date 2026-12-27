"""Draw every test site, 1.28 km wide and centred on its point, to check the coordinates. Usage: site_sheet.py SCENE_RGB.npy SAFE OUT.png"""
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

from tiles import PIXEL, scene_grid, to_lonlat

rgb = np.load(sys.argv[1], mmap_mode="r")
epsg, ulx, uly = scene_grid(sys.argv[2] + "/MTD_MSIL2A.xml")
sites = [(k, n, *p) for k, d in json.loads((Path(__file__).parent / "sites.json").read_text()).items() for n, p in d.items()]
S, C = 150, 9
sheet = Image.new("RGB", (C * (S + 4), -(-len(sites) // C) * (S + 16)), "white")
d = ImageDraw.Draw(sheet)
for i, (kind, name, lat, lon) in enumerate(sites):
    x, y = to_lonlat(epsg).transform(lon, lat, direction="INVERSE")
    c, r = int((x - ulx) / PIXEL), int((uly - y) / PIXEL)
    px, py = i % C * (S + 4), i // C * (S + 16)
    part = np.asarray(rgb[max(r - 64, 0):r + 64, max(c - 64, 0):c + 64])
    if part.size:
        sheet.paste(Image.fromarray(part).resize((S, S)), (px, py + 14))
    d.text((px, py + 1), f"{kind[:9]}: {name}", fill="black")
sheet.save(sys.argv[3])
