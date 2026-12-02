"""Tests for the `traits` step: one per rule in docs/step_traits.md."""

from __future__ import annotations

import csv
from pathlib import Path

import pytest

from ck2ck3 import layers, pdx
from ck2ck3.traits import (
    CK3_BASE_LIFE_EXPECTANCY,
    TraitConverter,
    UnmappedKey,
    build_plan,
    collect_icons,
    convert_plan,
    load_tables,
    loc_key_drops,
    loc_key_renames,
    trait_groups,
    unported,
)

REPO = Path(__file__).resolve().parent.parent
CK3_GAME = Path(
    "/home/cvdbdo/.local/share/Steam/steamapps/common/Crusader Kings III/game"
)
CK3_TRAITS = CK3_GAME / "common" / "traits" / "00_traits.txt"
FAERUN = REPO / "Faerun" / "Faerun"

needs_ck3 = pytest.mark.skipif(
    not CK3_TRAITS.exists(), reason="CK3 1.19 install not present"
)
needs_faerun = pytest.mark.skipif(
    not (FAERUN / "common" / "traits").is_dir(), reason="Faerun/ not cloned"
)


@pytest.fixture(scope="module")
def tables():
    return load_tables(
        ck3_traits_file=CK3_TRAITS if CK3_TRAITS.exists() else None
    )


def one(text: str) -> tuple[str, pdx.Block]:
    """Parse a single `name = { ... }` snippet."""
    doc = pdx.parse(text)
    node = doc.nodes()[0]
    return node.key, node.value


def convert(tables, text: str, **kwargs):
    name, block = one(text)
    converter = TraitConverter(tables, **kwargs)
    return converter.convert(name, block, source_file="fixture.txt", kind="port")


def keys(result) -> list[str]:
    return [e.key for e in result.block.entries if isinstance(e, pdx.Node)]


def value_of(result, key: str):
    return result.block.get(key)


def comment_text(result) -> str:
    lines: list[str] = list(result.block.end_comments)
    for entry in result.block.entries:
        lines += entry.leading_comments
        if entry.trailing_comment:
            lines.append(entry.trailing_comment)
    return "\n".join(lines)


# ---------------------------------------------------------------- field map
def test_field_mapping_uses_the_table(tables):
    result = convert(
        tables,
        """
        t = {
            incapacitating = yes
            ai_greed = 30
            same_opinion_if_same_religion = 10
            cannot_inherit = yes
            agnatic = yes
            inbred = yes
        }
        """,
    )
    assert value_of(result, "incapacitating") is True
    assert value_of(result, "ai_greed") == 30
    # CK2 religion -> CK3 faith (mappings/trait_fields.csv, exact).
    assert value_of(result, "same_opinion_if_same_faith") == 10
    assert "same_opinion_if_same_religion" not in keys(result)
    assert value_of(result, "inheritance_blocker") == "all"
    assert value_of(result, "parent_inheritance_sex") == "male"
    assert value_of(result, "enables_inbred") is True


def test_boolean_families_become_category_and_flags(tables):
    result = convert(
        tables, "t = { personality = yes\n is_health = yes\n vice = yes\n is_illness = yes }"
    )
    # CK3 `category` is single-valued: health beats personality (precedence).
    assert value_of(result, "category") == "health"
    assert "personality could not be kept" in comment_text(result)
    assert [e.value for e in result.block.entries if getattr(e, "key", "") == "flag"] == [
        "vice",
        "illness",
    ]


def test_hidden_and_customizer_do_not_collide(tables):
    """CK2 `hidden` and `customizer` both ask for shown_in_ruler_designer."""
    result = convert(tables, "t = { customizer = no\n hidden = yes }")
    assert keys(result).count("shown_in_ruler_designer") == 1
    assert value_of(result, "shown_in_encyclopedia") is False
    assert "a second time" in comment_text(result)


def test_birth_is_rescaled_and_needs_genetic(tables):
    """CK2 `birth` is per 10 000, CK3 `birth` a percent (trait_fields.csv)."""
    genetic = convert(tables, "t = { congenital = yes\n birth = 50 }")
    assert value_of(genetic, "birth") == 0.5
    assert value_of(genetic, "genetic") is True
    # `_traits.info:107`: birth only applies to a genetic trait.
    plain = convert(tables, "t = { birth = 50 }")
    assert "birth" not in keys(plain)
    assert "only on a genetic trait" in comment_text(plain)


def test_random_no_becomes_weight_zero_but_not_on_a_genetic_trait(tables):
    plain = convert(tables, "t = { random = no }")
    assert value_of(plain, "random_creation_weight") == 0
    genetic = convert(tables, "t = { congenital = yes\n random = no }")
    assert "random_creation_weight" not in keys(genetic)
    assert "forbids it on a genetic trait" in comment_text(genetic)


# ------------------------------------------------------------ modifier map
def test_modifier_scaling(tables):
    """combat_rating /10 and revolt risk x-100, per docs/mapping_modifiers.md."""
    result = convert(
        tables,
        "t = { combat_rating = 10\n global_revolt_risk = -0.05\n martial = 3 }",
    )
    assert value_of(result, "prowess") == 1
    assert value_of(result, "popular_opinion_add") == 5
    assert value_of(result, "martial") == 3


def test_command_modifier_is_flattened(tables):
    """CK3 traits have no command_modifier block; its keys go flat."""
    result = convert(tables, "t = { command_modifier = { light_infantry = 0.2 } }")
    assert "command_modifier" not in keys(result)
    assert value_of(result, "skirmishers_damage_mult") == 0.2


def test_none_modifier_becomes_a_comment_never_a_drop(tables):
    result = convert(tables, "t = { morale_offence = 0.2 }")
    assert keys(result) == []
    text = comment_text(result)
    assert "# CK2: morale_offence = 0.2" in text
    assert "no CK3 equivalent" in text


def test_placeholder_modifier_becomes_a_comment(tables):
    """`<ck3_faith>_opinion` needs the religions lane's name map first."""
    result = convert(tables, "t = { bahamut_opinion = 10 }")
    assert keys(result) == []
    assert "placeholder" in comment_text(result)


def test_non_character_scope_modifier_becomes_a_comment(tables):
    """ck3-tiger: cultural_acceptance_gain_mult is culture scope, not character."""
    result = convert(tables, "t = { culture_flex = -0.05 }")
    assert keys(result) == []
    assert "not a character-scope modifier" in comment_text(result)


def test_trigger_block_is_commented_whole(tables):
    """CK2 trigger syntax is not CK3 trigger syntax; the events lane owns it."""
    result = convert(
        tables, "t = { potential = { religion_group = evil_pantheon_group } }"
    )
    assert keys(result) == []
    text = comment_text(result)
    assert "# CK2: potential = {" in text
    assert "religion_group" in text


def test_unmapped_key_raises(tables):
    with pytest.raises(UnmappedKey):
        convert(tables, "t = { totally_made_up_key = 1 }")


def test_trait_opinion_becomes_compatibility(tables):
    """The 78 `<trait>_opinion` rows land on CK3 `compatibility` when resolvable."""
    result = convert(
        tables, "t = { loyal_opinion = 20 }", live_traits={"loyal"}
    )
    compat = value_of(result, "compatibility")
    assert isinstance(compat, pdx.Block)
    assert compat.get("loyal") == 20
    # Unresolvable target (neither ported nor a CK3 trait): comment only.
    lost = convert(tables, "t = { athar_trait_opinion = 20 }")
    assert keys(lost) == []
    assert "athar_trait_opinion" in comment_text(lost)


# ------------------------------------------------------------- group/level
def test_group_level_from_a_numeric_family(tables):
    doc = pdx.parse(
        """
        pagan_branch_1 = { opposites = { pagan_branch_2 pagan_branch_3 } }
        pagan_branch_2 = { opposites = { pagan_branch_1 pagan_branch_3 } }
        pagan_branch_3 = { opposites = { pagan_branch_1 pagan_branch_2 } }
        """
    )
    groups = trait_groups({n.key: n.value for n in doc.nodes()}, "fae_")
    assert groups == {
        "pagan_branch_1": ("fae_pagan_branch", 1),
        "pagan_branch_2": ("fae_pagan_branch", 2),
        "pagan_branch_3": ("fae_pagan_branch", 3),
    }


def test_group_level_from_declaration_order(tables):
    """`dragon_wyrmling < young < adult < ancient` — the CK2 file order."""
    doc = pdx.parse(
        """
        dragon_wyrmling = { opposites = { dragon_young dragon_adult } }
        dragon_young = { opposites = { dragon_wyrmling dragon_adult } }
        dragon_adult = { opposites = { dragon_wyrmling dragon_young } }
        """
    )
    groups = trait_groups({n.key: n.value for n in doc.nodes()}, "fae_")
    assert groups["dragon_wyrmling"] == ("fae_dragon", 1)
    assert groups["dragon_adult"] == ("fae_dragon", 3)


def test_alternatives_without_a_shared_token_get_no_group():
    """`homosexual/bisexual/asexual` are exclusive but not a tier ladder."""
    doc = pdx.parse(
        """
        homosexual = { opposites = { bisexual asexual } }
        bisexual = { opposites = { homosexual asexual } }
        asexual = { opposites = { homosexual bisexual } }
        """
    )
    assert trait_groups({n.key: n.value for n in doc.nodes()}, "fae_") == {}


def test_a_pair_is_never_a_group():
    doc = pdx.parse(
        "brave = { opposites = { craven } }\ncraven = { opposites = { brave } }"
    )
    assert trait_groups({n.key: n.value for n in doc.nodes()}, "fae_") == {}


def test_two_cliques_claiming_one_token_do_not_merge():
    doc = pdx.parse(
        """
        warlock = { opposites = { trained_warlock master_warlock } }
        trained_warlock = { opposites = { warlock master_warlock } }
        master_warlock = { opposites = { warlock trained_warlock } }
        warlock_fey = { opposites = { warlock_fiend warlock_old_one } }
        warlock_fiend = { opposites = { warlock_fey warlock_old_one } }
        warlock_old_one = { opposites = { warlock_fey warlock_fiend } }
        """
    )
    groups = trait_groups({n.key: n.value for n in doc.nodes()}, "fae_")
    assert len({g for g, _ in groups.values()}) == 2


def test_group_level_is_emitted(tables):
    result = convert(
        tables, "dragon_young = { martial = 7 }", groups={"dragon_young": ("fae_dragon", 2)}
    )
    assert value_of(result, "group") == "fae_dragon"
    assert value_of(result, "level") == 2


# ------------------------------------------------------------- race traits
def test_race_trait_gets_genetic_physical_and_lifespan(tables):
    name, block = one("creature_elf = { diplomacy = 1 }")
    converter = TraitConverter(tables)
    result = converter.convert(
        name, block, source_file="race_traits.txt", kind="race_trait"
    )
    assert value_of(result, "genetic") is True
    assert value_of(result, "physical") is True
    row = tables.race_lifespan["creature_elf"]
    assert row.dnd_max_age == 700
    assert value_of(result, "life_expectancy") == 700 - CK3_BASE_LIFE_EXPECTANCY


def test_race_trait_immortal_is_not_repeated(tables):
    """`lich` already carries CK2 immortal = yes; the override must not double it."""
    name, block = one("lich = { immortal = yes }")
    converter = TraitConverter(tables)
    result = converter.convert(
        name, block, source_file="template_traits.txt", kind="race_trait"
    )
    assert keys(result).count("immortal") == 1
    assert "life_expectancy" not in keys(result)


def test_race_trait_without_a_lifespan_row_warns(tables):
    name, block = one("creature_made_up = { diplomacy = 1 }")
    converter = TraitConverter(tables)
    result = converter.convert(
        name, block, source_file="race_traits.txt", kind="race_trait"
    )
    assert "life_expectancy" not in keys(result)
    assert any("race_lifespan.csv" in w for w in result.warnings)


def test_race_lifespan_csv_is_consistent():
    """Every filled row must be dnd_max_age - the CK3 base, or immortal."""
    path = layers.path("overrides/race_lifespan.csv")
    with path.open(encoding="utf-8", newline="") as handle:
        rows = list(
            csv.DictReader(l for l in handle if not l.lstrip().startswith("#"))
        )
    assert rows
    for row in rows:
        if row["dnd_max_age"] and row["life_expectancy"]:
            assert int(row["life_expectancy"]) == (
                int(row["dnd_max_age"]) - CK3_BASE_LIFE_EXPECTANCY
            ), row
        assert row["immortal"] in {"yes", "no"}


# --------------------------------------------------------- vanilla dedupe
@needs_ck3
def test_vanilla_traits_are_never_redefined(tables, tmp_path):
    """No `mappings/vanilla_traits.csv` row is ever ported as a new trait
    (rule 1, `docs/DECISIONS.md` 2026-09-08 second entry, 2026-12-01): a CK2
    trait CK3 removed is mapped to its NEAREST existing CK3 trait, never a new
    one.

    Five cases in one fixture: `exact` (brave), `nearest` (charitable, CK3 id
    differs; harelip, no real counterpart but a near one; envious, formerly a
    `drop` row), `sexuality` (homosexual, not a trait at all), plus a
    CK2-vanilla trait from outside `00_traits.txt` whose id CK3 declares
    verbatim (giant).
    """
    traits = tmp_path / "common" / "traits"
    traits.mkdir(parents=True)
    (traits / "00_traits.txt").write_text(
        "brave = { martial = 2 }\n"
        "charitable = { diplomacy = 1 }\n"
        "harelip = { diplomacy = -1 }\n"
        "homosexual = { intrigue = 1 }\n"
        "envious = { intrigue = 2 }\n"
        "giant = { health = 1 }\n",
        encoding="utf-8",
    )
    plan = build_plan(tmp_path, tables)
    assert plan.decision == {
        "brave": "rename",
        "charitable": "rename",
        "harelip": "rename",
        "homosexual": "sexuality",
        "envious": "rename",
        "giant": "rename",
    }
    # no CK2 trait definition is ever emitted for a vanilla_traits.csv row
    assert plan.live() == []
    assert plan.rename_map == {
        "brave": "brave",
        "charitable": "generous",
        "harelip": "beauty_bad_1",
        "envious": "greedy",
        "giant": "giant",
    }
    assert {r.ck2_trait: r.status for r in plan.renames} == {
        "brave": "exact",
        "charitable": "nearest",
        "harelip": "nearest",
        "envious": "nearest",
        "giant": "exact_id",
    }
    assert [(s.ck2_trait, s.ck3_trait) for s in plan.sexualities] == [
        ("homosexual", "homosexual")
    ]
    assert plan.drops == []  # no shipped row is `drop` since 2026-12-01
    converted, _ = convert_plan(plan, tables, "fae_")
    assert converted == []


@needs_ck3
def test_a_drop_row_is_still_supported_by_the_plan(tables, tmp_path):
    """No shipped row uses `drop` any more, but a table that does must still
    produce a `drops` entry and no definition (`Plan.classify_vanilla`)."""
    import dataclasses

    traits = tmp_path / "common" / "traits"
    traits.mkdir(parents=True)
    (traits / "00_traits.txt").write_text("envious = { intrigue = 2 }\n", encoding="utf-8")
    patched = dataclasses.replace(
        tables.vanilla["envious"], status="drop", ck3_key=""
    )
    tables = dataclasses.replace(tables, vanilla={**tables.vanilla, "envious": patched})
    plan = build_plan(tmp_path, tables)
    assert plan.decision == {"envious": "drop"}
    assert [d.ck2_trait for d in plan.drops] == ["envious"]
    assert plan.live() == [] and plan.renames == []


@needs_ck3
def test_opposites_that_all_vanish_emit_no_empty_block(tables, tmp_path):
    """`opposites = { }` is not emitted when every entry was commented out."""
    traits = tmp_path / "common" / "traits"
    traits.mkdir(parents=True)
    (traits / "00_traits.txt").write_text(
        "custom_test_trait = { opposites = { no_such_trait } }\n", encoding="utf-8"
    )
    plan = build_plan(tmp_path, tables)
    converted, _ = convert_plan(plan, tables, "fae_")
    assert converted[0].block.get("opposites") is None


@needs_ck3
def test_an_unknown_vanilla_status_raises(tables, tmp_path):
    """A future `mappings/vanilla_traits.csv` typo must fail loudly, not
    silently fall through to porting a new trait (rule 1)."""
    import dataclasses

    traits = tmp_path / "common" / "traits"
    traits.mkdir(parents=True)
    (traits / "00_traits.txt").write_text("brave = { martial = 2 }\n", encoding="utf-8")
    patched = dataclasses.replace(tables.vanilla["brave"], status="typo")
    tables = dataclasses.replace(tables, vanilla={**tables.vanilla, "brave": patched})
    with pytest.raises(ValueError, match="typo"):
        build_plan(tmp_path, tables)


@needs_ck3
@needs_faerun
@pytest.mark.slow
def test_faerun_dedupe_and_classification(tables):
    plan = build_plan(FAERUN, tables)
    assert len(plan.traits) == 1417
    # 121 exact/exact_id + 28 nearest (16 former approx + 5 + 7 former drop)
    # + 1: eunuch -> eunuch_1 (a vanilla row since 2026-12-01)
    # + 1: Faerûn's own `erudite`, now an exact-id dedupe because CK3 1.21
    # declares `erudite` (it replaced `scholar`); it was a ported trait on 1.19.
    assert len(plan.renames) == 151
    assert len(plan.drops) == 0  # 7 until 2026-12-01: all became `nearest`
    assert len(plan.sexualities) == 1
    assert len(plan.live()) == 398
    assert len(plan.commented()) == 867
    # no vanilla_traits.csv row is ever live: all 29 non-exact rows dedupe
    # or become a sexuality instead of being ported (rule 1)
    assert not set(tables.vanilla) & set(plan.live())
    # nothing is lost and nothing is counted twice
    assert (
        len(plan.renames)
        + len(plan.drops)
        + len(plan.sexualities)
        + len(plan.live())
        + len(plan.commented())
        == len(plan.traits)
    )
    # a deduped trait is never in the live set
    assert not set(plan.rename_map) & set(plan.live())
    # a live trait never overrides a CK3 vanilla trait
    assert not set(plan.live()) & tables.ck3_trait_ids


@needs_ck3
@needs_faerun
@pytest.mark.slow
def test_faerun_conversion_is_reparsable_and_complete(tables):
    plan = build_plan(FAERUN, tables)
    converted, converter = convert_plan(plan, tables, "fae_")
    assert len(converted) == 398
    assert sum(1 for c in converted if c.kind == "race_trait") == 117
    block = pdx.Block(multiline=True)
    for item in converted:
        block.append(pdx.Node(key=item.ck2_trait, value=item.block, blank_before=True))
    text = pdx.write(block)
    reparsed = pdx.parse(text)
    assert len(reparsed.nodes()) == 398
    # every CK2 key that produced nothing left a comment behind
    assert converter.counts["field_comments"] > 0
    assert converter.counts["modifier_comments"] > 0
    # no CK2 key escaped both tables (convert_plan would have raised)
    for node in reparsed.nodes():
        assert isinstance(node.value, pdx.Block)


@needs_ck3
@needs_faerun
@pytest.mark.slow
def test_faerun_unported_file_round_trips_as_comments(tables):
    plan = build_plan(FAERUN, tables)
    dead = pdx.Block(multiline=True)
    for name in plan.commented():
        dead.append(pdx.Node(key=name, value=plan.traits[name], blank_before=True))
    text = pdx.write(dead, commented=True)
    assert text.splitlines()
    assert all(line.startswith("#") for line in text.splitlines())
    # inert for the game: nothing left to parse
    assert pdx.parse(text).nodes() == []
    assert len(unported(plan)) == 867


# ------------------------------------------------------------------ icons
@needs_faerun
@pytest.mark.slow
def test_icons_come_from_the_ck2_sprite_table(tables):
    sprites = collect_icons(FAERUN)
    # `verified`: Faerûn wires trait icons through GFX_trait_<trait> sprites.
    assert sprites["creature_elf"].startswith("gfx/traits/")
    plan = build_plan(FAERUN, tables)
    assert plan.icon_value["creature_elf"] == "creature_elf.dds"
    assert plan.icon_source["creature_elf"].suffix == ".dds"
    # a `.tga` icon is refused, with a warning, rather than copied as `.dds`
    assert all(p.suffix == ".dds" for p in plan.icon_source.values())
    assert any(".tga is not a .dds" in w for w in plan.warnings)
    # only ported traits get an icon
    assert set(plan.icon_source) <= set(plan.live())


# ------------------------------------------------------------- loc renames
@needs_ck3
@needs_faerun
@pytest.mark.slow
def test_loc_key_renames_cover_every_kept_trait(tables):
    plan = build_plan(FAERUN, tables)
    rows = dict(loc_key_renames(plan))
    # CK2 localises a trait bare, CK3 as trait_<id> (both `verified`).
    assert rows["creature_elf"] == "trait_creature_elf"
    assert rows["creature_elf_desc"] == "trait_creature_elf_desc"
    # a deduped trait is vanilla's: no mod loc row points at it (2026-12-01),
    # vanilla's own text wins ...
    assert "brave" not in rows and "envious" not in rows and "erudite" not in rows
    assert "homosexual" not in rows
    assert len(rows) == 2 * len(plan.live())
    # ... and every deduped CK2 key is listed in the drop table instead
    drops = dict(loc_key_drops(plan))
    assert drops["brave"] == "trait_brave"
    assert drops["detached_priest"] == "trait_education_learning_1"
    assert drops["charitable"] == "trait_generous"
    assert drops["envious"] == "trait_greedy"  # a `drop` row until 2026-12-01
    assert drops["scholar"] == "trait_erudite" and drops["erudite"] == "trait_erudite"
    assert drops["eunuch"] == "trait_eunuch_1"
    assert not set(drops) & set(rows)
    assert len(drops) == 2 * len(plan.rename_map)


# ------------------------------------------------------------------- step
@needs_ck3
@needs_faerun
@pytest.mark.slow
def test_step_writes_both_files_and_the_icons(tmp_path):
    """The whole step through a real Context: files, icons, counts, reparse."""
    from ck2ck3.config import Config
    from ck2ck3.context import Context
    from ck2ck3.steps import traits as step

    config = Config.load(REPO / "addons" / "faerun" / "config.toml", out=tmp_path)
    ctx = Context(config)
    result = step.run(ctx)

    assert result.counts["ck2_traits"] == 1417
    assert result.counts["ported"] == 398
    assert result.counts["deduped"] == 151
    assert result.counts["dropped"] == 0
    assert result.counts["sexuality"] == 1
    assert result.counts["commented"] == 867

    live = tmp_path / "common/traits/fae_traits.txt"
    dead = tmp_path / "common/traits/fae_traits_unported.txt"
    assert live.exists() and dead.exists()
    doc = pdx.parse_file(live, encoding="utf-8")
    assert len(doc.nodes()) == 398
    # the header lists the dedupes so a reader of the mod alone can see them
    head = live.read_text(encoding="utf-8")[:7000]
    assert "Deduped - NOT redefined here" in head
    assert "brave -> brave (exact)" in head
    assert "charitable -> generous (nearest)" in head
    assert "harelip -> beauty_bad_1 (nearest)" in head
    assert "homosexual -> sexuality = homosexual" in head
    assert "envious -> greedy (nearest)" in head
    assert "no CK3 landing place" not in head  # the drop section is gone
    # a vanilla_traits.csv row is never a live trait, whatever its status
    assert doc.get("envious") is None
    assert doc.get("charitable") is None
    # the unported file is inert
    assert pdx.parse_file(dead, encoding="utf-8").nodes() == []

    icons = tmp_path / "gfx" / "interface" / "icons" / "traits"
    assert (icons / "creature_elf.dds").exists()
    assert len(list(icons.glob("*.dds"))) == result.counts["icons"]
    # every emitted `icon = ` has a file behind it
    for node in doc.nodes():
        icon = node.value.get("icon")
        if icon:
            assert (icons / str(icon)).exists()


@needs_ck3
@needs_faerun
@pytest.mark.slow
def test_step_dry_run_writes_nothing(tmp_path):
    from ck2ck3.config import Config
    from ck2ck3.context import Context
    from ck2ck3.steps import traits as step

    config = Config.load(REPO / "addons" / "faerun" / "config.toml", out=tmp_path)
    ctx = Context(config, dry_run=True)
    result = step.run(ctx)
    assert result.counts["ported"] == 398
    assert list(tmp_path.iterdir()) == []
