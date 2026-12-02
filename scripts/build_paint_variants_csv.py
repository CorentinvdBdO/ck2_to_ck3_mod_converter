#!/usr/bin/env python
"""mappings/terrain_paint_variants.csv: per CK3 terrain key, the non-regional
vanilla materials that appear in that key's own interior beyond the base mix.

Source: docs/evidence/paint_edges/vanilla_materials_by_terrain.csv
(scripts/measure_vanilla_paint_blend.py). Kept: non-regional, not `debug`, not
already a material of the key's row in mappings/terrain_paint.csv, share of the
non-regional renormalised ranking >= MIN_SHARE, at most TOP per key, ordered by
share. Used by ck2ck3.map.paint_edges to vary the mix across a class interior
(docs/step_map_paint.md section 11). Deterministic; `--check` compares.
"""
import csv, re, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
MIN_SHARE, TOP = 0.5, 8
# same families as scripts/propose_paint_tertiary.py (kept in step by hand): a
# variant must be of the SAME family as the class's primary, or a snowy mountain
# texture lands in a plains interior (vanilla's cross-family shares there are
# boundary/geography confounds, docs/step_map_paint.md section 10.4).
FAMILIES = [("farmland", ("farm",)), ("snow & ice", ("snow", "ice", "glacier")), ("mountain", ("mountain",)),
    ("hills", ("hills",)), ("forest & jungle", ("forest", "jungle", "woods")),
    ("wetlands", ("wetlands", "mud", "floodplain", "marsh")), ("beach & cliff", ("beach", "coastline")),
    ("desert & drylands", ("desert", "dryland", "oasis")), ("steppe", ("steppe",)),
    ("plains & lowlands", ("plains", "lowland", "grass", "soil", "dirt"))]
def family(n):
    for f, ks in FAMILIES:
        if any(k in n for k in ks): return f
    return "other"
mix = {}; prim = {}
for r in csv.DictReader(l for l in open(ROOT/"mappings/terrain_paint.csv") if not l.startswith("#")):
    prim[r["ck3_terrain"]] = r["primary_material"]
    mix[r["ck3_terrain"]] = {r[c] for c in ("primary_material","secondary_material","tertiary_material") if r[c]}
own = {}   # (key, material) -> in-key share
for r in csv.DictReader(open(ROOT/"docs/evidence/paint_edges/vanilla_materials_by_terrain.csv")):
    if r["regional"] == "0":
        own[(r["ck3_terrain"], r["material"])] = float(r["share_nonregional_renormalised"] or 0)
glob = {}  # material -> vanilla land coverage pct (whole map)
for r in csv.DictReader(open(ROOT/"docs/evidence/report_map_paint/material_share.csv")):
    if r["vanilla_regional"] == "0":
        glob[r["material"]] = float(r["vanilla_coverage_pct"])
GLOBAL_MIN = 0.0
sys.path.insert(0, str(ROOT / "src"))
from ck2ck3.map.terrain_paint import material_ordinals
GAME = Path("/home/cvdbdo/git/paradox/ck3/claudespace/game_files")
REG = re.compile(r"^(gen_|medi_|northern_|india_|central_|tropical)")
ords = [m for m, o in sorted(material_ordinals(GAME / "gfx/map/terrain/materials.settings").items(), key=lambda t: t[1])
        if o > 5 and not REG.match(m)]
# vanilla's own generic regional base layers per ground type (56 % of vanilla's land
# coverage, docs/step_map_paint.md section 10.4). `assumed` choice (temperate
# `central`/`northern` for temperate classes, the matching zone elsewhere); it only
# ever fills the variant pool, never a class's primary. Revisit after a render.
REGIONAL = {
 "plains": ["gen_central_lowlands", "gen_central_lowlands_02", "gen_central_lowlands_03", "gen_northern_lowlands"],
 "farmlands": ["gen_central_lowlands_02", "gen_central_lowlands_03", "gen_central_lowlands"],
 "floodplains": ["gen_central_lowlands_03", "gen_tropical_lowlands_02"],
 "hills": ["gen_central_hills", "gen_northern_hills", "gen_mediterranean_hills"],
 "terraced_hills": ["gen_central_hills", "gen_mediterranean_hills"],
 "mountains": ["gen_central_mountain", "gen_northern_mountain", "gen_central_mountain_transition"],
 "steppe": ["gen_steppe_lowlands", "gen_steppe_lowlands_02", "gen_steppe_lowlands_03", "gen_steppe_hills"],
 "forest": ["gen_central_base", "gen_northern_base", "gen_central_lowlands_02"],
 "taiga": ["gen_northern_base", "gen_northern_lowlands_02", "gen_northern_hills"],
 "jungle": ["gen_tropical_base", "gen_tropical_lowlands", "gen_tropical_lowlands_02", "gen_tropical_hills"],
 "wetlands": ["gen_central_lowlands_03", "gen_tropical_lowlands_03"],
 "desert": ["gen_desert_lowlands", "gen_desert_lowlands_02", "gen_desert_base"],
 "desert_mountains": ["gen_desert_mountain", "gen_desert_hills"],
 "drylands": ["gen_drylands_lowlands", "gen_drylands_lowlands_02", "gen_drylands_lowlands_03"],
}
allm = set(material_ordinals(GAME / "gfx/map/terrain/materials.settings"))
out = []; seen = {}
for k, ms in REGIONAL.items():
    for m in ms:
        assert m in allm, m
        out.append((k, m, "0.00", "regional")); seen[k] = seen.get(k, 0) + 1
for k in sorted(mix):
    k_ = k
    fam = family(prim[k])
    cands = []
    for m in ords:
        g = glob.get(m, 0.0)
        if (k, m) in {("jungle", "forest_pine_01"), ("taiga", "forest_jungle_01")}: continue
        if m == "debug" or m in mix[k] or family(m) != fam: continue
        sh = own.get((k, m), 0.0)
        if sh >= MIN_SHARE: cands.append((0, -sh, m, sh))
        elif g >= GLOBAL_MIN: cands.append((1, -g, m, g))
    cands.sort()
    for src, _, m, v in cands[:max(0, TOP - seen.get(k, 0))]:
        out.append((k, m, f"{v:.2f}", "in-key" if src == 0 else "global")); seen[k] = seen.get(k, 0) + 1
text = "# generated by scripts/build_paint_variants_csv.py; do not hand-edit\nck3_terrain,material,vanilla_share_pct,basis\n" + "".join(",".join(r)+"\n" for r in out)
p = ROOT/"mappings/terrain_paint_variants.csv"
if "--check" in sys.argv:
    sys.exit(0 if p.exists() and p.read_text()==text else 1)
p.write_text(text); print(len(out), "rows,", len(seen), "terrain keys")
