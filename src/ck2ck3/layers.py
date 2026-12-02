"""Core + add-on layering of the repository-side tables.

The converter core ships generic tables (`mappings/`, `overrides/`: CK2 vanilla
-> CK3 vanilla). A mod's **add-on** (`addons/<name>/`, same two sub-folders)
carries every choice specific to that mod. The run's config names the add-ons
(`[addons] paths = ["."]`, resolved against the config file's own directory,
then the repository root); this module is the single place that turns a
repo-relative table name (`mappings/x.csv`, `overrides/y.csv`) into the file a
reader should open.

Rules (`docs/architecture_core_addon.md`):

* A table present in one layer only is read from that layer, untouched.
* A table present in several layers is **merged by key**: the core's rows in
  order, a row an add-on supplies for an existing key replaces it in place, and
  new keys are appended in layer order. The key is the columns named in
  `KEY_COLUMNS`, else the first column.
* `#` comment lines and blank lines are skipped when reading, as everywhere in
  the repo (`CLAUDE.md`); the core's comment block is kept at the top of a
  merged file.
* Any other repo-relative path (`docs/evidence/...`) is not layered: it
  resolves against the repository root.

State is process-global because a dozen readers have no `Config` in hand
(`port.tables`, `traits.tables`, map-config paths). `Config.load` calls
`configure`; tests call it through `tests/conftest.py`.
"""

from __future__ import annotations

import atexit
import csv
import io
import os
import shutil
import tempfile
from pathlib import Path
from typing import Iterable

#: Repository root: ``src/ck2ck3/layers.py`` -> three levels up.
REPO_ROOT = Path(__file__).resolve().parents[2]

#: The folders whose files are layered.
LAYERED_DIRS = ("mappings", "overrides")

#: Merge key per table when it is not the first column. A table that an
#: add-on extends must list its key here unless column 1 already is one.
KEY_COLUMNS: dict[str, tuple[str, ...]] = {
    "mappings/character_effects.csv": ("ck2_key", "level"),
    "mappings/tree_mix.csv": ("ck3_terrain", "climate", "lat_band"),
    "overrides/tree_mix.csv": ("ck3_terrain", "climate", "lat_band"),
    "mappings/water_profile.csv": ("zone", "depth_px"),
    "mappings/colormap_tints.csv": ("ck3_terrain",),
    "mappings/event_themes.csv": ("ck2_field", "ck2_value"),
    "mappings/opinion_modifier_map.csv": ("ck2_modifier_key", "scope"),
    "overrides/holder_government.csv": ("ck2_field", "ck2_value"),
    "overrides/ecclesiastical_religions.csv": ("ck2_religion",),
    "mappings/trade_good_by_terrain.csv": ("terrain", "trade_good"),
    "mappings/province_size_distribution.csv": ("province_size",),
    "overrides/county_trade_goods.csv": ("county", "trade_good"),
}

_addons: tuple[Path, ...] = ()
#: Bumped by every `configure`; readers that cache a parsed table key on it.
generation = 0
_cache_dir: Path | None = None
_resolved: dict[str, Path] = {}


class LayerError(Exception):
    """An add-on path does not exist or is not a directory."""


def configure(addons: Iterable[Path] = ()) -> None:
    """Select the active add-ons (replaces any earlier selection)."""
    global _addons, _cache_dir, generation
    generation += 1
    new = tuple(Path(a).resolve() for a in addons)
    for a in new:
        if not a.is_dir():
            raise LayerError(f"add-on directory not found: {a}")
    if new != _addons:
        _addons = new
        _resolved.clear()
        _drop_cache()
    # Even an unchanged selection must not serve stale merged files if the
    # sources changed between two `configure` calls in one process (tests).
    elif _resolved:
        _resolved.clear()
        _drop_cache()


def addons() -> tuple[Path, ...]:
    return _addons


def roots() -> tuple[Path, ...]:
    """Core first, then each add-on in order (later layers win)."""
    return (REPO_ROOT, *_addons)


def sources(rel: str) -> list[Path]:
    """Every layer's copy of a layered table that exists, core first."""
    return [r / rel for r in roots() if (r / rel).is_file()]


def path(rel: str | os.PathLike[str]) -> Path:
    """The file a reader opens for repo-relative ``rel``.

    Layered tables resolve to the single existing copy or to a merged file in
    a per-process cache directory. A missing table resolves to the core path,
    so an ``.exists()`` check at the call site still works.
    """
    rel = Path(rel).as_posix()
    head = rel.split("/", 1)[0]
    if head not in LAYERED_DIRS:
        return REPO_ROOT / rel
    cached = _resolved.get(rel)
    if cached is not None and cached.exists():
        return cached
    found = sources(rel)
    if not found:
        return REPO_ROOT / rel
    if len(found) == 1:
        out = found[0]
    else:
        out = _merged_path(rel, found)
    _resolved[rel] = out
    return out


def resolve_repo_path(value: str | os.PathLike[str]) -> Path:
    """An absolute path stays; a relative one resolves through the layers."""
    p = Path(value)
    return p if p.is_absolute() else path(p)


# -- merging ---------------------------------------------------------------
def _split(path_: Path) -> tuple[list[str], list[str]]:
    """``(comment lines, data lines)`` of a CSV (header is the first data line)."""
    comments: list[str] = []
    data: list[str] = []
    with path_.open(encoding="utf-8", newline="") as fh:
        for line in fh:
            if not line.strip():
                continue
            if line.lstrip().startswith("#"):
                comments.append(line if line.endswith("\n") else line + "\n")
            else:
                data.append(line)
    return comments, data


def merge_tables(rel: str, files: list[Path]) -> str:
    """The merged text of ``files`` (core first) for table ``rel``."""
    key_cols = KEY_COLUMNS.get(rel)
    comments: list[str] = []
    header: list[str] | None = None
    layers: list[list[dict[str, str]]] = []
    for f in files:
        c, data = _split(f)
        comments.extend(c)
        if not data:
            layers.append([])
            continue
        reader = csv.DictReader(data)
        if header is None:
            header = list(reader.fieldnames or [])
        layers.append(
            [{col: (r.get(col) or "") for col in header} for r in reader]
        )
    if header is None:
        return "".join(comments)
    cols = key_cols or (header[0],)
    for col in cols:
        if col not in header:
            raise LayerError(f"{rel}: merge key column {col!r} not in {header}")

    def key(r: dict[str, str]) -> tuple[str, ...]:
        return tuple(r[c] for c in cols)

    current = layers[0]
    for extra in layers[1:]:
        grouped: dict[tuple[str, ...], list[dict[str, str]]] = {}
        for r in extra:
            grouped.setdefault(key(r), []).append(r)
        merged: list[dict[str, str]] = []
        placed: set[tuple[str, ...]] = set()
        for r in current:
            k = key(r)
            if k in grouped:
                if k not in placed:
                    merged.extend(grouped[k])
                    placed.add(k)
            else:
                merged.append(r)
        for k, rs in grouped.items():
            if k not in placed:
                merged.extend(rs)
        current = merged
    buf = io.StringIO()
    buf.writelines(comments)
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(header)
    for r in current:
        w.writerow([r[c] for c in header])
    return buf.getvalue()


def _merged_path(rel: str, files: list[Path]) -> Path:
    global _cache_dir
    if _cache_dir is None:
        _cache_dir = Path(tempfile.mkdtemp(prefix="ck2ck3-layers-"))
        atexit.register(_drop_cache)
    dest = _cache_dir / rel
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(merge_tables(rel, files), encoding="utf-8", newline="")
    return dest


def _drop_cache() -> None:
    global _cache_dir
    if _cache_dir is not None:
        shutil.rmtree(_cache_dir, ignore_errors=True)
        _cache_dir = None
