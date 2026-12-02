# Hand-off: lane `race-wiring-2` (2026-12-02)

Labels: `verified` = run (test or game); `assumed` = reasoned.

## Result
- The converter patches are gone: `fix_hook_modes` and its `eye_accessory` retyping removed, accessory pins come from the library (`pin` in `scripts/races_bridge.py`'s reply). Library `ck3_fantasy_assets` `ea57ed1` owns the fixed emitters (`docs/step_races.md`, findings 1-2).
- New output `gfx/portraits/portrait_modifiers/<prefix>_race_ageing.txt` (8 races, 68 KB): `gene_age = no_aging` while real age x `age_scale` < 60, selected by DNA character ids and culture ids (`races.age_selectors`). `verified` in the library's probe mods (a dwarf of 100: old vs adult); on Faerun characters `assumed` (no real-character screenshot taken: the 4-launch `race_play_shots.sh` rebuilds the shared mod dir).
- `verified`: full non-map regen into the mod worktree `../claudespace/mods/faerun_rw2` + `scripts/regen_nonmap_and_test.sh` (`MOD_NAME=faerun_rw2`): exit 0, canary fired, 0 other failures, 0 `error.log` lines naming the race files (`docs/evidence/race_wiring_2/`).
- Tests: 1466 passed (`-m "not slow"`); new `test_age_selectors_only_for_slow_ageing_races`, accessory test now takes the library's `pin`.

## Process notes
- The shared mod dir `../claudespace/mods/faerun_ck2_to_ck3_converted` was on `build32-terrain-fidelity-2` with 1284 uncommitted deletions (another lane's state), so this lane did not touch it: it built into a second git worktree of the mod repo, `lane/build33-race-wiring-2` from `origin/main` (5ec2df2). `scripts/regen_nonmap_and_test.sh` and `scripts/clean_step_outputs.py` gained `MOD_NAME` / `--out` for that; `check_economy_121` is now pointed at the built dir (it defaulted to the shared one and read MISSES: 1 from the other lane's half state).
- `terrain-fidelity-2` must merge the mod `main` after this lands (its branch is at 5ec2df2, the old main).

## Open
- Hooks `old`/`dead` not emitted (decision in `docs/DECISIONS.md` 2026-12-02); library offers `emit-age-modifiers --dead`.
- Residual elf aging at 300 y (white eyebrows, receding hair) is not `gene_age`; library `docs/race_ageing.md`.
- ck3-tiger `brace-placement` on every library `dna_data` entry (finding 3 of `race-wiring`) is unchanged: library `genes={ ... }` spacing; the game loads them.
