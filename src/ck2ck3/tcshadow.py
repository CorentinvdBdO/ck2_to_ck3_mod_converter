"""Which vanilla CK3 script files name a vanilla map object, and how to hide them.

A total conversion deletes vanilla titles, provinces, characters and dynasties.
Every vanilla script that still names one is *live content pointing at nothing*:
at best error spam, at worst a crash when the player clicks the thing that runs
it. This module is the single owner of two rules:

``references_map_objects(text, ids)``
    does one file's text name a vanilla title / province / character / dynasty?
``shadow_text(rel)``
    what an empty same-name override of that file looks like.

Both the ``tc_template`` step and ``scripts/tc_scan_vanilla_refs.py`` go through
here, so the inventory in ``docs/tc_template.md`` and the files the converter
writes can never drift apart.

Id sets are read out of the installed vanilla tree, never guessed from a token
shape: ``k_from_dynasty`` is a real script token that is not a title, and
``h_india`` is a title whose tier letter is not one of the usual five
(`verified` 2026-09-08, ``common/landed_titles/00_landed_titles.txt``).
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

#: Script suffixes worth scanning. `.info` files are documentation vanilla
#: ships next to its databases; they are not loaded, but they are cheap to
#: shadow and tiger reads them.
SCRIPT_SUFFIXES = (".txt", ".gui", ".asset")

COMMENT_RE = re.compile(r"#.*")
TOKEN_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
PROVINCE_RE = re.compile(r"\bprovince:\d+")
CHARACTER_RE = re.compile(r"\bcharacter:[A-Za-z0-9_]+")
DYNASTY_RE = re.compile(r"\bdynasty:[A-Za-z0-9_]+")
TITLE_SCOPE_RE = re.compile(r"\btitle:([A-Za-z_][A-Za-z0-9_]*)")

#: ``h_`` (above-empire) is a real tier in 1.19 and ``b_``/``c_``/``d_``/``k_``/
#: ``e_`` are the usual five.
TITLE_BLOCK_RE = re.compile(r"^\s*([behkdc]_[A-Za-z0-9_]+)\s*=\s*\{", re.MULTILINE)


@dataclass(frozen=True)
class VanillaIds:
    """The id sets a reference is checked against."""

    titles: frozenset[str]

    def __bool__(self) -> bool:  # pragma: no cover - trivial
        return bool(self.titles)


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8-sig", errors="replace")


def strip_comments(text: str) -> str:
    """Drop ``#`` comments: a commented-out title reference is not live."""
    return COMMENT_RE.sub("", text)


@lru_cache(maxsize=4)
def vanilla_ids(game: Path) -> VanillaIds:
    """Read the vanilla title id set out of ``<game>/common/landed_titles``.

    Cached: the step calls this once per run but the scan script calls it per
    invocation and it costs a second over 11 files and 17 081 titles.
    """
    root = Path(game) / "common" / "landed_titles"
    titles: set[str] = set()
    if root.is_dir():
        for path in sorted(root.rglob("*.txt")):
            titles.update(TITLE_BLOCK_RE.findall(_read(path)))
    return VanillaIds(titles=frozenset(titles))


def count_refs(text: str, ids: VanillaIds) -> dict[str, int]:
    """Per-class reference counts in one file's text.

    ``text`` is expected comment-free (:func:`strip_comments`).
    """
    title_scope = [t for t in TITLE_SCOPE_RE.findall(text) if t in ids.titles]
    bare = sum(1 for token in TOKEN_RE.findall(text) if token in ids.titles)
    counts = {
        "title_scope": len(title_scope),
        # `title:x` is also seen by the bare pass; report the bare class net of
        # it so a file is not counted twice for one reference.
        "title_bare": max(0, bare - len(title_scope)),
        "province": len(PROVINCE_RE.findall(text)),
        "character": len(CHARACTER_RE.findall(text)),
        "dynasty": len(DYNASTY_RE.findall(text)),
    }
    counts["total"] = sum(counts.values())
    return counts


def references_map_objects(text: str, ids: VanillaIds) -> bool:
    """True when this file names at least one vanilla title/province/character."""
    return count_refs(strip_comments(text), ids)["total"] > 0


def folder_files(game: Path, folder: str) -> list[Path]:
    """Every vanilla script file *directly* in ``folder`` (not below it).

    Directly, because ``replace_path`` is not recursive and neither is an
    override by filename: a shadow is per file, and a subfolder is its own row
    in ``mappings/tc_template.csv``.
    """
    base = Path(game) / folder
    if not base.is_dir():
        return []
    return sorted(
        p
        for p in base.iterdir()
        if p.is_file() and p.suffix in SCRIPT_SUFFIXES
    )


def dirty_files(game: Path, folder: str) -> list[Path]:
    """The files of ``folder`` that name a vanilla map object."""
    ids = vanilla_ids(Path(game))
    return [p for p in folder_files(game, folder) if references_map_objects(_read(p), ids)]


#: A definition at column 0 of a vanilla database file, and a file-scope
#: ``@constant``. Both have to survive a neutralisation: a caller in a file we
#: keep looks the definition up by name.
TOP_KEY_RE = re.compile(r"^([A-Za-z_][A-Za-z0-9_]*)\s*=", re.MULTILINE)
AT_CONST_RE = re.compile(r"^(@[A-Za-z_][A-Za-z0-9_]*\s*=\s*\S+)", re.MULTILINE)

#: The neutral body a re-declared key gets, by owning folder. An empty trigger
#: block evaluates **true** in CK3, so a blanked trigger must say ``always =
#: no`` or it silently unlocks whatever it used to gate; a script value is a
#: bare number, not a block; everything else (effects, modifiers, on_actions)
#: is a no-op as an empty block.
NEUTRAL_BODIES: tuple[tuple[str, str], ...] = (
    ("common/scripted_triggers", "{ always = no }"),
    ("common/script_values", "0"),
)
DEFAULT_NEUTRAL_BODY = "{}"


def neutral_body(folder: str) -> str:
    """The body a re-declared key gets in ``folder``."""
    for prefix, body in NEUTRAL_BODIES:
        if folder.startswith(prefix):
            return body
    return DEFAULT_NEUTRAL_BODY


def neutralise_text(source: Path, folder: str, ids: VanillaIds) -> str:
    """A same-name override that keeps ``source``'s keys and drops their bodies.

    Blanking a vanilla file outright deletes the definitions in it, and a
    vanilla file the mod *keeps* may still call one — a mechanic quietly not
    running, which is worse than the dangling title the shadow fixed. So for a
    file inside a mechanic database, re-declare every top-level key with an
    empty body: the reference resolves, and the vanilla titles, provinces and
    characters that lived in the body are gone.

    The pattern is Elder Kings 2's (`verified` 2026-09-08:
    ``common/situation/catalysts/catalysts.txt``, 120 bytes, every vanilla
    catalyst key re-declared as ``key = {}``).
    """
    text = source.read_text(encoding="utf-8-sig", errors="replace")
    body = neutral_body(folder)
    lines = [
        f"# Neutralised: keeps the keys vanilla {source.name} declares, so a",
        "# caller still resolves, and drops the bodies, which named vanilla",
        "# titles, provinces, characters or dynasties this conversion lacks.",
    ]
    lines.extend(AT_CONST_RE.findall(text))
    seen: set[str] = set()
    for key in TOP_KEY_RE.findall(strip_comments(text)):
        if key in seen:
            continue
        seen.add(key)
        lines.append(f"{key} = {body}")
    return "\n".join(lines) + "\n"


def shadow_text(source: Path | str, reason: str = "") -> str:
    """The body of an empty same-name override of ``source``.

    One comment line, no script. CK3 loads the mod file instead of the vanilla
    one of the same relative path, so the vanilla definitions in it are gone
    without a ``replace_path`` — the pattern Elder Kings 2 and Godherja both
    ship (`verified` 2026-09-08: 149 and 137 stub-sized same-path files).
    """
    name = Path(source).name
    tail = f" {reason}" if reason else ""
    return (
        f"# Intentionally empty: shadows vanilla {name}, which names vanilla\n"
        f"# titles, provinces, characters or dynasties this total conversion\n"
        f"# does not have.{tail}\n"
    )


# ---------------------------------------------------------------------------
# Block-level rewrites (modes ``prune`` and ``rewrite``)
#
# The vanilla *content* that makes the 99k-line error.log of build 27 sits inside
# files whose structure the engine needs: `coat_of_arms/template_lists` hold the
# palettes and emblem lists dynamic heraldry draws from, and the `local_flavor`
# pool template is one of eight generated at game start. A shadow would delete
# the palette; keeping them logs one error per roll. So these two rules cut the
# *conditional* parts that name vanilla faiths, cultures and rites, and keep the
# unconditional remainder (`docs/tc_template.md`, "Block-level modes").
# ---------------------------------------------------------------------------

#: A ``special_selection`` block whose text matches names vanilla religion,
#: culture or heraldry-region content (or reads ``scope:`` that is unset for a
#: founderless dynasty). The ones that match nothing here (the Chinese-seal and
#: ``dynasty_has_base_name`` ones) never log and stay.
SPECIAL_SELECTION_REF_RE = re.compile(
    r"faith|rite|culture|religion|title:|coa_\w+_trigger|geographical_region|has_coa_gfx|scope:"
)


def block_end(text: str, open_brace: int) -> int:
    """Index one past the ``}`` matching the ``{`` at ``open_brace`` (``#`` comments skipped)."""
    depth = 0
    i = open_brace
    n = len(text)
    while i < n:
        c = text[i]
        if c == "#":
            nl = text.find("\n", i)
            i = n if nl < 0 else nl
            continue
        if c == "{":
            depth += 1
        elif c == "}":
            depth -= 1
            if depth == 0:
                return i + 1
        i += 1
    raise ValueError("unbalanced braces")


def _key_blocks(text: str, key: str) -> list[tuple[int, int]]:
    """Spans (line start .. block end) of every non-commented ``key = { ... }``."""
    pat = re.compile(r"^([ \t]*)" + re.escape(key) + r"[ \t]*=[ \t]*\{", re.MULTILINE)
    spans = []
    pos = 0
    while (m := pat.search(text, pos)) is not None:
        end = block_end(text, m.end() - 1)
        spans.append((m.start(), end))
        pos = end
    return spans


def prune_special_selections(text: str) -> tuple[str, int]:
    """Drop every ``special_selection`` block that names vanilla faith/culture/region content.

    Returns the new text and how many blocks were removed. The surrounding
    unconditional entries are untouched, so a list is never emptied that
    had an unconditional member.
    """
    out = []
    pos = 0
    removed = 0
    for start, end in _key_blocks(text, "special_selection"):
        block = strip_comments(text[start:end])
        if not SPECIAL_SELECTION_REF_RE.search(block):
            continue
        out.append(text[pos:start])
        # swallow the rest of the line the block ended on
        nl = text.find("\n", end)
        pos = len(text) if nl < 0 else nl + 1
        removed += 1
    out.append(text[pos:])
    return "".join(out), removed


def prune_text(source: Path) -> str:
    """The same-name override of a ``template_lists`` file with vanilla-content branches cut."""
    text = source.read_text(encoding="utf-8-sig", errors="replace")
    pruned, removed = prune_special_selections(text)
    return (
        f"# Pruned copy of vanilla {source.name}: {removed} special_selection blocks that test\n"
        "# vanilla faiths, cultures, rites or heraldry regions (all unresolvable on this map)\n"
        "# are removed; every unconditional entry is kept.\n" + pruned
    )


def _replace_span(text: str, span: tuple[int, int], new: str) -> str:
    return text[: span[0]] + new + text[span[1] :]


def rewrite_local_flavor(text: str) -> str:
    """``pool_repopulate_local_flavor`` without vanilla cultures and faiths.

    Vanilla draws the character's culture from a ``random_culture`` list of
    1066 cultures (``culture:ashkenazi``, ...) each gated by a vanilla
    ``geographical_region``; none exists here, so no candidate passed its
    trigger and the template made cultureless characters (1772 x
    ``scriptedcharacterdata.cpp: No culture had a fulfilled trigger`` and
    ~9000 culture-context errors from the pool selectors and effects that then
    scored them). Its ``after_creation`` is a weight roll followed by
    faith-specific flavour naming ``faith:rabbinic_faith`` and friends.
    The rewrite takes ``root.culture`` like the seven sibling templates do and
    keeps only the weight roll.
    """
    (tpl,) = _key_blocks(text, "pool_repopulate_local_flavor")
    block = text[tpl[0] : tpl[1]]
    (rc,) = _key_blocks(block, "random_culture")
    block = _replace_span(block, rc, "\tculture = root.culture")
    (ac,) = _key_blocks(block, "after_creation")
    after = block[ac[0] : ac[1]]
    inner_open = after.index("{")
    (rl,) = _key_blocks(after[inner_open + 1 :], "random_list")[:1]
    base = inner_open + 1
    weight_roll = after[base + rl[0] : base + rl[1]]
    block = _replace_span(block, ac, "\tafter_creation = {\n" + weight_roll + "\n\t}")
    return text[: tpl[0]] + block + text[tpl[1] :]


#: ``rewrite`` mode handlers: vanilla relative path -> function(text) -> text.
REWRITES = {
    "common/scripted_character_templates/00_pool_repopulation_character_templates.txt": rewrite_local_flavor,
}


def rewrite_text(source: Path, rel: str) -> str:
    """The override of ``rel`` produced by its registered rewrite."""
    text = source.read_text(encoding="utf-8-sig", errors="replace")
    return REWRITES[rel](text)
