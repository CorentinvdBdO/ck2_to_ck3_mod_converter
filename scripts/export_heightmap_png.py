#!/usr/bin/env python
"""Decode a generated mod's packed heightmap to a 16-bit heightmap.png (bottom-up
like the shipped files) for the measurement scripts that expect one.
  export_heightmap_png.py <mod map_data dir> <out.png>"""
import sys
from pathlib import Path
import numpy as np
from PIL import Image
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from ck2ck3.map.packed_heightmap import decode_packed
h, _ = decode_packed(Path(sys.argv[1]))
Image.fromarray(np.asarray(h)[::-1].astype("<u2")).save(sys.argv[2])
print(h.shape)
