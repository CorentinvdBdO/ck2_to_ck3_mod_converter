"""CK3 1.21 economy seeding: holding districts and county trade goods.

CK3 1.21 removed development. A holding's economy is its ``districts`` block
(``history/provinces``) and a county's resource districts need
``has_potential_for_trade_good`` from ``common/trade/county_potential_trade_goods``
(``common/districts/resource_districts.txt``, ``can_construct_potential``).

CK2 supplies the holding *type* and nothing else for most mods (Faerun writes no
building history, no tech or wealth per province), so the converter never invents
buildings. It derives two things:

* the **holding district** a holding type fixes (``common/holdings``
  ``primary_district``, read from the install, never hard-coded);
* the **potential trade goods** of every converted county, drawn from vanilla's own
  measured P(good | capital terrain) (``mappings/trade_good_by_terrain.csv``,
  ``scripts/survey_vanilla_economy_121.py``) with a deterministic hash, so a
  re-run is byte-identical; ``overrides/county_trade_goods.csv`` pins a county.
"""

from __future__ import annotations

import csv
import hashlib
import re
from collections.abc import Iterable, Mapping
from pathlib import Path

from ..pdx import Block, parse_file


def holding_districts(game: Path) -> dict[str, str]:
    """``{holding type: primary_district}`` from the install's ``common/holdings``."""
    out: dict[str, str] = {}
    folder = game / "common" / "holdings"
    if not folder.is_dir():
        return out
    for path in sorted(folder.glob("*.txt")):
        for node in parse_file(path).nodes():
            if isinstance(node.value, Block):
                district = node.value.get("primary_district")
                if district:
                    out[node.key] = str(district)
    return out


def read_table(path: Path) -> list[dict[str, str]]:
    """A ``#``-commented CSV, header first."""
    with path.open(encoding="utf-8", newline="") as handle:
        lines = [ln for ln in handle if ln.strip() and not ln.lstrip().startswith("#")]
    return list(csv.DictReader(lines))


def terrain_probabilities(rows: Iterable[Mapping[str, str]]) -> dict[str, dict[str, float]]:
    out: dict[str, dict[str, float]] = {}
    for row in rows:
        out.setdefault(row["terrain"], {})[row["trade_good"]] = float(row["p"])
    return out


def _score(county: str, good: str) -> float:
    """A stable uniform draw in (0, 1] for one (county, good) pair."""
    digest = hashlib.sha1(f"{county}|{good}".encode()).digest()
    return (int.from_bytes(digest[:8], "big") + 1) / 2**64


def draw_goods(county: str, probs: Mapping[str, float]) -> list[str]:
    """Goods a county lists: each good when its draw is under its probability;
    at least one (every vanilla county lists >= 1): the best ``draw / p`` otherwise."""
    chosen = [g for g, p in sorted(probs.items()) if p > 0 and _score(county, g) <= p]
    if chosen or not probs:
        return chosen
    best = min((g for g, p in probs.items() if p > 0), key=lambda g: (_score(county, g) / probs[g], g))
    return [best]


def potential_goods(
    terrain_of_county: Mapping[str, str],
    table: Mapping[str, Mapping[str, float]],
    pinned: Mapping[str, list[str]],
    *,
    fallback_terrain: str = "plains",
) -> dict[str, list[str]]:
    """``{county: [trade good, ...]}``; a pinned county keeps exactly its pins."""
    out: dict[str, list[str]] = {}
    for county in sorted(terrain_of_county):
        if county in pinned:
            out[county] = list(pinned[county])
            continue
        probs = table.get(terrain_of_county[county]) or table.get(fallback_terrain) or {}
        out[county] = draw_goods(county, probs)
    return out


def render(goods: Mapping[str, list[str]], header: str) -> str:
    """``trade_good_x = { counties = { c_a c_b } }`` blocks, one per good."""
    by_good: dict[str, list[str]] = {}
    for county, lst in goods.items():
        for good in lst:
            by_good.setdefault(good, []).append(county)
    lines = [header.rstrip("\n"), ""]
    for good in sorted(by_good):
        lines.append(f"{good} = {{")
        lines.append("\tcounties = {")
        for chunk in _chunks(sorted(by_good[good]), 8):
            lines.append("\t\t" + " ".join(chunk))
        lines.append("\t}")
        lines.append("}")
    return "\n".join(lines) + "\n"


def _chunks(items: list[str], n: int) -> Iterable[list[str]]:
    for i in range(0, len(items), n):
        yield items[i : i + n]


_TERRAIN_LINE = re.compile(r"^\s*(\d+)\s*=\s*(\w+)", re.M)


def read_province_terrain(text: str) -> dict[int, str]:
    """``common/province_terrain`` ``<id>=<terrain>`` lines."""
    return {int(m.group(1)): m.group(2) for m in _TERRAIN_LINE.finditer(text)}


# -- CK2 economy technology -> province_size ---------------------------------


def read_economy_tech(folder: Path) -> dict[str, list[tuple[int, float]]]:
    """``{title: [(year, economy level), ...]}`` from CK2 ``history/technology/*.txt``.

    Each file is ``technology = { titles = { d_a d_b } <year> = { military economy
    culture } ... }``; the titles share the dated levels."""
    out: dict[str, list[tuple[int, float]]] = {}
    if not folder.is_dir():
        return out
    for path in sorted(folder.glob("*.txt")):
        for top in parse_file(path, lenient=True).nodes("technology"):
            if not isinstance(top.value, Block):
                continue
            titles = top.value.get("titles")
            levels: list[tuple[int, float]] = []
            for node in top.value.nodes():
                if str(node.key).isdigit() and isinstance(node.value, Block):
                    eco = node.value.get("economy")
                    if eco is not None:
                        levels.append((int(node.key), float(eco)))
            if not isinstance(titles, Block):
                continue
            for title in titles.list_values():
                out.setdefault(str(title), []).extend(sorted(levels))
    return out


def level_at(entries: list[tuple[int, float]], year: int) -> float | None:
    """The latest entry at or before ``year`` (CK2 steps between dated entries)."""
    best = None
    for y, v in sorted(entries):
        if y <= year:
            best = v
    return best


def county_levels(
    tech: Mapping[str, list[tuple[int, float]]],
    ancestors: Mapping[str, list[str]],
    year: int,
) -> dict[str, float]:
    """Economy level per county: its own title's entry, else the nearest
    de jure ancestor's (duchy, kingdom, empire). Counties with none are absent."""
    out: dict[str, float] = {}
    for county, chain in ancestors.items():
        for title in chain:
            if title in tech:
                v = level_at(tech[title], year)
                if v is not None:
                    out[county] = v
                    break
    return out


def size_distribution(rows: Iterable[Mapping[str, str]]) -> list[tuple[int, int]]:
    return sorted((int(r["province_size"]), int(r["n"])) for r in rows)


def sizes_by_rank(
    levels: Mapping[str, float], distribution: list[tuple[int, int]]
) -> dict[str, int]:
    """Quantile-match: a county at mid-rank percentile q of the economy levels gets
    the vanilla ``province_size`` at quantile q of ``distribution``. Ties share
    their average rank, so equal tech never gets unequal sizes."""
    if not levels or not distribution:
        return {}
    total = sum(n for _, n in distribution)
    values = sorted(levels.values())
    n = len(values)

    def percentile(v: float) -> float:
        lo = sum(1 for x in values if x < v)
        eq = sum(1 for x in values if x == v)
        return (lo + eq / 2) / n

    cumulative = []
    run = 0
    for size, count in distribution:
        run += count
        cumulative.append((run / total, size))

    out: dict[str, int] = {}
    for county, v in levels.items():
        q = percentile(v)
        out[county] = next((size for edge, size in cumulative if q <= edge), cumulative[-1][1])
    return out


def ancestors_of_counties(roots) -> dict[str, list[str]]:
    """``{county: [county, duchy, kingdom, empire]}`` along the de jure chain."""
    out: dict[str, list[str]] = {}

    def walk(title, chain: list[str]) -> None:
        chain = [title.id, *chain]
        if title.prefix == "c":
            out[title.id] = chain
            return
        for child in title.children:
            walk(child, chain)

    for root in roots:
        walk(root, [])
    return out
