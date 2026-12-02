#!/usr/bin/env python3
"""Write probe mods that show chosen Faerun characters' portraits in an event window (head camera).

    uv run scripts/race_portrait_probe.py --config addons/faerun/config.toml <out_dir> [--per-race 1]

One probe mod per 5 characters (`<out_dir>/probe_race_bNN`, load each after the converted mod with
`claudespace/scripts/ck3_probe_shots.sh <mod> <shots dir> <probe dirs...>`), plus `<out_dir>/manifest.json`
(label, CK3 character id, race, source, hooks). Characters are picked from the same race decisions step `races`
makes: alive at the bookmark, adult, lowest id first. Event pattern from the library's `ck3portrait.probe`
(hidden `on_game_start_after_lobby` event -> `character_event` with five portrait slots).
Not run by the converter; the output never holds fanart or portraits, only ids.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from ck2ck3 import races as lib
from ck2ck3.config import Config
from ck2ck3.pdx import parse_file
from ck2ck3.port.common import fae_id
from ck2ck3.steps.cultures import read_ck2_cultures

SLOTS = ["left_portrait", "right_portrait", "lower_left_portrait", "lower_center_portrait", "lower_right_portrait"]
#: (label, predicate on (decision, signals)); first match wins per label
WANT = [
    ("elf (sun)", lambda d, s: d.race == "elf_sun" and not d.hooks),
    ("elf (moon)", lambda d, s: d.race == "elf_moon" and not d.hooks),
    ("drow", lambda d, s: d.race == "elf_drow" and not d.hooks),
    ("dwarf", lambda d, s: d.race == "dwarf" and not d.hooks),
    ("halfling", lambda d, s: d.race == "halfling" and not d.hooks),
    ("gnome", lambda d, s: d.race == "gnome" and not d.hooks),
    ("orc", lambda d, s: d.race == "orc" and not d.hooks),
    ("half-orc", lambda d, s: d.race == "half_orc" and not d.hooks),
    ("half-elf", lambda d, s: d.race == "half_elf" and not d.hooks),
    ("tiefling", lambda d, s: d.race == "tiefling" and not d.hooks),
    ("human (chondathan, culture ethnicity)", lambda d, s: d.race == "human_chondathan" and not d.dna and not d.hooks),
    ("human (illuskan, culture ethnicity)", lambda d, s: d.race == "human_illuskan" and not d.hooks),
    ("human (calishite, culture ethnicity)", lambda d, s: d.race == "human_calishite" and not d.hooks),
    ("lich", lambda d, s: "lich" in d.hooks),
    ("lich on race DNA", lambda d, s: "lich" in d.hooks and d.dna),
    ("vampire", lambda d, s: "vampire" in d.hooks),
]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", required=True)
    ap.add_argument("out")
    a = ap.parse_args()
    cfg = Config.load(a.config)
    rc = lib.read_config(cfg)
    tables = lib.load_tables(cfg)
    library = lib.library_races(rc)
    groups = read_ck2_cultures(cfg.ck2_mod)
    g_of_c = {c.id: g.id for g in groups for c in g.cultures}
    until = cfg.bookmark.year
    sigs, decs = lib.classify(sorted((cfg.ck2_mod / "history" / "characters").glob("*.txt")),
                              parse_file, g_of_c, tables, library, rc, until)
    picked = []
    for label, pred in WANT:
        for cid, d in sorted(decs.items(), key=lambda kv: int(kv[0]) if kv[0].isdigit() else 10**9):
            s = sigs[cid]
            alive = s.birth_year is not None and s.birth_year <= until - 20 and (s.death_year is None or s.death_year > until)
            if alive and pred(d, s):
                picked.append({"label": label, "id": fae_id(cid, cfg.prefix), "race": d.race, "source": d.source,
                               "hooks": list(d.hooks), "dna": d.dna, "culture": s.culture,
                               "sex": "female" if s.female else "male"})
                break
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "manifest.json").write_text(json.dumps(picked, indent=1), encoding="utf-8")
    bom = "﻿"
    for n, start in enumerate(range(0, len(picked), len(SLOTS)), 1):
        batch = picked[start:start + len(SLOTS)]
        d = out / f"probe_race_b{n:02d}"
        for sub in ("events", "common/on_action"):
            (d / sub).mkdir(parents=True, exist_ok=True)
        (d / "descriptor.mod").write_text(f'version="0.1.0"\ntags={{\n\t"Utilities"\n}}\nname="race probe b{n}"\n'
                                          'supported_version="1.*"\n', encoding="utf-8")
        ns = f"zrprobe{n}"
        portraits = "\n".join(f"\t{SLOTS[i]} = {{\n\t\tcharacter = character:{it['id']}\n\t\tcamera = camera_head\n"
                              f"\t\toutfit_tags = {{ no_headgear no_cloak }}\n\t}}" for i, it in enumerate(batch))
        (d / "events" / f"zz_race_probe_{n}.txt").write_text(bom + f"""namespace = {ns}

{ns}.1 = {{
	scope = none
	hidden = yes
	immediate = {{
		every_player = {{ trigger_event = {{ id = {ns}.2 }} }}
	}}
}}

{ns}.2 = {{
	type = character_event
	title = LOREM_IPSUM_TITLE
	desc = LOREM_IPSUM_DESCRIPTION
	theme = lighting_test
{portraits}
	option = {{ name = LOREM_IPSUM_TITLE }}
}}
""", encoding="utf-8")
        (d / "common/on_action" / f"zz_race_probe_{n}.txt").write_text(
            bom + f"on_game_start_after_lobby = {{\n\tevents = {{\n\t\t{ns}.1\n\t}}\n}}\n", encoding="utf-8")
    print(f"{len(picked)} characters -> {(len(picked) + 4) // 5} probe mods in {out}")
    for it in picked:
        print(f"  {it['label']:42} {it['id']:10} {it['race']} {it['source']} hooks={it['hooks']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
