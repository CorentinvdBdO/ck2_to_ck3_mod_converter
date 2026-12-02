"""Core + add-on layering (`ck2ck3.layers`, docs/architecture_core_addon.md).

Three things are pinned here:

* the merge rule (an add-on row beats a generic row of the same key, new keys
  are appended, comments are skipped, a single-layer table is read untouched);
* `[addons] paths` in a config resolves against the config's own directory;
* the **core alone** (no add-on) converts a small CK2 mod that mentions
  nothing of Faerûn into a loadable-shaped output.
"""

from __future__ import annotations

import csv
from pathlib import Path

import pytest

from ck2ck3 import layers
from ck2ck3.config import Config
from ck2ck3.runner import run_steps

REPO = Path(__file__).resolve().parents[1]
CK3 = Path("/home/cvdbdo/.local/share/Steam/steamapps/common/Crusader Kings III/game")


@pytest.fixture
def bare_core():
    """The core alone for the duration of a test (conftest restores Faerûn)."""
    layers.configure(())
    yield


def _rows(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(l for l in fh if not l.lstrip().startswith("#")))


# -- merge rule --------------------------------------------------------------
def test_addon_row_overrides_a_generic_row_by_key(tmp_path, monkeypatch):
    core = tmp_path / "core"
    addon = tmp_path / "addon"
    (core / "mappings").mkdir(parents=True)
    (addon / "mappings").mkdir(parents=True)
    (core / "mappings" / "t.csv").write_text(
        "# a comment block\nk,v\na,core_a\nb,core_b\nc,core_c\n", encoding="utf-8"
    )
    (addon / "mappings" / "t.csv").write_text(
        "k,v\nb,addon_b\nd,addon_d\n", encoding="utf-8"
    )
    monkeypatch.setattr(layers, "REPO_ROOT", core)
    layers.configure([addon])
    try:
        merged = layers.path("mappings/t.csv")
        assert [(r["k"], r["v"]) for r in _rows(merged)] == [
            ("a", "core_a"),
            ("b", "addon_b"),  # replaced in place
            ("c", "core_c"),
            ("d", "addon_d"),  # new key appended
        ]
        assert merged.read_text(encoding="utf-8").startswith("# a comment block")
    finally:
        layers.configure(())


def test_a_table_in_one_layer_is_read_from_that_layer(tmp_path, monkeypatch):
    core = tmp_path / "core"
    addon = tmp_path / "addon"
    (core / "overrides").mkdir(parents=True)
    (addon / "overrides").mkdir(parents=True)
    (addon / "overrides" / "only_addon.csv").write_text("k,v\nx,1\n", encoding="utf-8")
    (core / "overrides" / "only_core.csv").write_text("k,v\ny,2\n", encoding="utf-8")
    monkeypatch.setattr(layers, "REPO_ROOT", core)
    layers.configure([addon])
    try:
        assert layers.path("overrides/only_addon.csv") == addon / "overrides" / "only_addon.csv"
        assert layers.path("overrides/only_core.csv") == core / "overrides" / "only_core.csv"
        # a missing table resolves to the core path, so `.exists()` still works
        assert not layers.path("overrides/none.csv").exists()
        # a path outside mappings/ and overrides/ is never layered
        assert layers.path("docs/evidence/x.csv") == core / "docs" / "evidence" / "x.csv"
    finally:
        layers.configure(())


def test_declared_key_columns_are_used(tmp_path, monkeypatch):
    core = tmp_path / "core"
    addon = tmp_path / "addon"
    for root in (core, addon):
        (root / "mappings").mkdir(parents=True)
    rel = "mappings/character_effects.csv"  # key = (ck2_key, level)
    (core / rel).write_text(
        "ck2_key,level,ck3_key\nx,history,a\nx,effect,b\n", encoding="utf-8"
    )
    (addon / rel).write_text("ck2_key,level,ck3_key\nx,effect,B\n", encoding="utf-8")
    monkeypatch.setattr(layers, "REPO_ROOT", core)
    layers.configure([addon])
    try:
        got = {(r["ck2_key"], r["level"]): r["ck3_key"] for r in _rows(layers.path(rel))}
        assert got == {("x", "history"): "a", ("x", "effect"): "B"}
    finally:
        layers.configure(())


def test_faerun_addon_rows_win_over_core_rows():
    """The shipped add-on really layers: a Faerûn-only key is visible, a
    generic one is kept, and nothing is duplicated."""
    merged = _rows(layers.path("mappings/nicknames.csv"))
    keys = [r["ck2_nickname"] for r in merged]
    assert len(keys) == len(set(keys))
    core_keys = {r["ck2_nickname"] for r in _rows(REPO / "mappings" / "nicknames.csv")}
    addon_keys = {
        r["ck2_nickname"]
        for r in _rows(REPO / "addons" / "faerun" / "mappings" / "nicknames.csv")
    }
    assert core_keys and addon_keys and not (core_keys & addon_keys)
    assert set(keys) == core_keys | addon_keys


def test_core_ships_no_faerun_only_table():
    """A table that only makes sense for one mod lives in its add-on."""
    for name in ("trait_ck2_to_ck3.csv", "trait_id_map.csv", "mod_trait_treatment.csv"):
        assert not (REPO / "mappings" / name).exists()
        assert (REPO / "addons" / "faerun" / "mappings" / name).exists()
    for name in ("race_of_culture_group.csv", "race_lifespan.csv", "loc_keys.csv"):
        assert not (REPO / "overrides" / name).exists()


# -- config ------------------------------------------------------------------
CONFIG = """
[addons]
paths = ["{addon}"]

[mod]
name = "Mini Mod"
prefix = "mini"
bookmark_date = "1066.9.15"

[paths]
ck2_game = "{ck2_game}"
ck2_mod = "{ck2_mod}"
ck3_game = "{ck3_game}"
out = "{out}"
"""


def test_config_addons_resolve_against_the_config_directory(tmp_path):
    (tmp_path / "ad").mkdir()
    path = tmp_path / "c.toml"
    path.write_text(
        CONFIG.format(
            addon="ad", ck2_game=tmp_path, ck2_mod=tmp_path, ck3_game=tmp_path, out=tmp_path / "o"
        )
    )
    cfg = Config.load(path)
    assert cfg.addons == ((tmp_path / "ad").resolve(),)
    assert cfg.short_name == "Mini Mod"  # defaults to the full name
    assert layers.addons() == cfg.addons


def test_config_without_addons_is_core_only(tmp_path):
    path = tmp_path / "c.toml"
    path.write_text(
        CONFIG.replace('[addons]\npaths = ["{addon}"]\n', "").format(
            ck2_game=tmp_path, ck2_mod=tmp_path, ck3_game=tmp_path, out=tmp_path / "o"
        )
    )
    cfg = Config.load(path)
    assert cfg.addons == ()
    assert layers.addons() == ()


def test_a_missing_addon_directory_is_an_error(tmp_path):
    path = tmp_path / "c.toml"
    path.write_text(
        CONFIG.format(
            addon="nope", ck2_game=tmp_path, ck2_mod=tmp_path, ck3_game=tmp_path, out=tmp_path / "o"
        )
    )
    # not a directory: the config resolves it against the repo root, then fails
    with pytest.raises(layers.LayerError):
        Config.load(path)


def test_state_dir_is_per_mod_and_not_evidence(tmp_path):
    path = tmp_path / "c.toml"
    text = CONFIG.replace('[addons]\npaths = ["{addon}"]\n', "").format(
        ck2_game=tmp_path, ck2_mod=tmp_path, ck3_game=tmp_path, out=tmp_path / "o"
    )
    path.write_text(text)
    cfg = Config.load(path)
    assert cfg.state_dir == REPO / "build" / "mini" / "state"
    assert "evidence" not in cfg.state_dir.parts
    path.write_text(text.replace('out = "', f'state = "{tmp_path / "st"}"\nout = "', 1))
    assert Config.load(path).state_dir == tmp_path / "st"


def test_holding_types_are_layered():
    from ck2ck3.titles import tables

    assert tables.map_holding("castle") == ("castle_holding", None)
    # a Faerun-only type is the add-on's row ...
    assert tables.map_holding("ct_spelljammer_port")[0] == "city_holding"
    # ... and unknown to the bare core
    layers.configure(())
    assert tables.map_holding("ct_spelljammer_port") == (None, None)


def test_the_cli_requires_a_config():
    from ck2ck3.cli import main

    assert main([]) == 2


# -- the core alone, on a small mod that names nothing of Faerun --------------
MINI_CULTURES = """
anglo_group = {
\tgraphical_cultures = { westerngfx }
\tcolor = { 0.2 0.3 0.4 }

\tmini_saxon = {
\t\tgraphical_cultures = { westerngfx }
\t\tcolor = { 0.1 0.2 0.3 }
\t\tmale_names = { Alfred Edmund }
\t\tfemale_names = { Edith Ada }
\t\tfrom_dynasty_prefix = "of "
\t}
}
"""

MINI_RELIGIONS = """
mini_group = {
\tgraphical_culture = westerngfx
\tcolor = { 0.8 0.8 0.6 }

\tmini_faith = {
\t\ticon = 1
\t\theresy_icon = 1
\t\tcolor = { 0.1 0.2 0.3 }
\t\thigh_god_name = GOD_MINI
\t\tgod_names = { GOD_MINI }
\t\tevil_god_names = { GOD_EVIL }
\t\tscripture_name = words_of_mini
\t\tpriest_title = PRIEST
\t\tcrusade_name = CRUSADE
\t}
}
"""

MINI_DYNASTIES = """
1 = {
\tname = "Wessex"
\tculture = mini_saxon
}
2 = {
\tname = "Mercia"
\tculture = mini_saxon
}
"""

MINI_TRAITS = """
brave = {
\tcombat_rating = 5
}
mini_marked = {
\tdiplomacy = 1
}
"""

MINI_CHARACTERS = """
5000 = {
\tname = "Alfred"
\tdynasty = 1
\treligion = mini_faith
\tculture = mini_saxon
\tmartial = 6
\tadd_trait = brave
\t800.1.1 = { birth = "800.1.1" }
}
"""


@pytest.fixture
def mini_mod(tmp_path):
    ck2 = tmp_path / "ck2mod"
    for rel, text in (
        ("common/cultures/mini.txt", MINI_CULTURES),
        ("common/religions/mini.txt", MINI_RELIGIONS),
        ("common/dynasties/mini.txt", MINI_DYNASTIES),
        ("common/traits/mini.txt", MINI_TRAITS),
        ("history/characters/mini.txt", MINI_CHARACTERS),
    ):
        path = ck2 / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="cp1252")
    cfg = tmp_path / "mini.toml"
    out = tmp_path / "out"
    out.mkdir()
    (out / "README.md").write_text("keep\n")
    cfg.write_text(
        CONFIG.replace('[addons]\npaths = ["{addon}"]\n', "").format(
            ck2_game=tmp_path / "ck2", ck2_mod=ck2, ck3_game=CK3, out=out
        )
    )
    return cfg, out


@pytest.mark.skipif(not CK3.is_dir(), reason="CK3 install absent")
def test_core_alone_converts_a_small_mod(mini_mod, monkeypatch, tmp_path):
    # Steps write their survey evidence into the repo's docs/evidence: not here.
    import ck2ck3.port.evidence as evidence

    monkeypatch.setattr(evidence, "REPO_ROOT", tmp_path / "repo")
    cfg_path, out = mini_mod
    config = Config.load(cfg_path)
    assert config.addons == () and layers.addons() == ()

    ctx, runs = run_steps(
        config,
        ["descriptor", "dynasties", "cultures", "religions", "traits", "characters"],
    )
    assert [r.name for r in runs] == [
        "descriptor", "dynasties", "cultures", "religions", "traits", "characters",
    ]
    assert all(r.error is None for r in runs)

    # files named after the mod's own prefix, never `fae_`
    written = sorted(p.relative_to(out).as_posix() for p in out.rglob("*") if p.is_file())
    assert "descriptor.mod" in written
    assert "common/traits/mini_traits.txt" in written
    assert "common/culture/cultures/mini_cultures.txt" in written or any(
        w.startswith("common/culture/cultures/mini_") for w in written
    )
    assert "localization/english/mini_dynasties_l_english.yml" in written
    assert any(w.startswith("history/characters/mini_") for w in written)
    assert not any("/fae_" in "/" + w or w.startswith("fae_") for w in written)

    # the mod's own trait is ported (no add-on classification says otherwise),
    # its vanilla one is deduped to CK3's
    traits = (out / "common/traits/mini_traits.txt").read_text(encoding="utf-8-sig")
    assert "mini_marked" in traits
    chars = "".join(
        p.read_text(encoding="utf-8-sig")
        for p in (out / "history/characters").glob("mini_*.txt")
    )
    assert "mini_5000" in chars
    # events/decisions need an add-on provenance table: skipped, not crashed
    ctx2, runs2 = run_steps(config, ["events", "decisions"])
    assert all(r.result.skipped for r in runs2)
