# Hand-off: lane `landless-titles-121`

Branch `lane/landless-titles-121` (from `lane/governments-121` a625440). Install CK3 1.21.0.3. Full write-up: `docs/step_landless_titles.md`.

## Result (`verified` unless marked)
- **Holy orders**: 20 titles -> `title_type_holy_order`; step `holy_orders` creates them at game start; 9 created in game (`debug_log`), 2 find no barony, 9 have no living non-ruler holder.
- **Mercenaries**: 1.21 has no landed mercenary government (answer to the user's question: no). 135 CK2 bands -> `mercenary_names` of their culture; titles stay feudal landless.
- **Merchant families**: 161 `b_x` -> `c_merchant_x` landless counties, 150 `merchant_government` + 11 `republic_government`; `e_pirates` -> `d_laamp_pirates`.
- **Game**: `flock ... ck3_test.sh faerun_ck2_to_ck3_converted --headless --no-vanilla-tests` reached In Game ~36 s, 108 tests 0 failed, 0 `error.log` lines naming the mod (`docs/evidence/landless_titles_121_gametest.log`).
- **Error classes**: no error names a `c_merchant_*`/`d_laamp_*`/`fae_ho_*` id. The order setup adds 2 lines of vanilla perk noise (`Failed to fetch a valid faith 'catholic'` in `court_of_shadows_perk`) and an engine warning "requested both explicit holy order and random holy order" that vanilla's own neutral effect also draws. `assumed`: no other new class; the committed `tc_template_error_classes.csv` is a 1.19-era table and cannot serve as baseline (this run: `docs/evidence/landless_titles_121_error_classes.csv`, 99,060 lines).
- `check_governments.py`: `MISSES: 0`, 0 theocracy/republic/merchant capital mismatches (`docs/evidence/landless_titles_121_governments_check.txt`).

## Run it
`uv run ck2ck3 --config addons/faerun/config.toml --steps titles,history_titles,holy_orders` (+ `cultures,loc` for mercenary names); the full non-map regen log is `docs/evidence/landless_titles_121_regen.log` (the `map` step was not re-run: unchanged by this lane, `build/fae/state` reused). Output repo changed, not committed there.

## For the coordinator
1. Merge order: this lane is stacked on `lane/governments-121`; `landed.py`/`history.py`/`model.py`/`tables.py` overlap that worker's tribal/ecclesiastical work (expect a small conflict in `tables.derive_government`).
2. `addons/faerun/mappings/loc_key_renames_titles.csv` regenerated: +2090 rows (the committed table was stale vs the 3704-barony plan, not only this lane).
3. (Resolved by user: dropped, 59 become camps, see update below.)
4. (Resolved by user: vacant orders get faith-gated types, see update below.)

## Update: mercenary camps and vacant orders (user "yes to both", `docs/DECISIONS.md`)
- 59 held bands -> `d_laamp_*` camps (8 vassal bands independent), 77 + the 136 definitions dropped; `camp_purpose_mercenaries` added in the history effect. Game: In Game ~39 s, 108 tests 0 failed, 0 `error.log` lines name the mod; camps: 59 emitted, 0 history errors name one; 1 `camp_purpose_mercenaries:on_pass` domicile context error (cosmetic, one holder, `assumed`).
- Holy orders: 9 created in game (unchanged), 9 vacant faith-gated types added (all 20 titles typed). Counts: duchies 903, camps 59, `landless_adventurer_government` 60 (59 camps + `d_laamp_pirates`).
- Evidence: `landless_titles_121_regen_camps.log`, `_governments_check_camps.txt`, `_gametest_camps.log`.
