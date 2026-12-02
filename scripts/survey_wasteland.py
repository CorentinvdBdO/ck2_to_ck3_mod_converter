#!/usr/bin/env python
"""How CK2 wasteland looks in the source data, and what that means for CK3.

A CK2 *wasteland* province is a land province that no county owns: a
``definition.csv`` row on the land side of ``default.map`` ``sea_zones`` /
rivers whose ``history/provinces`` file has no ``title = c_x`` (or has no file).
It keeps its own unique colour in ``provinces.bmp`` -- the "one wasteland
colour" is how the CK2 *game* paints it (a uniform grey ``wasteland`` map
colour), not what the bitmap holds.  This script measures, per wasteland
province and in aggregate:

* pixel area, the terrain.bmp category majority, and whether it borders
  another wasteland province (a wasteland *region* of several ids);
* connected components of the union of wasteland pixels (what a CK3 author
  would draw as one impassable area);
* the topology.bmp elevation of the province against the land ring around it
  (a plateau wasteland sits *above* its ring, a pit below);
* how many wasteland pixels the converter's heightmap/water mask would see.

    uv run python scripts/survey_wasteland.py \
        --out docs/evidence/terrain_fidelity_121/wasteland_survey.md \
        --csv docs/evidence/terrain_fidelity_121/wasteland_survey.csv
"""

from __future__ import annotations

import argparse
import csv
from collections import Counter
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage as ndi

from ck2ck3.map import ck2read, holdings, provinces, terrain

Image.MAX_IMAGE_PIXELS = None


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--ck2-mod-dir", default="Faerun/Faerun")
    ap.add_argument("--out", default="docs/evidence/terrain_fidelity_121/wasteland_survey.md")
    ap.add_argument("--csv", default="docs/evidence/terrain_fidelity_121/wasteland_survey.csv")
    args = ap.parse_args()
    mod = Path(args.ck2_mod_dir)
    src = mod / "map"

    hist = holdings.read_dir(mod / "history" / "provinces")
    provs = ck2read.read_definitions(src / "definition.csv")
    names = {p.id: p.name for p in provs}
    colours = Counter(p.rgb for p in provs)
    dm = ck2read.read_default_map(src / "default.map")
    water = dm.sea_ids() | set(dm.major_rivers)

    with Image.open(src / "provinces.bmp") as im:
        rgb = np.asarray(im.convert("RGB"))
    lookup = {(p.rgb[0] << 16) | (p.rgb[1] << 8) | p.rgb[2]: p.id for p in provs}
    ids, _ = provinces._keys_to_ids(provinces.rgb_key(rgb), lookup)
    del rgb
    with Image.open(src / "topology.bmp") as im:
        topo = np.asarray(im).astype(np.float32)
    if topo.shape != ids.shape:
        topo = np.asarray(
            Image.fromarray(topo).resize(ids.shape[::-1], Image.BILINEAR)
        )
    with Image.open(src / "terrain.bmp") as im:
        tidx = np.asarray(im)
    tex_map = ck2read.read_terrain_texture_map(src / "terrain.txt")
    tree_indices = tuple(ck2read.parse_file(src / "default.map").ints("tree"))
    codes, code_names = terrain.ck2_category_codes(
        tidx, tex_map, trees=None, tree_indices=tree_indices
    )

    present = {int(i) for i in np.unique(ids) if int(i) > 0}
    land = present - water
    wasteland = {
        pid for pid in land if not (hist.get(pid) and hist[pid].county)
    }
    print(f"land {len(land)}  wasteland {len(wasteland)}  "
          f"duplicate definition colours {sum(1 for c in colours.values() if c > 1)}")

    wmask = np.isin(ids, list(wasteland))
    lab, ncomp = ndi.label(wmask)
    comp_sizes = np.bincount(lab.ravel())[1:]
    # provinces per component
    comp_provs: dict[int, set[int]] = {}
    for c in range(1, ncomp + 1):
        pass
    sl = ndi.find_objects(lab)
    for c, s in enumerate(sl, start=1):
        sub = (lab[s] == c)
        comp_provs[c] = {int(v) for v in np.unique(ids[s][sub])}
    multi = [c for c, v in comp_provs.items() if len(v) > 1]

    rows = []
    ring_diff = []
    tot_px = int(wmask.sum())
    for pid in sorted(wasteland):
        m = ids == pid
        n = int(m.sum())
        cats = Counter(code_names[int(c)] for c in codes[m]).most_common(2)
        ring = ndi.binary_dilation(m, iterations=6) & ~m & ~wmask & np.isin(ids, list(land))
        ring_h = float(topo[ring].mean()) if ring.any() else float("nan")
        own_h = float(topo[m].mean())
        nb_wasteland = {
            int(v) for v in np.unique(ids[ndi.binary_dilation(m, iterations=2) & ~m])
        } & wasteland
        ring_diff.append(own_h - ring_h)
        rows.append([
            pid, names.get(pid, ""), n,
            ";".join(f"{k}:{v}" for k, v in cats),
            f"{own_h:.1f}", f"{ring_h:.1f}", f"{own_h - ring_h:.1f}",
            len(nb_wasteland),
            "county-less file" if pid in hist else "no history file",
            colours[next(p.rgb for p in provs if p.id == pid)],
        ])
    Path(args.csv).parent.mkdir(parents=True, exist_ok=True)
    with open(args.csv, "w", newline="") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(["id", "name", "px", "terrain_top2", "topo_mean", "ring_mean",
                    "above_ring", "wasteland_neighbours", "history", "colour_uses"])
        w.writerows(rows)

    cat_all = Counter()
    for r in rows:
        cat_all[r[3].split(":")[0]] += 1
    rd = np.array(ring_diff)
    rd = rd[~np.isnan(rd)]
    sizes = sorted((int(r[2]) for r in rows))
    out = [
        "# Wasteland survey (CK2 source, Faerun)\n",
        "Script: `scripts/survey_wasteland.py` (generated, do not hand-edit).\n",
        f"- land provinces in provinces.bmp: {len(land)}; wasteland (land, no county): **{len(wasteland)}**",
        f"- definition.csv colours shared by two or more provinces: {sum(1 for c in colours.values() if c > 1)}"
        " (every wasteland province has its own bitmap colour)",
        f"- wasteland pixels: {tot_px} ({100 * tot_px / ids.size:.2f} % of the bitmap, "
        f"{100 * tot_px / max(1, sum(ids[ids > 0].size for _ in [0])):.2f} % of painted)",
        f"- province size px: min {sizes[0]}, median {sizes[len(sizes)//2]}, max {sizes[-1]}",
        f"- connected wasteland regions: {ncomp}; regions made of 2+ provinces: {len(multi)} "
        f"(largest {max(len(comp_provs[c]) for c in comp_provs)} provinces, "
        f"{int(comp_sizes.max())} px)",
        f"- elevation above the surrounding passable land (topology.bmp levels): "
        f"median {np.median(rd):.1f}, p10 {np.percentile(rd, 10):.1f}, "
        f"p90 {np.percentile(rd, 90):.1f}; share above ring {100 * (rd > 0).mean():.1f} %",
        f"- dominant terrain.bmp category per province: {dict(cat_all.most_common())}",
        "",
        "Per-province rows: `wasteland_survey.csv`.",
    ]
    Path(args.out).write_text("\n".join(out) + "\n")
    print("\n".join(out))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
