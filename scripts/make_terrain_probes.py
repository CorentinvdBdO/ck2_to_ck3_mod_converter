#!/usr/bin/env python
"""Camera-probe mods for the terrain-fidelity before/after screenshots.

Writes <out>/probe_<label>/ for each place: ours (Faerun canvas, z = 6784 - y)
and vanilla controls (z from docs/evidence/terrain_fidelity_121/vanilla_windows.csv,
canvas px = heightmap px / 2). Realm colour wash off (START/FULLY zoom step 33/34 = beyond every close zoom; a START of 0, used until
lane terrain-fidelity-2, turns the wash ON: vanilla Orleans came out blue, Thay red), close zoom, so terrain
paint and relief show. Load via claudespace/scripts/ck3_probe_shots.sh.
"""
import csv, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import camera_probe as cp

OURS = {  # label: canvas px (x, y top-down); thay/spine from scripts/thay_render.py REGIONS
    "thay": (5031, 1902), "spine": (2173, 466), "lowland": (2351.8, 6784 - 5706.6),
}
ZOOM = int(sys.argv[2]) if len(sys.argv) > 2 else 4
out = Path(sys.argv[1])
# `--summer MOD_DIR`: the probes for OUR mod also carry that mod's bookmarks file with the
# test_default bookmark moved to 1357.7.15. The converted bookmark is 2 January: at close
# zoom the winter snow/ice layer covers every plateau and the land reads as a rippled sea
# (docs/evidence/terrain_fidelity_121/before_z1/*thay.png), which hides paint and relief.
SUMMER = sys.argv[sys.argv.index("--summer") + 1] if "--summer" in sys.argv else None
def write(label, x, z):
    d = out / f"probe_{label}"
    cp.write_probe(d, x, z, ZOOM)
    f = d / "common/defines/graphic/zzz_camera_probe_graphics.txt"
    t = f.read_text(encoding="utf-8-sig").replace(
        f"\tSTART_ZOOM_STEP = {ZOOM}\n", f"\tSTART_ZOOM_STEP = {ZOOM}\n\tREALM_COLOR_MAP_START_ZOOM_STEP = 33\n\tREALM_COLOR_MAP_FULLY_ZOOM_STEP = 34\n")
    f.write_text(t, encoding="utf-8-sig")
    if SUMMER and not label.startswith("van_"):
        src = Path(SUMMER) / "common/bookmarks/bookmarks/fae_bookmarks.txt"
        txt = src.read_text(encoding="utf-8-sig")
        i = txt.index("start_date = 1357.1.1")
        assert "test_default = yes" in txt[i:i + 200]
        dst = d / "common/bookmarks/bookmarks/fae_bookmarks.txt"
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_text(txt.replace("start_date = 1357.1.1", "start_date = 1357.7.15", 1), encoding="utf-8-sig")
    print(label, x, z)
for l, (x, y) in OURS.items():
    write(l, x, 6784 - y)
rows = list(csv.DictReader(open("docs/evidence/terrain_fidelity_121/vanilla_windows.csv")))
for r in rows:
    write("van_" + r["label"], int(r["x"]) / 2, int(r["z_look"]) / 2)
# lane terrain-fidelity-2: temperate vanilla controls (province-px locator frame, z bottom-up):
# Orleans = b_orleans building locator (France farmland/forest), Alps between b_chur and b_aosta,
# Caucasus north of b_kutaisi.  Faerun's lowland is temperate, the old steppe control was not.
for label, (x, z) in {"orleans": (1042, 3007), "alps": (1420, 2850), "caucasus": (3290, 2660)}.items():
    write("van_" + label, x, z)
