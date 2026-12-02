#!/usr/bin/env python
"""Render a crop of the paint pair: left = dominant-material colour map, right =
weight of the window's dominant ordinal (grey). For eyeballing spatial variation.
  render_paint_crop.py <terrain dir> <x0> <y0> <side> <out.png>   (paint px, top-down)"""
import sys
from pathlib import Path
import numpy as np
from PIL import Image
Image.MAX_IMAGE_PIXELS = None
d, x0, y0, S, out = Path(sys.argv[1]), *map(int, sys.argv[2:5]), sys.argv[5]
idx = np.asarray(Image.open(d/"detail_index.tga").convert("RGBA"))[y0:y0+S, x0:x0+S].astype(np.int32)
itn = np.asarray(Image.open(d/"detail_intensity.tga").convert("RGBA"))[y0:y0+S, x0:x0+S].astype(np.float32)/255
n = S*S
cov = np.zeros((n, 256), np.float32)
wi = idx.reshape(-1,4); wt = itn.reshape(-1,4)
for c in range(4): np.add.at(cov, (np.arange(n), wi[:,c]), wt[:,c])
arg = cov.argmax(1); dom = int(np.argmax(cov.sum(0)))
rng = np.random.default_rng(3); pal = rng.integers(40,255,(256,3)).astype(np.uint8)
left = pal[arg].reshape(S,S,3)
right = (cov[:,dom].reshape(S,S)*255).astype(np.uint8)
Image.fromarray(np.concatenate([left, np.stack([right]*3,-1)],1)).save(out)
print("dominant ordinal", dom, "top ords", np.argsort(-cov.sum(0))[:6])
