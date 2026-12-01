# Hand-off: lane `core-addon-split`

Branch `lane/core-addon-split` (from `lane/decisions-2026-12`, 1b89e35). Design and
rules: `docs/architecture_core_addon.md`; decision: `docs/DECISIONS.md` 2026-12-01 (second entry).

## Result (`verified`)

* **Generated Faerûn mod identical before/after.** Base = 1b89e35 in a separate
  worktree, after = this branch, both `uv run ck2ck3 --config <faerun config> --out <scratch>`
  (full default order incl. `map` at `resolution_factor = 2`, ~14 min each), `diff -r` of the two
  output trees: see the final line of "Diff" below.
* `pytest`: 7 failed / 1395 passed, **the same 7 as the base commit** (CK3 1.21 install:
  `test_verify_ck3_keys_script_passes`, 2 in `test_step_religions`, 4 in `test_traits`).
  Base: 7 failed / 1395 passed. New tests: `tests/test_core_addon.py`.
* **Core alone runs.** `test_core_alone_converts_a_small_mod`: no add-on, a five-file CK2 mod
  that names nothing of Faerûn, steps `descriptor,dynasties,cultures,religions,traits,characters`
  write `mini_*` files and no `fae_*`; `events`/`decisions` skip with a summary.

## Diff

First after-run showed 3 differing files (`fae_bookmarks.txt`, `fae_counties.txt`,
`fae_duchies.txt`): `titles/model.py` read `mappings/government_map.csv` directly, so the
Faerûn government rows (`celestial_government`, `nomadic_tribal_government`) were invisible.
Fixed (`layers.path`); the second after-run is the one that counts.

## What moved

| from | to |
|---|---|
| `configs/faerun*.toml` (5) | `addons/faerun/config*.toml`, each gained `[addons] paths = ["."]` and `short_name` |
| `mappings/{loc_key_renames_characters,_cultures_religions,_titles,_traits,trait_ck2_to_ck3,trait_id_map}.csv` | `addons/faerun/mappings/` (survey outputs of a Faerûn run) |
| `docs/evidence/faerun_custom_traits.csv` | `addons/faerun/mappings/mod_trait_treatment.csv` (renamed) |
| `docs/evidence/{events,decisions,on_actions}_provenance.csv` | `addons/faerun/mappings/` |
| `overrides/{race_of_culture_group,ethnicity_of_culture_group,traditions_of_culture_group,race_lifespan,loc_keys,barony_seeds_ck2positions}.csv` | `addons/faerun/overrides/` |
| Faerûn rows of `triggers` (26), `effects` (13), `death_reasons` (23), `modifiers` (7), `nicknames` (773), `government_map` (11), `opinion_modifier_map` (12), `terrain_history_overrides` (5), `overrides/gfx_of_culture_group` (5), `lake_to_land` (5), `river_valleys` (6) | same file name under `addons/faerun/` (rule per table: `scripts/split_core_addon_tables.py`) |

Code: new `src/ck2ck3/layers.py`; `Config.addons`/`short_name`; `overrides`, `port.tables`,
`traits.tables`, `steps/{loc,decisions,events,on_actions,tc_template}`, `map` config paths,
`titles/model` read through it. Hard-coded `fae_` file names now use `[mod] prefix`
(`dynasties`, `traits`, `on_actions`, trait group prefix, placeholder ethnicity, `<prefix>_unported`
comments); the bookmark-group, landed-titles and CoA header names use `[mod] short_name`.
`cli.py` has no default config. `events`/`decisions` skip when the add-on ships no provenance table.
Scripts that produce Faerûn tables now write into `addons/faerun`; the verifiers
(`verify_ck3_keys`, `verify_ck3_world_keys`, `verify_character_tables`) read the layered tables.

## Remaining Faerûn coupling in core (none changes behaviour; all listed, not fixed)

* Library defaults `prefix = "fae"` (steps always pass `[mod] prefix`): `src/ck2ck3/port/dynasties.py:47,195`,
  `port/characters.py:84,576,606`, `port/common.py:53`, `titles/{model.py:199,landed.py:134,provinces.py:161,history.py:155,coa.py:54,bookmarks.py:336}`,
  `steps/{events.py:916,decisions.py:477,cultures.py:724}`, `map/config.py:828,1202`, `traits/convert.py:51`
  (`label = "Faerun"` defaults at `titles/coa.py:55`, `landed.py:136`, `bookmarks.py:338`).
* `OUTPUTS` registry strings name `fae_` files: `steps/cultures.py:38`, `steps/religions.py:41` (the write
  itself uses the prefix); `steps/dynasties.py:36`.
* Faerûn text emitted into generated comments: `port/characters.py:557` ("Faerun defines it in its own
  common/nicknames"), `titles/provinces.py:32-54`, `titles/landed.py:41-56` (Faerûn-custom title keys
  `monster`/`planar`/`spectator`/`name_tier`), `titles/tables.py:139-140`.
* Faerûn vocabulary as code data: `map/terrain.py:41-70` (`coastal`/`glacier`/`subterranean`/`pti` in the
  fallback terrain map and `NO_CK3_EQUIVALENT`; the Faerûn config overrides the whole map anyway),
  `titles/tables.py:45,54` (`ct_spelljammer_port` holding type), `config.toml` `lake_names = ["Lakes"]` default at
  `steps/map.py:377`, `map/config.py:806`.
* Provenance column name `faerun_file` (schema of the provenance CSVs): `steps/events.py:321-331,1102-1191`,
  `steps/decisions.py:116-128,677-704`; `port/tables.py:244` origin label `"faerun"`.
* Inter-step state and evidence still go to this repo's `docs/evidence/` (`barony_set.csv`,
  `province_id_map.csv`, `ck2_flags.csv`, the characters/dynasties evidence): `titles/model.py:320-323`,
  `steps/religions.py:296`, `port/evidence.py:27`, `steps/map.py:81-89`. A second mod would overwrite them.
* `steps/tc_template.py:65,146`: `OUTPUTS` reads the core table at import, so an add-on cannot add rows.
* Process-global layer state (`ck2ck3.layers`): one process converts one mod.

## For the coordinator

* Decision needed: whether to thread `short_name`/prefix through the remaining library defaults and
  comment texts above (needs an output change for the comment ones, so not done here), and whether to
  move inter-step state out of `docs/evidence/` to `<out>.sidecar` first (second mod blocker).
* `scripts/split_core_addon_tables.py` is one-off (refuses to run twice).
* The `opinion_modifier_map` / `loc_key_renames_cultures_religions` generator
  (`scripts/export_opinion_modifier_map.py`) now writes the whole table into the add-on; core rows are
  duplicated there (harmless: same key, add-on wins).
