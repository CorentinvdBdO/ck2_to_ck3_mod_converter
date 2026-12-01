"""Lane landless-titles-121: holy orders, merchant families and adventurers."""

from __future__ import annotations

from pathlib import Path

from ck2ck3.pdx import Date, parse
from ck2ck3.titles import ck2read, history, landed, landless, tables
from ck2ck3.titles.place import PlacementPlan

BOOKMARK = Date(1357, 1, 1)

TITLES = """\
d_luskan = {
\\tcolor = { 1 2 3 }
\\tcapital = 100
\\tc_luskan = { b_luskan = { } }
}
b_baram = { culture = illuskan }
b_orphan = { culture = illuskan }
e_pirates = {
\\tpirate = yes
\\tlandless = yes
\\tcolor = { 0 0 0 }
}
d_band = {
\\tcolor = { 9 9 9 }
\\tcapital = 100
\\tmercenary = yes
\\tculture = hadhar
}
d_deadband = {
\\tcolor = { 8 8 8 }
\\tmercenary = yes
}
d_order = {
\\tcolor = { 5 5 5 }
\\tholy_order = yes
\\tlandless = yes
\\tprimary = yes
}
""".replace("\\t", "\t")

BARAM = """\
1310.1.1 = {
\tholding_dynasty = 1505
\tliege = "d_luskan"
\tholder = 13001
\tlaw = true_cognatic_succession
}
1376.1.1 = { holder = 0 liege = 0 }
"""

ORDER = """\
1200.1.1 = { holder = 5 }
"""


def load(tmp_path: Path):
    path = tmp_path / "t.txt"
    path.write_text(TITLES, encoding="utf-8")
    roots = ck2read.read_landed_titles(path)
    (tmp_path / "b_baram.txt").write_text(BARAM, encoding="utf-8")
    (tmp_path / "d_order.txt").write_text(ORDER, encoding="utf-8")
    (tmp_path / "d_band.txt").write_text(
        '1300.1.1 = { holder = 7 liege = "d_luskan" law = succ_primogeniture }\n', encoding="utf-8")
    (tmp_path / "d_deadband.txt").write_text("1300.1.1 = { holder = 8 }\n", encoding="utf-8")
    histories = {
        "d_band": ck2read.read_title_history(tmp_path / "d_band.txt"),
        "d_deadband": ck2read.read_title_history(tmp_path / "d_deadband.txt"),
        "b_baram": ck2read.read_title_history(tmp_path / "b_baram.txt"),
        "d_order": ck2read.read_title_history(tmp_path / "d_order.txt"),
    }
    return landless.convert(
        roots, histories, patricians=frozenset({"b_baram", "b_orphan"}), bookmark=BOOKMARK,
        living_holder=lambda t: t == "d_band",
    ) + (histories,)


def test_patrician_becomes_a_landless_merchant_county(tmp_path):
    roots, result, histories = load(tmp_path)
    fam = result.families["c_merchant_baram"]
    assert fam.ck2_id == "b_baram" and fam.liege == "d_luskan"
    assert fam.capital_province == "100"
    ids = [r.id for r in roots]
    assert "b_baram" not in ids and "c_merchant_baram" in ids
    assert result.kind_of["c_merchant_baram"] == landless.FAMILY
    assert "c_merchant_baram" in histories and "b_baram" not in histories
    assert histories["c_merchant_baram"].id == "c_merchant_baram"
    # a family CK2 never gives a liege has no republic to belong to
    assert result.families["c_merchant_orphan"].liege is None


def test_pirate_empire_becomes_a_duchy_adventurer_and_order_keeps_its_id(tmp_path):
    roots, result, _ = load(tmp_path)
    assert result.renamed["d_laamp_pirates"] == "e_pirates"
    pirate = next(r for r in roots if r.id == "d_laamp_pirates")
    assert pirate.prefix == "d" and pirate.tier == 3
    assert result.kind_of["d_laamp_pirates"] == landless.ADVENTURER
    assert result.holy_orders == frozenset({"d_order"})


def test_family_government_follows_the_liege():
    assert tables.family_government(liege="d_x", liege_government="republic_government").government == "republic_government"
    assert tables.family_government(liege="d_x", liege_government="feudal_government").government == "merchant_government"
    assert tables.family_government(liege=None, liege_government=None).government == "merchant_government"


def test_liege_at_bookmark_is_the_latest_not_after_it(tmp_path):
    _, _, histories = load(tmp_path)
    assert landless.liege_of(histories["c_merchant_baram"], Date(1340, 1, 1)) == "d_luskan"
    assert landless.liege_of(None, BOOKMARK) is None


def _history_cfg(kind_of, government, histories):
    chars = {"13001": ck2read.Ck2CharacterStub("13001", birth=Date(1280, 1, 1)),
             "5": ck2read.Ck2CharacterStub("5", birth=Date(1180, 1, 1))}
    live = frozenset({"c_merchant_baram", "d_order", "d_luskan"})
    return history.HistoryConfig(
        government=government, characters=chars, live_titles=live,
        spans=history.holder_spans(histories), kind_of=kind_of, prefix="fae",
    )


def test_history_writes_family_government_and_holder_zero_but_never_an_orders(tmp_path):
    _, result, histories = load(tmp_path)
    government = {
        "c_merchant_baram": tables.GovernmentChoice("merchant_government", "fam"),
        "d_order": tables.GovernmentChoice("holy_order_government", "order"),
    }
    out = history.render(histories, _history_cfg(result.kind_of, government, histories))
    text = "\n".join(out.files.values())
    baram = text.split("c_merchant_baram = {")[1].split("\nd_")[0]
    assert "government = merchant_government" in baram
    assert "noble_family_succession_law" in baram
    assert "holder = 0" in baram  # a landless county may be unheld, like vanilla's
    assert "liege =" not in baram.replace("# CK2 liege", "").replace("liege = 0", "")
    republic = {**government, "c_merchant_baram": tables.GovernmentChoice("republic_government", "r")}
    out2 = history.render(histories, _history_cfg(result.kind_of, republic, histories))
    assert "a merchant_government family has no" not in "\n".join(out2.files.values())
    assert "a merchant_government family has no" in text
    order = text.split("d_order = {")[1].split("\n}")[0]
    assert "government =" not in order.replace("# government derived", "")
    assert "holder = fae_5" not in order and "# CK2 holder = 5" in order
    parse(text)  # still valid script


def test_landed_titles_use_explicit_types(tmp_path):
    roots, result, _ = load(tmp_path)
    cfg = landed.LandedConfig(
        plan=PlacementPlan(mode="x"), county_of_province={100: "c_luskan"},
        by_id=ck2read.index(roots),
        live_titles=frozenset({"d_luskan", "c_luskan", "c_merchant_baram", "d_order", "d_laamp_pirates"}),
        dead_titles={}, name_list_of_culture={}, culture_groups={},
        own_county={}, placeholder_capital="c_luskan", prefix="fae", label="T",
        kind_of=result.kind_of,
    )
    for root in roots:
        if root.id == "c_merchant_baram":
            root.capital = "c_luskan"
    text = landed.render(roots, cfg).text
    assert "type = title_type_merchant_family" in text
    assert "type = title_type_holy_order" in text
    assert "type = title_type_landless_adventurer" in text
    order = text.split("d_order = {")[1].split("\n}")[0]
    assert "landless = yes" not in order  # the type carries it
    assert "capital = c_luskan" in text


# -- step holy_orders ---------------------------------------------------------
import pytest  # noqa: E402

from ck2ck3.steps import holy_orders  # noqa: E402

REPO = Path(__file__).resolve().parents[1]
GOV_CSV = REPO / "mappings" / "government_map.csv"
ORDERS = [holy_orders.Order("d_sun_soul", "7248", ("d_a", "k_a")), holy_orders.Order("d_dervishes", "38086", ("d_b",))]


def test_rendered_types_effect_event_and_on_action_agree_on_ids():
    types = holy_orders.render_types(ORDERS, "fae")
    effect = holy_orders.render_effect(ORDERS, "fae")
    for order in ORDERS:
        var = holy_orders.var_name("fae", order.title)
        assert f"{var} = {{" in types and f"title = {order.title}" in types
        assert f"name = {var} days = 10" in effect
        assert f"character:fae_{order.leader}" in effect and f"title:{order.title} = {{ NOT" in effect
        for scope in order.scopes:
            assert f"title:{scope} = {{" in effect
    assert "type = military" in types and "government = holy_order_government" in types
    assert "random_holy_order_type = military" in effect and "capital = scope:barony" in effect
    assert "is_capital_barony = no" in effect and "change_title_holder" in effect and "is_ruler = no" in effect
    event = holy_orders.render_event("fae")
    assert "fae_set_up_holy_orders_effect = yes" in event and "fae_holy_order.1 = {" in event
    action = holy_orders.render_on_action("fae")
    assert "fae_holy_order.1" in action and "effect" not in action
    for text in (types, effect, event, action):
        parse(text)


@pytest.fixture(scope="module")
def faerun_model():
    from ck2ck3.titles import model
    root = REPO / "Faerun" / "Faerun"
    if not root.is_dir() or not (REPO / "build" / "fae" / "state" / "province_id_map.csv").exists():
        pytest.skip("Faerun clone or build/fae/state absent")
    return model.build(
        prefix="fae", label="Faerun", ck2_mod=root,
        definition_csv=Path("/nonexistent/definition.csv"),
        province_id_map=REPO / "build" / "fae" / "state" / "province_id_map.csv",
        government_map_csv=GOV_CSV, bookmark_date="1357.1.1",
    )


@pytest.mark.slow
def test_faerun_orders_have_a_living_leader_and_a_leasable_capital(faerun_model):
    data = faerun_model
    assert len(data.landless.holy_orders) == 20
    orders, skipped = holy_orders.pick_orders(data)
    assert len(orders) + len(skipped) == 20
    assert len(orders) >= 4
    for order in orders:
        assert data.characters[order.leader]
        assert order.scopes and all(sc in data.live_titles for sc in order.scopes)


def model_holding(data, barony):
    from ck2ck3.titles import model
    return model.holding_of_barony(data.plan, barony)


@pytest.mark.slow
def test_faerun_families_all_live_with_a_county_capital(faerun_model):
    data = faerun_model
    assert len(data.landless.families) == 161
    for fam in data.landless.families.values():
        assert fam.id in data.live_titles
        assert data.by_id[fam.id].capital in data.live_titles
        assert data.government[fam.id].government in ("republic_government", "merchant_government")


def test_mercenary_bands_list_every_flagged_title_with_its_culture(tmp_path):
    path = tmp_path / "m.txt"
    path.write_text(
        "d_a = { mercenary = yes culture = hadhar }\n"
        "d_b = { mercenary = yes }\n"
        "d_c = { holy_order = yes culture = x }\n",
        encoding="utf-8",
    )
    bands = landless.mercenary_bands(ck2read.read_landed_titles(path))
    assert bands == [("d_a", "hadhar"), ("d_b", None)]


def test_mercenary_band_with_a_holder_becomes_a_camp_and_the_rest_are_dropped(tmp_path):
    roots, result, histories = load(tmp_path)
    ids = [r.id for r in roots]
    assert "d_laamp_band" in ids and "d_band" not in ids and "d_deadband" not in ids
    assert result.kind_of["d_laamp_band"] == landless.CAMP
    assert result.renamed["d_laamp_band"] == "d_band"
    assert result.camp_lieges["d_laamp_band"] == "d_luskan"
    assert "d_deadband" in result.dropped and "d_deadband" not in histories
    assert "d_laamp_band" in histories


def test_camp_history_follows_vanillas_adventurer_shape(tmp_path):
    _, result, histories = load(tmp_path)
    government = {"d_laamp_band": tables.GovernmentChoice("landless_adventurer_government", "camp")}
    cfg = _history_cfg(result.kind_of, government, histories)
    chars = dict(cfg.characters)
    chars["7"] = ck2read.Ck2CharacterStub("7", birth=Date(1250, 1, 1))
    cfg = history.HistoryConfig(
        government=government, characters=chars,
        live_titles=cfg.live_titles | {"d_laamp_band"},
        spans=history.holder_spans(histories), kind_of=result.kind_of, prefix="fae",
        bookmark=BOOKMARK,
    )
    text = "\n".join(history.render({"d_laamp_band": histories["d_laamp_band"]}, cfg).files.values())
    assert "government = landless_adventurer_government" in text
    assert "succession_laws = { landless_adventurer_succession_law }" in text
    assert "create_landless_adventurer_title_history_effect = yes" in text
    assert "adventurer_creation_reason value = flag:historical" in text
    assert "add_realm_law = camp_purpose_mercenaries" in text
    assert "liege = 0" in text and "liege = d_luskan" not in text.replace("# CK2 liege = d_luskan", "")
    parse(text)


def test_camp_landed_title_is_a_laamp_duchy(tmp_path):
    roots, result, _ = load(tmp_path)
    cfg = landed.LandedConfig(
        plan=PlacementPlan(mode="x"), county_of_province={100: "c_luskan"},
        by_id=ck2read.index(roots), live_titles=frozenset({"d_laamp_band", "c_luskan"}),
        dead_titles={}, name_list_of_culture={}, culture_groups={}, own_county={},
        placeholder_capital="c_luskan", prefix="fae", label="T", kind_of=result.kind_of,
    )
    text = landed.render([r for r in roots if r.id == "d_laamp_band"], cfg).text
    assert "d_laamp_band = {" in text and "type = title_type_landless_adventurer" in text


def test_vacant_orders_get_faith_gated_types_that_never_fire_at_game_start():
    vacant = [holy_orders.Vacant("d_mage_hunters", "selune")]
    types = holy_orders.render_types([], "fae", vacant)
    assert "fae_ho_mage_hunters_vacant = {" in types and "title = d_mage_hunters" in types
    assert "faith = faith:selune" in types and "NOT = { has_variable = fae_ho_setup }" in types
    effect = holy_orders.render_effect(ORDERS, "fae")
    assert "name = fae_ho_setup days = 10" in effect
    parse(types)
