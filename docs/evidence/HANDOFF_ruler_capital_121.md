# Hand-off: lane `ruler-capital-121`

Branch `lane/ruler-capital-121` from `dce468d` (`lane/tc-vanilla-refs-121`). Companion branch `lane/canary-gate` in `../claudespace`.

## 1. Why builds 22-27 "passed" (verified)

- Every `tests_faerun_*` report from 2026-12-01 16:51 to 2026-12-02 07:48 says `failures 0 / 0 total`. `fae_canary_must_fail` is in `tests/fae_generated_tests.txt` of every one of those builds, so the runner executed nothing. "108 tests" is test ids seen in files.
- Cause, by A/B launches on copies of the output repo (claudespace `docs/ck3_test_framework.md` 8.2): build 27 silent; build 28 fired; build 27 plus only vanilla's `00_pool_repopulation_character_templates.txt` shadow fired; build 28 without that file silent. The coat-of-arms lists play no part. Engine mechanism `assumed`.
- Fix on the converter side already existed: lane `tc-vanilla-refs-121` commit `c018cfc`.

## 2. Which rulers fail `fae_map_every_ruler_holds_its_capital` (verified in game, build 28)

Diagnostic effect test (`every_ruler` with `limit`, `debug_log` per class) on a copy of the mod, 1357.1.1:

| class | count |
|---|---|
| failing playable rulers | 116 |
| of which `is_landless_ruler = yes` (merchant families, adventurer camps) | 113 |
| non-landless, holds no county (`d_deep_realm` 17260, `d_plains_of_purple_dust` 10757; the two `succession_partition.cpp:384 has no capital` lines in error.log) | 2 |
| non-landless, highest tier county, primary title titular, capital county not theirs (age 59, AI; a `c_merchant_*` under `republic_government`, `assumed`) | 1 |

- None of the 1.21 government lanes broke anything: theocracy/tribal/holy-order rulers all pass. The failures are landless rulers by design plus 3 CK2 data oddities.
- Vanilla 1.21 with `-test` (no mod) does not fail `test_historical_capitals`, but vanilla has no landless ruler alive at 1066; its merchants (`history/titles/03_starting_merchant_families.txt`) end in 868. Vanilla merchant counties own no barony and name another county as `capital` (`game/common/landed_titles/01_patrician_and_merchant_families.txt:14`), so they cannot satisfy the test by design.
- Static replay: `uv run scripts/ruler_capital_audit.py <mod dir> [--csv OUT]` reports 128 (116 in game; the gap is playability rules it does not model). Its model: a ruler passes if its primary capital barony or any held county's capital barony is its own; an unheld barony belongs to the county holder (`assumed` engine default, consistent with the game's counts).

## 3. What changed

- Generated test exempts `is_landless_ruler = yes`, `primary_title = { is_titular = yes }` and rulers with no held county (`src/ck2ck3/steps/tests.py`). History is unchanged: nothing there is wrong, the 3 non-landless cases are CK2's own data (a duke with no county) and the engine copes (one error.log line each).
- Open for the coordinator: the 2 county-less dukes could instead have their title left vacant or be given a county; that would invent or drop content, so it was not done.

## 4. Runner and regen script

- `claudespace/scripts/ck3_test.sh`: exit 6 and an INVALID RUN report section when the canary is not among the failures; exit 0 means canary fired and nothing else failed.
- `scripts/regen_nonmap_and_test.sh`: pass = runner exit 0 and a `canary    fired ... 0 failure(s) besides it` line.

## 5. Claims from builds 22-27 now unproven

- Any statement "game test: 0 failures / tests green" for builds 22-27 (STATUS.md, lane hand-offs `HANDOFF_*_121.md`): the scripted tests did not run. Cheap re-run: `scripts/regen_nonmap_and_test.sh` on each lane's code, or the single run recorded below on the combined build.
- Claims that stand: soak alive / In Game reached, tiger and `MISSES: 0` checks, error.log class counts (independent of the test runner).
- Re-run of this lane (combined `dce468d` code + this fix): runner exit 0, canary fired, 1 failure of 108 (the canary), In Game reached, 120 s soak alive; log `docs/evidence/regen_ruler_capital_121.log`, report `claudespace/docs/evidence/tests_faerun_ck2_to_ck3_converted_2026-12-02_085834.md`.
