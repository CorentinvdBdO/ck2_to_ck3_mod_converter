# Core + add-on architecture

Decision 2026-12-01 (`docs/DECISIONS.md`): the converter is split into a **core**
that converts any CK2 mod and an **add-on** per mod that carries every choice
specific to it. The Faerûn mod is the core run with `addons/faerun`. The split
changes no behaviour: a full Faerûn run before and after is byte-identical
(`docs/evidence/HANDOFF_core_addon_split.md`).

## Layout

```
src/ck2ck3/            the converter: parser, steps, map, titles, port, layers
mappings/              GENERIC tables: CK2 vanilla -> CK3 vanilla
overrides/             GENERIC human input (CK2 vanilla graphical cultures, empty templates)
addons/<mod>/
    config.toml        the run config: [addons] paths = ["."], [mod], [paths], [map] ...
    config_*.toml      variants (scratch / before-configs)
    mappings/          the mod's rows of a core table, or tables only it needs
    overrides/         the mod's human input
scripts/               surveys, generators, verifiers (the Faerûn ones default to addons/faerun)
```

Core and add-on tables share one schema: a table in `addons/<mod>/mappings/x.csv`
has exactly the columns of `mappings/x.csv`.

## Layering rules (`ck2ck3.layers`)

1. The run config lists its add-ons: `[addons] paths = ["."]`. A relative path
   resolves against the **config file's own directory**, then the repository root,
   so `"."` means "the add-on this `config.toml` lives in" and an add-on can sit
   outside the repo. No `[addons]` table = core only.
2. A reader asks for a repo-relative name (`mappings/x.csv`, `overrides/y.csv`) and
   `layers.path()` returns the file to open:
   * present in **one** layer: that file, untouched;
   * present in **several**: a merged file (per-process temp dir). Core rows keep
     their order; an add-on row with the key of a core row **replaces it in place**;
     new keys are appended, add-ons in config order (a later add-on beats an earlier);
   * present nowhere: the core path (so `.exists()` still answers false).
3. The merge **key** is the first column unless `layers.KEY_COLUMNS` names others
   (`character_effects`: `ck2_key,level`; `tree_mix`: `ck3_terrain,climate,lat_band`; ...).
   A table an add-on extends with a non-first-column key must be listed there.
4. `#` comment lines and blank lines are skipped when reading (CLAUDE.md invariant);
   a merged file opens with the comment blocks of every layer.
5. Anything not under `mappings/` or `overrides/` (`docs/evidence/...`) is not layered.
6. A step that needs data only the mod can supply (`events`/`decisions` need
   `mappings/events_provenance.csv` / `decisions_provenance.csv`) **skips itself**
   with a summary saying so when the table is absent; it never crashes.
7. Config paths such as `terrain_paint_csv = "mappings/terrain_paint.csv"` are layered
   names too (`ck2ck3.map.build._repo_path`, `layers.resolve_repo_path`).

`Config.load` calls `layers.configure(addons)`. The state is process-global because
a dozen readers (`port.tables.load_tables()`, `traits.tables.load_tables()`, the map
config) have no `Config` in hand. One process = one mod. `tests/conftest.py` configures
the Faerûn add-on for every test; `tests/test_core_addon.py` configures none.

## What is where

Generic (core): the field tables (`character_fields`, `culture_fields`,
`religion_fields`, `title_fields`, `trait_fields`), `modifiers`, `vanilla_traits`
(CK2 vanilla trait -> CK3 vanilla trait), the trigger/effect/event-target vocabulary,
`events_ck2_ck3_vanilla`, `on_actions_ck2_ck3`, `event_themes`, `tc_template`, every
map raster table (`terrain_paint`, `water_profile`, `surround_profile`, `locator_offsets`,
`tree_*`, `relief_paint*`, `colormap_tints`), and the CK2 **vanilla** rows of
`nicknames`, `death_reasons`, `government_map`, `opinion_modifier_map`, `triggers`,
`effects`, `terrain_history_overrides`, plus `overrides/gfx_of_culture_group.csv`
(CK2 vanilla graphical culture -> CK3 coa/building/clothing/unit gfx).

Add-on (`addons/faerun`): the rows of those tables naming Faerûn-only keys
(`scripts/split_core_addon_tables.py` states each rule: a key absent from the CK2
vanilla install, or a note naming Faerûn), whole survey outputs of a Faerûn run
(`loc_key_renames_*`, `trait_ck2_to_ck3`, `trait_id_map`, `overrides/loc_keys.csv`),
the trait classification (`mod_trait_treatment`), the event/decision/on_action
provenance, and every override (race/ethnicity/tradition per culture group, lifespan,
lake/river relief rules, barony seeds).

## Writing an add-on for another CK2 mod

1. `addons/<mod>/config.toml`: copy `addons/faerun/config.toml`; keep `[addons] paths = ["."]`;
   set `[mod] name/prefix/short_name/bookmark_date`, `[paths] ck2_mod/ck2_game/ck3_game/out`, `[map]`.
   Every generated file name and id uses `[mod] prefix`.
2. Run the core as is: `uv run ck2ck3 --config addons/<mod>/config.toml`. Generic tables
   already map CK2 vanilla to CK3 vanilla (Byzantine gfx -> CK3 Byzantine, a vanilla trait ->
   its CK3 trait). Read the run's warnings: each names the table that lacks a row.
3. For each thing the mod invented, add a row in the add-on, same schema, same key
   column as the core table: a custom trait the mod keeps (`mappings/mod_trait_treatment.csv`:
   `ck2_trait,source_file,ck3_treatment,note`), a graphical culture (`overrides/gfx_of_culture_group.csv`),
   a culture group's ethnicity/traditions, a custom death reason or nickname, a government.
4. `events`/`decisions` need a provenance table of which CK2 events/decisions are new or
   modified against CK2 vanilla: `uv run scripts/events_provenance.py --ck2-mod <dir> --out-dir addons/<mod>/mappings`.
5. Verify: `uv run scripts/verify_ck3_keys.py --addon addons/<mod>`; `ck3-tiger` on the output.
6. Never edit a core table for one mod's sake and never put a mod fact in `src/`.

## Mod identity and state

* **No library default names Faerûn.** `[mod] prefix` (file names, ids) and
  `[mod] short_name` (the mod's name in generated-file header comments and the bookmark
  group; default `[mod] name`) are required arguments everywhere below the step layer.
  Texts that name the mod in a table or constant carry a `{mod}` placeholder filled with
  `short_name` (`titles/landed.py`, `provinces.py`, `tables.py`, `port/characters.py`).
  `OUTPUTS` entries use `{prefix}`; `ck2ck3.steps.owned_outputs(module, prefix)` fills it in.
* **Step-to-step state is not evidence.** `barony_set.csv` and `province_id_map.csv` (written
  by `map`, read by `titles`, `religions`, `history_titles`) live in `Config.state_dir`:
  `[paths] state`, default `build/<prefix>/state/` (gitignored). Rebuild it with a `map` run.
  `docs/evidence/` keeps only evidence (surveys, reports, run logs). Tests and scripts that
  need the state skip, or say so, when it has not been built.
* Holding types (`mappings/holding_map.csv`) are a layered table: the core has the CK2 vanilla
  types, a mod's own (`ct_spelljammer_port`) are add-on rows.

## Known limits (see the hand-off for file:line)

* Faerûn terrain categories remain in `ck2ck3.map.terrain` (fallback map and `NO_CK3_EQUIVALENT`)
  and Faerûn succession laws in `titles/tables.py`: moving them needs a config/CSV reader and was
  left out.
* The `faerun_file` column of the provenance CSVs and the `"faerun"` trait-origin label are schema names.
* `tc_template` rows are read once at import (its `OUTPUTS`), so an add-on cannot add rows.
* Layer state is process-global: one process converts one mod.
