#!/usr/bin/env python3
"""Audit every doctrine, tenet and faith-government id step `religions` can emit
against the CK3 1.21 install (`MISSES: 0` expected), and a generated mod.

Part 1 (always), the ids the converter *can* emit:

  * every doctrine in `PAGANISM_DEFAULTS`, every literal `decide_doctrines`
    returns, the two special doctrines and the Christian one exist in
    `common/religion/doctrine_types`, and a mandatory-group doctrine really
    belongs to the group it is filed under (`doctrine_group_type`);
  * `DEFAULT_TENETS`, `TENET_OF_FLAG` and `overrides/faith_tenets.csv` ids exist
    in `common/religion/tenet_types`;
  * `ECCLESIASTICAL_GOVERNMENT` is a government of the install;
  * every `ecclesiastical_religions.csv` row has a valid `christian_faith`.

Part 2 (`--mod DIR`), the files actually written under `common/religion`:

  * each faith's own + its religion's doctrines exist, none merely repeats the
    religion's own (a different doctrine of the same group is a legal override,
    `faith_types/_faith_types.info`), all 27 mandatory groups are covered exactly once;
  * each faith has at most FAITH_CORE_TENETS_CAP tenets and every one exists;
  * `theocracy_government_type` is an install government, appears exactly on
    the faiths of `ecclesiastical_religions.csv`, and such a faith never has
    `doctrine_theocracy_lay_clergy` (`theocratic_lay_clergy_trigger`, which
    both theocratic governments' `can_get_government` call, would reject every
    holder the history gives it);
  * `special_doctrine_is_christian_faith` appears exactly on the rows marked
    `christian_faith = yes`.

    uv run scripts/check_religion_doctrines.py [--config addons/faerun/config.toml] [--mod DIR]

Exit 1 on any miss.
"""

from __future__ import annotations

import argparse
import csv
import inspect
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "src"))

from ck2ck3 import layers  # noqa: E402
from ck2ck3.config import Config  # noqa: E402
from ck2ck3.pdx import Block, parse_file  # noqa: E402
from ck2ck3.steps import religions as rel  # noqa: E402
from ck2ck3.titles import tables  # noqa: E402

GAME = next(
    (p / "claudespace" / "game_files" for p in REPO.parents
     if (p / "claudespace" / "game_files").exists()),
    REPO.parent / "claudespace" / "game_files",
)
LAY_CLERGY = "doctrine_theocracy_lay_clergy"
CORE_TENETS_CAP = 3  # common/defines/00_defines.txt:918 FAITH_CORE_TENETS_CAP

TOP = re.compile(r"^([A-Za-z0-9_]+)\s*=\s*\{", re.M)
DOCTRINE_LITERAL = re.compile(r'"((?:doctrine|special_doctrine|unreformed)[a-z0-9_]*|pagan_hostility_doctrine)"')


def read(p: Path) -> str:
    return p.read_text(encoding="utf-8-sig", errors="replace")


def doctrine_groups(root: Path) -> dict[str, str]:
    """doctrine id -> doctrine_group_type, from `doctrine_types/*.txt`."""
    out: dict[str, str] = {}
    for f in sorted((root / "common/religion/doctrine_types").glob("*.txt")):
        block = parse_file(f)
        for node in block.entries:
            key = getattr(node, "key", None)
            value = getattr(node, "value", None)
            if key and isinstance(value, Block):
                group = value.get("doctrine_group_type")
                if group is not None:
                    out[key] = str(group)
    return out


def top_keys(folder: Path) -> set[str]:
    out: set[str] = set()
    for f in sorted(folder.rglob("*.txt")):
        out.update(TOP.findall(read(f)))
    return out


def bare_items(value: object) -> list[str]:
    """Bare tokens of a `{ a b c }` block (the parser keeps them as keyless items)."""
    if not isinstance(value, Block):
        return []
    out = [str(e.value) for e in value.entries if type(e).__name__ == "Item"]
    return out


def emitted_doctrines() -> set[str]:
    src = inspect.getsource(rel)
    found = set(DOCTRINE_LITERAL.findall(src))
    found |= set(rel.PAGANISM_DEFAULTS.values())
    found.add(rel.CHRISTIAN_FAITH_DOCTRINE)
    groups = set(rel.PAGANISM_DEFAULTS) | {"doctrine", "doctrines"}
    return {d for d in found if d not in groups and not d.endswith("_")}


def part1(game: Path, cfg_misses: list[str]) -> None:
    groups = doctrine_groups(game)
    for d in sorted(emitted_doctrines()):
        if d not in groups:
            cfg_misses.append(f"doctrine {d}: not in doctrine_types")
    for group, d in rel.PAGANISM_DEFAULTS.items():
        if groups.get(d) not in (None, group):
            cfg_misses.append(f"doctrine {d}: group is {groups[d]}, filed under {group}")
    tenets = top_keys(game / "common/religion/tenet_types")
    wanted = set(rel.DEFAULT_TENETS) | {t for _, t in rel.TENET_OF_FLAG}
    overrides_csv = layers.path("overrides/faith_tenets.csv")
    if overrides_csv.exists():
        with overrides_csv.open(newline="", encoding="utf-8") as fh:
            lines = (ln for ln in fh if ln.strip() and not ln.lstrip().startswith("#"))
            for row in csv.DictReader(lines):
                wanted |= {(row.get(f"tenet_{n}") or "").strip() for n in (1, 2, 3)} - {""}
    for t in sorted(wanted):
        if t not in tenets:
            cfg_misses.append(f"tenet {t}: not in tenet_types")
    govs = top_keys(game / "common/governments")
    if rel.ECCLESIASTICAL_GOVERNMENT not in govs:
        cfg_misses.append(f"government {rel.ECCLESIASTICAL_GOVERNMENT}: not in common/governments")
    csv_path = layers.path("overrides/ecclesiastical_religions.csv")
    with csv_path.open(newline="", encoding="utf-8") as fh:
        lines = (ln for ln in fh if ln.strip() and not ln.lstrip().startswith("#"))
        for row in csv.DictReader(lines):
            if (row.get("christian_faith") or "").strip().lower() not in ("yes", "no"):
                cfg_misses.append(f"ecclesiastical_religions.csv {row['ck2_religion']}: christian_faith must be yes/no")
    print(f"part 1: {len(emitted_doctrines())} doctrines, {len(wanted)} tenets, "
          f"{len(tables.load_ecclesiastical_rows(csv_path))} ecclesiastical rows checked")


def religion_blocks(mod: Path) -> tuple[dict[str, Block], dict[str, Block]]:
    religions: dict[str, Block] = {}
    faiths: dict[str, Block] = {}
    for f in sorted((mod / "common/religion/religion_types").glob("*.txt")):
        for node in parse_file(f).entries:
            if getattr(node, "key", None) and isinstance(node.value, Block):
                religions[node.key] = node.value
    for f in sorted((mod / "common/religion/faith_types").glob("*.txt")):
        for node in parse_file(f).entries:
            if getattr(node, "key", None) and isinstance(node.value, Block):
                faiths[node.key] = node.value
    return religions, faiths


def religion_doctrines(block: Block) -> list[str]:
    return [str(n.value) for n in block.entries
            if getattr(n, "key", None) == "doctrine" and not isinstance(n.value, Block)]


def part2(mod: Path, game: Path, misses: list[str]) -> None:
    groups = doctrine_groups(game)
    tenets = top_keys(game / "common/religion/tenet_types")
    govs = top_keys(game / "common/governments")
    ecc = tables.load_ecclesiastical_rows(layers.path("overrides/ecclesiastical_religions.csv"))
    mandatory = set(rel.PAGANISM_DEFAULTS)
    religions, faiths = religion_blocks(mod)
    n_ecc = n_christian = 0
    for fid, fb in sorted(faiths.items()):
        details = fb.get("faith_details")
        religion_key = str(details.get("religion")) if isinstance(details, Block) else ""
        rb = religions.get(religion_key)
        if rb is None:
            misses.append(f"faith {fid}: religion {religion_key!r} not written")
            continue
        rdocs = religion_doctrines(rb)
        fdocs = bare_items(fb.get("doctrines"))
        rgroups = {groups.get(d) for d in rdocs}
        filled: dict[str, list[str]] = {}
        for d in fdocs:
            if d not in groups:
                misses.append(f"faith {fid}: doctrine {d} not in doctrine_types")
                continue
            if d in rdocs:
                misses.append(f"faith {fid}: {d} repeats the religion's own doctrine")
        for d in rdocs + fdocs:
            if d not in groups:
                if d in rdocs:
                    misses.append(f"religion {religion_key}: doctrine {d} not in doctrine_types")
                continue
            filled.setdefault(groups[d], []).append(d)
        # a faith doctrine in the same group as a religion one overrides it
        for g in mandatory:
            picks = [d for d in fdocs if groups.get(d) == g] or [d for d in rdocs if groups.get(d) == g]
            if len(picks) != 1:
                misses.append(f"faith {fid}: mandatory group {g} has {len(picks)} picks {picks}")
        ftenets = bare_items(fb.get("tenets"))
        if len(ftenets) > CORE_TENETS_CAP:
            misses.append(f"faith {fid}: {len(ftenets)} tenets > FAITH_CORE_TENETS_CAP {CORE_TENETS_CAP}")
        for t in ftenets:
            if t not in tenets:
                misses.append(f"faith {fid}: tenet {t} not in tenet_types")
        gov = details.get("theocracy_government_type") if isinstance(details, Block) else None
        if gov is not None and str(gov) not in govs:
            misses.append(f"faith {fid}: theocracy_government_type {gov} not a government")
        is_ecc = str(gov) == rel.ECCLESIASTICAL_GOVERNMENT
        if is_ecc != (fid in ecc):
            misses.append(f"faith {fid}: ecclesiastical field {is_ecc} but csv row {fid in ecc}")
        theo = [d for d in fdocs if groups.get(d) == "doctrine_theocracy"] or \
               [d for d in rdocs if groups.get(d) == "doctrine_theocracy"]
        if is_ecc and LAY_CLERGY in theo:
            misses.append(f"faith {fid}: ecclesiastical with {LAY_CLERGY}")
        has_christian = rel.CHRISTIAN_FAITH_DOCTRINE in fdocs + rdocs
        if has_christian != ecc.get(fid, False):
            misses.append(f"faith {fid}: christian doctrine {has_christian} but csv says {ecc.get(fid, False)}")
        n_ecc += is_ecc
        n_christian += has_christian
    print(f"part 2: {len(faiths)} faiths in {len(religions)} religions; "
          f"{n_ecc} ecclesiastical, {n_christian} Christian-flagged")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default=str(REPO / "addons/faerun/config.toml"))
    ap.add_argument("--mod", type=Path)
    ap.add_argument("--game", type=Path, default=GAME)
    args = ap.parse_args()
    cfg = Config.load(Path(args.config))
    game = args.game / "game" if (args.game / "game").is_dir() else args.game
    misses: list[str] = []
    part1(game, misses)
    if args.mod:
        part2(args.mod, game, misses)
    for m in misses:
        print("MISS", m)
    print(f"MISSES: {len(misses)}")
    return 1 if misses else 0


if __name__ == "__main__":
    sys.exit(main())
