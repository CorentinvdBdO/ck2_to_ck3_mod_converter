# HANDOFF: religion-121-layout

Branch `lane/religion-121-layout` (from `lane/ck3-121-survey` e4c4f0f). Facts: `docs/formats_religion_121.md`.

## Counts (regenerated scratch mod, `scripts/run_nonmap_steps.sh`)
- 15 religions, 15 families, 94 faiths in 15 `faith_types` files; 469 holy sites over 254 counties.
- `history/faiths/fae_faiths.txt`: 94 `created = yes` entries.
- `scripts/survey_ck3_121.py`: doctrine 0 missing of 45, tenet 0 of 7, tenet-as-doctrine 0 of 0, holy site 0 of 254, religion family 0 of 15 (was 8 + 1 missing).
- Entry-level section: `religion_types` unseen keys 3 -> 1 (`eminent_holy_sites_min`, documented in `_religion_types.info:21`); `religion_family_types` 1 -> 0.
- `uv run pytest tests/test_step_religions.py`: 29 passed (7 Faerun-clone tests run only where `Faerun/` exists); the two 1.19 vocabulary tests were rewritten to read `doctrine_group_type` and `tenet_types`.

## Decisions taken
- No `main_rite`, no rite types, no `rite =` in history: dynamic main rite (`assumed`, needs the launch).
- `religion =` kept in character/province/bookmark history: vanilla 1.21 still writes it.
- `eminent_holy_sites_min = 0` on every religion (else default 1 might demand an eminent site we do not have; `assumed`).
- 4 extra mandatory doctrine groups copied from vanilla paganism.
- `common/religion/*` stays out of `replace_paths` (0 faith id collisions).

## For the coordinator
- tc_template rows for `faith_types`, `rite_types`, `history/faiths` stay with `ck3-121-loadfix`; this step writes none at a vanilla path.
- `descriptor` still says `supported_version = 1.19.*` (retarget lane).
- In-game check pending: faith with no eminent site, dynamic rite, `on_rite_change` hookup.
