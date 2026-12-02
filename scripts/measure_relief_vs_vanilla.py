#!/usr/bin/env python
"""Relief fidelity of finished mods against vanilla, on Thay and Spine.

For each mod (its packed heightmap), per region (scripts/thay_render.py REGIONS
x2 with 900 px padding): land mask read off the finished map (> water level),
inner = land eroded 8 px, ridged = the pass's ridged classes. Reports drainage
share (fixed vanilla-pooled accumulation cutoff) overall and on the ridged
classes, valley V/U ratio, gradient kurtosis, and channel depth (15 px window
mean minus pixel) for channel px. Vanilla = the three mountain windows of
scripts/measure_relief_shape.py.

  uv run python scripts/measure_relief_vs_vanilla.py LABEL=MOD_DIR [LABEL=MOD_DIR ...] --csv out.csv
"""
import argparse, csv, sys
from pathlib import Path
import numpy as np
from scipy.ndimage import binary_erosion, uniform_filter
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src")); sys.path.insert(0, str(Path(__file__).parent))
import measure_relief_shape as M, relief_pits_common as P
from thay_render import REGIONS
from ck2ck3.map.packed_heightmap import decode_packed
RIDGED = ("mountains", "desert_mountains", "hills", "terraced_hills")
WATER = 4883

def stats(h, inner, ridged, cut, km):
    """drainage share on `inner` (all land) and on `ridged`; V/U, kurtosis and channel
    depth on the ridged-class pixels only (vanilla's windows are mountains: comparing a
    plateau-and-plain crop with them mixes classes). ridged=None -> `inner` is the set."""
    h = h.astype(np.float32)
    acc = M.accumulation_field(h, inner)
    ch = inner & (acc >= cut)
    share = ch.sum() / max(1, inner.sum())
    sel = inner if ridged is None else binary_erosion(ridged, iterations=4)
    rs = (ch & sel).sum() / max(1, sel.sum())
    oth = None if ridged is None else (ch & inner & ~ridged).sum() / max(1, (inner & ~ridged).sum())
    chs = ch & sel
    vu = M.valley_v_or_u(h, chs, sel)["median_width_ratio"]
    k = P.gradient_shape(h, sel, km)["grad_kurtosis"]
    d = (uniform_filter(h, 15) - h)
    return share, rs, vu, k, (float(np.median(d[chs])) if chs.any() else float("nan")), (oth if oth is not None else float("nan"))

ap = argparse.ArgumentParser(); ap.add_argument("mods", nargs="+"); ap.add_argument("--csv")
a = ap.parse_args()
van = M.load16(M.GAME / "map_data/heightmap.png")
vc = [van[y:y+1024, x:x+1024] for y, x in M.VANILLA_CROPS]
cut = float(np.percentile(np.concatenate([M.accumulation_field(c, c > M.VANILLA_WATER)[c > M.VANILLA_WATER] for c in vc]), 98))
rows = []
vs = [stats(c, binary_erosion(c > M.VANILLA_WATER, iterations=8), None, cut, 0.74195) for c in vc]
import warnings; warnings.simplefilter('ignore')
vm = np.nanmean(np.array(vs, dtype=float), 0)
rows.append(("vanilla", "3 mountain windows", *[round(float(x), 4) for x in vm]))
for spec in a.mods:
    label, mod = spec.split("=", 1)
    # the sidecar holds the pass's own full-resolution array (the shipped packed pair is
    # area-resampled by [map.heightmap] pack_scale and lossy per tile)
    side = Path(str(mod).rstrip("/") + ".sidecar") / "map_data" / "heightmap.png"
    if side.exists():
        h = M.load16(side).astype(np.uint16)
        print(label, "full-resolution sidecar", h.shape)
    else:
        h, _ = decode_packed(Path(mod) / "map_data"); h = np.asarray(h)
    for region in ("thay", "spine"):
        y0, x0, y1, x1 = REGIONS[region]; f = 2; pad = 900
        ys = slice(max(0, y0*f - pad), y1*f + pad); xs = slice(max(0, x0*f - pad), x1*f + pad)
        crop = h[ys, xs]; land = crop > WATER; inner = binary_erosion(land, iterations=8)
        cys, cxs = slice(ys.start // 2, -(-ys.stop // 2)), slice(xs.start // 2, -(-xs.stop // 2))
        tcode, tkeys = P.terrain_codes_from_mod(Path(mod), cys, cxs, resolution_factor=2)
        tcode = tcode[: crop.shape[0], : crop.shape[1]]
        ridged = np.isin(tcode, [i for i, k in enumerate(tkeys) if k in RIDGED]) & inner
        rows.append((label, region, *[round(float(x), 4) for x in stats(crop, inner, ridged, cut, 1.4839/2)]))
        print(rows[-1])
print(rows[0])
if a.csv:
    with open(a.csv, "w", newline="") as fh:
        w = csv.writer(fh); w.writerow(["map", "region", "drainage_share", "drainage_share_ridged_classes", "valley_vu_ratio", "grad_kurtosis", "channel_depth_median_levels", "drainage_share_other_classes"]); w.writerows(rows)
