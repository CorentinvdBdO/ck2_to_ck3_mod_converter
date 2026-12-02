"""Race signals of a CK2 character -> race-library ids, and the bridge to the library.

The race library (`ck3_fantasy_assets`, `docs/races_mapping.md` there) turns a race id
into a CK3 ethnicity, a portrait trait modifier and per-character DNA. This module is
the converter side of that contract and stays mod-agnostic: every Faerun row lives in
the add-on's `overrides/library_*.csv`, the library path in `[races] library`.

Three tables (human input, layered core + add-on):

* ``library_race_of_culture_group.csv``  CK2 culture group -> library race id
* ``library_race_of_trait.csv``          CK2 trait (``creature_elf``) -> library race id
* ``library_hook_of_trait.csv``          CK2 trait (``lich``) -> library hook (``lich``)

Resolution of one character (:func:`resolve_race`), first match wins:

1. a race trait in ``library_race_of_trait.csv``; when its row says ``refine`` and the
   culture group's library race belongs to the same library *group* (an ``elf`` trait in
   a drow culture), the culture's more specific race replaces it;
2. the culture group's library race;
3. nothing: the engine draws the look from the culture's ethnicity.

A character gets a ``dna_data`` entry when its race is not a ``human`` library race, or
(``[races] dna_for_humans``) always. Hooks (lich, vampire...) are NOT baked into the DNA:
they are trait-gated portrait modifiers layered on top in game (user decision
2026-12-01), so a character who becomes a vampire later changes look too.
"""

from __future__ import annotations

import json
import subprocess
import zlib
from dataclasses import dataclass, field
from pathlib import Path

from . import overrides
from .config import REPO_ROOT, Config
from .pdx import Block, Node
from .port.common import is_date_key

BRIDGE = REPO_ROOT / "scripts" / "races_bridge.py"


class LibraryError(RuntimeError):
    """The race library is missing or one of its commands failed."""


# -- config ------------------------------------------------------------------
@dataclass(frozen=True)
class RaceConfig:
    """``[races]`` in the run's config."""

    #: Path of the `ck3_fantasy_assets` checkout. None = races disabled.
    library: Path | None = None
    #: Also write DNA for characters whose race is a human one (default: the
    #: culture's ethnicity already draws them, and 18k DNA blocks are ~55 MB).
    dna_for_humans: bool = False
    #: Library race used when a human-trait character sits in a non-human culture.
    default_human_race: str = "human_chondathan"
    #: `--game` for the library (None = its own default install lookup).
    game: Path | None = None

    @property
    def enabled(self) -> bool:
        return self.library is not None

    @property
    def project(self) -> Path:
        assert self.library is not None
        return self.library / "tools" / "ck3portrait"


def read_config(config: Config) -> RaceConfig:
    raw = config.raw.get("races", {})
    if not isinstance(raw, dict) or not raw.get("library") or raw.get("enabled", True) is False:
        return RaceConfig()
    lib = Path(str(raw["library"])).expanduser()
    if not lib.is_absolute():
        lib = REPO_ROOT / lib
    game = raw.get("game")
    return RaceConfig(
        library=lib,
        dna_for_humans=bool(raw.get("dna_for_humans", False)),
        default_human_race=str(raw.get("default_human_race", "human_chondathan")),
        game=Path(str(game)).expanduser() if game else None,
    )


# -- tables ------------------------------------------------------------------
@dataclass(frozen=True)
class TraitRace:
    race: str
    refine: bool


@dataclass
class RaceTables:
    group_race: dict[str, str] = field(default_factory=dict)
    trait_race: dict[str, TraitRace] = field(default_factory=dict)
    hook_of_trait: dict[str, str] = field(default_factory=dict)


def load_tables(config: Config) -> RaceTables:
    tables = RaceTables()
    tables.group_race = overrides.read_map(
        config, "library_race_of_culture_group.csv", "ck2_culture_group", "library_race"
    )
    for row in overrides.read_rows(config, "library_race_of_trait.csv"):
        trait = (row.get("ck2_trait") or "").strip()
        race = (row.get("library_race") or "").strip()
        if trait and race:
            refine = (row.get("refine_by_culture") or "").strip().lower() == "yes"
            tables.trait_race[trait] = TraitRace(race, refine)
    tables.hook_of_trait = overrides.read_map(
        config, "library_hook_of_trait.csv", "ck2_trait", "hook"
    )
    return tables


# -- the library -------------------------------------------------------------
def _run(rc: RaceConfig, argv: list[str], stdin: str | None = None) -> str:
    if rc.library is None or not rc.project.is_dir():
        raise LibraryError(f"race library not found: {rc.library}/tools/ck3portrait")
    cmd = ["uv", "run", "--project", str(rc.project), *argv]
    try:
        proc = subprocess.run(
            cmd, input=stdin, capture_output=True, text=True, check=False, cwd=rc.project
        )
    except FileNotFoundError as exc:  # no uv
        raise LibraryError(f"cannot run the race library: {exc}") from exc
    if proc.returncode != 0:
        raise LibraryError(f"{' '.join(argv[:4])} failed ({proc.returncode}): {proc.stderr[-600:]}")
    return proc.stdout


def _game_args(rc: RaceConfig) -> list[str]:
    return ["--game", str(rc.game)] if rc.game else []


def bridge(rc: RaceConfig, items: list[dict]) -> dict:
    """DNA (and race metadata) for ``items`` through `scripts/races_bridge.py`."""
    req = {"game": str(rc.game) if rc.game else None, "items": items}
    out = _run(rc, ["python", str(BRIDGE)], stdin=json.dumps(req))
    return json.loads(out)


def library_races(rc: RaceConfig) -> dict[str, dict]:
    """``{race id: {group, status, name}}`` of the library."""
    return bridge(rc, [])["races"]


def emit_library(rc: RaceConfig, scratch: Path, prefix: str) -> dict[str, str]:
    """Run ``races emit-ethnicities`` and ``emit-trait-modifiers`` into ``scratch``;
    return ``{"ethnicities": text, "trait_modifiers": text}`` (BOM stripped)."""
    scratch.mkdir(parents=True, exist_ok=True)
    for action in ("emit-ethnicities", "emit-trait-modifiers"):
        _run(
            rc,
            ["ck3portrait", "races", action, "--out", str(scratch), "--prefix", prefix, *_game_args(rc)],
        )
    eth = (scratch / "common/ethnicities" / f"{prefix}_races.txt").read_text(encoding="utf-8-sig")
    mods = (scratch / "gfx/portraits/trait_portrait_modifiers" / f"{prefix}_races.txt").read_text(
        encoding="utf-8-sig"
    )
    return {"ethnicities": eth, "trait_modifiers": mods}


# -- CK2 character signals ---------------------------------------------------
@dataclass
class Signals:
    """What the race resolution reads off one CK2 character."""

    ck2_id: str
    female: bool = False
    culture: str | None = None
    traits: list[str] = field(default_factory=list)
    birth_year: int | None = None
    death_year: int | None = None


def scan_character(node: Node, until_year: int) -> Signals:
    """Signals of one CK2 ``<id> = { ... }`` block as of ``until_year``.

    Top-level ``trait``/``culture`` count first; dated ``trait``/``add_trait`` and
    ``culture`` count when the date is not after ``until_year`` (the bookmark).
    """
    sig = Signals(ck2_id=str(node.key))
    body = node.value if isinstance(node.value, Block) else Block()
    for entry in body.entries:
        if not isinstance(entry, Node):
            continue
        if is_date_key(entry.key):
            year = int(entry.key.split(".")[0])
            inner = entry.value if isinstance(entry.value, Block) else Block()
            for sub in inner.entries:
                if not isinstance(sub, Node):
                    continue
                if sub.key == "birth" and sig.birth_year is None:
                    sig.birth_year = year
                elif sub.key == "death" and sig.death_year is None:
                    sig.death_year = year
                elif year <= until_year:
                    if sub.key in ("trait", "add_trait") and isinstance(sub.value, str):
                        sig.traits.append(sub.value)
                    elif sub.key == "culture" and isinstance(sub.value, str):
                        sig.culture = sub.value
            continue
        if entry.key == "female":
            sig.female = str(entry.value).lower() in ("yes", "true")
        elif entry.key == "culture" and isinstance(entry.value, str):
            sig.culture = entry.value
        elif entry.key == "trait" and isinstance(entry.value, str):
            sig.traits.append(entry.value)
    return sig


def dna_age(sig: Signals, until_year: int) -> float:
    """Apparent age in the library's 0..1 scale (0.35 = 35 years), from the real age."""
    if sig.birth_year is None:
        return 0.3
    end = min(until_year, sig.death_year) if sig.death_year is not None else until_year
    return max(0.2, min(0.9, (end - sig.birth_year) / 100.0))


def dna_seed(ck2_id: str) -> int:
    return int(ck2_id) if ck2_id.isdigit() else zlib.crc32(ck2_id.encode())


# -- resolution --------------------------------------------------------------
@dataclass(frozen=True)
class Decision:
    race: str | None
    #: where the race came from: ``trait:<id>``, ``culture:<group>``, ``trait+culture``, ``none``
    source: str
    dna: bool
    hooks: tuple[str, ...] = ()


def resolve_race(
    sig: Signals,
    group_of_culture: dict[str, str],
    tables: RaceTables,
    library: dict[str, dict],
    rc: RaceConfig,
) -> Decision:
    culture_race = tables.group_race.get(group_of_culture.get(sig.culture or "", ""))
    race: str | None = None
    source = "none"
    for trait in sig.traits:
        row = tables.trait_race.get(trait)
        if not row or row.race not in library:
            continue
        race, source = row.race, f"trait:{trait}"
        if (
            row.refine
            and culture_race in library
            and library[culture_race]["group"] == library[row.race]["group"]
        ):
            race, source = culture_race, "trait+culture"
        break
    if race is None and culture_race in library:
        race, source = culture_race, f"culture:{group_of_culture.get(sig.culture or '', '')}"
    hooks = tuple(sorted({tables.hook_of_trait[t] for t in sig.traits if t in tables.hook_of_trait}))
    if race is None:
        return Decision(None, "none", False, hooks)
    human = library[race]["group"] == "human"
    culture_is_human = culture_race is None or library.get(culture_race, {}).get("group") == "human"
    if human and not culture_is_human:
        # a human of a dwarf/elf culture would draw that culture's ethnicity: pin a human look
        race = rc.default_human_race if rc.default_human_race in library else race
        return Decision(race, source + "+human_in_nonhuman_culture", True, hooks)
    return Decision(race, source, (not human) or rc.dna_for_humans, hooks)


def classify(
    char_files: list[Path],
    parse,
    group_of_culture: dict[str, str],
    tables: RaceTables,
    library: dict[str, dict],
    rc: RaceConfig,
    until_year: int,
) -> tuple[dict[str, Signals], dict[str, Decision]]:
    """Signals and race decision of every character in the CK2 files (``parse(path)`` -> Document)."""
    signals: dict[str, Signals] = {}
    decisions: dict[str, Decision] = {}
    for path in char_files:
        for node in parse(path).entries:
            if isinstance(node, Node) and isinstance(node.value, Block):
                sig = scan_character(node, until_year)
                signals[sig.ck2_id] = sig
                decisions[sig.ck2_id] = resolve_race(sig, group_of_culture, tables, library, rc)
    return signals, decisions


def ethnicity_id(prefix: str, race: str) -> str:
    return f"{prefix}_{race}"


def culture_group_ethnicities(tables: RaceTables, library: dict[str, dict], prefix: str) -> dict[str, str]:
    """``{ck2 culture group: <prefix>_<library race>}`` for every group the library covers."""
    return {g: ethnicity_id(prefix, r) for g, r in tables.group_race.items() if r in library}


# -- rendering ---------------------------------------------------------------
def accessory_modifiers(prefix: str, entries: list[tuple[str, dict]]) -> str:
    """One `portrait_modifiers` file pinning each character's hair and beard.

    ``entries`` = ``[(character id, {"acc": {...}, "sex": ...})]``. Same shape the library's
    probe mod uses and the game accepted; ``type = female`` is REQUIRED on a female
    accessory (`races docs HANDOFF_race_library.md`, "Female hair").
    """
    blocks = []
    for key, info in entries:
        acc = info.get("acc") or {}
        parts = []
        for gene, tpl, slot in (("hairstyles", "all_hairstyles", "hair"), ("beards", "all_beards", "beard")):
            if acc.get(slot):
                typ = " type = female" if info.get("sex") == "female" else ""
                if acc[slot] == "empty":
                    # No beard is the `no_beard` template, picked by value like vanilla's own developer-character
                    # modifiers (`02_all_developer_characters.txt:238`); neither `all_beards` nor `no_beard` has an
                    # accessory *named* `empty` (`dnamodifier.cpp:482`, 909 errors in game, `verified` 2026-12-02).
                    parts.append(f"\t\t\taccessory = {{ mode = add gene = {gene} template = no_beard value = 0.5 }}\n")
                    continue
                parts.append(
                    f"\t\t\taccessory = {{ mode = add gene = {gene} template = {tpl} "
                    f"accessory = {acc[slot]}{typ} }}\n"
                )
        if parts:
            blocks.append(
                f"\t{key}_acc = {{\n\t\tdna_modifiers = {{\n{''.join(parts)}\t\t}}\n"
                f"\t\tweight = {{\n\t\t\tbase = 0\n\t\t\tmodifier = {{\n\t\t\t\tadd = 2000\n"
                f"\t\t\t\texists = this\n\t\t\t\tthis = character:{key}\n\t\t\t}}\n\t\t}}\n\t}}\n"
            )
    if not blocks:
        return ""
    return (
        f"{prefix}_race_accessories = {{\n\tusage = game\n\tselection_behavior = max\n\tpriority = 10\n\n"
        + "\n".join(blocks)
        + "}\n"
    )


def retarget_hook_traits(text: str, prefix: str, trait_ids: dict[str, list[str]]) -> tuple[str, list[str]]:
    """Point each library hook (`traits = { <prefix>_hook_<hook> }`) at the CK3 traits that
    stand for it in the generated mod; a hook with no live trait is dropped.

    Returns the new text and the dropped hook ids.
    """
    import re

    dropped: list[str] = []
    # the hook block: `\t<hook> = {` ... closing `\t}` at one tab (library emit shape)
    pattern = re.compile(r"^\t(\w+) = \{\n(?:\t\t.*\n|\t\t\t.*\n|\n)*?\t\}\n", re.M)

    def repl(match: re.Match) -> str:
        hook = match.group(1)
        block = match.group(0)
        marker = f"traits = {{ {prefix}_hook_{hook} }}"
        if marker not in block:
            return block
        live = trait_ids.get(hook, [])
        if not live:
            dropped.append(hook)
            return ""
        return block.replace(marker, f"traits = {{ {' '.join(live)} }}")

    return pattern.sub(repl, text), dropped


#: Genes the hook table writes as `morph` but the game declares as `accessory` genes.
ACCESSORY_GENES = ("eye_accessory",)


def fix_hook_modes(text: str) -> str:
    """Make the library's hook modifiers loadable by CK3 1.21 (`verified` in game 2026-12-02).

    The library's `emit-trait-modifiers` writes every hook entry with `mode = add`. The game rejects it
    (`error.log`): `color dna_modifiers do not support [mode = add]` (`dnamodifier.cpp:74`) and
    `gene [eye_accessory] is of wrong type! expected [morph] but got [accessory]` (`dnamodifier.cpp:33`).
    A hook is an absolute overlay (the library's `apply_hook` overwrites the genes), so every `add` becomes
    `replace`, and `eye_accessory` becomes an `accessory` block (the vanilla `bloodshot_eyes` shape,
    `trait_portrait_modifiers/00_trait_modifiers.txt:224`).
    """
    import re

    for gene in ACCESSORY_GENES:
        text = re.sub(
            rf"morph = \{{(\s*)mode = add(\s*)gene = {gene}\b",
            rf"accessory = {{\1mode = replace\2gene = {gene}",
            text,
        )
    return text.replace("mode = add", "mode = replace")
