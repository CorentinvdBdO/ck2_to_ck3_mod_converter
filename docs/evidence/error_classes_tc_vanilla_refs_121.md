# Vanilla-reference error classes, before and after lane tc-vanilla-refs-121

Before: build 27 / int-121-b `error.log` (309,098 lines). After: this lane's final regen (`regen_tc_vanilla_refs_121.log`, 64,507 lines). Tool: `scripts/error_log_by_source.py` (raw after-counts: `error_classes_tc_vanilla_refs_121.csv`).

| class | before | after | change |
|---|---:|---:|---:|
| faith lookups | 28,948 | 656 | -97.7% |
| culture / scope:culture context switch | 19,840 | 33 | -99.8% |
| rite lookups | 7,604 | 0 | -100.0% |
| scriptedcharacterdata.cpp | 3,544 | 0 | -100.0% |
| duplicate localization keys | 1,623 | 99 | -93.9% |
| coat_of_arms_utilities (dynasty no founder) | 6,115 | 6,191 | +1.2% |
| title_links.cpp | 11,120 | 11,113 | -0.1% |

- Targeted vanilla-reference classes (faith, culture, rite, scriptedcharacterdata): **59,936 -> 689 (-98.9%)**, target was -80%.
- `Missing loc for name_list_fae_*`: 5 -> 0.
- Duplicate localization keys (the table row counts the whole `pdx_localize.cpp` class; the duplicate-key lines alone): 1,611 -> 87 after `[loc] skip_vanilla_collisions = true` and a fix to `scripts/build_ck3_vanilla_loc_keys.py`: its key regex required `KEY:0 "`, but 1.21 vanilla writes many keys as `KEY: "`, so the cache held 163,996 of 333,114 keys and the first attempt only reached 1,018. The 87 left: 63 inside our own files (`fae_bookmarks` vs `fae_miscsetup`), 11+ against `localization/account/` and `social/` (the cache scans `localization/english` only).
- Whole log: 309,098 -> 64,507 lines (-79.1%).
- Residual faith lines (656): `lifestyle_perks/00_intrigue_1_skulduggery_tree_perks.txt` and `pam_scripted_triggers.txt` (kept, small).
- `title_links` unchanged (~11.1k): `10_tgp_japan_triggers.txt` 2,966, `00_major_decisions_scripted_effects.txt` 847, `on_action/game_start.txt` 556; script databases, `keep` by the 2026-09-09 crash rule. Fix needs the landless vanilla-title layer (`titles` step).
- `coat_of_arms_utilities` ~6.2k is not vanilla content: our dynasties have no founder in history (`assumed` cause: no character carries them), so CK3 wants a pre-scripted coat of arms. Owner: `dynasties`.
- After-only lines `holder_equal`/`capital_barony_equal` (2,260 each) come from our own `fae_map_every_ruler_holds_its_capital` test, which now executes (canary fires); in int-121-b the runner did not execute tests (`canary=silent`).
