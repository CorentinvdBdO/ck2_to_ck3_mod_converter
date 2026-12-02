#!/usr/bin/env python
"""Weight-share per material ordinal of a paint pair, ours vs vanilla (lane terrain-fidelity-2).
Usage: measure_paint_material_share.py DIR_WITH_gfx [--crop X Y HALF] ; prints top 25 materials."""
import re, sys
from pathlib import Path
import numpy as np
from PIL import Image
Image.MAX_IMAGE_PIXELS = None
root = Path(sys.argv[1]); a = sys.argv[2:]
GF = Path("/home/cvdbdo/git/paradox/ck3/claudespace/game_files")
txt = (GF / "gfx/map/terrain/materials.settings").read_text(encoding="utf-8-sig", errors="replace")
blocks = re.findall(r'\{([^{}]*)\}', txt)
mats = []
for b in blocks:
    m = re.search(r'id\s*=\s*"([^"]+)"', b); d = re.search(r'diffuse\s*=\s*"([^"]+)"', b)
    if m: mats.append((m.group(1), d.group(1) if d else None))
def mean_rgb(fn):
    try:
        im = Image.open(GF / "gfx/map/terrain" / fn).convert("RGB").resize((64, 64))
        return np.asarray(im, float).reshape(-1, 3).mean(0)
    except Exception as e:
        return None
ix = np.asarray(Image.open(root / "gfx/map/terrain/detail_index.tga"))
it = np.asarray(Image.open(root / "gfx/map/terrain/detail_intensity.tga")).astype(np.float32) / 255
if "--crop" in a:
    i = a.index("--crop"); x, y, h = map(int, a[i+1:i+4])
    ix = ix[y-h:y+h, x-h:x+h]; it = it[y-h:y+h, x-h:x+h]
share = np.zeros(256)
for k in range(4):
    share += np.bincount(ix[..., k].ravel(), weights=it[..., k].ravel(), minlength=256)
share /= share.sum()
tot = np.zeros(3); wsum = 0
for o in np.argsort(-share)[:25]:
    nm, d = mats[o] if o < len(mats) else ("?", None)
    c = mean_rgb(d) if d else None
    print(f"{o:3d} {share[o]:.4f} {nm:28s} {None if c is None else c.astype(int)}")
for o in range(min(256, len(mats))):
    c = mean_rgb(mats[o][1]) if mats[o][1] and share[o] > 0 else None
    if c is not None: tot += share[o] * c; wsum += share[o]
print("predicted mean diffuse RGB (share-weighted)", (tot / wsum).round(1))
