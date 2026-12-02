# Hand-off: lane `ck3-121-loadfix` (survey lanes 1 + 3 + 4)

Branch `lane/ck3-121-loadfix` from `lane/ck3-121-survey` (e4c4f0f). Target 1.21.0.3 only.

## Result (all `verified` on a mod regenerated into a scratch dir, never `../claudespace/mods`)

- `scripts/verify_ck3_keys.py` -> `MISSES: 0` (was 6).
- `scripts/tc_check_shadow_callers.py <mod>` -> 0 live callers (was 754 reported, 11 real).
- `scripts/survey_ck3_121.py --mod <mod>`: section 1 (paths) 0 (was 16), section 4 (tc_template) 0 unshadowed (was 44), no row's path gone.
- pytest: 1415 pass; 2 failures, both `tests/test_step_religions.py` (doctrine group lookups against the 1.21 install), owned by lane `religion-121-layout`. (Three failed on the survey branch; one did not reproduce here.)
- Not run: the game (instruction), ck3-tiger (1.19.0 binary cannot validate 1.21 religion).

## What changed

1. Retarget: descriptor `supported_version` default and all addon configs `1.21.*`; `ci/checks.sh` runs the survey as a non-blocking report (`CK3_MOD_DIR` points it at a scratch mod); `tc_scan_vanilla_refs.py` reads faiths from `faith_types`; `tc_check_shadow_callers.py` honours the mod's `replace_path`, ignores coat-of-arms rows and three data folders; survey section 1 gets `NOT_CK3_PATHS` (16 CK2-side literals, a reason each).
2. Modifiers: `*_techpoints` -> `prosperity_growth`, `tech_growth_modifier` -> `prosperity_growth_factor`, `*_revolt_risk` -> `popular_opinion_add` (x-100). The nine trait-modifier keys: eight are declared in 1.21 `modifier_definition_formats`, the ninth is `county_opinion_add` (now unreachable). `assumed`: prosperity is the successor of development; table with fit per row in `docs/mapping_modifiers.md`.
3. tc_template: 11 rows (gdp, pam, two story_cycles subfolders, `county_potential_trade_goods`, `holy_orders` as shadows; `faith_types`, `history/faiths`, `history/titles/ce3`, `history/characters/han` as `replace_path`; `rite_types` as `keep`), Mongol templates `shadow` -> `neutralise`. Counts and reasons: `docs/tc_template.md`.

## For the coordinator

1. `lane/religion-121-layout` must add `"common/religion/faith_types"` and `"history/faiths"` to `[mod] replace_paths` in `addons/faerun/config.toml`. Until it does, a `tc_template` run warns on both rows ("mode=replace_path but config does not list it"). I did not touch them. Merge note: I added two lines to the same list (`history/characters/han`, `history/titles/ce3`).
2. `rite_types` is `keep` (19 title refs in one file); `shadow_dirty` blanked 449 rite ids with live callers. If the religions step ever writes its own `rite_types`, revisit.
3. `src/ck2ck3/map/writers.py` still says vanilla regions carry `generate_modifiers = yes` and that traits use `<region>_development_growth_factor`. In 1.21 no vanilla region has `generate_modifiers` (0 files) and prosperity keys are static (`black_sea_coast_region_prosperity_growth`). The writer reads the flag from the install, so it self-adapts; only the comment is stale. Map lane's file, untouched.
4. Left unfixed by design: `history/titles/ce3`-style subfolders in other replaced folders (`history/cultures`, `history/provinces`, ...) were not found by the scan; re-run `tc_scan_vanilla_refs.py` after a CK3 patch.
5. `docs/evidence/tc_template_folders_121.csv` regenerated with the fixed faith source (153 faith/religion ids, was a wrong set).
6. Files outside the strict list that changed: `tests/test_cli.py`, `tests/test_step_tests.py`, `tests/test_traits.py` (version string, revolt key), `addons/faerun/config*.toml`.
