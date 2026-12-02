"""Race signals -> library ids (`ck2ck3.races`); the library itself is faked (no subprocess)."""

from __future__ import annotations

from ck2ck3 import races
from ck2ck3.pdx import parse as parse_text

LIB = {
    "dwarf": {"group": "dwarf", "status": "approximate", "name": "Dwarf"},
    "elf_moon": {"group": "elf", "status": "approximate", "name": "Moon"},
    "elf_drow": {"group": "elf", "status": "approximate", "name": "Drow"},
    "human_chondathan": {"group": "human", "status": "ok", "name": "H"},
    "human_illuskan": {"group": "human", "status": "ok", "name": "I"},
}
TABLES = races.RaceTables(
    group_race={"drow_group": "elf_drow", "dwarf_group": "dwarf", "ill_group": "human_illuskan"},
    trait_race={
        "creature_elf": races.TraitRace("elf_moon", True),
        "creature_dwarf": races.TraitRace("dwarf", False),
        "creature_human": races.TraitRace("human_chondathan", False),
    },
    hook_of_trait={"lich": "lich"},
)
GROUPS = {"drow": "drow_group", "dwarven": "dwarf_group", "illuskan": "ill_group", "nordic": "ill_group"}
RC = races.RaceConfig(library=None)


def sig(text: str):
    doc = parse_text(text)
    return races.scan_character(doc.entries[0], 1357)


def test_scan_reads_traits_culture_birth_and_dated_changes():
    s = sig(
        "7 = { female = yes culture = drow trait = creature_elf\n"
        "1300.1.1 = { birth = yes }\n1340.1.1 = { add_trait = lich culture = illuskan }\n"
        "1400.1.1 = { add_trait = creature_dwarf } 1350.1.1 = { death = yes } }"
    )
    assert s.female and s.birth_year == 1300 and s.death_year == 1350
    assert s.culture == "illuskan" and s.traits == ["creature_elf", "lich"]
    assert abs(races.dna_age(s, 1357) - 0.5) < 1e-9


def decide(text: str, rc=RC):
    return races.resolve_race(sig(text), GROUPS, TABLES, LIB, rc)


def test_elf_trait_refined_by_drow_culture():
    d = decide("1 = { culture = drow trait = creature_elf }")
    assert (d.race, d.source, d.dna) == ("elf_drow", "trait+culture", True)


def test_trait_beats_culture_and_plain_elf_stays_moon():
    d = decide("1 = { culture = illuskan trait = creature_elf }")
    assert d.race == "elf_moon" and d.dna


def test_culture_only_and_human_gets_no_dna():
    assert decide("1 = { culture = dwarven }").race == "dwarf"
    h = decide("1 = { culture = illuskan }")
    assert h.race == "human_illuskan" and not h.dna
    assert races.resolve_race(sig("1 = { culture = illuskan }"), GROUPS, TABLES, LIB,
                              races.RaceConfig(library=None, dna_for_humans=True)).dna


def test_human_in_dwarf_culture_pinned_to_default_human():
    d = decide("1 = { culture = dwarven trait = creature_human }")
    assert d.race == "human_chondathan" and d.dna and "human_in_nonhuman_culture" in d.source


def test_hooks_and_no_signal():
    assert decide("1 = { culture = nowhere trait = lich }").hooks == ("lich",)
    assert decide("1 = { culture = nowhere }").race is None


def test_accessories_come_from_the_library_pins():
    text = races.accessory_modifiers(
        "fae",
        [("fae_1", {"pin": ["accessory = { mode = add gene = hairstyles template = all_hairstyles accessory = h_f type = female }"]}),
         ("fae_2", {"pin": ["accessory = { mode = add gene = beards template = no_beard value = 0.5 }"]}),
         ("fae_3", {"pin": []})],
    )
    assert "accessory = h_f type = female }" in text and "template = no_beard value = 0.5 }" in text
    assert "this = character:fae_2" in text and "fae_3" not in text
    assert text.count("{") == text.count("}")
    assert races.accessory_modifiers("fae", [("fae_3", {"pin": []})]) == ""


def test_age_selectors_only_for_slow_ageing_races():
    tables = races.RaceTables(group_race={"elf_group": "elf_moon", "human_group": "human_x", "dwarf_group": "dwarf"})
    lib = {"elf_moon": {"age_scale": 0.2}, "human_x": {"age_scale": 1.0}, "dwarf": {"age_scale": 0.5}}
    sel = races.age_selectors({"elf_moon": ["fae_2", "fae_1"], "human_x": ["fae_9"]}, tables, lib,
                              {"elf_group": ["moon_a", "moon_b"], "dwarf_group": ["dw"]})
    assert sel == {"elf_moon": {"characters": ["fae_1", "fae_2"], "cultures": ["moon_a", "moon_b"]},
                   "dwarf": {"characters": [], "cultures": ["dw"]}}
    assert races.age_selectors({}, tables, {"human_x": {"age_scale": 1.0}}, {}) == {}


def test_retarget_hook_traits():
    src = (
        "fae_hook_portraits = {\n\tlich = {\n\t\ttraits = { fae_hook_lich }\n\t\tdna_modifiers = {\n\t\t\thuman = {\n\t\t\t}\n\t\t}\n\t}\n"
        "\told = {\n\t\ttraits = { fae_hook_old }\n\t\tdna_modifiers = {\n\t\t}\n\t}\n}\n"
    )
    out, dropped = races.retarget_hook_traits(src, "fae", {"lich": ["lich", "archlich"]})
    assert "traits = { lich archlich }" in out and "fae_hook_old" not in out and dropped == ["old"]


def test_seed_is_stable_for_numeric_and_text_ids():
    assert races.dna_seed("1001") == 1001
    assert races.dna_seed("abc") == races.dna_seed("abc")
