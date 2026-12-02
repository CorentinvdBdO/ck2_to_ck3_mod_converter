#!/usr/bin/env python3
"""What did CK3 1.19 -> 1.21 change that this converter depends on?

No 1.19 copy is on disk, so "what we assumed" is reconstructed from what the
repo and its last generated mod *use*, and each use is checked against the
installed 1.21 `game/`. Four sections, one Markdown report:

1. **Path assumptions**: every `common/...`, `history/...`, `map_data/...`
   literal in `src/`, `mappings/`, `addons/` that no longer exists in 1.21.
2. **Id assumptions**: ids the generated mod *references* but 1.21 vanilla does
   not define (doctrines, tenets, governments, holdings, laws, buildings,
   terrain, culture pillars, traits, holy sites, families).
3. **Key-vocabulary drift**: for a database folder, the field names the
   generated mod writes at the entry level that 1.21 vanilla's own files of the
   same kind never write (a shape we emit that the new engine may reject).
4. **tc_template coverage**: `mappings/tc_template.csv` paths missing in 1.21,
   and 1.21 vanilla files inside a shadowed folder that the mod does not shadow.

    uv run scripts/survey_ck3_121.py [--mod DIR] [--game DIR] [--out MD]

Writes `docs/evidence/ck3_121_misses.md` by default. Exit 1 when any miss.
"""

from __future__ import annotations

import argparse
import csv
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
GAME = Path("/home/cvdbdo/.local/share/Steam/steamapps/common/Crusader Kings III/game")
MOD = Path.home() / "git/paradox/ck3/claudespace/mods/faerun_ck2_to_ck3_converted"

TOKEN = re.compile(r'"(?:[^"\\]|\\.)*"|#[^\n]*|[{}]|[^\s{}=#"<>]+|[<>]=?|=')


def read(p: Path) -> str:
    return p.read_text(encoding="utf-8-sig", errors="replace")


def tokens(text: str):
    for m in TOKEN.finditer(text):
        t = m.group(0)
        if t.startswith("#"):
            continue
        yield t


def keys_at(text: str, depth: int) -> list[str]:
    """Keys (`k =` / `k = {`) found at brace depth `depth` (0 = file level)."""
    out: list[str] = []
    toks = list(tokens(text))
    d = 0
    for i, t in enumerate(toks):
        if t == "{":
            d += 1
        elif t == "}":
            d -= 1
        elif d == depth and i + 1 < len(toks) and toks[i + 1] in ("=", "?=", "<", ">", "<=", ">="):
            out.append(t)
    return out


def script_files(root: Path) -> list[Path]:
    if root.is_file():
        return [root]
    return sorted(p for p in root.rglob("*.txt") if p.is_file())


def top_keys(root: Path) -> set[str]:
    out: set[str] = set()
    for f in script_files(root):
        out.update(keys_at(read(f), 0))
    return out


def all_values_of(root: Path, key: str) -> Counter:
    """Every `key = value` right-hand side (bare tokens only) under `root`."""
    c: Counter = Counter()
    for f in script_files(root):
        toks = list(tokens(read(f)))
        for i in range(len(toks) - 2):
            if toks[i] == key and toks[i + 1] == "=" and toks[i + 2] not in ("{", "}"):
                c[toks[i + 2].strip('"')] += 1
    return c


def block_values_of(root: Path, key: str) -> Counter:
    """Bare tokens inside every `key = { ... }` block under `root`."""
    c: Counter = Counter()
    for f in script_files(root):
        toks = list(tokens(read(f)))
        i = 0
        while i < len(toks) - 2:
            if toks[i] == key and toks[i + 1] == "=" and toks[i + 2] == "{":
                j, d = i + 3, 1
                while j < len(toks) and d:
                    if toks[j] == "{":
                        d += 1
                    elif toks[j] == "}":
                        d -= 1
                    elif d == 1 and (j + 1 >= len(toks) or toks[j + 1] != "="):
                        c[toks[j].strip('"')] += 1
                    j += 1
                i = j
            else:
                i += 1
    return c


# --------------------------------------------------------------------------
#: Path-shaped literals that are **not** CK3 paths, so their absence from a 1.21
#: install is not drift: CK2 *input* folders the converter reads, folders named
#: in prose or comments about the other game, and fragments the regex cuts out
#: of a brace-expanded path. Reviewed 2026-12-01 (lane ck3-121-loadfix), one
#: reason each; add a path here only with its reason.
NOT_CK3_PATHS = {
    "common/cultures": "CK2 input (culture groups)",
    "common/event_modifiers": "CK2 input folder, named in a comment",
    "common/mercenaries": "CK2 input folder, named in a mapping note",
    "common/mercenary_companies": "prose: a CK3 folder the converter deliberately does not write",
    "common/modifier_definitions": "CK2 input (modifier definitions reader)",
    "common/on_actions": "CK2 input folder (Faerun/common/on_actions)",
    "common/religion/religions": "regex fragment of a brace-expanded path in religion_fields.csv",
    "common/religions": "CK2 input (religion groups)",
    "common/static_modifiers": "CK2 input, named in a mapping note",
    "events/CBs": "CK2 input folder, named in a government_map note",
    "events/faerun_adoption_events": "CK2 input file (name has a trailing space)",
    "events/on_actions": "prose about a later lane",
    "gfx/flags": "CK2 input (flag art)",
    "gfx/traits": "CK2 input (trait icons)",
    "history/provinces/1": "CK2 input (a filename prefix)",
    "history/technology": "CK2 input folder, named in a mapping note",
}


def path_assumptions(game: Path) -> list[tuple[str, str]]:
    rx = re.compile(r"(?<![\w/.])((?:common|history|map_data|events|gfx|localization)/[A-Za-z0-9_./-]+)")
    seen: dict[str, str] = {}
    for base in ("src", "mappings", "addons", "overrides"):
        for f in (REPO / base).rglob("*"):
            if not f.is_file() or f.suffix not in {".py", ".csv", ".toml", ".md"}:
                continue
            for m in rx.finditer(read(f)):
                p = m.group(1).rstrip("./-,;:)\"'")
                if "<" in p or "{" in p or "*" in p or len(p) < 8:
                    continue
                # folders only (a moved folder is the breaking change); files are
                # mostly the mod's own output names, and `fae_` prefixes are ours
                if re.search(r"\.[a-z]{2,4}$", p) or "fae_" in p or p.endswith("_"):
                    continue
                seen.setdefault(p, str(f.relative_to(REPO)))
    miss = []
    for p, src in sorted(seen.items()):
        q = game / p
        if q.exists() or p in NOT_CK3_PATHS:
            continue
        # a file stem prefix (`common/religion/religion_types/00_`) is not a path
        if any(g.name.startswith(q.name) for g in q.parent.glob("*")) if q.parent.exists() else False:
            continue
        miss.append((p, src))
    return miss


def collect(mod: Path, game: Path):
    """(label, referenced ids, vanilla ids, where) tuples."""
    g = game / "common"
    m = mod / "common"
    rows = []

    own = {  # ids the mod defines itself are not misses
        "culture pillar": "culture/pillars", "culture tradition": "culture/traditions",
        "religion family": "religion/religion_family_types", "holy site": "religion/holy_site_types",
        "trait (history/characters)": "traits", "trait (traits=)": "traits",
    }

    def add(label, refs: Counter, vanilla: set[str], where: str):
        if label in own:
            vanilla = vanilla | top_keys(m / own[label])
        rows.append((label, refs, vanilla, where))

    # doctrines: religions/faiths in the mod, `doctrine = x`
    doctrines = top_keys(g / "religion/doctrine_types")
    add("doctrine", all_values_of(m / "religion", "doctrine") + block_values_of(m / "religion", "doctrines"),
        doctrines, "common/religion/doctrine_types")
    tenets = top_keys(g / "religion/tenet_types")
    add("tenet", block_values_of(m / "religion", "tenets"), tenets, "common/religion/tenet_types")
    add("tenet (as doctrine)", Counter({k: v for k, v in all_values_of(m / "religion", "doctrine").items()
                                        if k.startswith("tenet_")}), tenets, "common/religion/tenet_types")
    # governments in titles / history
    govs = top_keys(g / "governments")
    refs = all_values_of(mod / "history/titles", "government") + all_values_of(m / "landed_titles", "government")
    add("government", refs, govs, "common/governments")
    add("holding", all_values_of(mod / "history/provinces", "holding"), top_keys(g / "holdings") | {"none"},
        "common/holdings")
    laws = set()
    for f in script_files(g / "laws"):
        for k in keys_at(read(f), 0):
            laws.add(k)
    add("succession law", block_values_of(mod / "history/titles", "succession_laws"), laws, "common/laws")
    add("terrain", all_values_of(mod / "history/provinces", "terrain") + all_values_of(m / "province_terrain", "default"),
        top_keys(g / "terrain_types"), "common/terrain_types")
    add("building", block_values_of(mod / "history/provinces", "buildings"), set(),  # filled below
        "common/buildings")
    # buildings may be in subfolders now
    bld = set()
    for f in script_files(g / "buildings"):
        bld.update(keys_at(read(f), 0))
    rows[-1] = ("building", rows[-1][1], bld, "common/buildings/**")
    # culture pillars
    pill = set()
    for f in script_files(g / "culture/pillars"):
        pill.update(keys_at(read(f), 0))
    refs = Counter()
    for k in ("ethos", "heritage", "language", "martial_custom"):
        refs += all_values_of(m / "culture/cultures", k)
    add("culture pillar", refs, pill, "common/culture/pillars")
    trad = top_keys(g / "culture/traditions")
    add("culture tradition", block_values_of(m / "culture/cultures", "traditions"), trad, "common/culture/traditions")
    add("holy site", block_values_of(m / "religion", "holy_sites"), top_keys(g / "religion/holy_site_types"),
        "common/religion/holy_site_types")
    add("religion family", all_values_of(m / "religion/religion_types", "family"),
        top_keys(g / "religion/religion_family_types"), "common/religion/religion_family_types")
    tr = top_keys(g / "traits")
    add("trait (history/characters)", all_values_of(mod / "history/characters", "add_trait"), tr, "common/traits")
    add("trait (traits=)", block_values_of(mod / "history/characters", "traits"), tr, "common/traits")
    return rows


def key_drift(mod: Path, game: Path):
    """(label, our entry-level keys not seen in vanilla, count)."""
    pairs = [
        ("common/religion/religion_types", 1),
        ("common/religion/holy_site_types", 1),
        ("common/religion/religion_family_types", 1),
        ("common/culture/cultures", 1),
        ("common/culture/pillars", 1),
        ("common/culture/traditions", 1),
        ("common/culture/name_lists", 1),
        ("common/dynasties", 1),
        ("common/dynasty_houses", 1),
        ("common/landed_titles", 1),
        ("common/traits", 1),
        ("common/on_action", 1),
        ("common/modifier_definition_formats", 0),
        ("history/titles", 2),
        ("history/characters", 2),
        ("history/provinces", 2),
        ("common/bookmarks/bookmarks", 1),
        ("common/ethnicities", 1),
    ]
    out = []
    for rel, depth in pairs:
        ours: Counter = Counter()
        for f in script_files(mod / rel):
            ours.update(keys_at(read(f), depth))
        vanilla: set[str] = set()
        for f in script_files(game / rel):
            vanilla.update(keys_at(read(f), depth))
        if rel == "common/landed_titles":  # child titles recurse; keep non-title keys only
            ours = Counter({k: v for k, v in ours.items() if not re.match(r"^[ekdcbh]_", k)})
            vanilla = {k for k in vanilla if not re.match(r"^[ekdcbh]_", k)}
        if rel.startswith("history/"):  # dated blocks at depth 1; field keys at depth 2
            date = re.compile(r"^\d+\.\d+\.\d+$")
            ours = Counter({k: v for k, v in ours.items() if not date.match(k)})
            vanilla = {k for k in vanilla if not date.match(k)}
        miss = {k: v for k, v in ours.items() if k not in vanilla}
        out.append((rel, depth, sum(ours.values()), miss))
    return out


def tc_template_coverage(mod: Path, game: Path):
    rows = list(csv.DictReader(l for l in read(REPO / "mappings/tc_template.csv").splitlines()
                               if l.strip() and not l.startswith("#")))
    gone, new_files = [], []
    for r in rows:
        p = r["path"]
        if not (game / p).exists():
            gone.append(p)
            continue
        if r["mode"] == "shadow" and (game / p).is_dir():
            for f in script_files(game / p):
                rel = f.relative_to(game)
                if not (mod / rel).exists():
                    new_files.append(str(rel))
    return gone, new_files


def vocabulary_usage(game: Path):
    """CK3 trigger/effect/target/on_action/death-reason ids our tables emit that
    appear nowhere in 1.21's own script (never as a word under common/events/history).

    Native (engine) vocabulary is not declared in any file, so vanilla's own use is
    the only evidence a key still exists; an unused-in-vanilla key is *suspect*, not
    proven gone (the DLC scripts we cannot read, rare effects, documentation-only
    keys)."""
    word = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
    seen: set[str] = set()
    for sub in ("common", "events", "history", "gui"):
        for f in (game / sub).rglob("*"):
            if f.suffix in (".txt", ".gui") and f.is_file():
                seen.update(word.findall(read(f)))
    specs = [("mappings/triggers.csv", "ck3_key"), ("mappings/effects.csv", "ck3_key"),
             ("mappings/event_targets.csv", "ck3_key"), ("mappings/on_actions_ck2_ck3.csv", "ck3_on_action"),
             ("mappings/death_reasons.csv", "ck3_death_reason"), ("mappings/character_effects.csv", "ck3_key")]
    out = []
    for rel, col in specs:
        files = [REPO / rel] + sorted((REPO / "addons").glob(f"*/{rel}"))
        miss: dict[str, str] = {}
        n = 0
        for f in files:
            if not f.exists():
                continue
            rows = csv.DictReader(l for l in read(f).splitlines() if l.strip() and not l.startswith("#"))
            for r in rows:
                v = (r.get(col) or "").strip()
                if not re.fullmatch(r"[a-z_][a-z0-9_]*", v):
                    continue
                n += 1
                if v not in seen:
                    miss[v] = r.get("status", "")
        out.append((rel, n, miss))
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--mod", type=Path, default=MOD)
    ap.add_argument("--game", type=Path, default=GAME)
    ap.add_argument("--out", type=Path, default=REPO / "docs/evidence/ck3_121_misses.md")
    a = ap.parse_args()
    ver = "unknown"
    ls = a.game.parent / "launcher/launcher-settings.json"
    if ls.exists():
        m = re.search(r'"version":\s*"([^"]+)"', read(ls))
        ver = m.group(1) if m else ver
    lines = [f"# CK3 {ver}: what the converter assumes and the install no longer has", "",
             f"Generated by `scripts/survey_ck3_121.py` against `{a.game}` and mod `{a.mod}`.", ""]
    total = 0

    miss = path_assumptions(a.game)
    total += len(miss)
    lines += [f"## 1. Path literals in src/mappings/addons missing in the install ({len(miss)})", "",
              "| path | first seen in |", "|---|---|"]
    lines += [f"| `{p}` | `{s}` |" for p, s in miss] + [""]

    lines += ["## 2. Ids the generated mod references that 1.21 vanilla does not define", ""]
    for label, refs, vanilla, where in collect(a.mod, a.game):
        bad = {k: v for k, v in refs.items() if k not in vanilla and not k.startswith(("fae_", "<"))}
        ours = sum(1 for k in refs if k in vanilla)
        lines += [f"### {label}: {len(bad)} missing of {len(refs)} distinct ({ours} found; known (vanilla + mod own) {len(vanilla)} in `{where}`)", ""]
        total += len(bad)
        for k, v in sorted(bad.items(), key=lambda kv: -kv[1])[:60]:
            lines.append(f"- `{k}` x{v}")
        if len(bad) > 60:
            lines.append(f"- ... {len(bad) - 60} more")
        lines.append("")

    lines += ["## 3. Entry-level field names the mod writes that no 1.21 vanilla file of that kind writes", "",
              "A heuristic: a key absent from vanilla is not always wrong (mod-only fields, rare keys) but every real "
              "1.19->1.21 rename shows up here.", ""]
    for rel, depth, n, miss_k in key_drift(a.mod, a.game):
        lines += [f"### `{rel}` (depth {depth}, {n} keys written, {len(miss_k)} distinct unseen in vanilla)", ""]
        total += len(miss_k)
        for k, v in sorted(miss_k.items(), key=lambda kv: -kv[1])[:40]:
            lines.append(f"- `{k}` x{v}")
        lines.append("")

    gone, new_files = tc_template_coverage(a.mod, a.game)
    total += len(gone) + len(new_files)
    lines += [f"## 4. tc_template: {len(gone)} rows whose path is gone; {len(new_files)} vanilla files in shadowed folders the mod lacks", ""]
    lines += [f"- gone: `{p}`" for p in gone]
    by_dir = Counter(str(Path(f).parent) for f in new_files)
    lines += [f"- unshadowed in `{d}`: {n}" for d, n in sorted(by_dir.items())]
    lines.append("")
    lines += ["## 5. Vocabulary our tables emit that 1.21 vanilla script never uses", "",
              "Suspect, not proven gone (see `vocabulary_usage`).", ""]
    for rel, n, miss_v in vocabulary_usage(a.game):
        lines += [f"### `{rel}`: {len(miss_v)} unused-in-vanilla of {n} plain ids", ""]
        lines += [f"- `{k}` ({st})" for k, st in sorted(miss_v.items())] + [""]
        total += len(miss_v)
    a.out.write_text("\n".join(lines), encoding="utf-8")
    print(f"wrote {a.out}  (misses+drift: {total})")
    return 1 if total else 0


if __name__ == "__main__":
    sys.exit(main())
