# CK3 1.19 -> 1.21.0.3 "Florin": what changes for the converter

Survey only, no converter behaviour changed (lane `ck3-121-survey`, 2026-12-01).
Method and limits: there is **no 1.19 copy on disk**. "What we assumed" is rebuilt from
the repo and from the last generated mod (build 20, made for 1.19). Each assumption is
then tested against the installed 1.21 `game/` (`verified`). Anything from the web is
`assumed`. Version: `launcher/launcher-settings.json` = `1.21.0.3 (Florin)`.

Evidence files (all regenerable):
- `docs/evidence/ck3_121_misses.md` — every id/path/key the repo or mod uses that 1.21 does not have (`scripts/survey_ck3_121.py`).
- `docs/evidence/tiger_121_baseline_summary.txt` — ck3-tiger 1.19.0 binary over build 20 against the 1.21 install.
- `docs/evidence/tc_template_folders_121.csv` — vanilla-map references per 1.21 folder (vs `tc_template_folders.csv`, 1.19-era).
- `docs/evidence/vanilla_map_rasters_121.csv` — `gfx/map` inventory; `scripts/diff_vanilla_rasters.py` diffs it against the 1.19 one.

## TL;DR

- `verified`: the 1.21 install loads none of our religion output as written. Faiths moved out of `religion_types` into `common/religion/faith_types`; religions use `religion_details = { family … }`; tenets are no longer `doctrine = tenet_*` but a faith `tenets = { }` list (97 ids in `tenet_types`).
- `verified`: `development` is gone from the game (0 files use `development_growth`, `change_development_level`; `modifier_definition_formats` has no development key). Six rows of `mappings/modifiers.csv` now point at nothing (`verify_ck3_keys`: MISSES 6).
- `verified`: economy is districts + trade goods. Province history is `province_size` + `districts = { district = { type level buildings } }`; `common/buildings` is split into 8 sub-folders (3,593 ids). Baronies with no districts will have no economy.
- `verified`: all six government ids our map uses still exist (21 governments now). New: `ecclesiastical_government`, `merchant_government`, `monastic_holy_order_government`, `wanua_government`, and `republic_government` is now a landless-capable treasury government with republic laws.
- `verified`: nothing in `common/governments` is DLC-gated for theocracy, republic, merchant, adventurer. Republic law changes are gated by `gdp_can_propose_law_changes_trigger` (Silk & Silver). `assumed`: By God Alone (`pam_*`) gates the Christian ecclesiastical content, not the base rite system.
- `verified`: on_action `on_character_faith_change` (our map target) no longer exists; the character-level hook is `on_rite_change` (`common/on_action/religion_on_actions.txt:1038`, root = character, `scope:old_faith`).
- `verified`: the generated mod's culture pillars, traditions, laws, holdings, governments, terrain, history key vocabulary, event themes (201 installed, MISSES 0) and culture traditions (MISSES 0) all still resolve. The load-blockers are religion, modifiers, and on_actions, not the rest.
- `verified`: the tc_template step needs 44 more shadow files (new GDP/PAM decisions, situations, story cycles) and 5 new folders naming vanilla titles; it reads the install at run time, so a regen picks up the files, but the folder table needs rows.
- `verified`: ck3-tiger is 1.19.0 (latest release `v1.19.0`, 2026-06-06); no 1.20/1.21 support released. Its output on religion is wrong for 1.21 until it is: do not trust it there.
- `assumed`: `traits-nearest` already covers trait removal (`scholar` is gone); the remaining 1.21 deltas are in this document's lane list.

- `verified`: `ci/checks.sh` is red on this branch for a reason that predates it: 3 tests in `tests/test_step_religions.py` read the live install (doctrine groups/ids) and fail against 1.21 (`pagan_hostility_doctrine` group lookup returns None). They are the first thing lane `religion-121-layout` fixes; 1410 others pass.

## Per-area tables

Effort S/M/L. Scope: **core** = generic CK2 -> CK3 converter, **Faerun** = add-on.

### Religion

| change | evidence | impact on us | effort | scope |
|---|---|---|---|---|
| faiths live in `common/religion/faith_types/*.txt` as `faith = { faith_details = { religion color icon reformed_icon graphical_faith } holy_sites eminent_holy_sites tenets doctrines … }` | `faith_types/_faith_types.info:1-60`, `00_faith_types.txt:1-30`; `grep -c "faiths = {" religion_types/*` = 0 of all | `steps/religions.py` writes `faiths = { }` inside the religion (`fae_*.txt`, 15 files, 94 faiths): breaks | L | core |
| religion head is `religion_details = { family graphical_faith piety_icon_group … }` | `religion_types/_religion_types.info:3-14`; `ck3_121_misses.md` §3 (`family`, `graphical_faith`, `faiths` unseen) | our `family =`/`graphical_faith =` direct keys unseen in vanilla | S | core |
| tenets are a database (`tenet_types`), listed in `tenets = { }`; `doctrine = tenet_x` is the old form | `tenet_types/00_tenet_types.txt`; tiger baseline: 8 tenet ids "not defined in doctrine_types" x ~300 | `religions.py` CK2 flag -> `doctrine = tenet_*`; `tenet_monasticism` is in no 1.21 file (`ck3_121_misses.md` §2) | M | core (flag table), Faerun (tenet picks) |
| Rite is a first-class object (`rite_types`, `main_rite`); a faith without a scripted rite gets a dynamic main rite from its `tenets`/`doctrines` | `_faith_types.info:35-45`, `rite_types/_rite_types.info:1-70` | none needed: we can omit `main_rite` (`assumed`, test by launch). Opportunity: a CK2 heresy -> a rite of the parent faith | M | core |
| faith history file `history/faiths/*.txt` (`created`, `main_rite`, `religious_head`, `known`/`permitted`/`prohibited`, `popularity`) | `history/faiths/_faith_history.info:1-45` | vanilla faith histories name vanilla titles (1 file with refs); new `replace_path`/shadow decision | S | core |
| characters: `faith =` (or legacy `religion =`) + `rite =`; provinces: `culture`, `faith`, `rite` | `history/characters/_characters.info:33-39`, `history/provinces/_provinces.info:5-11`; vanilla: 62,005 `rite =` vs 1,907 `religion =` | we write `religion =` for 21,833 character/province entries; `religion =` is documented as a compatibility alias for characters (`verified`), for provinces `assumed` | S | core |
| `on_character_faith_change` replaced by `on_rite_change`; also `on_faith_conversion`, `on_county_faith_change`, `on_rite_*` | `religion_on_actions.txt:892,1038`; `mappings/on_actions_ck2_ck3.csv:33` | one table row wrong | S | core |
| holy sites: `holy_sites` + `eminent_holy_sites` lists, `holy_sites_max/min` | `_faith_types.info:20-30`, `_religion_types.info:18-24` | all CK2 sites become plain `holy_sites` (valid); eminent unused | S | core |
| `reformed_icon` only for unreformed faiths | tiger baseline: 9 x `error(validation)` | already present in build 20, not new (`assumed`) | S | core |

### Governments, titles, history keys

| change | evidence | impact on us | effort | scope |
|---|---|---|---|---|
| `theocracy_government` rewritten (`can_get_government = theocratic_lay_clergy_trigger`, `mechanic_type = theocracy`, `valid_holdings` castle/tribal/…), new `ecclesiastical_government` (treasury, `landless_playable = yes`, Christian-centred) | `02_theocratic_government_types.txt:6,78` | `government_map.csv` rows `theocracy_government`, `baron_theocracy_government`, `yikaria_government` cite `00_government_types.txt:80`: line refs stale. Opportunity: temple holders get real theocracy; bishopric `church_holding` realm works | M | core (mapping), Faerun (which titles) |
| `republic_government`: `landless_playable`, `treasury`, `domicile_type = merchant_company`, `royal_court = none`, `vassal_contract_group = republic_vassal`, laws `republic_type_{communal,civic,popular,maritime,noble,roman}`, tier/assembly/trade laws | `00_government_types.txt:72-156`, `laws/04_republic_laws.txt:15-5374`, `law_groups/04_republic_law_groups.txt` | our `republic_government`/`merchant_republic_government` rows are `approx` with "vassal flavour, not a player government": **no longer true**. Opportunity: CK2 `merchant_republic` -> `republic_type_maritime`, `republic` -> `communal`/`civic`, patrician titles via `republic_` prefix | M | core + Faerun |
| `merchant_government` (landless, `merchant_company` domicile) and merchant/patrician family titles (`title_type_merchant_family`, prefix `merchant`; `c_merchant_*` in `01_patrician_and_merchant_families.txt`) | `00_government_types.txt:1554`, `common/title_types/00_title_types.txt` | opportunity for CK2 `TRADE_POST`/`FAMILY_PALACE` owners; not in `government_map.csv` | M | core |
| `landless_adventurer_government` playable for any `is_landless_type_title`, prefix `laamp` | `00_government_types.txt:692`; user says it is vanilla (no DLC) | `e_pirates`-style titles map here, instead of feudal; check `landless_adventurer_succession_law` still exists (it is in `ck3_121_misses.md` §2: found) | M | core |
| mercenary/holy order: `mercenary_government` (title prefix `mc`), `holy_order_government`, `monastic_holy_order_government`; `common/holy_orders` now holds the orders (463 vanilla title refs) | `00_government_types.txt:436,478,519`; `title_types/00_title_types.txt`; `common/holy_orders/*` | DECISIONS 2026-09-09 "landed orders normalised to feudal" can be revisited: engine-created holy orders via `common/holy_orders` + `ho_` titles. `common/holy_orders` is a new TC-shadow target | L | core |
| administrative government unchanged in role, `main_administrative_tier`, estate domicile | `00_government_types.txt:573` | `roman_imperial_government` row stays valid | S | core |
| titles: `type = title_type_*`, key prefixes pick the type; `title_conversion.lookup` renames | `landed_titles/_landed_titles.info:30-45`, `title_conversion.lookup` | none: 0 unseen landed_titles keys (`ck3_121_misses.md` §3) | - | - |
| history/titles, history/characters, history/provinces key vocabulary | `ck3_121_misses.md` §3: 0 unseen, except `sexuality` x2 (characters) | none for titles/provinces keys; `sexuality` belongs to traits lane | S | core |
| `history/provinces`: `districts`, `province_size`, `special_district_slot`, `trade_post` | `_provinces.info:49-110`; vanilla 19,856 `districts = {` | see Economy | L | core |

### Economy (new, free in 1.21)

| change | evidence | impact on us | effort | scope |
|---|---|---|---|---|
| `development` removed; `common/districts` (11 files), `common/trade/*` (trade goods, tolls), `common/tax_slots`, `common/roads` | no file uses `development_growth`; folder listing; `_districts.info` | six `modifiers.csv` rows dead (`culture_techpoints`, `economy_techpoints`, `military_techpoints`, `tech_growth_modifier` -> `development_growth`; `global/local_revolt_risk` -> `county_opinion_add`). `county_opinion_add` is `warning(missing-item)` in tiger; `popular_opinion_add` exists (`assumed` successor) | M | core |
| `common/buildings` split: `holding_buildings`, `regular_district_buildings`, `resource_district_buildings`, `special_buildings`, `great_district_buildings`, `entrepot…`, `trade_post…`, `holding_district…` | `ls common/buildings`; `scripts/survey_ck3_121.py` §2 resolves 3,593 ids across them | `map/graphical.py` cites `common/buildings/00_castle_buildings.txt` (gone); building-group references need re-checking | M | core |
| `common/trade/county_potential_trade_goods` names 13,953 vanilla county ids | `tc_template_folders_121.csv` | new TC shadow; **opportunity**: generate one potential trade good per converted county from CK2 `trade_goods`/terrain | L | core + Faerun |
| `province_size` and per-holding districts needed for income | `_provinces.info:49-110` | without them `assumed` zero/default economy; map CK2 holding/building sets to district sets | L | core |

### Traits, cultures, characters

| change | evidence | impact on us | effort | scope |
|---|---|---|---|---|
| `scholar` removed (use `erudite`); 716 traits now (was 311 in `00_traits.txt` alone) | tiger baseline 77 x "trait scholar not defined"; `ck3_121_misses.md` §2 trait: 1 missing | done in lane `traits-nearest` | - | done |
| traditions/pillars/name lists | `verify_culture_traditions` MISSES 0, DLC-ONLY 0; `ck3_121_misses.md` pillar 0 missing, key drift 0 | none | - | - |
| `check_id_collisions`: `gur`, `mari` still collide (already handled); 0 faith collisions | script output | none | - | - |
| opinion-modifier key `county_opinion_add` and `army_*_mult` keys in trait modifiers unseen in 1.21 | `ck3_121_misses.md` §3 `common/traits` (9 keys) | needs `verify_ck3_keys` follow-up on trait modifier values | S | core |

### Events, on_actions, vocabulary

| change | evidence | impact on us | effort | scope |
|---|---|---|---|---|
| native effect/trigger/target vocabulary | `ck3_121_misses.md` §5: 0 of 111 trigger, 149 effect, 30 target ids unused in vanilla; 1 on_action | no native key we emit disappeared **as far as vanilla's own use shows** (`verified` as evidence, not proof: engine keys are not declared in files) | S | core |
| 201 event themes (was 191) | `build_event_themes_csv --check` MISSES 0 | none | - | - |
| `on_character_faith_change` | above | fix table row | S | core |
| `common/scripted_effects` etc. `keep` files | `tc_check_shadow_callers`: 758 live callers, 19 real (11 Mongol character templates called from `00_mongol_invasion_effects.txt`, `house_kudo_kawazu`, season names); the rest are replace_path'd callers or CoA key collisions | needs an update of the checker (honour `replace_path`) before it can gate again; Mongol templates `assumed` pre-existing | S | core |

### tc_template and folders

| change | evidence | impact on us | effort | scope |
|---|---|---|---|---|
| 44 vanilla files in shadowed folders not in build 20 (GDP decisions 14, PAM decisions 10, others) | `ck3_121_misses.md` §4 | regen creates them (step reads install at run time, `assumed` from `ck2ck3.tcshadow`) | S | core |
| new folders naming vanilla map objects, uncovered by `tc_template.csv` | `uncovered` scan: `common/trade/county_potential_trade_goods` 13,953, `common/holy_orders` 463, `history/titles/ce3` 202, `common/religion/faith_types` 68, `history/characters/han` 37, `common/religion/rite_types` 19, `common/religion/rite_icons` 12, `common/buildings/resource_district_buildings` 35 | add rows; `history/faiths` 1 ref | M | core |
| `tc_scan_vanilla_refs.py` reads the removed `common/religion/religions` | script "51 faiths/religions" line | faith id set is wrong (should read `faith_types`) | S | core |
| 0 `tc_template.csv` paths gone | `ck3_121_misses.md` §4 | none | - | - |

### Map and gfx

| change | evidence | impact on us | effort | scope |
|---|---|---|---|---|
| canvas still 9216x4608, WORLD_EXTENTS 9215/4607, heightmap 2x (18432x9216, `tile_size=65`) | `defines/00_defines.txt:74-76`, `heightmap.heightmap`, `provinces.png` | none | - | - |
| `WATERLEVEL` 3 and `WORLD_EXTENTS_Y` 50 in vanilla; our mod overrides both with 3.8/51 | `00_defines.txt:75,77`; mod `common/defines` | consistent while we override; vanilla water FX tuned to 3/50 (`assumed`) | S | core |
| vanilla `colormap.dds`, `flatmap.dds`, `flatmap_tgp.dds` now 6912x3456 (0.75x) not canvas-sized; 28 rasters added, 623 total (was 595) | `docs/evidence/vanilla_map_rasters_121.csv`, `scripts/diff_vanilla_rasters.py` | invariant "flatmap exactly canvas-sized" softened: vanilla itself ships a smaller one. Our canvas-sized flatmap is still valid | S | core |
| `PANNING_WIDTH/HEIGHT` 9090/4696, `START_LOOK_AT` unchanged | `defines/graphic/00_graphics.txt:179,201` | none | - | - |
| `modsCompatibilityVersion` | `supported_version = "1.19.*"` in our descriptor | set to `1.21.*` | S | core |

## Proposed lane split (priority order)

Dependency note: ck3-tiger cannot validate 1.21 religion, so each lane's proof is a regenerated mod plus `scripts/survey_ck3_121.py` going to zero on its section, and finally the headless `-test` launch.

1. `ck3-121-retarget` (S, first): descriptor `supported_version`, `scripts/survey_ck3_121.py` in `ci/checks.sh` (non-blocking), tiger report kept as summary, fix `tc_scan_vanilla_refs` faith source and `tc_check_shadow_callers` replace_path handling. Done = survey section 1/4 clean.
2. `religion-121-layout` (L, **load blocker**): emit `faith_types` files, `religion_details`, `tenets = { }` lists, drop `doctrine = tenet_*`, `history/faiths` for the faiths we create, `rite`/`faith` in character and province history, `on_rite_change` row. Done = survey §2 doctrine/tenet 0, §3 religion 0, game reaches `In Game`.
3. `modifiers-121` (M, **load blocker**): re-map the six dead modifier rows (drop or map to `popular_opinion_add` / county modifiers), re-run `verify_ck3_keys` (MISSES 0), check the 9 trait-modifier keys.
4. `tc-template-121` (M, **load blocker**): add rows for the five new folders, regen, shadow callers = 0, replace_path audit for `history/faiths`, `common/holy_orders`, `common/trade/county_potential_trade_goods`.
5. `economy-districts` (**done in lane `economy-districts-121`**, `docs/step_economy.md`, hand-off `docs/evidence/HANDOFF_economy_districts_121.md`; holding districts, `province_size` from CK2 economy tech, county trade goods; wonders/trade posts stay comments) (original scope, L, gameplay): `province_size`, `districts`, building mapping from CK2 holdings/buildings, buildings folder split, trade-good potentials per county. Philosophy: map to vanilla district types, no 1:1 port.
6. `governments-121` (**done, lane `lane/governments-121`**, `docs/evidence/HANDOFF_governments_121.md`; temple-capital titles -> `theocracy_government` (5 -> 107, then 101 + 6 ecclesiastical), republic rows ungated, republican law fixed, ids pinned by `scripts/check_governments.py`; merchant families, `republic_` titles, `mc_`/`ho_` titles deferred): map CK2 theocracy to `theocracy_government`/`ecclesiastical_government`, republics and merchant republics to `republic_government` + `republic_type_*` law and `republic_` titles, `TRADE_POST`/`FAMILY_PALACE` owners to merchant families, adventurer/`e_` org titles to `landless_adventurer_government`, mercenaries to `mc_` titles. Revisit DECISIONS "landed mercenary/holy-order governments normalised to feudal". Update `government_map.csv` evidence line numbers.
7. `holy-orders-121` (**done in lane `landless-titles-121`**, `docs/step_landless_titles.md`; 9 orders created, mercenary names, merchant families, `d_laamp_pirates`): CK2 `order_government` and holy-order titles to `common/holy_orders` + `ho_` titles (needs the religions lane's faith ids).
8. `tiger-121` (S, when released): install a ck3-tiger that names 1.21 (report, not installed here), re-baseline.

## Open questions for the coordinator

1. Does the Faerun mod target players without By God Alone / Silk & Silver? It decides whether theocracy/republic content may be emitted ungated or needs `has_pam_dlc_trigger`/`has_gdp_dlc_trigger` fallbacks (`docs/design_dlc_gating.md` in the submod).
2. Is 1.19 compatibility dropped (user said "latest")? If yes, no dual-target code, just a hard switch.
3. Should `development`-based CK2 tech/revolt modifiers be dropped or mapped to the nearest 1.21 modifier?
