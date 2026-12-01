# Hand-off: lane `governments-121`

Branch `lane/governments-121` (from `lane/ck3-121-integration` 8de4038). Install: CK3 1.21.0.3.

## What changed (`verified` unless marked)
- **Theocracy from the holding.** A county-or-higher title whose capital barony holds a temple is `theocracy_government`
  (`tables.derive_government` rule 9, `docs/step_titles.md`). Faerun: 5 -> **107** theocracies. 11 temple capitals stay feudal
  through `addons/faerun/overrides/holder_government.csv` (the CK2 `theocratic_feudal` cultures and `padhran`, read off the
  holder at the bookmark; core file `overrides/holder_government.csv` is header-only).
- **Explicit CK2 governments unchanged in target, no DLC fallback** (user 2026-12-01): theocracy/baron theocracy/yikaria ->
  `theocracy_government`, republic/merchant republic -> `republic_government`. `government_map.csv` notes rewritten ("republic is a
  vassal flavour" was false on 1.21), 12 evidence line refs re-pointed at the 1.21 files.
- **Republican law.** `succ_patrician_elective` -> `republican_elective_succession_law` on a republic, `feudal_elective_*` elsewhere.
  `city_succession_law` is barony-only in 1.21 (`can_keep` needs `highest_held_title_tier < tier_county`), so the old target was
  invalid on every county-or-higher republic.
- **Id sets pinned.** `tables.VANILLA_GOVERNMENTS` = the 21 ids of 1.21; `ENGINE_GOVERNMENTS` (mercenary, holy order, monastic holy
  order) never go in history. `scripts/check_governments.py` resolves every government/law/holding id: `MISSES: 0`, in `ci/checks.sh`.
- **Consistency proof.** `check_governments.py --mod <dir>`: every theocracy/republic title's capital holding is in its government's
  `primary_holding` + `valid_holdings`; 0 mismatches over 107 + 2 titles (`docs/evidence/governments_check_2026-12-01.txt`).

## Revisited and kept (decision for the coordinator: confirm)
1. **Landed mercenary (136) and holy-order (19) duchies stay `feudal_government`.** 1.21 evidence: all three engine-object governments
   carry `cannot_be_vassal_or_liege`; monastic needs `primary_title.is_holy_order`; 0 uses in vanilla `history/titles`. The real
   route is `common/mercenary_companies` / `common/holy_orders` = lane `holy-orders-121`.
2. **Patrician families (161 root-level baronies) stay commented out.** The 1.21 equivalent is a landless `c_merchant_*` county
   title with `merchant_government` (vanilla: 1519 history lines, `title_type_merchant_family`), which needs one character per family
   and the landless recipe. Not started: it is a title-model change, not a mapping row.
3. **`ecclesiastical_government` not used**; `theocracy_government` is the generic target (vanilla uses it on non-Christian temples).
4. **`e_pirates` etc. stay empire-tier landless** with `landless_adventurer_government`; the government wants a duchy-tier landless
   title (`can_get_government`, `00_government_types.txt:710`). One title affected; fix = re-tier or add `d_laamp_*`-style titles.
5. **Feudal titles on tribal/city capitals** (975 tribal, 374 city, `informational` in the check) are Faerun's data, not this lane:
   CK2 gives them feudal and has no tribal rule without the `tribe` flag. A symmetric "tribal capital -> tribal_government" rule
   would convert ~1000 titles; it is a gameplay call, not made.
6. `republic_type_*`, `republic_tier_*` realm laws are game-side (not settable from history); CK2 merchant-republic -> `republic_type_maritime`
   would need an on_action effect.

## Assumed (not tested)
- A theocracy title whose holder faith has `doctrine_theocracy_lay_clergy` may be reassigned by the engine; faith-side is lane `religion-121-layout`.
- `has_dlc` gating for BGA/Silk & Silver is the game's own; the headless test machine owns every DLC.

## Run it
`uv run scripts/check_governments.py [--mod ../claudespace/mods/faerun_ck2_to_ck3_converted]` · `uv run scripts/survey_governments.py`
(tally per tier/government/capital holding -> `docs/evidence/governments_survey.csv`) · regen of this slice:
`uv run ck2ck3 --config addons/faerun/config.toml --steps titles,history_titles,bookmarks` (log `docs/evidence/governments_121_regen.log`).

## Game proof (build 23 = build 22 + this lane's `history/titles`)
- `flock /tmp/claude-1000/ck3.lock ../claudespace/scripts/ck3_test.sh faerun_ck2_to_ck3_converted --headless --no-vanilla-tests`:
  reached In Game, **108 tests, 0 failed**, 0 `error.log` lines naming the mod (baseline build 22: 108 / 0).
  Report: `../claudespace/docs/evidence/tests_faerun_ck2_to_ck3_converted_2026-12-01_185715.md`.
- Output repo: only `history/titles/fae_{counties,duchies,empires,kingdoms}.txt` changed; not committed there (coordinator commits the build).
