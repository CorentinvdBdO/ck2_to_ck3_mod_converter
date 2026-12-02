#!/usr/bin/env python
"""Hard-edge rate of a detail_index/detail_intensity pair (lane terrain-fidelity-2).

The engine samples detail_index NEAREST and detail_intensity bilinear, so where slot k's
ordinal differs between two neighbouring texels while slot k carries real weight on both
sides, the surface shows a one-texel colour jump (a pixel-square staircase).  A jump is
invisible only if the changing slot's weight is ~0 on at least one side.
Metric: per land texel, the sum over slots k of min(w_k(p), w_k(q)) over the texel pair (p,q)
whose slot-k ordinals differ, taking the worst of the right/down neighbour ("jump mass",
0..1 = fraction of the surface colour that flips).  Reports mean and the fraction of texels
with jump mass > 0.2, over the given crops.
Usage: measure_paint_hard_edges.py DIR_WITH_gfx [--crop X Y HALF]... [--label L]
"""
import sys
from pathlib import Path
import numpy as np
from PIL import Image
Image.MAX_IMAGE_PIXELS = None

def jump(ix, it):
    w = it.astype(np.float32) / 255.0
    land = w.sum(-1) > 0.5
    m = np.zeros(ix.shape[:2], np.float32)
    for ax in (0, 1):
        a = np.moveaxis(ix, ax, 0); b = a[1:]; a = a[:-1]
        wa = np.moveaxis(w, ax, 0)[:-1]; wb = np.moveaxis(w, ax, 0)[1:]
        j = ((a != b) * np.minimum(wa, wb)).sum(-1)
        mm = np.zeros_like(m); mm_ax = np.moveaxis(mm, ax, 0); mm_ax[:-1] = j
        m = np.maximum(m, mm)
    return m[land], land.mean()

def main():
    root = Path(sys.argv[1]); a = sys.argv[2:]
    crops = []
    i = 0
    while i < len(a):
        if a[i] == "--crop": crops.append(tuple(int(v) for v in a[i+1:i+4])); i += 4
        else: i += 1
    ix = np.asarray(Image.open(root / "gfx/map/terrain/detail_index.tga"))
    it = np.asarray(Image.open(root / "gfx/map/terrain/detail_intensity.tga"))
    print("size", ix.shape)
    for (x, y, h) in crops or [(ix.shape[1]//2, ix.shape[0]//2, 512)]:
        j, lf = jump(ix[y-h:y+h, x-h:x+h], it[y-h:y+h, x-h:x+h])
        print(f"crop {x},{y},{h}: land {lf:.2f} jump mean {j.mean():.4f} frac>0.2 {(j>0.2).mean():.4f} frac>0.4 {(j>0.4).mean():.4f}")
main()
