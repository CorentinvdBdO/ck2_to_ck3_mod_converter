#!/usr/bin/env python
"""Diagnosis probe: a mod dir holding ONLY a vertically flipped copy of a mod's packed
heightmap (+ the camera/z1 probe files copied from an existing probe), to test which
way up the engine reads `packed_heightmap.png`.

  make_flip_probe.py <mod map_data dir> <camera probe dir> <out probe dir> [--no-flip] [--max-level N]
--no-flip --max-level 0 re-encodes the SAME heights losslessly (every tile level 0): tests whether
the engine decodes the compressed tile levels the way ck2ck3.map.packed_heightmap models them.
"""
import shutil, sys, re
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from ck2ck3.map.packed_heightmap import decode_packed, write_packed, read_descriptor
md, cam, out = map(Path, sys.argv[1:4])
flip = "--no-flip" not in sys.argv
maxl = int(sys.argv[sys.argv.index("--max-level") + 1]) if "--max-level" in sys.argv else 4
h, desc = decode_packed(md)
h = np.asarray(h)
h = np.ascontiguousarray(h[::-1] if flip else h).astype(np.uint16)
shutil.copytree(cam, out, dirs_exist_ok=True)
(out / "map_data").mkdir(exist_ok=True)
meta = write_packed(h, out / "map_data", tile_size=desc.tile_size, max_compress_level=maxl, verify=False)
print({k: v for k, v in meta.items() if not isinstance(v, (list, dict))})
