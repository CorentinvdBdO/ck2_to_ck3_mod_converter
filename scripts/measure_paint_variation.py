#!/usr/bin/env python
"""Spatial variation of the terrain paint (detail_index/detail_intensity pair).

Why: playtest 2026-12-02 saw repeating patterns at close zoom. A class
interior of ours is one constant RGBA quadruple, so every material tiles
uniformly; this measures how much vanilla varies instead, on random all-land
windows (no heightmap needed for vanilla: land = intensity pair present and the
vanilla heightmap > water).

Per window of side S (S in 16, 48, 160 paint px), over `--samples` random
all-land windows:
  distinct_ord   distinct ordinals with non-zero weight anywhere in the window
  distinct_quad  distinct (index, intensity) RGBA-pair rows in the window
  dom_std        std of the window-dominant ordinal's per-pixel weight (0..1)
  dom_range      max-min of that weight
  cv_primary     share of windows whose argmax-material is not constant

    uv run python scripts/measure_paint_variation.py <gfx/map/terrain dir> <heightmap.png> \
        --water 3932 --label vanilla --csv out.csv
For a generated mod pass its gfx/map/terrain dir and map_data/heightmap.png
(or --land-from-provinces not needed: ours uses the same water level 4883).
"""
import argparse, csv
from pathlib import Path
import numpy as np
from PIL import Image
Image.MAX_IMAGE_PIXELS = None
ap = argparse.ArgumentParser()
ap.add_argument("terrain_dir"); ap.add_argument("heightmap")
ap.add_argument("--water", type=int, required=True)
ap.add_argument("--label", required=True)
ap.add_argument("--samples", type=int, default=3000)
ap.add_argument("--csv")
ap.add_argument("--seed", type=int, default=7)
a = ap.parse_args()
d = Path(a.terrain_dir)
def tga(n):
    return np.asarray(Image.open(d / n).convert("RGBA"))
idx = tga("detail_index.tga"); itn = tga("detail_intensity.tga").astype(np.float32) / 255.0
if Path(a.heightmap).is_dir():  # a map_data dir with only the packed pair
    import sys; sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
    from ck2ck3.map.packed_heightmap import decode_packed
    hm = np.asarray(decode_packed(Path(a.heightmap))[0])
else:
    hm = np.asarray(Image.open(a.heightmap).convert("I;16"))
step = hm.shape[0] // idx.shape[0]
land = (hm[::step, ::step][: idx.shape[0], : idx.shape[1]] > a.water)
H, W = land.shape
print(a.label, "paint", W, H, "land share %.3f" % land.mean())
# integral image of land for fast all-land test
ii = np.pad(land.astype(np.int64).cumsum(0).cumsum(1), ((1, 0), (1, 0)))
rng = np.random.default_rng(a.seed)
rows = []
for S in (16, 48, 160):
    got = []
    tries = 0
    while len(got) < a.samples and tries < a.samples * 400:
        tries += 1
        y = int(rng.integers(0, H - S)); x = int(rng.integers(0, W - S))
        if ii[y+S, x+S] - ii[y, x+S] - ii[y+S, x] + ii[y, x] != S * S:
            continue
        wi = idx[y:y+S, x:x+S].astype(np.int32).reshape(-1, 4)
        wt = itn[y:y+S, x:x+S].reshape(-1, 4)
        # per-ordinal weight vector (256)
        cov = np.zeros((S * S, 256), dtype=np.float32) if S <= 48 else None
        if S <= 48:
            for c in range(4):
                np.add.at(cov, (np.arange(S*S), wi[:, c]), wt[:, c])
            tot = cov.sum(0)
            ords = np.flatnonzero(tot > 0)
            dom = int(np.argmax(tot))
            dw = cov[:, dom]
            arg = cov.argmax(1)
            primary_const = bool((arg == arg[0]).all())
            n_ord = len(ords)
        else:
            # coarse: subsample every 4th pixel
            sub = slice(None, None, 4)
            wi4 = idx[y:y+S:4, x:x+S:4].astype(np.int32).reshape(-1, 4)
            wt4 = itn[y:y+S:4, x:x+S:4].reshape(-1, 4)
            n = wi4.shape[0]
            cov = np.zeros((n, 256), dtype=np.float32)
            for c in range(4):
                np.add.at(cov, (np.arange(n), wi4[:, c]), wt4[:, c])
            tot = cov.sum(0); ords = np.flatnonzero(tot > 0); dom = int(np.argmax(tot))
            dw = cov[:, dom]; arg = cov.argmax(1)
            primary_const = bool((arg == arg[0]).all()); n_ord = len(ords)
        quad = len(np.unique(np.concatenate([wi, (wt * 255).astype(np.int32)], 1), axis=0))
        got.append((n_ord, quad, float(dw.std()), float(dw.max() - dw.min()), 0.0 if primary_const else 1.0))
    g = np.array(got)
    rows.append([a.label, S, len(got), *[float(np.median(g[:, i])) for i in range(4)], float(g[:, 4].mean()),
                 float(np.mean(g[:, 0])), float(np.mean(g[:, 2]))])
    print(f"  S={S:3d} n={len(got)} med distinct_ord {rows[-1][3]:.0f} distinct_quad {rows[-1][4]:.0f} "
          f"dom_std {rows[-1][5]:.3f} dom_range {rows[-1][6]:.3f} primary-varies {rows[-1][7]:.3f}")
if a.csv:
    new = not Path(a.csv).exists()
    with open(a.csv, "a", newline="") as f:
        w = csv.writer(f)
        if new: w.writerow(["label","window_px","n","med_distinct_ord","med_distinct_quad","med_dom_std","med_dom_range","share_primary_varies","mean_distinct_ord","mean_dom_std"])
        w.writerows(rows)
