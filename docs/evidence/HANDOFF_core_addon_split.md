# Hand-off: lane `core-addon-split`

Branch `lane/core-addon-split` (from `lane/decisions-2026-12`, 1b89e35). Design and
rules: `docs/architecture_core_addon.md`; decision: `docs/DECISIONS.md` 2026-12-01 (second entry).
Two commits: the split (3d60119) and the follow-up (mod identity threaded, step state moved).

## Result (`verified`)

* **Generated Faerûn mod identical before/after.** Base = 1b89e35 in a separate worktree, after =
  this branch, both `ck2ck3 --config <faerun config> --out <scratch>` (full default order incl.
  `map` at `resolution_factor = 2`, ~14 min each); `diff -r` of the two output trees is empty,
  for the split and again for the follow-up (full run incl. `map`; the non-map steps were re-run
  once after a last fix to `titles/provinces.py`, map code untouched since).
* `pytest`: the same 7 environment failures as the base (CK3 1.21 install:
  `test_verify_ck3_keys_script_passes`, 2 in `test_step_religions`, 4 in `test_traits`), after a
  `map` run has built `build/fae/state/` (without it 4 tests skip and `test_faerun_run_counts` reads 470).
* **Core alone runs**: `tests/test_core_addon.py::test_core_alone_converts_a_small_mod` (five-file CK2
  mod naming nothing of Faerûn; `mini_*` files, no `fae_*`; `events`/`decisions` skip).

## What moved

| from | to |
|---|---|
| `configs/faerun*.toml` (5) | `addons/faerun/config*.toml` (`[addons] paths = ["."]`, `short_name = "Faerun"`) |
| `mappings/{loc_key_renames_*,trait_ck2_to_ck3,trait_id_map}.csv`, `overrides/{race_of_culture_group,ethnicity_of_culture_group,traditions_of_culture_group,race_lifespan,loc_keys,barony_seeds_ck2positions}.csv` | `addons/faerun/` |
| `docs/evidence/faerun_custom_traits.csv` | `addons/faerun/mappings/mod_trait_treatment.csv` |
| `docs/evidence/{events,decisions,on_actions}_provenance.csv` | `addons/faerun/mappings/` |
| Faerûn rows of `triggers`, `effects`, `death_reasons`, `modifiers`, `nicknames`, `government_map`, `opinion_modifier_map`, `terrain_history_overrides`, `overrides/{gfx_of_culture_group,lake_to_land,river_valleys}` | same names under `addons/faerun/` (`scripts/split_core_addon_tables.py`) |
| Faerûn holding types (`ct_spelljammer_port`, `ct_planar_portal`) from `titles/tables.py` | `addons/faerun/mappings/holding_map.csv` (core: `mappings/holding_map.csv`) |
| `docs/evidence/{barony_set,province_id_map}.csv` | step state `build/<prefix>/state/` (`Config.state_dir`, `[paths] state`, gitignored) |

Follow-up code changes: no library default `prefix="fae"`/`label="Faerun"` remains (dataclass fields are
`kw_only` and required; `group_prefix`/`mod` arguments required); `OUTPUTS` use `{prefix}` and
`steps.owned_outputs()`; comment texts naming Faerûn carry `{mod}` filled from `[mod] short_name`;
`layers.generation` lets parsed layered tables be cached safely.

## Remaining Faerûn coupling in core (none changes behaviour)

* `src/ck2ck3/map/terrain.py:41-70`: `coastal`/`glacier`/`subterranean`/`pti` in the fallback
  CK2->CK3 terrain map and `NO_CK3_EQUIVALENT` (the Faerûn config overrides the whole map; the notes
  dict still applies). Not moved: needs a config reader for the notes.
* `src/ck2ck3/titles/tables.py` succession-law table, "Faerun-custom" block (`succ_magic_*`,
  `succ_divine_*`, `succ_ordning`, ...): same reason.
* `lake_names = ["Lakes"]` default at `steps/map.py:377`, `map/config.py:806`.
* Provenance CSV column `faerun_file`: `steps/events.py:321-331`, `steps/decisions.py:116-128`;
  trait-origin label `"faerun"` at `port/tables.py:244`.
* `titles/coa.py` header text says "3455 CK2 gfx/flags" (a Faerûn count in a generated comment).
* `steps/tc_template.py:65,146`: `OUTPUTS` reads the core table at import, so an add-on cannot add rows.
* Process-global layer state (`ck2ck3.layers`): one process converts one mod.

## For the coordinator

* `build/` is new and gitignored: the committed `docs/evidence/{barony_set,province_id_map}.csv` were
  removed from the index. A fresh checkout needs one `map` run before the tests that read the state
  (they skip or, for `test_faerun_run_counts`, fail with 470) go green.
* `scripts/split_core_addon_tables.py` is one-off (refuses to run twice).
* `scripts/export_opinion_modifier_map.py` writes the whole opinion table into the add-on (core rows duplicated
  there, harmless: add-on wins by key).
