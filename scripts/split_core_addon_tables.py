#!/usr/bin/env python3
"""Split the pre-add-on `mappings/` and `overrides/` tables into core and Faerun rows.

Lane `core-addon-split` (docs/architecture_core_addon.md). One-off, kept so the
split is reproducible and every rule is written down. It reads the tables as
they were at the base commit (`--src`, default: the repo's own `mappings/` and
`overrides/`), and writes

* the **core** rows back to `mappings/<name>` / `overrides/<name>` (same
  comment block and header, rows in the original order);
* the **add-on** rows to `addons/faerun/mappings/<name>` / `.../overrides/<name>`.

A row is a Faerun row when the table's rule says so: its key is not in the CK2
vanilla install (`--ck2-game`) for the tables that map *CK2 vanilla* content
(nicknames, governments, graphical cultures), or its note names Faerun for the
tables whose keys are engine vocabulary. Whole-file moves (survey outputs of a
Faerun run: `loc_key_renames_*`, `trait_ck2_to_ck3`, ...) are `git mv`s done by
the lane, not by this script.

After writing it re-reads both halves through `ck2ck3.layers.merge_tables` and
asserts the merged table has exactly the original rows (as a multiset).

    uv run scripts/split_core_addon_tables.py [--dry-run]
"""

from __future__ import annotations

import argparse
import csv
import io
import re
import sys
from collections import Counter
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "src"))

from ck2ck3 import layers  # noqa: E402

ADDON = REPO / "addons" / "faerun"
DEFAULT_CK2 = Path.home() / ".local/share/Steam/steamapps/common/Crusader Kings II"


def vanilla_words(ck2: Path, subdirs: tuple[str, ...], pattern: str) -> set[str]:
    rx = re.compile(pattern)
    out: set[str] = set()
    for sub in subdirs:
        for f in sorted((ck2 / "common" / sub).glob("*.txt")):
            out.update(rx.findall(f.read_text(encoding="latin-1")))
    return out


def toplevel_keys(ck2: Path, sub: str) -> set[str]:
    """`name = {` at column 0 of every `common/<sub>/*.txt`."""
    return vanilla_words(ck2, (sub,), r"(?m)^([A-Za-z0-9_\.\-']+)\s*=\s*\{")


def split_lines(path: Path) -> tuple[list[str], str, list[str]]:
    """``(comment lines, header line, data lines)``; refuses multi-line fields."""
    comments: list[str] = []
    data: list[str] = []
    for line in path.read_text(encoding="utf-8").splitlines(keepends=True):
        if not line.strip():
            continue
        (comments if line.lstrip().startswith("#") else data).append(line)
    header, rows = data[0], data[1:]
    parsed = list(csv.reader(io.StringIO("".join(rows))))
    if len(parsed) != len(rows):
        raise SystemExit(f"{path}: multi-line CSV fields, split by hand")
    return comments, header, rows


def write(path: Path, comments: list[str], header: str, rows: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(comments) + header + "".join(rows), encoding="utf-8")


def rule_note_starts(word: str):
    return lambda r: (r.get("note") or "").lstrip().lower().startswith(word)


def rule_note_has(*words: str):
    return lambda r: any(w in (r.get("note") or "") for w in words)


def build_rules(ck2: Path):
    vanilla_nick = toplevel_keys(ck2, "nicknames")
    vanilla_gov = vanilla_words(ck2, ("governments",), r"\b([a-z_]+_government)\b")
    vanilla_gfx = vanilla_words(
        ck2, ("graphicalculturetypes", "cultures", "religions"), r"\b([a-z_]+gfx)\b"
    )
    faerun_custom = lambda r: (r.get("note") or "").startswith(  # noqa: E731
        ("Faerûn custom", "Faerun custom")
    )
    return {
        # engine vocabulary: only the mod's own scripted triggers/effects go
        "mappings/triggers.csv": faerun_custom,
        "mappings/effects.csv": faerun_custom,
        # Faerun-only death reasons / modifiers say so in their note
        "mappings/death_reasons.csv": rule_note_starts("faerun"),
        "mappings/modifiers.csv": rule_note_starts("faerun"),
        # CK2 vanilla nicknames stay generic; the mod's own are the add-on's
        "mappings/nicknames.csv": lambda r: r["ck2_nickname"] not in vanilla_nick,
        "mappings/government_map.csv": lambda r: r["ck2_government"] not in vanilla_gov,
        # the mod's invented religion/culture ids and opinion keys
        "mappings/opinion_modifier_map.csv": lambda r: (
            "fae_" in (r.get("ck3_modifier_key") or "")
            or "Faerun" in (r.get("note") or "")
        ),
        # categories CK2 vanilla's terrain.txt does not declare
        "mappings/terrain_history_overrides.csv": lambda r: r["ck2_terrain"]
        in {"coastal", "arctic", "glacier", "subterranean", "pti"},
        "overrides/gfx_of_culture_group.csv": lambda r: r["ck2_graphical_culture"]
        not in vanilla_gfx,
        # Faerun's own lake / river provinces (CK2 province ids)
        "overrides/lake_to_land.csv": lambda r: True,
        "overrides/river_valleys.csv": lambda r: True,
    }


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--ck2-game", type=Path, default=DEFAULT_CK2)
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    rules = build_rules(args.ck2_game)
    for rel, is_addon in rules.items():
        src = REPO / rel
        if (ADDON / rel).exists() and not args.dry_run:
            raise SystemExit(f"{ADDON / rel} exists: already split (one-off script)")
        comments, header, rows = split_lines(src)
        cols = next(csv.reader([header]))
        core_rows: list[str] = []
        addon_rows: list[str] = []
        for line in rows:
            rec = dict(zip(cols, next(csv.reader([line]))))
            (addon_rows if is_addon(rec) else core_rows).append(line)
        print(f"{rel}: {len(core_rows)} core / {len(addon_rows)} add-on")
        if args.dry_run:
            continue
        write(src, comments, header, core_rows)
        write(ADDON / rel, [], header, addon_rows)
        # verify: merge == original multiset
        merged = layers.merge_tables(rel, [src, ADDON / rel])
        got = Counter(tuple(r) for r in csv.reader(
            io.StringIO("".join(l for l in merged.splitlines(keepends=True)
                                if not l.startswith("#")))))
        want = Counter(tuple(r) for r in csv.reader(io.StringIO(header + "".join(rows))))
        # the key-replace rule may legitimately drop nothing here: keys are disjoint
        if got != want:
            raise SystemExit(f"{rel}: merged table differs from the original")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
