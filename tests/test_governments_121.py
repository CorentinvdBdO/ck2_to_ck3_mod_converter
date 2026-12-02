"""Lane governments-121: CK2 governments onto CK3 1.21's real set."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

from ck2ck3 import layers
from ck2ck3.titles import ck2read, model, place, tables

REPO = Path(__file__).resolve().parents[1]
GAME = Path("/home/cvdbdo/.local/share/Steam/steamapps/common/Crusader Kings III/game")
RULES = [
    ("religion", "padhran", "feudal_government", "theocratic_feudal"),
    ("culture", "shu", "feudal_government", "theocratic_feudal"),
    ("culture_group", "fiendish_group", "feudal_government", "x"),
]


def derive(title_id="c_x", **kw):
    kw.setdefault("keywords", {})
    kw.setdefault("mod", "Faerun")
    return tables.derive_government(title_id=title_id, **kw)


# -- the holding rule -------------------------------------------------------
@pytest.mark.parametrize("title_id", ["c_x", "d_x", "k_x", "e_x"])
def test_temple_capital_title_is_a_theocracy(title_id):
    choice = derive(title_id, capital_holding="church_holding", holder_rules=RULES)
    assert choice.government == "theocracy_government"
    assert choice.derived is True
    assert "temple" in choice.reason


def test_a_barony_never_gets_a_derived_government():
    assert derive("b_x", capital_holding="church_holding").government == "feudal_government"


@pytest.mark.parametrize("holding", [None, "castle_holding", "city_holding"])
def test_other_capitals_stay_feudal(holding):
    assert derive(capital_holding=holding).government == "feudal_government"


@pytest.mark.parametrize(
    "holder",
    [
        tables.HolderFacts(religion="padhran"),
        tables.HolderFacts(culture="shu"),
        tables.HolderFacts(culture="x", culture_group="fiendish_group"),
    ],
)
def test_carved_out_holders_stay_feudal_on_a_temple_capital(holder):
    choice = derive(capital_holding="church_holding", holder=holder, holder_rules=RULES)
    assert choice.government == "feudal_government"
    assert "carved out" in choice.reason


def test_an_ordinary_holder_is_not_carved_out():
    holder = tables.HolderFacts(religion="selune", culture="chondathan")
    choice = derive(capital_holding="church_holding", holder=holder, holder_rules=RULES)
    assert choice.government == "theocracy_government"


def test_explicit_ck2_government_and_flags_outrank_the_holding_rule():
    mapping = tables.load_government_map(REPO / "mappings" / "government_map.csv")
    choice = derive(
        capital_holding="church_holding",
        explicit_ck2="merchant_republic_government",
        government_map=mapping,
    )
    assert choice.government == "republic_government"
    assert derive(keywords={"tribe": True}, capital_holding="church_holding").government == "tribal_government"


def test_explicit_ck2_theocracies_and_republics_map_without_a_dlc_fallback():
    mapping = tables.load_government_map(layers.path("mappings/government_map.csv"))
    assert mapping["theocracy_government"] == "theocracy_government"
    assert mapping["baron_theocracy_government"] == "theocracy_government"
    assert mapping["republic_government"] == "republic_government"
    assert mapping["merchant_republic_government"] == "republic_government"
    assert mapping["yikaria_government"] == "theocracy_government"


def test_mercenary_bands_are_adventurer_camps_and_orders_are_engine_objects():
    assert derive(keywords={"mercenary": True}).government == "landless_adventurer_government"
    # lane landless-titles-121: the order's government is the engine's, never written
    assert derive(keywords={"holy_order": True}).government == "holy_order_government"
    assert tables.ENGINE_GOVERNMENTS.isdisjoint(tables.HISTORY_GOVERNMENTS)
    assert {"theocracy_government", "republic_government", "merchant_government",
            "ecclesiastical_government"} <= tables.HISTORY_GOVERNMENTS


# -- the tribal rule ---------------------------------------------------------
@pytest.mark.parametrize("title_id", ["c_x", "d_x", "k_x", "e_x"])
def test_tribal_capital_title_is_tribal(title_id):
    choice = derive(title_id, capital_holding="tribal_holding")
    assert choice.government == "tribal_government"
    assert "tribal_holding" in choice.reason


def test_a_barony_with_a_tribal_holding_stays_underived():
    assert derive("b_x", capital_holding="tribal_holding").government == "feudal_government"


def test_nomad_explicit_government_outranks_a_tribal_capital():
    mapping = tables.load_government_map(layers.path("mappings/government_map.csv"))
    choice = derive(capital_holding="tribal_holding", explicit_ck2="nomadic_tribal_government",
                    government_map=mapping)
    assert choice.government == "nomad_government"


@pytest.mark.parametrize(
    "ck2,expected",
    [
        ("succ_gavelkind", "confederate_partition_succession_law"),
        ("succ_primogeniture", "confederate_partition_succession_law"),
        ("succ_ultimogeniture", "confederate_partition_succession_law"),
        ("succ_nomad_succession", "confederate_partition_succession_law"),
        ("succ_open_elective", "confederate_partition_succession_law"),
        ("succ_feudal_elective", "tribal_elective_succession_law"),
        ("succ_hre_elective", "tribal_elective_succession_law"),
        ("succ_tanistry", "gaelic_elective_succession_law"),
        ("succ_ordning", "tribal_elective_succession_law"),
        ("succ_elective_gavelkind", "confederate_partition_succession_law"),
    ],
)
def test_tribal_titles_only_get_laws_a_tribal_ruler_can_hold(ck2, expected):
    result = tables.map_succession_laws([ck2], government="tribal_government")
    assert result.laws == [expected]


def test_a_feudal_title_keeps_its_laws():
    assert tables.map_succession_laws(["succ_gavelkind"], government="feudal_government").laws == [
        "partition_succession_law"]


# -- ecclesiastical ----------------------------------------------------------
ECC = frozenset({"orthodox", "the_path"})


@pytest.mark.parametrize("religion", ["orthodox", "the_path"])
def test_listed_religion_temple_title_is_ecclesiastical(religion):
    choice = derive(capital_holding="church_holding", holder=tables.HolderFacts(religion=religion),
                    ecclesiastical_religions=ECC)
    assert choice.government == "ecclesiastical_government"


def test_unlisted_religion_stays_theocracy():
    choice = derive(capital_holding="church_holding", holder=tables.HolderFacts(religion="natural"),
                    ecclesiastical_religions=ECC)
    assert choice.government == "theocracy_government"


def test_religious_head_and_explicit_theocracy_also_follow_the_religion():
    mapping = tables.load_government_map(layers.path("mappings/government_map.csv"))
    holder = tables.HolderFacts(religion="orthodox")
    assert derive(keywords={"controls_religion": True}, holder=holder,
                  ecclesiastical_religions=ECC).government == "ecclesiastical_government"
    assert derive(explicit_ck2="theocracy_government", government_map=mapping, holder=holder,
                  ecclesiastical_religions=ECC).government == "ecclesiastical_government"
    assert derive(explicit_ck2="theocracy_government", government_map=mapping,
                  ecclesiastical_religions=ECC).government == "theocracy_government"


def test_bishop_law_is_kept_on_an_ecclesiastical_title():
    result = tables.map_succession_laws(["succ_divine_cleric"], government="ecclesiastical_government")
    assert result.laws == ["bishop_theocratic_succession_law"]


def test_ecclesiastical_tables_are_layered():
    rows = tables.load_ecclesiastical_religions(layers.path("overrides/ecclesiastical_religions.csv"))
    assert {"catholic", "orthodox", "the_path", "animist"} <= rows


# -- laws -------------------------------------------------------------------
def test_patrician_elective_is_republican_election_for_a_republic():
    result = tables.map_succession_laws(["succ_patrician_elective"], government="republic_government")
    assert result.laws == ["republican_elective_succession_law"]


def test_patrician_elective_falls_back_on_a_feudal_title():
    result = tables.map_succession_laws(["succ_patrician_elective"], government="feudal_government")
    assert result.laws == ["feudal_elective_succession_law"]
    assert result.notes


def test_bishop_law_is_kept_on_a_theocracy():
    result = tables.map_succession_laws(["succ_divine_cleric"], government="theocracy_government")
    assert result.laws == ["bishop_theocratic_succession_law"]


# -- the model --------------------------------------------------------------
def _title(tid, parent=None, capital=None):
    return ck2read.Ck2Title(id=tid, tier=0, capital=capital, parent=parent)


def _plan(holding):
    return place.PlacementPlan(
        mode="t",
        by_barony={"b_a": place.Placement("b_a", "c_a", 7, holding, None, "placed")},
        by_county={"c_a": ["b_a"]},
    )


@pytest.mark.parametrize(
    "raw,expected",
    [("temple", "church_holding"), ("church_holding", "church_holding"),
     ("city", "city_holding"), ("castle", "castle_holding")],
)
def test_capital_holding_of_a_county_and_its_duchy(raw, expected):
    kw = dict(plan=_plan(raw), county_of_province={7: "c_a"}, own_county={"d_a": "c_a"},
              live=frozenset({"c_a", "d_a", "b_a"}))
    assert model.capital_holding_of(_title("c_a"), **kw) == expected
    assert model.capital_holding_of(_title("d_a", capital="7"), **kw) == expected
    assert model.capital_holding_of(_title("d_a"), **kw) == expected
    assert model.capital_holding_of(_title("b_a"), **kw) is None


def test_holder_at_bookmark_takes_the_latest_span_not_after_it():
    spans = {"c_a": [((1300, 1, 1), "1"), ((1350, 1, 1), "2"), ((1400, 1, 1), "3")]}
    from ck2ck3.pdx import Date
    assert model.holder_at_bookmark(spans, "c_a", Date(1357, 1, 1)) == "2"
    assert model.holder_at_bookmark(spans, "c_a", Date(1200, 1, 1)) is None


def test_character_index_reads_culture_and_religion(tmp_path):
    (tmp_path / "c.txt").write_text(
        '1 = {\n\tname = "A"\n\tculture = shu\n\treligion = padhran\n\t1300.1.1 = { birth = yes }\n}\n',
        encoding="utf-8",
    )
    stub = ck2read.read_character_index(tmp_path)["1"]
    assert (stub.culture, stub.religion) == ("shu", "padhran")


# -- tables vs the 1.21 install --------------------------------------------
def test_holder_government_rows_are_layered_and_loadable():
    rows = tables.load_holder_rules(layers.path("overrides/holder_government.csv"))
    assert ("religion", "padhran", "feudal_government") == rows[0][:3]
    assert {r[1] for r in rows if r[0] == "culture"} >= {"strongheart", "maviddi"}


@pytest.mark.skipif(not GAME.is_dir(), reason="CK3 install absent")
def test_check_governments_script_reports_zero_misses():
    out = subprocess.run(
        [sys.executable, "-W", "ignore", str(REPO / "scripts" / "check_governments.py")],
        capture_output=True, text=True, cwd=REPO,
    )
    assert "MISSES: 0" in out.stdout, out.stdout[-2000:]
    assert out.returncode == 0
