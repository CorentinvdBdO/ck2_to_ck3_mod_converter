#!/usr/bin/env python
"""Pick vanilla-CK3 comparison windows (all-land 384 px squares) from vanilla
heightmap.png: highest-mean 'mountains', high+smooth 'plateau', low+smooth
'lowland'. Prints canvas px (x,y top-down) centres and the camera look-at
(x, z = height - y) for scripts/camera_probe.py --x/--y style probes.
Output also saved to docs/evidence/terrain_fidelity_121/vanilla_windows.csv."""
import csv
from pathlib import Path
import numpy as np
from PIL import Image
from scipy import ndimage as ndi
Image.MAX_IMAGE_PIXELS = None
G = Path("../claudespace/game_files/map_data") if Path("../claudespace").exists() else Path("/home/cvdbdo/git/paradox/ck3/claudespace/game_files/map_data")
h = np.asarray(Image.open(G / "heightmap.png").convert("I;16")).astype(np.float32)
H, W = h.shape
print("heightmap", W, H)
# bottom-up PNG: row 0 = south. Convert to top-down for pixel y.
h = h[::-1]
WL = 3932
land = h > WL
S = 384
step = 128
f = ndi.uniform_filter(land.astype(np.float32), S)[S//2::step, S//2::step]
mean = ndi.uniform_filter(h, S)[S//2::step, S//2::step]
sq = ndi.uniform_filter(h*h, S)[S//2::step, S//2::step]
std = np.sqrt(np.maximum(sq - mean**2, 0))
ok = f > 0.995
# restrict to the temperate/boreal belt so the control is climatically comparable
# to Faerun (heightmap px, top-down): x 5000-12000, y 1000-3600
yy, xx = np.mgrid[0:ok.shape[0], 0:ok.shape[1]]
cx_, cy_ = S//2 + xx*step, S//2 + yy*step
ok &= (cx_ > 5000) & (cx_ < 12000) & (cy_ > 1000) & (cy_ < 3600)
def best(score, label):
    s = np.where(ok, score, -np.inf)
    iy, ix = np.unravel_index(np.argmax(s), s.shape)
    cx, cy = S//2 + ix*step, S//2 + iy*step
    return label, int(cx), int(cy), float(mean[iy, ix]), float(std[iy, ix])
rows = [best(mean, "mountains"),
        best(mean - 8*std, "plateau"),
        best(-mean - 8*std, "lowland")]
out = Path("docs/evidence/terrain_fidelity_121/vanilla_windows.csv")
out.parent.mkdir(parents=True, exist_ok=True)
with open(out, "w", newline="") as fh:
    w = csv.writer(fh); w.writerow(["label","x","y_topdown","z_look","mean_level","std_level","canvas_h"])
    for l, x, y, m, s in rows:
        w.writerow([l, x, y, H - y, f"{m:.0f}", f"{s:.0f}", H]); print(l, x, y, "z", H-y, f"mean {m:.0f} std {s:.0f}")
