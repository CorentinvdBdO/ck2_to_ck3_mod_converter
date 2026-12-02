#!/usr/bin/env python
"""Terrain key of every impassable_mountains province, vanilla vs a generated mod.
Vanilla: game map_data/default.map + common/province_terrain/*.txt; the mod's
the same files. Prints a histogram (docs/step_wasteland.md)."""
import re, sys
from collections import Counter
from pathlib import Path
def ids(dm):
    s = set()
    for m in re.finditer(r"impassable_mountains\s*=\s*(RANGE|LIST)\s*\{([^}]*)\}", Path(dm).read_text(errors="replace")):
        v = [int(x) for x in m.group(2).split()]
        s |= set(range(v[0], v[1]+1)) if m.group(1) == "RANGE" else set(v)
    return s
def terr(folder):
    t = {}
    for f in sorted(Path(folder).glob("*.txt")):
        for m in re.finditer(r"^\s*(\d+)\s*=\s*(\w+)", f.read_text(encoding="utf-8-sig", errors="replace"), re.M):
            t[int(m.group(1))] = m.group(2)
    return t
for label, root in (("vanilla", "/home/cvdbdo/git/paradox/ck3/claudespace/game_files"), ("ours", sys.argv[1] if len(sys.argv) > 1 else "/home/cvdbdo/git/paradox/ck3/claudespace/mods/faerun_ck2_to_ck3_converted")):
    r = Path(root)
    imp = ids(r / "map_data/default.map"); t = terr(r / "common/province_terrain")
    c = Counter(t.get(i, "(default_land)") for i in imp)
    print(f"{label}: {len(imp)} impassable provinces ->", dict(c.most_common()))
