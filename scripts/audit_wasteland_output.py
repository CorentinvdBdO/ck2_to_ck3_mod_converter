#!/usr/bin/env python
"""What the generated mod does with wasteland (impassable_mountains) provinces.

Reads a generated mod's default.map, definition.csv, provinces.png and packed
heightmap. Per impassable province: area, mean height vs the water level, share
of pixels at/below water+margin (a water pin / pit), and terrain.bmp-free
statistics; aggregated against ordinary land provinces. Also the size
distribution next to vanilla's impassable provinces (--vanilla).

  uv run python scripts/audit_wasteland_output.py <mod dir> --water 4883 [--vanilla GAME_DIR]
"""
import argparse, re, sys
from pathlib import Path
import numpy as np
from PIL import Image
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from ck2ck3.map.packed_heightmap import decode_packed
Image.MAX_IMAGE_PIXELS = None
ap = argparse.ArgumentParser()
ap.add_argument("mod"); ap.add_argument("--water", type=int, required=True)
ap.add_argument("--vanilla")
a = ap.parse_args()

def read_ids(dm):
    imp = set()
    for m in re.finditer(r"impassable_mountains\s*=\s*(RANGE|LIST)\s*\{([^}]*)\}", dm.read_text(errors="replace")):
        v = [int(x) for x in m.group(2).split()]
        imp |= set(range(v[0], v[1] + 1)) if m.group(1) == "RANGE" else set(v)
    return imp

def load(mod, heights):
    md = Path(mod) / "map_data" if not str(mod).endswith("map_data") else Path(mod)
    imp = read_ids(md / "default.map")
    cols = {}
    for ln in open(md / "definition.csv", encoding="utf-8-sig", errors="replace"):
        p = ln.strip().split(";")
        if len(p) > 3 and p[0].isdigit() and int(p[0]):
            cols[(int(p[1]) << 16) | (int(p[2]) << 8) | int(p[3])] = int(p[0])
    rgb = np.asarray(Image.open(md / "provinces.png").convert("RGB")).astype(np.uint32)
    key = (rgb[..., 0] << 16) | (rgb[..., 1] << 8) | rgb[..., 2]
    u, inv = np.unique(key, return_inverse=True)
    ids = np.array([cols.get(int(k), 0) for k in u], dtype=np.int32)[inv].reshape(key.shape)
    sea = set()
    for m in re.finditer(r"(sea_zones|lakes|river_provinces)\s*=\s*(RANGE|LIST)\s*\{([^}]*)\}", (md / "default.map").read_text(errors="replace")):
        v = [int(x) for x in m.group(3).split()]
        sea |= set(range(v[0], v[1] + 1)) if m.group(2) == "RANGE" else set(v)
    return ids, imp, sea

h, _ = decode_packed(Path(a.mod) / "map_data")
f = h.shape[0] // Image.open(Path(a.mod) / "map_data/provinces.png").size[1]
h = np.asarray(h)[::f, ::f]  # decode_packed already returns the provinces.png (north-up) orientation: verified, a flip puts 50 % of land at water level
ids, imp, sea = load(a.mod, h)
H, W = min(h.shape[0], ids.shape[0]), min(h.shape[1], ids.shape[1])
h, ids = h[:H, :W], ids[:H, :W]
# rows are bottom-up in decode? decode_packed returns north-up like provinces (as used elsewhere)
land = ~np.isin(ids, list(sea)) & (ids > 0)
wm = np.isin(ids, list(imp)) & land
om = land & ~wm
def rep(name, m):
    v = h[m].astype(np.float64)
    print(f"{name:14s} px {m.sum():>9d}  mean {v.mean():8.0f}  median {np.median(v):8.0f}  "
          f"<=water+300 {100*(v<=a.water+300).mean():5.2f} %  p5 {np.percentile(v,5):8.0f}")
print(f"impassable provinces {len(imp)}, of which present on canvas {len(set(np.unique(ids[wm]).tolist()))}")
rep("wasteland", wm); rep("other land", om)
sz = np.bincount(ids[wm].ravel())
sz = sz[sz > 0]
print("wasteland province px: median %d p95 %d max %d" % (np.median(sz), np.percentile(sz, 95), sz.max()))
if a.vanilla:
    g = Path(a.vanilla)
    h2 = np.asarray(Image.open(g / "map_data/heightmap.png").convert("I;16"))[::-1][::2, ::2]
    ids2, imp2, sea2 = load(g, h2)
    land2 = ~np.isin(ids2, list(sea2)) & (ids2 > 0)
    wm2 = np.isin(ids2, list(imp2)) & land2
    sz2 = np.bincount(ids2[wm2].ravel()); sz2 = sz2[sz2 > 0]
    print("VANILLA impassable provinces %d, px median %d p95 %d max %d" % (len(sz2), np.median(sz2), np.percentile(sz2, 95), sz2.max()))
    v = h2[:ids2.shape[0], :ids2.shape[1]][wm2].astype(float)
    print("VANILLA impassable mean height %.0f  <=water+300: %.2f %%" % (v.mean(), 100 * (v <= 3932 + 300).mean()))
