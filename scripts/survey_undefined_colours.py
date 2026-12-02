#!/usr/bin/env python
"""Pixels of CK2 provinces.bmp whose colour is not a definition.csv row, by colour.
Answers: does any shared 'wasteland colour' exist in the bitmap (no: see
docs/step_wasteland.md)."""
from collections import Counter
from pathlib import Path
import numpy as np
from PIL import Image
from ck2ck3.map import ck2read
Image.MAX_IMAGE_PIXELS = None
src = Path("Faerun/Faerun/map")
provs = ck2read.read_definitions(src / "definition.csv")
known = {(p.rgb[0] << 16) | (p.rgb[1] << 8) | p.rgb[2] for p in provs}
rgb = np.asarray(Image.open(src / "provinces.bmp").convert("RGB")).astype(np.uint32)
key = (rgb[..., 0] << 16) | (rgb[..., 1] << 8) | rgb[..., 2]
u, c = np.unique(key, return_counts=True)
unk = [(int(k), int(n)) for k, n in zip(u, c) if int(k) not in known]
unk.sort(key=lambda t: -t[1])
print("undefined colours:", len(unk), "pixels:", sum(n for _, n in unk))
for k, n in unk[:10]:
    print("  #%06x" % k, n)
# the most common DEFINED colours by pixel count
cnt = Counter(dict(zip(map(int, u), map(int, c))))
names = {(p.rgb[0] << 16) | (p.rgb[1] << 8) | p.rgb[2]: p.name for p in provs}
for k, n in cnt.most_common(5):
    print("  largest defined: #%06x %s %d" % (k, names.get(k, "?"), n))
