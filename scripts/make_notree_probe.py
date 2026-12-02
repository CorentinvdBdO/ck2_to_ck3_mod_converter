#!/usr/bin/env python
"""No-trees probe (lane terrain-fidelity-2): camera probe dir + every generated tree/grass object file
of MOD cut down to its first instance, to see the ground colour without tree meshes.
  make_notree_probe.py <camera probe dir> <out probe dir> <mod dir>"""
import re, shutil, sys
from pathlib import Path
cam, out, mod = map(Path, sys.argv[1:4])
shutil.copytree(cam, out, dirs_exist_ok=True)
d = out / "gfx/map/map_object_data/generated"; d.mkdir(parents=True, exist_ok=True)
for f in sorted((mod / "gfx/map/map_object_data/generated").glob("*.txt")):
    t = f.read_text(encoding="utf-8-sig")
    if 'transform="' not in t:
        print("skip (no transform):", f.name); continue
    pieces = re.split(r'(?=object=\{)', t)
    outp = []
    for pc in pieces:
        if 'transform="' not in pc:
            outp.append(pc); continue
        head, body = pc.split('transform="', 1)
        first = body.split("\n", 1)[0].rstrip('"')
        outp.append(re.sub(r"count=\d+", "count=1", head) + 'transform="' + first + '"\n}\n')
    (d / f.name).write_text("".join(outp), encoding="utf-8-sig")
print(len(list(d.iterdir())), "files")
