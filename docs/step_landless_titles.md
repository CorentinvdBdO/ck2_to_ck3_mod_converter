# CK2 organisation titles on CK3 1.21 (lane `landless-titles-121`)

Install: CK3 1.21.0.3. `verified` = read from the install or seen in `error.log`/`debug.log` of a headless launch (2026-12-01). Hand-off: `docs/evidence/HANDOFF_landless_titles_121.md`.

User decisions (2026-12-01): holy orders -> real holy orders; mercenaries: "unsure - afaik there is no landed mercenary government in CK3?"; patricians -> merchant lane; the rest yes.

## 1. Mercenaries: is there a landed mercenary government? No (`verified`)

- `mercenary_government` (`common/governments/00_government_types.txt:436`) carries `cannot_be_vassal_or_liege`, `government_is_mercenary`, `mechanic_type = mercenary`; no `landless_playable`, no `can_get_government` gate. It is for the engine's own companies.
- There is no `common/mercenary_companies` folder in the install (the migration doc's name for one was a guess). No static `mc_` title exists in `common/landed_titles` or `history/titles` (0 hits); `title_type_mercenary_company` (prefix `mc`, landless) is only for dynamically created titles.
- Companies are spawned by the engine per culture: `NMercenary.LEVELS = { 0 7 14 }` (`common/defines/00_defines.txt:1310`) = one company per culture with its county count past each threshold. A company's name and coat of arms come from the **culture's name list**: `mercenary_names = { { name = "<loc key>" coat_of_arms = "<opt>" } }` (`common/culture/name_lists/_name_lists.info:34`; 19 vanilla name-list files use it).

**Choice** (the faithful mapping that invents nothing): the CK2 band survives as a *name* in its culture's `mercenary_names` pool. 135 of Faerun's 136 `mercenary = yes` titles have a CK2 `culture` that is a known culture, so 135 entries `mercenary_company_fae_<band>` go into `name_list_fae_<culture>` (step `cultures`, `ids.mercenary_company_key`), with the CK2 title text copied under that key (`addons/faerun/mappings/loc_key_renames_mercenaries.csv` -> `overrides/loc_keys.csv`, `scripts/build_loc_key_renames_mercenaries.py`). The band's CK2 strength/income have no CK3 field.

**Update (user decision, same day: "yes to both")**: the 136 title definitions are gone from the output. A band with a **living holder at 1357** (59) becomes a vanilla-style landless adventurer camp `d_laamp_<band>` (`landless.CAMP`): `type = title_type_landless_adventurer`; history (on the block of the holder it starts with, as `history/titles/01_laamp_titles.txt` does) `government = landless_adventurer_government`, `succession_laws = { landless_adventurer_succession_law }`, `effect = { create_landless_adventurer_title_history_effect = yes set_variable = { name = adventurer_creation_reason value = flag:historical } holder ?= { add_realm_law = camp_purpose_mercenaries } }`; the CK2 band name is the title's loc (renamed row). The other 77 (no holder at the bookmark) are dropped (`Landless.dropped`). Rules read from the 1.21 install: a laamp title is defined in `landed_titles` (`color`, `capital`, `dlc_feature`, `ai_primary_priority`; type from the `laamp` prefix); all 72 vanilla laamp titles are `liege = 0`, so **the 8 CK2 vassal bands** (`d_laamp_flaming_fist` under `k_baldurs_gate`, `purple_dragons` under `k_cormyr`, `servants_of_the_royal_egg`, `vigilant/wondrous/honored_mamluk_society`, `sacred_shrike`, `griffon_legion`) are written `liege = 0` with the CK2 liege kept in a comment; vanilla sets no holder province (the camp sits at the title's capital county, here the placeholder when CK2 gave none). Game: 0 `error.log` lines name a camp; one `camp_purpose_mercenaries:on_pass` domicile context error (`laamp_clear_inappropriate_buildings_effect`) fires for the law add, `assumed` one holder whose domicile does not exist yet.
Not done: spawning a *specific* company at game start (no effect for it exists); the engine picks names from the pool.

## 2. Holy orders (`steps.holy_orders`)

**Update (user decision "yes to both")**: every order title without a bookmark order also gets a `common/holy_orders` type `<prefix>_ho_<x>_vacant` (`type = military`, `title = d_x`, `weight = 10`) whose trigger is `scope:founder ?= { NOT = { has_variable = fae_ho_setup } faith = faith:<CK2 religion> }`, so a dynamic founding in that faith can spawn it; the setup effect tags its founders with `fae_ho_setup`, so these never compete at game start. 9 vacant types for Faerun (20 titles = 11 attempted at the bookmark + 9 vacant).


A CK3 holy order is an engine object (faith, leader, leased barony), not a title with a government. Vanilla seeds historical ones with `create_holy_order` and a `common/holy_orders` type whose `title` is the order's title (`_holy_orders.info`: "ignored if the title is already held"); vanilla leaves such titles unheld at start (`holder = 0`).

- Titles (`landless.py`): `holy_order = yes` -> `type = title_type_holy_order` (20 titles, `landed_titles`); id kept; no landless recipe (the type carries `landless`). `history_titles` writes **no holder, liege, law or government** for them (comments only); `holy_order_government` is derived but is in `tables.ENGINE_GOVERNMENTS`, so never written.
- Step `holy_orders` writes four additive files (`<prefix>_holy_orders.txt` types, `<prefix>_holy_order_effects.txt`, `events/<prefix>_holy_order_events.txt` hidden `scope = none` event, `common/on_action/<prefix>_holy_order_on_actions.txt` = `on_game_start = { events = { … } }` only, same-name on_actions merge additively).
- Leader = the CK2 holder at the bookmark if alive and **not a ruler**; 10 of 20 qualify (9 have no holder at 1357, `d_victorious_blade`'s holder holds a barony).
- Engine rules, each found by launching (`create_holy_order` errors): capital barony must not be a county capital; its holder must be above baron; the holder cannot lease out his only title; the leader must not already be a ruler; the type must exist (`Failed to find holy order type`). So the effect searches the capital county's de jure duchy, then kingdom (`random_in_de_jure_hierarchy`) for a non-capital castle/city barony whose county has a holder, hands it to that holder (`change_title_holder`, as `set_up_historical_military_orders_effect` does) and then creates the order.
- Result (`verified`, `debug_log` lines `fae_holy_order created <title>`): **9 of 11 attempts create an order**, 2 find no barony (`d_sun_soul`, `d_talons_of_justice`: capital county Waterdeep has one barony and no neighbour passes). 0 `error.log` lines name the mod.
- The `trigger` of each type uses `scope:founder ?= { has_variable = … }`: vanilla's own game-start effect evaluates every type with no founder, and `scope:founder =` drew 81 "Failed context switch" errors.
- Not done: monastic orders (CK2 has none), `men_at_arms`, `tenet`, `coat_of_arms`, extra leased holdings, order members. Faith of an order = its leader's.

## 3. Merchant families (`landless.py`)

CK2 `republics.txt` (161 root-level `b_x`, 96 held at the bookmark, each with a CK2 `liege` = its republic, e.g. `d_luskan`) -> `c_merchant_<x>`: a landless county of `title_type_merchant_family` (prefix `merchant`, `common/title_types/00_title_types.txt`), exactly vanilla's shape (`common/landed_titles/01_patrician_and_merchant_families.txt`, 289 in `history/titles/02_merchant_and_patrician_family.txt`: 240 `republic_government` + `liege`, 51 `merchant_government`).

- Capital = the CK2 liege's capital county (all 161 resolve to a live county). Title block: `type`, colour, capital, `ai_primary_priority = -1000` (vanilla's `@never_primary_score`).
- Government: `republic_government` if the liege's derived government is `republic_government` (Faerun: 11 families under its 2 republics), else `merchant_government` and the liege line is dropped (vanilla's stand-alone families have none): **150 merchant, 11 republic**. Succession `noble_family_succession_law` (vanilla's own); CK2 `law =` lines are comments. A landless county may be unheld (`holder = 0`).
- The CK2 history is re-keyed (`b_x` -> `c_merchant_x`) at model level, so characters, holders and `liege` validation need no special case; loc: `b_x` text copied to the new key (`build_loc_key_renames_titles.py`).
- Not done: `house_title = yes` binding to a house (CK2 has no cadet houses; no error seen), trade-post proprietorship, `merchant_company` domicile content.

## 4. Pirates

`e_pirates` (empire, `pirate = yes`, unheld, no references outside loc) -> `d_laamp_pirates` (duchy, `type = title_type_landless_adventurer`): `landless_adventurer_government` wants a duchy-tier landless title (`00_government_types.txt:710`). Rule is generic: a pirate title that is not a duchy is re-keyed `d_laamp_<name>`. Nobody holds it at 1357, so the government never applies in a start.

## Counts (Faerun, bookmark 1357.1.1)

| | |
|---|---|
| live titles | e 64 (was 65), d 903 (979), c 2281 (2120) |
| merchant families | 161 live (150 merchant / 11 republic gov) |
| holy orders | 20 titles, 10 attempted, 9 created in game |
| mercenary names | 135 in `mercenary_names`; 59 camps (`d_laamp_*`), 77 definitions dropped |
| vacant order types | 9 |
| game | In Game ~36 s, 108 tests, 0 failed, 0 `error.log` lines naming the mod |

Scripts: `scripts/survey_landless_titles.py` (`docs/evidence/landless_titles_survey.csv`), `scripts/check_governments.py` (adds the title-type/law/government ids of this lane; `MISSES: 0`).
