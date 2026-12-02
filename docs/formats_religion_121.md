# CK3 1.21.0.3 religion layout (what step `religions` emits)

Install: `/home/cvdbdo/.local/share/Steam/steamapps/common/Crusader Kings III/game` (`G/` below). Target is 1.21 only, no 1.19 dual path (coordinator decision, `docs/ck3_121_migration.md`). Every line is `verified` by reading the file.

## Files and shapes

- Faiths are a database of their own: `G/common/religion/faith_types/*.txt` (`_faith_types.info:1-7`, example `00_faith_types.txt:65-94` `baltic_pagan`).
  - Body keys: `faith_details = { religion color icon reformed_icon … }`, `holy_sites = { }`, `eminent_holy_sites = { }`, `tenets = { }`, `doctrines = { }`, `localization = { }` (`_faith_types.info:2,19,25,31,40`; `00_faith_types.txt:170-215` has a faith `localization`).
  - `religion = <id>` lives **inside `faith_details`**, required (`_faith_types.info:3`).
  - Old form `faiths = { }` inside a religion: 0 uses in `religion_types/*` (`grep -c "faiths = {"`).
- Religion head is `religion_details = { family graphical_faith piety_icon_group … }` (`_religion_types.info:3-14`, `00_paganism.txt:1-5`).
  - The religion body keeps `doctrine = <id>` lines and `pagan_roots = yes` (`00_paganism.txt:7-20`, `_religion_types.info:24`).
  - `eminent_holy_sites_min = 0` is documented (`_religion_types.info:21`); default `FAITH_EMINENT_HOLY_SITES_MIN_DEFAULT = 1` (`common/defines/00_defines.txt:935`). We emit 0: CK2 has no eminent sites.
  - `FAITH_HOLY_SITES_MAX_DEFAULT = 9` (`00_defines.txt:933`); CK2's own cap of 5 per faith is kept (`HOLY_SITE_CAP`).
- Tenets are no longer doctrines. They are 97 ids in `G/common/religion/tenet_types/00_tenet_types.txt`, listed in a faith's `tenets = { }` (`_faith_types.info:31-34`). `doctrine = tenet_*` is the 1.19 form.
  - Used ids exist: `tenet_ritual_celebrations` `:3787`, `tenet_sanctity_of_nature` `:3915`, `tenet_ancestor_worship` `:3401`, `tenet_warmonger` `:4053`, `tenet_pacifism` `:1492`, `tenet_pentarchy` `:1590`, `tenet_mystical_birthright` `:3743`.
  - `tenet_monasticism` is in no 1.21 file.
- Doctrine -> group is now a field of the doctrine: `doctrine_group_type = X` (`doctrine_types/10_doctrines_religions.txt:2`, `40_doctrines_special.txt:712`); group files hold only `category`/`divergence` (`doctrine_group_types/00_doctrine_group_types.txt:1-3`).
  - Pagan hostility is `pagan_hostility_doctrine`, group `hostility_group` (`10_doctrines_religions.txt:15-16`).
- Four groups vanilla `paganism_religion` fills that the old default set did not: `doctrine_usury_accepted`, `doctrine_monasticism_absent`, `doctrine_sacraments_absent` (`00_paganism.txt:37-39`) and `doctrine_oral_storytelling` (`:51`); groups `doctrine_usury`, `monasticism_group`, `sacraments_group`, `preservation` (`20_doctrines.txt:2203-2706`). Mandatory set is now 27 groups.
- Monasticism: `can_retire_to_monastery` -> `doctrine_monasticism_accepted` (`20_doctrines.txt:2365`) instead of the vanished `tenet_monasticism`. Costs no tenet pick.
- Family: single `doctrine_background_icon` is gone; vanilla `rf_pagan` sets four banners `tenet_background_icon`, `tenet_heretical_…`, `tenet_neutral_…`, `tenet_unknown_…` (`religion_family_types/00_religion_family_types.txt:30-38`, `_religion_family_types.info:22-34`). We copy `rf_pagan`'s four values.

## Rites

- A rite is a first-class object (`rite_types`, `_rite_types.info`). A faith with no scripted main rite gets a dynamic one seeded from its `tenets` and `doctrines` (`_faith_types.info:29,39`, `_rite_types.info:36`). We write no `main_rite` and no rite types: nothing is invented.
- Character history `faith =` / `rite =`; `religion = <faith>` is a documented compatibility alias (`G/history/_characters.info:33-39`). Province history: `rite` wins over `faith`, and an unavailable rite falls back to the faith's mainline rite (`G/history/_provinces.info:5-8`).
- Vanilla 1.21 itself still writes `religion =` 1909x top-level in characters and 176x in provinces, and bookmark characters write `religion = shafii` (`common/bookmarks/bookmarks/00_bookmarks.txt:20`). So `titles`/`characters`/`bookmarks` keep `religion = <faith id>` unchanged (`verified`: vanilla counts by `grep -rhoE`). No `rite =` is written: it is optional.

## Faith history

- `G/history/faiths/*.txt`: `<faith> = { <date> = { created = yes … } }` (`_faith_history.info:9-12`, example `00_pagan.txt:1-6`). A faith used in character or province history is created anyway (`_faith_history.info:9-12`).
- Step `religions` writes `history/faiths/fae_faiths.txt`: `created = yes` at `1.1.1` for each of the 94 faiths (so unfollowed ones exist too). `known`/`permitted` tenet lists are not written: a main rite's core tenets are automatically permitted (`_faith_history.info:24`) and CK2 has no tenet knowledge to port.

## on_action

- `on_character_faith_change` is gone. `on_rite_change` (`G/common/on_action/religion_on_actions.txt:1034-1038`, root = character, `scope:old_faith`, `scope:old_rite`) fires when a character changes faith or rite. `on_faith_conversion` (`:892`) fires only from the convert window, so CK2 `on_character_convert_religion` maps to `on_rite_change` (`mappings/on_actions_ck2_ck3.csv:33`).
- CK3 merges same-name on_action blocks additively (`CLAUDE.md`), so our `events = { }` hookup keeps vanilla's `effect`.

## replace_path

- Our faith/religion ids do not collide with vanilla (`check_id_collisions`: 0 faith collisions), so `common/religion/*` stays **not replaced**; vanilla faiths remain as unused database rows.
- Open for the `ck3-121-loadfix` lane (owns `mappings/tc_template.csv`): vanilla `history/faiths/*` name vanilla titles (1 file with refs), `common/religion/faith_types` 68 refs and `rite_types` 19 refs to vanilla titles. Whether those are shadowed is that lane's table; this step writes no file at a vanilla path in those folders, so a shadow never clobbers our output.
- ck3-tiger 1.19.0 cannot validate any of this; the proof is `scripts/survey_ck3_121.py` plus the in-game `-test` launch.
