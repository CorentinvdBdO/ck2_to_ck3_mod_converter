#!/usr/bin/env python
"""Connected components per province colour in a provinces.png.

Usage: measure_province_fragments.py <provinces.png> [--definition definition.csv]
Reports provinces with >1 4-connected component, the pixel share of the minor
fragments, and the size distribution (px) of whole provinces. CK3 draws each
province as one contiguous area; a province in several pieces is a defect.
"""
import argparse, sys
import numpy as np
from PIL import Image
from scipy import ndimage as ndi
Image.MAX_IMAGE_PIXELS = None
ap = argparse.ArgumentParser()
ap.add_argument("png")
ap.add_argument("--csv-out")
a = ap.parse_args()
rgb = np.asarray(Image.open(a.png).convert("RGB")).astype(np.uint32)
key = (rgb[..., 0] << 16) | (rgb[..., 1] << 8) | rgb[..., 2]
del rgb
u, inv = np.unique(key, return_inverse=True)
inv = inv.reshape(key.shape)
objs = ndi.find_objects(inv + 1)
multi = []; minor_px = 0; sizes = []
for i, sl in enumerate(objs):
    if sl is None: continue
    m = inv[sl] == i
    n = int(m.sum()); sizes.append(n)
    lab, k = ndi.label(m)
    if k > 1:
        cs = np.bincount(lab.ravel())[1:]
        multi.append((int(u[i]), k, n, int(n - cs.max())))
        minor_px += int(n - cs.max())
sizes = np.array(sizes)
print(f"provinces {len(sizes)}  multi-component {len(multi)}  minor-fragment px {minor_px}")
print(f"size px: median {np.median(sizes):.0f} p95 {np.percentile(sizes,95):.0f} max {sizes.max()}")
multi.sort(key=lambda t: -t[3])
for c, k, n, mp in multi[:8]:
    print(f"  #{c:06x} comps {k} px {n} minor {mp}")
if a.csv_out:
    import csv
    with open(a.csv_out, "w", newline="") as f:
        w = csv.writer(f); w.writerow(["rgb","components","px","minor_px"])
        for c,k,n,mp in multi: w.writerow([f"{c:06x}",k,n,mp])
