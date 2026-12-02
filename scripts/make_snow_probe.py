#!/usr/bin/env python
"""Snow-mask probe: a camera probe dir + a replacement gfx/map/textures/snow_mask.dds.
  make_snow_probe.py <camera probe dir> <out probe dir> --variant {vanilla_full,r255,ours_mips,cmpr}
vanilla_full : vanilla's own 4608x2304 raster verbatim (all channels) with R forced to 0, mips
r255         : our 2080x1696 mask with R=255 (no snow anywhere)
ours_mips    : our current mask resolution/content, with a mip chain
Used by lane terrain-fidelity-2 to find what makes the winter snow blocky."""
import shutil, sys
from pathlib import Path
import numpy as np
from PIL import Image
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from ck2ck3.map import water
Image.MAX_IMAGE_PIXELS = None
cam, out = map(Path, sys.argv[1:3]); variant = sys.argv[sys.argv.index("--variant") + 1]
GF = Path("/home/cvdbdo/git/paradox/ck3/claudespace/game_files")
shutil.copytree(cam, out, dirs_exist_ok=True)
dst = out / water.SNOW_MASK_PATH; dst.parent.mkdir(parents=True, exist_ok=True)
if variant == "vanilla_full":
    a = np.asarray(Image.open(GF / water.VANILLA_SNOW_MASK).convert("RGBA")).copy(); a[..., 0] = 0
    water.save(a, dst, mips=True)
else:
    a = water.build_snow_mask((1696, 2080), no_snow=255 if variant == "r255" else 0, game_dir=GF)
    water.save(a, dst, mips=(variant != "r255"))
print(variant, dst, dst.stat().st_size)
