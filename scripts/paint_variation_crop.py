#!/usr/bin/env python
"""Fast crop harness for the paint variation (no full `map` run).

Builds the soft blend on a real CK2 terrain.bmp crop (source px box, resized
NEAREST x1.9543 to canvas px) with and without ck2ck3.map.paint_variation, then
reports the window statistics of scripts/measure_paint_variation.py and the RLE
size per Mpx, and saves dominant-material renders.

  uv run python scripts/paint_variation_crop.py [--x 900 --y 700 --side 480] [--out DIR]
"""
import argparse, io, sys
from pathlib import Path
import numpy as np
from PIL import Image
REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "src"))
from ck2ck3.map import ck2read, terrain, terrain_paint, paint_edges, paint_variation
Image.MAX_IMAGE_PIXELS = None
ap = argparse.ArgumentParser()
ap.add_argument("--x", type=int, default=900); ap.add_argument("--y", type=int, default=1500)
ap.add_argument("--side", type=int, default=480)
ap.add_argument("--out", default="docs/evidence/terrain_fidelity_121/paint")
a = ap.parse_args()
src = REPO / "Faerun/Faerun/map"
GAME = Path("/home/cvdbdo/git/paradox/ck3/claudespace/game_files")
tidx = np.asarray(Image.open(src / "terrain.bmp"))
tex = ck2read.read_terrain_texture_map(src / "terrain.txt")
trees = np.asarray(Image.open(src / "trees.bmp")) if (src / "trees.bmp").exists() else None
tree_idx = tuple(ck2read.parse_file(src / "default.map").ints("tree"))
codes, names = terrain.ck2_category_codes(tidx, tex, trees=trees, tree_indices=tree_idx)
c = codes[a.y:a.y + a.side, a.x:a.x + a.side]
S = int(a.side * 1.9543)
c = np.asarray(Image.fromarray(c.astype(np.uint16) if c.max() > 255 else c.astype(np.uint8)).resize((S, S), Image.NEAREST))
# land = every CK2 class that is not the sea/lake category (crop has no province map)
land = np.ones(c.shape, dtype=bool)
for i, nm in enumerate(names):
    if nm in ("ocean", "sea", "lake", "coastal_sea") or "sea" in nm: land[c == i] = False
mix = paint_edges.read_material_mix(REPO / "mappings/terrain_paint.csv")
ords = terrain_paint.material_ordinals(GAME / "gfx/map/terrain/materials.settings")
variants = paint_variation.read_variants(REPO / "mappings/terrain_paint_variants.csv")
out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
def stats(idx, itn, label, W=16):
    rng = np.random.default_rng(1); rows = []
    for Wn in (16, 48):
        qs, os_ = [], []
        for _ in range(300):
            y = int(rng.integers(0, S - Wn)); x = int(rng.integers(0, S - Wn))
            q = np.concatenate([idx[y:y+Wn, x:x+Wn].reshape(-1, 4).astype(np.int32), itn[y:y+Wn, x:x+Wn].reshape(-1, 4).astype(np.int32)], 1)
            qs.append(len(np.unique(q, axis=0)))
            w = itn[y:y+Wn, x:x+Wn].reshape(-1, 4) > 0
            os_.append(len(np.unique(idx[y:y+Wn, x:x+Wn].reshape(-1, 4)[w])))
        rows.append((Wn, float(np.median(os_)), float(np.median(qs))))
    print(f"{label}: " + "  ".join(f"W{w}: ord {o:.0f} quad {q:.0f}" for w, o, q in rows))
    return rows
res = {}
for label, spec in (("base", None), ("variation", paint_variation.VariationSpec())):
    sb = paint_edges.build_soft_blend(c, names, material_mix=mix, ordinals=ords,
        quantize=16, sigma_px=2.0, land_mask=(c != names.index('sea') if 'sea' in names else None) if False else land, variants=variants if spec else None, variation=spec)
    idx, itn = sb.index, sb.intensity
    sizes = []
    for arr in (idx, itn):
        tmp = out / "_t.tga"; terrain_paint.save_tga(arr, tmp, rle=True); sizes.append(tmp.stat().st_size); tmp.unlink()
    mpx = S * S / 1e6
    print(f"{label}: stats {sb.stats}  RLE MB/Mpx idx {sizes[0]/1e6/mpx:.3f} itn {sizes[1]/1e6/mpx:.3f}"
          f" -> full canvas 56.4 Mpx ~ {(sizes[0]+sizes[1])/1e6/mpx*56.4:.0f} MB")
    res[label] = stats(idx, itn, label)
    n = S * S; cov = np.zeros((n, 256), np.float32); wi = idx.reshape(-1, 4); wt = itn.reshape(-1, 4) / 255.0
    for ch in range(4): np.add.at(cov, (np.arange(n), wi[:, ch]), wt[:, ch])
    rng = np.random.default_rng(3); pal = rng.integers(40, 255, (256, 3)).astype(np.uint8)
    Image.fromarray(pal[cov.argmax(1)].reshape(S, S, 3)).save(out / f"crop_dominant_{label}.png")
