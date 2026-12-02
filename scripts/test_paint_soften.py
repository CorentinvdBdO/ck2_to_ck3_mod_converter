#!/usr/bin/env python
"""Offline check of ck2ck3.map.paint_soften on a crop of a generated mod (lane terrain-fidelity-2).
Writes colour-proxy renders (each ordinal -> its diffuse mean colour) before/after, prints the
colour-weighted jump (mean/p99), the live-slot count and the quantised-row count.
Usage: test_paint_soften.py MOD X Y HALF SIGMA OUT_PNG"""
import re, sys, time
from pathlib import Path
import numpy as np
from PIL import Image
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from ck2ck3.map import paint_soften
Image.MAX_IMAGE_PIXELS = None
mod, x, y, h, sigma, out = Path(sys.argv[1]), *map(int, sys.argv[2:5]), float(sys.argv[5]), sys.argv[6]
GF = Path("/home/cvdbdo/git/paradox/ck3/claudespace/game_files/gfx/map/terrain")
txt = (GF / "materials.settings").read_text(encoding="utf-8-sig", errors="replace")
ids = []
for b in re.findall(r"\{([^{}]*)\}", txt):
    m = re.search(r'id\s*=\s*"([^"]+)"', b); d = re.search(r'diffuse\s*=\s*"([^"]+)"', b)
    if m: ids.append(d.group(1) if d else None)
col = np.full((256, 3), 128.0)
for o, fn in enumerate(ids):
    if fn:
        try: col[o] = np.asarray(Image.open(GF / fn).convert("RGB").resize((32, 32)), float).reshape(-1, 3).mean(0)
        except Exception: pass
ix = np.asarray(Image.open(mod / "gfx/map/terrain/detail_index.tga"))[y-h:y+h, x-h:x+h]
it = np.asarray(Image.open(mod / "gfx/map/terrain/detail_intensity.tga"))[y-h:y+h, x-h:x+h]
t = time.time(); ni, nw = paint_soften.soften(ix, it, sigma=sigma, quantize=16); print("soften s", round(time.time()-t, 1))
def render(i, w):
    return (col[i] * (w[..., None].astype(float) / 255)).sum(2)
def jump(i, w):
    # colour jump a NEAREST index / bilinear weight sampler shows between neighbours: |c(p)-c(q)| of the texel colours
    c = render(i, w); d = np.maximum(np.abs(np.diff(c, axis=0))[:, :-1].sum(-1), np.abs(np.diff(c, axis=1))[:-1, :].sum(-1))
    return d
for name, (i, w) in {"before": (ix, it), "after": (ni, nw)}.items():
    d = jump(i, w); print(name, "texel colour jump mean %.2f p99 %.1f  >40: %.4f" % (d.mean(), np.percentile(d, 99), (d > 40).mean()),
          "live slots %.2f" % ((w > 0).sum(-1).mean()), "distinct rows", np.unique(np.concatenate([i, w], -1).reshape(-1, 8), axis=0).shape[0])
a, b = render(ix, it), render(ni, nw)
Image.fromarray(np.concatenate([a, b], 1).clip(0, 255).astype(np.uint8)).save(out)
