# Hand-off: lane `religion-doctrines-121`

Branch `lane/religion-doctrines-121` (from `lane/landless-titles-121` ac4ef49). Facts and file:line: `docs/step_religion_doctrines.md`.

## Result
- `verified`: engine pairing is the `theocracy_government_type` field, not `special_doctrine_is_christian_faith`.
- Step `religions` writes the field on every faith of `ecclesiastical_religions.csv` (Faerun: 5 faiths; core: 14 christian, none present in Faerun).
- Christian doctrine only on `christian_faith = yes` rows (core). Faerun rows `no` by decision.
- `scripts/check_religion_doctrines.py` (`MISSES: 0`, in `ci/checks.sh`): 48 doctrines, 7 tenets, government id; `--mod` audits 94 faiths.
- Tests: 6 new in `tests/test_step_religions.py`; `ci/checks.sh` green.

## Game proof
- `scripts/regen_and_test_121.sh` (one flock: non-map regen + `ck3_test.sh --headless --no-vanilla-tests`), log `docs/evidence/religion_doctrines_121_regen.log`: In Game, 108 tests, 0 failed, 0 error.log lines naming the mod.
- Output dir was overwritten by another lane's regen right after (no field there): coordinator's rebuild after merge restores it. Scratch `--steps religions` audit of this code: 5 ecclesiastical, MISSES 0.
- `faith_links`/religion error class (24,877 lines, `Failed to fetch a valid faith 'nestorian'/'orthodox'/'catholic'`, 20,843 for nestorian): vanilla scripts naming vanilla Christian faiths that Faerun does not define. Not reducible by this lane; no baseline log kept so no before/after delta (`assumed` unchanged).

## Open for the coordinator
- That error class needs vanilla-faith shadows or stub faiths for the christian ids (tc_template lane); not done.
- Output repo not committed.
