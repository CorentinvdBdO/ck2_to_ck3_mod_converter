#!/usr/bin/env python
"""Which way up is a heightmap, relative to provinces.png? For up to 400 land
provinces (barony / non-sea) the province centroid is looked up in the heightmap as
stored and flipped; the right orientation puts nearly every land centroid above water.

  check_heightmap_orientation.py vanilla            # vanilla heightmap.png (and its packed decode)
  check_heightmap_orientation.py <mod map_data>     # decode of a mod's packed pair
"""
import re, sys
from pathlib import Path
import numpy as np
from PIL import Image
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from ck2ck3.map.packed_heightmap import decode_packed
Image.MAX_IMAGE_PIXELS = None
G = Path("/home/cvdbdo/git/paradox/ck3/claudespace/game_files/map_data")

def land_centroids(md, n=400):
    prov = np.asarray(Image.open(md / "provinces.png").convert("RGB")).astype(np.uint32)
    key = (prov[..., 0] << 16) | (prov[..., 1] << 8) | prov[..., 2]
    dm = (md / "default.map").read_text(errors="replace")
    sea = set()
    for m in re.finditer(r"(sea_zones|lakes|river_provinces|impassable_seas)\s*=\s*(RANGE|LIST)\s*\{([^}]*)\}", dm, re.I):
        v = [int(x) for x in m.group(3).split()]
        sea |= set(range(v[0], v[1] + 1)) if m.group(2).upper() == "RANGE" else set(v)
    cols = {}
    for ln in open(md / "definition.csv", encoding="utf-8-sig", errors="replace"):
        p = ln.strip().split(";")
        if len(p) > 3 and p[0].isdigit() and int(p[0]):
            cols[(int(p[1]) << 16) | (int(p[2]) << 8) | int(p[3])] = int(p[0])
    u, inv = np.unique(key.ravel(), return_inverse=True)
    pid = np.array([cols.get(int(k), 0) for k in u])
    ids = pid[inv]
    keep = np.array([i not in sea and i != 0 for i in pid])
    landpx = keep[inv]
    H, W = key.shape
    ys, xs = np.divmod(np.flatnonzero(landpx), W)
    sel = ids[landpx]
    rng = np.random.default_rng(1)
    out = []
    for p in rng.permutation(np.unique(sel))[:n]:
        m = sel == p
        out.append((float(ys[m].mean()), float(xs[m].mean())))
    return out, (H, W)

def score(hm, water, cents, shape):
    f = hm.shape[0] / shape[0]
    a = b = 0
    for y, x in cents:
        yy, xx = int(y * f), int(x * f)
        a += hm[yy, xx] > water
        b += hm[hm.shape[0] - 1 - yy, xx] > water
    return a / len(cents), b / len(cents)

arg = sys.argv[1]
if arg == "vanilla":
    cents, shape = land_centroids(G)
    hm = np.asarray(Image.open(G / "heightmap.png").convert("I;16"))
    print("vanilla heightmap.png   land-centroid above water: as stored %.3f  flipped %.3f" % score(hm, 3932, cents, shape))
    hp = np.asarray(decode_packed(G)[0])
    print("vanilla packed decode   land-centroid above water: as stored %.3f  flipped %.3f" % score(hp, 3932, cents, shape))
else:
    md = Path(arg)
    cents, shape = land_centroids(md)
    hp = np.asarray(decode_packed(md)[0])
    print(f"{arg} packed decode: as stored %.3f  flipped %.3f" % score(hp, 4883, cents, shape))
