#!/usr/bin/env python
"""Contact sheets for docs/evidence/terrain_fidelity_121: per place, the map area
(UI cropped off) of before | after | vanilla at the same zoom step.
  terrain_fidelity_sheet.py [--evidence DIR]"""
import sys
from pathlib import Path
from PIL import Image, ImageDraw
E = Path(sys.argv[sys.argv.index("--evidence") + 1]) if "--evidence" in sys.argv else Path("docs/evidence/terrain_fidelity_121")
PAIRS = {  # place: (before, after, vanilla)
    "thay": ("before_z1/faerun_b29_before_thay.png", "after_z1/faerun_ck2_to_ck3_converted_thay.png", "before_z1/vanilla_probe_base_van_plateau.png"),
    "spine": ("before_z1/faerun_b29_before_spine.png", "after_z1/faerun_ck2_to_ck3_converted_spine.png", "before_z1/vanilla_probe_base_van_mountains.png"),
    "lowland": ("before_z1/faerun_b29_before_lowland.png", "after_z1/faerun_ck2_to_ck3_converted_lowland.png", "before_z1/vanilla_probe_base_van_lowland.png"),
}
BOX = (32, 66, 1408, 936)   # the map area, no side panel, no bottom bar
for place, files in PAIRS.items():
    tiles = []
    for f, label in zip(files, ("before (build 29)", "after (this lane)", "vanilla, same zoom step")):
        p = E / f
        if not p.exists():
            break
        im = Image.open(p).convert("RGB").crop(BOX)
        im = im.resize((im.width * 560 // im.height, 560))
        d = ImageDraw.Draw(im); d.rectangle((0, 0, 260, 22), fill=(0, 0, 0)); d.text((6, 5), label, fill=(255, 255, 255))
        tiles.append(im)
    if len(tiles) == 3:
        sheet = Image.new("RGB", (sum(t.width for t in tiles) + 8, 560), (20, 20, 20))
        x = 0
        for t in tiles:
            sheet.paste(t, (x, 0)); x += t.width + 4
        sheet.save(E / f"sheet_{place}.png"); print("wrote", E / f"sheet_{place}.png", sheet.size)
