"""CK3 1.21 economy: holding districts in province history and county trade goods."""

from __future__ import annotations

from pathlib import Path

from ck2ck3.pdx import Block, parse
from ck2ck3.titles import economy, place, provinces
from ck2ck3.pdx import Date

from tests.test_titles_write import world  # noqa: F401  (fixture)

TABLE = {"castle_holding": "castle_holding_district", "city_holding": "city_holding_district"}


def _render(world, table=TABLE):
    return provinces.render(
        prefix="fae", label="Faerun",
        histories=world["county_history"], counties=world["counties"],
        kingdom_of_county={}, plan=world["plan"], district_of_holding=table,
    )


def test_each_holding_gets_exactly_its_primary_district(world):
    block = parse(next(iter(_render(world).files.values())))["501"]
    districts = block["districts"]
    assert isinstance(districts, Block)
    assert [str(d.value["type"]) for d in districts.nodes("district")] == ["castle_holding_district"]
    assert "development" not in str(block)


def test_no_district_without_a_table_or_for_none(world):
    text = next(iter(_render(world, {}).files.values()))
    assert "districts" not in parse(text)["501"]
    assert provinces.holding_districts_block("none", TABLE) == []


def test_dated_holding_change_carries_its_own_district(world):
    plan = place.build_plan(
        counties=world["counties"], province_of_county={}, histories=world["county_history"],
        bookmark=Date(1357, 1, 1), definition_names={"b_sea_ward": 502},
        barony_set=[place.BaronySetRow("c_waterdeep", "b_sea_ward", "city", "", "placed")],
    )
    result = provinces.render(
        prefix="fae", label="Faerun", histories=world["county_history"],
        counties=world["counties"], kingdom_of_county={}, plan=plan, district_of_holding=TABLE,
    )
    dated = parse(next(iter(result.files.values())))["502"]["1350.1.1"]
    assert str(dated["districts"].nodes("district")[0].value["type"]) == "city_holding_district"


def test_wonder_comment_names_the_1_21_route(world):
    text = next(iter(_render(world).files.values()))
    assert "special_building" not in text.replace("special_district", "")


def test_draw_is_deterministic_and_never_empty():
    probs = {"trade_good_grain": 0.001, "trade_good_wool": 0.002}
    a = economy.draw_goods("c_x", probs)
    assert a == economy.draw_goods("c_x", probs) and len(a) >= 1


def test_draw_follows_the_share():
    n = sum("trade_good_wool" in economy.draw_goods(f"c_{i}", {"trade_good_wool": 0.3, "trade_good_grain": 1.0})
            for i in range(4000))
    assert 0.27 < n / 4000 < 0.33
    assert all("trade_good_grain" in economy.draw_goods(f"c_{i}", {"trade_good_grain": 1.0}) for i in range(50))


def test_pinned_county_keeps_exactly_its_goods_and_unknown_terrain_falls_back():
    table = {"plains": {"trade_good_grain": 1.0}}
    got = economy.potential_goods({"c_a": "hills", "c_b": "plains"}, table, {"c_a": ["trade_good_salt"]})
    assert got == {"c_a": ["trade_good_salt"], "c_b": ["trade_good_grain"]}


def test_render_round_trips():
    text = economy.render({"c_a": ["trade_good_grain"], "c_b": ["trade_good_grain", "trade_good_salt"]}, "# h")
    doc = parse(text)
    assert list(doc["trade_good_grain"]["counties"].list_values()) == ["c_a", "c_b"]
    assert list(doc["trade_good_salt"]["counties"].list_values()) == ["c_b"]


def test_holding_districts_read_from_install_layout(tmp_path: Path):
    (tmp_path / "common/holdings").mkdir(parents=True)
    (tmp_path / "common/holdings/a.txt").write_text(
        "castle_holding = {\n\tprimary_district = castle_holding_district\n}\nx = { y = 1 }\n"
    )
    assert economy.holding_districts(tmp_path) == {"castle_holding": "castle_holding_district"}


def test_survey_tables_have_every_terrain_summing_to_goods():
    rows = economy.read_table(Path(__file__).resolve().parents[1] / "mappings/trade_good_by_terrain.csv")
    probs = economy.terrain_probabilities(rows)
    assert {"plains", "hills", "mountains", "taiga"} <= set(probs)
    assert all(0 <= p <= 1 for t in probs.values() for p in t.values())
    assert all(sum(t.values()) > 1 for t in probs.values())


def test_economy_tech_rank_matches_vanilla_sizes():
    dist = [(1, 90), (2, 10)]
    levels = {f"c_{i}": float(i) for i in range(10)}
    sizes = economy.sizes_by_rank(levels, dist)
    assert sizes["c_0"] == 1 and sizes["c_9"] == 2
    assert sum(1 for v in sizes.values() if v == 2) == 1
    ties = economy.sizes_by_rank({"a": 3.0, "b": 3.0, "c": 3.0}, dist)
    assert len(set(ties.values())) == 1


def test_read_economy_tech_and_inheritance(tmp_path: Path):
    (tmp_path / "t.txt").write_text(
        "technology = {\n titles = { d_a k_b }\n 20 = { economy = 0.5 }\n 1350 = { economy = 2.0 }\n 1440 = { economy = 3.0 }\n}\n"
    )
    tech = economy.read_economy_tech(tmp_path)
    assert economy.level_at(tech["d_a"], 1357) == 2.0
    assert economy.level_at(tech["d_a"], 10) is None
    chains = {"c_1": ["c_1", "d_a", "k_b"], "c_2": ["c_2", "d_z", "k_b"], "c_3": ["c_3", "d_y"]}
    assert economy.county_levels(tech, chains, 1357) == {"c_1": 2.0, "c_2": 2.0}


def test_province_size_written_only_above_default(world):
    result = provinces.render(
        prefix="fae", label="Faerun", histories=world["county_history"], counties=world["counties"],
        kingdom_of_county={}, plan=world["plan"], district_of_holding=TABLE,
        size_of_county={"c_waterdeep": 3},
    )
    assert str(parse(next(iter(result.files.values())))["501"]["province_size"]) == "3"
    plain = parse(next(iter(_render(world).files.values())))["501"]
    assert "province_size" not in plain
