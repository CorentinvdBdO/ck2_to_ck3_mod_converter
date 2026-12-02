# Hand-off: tc-vanilla-refs-121

- Targeted vanilla-reference classes 59,936 -> 655 lines (-98.9%, `verified`); whole log 309,098 -> 65,843. Table: `error_classes_tc_vanilla_refs_121.md`.
- Code: `ck2ck3.tcshadow.prune_text` / `rewrite_local_flavor`, modes `prune` and `rewrite` in `steps/tc_template.py`, rows in `mappings/tc_template.csv`. Loc fallback in `steps/loc.py`.
- Name-list loc: 5 `Missing loc for name_list_fae_*` -> 0; the display text is the CK2 id spelled out ("Undead Dwarf"), a CK2 row always wins.
- `tc_check_shadow_callers.py` reports 0; `ci/checks.sh` green.
- Open 1: `fae_map_every_ruler_holds_its_capital` fails in game (2 failed = canary + this). Earlier "0 failed" runs had `canary=silent`, so the runner never executed tests (`verified` from `int_121_b_regen.log`). Owner: `tests`/`titles`.
- Open 2: `title_links` 11,113 unchanged; needs the landless vanilla-title layer from `titles`.
- Open 3: 6,191 `coat_of_arms_utilities` "no founder" dynasties; owner `dynasties`.
- Open 4: 656 residual faith lines (`lifestyle_perks`, `pam_scripted_triggers`); candidates for a later prune if wanted.
- Rank any new log with `uv run scripts/error_log_by_source.py <error.log>`.
- Coordinator additions (user decisions 2026-12-02, `docs/DECISIONS.md`): thin economy; trade goods are a placeholder to hand-pin in `overrides/county_trade_goods.csv`; `[loc] skip_vanilla_collisions = true` for Faerun (core default stays false).
- Duplicate loc keys 1,611 -> 87. Found on the way: `scripts/build_ck3_vanilla_loc_keys.py` missed every 1.21 key written `KEY: "x"` (no `:0`), so the cache was half-empty (163,996 vs 333,114 keys). Fixed + test. Cache scans `localization/english` only, so `account/` and `social/` clashes remain (~14).
- Trade-good draw follows vanilla's per-terrain marginals (1.30 pt mean share gap, `scripts/check_trade_good_distribution.py`), not joint structure.
