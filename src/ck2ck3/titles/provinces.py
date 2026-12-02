"""``history/provinces`` from CK2 province history, one block per barony.

The structural change: a CK2 province is a **county** whose body lists its
baronies as holding types; a CK3 province **is** a barony.  So one CK2 file
becomes one block per *placed* barony of that county, each repeating the
county's culture and faith and carrying only its own holding.

Layout follows vanilla: top-level ``culture`` / ``religion`` / ``holding``
plus dated blocks for later changes (`verified`
``history/provinces/k_sardinia.txt:33-46``; dated ``holding`` is legal and used
1538 times in vanilla).  Files are grouped by de jure kingdom, the way vanilla
groups its 177 files for ~11k provinces.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field

from ..pdx import Date
from .ck2read import Ck2ProvinceHistory
from .place import PlacementPlan
from .tables import map_holding
from .text import Lines

#: CK2 dated province keys with no CK3 province-history home.  Value = the
#: reason written into the generated file next to the province block.
DATED_COMMENT_ONLY: dict[str, str] = {
    "capital": "CK2 moved the county capital; CK3 uses set_capital_county on the title",
    "name": "CK3 has no dated province name; the title carries the name",
    "remove_settlement": "converted to holding = none at the same date",
    "build_wonder": "{mod} wonder; CK3 1.21 route is special_district_slot / a special district",
    "build_wonder_upgrade": "{mod} wonder upgrade; CK3 1.21 route is a building level inside that district",
    "set_wonder_stage": "{mod} wonder stage; no CK3 equivalent",
    "set_wonder_damaged": "no CK3 equivalent",
    "destroy_wonder": "no CK3 equivalent",
    "max_settlements": "CK3 has no settlement-slot count: the barony count is the slot count",
    "disease": "CK3 epidemics are common/epidemics, not province history",
    "add_province_modifier": "province modifiers are not CK3 province history",
    "remove_province_modifier": "province modifiers are not CK3 province history",
    "set_province_flag": "CK2 flags become CK3 variables (lane events-decisions)",
    "add_building": "{mod} writes no building history; nothing to convert",
    "remove_building": "{mod} writes no building history; nothing to convert",
}

HEADER = (
    "# CK3 province history, converted from CK2 history/provinces.",
    "# A CK3 province IS a barony, so one CK2 county file becomes one block per",
    "# placed barony; culture and faith are the county's, repeated per barony.",
    "# terrain is NOT written here: common/province_terrain owns the bulk data",
    "# (mappings/title_fields.csv, history/provinces terrain row) and the map step",
    "# already emits it. max_settlements is dropped: in CK3 the number of",
    "# baronies in a county IS the holding-slot count.",
    "# {mod} writes no CK2 building history at all, so there are no buildings.",
    "# CK3 1.21 has no development: a holding's economy is its `districts` block.",
    "# CK2 supplies only the holding type, so each holding gets the one district",
    "# that type fixes (common/holdings primary_district), at level 1, and nothing",
    "# else. province_size (only when > 1, the default) comes from the county's CK2",
    "# economy technology at the bookmark, rank-matched to vanilla's own sizes.",
    "# CK2 military/culture technology has no 1.21 province equivalent (docs/step_economy.md).",
)


@dataclass
class ProvinceResult:
    #: relative path -> file text
    files: dict[str, str] = field(default_factory=dict)
    counts: dict[str, int] = field(default_factory=dict)
    warnings: list[str] = field(default_factory=list)


def _key(date: Date) -> tuple[int, int, int]:
    return (date.year, date.month, date.day)


def holding_districts_block(holding: str, table: Mapping[str, str]) -> list[str]:
    """The ``districts`` block a holding type fixes, as relative-indent lines.

    Empty when ``table`` has no district for it (``none``, an unknown type)."""
    district = table.get(holding)
    if not district:
        return []
    return [
        "districts = {",
        "\tdistrict = {",
        f"\t\ttype = {district}",
        "\t}",
        "}",
    ]


def _emit(out: Lines, indent: int, lines: list[str]) -> None:
    for text in lines:
        out.line(indent, text)


def render_county(
    history: Ck2ProvinceHistory,
    baronies: list[str],
    plan: PlacementPlan,
    *,
    out: Lines,
    label: str,
    district_of_holding: Mapping[str, str] | None = None,
    province_size: int = 1,
) -> tuple[int, list[str]]:
    """Append every placed barony of one CK2 county.  Returns (blocks, warnings)."""
    warnings: list[str] = []
    written = 0
    districts = district_of_holding or {}
    culture_changes = [
        (d, k, v) for d, k, v in history.dated if k in ("culture", "religion")
    ]
    other = [(d, k, v) for d, k, v in history.dated if k not in ("culture", "religion")]
    removals = {
        (_key(d), str(v)) for d, k, v in history.dated if k == "remove_settlement"
    }

    for barony in baronies:
        placement = plan.get(barony)
        if placement is None or not placement.placed:
            continue
        pid = placement.province
        out.line(0, f"{pid} = {{\t# {barony}, {history.title or '?'}")
        if history.culture:
            out.line(1, f"culture = {history.culture}")
        if history.religion:
            out.line(1, f"religion = {history.religion}")
        start = history.holdings.get(barony)
        if start:
            ck3, note = map_holding(start)
            if ck3 is None:
                warnings.append(
                    f"{barony}: CK2 holding {start!r} has no CK3 holding type"
                )
                out.comment(1, f"CK2 {barony} = {start} has no CK3 holding type")
                out.line(1, "holding = none")
            else:
                out.line(1, f"holding = {ck3}" + (f"\t# {note}" if note else ""))
                if province_size > 1:
                    out.line(
                        1,
                        f"province_size = {province_size}"
                        f"\t# CK2 economy technology, rank-matched to vanilla",
                    )
                _emit(out, 1, holding_districts_block(ck3, districts))
        else:
            out.comment(
                1,
                f"CK2 built {barony} on {placement.built} - holding starts as none",
            )
            out.line(1, "holding = none")

        dated: dict[tuple[int, int, int], list[str]] = {}
        # CK2 may set the same barony twice on one date (b_x = city then
        # b_x = ct_spelljammer_port); CK3 warns about a redefined field in one
        # block (ck3-tiger warning(duplicate-field)), so the last value wins.
        holding_at: dict[tuple[int, int, int], str] = {}
        district_at: dict[tuple[int, int, int], list[str]] = {}
        for date, bid, holding in history.holding_changes:
            if bid != barony:
                continue
            ck3, note = map_holding(holding)
            if ck3 is None:
                warnings.append(
                    f"{barony}: CK2 holding {holding!r} at {date} has no CK3 type"
                )
                continue
            holding_at[_key(date)] = (
                f"holding = {ck3}" + (f"\t# CK2 {holding}" if note else "")
            )
            district_at[_key(date)] = holding_districts_block(ck3, districts)
        for date, name in removals:
            if name == barony:
                holding_at[date] = "holding = none\t# CK2 remove_settlement"
                district_at[date] = []
        for stamp, line in holding_at.items():
            dated.setdefault(stamp, []).append(line)
            dated[stamp].extend(district_at.get(stamp, []))
        for date, key, value in culture_changes:
            dated.setdefault(_key(date), []).append(f"{key} = {value}")
        for stamp in sorted(dated):
            out.line(1, f"{stamp[0]}.{stamp[1]}.{stamp[2]} = {{")
            for line in dated[stamp]:
                out.line(2, line)
            out.line(1, "}")
        for date, key, value in other:
            reason = DATED_COMMENT_ONLY.get(key)
            if reason:
                reason = reason.replace("{mod}", label)
            if reason is None:
                reason = "no CK3 province-history equivalent"
            out.comment(1, f"CK2 {date} {key} = {value} - {reason}")
        out.line(0, "}")
        written += 1
    return written, warnings


def render(
    *,
    histories: Mapping[str, Ck2ProvinceHistory],
    counties: Mapping[str, list[str]],
    kingdom_of_county: Mapping[str, str],
    plan: PlacementPlan,
    prefix: str,
    label: str,
    district_of_holding: Mapping[str, str] | None = None,
    size_of_county: Mapping[str, int] | None = None,
) -> ProvinceResult:
    """Render every ``history/provinces`` file, grouped by de jure kingdom."""
    result = ProvinceResult()
    grouped: dict[str, list[str]] = {}
    for county in counties:
        if county not in histories:
            continue
        kingdom = kingdom_of_county.get(county) or f"{prefix}_orphans"
        grouped.setdefault(kingdom, []).append(county)

    total = 0
    for kingdom, county_ids in sorted(grouped.items()):
        out = Lines()
        for line in HEADER:
            line = line.replace("{mod}", label)
            out.raw(line)
        out.raw(f"# de jure kingdom: {kingdom}")
        out.raw("")
        blocks = 0
        for county in sorted(county_ids):
            written, warnings = render_county(
                histories[county], counties[county], plan, out=out, label=label,
                district_of_holding=district_of_holding,
                province_size=(size_of_county or {}).get(county, 1),
            )
            blocks += written
            result.warnings.extend(warnings)
        if not blocks:
            continue
        result.files[f"history/provinces/{prefix}_{kingdom}.txt"] = out.text()
        total += blocks
    result.counts = {"province_blocks": total, "files": len(result.files)}
    return result
