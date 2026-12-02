#!/usr/bin/env python
"""Diagnosis probe: vanilla's heightmap stretched to OUR heightmap dimensions and packed
with OUR writer (ck2ck3.map.packed_heightmap.write_packed). Renders terrain in game
=> the writer and the dimensions are fine and the defect is in our heights' content;
flooded => the writer / descriptor / size is the defect.
  make_vanilla_heights_probe.py <camera probe dir> <out probe dir> [--const N] [--native] [--size WxH --tile N]
--native keeps vanilla's own 18432x9216: vanilla heights through OUR writer at vanilla's size."""
import shutil, sys
from pathlib import Path
import numpy as np
from PIL import Image
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from ck2ck3.map.packed_heightmap import write_packed
Image.MAX_IMAGE_PIXELS = None
cam, out = map(Path, sys.argv[1:3])
W, H = (18432, 9216) if "--native" in sys.argv else (16640, 13568)
if "--size" in sys.argv:  # --size WxH, --tile N : bisect which heightmap size the engine rejects
    W, H = map(int, sys.argv[sys.argv.index("--size") + 1].split("x"))
TILE = int(sys.argv[sys.argv.index("--tile") + 1]) if "--tile" in sys.argv else 65
if "--const" in sys.argv:
    h = np.full((H, W), int(sys.argv[sys.argv.index("--const") + 1]), np.uint16)
else:
    v = Image.open("/home/cvdbdo/git/paradox/ck3/claudespace/game_files/map_data/heightmap.png")
    v = v.convert("I")  # 32-bit int for a safe resize
    h = np.asarray(v.resize((W, H), Image.BILINEAR)).clip(0, 65535).astype(np.uint16)
shutil.copytree(cam, out, dirs_exist_ok=True)
(out / "map_data").mkdir(exist_ok=True)
meta = write_packed(np.ascontiguousarray(h), out / "map_data", tile_size=TILE, verify=False)
print({k: v for k, v in meta.items() if not isinstance(v, (list, dict))})
