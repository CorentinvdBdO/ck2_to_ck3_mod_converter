#!/usr/bin/env python
"""Crop the paint pair + colormap of a generated mod around a canvas point, to PNG.
Usage: tf2_crop_rasters.py MOD OUT_DIR X Y [HALF=300]  (X,Y top-down canvas px)"""
import sys
from pathlib import Path
import numpy as np
from PIL import Image
Image.MAX_IMAGE_PIXELS = None
mod, out, x, y = Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4])
h = int(sys.argv[5]) if len(sys.argv) > 5 else 300
out.mkdir(parents=True, exist_ok=True)
for name in ("detail_index", "detail_intensity"):
    im = Image.open(mod / f"gfx/map/terrain/{name}.tga")
    a = np.asarray(im)
    print(name, im.size, im.mode, "origin?", getattr(im, 'orientation', None))
    c = a[y-h:y+h, x-h:x+h]
    Image.fromarray(c).save(out / f"{name}.png")
    if name == "detail_index":
        print(" distinct primary ids in crop", np.unique(c[..., 0]).size)
