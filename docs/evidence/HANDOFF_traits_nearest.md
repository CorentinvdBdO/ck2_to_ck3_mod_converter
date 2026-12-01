# Hand-off: lane `traits-nearest`

Branch `lane/traits-nearest` (from `lane/core-addon-split` 9f282e7). Design and full table: `docs/mapping_traits_nearest.md`.

## What changed

* `mappings/vanilla_traits.csv`: 16 `approx` -> `nearest`; 7 `drop` -> `nearest` with a chosen CK3 trait; `scholar -> erudite` (1.21). Now 83 exact, 28 nearest, 1 sexuality, 0 drop (was 83 exact, 16 approx, 5 nearest, 1 sexuality, 7 drop).
* `mappings/trait_fields.csv`: `faith_modifier` row `none` (not in 1.21).
* Add-on tables regenerated (`scripts/build_trait_tables.py`, `build_loc_key_map.py`): `trait_id_map.csv`, `trait_ck2_to_ck3.csv`, `loc_key_renames_traits.csv`, `overrides/loc_keys.csv`.
* `src/ck2ck3/steps/decisions.py`: a `modifier = { }` inside an effect is trigger-shaped (7 x `error(wrong-use) add_trait` otherwise).
* `scripts/verify_ck3_keys.py` reads every `common/traits/*.txt`. Its remaining 6 MISSES are modifiers (`development_growth`, `county_opinion_add`), not this lane's.

## Verification (non-map steps, scratch `build/scratch/out_base` vs `out_new`, `verified`)

* `scripts/check_trait_targets.py --mod`: base 1 miss (`scholar` x79, absent from 1.21), new **0 misses** over 36,171 trait references.
* ck3-tiger 1.19.0 (reads the 1.21 game dir): base 77 `missing-item` + 2 `unknown-field` for `scholar`, all gone. New-only findings: 3 `warning(duplicate-item)` on `trait_erudite` loc (en/fr/de), the Faerûn `erudite` and CK2 `scholar` text both land on it; same class as the existing 66. No new error.
* Tiger limit: 1.19 does not know 1.21-only keys, and checks trait ids against the game dir it is given, so a trait id that 1.21 removed is caught only because the install is 1.21.

## Output diff by change kind (98 files differ)

* `history/characters` (53 files): 99 `trait = greedy` from `envious` (was `# CK2 trait envious: no CK3 counterpart`, 122 comments removed incl. dated repeats), 72 `scholar -> erudite` (76 lines out), 8 `stressed -> depressed_1`, 4 `experimenter -> logistician`, 3 `cavalry_leader -> open_terrain_expert`, plus the other former drops.
* Conflict comments added by the existing rule: 17 `envious -> greedy`, 9 `greedy -> greedy`, 5 `erudite -> erudite`, 2 `scholar -> erudite` (character already held the target).
* Characters step: 15,925 -> 15,813 commented CK2 entries (-112).
* Events (33 files): 159 -> 162 live, 1545 -> 1542 inert stubs; 77 `scholar -> erudite` renames; `modifier` fix rewrites commented drafts (`add_trait` -> `has_trait`, `combat_rating` note wording): ~3,700 changed draft-comment lines, no live behaviour except the 3 newly live events.
* `common/decisions` (6 files): `stressed` arguments now map, convertibility scores up by 0.03-0.23 on 6 decisions, none crosses `min_score`.
* `common/traits/fae_traits.txt`: 150 dedupes listed (was 143), Faerûn `erudite` no longer redefined (399 ported, was 400), `(approx)` labels now `(nearest)`.
* `localization` (4 yml): 156,800 -> 156,796 english keys (`erudite` loc no longer a ported-trait key).
* Per-pair rows: `docs/evidence/traits_nearest_output_diff.csv`.

## Decisions for the coordinator

1. Faerûn's own `erudite` (a mod trait) is now deduped to CK3's `erudite` automatically (existing exact-id rule, 1.21 declares it). Intended? The add-on could otherwise rename it.
2. `eunuch` stays a ported Faerûn trait; 1.21's lookup maps old `eunuch` to `eunuch_1`. Left alone (mod-specific call).
3. `scripts/apply_nearest_vanilla_traits.py` is a one-shot kept as the audit trail of the 7 chosen rows.
4. pytest: remaining failures are not this lane's: 6-modifier `verify_ck3_keys` and 2 `test_step_religions` doctrine tests.

## Follow-up (coordinator decisions, same branch)

* `erudite`: Faerûn's own trait dedupes to vanilla `erudite` (kept).
* `eunuch -> eunuch_1`: new `exact` row in the core `vanilla_traits.csv` (CK2 `02_traits.txt`; 113 rows, 84 exact). Traits step: 151 deduped, 398 ported. No ported `eunuch`, its missing icon/loc warnings are gone.
* Loc: new key-map mode `drop` (`ck2ck3.steps.loc.KeyMap`); deduped traits' CK2 strings are emitted nowhere (302 keys, `loc_key_renames_traits_vanilla.csv`, `traits.loc_key_drops`); mod traits keep their rename (796 keys).
* Re-verified: `check_trait_targets --mod` 0 misses; ck3-tiger vs base: no new-only finding; base-only now also lacks the 4 `duplicate-item` loc warnings and the eunuch icon/loc warnings (the earlier +3 `trait_erudite` warnings are gone).
