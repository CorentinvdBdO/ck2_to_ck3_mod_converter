| class (error.log lines) | build 26 | this lane |
|---|---|---|
| jomini_script_system.cpp | 43151 | 61244 |
| pdx_localize.cpp | 16753 | 1623 |
| title_links.cpp | 11120 | 11120 |
| characterhistory.cpp | 8178 | 353 |
| scriptedcharacterdata.cpp | 3462 | 3470 |
| history.cpp | 2398 | 2398 |
| jomini_effect.cpp | 2316 | 2316 |
| faith_links.cpp | 1749 | 1749 |
| courtier_guest_manager.cpp | 1731 | 1735 |
| jomini_trigger.cpp | 1446 | 1446 |
| culture_template.cpp | 1398 | 1398 |
| coat_of_arms_utilities.cpp | 1275 | 6115 |
| Missing loc for name 'X' for character | 7830 | 0 |
| Duplicate localization key | 16741 | 1611 |
| total lines | 99061 | 100001 |

Before: `/tmp` copy of build 26's `error.log` (22.4 MB, 25 s of game time). After: this lane's regen + `ck3_test.sh --headless --no-vanilla-tests`, In Game after ~39 s, 108 tests 0 failed (`character_name_loc_regen.log`).

## Reading the table
- `Missing loc for name`: 7,830 -> 0 (`verified`). 7,783 fixed by tokenising every `name =` value; 47 blank names fixed by `fae_blank_name`.
- `pdx_localize` 16,753 -> 1,623 (`verified`): 11,473 of the old duplicates were a **stale output file** `localization/english/fae_titles_l_english.yml` (written 16:51, no step produces it any more; `regen_nonmap_and_test.sh` deletes it), 4,247 were name tokens vanilla already localises (skipped now).
- `jomini_script_system`, `coat_of_arms_utilities` and `scriptedcharacterdata` rose because the second run logged about twice as many lines per second of game time (49k vs 25k in the last second; `assumed`: the log is cut when the harness kills the game, so run length differs). Compare **shapes**, not totals: `scripts/error_log_script_system.py` (`script_system_b26.csv`).
- 31 of 61k script-system errors are in mod files; every other one is a vanilla script naming a vanilla faith, rite, culture or story the total conversion removed.

## Remaining classes by owner (build 26 shapes, `scripts/error_log_script_system.py`)
| class | count | owner | note |
|---|---|---|---|
| `Failed to fetch a valid faith` | 15,718 | `tc_template` + `religions` | 15,256 from `coa_templates.txt`, 268 `pam_scripted_triggers.txt`. tc_template chose `keep` for `coat_of_arms/template_lists` |
| `culture trigger` / `scope:culture` failed context switch | 18,750 | `tc_template` (pool selectors `00_clergy.txt`, `00_pool_effects.txt`) | a pool character with no culture; characters/cultures data, not safe to blank |
| `Failed to fetch a valid rite` | 3,916 | `religions` | `00_coa_triggers.txt` |
| `Invalid story type`, `Catalyst`, `struggle`, `tutorial`, `legend` | ~3,500 | `tc_template` | DLC-gated vanilla content |
| `title_links` | 11,120 | `tc_template` | unchanged, 364 vanilla files |
| `Duplicate localization key` residue 1,611 | `loc` | 594 name tokens that differ from vanilla text (`Bjorn`), 201 barony names vs vanilla `titles_l`, 109 `elective_succession` vs `fae_holyfury`, 106 `load_tips`, ~330 nicknames: CK2 text vs vanilla for one id; `[loc] skip_vanilla_collisions` would drop ours, left off |
