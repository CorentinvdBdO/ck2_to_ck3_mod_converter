"""Step ``races``: the race library -> ethnicities, hook modifiers and per-character DNA.

`docs/step_races.md`. Needs `[races] library = "<ck3_fantasy_assets>"` in the config (skipped
otherwise). Runs after `traits` (hook traits resolve to live ids) and before `characters`
(which writes `dna = <key>` for each character given DNA here, via ``ctx.data["races"]``).
"""

from __future__ import annotations

import collections
import tempfile
from pathlib import Path

from .. import races as lib
from ..context import Context, StepResult
from ..port.common import fae_id
from ..port.evidence import write_csv
from ..port.tables import load_tables
from .characters import _adopt_trait_set
from .cultures import culture_id, read_ck2_cultures

DESCRIPTION = "race library: ethnicities, hook portrait modifiers, per-character DNA"
OUTPUTS: tuple[str, ...] = (
    "common/dna_data",
    "common/ethnicities/{prefix}_races.txt",
    "gfx/portraits/trait_portrait_modifiers/{prefix}_races.txt",
    "gfx/portraits/portrait_modifiers/{prefix}_race_accessories.txt",
    "gfx/portraits/portrait_modifiers/{prefix}_race_ageing.txt",
)

CHUNK = 1500  # DNA entries per `common/dna_data` file
STATUS_EVIDENCE = "docs/evidence/race_wiring/race_status.csv"
DECISION_EVIDENCE = "docs/evidence/race_wiring/character_races.csv"


def run(ctx: Context) -> StepResult:
    rc = lib.read_config(ctx.config)
    if not rc.enabled:
        return StepResult(summary="no [races] library configured", skipped=True)
    prefix = ctx.config.prefix
    tables = lib.load_tables(ctx.config)
    library = lib.library_races(rc)
    bad = sorted(
        {r for r in [*tables.group_race.values(), *(t.race for t in tables.trait_race.values())] if r not in library}
    )
    if bad:
        raise lib.LibraryError(f"overrides name race ids the library lacks: {bad}")

    groups = read_ck2_cultures(ctx.config.ck2_mod)
    group_of_culture = {c.id: g.id for g in groups for c in g.cultures}
    until = ctx.config.bookmark.year

    signals, decisions = lib.classify(
        sorted(ctx.ck2("history", "characters").glob("*.txt")),
        ctx.parse_path, group_of_culture, tables, library, rc, until,
    )

    items = [
        {
            "key": fae_id(cid, prefix),
            "race": d.race,
            "sex": "female" if signals[cid].female else "male",
            "age": lib.dna_age(signals[cid], until),
            "seed": lib.dna_seed(cid),
        }
        for cid, d in decisions.items()
        if d.dna and d.race
    ]
    reply = lib.bridge(rc, items)["items"] if items else {}
    ctx.info(f"{len(items)} characters get DNA of {len(decisions)}")

    keys = list(reply)
    for n, start in enumerate(range(0, len(keys), CHUNK), 1):
        text = "\n".join(reply[k]["dna_data"] for k in keys[start : start + CHUNK])
        ctx.write_text(f"common/dna_data/{prefix}_races_{n:02d}.txt", text)
    acc = lib.accessory_modifiers(prefix, [(k, reply[k]) for k in keys])
    if acc:
        ctx.write_text(f"gfx/portraits/portrait_modifiers/{prefix}_race_accessories.txt", acc)

    dna_by_race_keys: dict[str, list[str]] = collections.defaultdict(list)
    for cid, d in decisions.items():
        key = fae_id(cid, prefix)
        if d.dna and d.race and key in reply:
            dna_by_race_keys[d.race].append(key)
    cultures_of_group: dict[str, list[str]] = {g.id: [culture_id(c) for c in g.cultures] for g in groups}
    selectors = lib.age_selectors(dna_by_race_keys, tables, library, cultures_of_group)
    with tempfile.TemporaryDirectory() as tmp:
        emitted = lib.emit_library(rc, Path(tmp), prefix, selectors)
    if emitted["ageing"]:
        ctx.write_text(f"gfx/portraits/portrait_modifiers/{prefix}_race_ageing.txt", emitted["ageing"])
        ctx.info(f"age scaling for {sorted(selectors)}")
    ctx.write_text(f"common/ethnicities/{prefix}_races.txt", emitted["ethnicities"])

    port_tables = load_tables()
    _adopt_trait_set(ctx, port_tables)
    live: dict[str, list[str]] = collections.defaultdict(list)
    for ck2_trait, hook in sorted(tables.hook_of_trait.items()):
        ck3 = port_tables.trait(ck2_trait)
        if ck3 and ck3 not in live[hook]:
            live[hook].append(ck3)
    mods, dropped = lib.retarget_hook_traits(emitted["trait_modifiers"], prefix, live)
    # the library emits an empty race-trait block when no race names a trait: not a valid shape to ship
    mods = mods.replace(f"{prefix}_race_portraits = {{\n}}\n\n", "")
    for hook in dropped:
        ctx.info(f"hook {hook!r}: no CK2 trait maps to it (overrides/library_hook_of_trait.csv); modifier not emitted")
    ctx.write_text(f"gfx/portraits/trait_portrait_modifiers/{prefix}_races.txt", mods)

    by_race = collections.Counter(d.race or "-" for d in decisions.values())
    dna_by_race = collections.Counter(d.race for d in decisions.values() if d.dna)
    cultures_by_race = collections.Counter(r for r in tables.group_race.values())
    write_csv(
        ctx,
        STATUS_EVIDENCE,
        ("library_race", "status", "group", "culture_groups", "characters", "with_dna"),
        [
            (rid, m["status"], m["group"], cultures_by_race.get(rid, 0), by_race.get(rid, 0), dna_by_race.get(rid, 0))
            for rid, m in sorted(library.items())
        ],
    )
    write_csv(
        ctx,
        DECISION_EVIDENCE,
        ("source", "characters"),
        sorted(collections.Counter(d.source.split(":")[0] if d.source != "none" else "none" for d in decisions.values()).items()),
    )
    ctx.data["races"] = {
        "dna_keys": {k: k for k in keys},
        "hooks": {h: list(v) for h, v in live.items()},
        "name_loc": {lib.ethnicity_id(prefix, rid): m["name"] for rid, m in library.items()},
    }
    flagged = sorted(r for r, m in library.items() if m["status"] != "ok" and (by_race.get(r) or cultures_by_race.get(r)))
    return StepResult(
        summary=(
            f"{len(keys)} DNA entries, {len(library)} library ethnicities, hooks {sorted(live)}; "
            f"approximate/placeholder in use: {', '.join(flagged)}"
        ),
        counts={"characters": len(decisions), "dna": len(keys), "hooks": len(live)},
    )
