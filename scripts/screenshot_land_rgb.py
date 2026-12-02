#!/usr/bin/env python
"""Mean RGB / HSV of the map viewport of in-game screenshots (lane terrain-fidelity-2).
Box = the part of the 1920x1080 frame that is map and never UI: x 110..980, y 70..930 (left of
the tooltip and the right-hand panel, right of the character column).  Sea is excluded by hue
(blue-green, saturated) so a coastal frame reads as land only; --all keeps every pixel.
Usage: screenshot_land_rgb.py IMG... [--all]  ->  one CSV-ish line per image."""
import colorsys, sys
import numpy as np
from PIL import Image
box = (110, 70, 980, 930)
for p in [a for a in sys.argv[1:] if not a.startswith("--")]:
    a = np.asarray(Image.open(p).convert("RGB").crop(box), float) / 255.0
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    mx, mn = a.max(-1), a.min(-1); sat = np.where(mx > 0, (mx - mn) / np.maximum(mx, 1e-6), 0)
    sea = (b > r + 0.08) & (g > r) & (sat > 0.2)
    keep = np.ones_like(sea) if "--all" in sys.argv else ~sea
    px = a[keep]
    m = px.mean(0) * 255
    h, s, v = colorsys.rgb_to_hsv(*(px.mean(0)))
    print(f"{p.split('/')[-1]}: kept {keep.mean():.2f} RGB {m[0]:.0f} {m[1]:.0f} {m[2]:.0f}  R/G {m[0]/m[1]:.2f} B/G {m[2]/m[1]:.2f}  hue {h*360:.0f} sat {s:.2f} val {v:.2f}")
