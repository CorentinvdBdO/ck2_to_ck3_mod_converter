#!/usr/bin/env python3
"""One-shot, idempotent: rewrite `mappings/vanilla_traits.csv` for the 2026-12-01 rule.

User decision (docs/DECISIONS.md 2026-12-01): a CK2 vanilla trait with no exact
CK3 equivalent maps to its NEAREST vanilla CK3 trait. This script

* renames every `approx` status to `nearest`;
* turns the seven `drop` rows into `nearest` rows with a chosen CK3 trait
  (the choice and its rationale are the `NEAREST` table below, the audit trail);
* repoints `scholar` at `erudite` (CK3 1.21 removed `scholar`; the game's own
  `common/traits/trait_conversion.lookup:22` says `scholar = erudite`).

Comment lines and every other row are copied byte for byte.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

PATH = Path(__file__).resolve().parents[1] / "mappings" / "vanilla_traits.csv"

#: ck2 trait -> (nearest CK3 trait, rationale)
NEAREST = {
    "cavalry_leader": (
        "open_terrain_expert",
        "CK2 +20% cavalry command; CK3 has no per-unit commander traits, open_terrain_expert is the nearest (cavalry fights best on open ground)",
    ),
    "heavy_infantry_leader": (
        "unyielding_defender",
        "CK2 +20% heavy-infantry command; no per-unit traits in CK3, unyielding_defender (holding the line) is the nearest heavy-troop niche",
    ),
    "light_foot_leader": (
        "rough_terrain_expert",
        "CK2 +20% light-infantry command; no per-unit traits in CK3, rough_terrain_expert is the nearest (skirmishers favour broken ground)",
    ),
    "experimenter": (
        "logistician",
        "CK2 commander trait with only a small centre-of-line bonus; logistician is the nearest generic CK3 commander competence",
    ),
    "crusader": (
        "faith_warrior",
        "CK2 crusader = fought a crusade (martial 2, combat rating +10); CK3 faith_warrior is the fame trait for fighting for the faith",
    ),
    "envious": (
        "greedy",
        "CK2 envious vice (covetous, intrigue +2, liege_opinion -15); CK3 has no envy, greedy is the nearest covetous vice",
    ),
    "stressed": (
        "depressed_1",
        "CK2 stressed health trait (-health, -stewardship, -intrigue); CK3 stress is a value, depressed_1 is the acquired mental-health trait stress produces",
    ),
}
SCHOLAR = (
    'scholar,erudite,exact,"same concept; CK3 1.21 renamed scholar to erudite '
    "(game/common/traits/trait_conversion.lookup:22, `scholar = erudite`)\""
)


def main() -> None:
    out = []
    for line in PATH.read_text(encoding="utf-8").split("\n"):
        if line.startswith("#") or not line or line.startswith("ck2_trait,"):
            out.append(line)
            continue
        key = line.split(",", 1)[0]
        if key in NEAREST:
            ck3, note = NEAREST[key]
            out.append(f'{key},{ck3},nearest,"{note}"')
        elif key == "scholar":
            out.append(SCHOLAR)
        else:
            out.append(re.sub(r"^([^,]+,[^,]*),approx,", r"\1,nearest,", line))
    PATH.write_text("\n".join(out), encoding="utf-8")
    print(f"rewrote {PATH}")


if __name__ == "__main__":
    sys.exit(main())
