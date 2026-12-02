# HANDOFF: character-name-loc (lane `character-name-loc`)

## Cause (`verified`)
- Step `characters` copied CK2 `name = <literal>` verbatim. A CK3 character `name` is a **localisation key**. Only names that also sit in a culture name list had a key (`fae_names_l_*.yml`, `cultures` tokens). 7,055 distinct literals did not; 26 also held non-ASCII bytes, others spaces or apostrophes.
- Not a fold bug and not a missing-file bug: `ck2ck3.nametokens` was right, the character port never called it.

## Fix
- `ck2ck3.port.characters`: `name` goes through `nametokens.tokenise`, seeded with the `cultures` token table (`ctx.data["cultures"]["name_loc"]`), so a literal keeps one token everywhere and a fold collision gets a trailing `_`. Blank names (54) map to `<prefix>_blank_name`, text one space.
- `steps/characters.py` hands `ctx.data["characters"]["name_loc"]` over; `steps/loc.py` merges it into `<prefix>_names_l_<lang>.yml` and drops any token vanilla already localises (4,251; the 26 with different text show vanilla's spelling).
- `characters` must run after `cultures` (it does in `DEFAULT_ORDER`); without it a warning is logged.
- Tests: `tests/test_port_characters.py` (3 new/changed), `tests/test_loc_step.py` (1 new).

## Result
- `Missing loc for name`: 7,830 -> 0. In Game ~39 s, 108 tests 0 failed. Table: `character_name_loc_error_classes.md`. Log: `character_name_loc_regen.log`.
- Hidden cause of 11.5k `pdx_localize` lines: stale output file `fae_titles_l_english.yml` (not produced by any step). `scripts/regen_nonmap_and_test.sh` removes it; a full rebuild with `clean` does too. **The coordinator's rebuild must not carry it over.**

## Scripts
- `scripts/regen_nonmap_and_test.sh [error.log copy]` non-map regen + game test in one flock; copies error.log inside the lock.
- `scripts/error_log_script_system.py` classifies "Script system error!" blocks by shape and by mod/vanilla file.

## Left, with owners
- See the owner table in `character_name_loc_error_classes.md`. All 61k script-system errors but 31 are vanilla scripts naming removed vanilla faiths/cultures/rites/stories: `tc_template` and `religions` own them. Not fixed: shadowing `coat_of_arms/template_lists` or pool selectors was judged unsafe in `docs/tc_template.md` (kept).
- Decision for the coordinator: set `[loc] skip_vanilla_collisions = true` to clear the last ~1,000 duplicate-key lines (drops our text for nicknames/UI ids vanilla defines).
