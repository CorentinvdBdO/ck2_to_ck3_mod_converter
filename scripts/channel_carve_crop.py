#!/usr/bin/env python
"""Prototype/tune ck2ck3.map.heightmap_channels on a saved crop (.npy from
scripts/erosion_tune_crop.py): drainage share, V/U, kurtosis and channel depth
against vanilla, per parameter set.
  channel_carve_crop.py --npy /tmp/claude-1000/tf121_npy/thay_shipped.npy --region thay"""
import argparse, sys
from pathlib import Path
import numpy as np
from scipy.ndimage import binary_erosion, uniform_filter
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src")); sys.path.insert(0, str(Path(__file__).parent))
import heightmap_2x_crop as H2, measure_relief_shape as M, relief_pits_common as P
from thay_render import REGIONS
from ck2ck3.map.heightmap_channels import carve_channels
ap = argparse.ArgumentParser(); ap.add_argument("--npy", required=True); ap.add_argument("--region", default="thay")
ap.add_argument("--pad", type=int, default=900)
a = ap.parse_args()
van = M.load16(M.GAME / "map_data/heightmap.png")
vc = [van[y:y+1024, x:x+1024] for y, x in M.VANILLA_CROPS]
cut = float(np.percentile(np.concatenate([M.accumulation_field(c, c > M.VANILLA_WATER)[c > M.VANILLA_WATER] for c in vc]), 98))
y0, x0, y1, x1 = REGIONS[a.region]; f = 2
ys = slice(max(0, y0*f - a.pad), y1*f + a.pad); xs = slice(max(0, x0*f - a.pad), x1*f + a.pad)
land = H2.canvas_inputs_2x(H2.CACHE_DIR)[1][ys, xs]
inner = binary_erosion(land, iterations=8)
src = np.load(a.npy).astype(np.float32)
def score(h, label):
    dd, ch, acc = M.drainage_density(h, inner, cutoff=cut)
    vu = M.valley_v_or_u(h, ch, inner); g = P.gradient_shape(h, inner, 0.74195)
    d = uniform_filter(h, 15) - h
    print(f"{label:34s} drainage {dd['channel_share']:.4f} ({dd['channel_share']/0.0200:.2f}x) V/U {vu['median_width_ratio']} kurt {g['grad_kurtosis']:.1f} chan depth med {np.median(d[ch]):.0f}")
score(src, "input")
grid = [dict(acc_min=25, depth_levels=d, passes=2) for d in (200, 230)] + [dict(acc_min=30, depth_levels=230, passes=2)]
for kw in grid:
    out, st = carve_channels(src, land, **kw)
    score(out, str(kw).replace("'", "")[1:-1].replace("_levels", "").replace("acc_min", "am") + f" cut {st['mean_cut_levels']}")

import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from thay_render import hillshade, world_height
best, st = carve_channels(src, land, acc_min=25, depth_levels=230, passes=2)
np.save(Path("/tmp/claude-1000/tf121_npy") / (Path(a.npy).stem + "_carved.npy"), best)
fig, ax = plt.subplots(1, 2, figsize=(16, 8))
for axx, arr, t in ((ax[0], src, "before"), (ax[1], best, "channels carved")):
    z = world_height(arr)[700:1500, 700:1700]
    axx.imshow(hillshade(z), cmap="gray", vmin=0, vmax=1); axx.set_title(t); axx.axis("off")
fig.tight_layout(); fig.savefig(ROOT / "docs/evidence/terrain_fidelity_121/erosion/channels_thay_before_after.png", dpi=110)
