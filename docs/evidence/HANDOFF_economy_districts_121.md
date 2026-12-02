# Hand-off: economy-districts-121

Branch `lane/economy-districts-121` (from `ac4ef49`). Rules and limits: `docs/step_economy.md`.

## Result (`verified` 2026-12-02)
- Regen into `claudespace/mods/faerun_ck2_to_ck3_converted` + game test in one flock: In Game, 108 tests 0 failed, 0 `error.log` lines naming the mod (`docs/evidence/economy_districts_121_run.log`).
- `ci/checks.sh` green, 1498 tests. `scripts/check_economy_121.py`: MISSES 0 (4 district types / 5198 uses, 5 holdings, 2125 counties with goods).
- Emitted: `districts` per holding province (+ again on each dated `holding =`), `province_size` 4-6 on 203 provinces, `fae_county_trade_goods.txt` (8,349 county->good entries).
- error.log: 0 district/trade_good/province_size/history-province lines from our files; the 35+28+9 `add_*_district (no province)` and `common/buildings/*` title_links lines are vanilla scripts, unchanged by this lane (`assumed` identical to before: the 1.21 baseline log was overwritten by this run).
- Dead 1.19 economy text removed: wonder routes, trade-post notes, `_development_growth_factor` rationale.

## Not done / decisions for the coordinator
1. CK2 gives no per-province buildings, wealth or trade goods; resource, villages, military districts are not invented (thinner economy than vanilla; vanilla scripts ~2-3 extra districts per province).
2. Trade goods are a deterministic terrain-conditioned draw (not CK2 data). Accept, or pin counties in `addons/faerun/overrides/county_trade_goods.csv`.
3. Wonders (31) stay comments; special districts need authored content (`submod` lane).
4. `map` step not rerun; the `economy` step reads its `province_terrain` and `state/barony_set.csv`, skips without them.
5. Output dir is shared by three lanes: rebuild after merge. `scripts/regen_economy_121.sh` does regen + check + game test under the lock.
