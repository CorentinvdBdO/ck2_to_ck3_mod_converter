"""Step ``economy``: potential trade goods per converted county (CK3 1.21).

Without ``common/trade/county_potential_trade_goods`` no county of the map can
build a resource district (``has_potential_for_trade_good``). ``tc_template``
shadows vanilla's file (13,953 vanilla county refs); this writes our own, drawn
from vanilla's measured P(good | capital terrain). Rules: ``docs/step_economy.md``.
Needs the ``map`` step's ``common/province_terrain`` output; skips without it.
"""

from __future__ import annotations

import csv

from .. import layers, overrides
from ..context import Context, StepResult
from ..titles import economy
from ..titles.text import with_bom

DESCRIPTION = "county potential trade goods (1.21 economy), from vanilla's terrain-conditioned shares"

OUTPUTS: tuple[str, ...] = (
    "common/trade/county_potential_trade_goods/{prefix}_county_trade_goods.txt",
)


def _capital_counties(ctx: Context) -> dict[str, int]:
    """``{county: ck3 province id of its capital barony}`` from the state CSVs."""
    state = ctx.config.state_dir
    barony_set, id_map = state / "barony_set.csv", state / "province_id_map.csv"
    if not (barony_set.is_file() and id_map.is_file()):
        return {}
    province_of: dict[str, int] = {}
    with id_map.open(newline="", encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            if row.get("kind") == "barony" and row.get("barony"):
                province_of[row["barony"]] = int(row["ck3_id"])
    # the capital barony; a county whose capital was demoted (no province) falls back
    # to its first placed barony, so every county with a province gets goods
    capital: dict[str, int] = {}
    first: dict[str, int] = {}
    with barony_set.open(newline="", encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            pid = province_of.get(row["barony"])
            if pid is None or row.get("status", "").lower() != "placed":
                continue
            first.setdefault(row["county"], pid)
            if row.get("capital") == "yes":
                capital.setdefault(row["county"], pid)
    return {**first, **capital}


def run(ctx: Context) -> StepResult:
    prefix = ctx.config.prefix
    terrain_file = ctx.out_path("common", "province_terrain", f"{prefix}_province_terrain.txt")
    capitals = _capital_counties(ctx)
    if not capitals or not terrain_file.is_file():
        return StepResult(
            summary="skipped: needs the map step's province_terrain and state/barony_set.csv",
            skipped=True,
        )
    terrain = economy.read_province_terrain(terrain_file.read_text(encoding="utf-8-sig"))
    default = "plains"
    m = [ln for ln in terrain_file.read_text(encoding="utf-8-sig").splitlines() if ln.startswith("default_land")]
    if m:
        default = m[0].split("=", 1)[1].strip()
    terrain_of = {c: terrain.get(pid, default) for c, pid in capitals.items()}

    table = economy.terrain_probabilities(
        economy.read_table(layers.path("mappings/trade_good_by_terrain.csv"))
    )
    pinned: dict[str, list[str]] = {}
    for row in overrides.read_rows(ctx.config, "county_trade_goods.csv"):
        county, good = (row.get("county") or "").strip(), (row.get("trade_good") or "").strip()
        if county and good:
            pinned.setdefault(county, []).append(good)

    goods = economy.potential_goods(terrain_of, table, pinned)
    text = economy.render(
        goods,
        ctx.header("vanilla county_potential_trade_goods shares by capital terrain")
        + "# Potential trade goods per county: a good is listed when a stable hash of\n"
        "# (county, good) falls under vanilla's share of counties of that capital terrain\n"
        "# that list it. At least one per county, as in vanilla. docs/step_economy.md\n",
    )
    ctx.write_text(
        f"common/trade/county_potential_trade_goods/{prefix}_county_trade_goods.txt",
        with_bom(text),
    )
    refs = sum(len(v) for v in goods.values())
    return StepResult(
        summary=f"{len(goods)} counties, {refs} county->good entries ({len(pinned)} pinned)"
    )
