# Hand-off: lane `race-wiring` (2026-12-02)

Labels: `verified` = run in the game; `assumed` = reasoned.

## Result
- Step `races` wires the race library into the converter: library ethnicities, 3,515 per-character DNAs, lich/vampire hook modifiers (`docs/step_races.md`). `verified`: game test passes (canary fired, 0 other failures, In Game 36 s), 0 error.log lines naming ethnicities/DNA/hooks, race screenshots in `docs/evidence/race_wiring/shots/`.
- Core stays mod-agnostic; Faerun rows are `addons/faerun/overrides/library_*.csv`; the library path is `[races] library` (absolute, in the add-on config).

## Decide
1. Land library fixes upstream (`ck3_fantasy_assets`): hook emitter `mode = add` and `eye_accessory` as morph are invalid in 1.21; `accessory = empty` does not exist. The converter patches both (`fix_hook_modes`, `accessory_modifiers`), so nothing blocks, but the library output is wrong as shipped.
2. DNA for humans stays off (`dna_for_humans = false`): culture ethnicities draw them. Turning it on adds ~55 MB.
3. Lifespans: CK3 ages faces by real years, so long-lived elves/dwarves look old. Needs a decision (`age_scale` is unused).

## How to rerun
- `uv run ck2ck3 --config addons/faerun/config.toml --steps races,characters,loc` (needs `build/fae/state/` from a `map` run for the other steps).
- Whole non-map regen + game test: `scripts/regen_nonmap_and_test.sh` (steps list now has `races`).
- Portraits: `uv run python -W ignore scripts/race_portrait_probe.py --config addons/faerun/config.toml /tmp/claude-1000/rw/probes`, then `scripts/race_play_shots.sh <out dir>` (takes the CK3 lock, regenerates `races`, 4 launches, ~15 min).
- Pitfalls learned: `-test` is observer-only (no event window); use `-skip -play=<title>`. `claudespace/scripts/ck3_probe_shots.sh` screenshots a stale `In Game` marker. A worktree needs `build/fae/state/` copied from another lane, or `history_titles` writes an empty province_mapping and the game crashes in bookmark generation.
