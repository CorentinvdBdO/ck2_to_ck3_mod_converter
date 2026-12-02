#!/usr/bin/env python
"""How deep is a drainage channel below its surroundings, per flow accumulation?

For every land pixel in a crop (land eroded 8 px): channel = flow accumulation >=
the vanilla-pooled cutoff (scripts/measure_relief_shape.py). Depth = mean height
of a 15 px window minus the pixel's own height (levels, positive = below the
neighbourhood). Binned by accumulation. Vanilla windows vs a given heightmap.png.

  measure_channel_depth.py [--ours HEIGHTMAP.png --region thay|spine --pad 900] [--npy a.npy]
"""
import argparse, sys
from pathlib import Path
import numpy as np
from scipy.ndimage import uniform_filter, binary_erosion
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src")); sys.path.insert(0, str(Path(__file__).parent))
import measure_relief_shape as M
from thay_render import REGIONS

BINS = [(74.6, 150), (150, 400), (400, 1500), (1500, 1e12)]

def profile(h, land, cut, label):
    h = h.astype(np.float32)
    inner = binary_erosion(land, iterations=8)
    acc = M.accumulation_field(h, inner)
    depth = uniform_filter(h, 15) - h
    ch = inner & (acc >= cut)
    out = [f"{label:12s} channel share {ch.sum()/inner.sum():.4f}  non-channel depth median {np.median(depth[inner & ~ch]):.0f}"]
    for lo, hi in BINS:
        m = inner & (acc >= lo) & (acc < hi)
        if m.sum() > 50:
            out.append(f"   acc {lo:>6.0f}-{min(hi,99999):<6.0f} n {m.sum():>7d} depth median {np.median(depth[m]):6.0f} p90 {np.percentile(depth[m],90):6.0f}")
    print("\n".join(out))

van = M.load16(M.GAME / "map_data/heightmap.png")
crops = [van[y:y+1024, x:x+1024] for y, x in M.VANILLA_CROPS]
cut = float(np.percentile(np.concatenate([M.accumulation_field(c, c > M.VANILLA_WATER)[c > M.VANILLA_WATER] for c in crops]), 98))
ap = argparse.ArgumentParser(); ap.add_argument("--npy", nargs="*", default=[]); ap.add_argument("--region", default="thay")
ap.add_argument("--pad", type=int, default=900); ap.add_argument("--ours")
a = ap.parse_args()
for i, c in enumerate(crops): profile(c, c > M.VANILLA_WATER, cut, f"vanilla_{i}")
if a.ours:
    import heightmap_2x_crop as H2
    y0, x0, y1, x1 = REGIONS[a.region]; f = 2
    ys = slice(max(0, y0*f - a.pad), y1*f + a.pad); xs = slice(max(0, x0*f - a.pad), x1*f + a.pad)
    base_full, land_full, *_ = H2.canvas_inputs_2x(H2.CACHE_DIR)
    land = land_full[ys, xs]
    h = M.load16(Path(a.ours))[::-1][ys, xs]
    profile(h, land, cut, "ours")
for n in a.npy:
    import heightmap_2x_crop as H2
    y0, x0, y1, x1 = REGIONS[a.region]; f = 2
    ys = slice(max(0, y0*f - a.pad), y1*f + a.pad); xs = slice(max(0, x0*f - a.pad), x1*f + a.pad)
    land = H2.canvas_inputs_2x(H2.CACHE_DIR)[1][ys, xs]
    profile(np.load(n), land, cut, Path(n).stem)
