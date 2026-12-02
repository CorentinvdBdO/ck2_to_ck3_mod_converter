# Error classes, combined build int-121-b

Merge of `religion-doctrines-121`, `economy-districts-121`, `character-name-loc` on `ac4ef49`. Source: `error.log` of the `ck3_test.sh --headless --no-vanilla-tests` run inside `scripts/regen_nonmap_and_test.sh --soak 240` (99,050 lines, 23.5 MB; not committed). Tools: `scripts/tc_error_log_classes.py`, `scripts/error_log_script_system.py` (`script_system_int_121_b.csv`).

## Gate results (`verified`)
- In Game reached after ~39 s; 108 tests seen, 0 failed.
- 0 `error.log` lines name `faerun_ck2_to_ck3_converted`.
- 5 faith files carry `theocracy_government_type = ecclesiastical_government`.
- `common/trade/county_potential_trade_goods/fae_county_trade_goods.txt` present; `localization/english/fae_names*` present; stale `fae_titles_l_english.yml` absent.
- `Missing loc for name 'X' for character`: 0. Distinct class still present: 5 x `culture_name_lists.cpp:174 Missing loc for name_list_fae_{mouther,undead_dwarf,undeadgiant,red_panda,wight}` (owner `loc`/`cultures`, name lists with no loc key).
- Soak 240 s: `ck3_soak.sh` rc 0 (alive).

## Classes by source file
| class | lines | mod or vanilla | owner |
|---|---|---|---|
| jomini_script_system.cpp | 61,132 | 31 mod, 61,101 vanilla | `tc_template` / `religions` |
| title_links.cpp | 11,120 | vanilla (364 files, 0 shadowed) | `tc_template` |
| coat_of_arms_utilities.cpp | 6,115 | vanilla `coat_of_arms/template_lists` | `tc_template` |
| scriptedcharacterdata.cpp | 3,544 | vanilla pool effects | `tc_template` |
| history.cpp | 2,398 | unclassified | `history_titles` |
| jomini_effect.cpp | 2,316 | vanilla | `tc_template` |
| courtier_guest_manager.cpp | 1,772 | vanilla | `tc_template` |
| faith_links.cpp | 1,749 | vanilla | `religions` |
| pdx_localize.cpp | 1,623 (1,611 duplicate keys) | mod vs vanilla key clash | `loc` |
| jomini_trigger.cpp | 1,446 | vanilla | `tc_template` |
| culture_template.cpp | 1,398 | vanilla | `cultures` |

## Script-system shapes (61,132)
| shape | lines | owner |
|---|---|---|
| Failed to fetch a valid faith | 28,948 | `tc_template` + `religions` (`coa_templates.txt` 28,714) |
| culture / scope:culture Failed context switch | 19,808 | `tc_template` (`00_clergy.txt`, `00_pool_effects.txt`) |
| Failed to fetch a valid rite | 7,604 | `religions` (`00_coa_triggers.txt`) |
| story / catalyst / situation / struggle / legend | ~1,900 | `tc_template` (DLC content) |

## Reading it
- Faith (15.7k -> 28.9k) and rite (3.9k -> 7.6k) lines rose against character-name-loc's table while total lines stayed ~99k. `assumed`: the log is cut when the harness kills the game, so the mix per second differs; shape comparison, not totals, is the signal. Not attributed to `religion-doctrines-121` (its 5 faiths, 0 mod-named lines).
- No new class appears from `economy` or the doctrines lane: all 31 mod-file script errors are as before the merge (`assumed`: same count as character-name-loc's table, 31).
- Output cleaned before regen: `scripts/clean_step_outputs.py` removed every path owned by the 17 non-map steps (73 paths), so no orphan file survived; the stale `fae_titles_l_english.yml` was also removed.
