#!/usr/bin/env python
"""before | after | vanilla sheets + colour table for lane terrain-fidelity-2.
Reads docs/evidence/terrain_fidelity_2/{base_summer,before_summer,final,vanilla,vanilla_z4}; writes
sheet_{thay,spine,lowland_z1,lowland_z4}.png and colour.md there."""
import subprocess, sys
from pathlib import Path
from PIL import Image, ImageDraw
D = Path(__file__).resolve().parents[1] / "docs/evidence/terrain_fidelity_2"
SITES = {
    "thay": (D/"base_summer/faerun_ck2_to_ck3_converted_thay.png", D/"final/faerun_tf2_build2_thay.png", D/"vanilla/vanilla_probe_base_van_caucasus.png", "vanilla Caucasus"),
    "spine": (D/"before_summer/faerun_ck2_to_ck3_converted_spine.png", D/"final/faerun_tf2_build2_spine.png", D/"vanilla/vanilla_probe_base_van_alps.png", "vanilla Alps"),
    "lowland_z1": (D/"base_summer/faerun_ck2_to_ck3_converted_lowland.png", D/"final/faerun_tf2_build2_lowland.png", D/"vanilla/vanilla_probe_base_van_orleans.png", "vanilla Orleans"),
    "lowland_z4": (None, D/"final/faerun_tf2_build2_lowland_z4.png", D/"vanilla_z4/vanilla_probe_base_van_orleans.png", "vanilla Orleans z4"),
}
BOX = (35, 66, 1405, 935)
rows = []
for name, (b, a, v, vl) in SITES.items():
    panels = [(b, "before (build 30)"), (a, "after (this lane)"), (v, vl)]
    panels = [(p, l) for p, l in panels if p is not None and Path(p).exists()]
    if not panels: continue
    ims = [Image.open(p).convert("RGB").crop(BOX).resize((720, 457)) for p, _ in panels]
    sheet = Image.new("RGB", (720 * len(ims), 457))
    for i, (im, (_, l)) in enumerate(zip(ims, panels)):
        d = ImageDraw.Draw(im); d.rectangle((0, 0, 260, 18), fill=(0, 0, 0)); d.text((4, 3), l, fill=(255, 255, 255))
        sheet.paste(im, (i * 720, 0))
    sheet.save(D / f"sheet_{name}.png")
    for p, l in panels:
        out = subprocess.run([sys.executable, str(Path(__file__).parent / "screenshot_land_rgb.py"), str(p)], capture_output=True, text=True).stdout.strip()
        rows.append(f"| {name} | {l} | `{out.split(': ',1)[1]}` |")
(D / "colour.md").write_text("# Mean RGB of the map viewport (sea excluded), `scripts/screenshot_land_rgb.py`\n\n| site | panel | measurement |\n|---|---|---|\n" + "\n".join(rows) + "\n")
print("\n".join(rows))
