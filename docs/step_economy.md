# Economy (CK3 1.21): holding districts, province size, county trade goods

Lane `economy-districts-121`, 2026-12-02. Code: `ck2ck3.titles.economy`, `ck2ck3.titles.provinces`, step `economy`.
Verifier: `scripts/check_economy_121.py` (must print `MISSES: 0`, in `ci/checks.sh`).

## What 1.21 accepts (`verified`, install `game/`)
- `history/_provinces.info`: `province_size = N` (default 1), `districts = { district = { type level buildings } }`, `special_district_slot`, `entrepot_district_slot`, `trade_post = { type owner level buildings }`. `special_building*` and `buildings = {}` on a province are the removed 1.19 form.
- `holding = X` needs the matching holding district: `common/holdings/00_holdings.txt` `primary_district` (castle -> `castle_holding_district`, church -> `temple_holding_district`, ...). A mismatched entry is skipped and logged.
- `development` is gone: 0 install files use `development_growth` or `change_development_level`.
- A resource district (`grain_district`...) needs `county = { has_potential_for_trade_good = trade_good_type:X }` (`common/districts/resource_districts.txt`); that is `common/trade/county_potential_trade_goods`. Our `tc_template` shadows vanilla's file empty, so before this lane **no county could build a resource district**.

## What CK2 gives Faerun (`verified`, `Faerun/Faerun`)
- Holding type per barony (castle 1906, tribal 1466, city 1281, temple 698). 0 buildings, 0 `trade_post`/`fort`/`hospital`/`family_palace`, 0 `change_development_level`.
- `history/technology/*.txt` (15 files): per-duchy `economy`/`military`/`culture` levels by year (42 duchies/kingdoms).
- Wonders (`build_wonder`, 31 + 60 upgrades): no 1.21 equivalent without authoring special districts; stay comments naming the 1.21 route.

## Mapping
1. **Holding district.** Each placed barony with a holding gets `districts = { district = { type = <primary_district> } }`, level 1, read from the install (`economy.holding_districts`), on the base block and again on every dated `holding =` change. `none` gets none. No other district: CK2 names none (never invent).
2. **`province_size`.** CK2 economy tech at the bookmark year (latest dated entry <= year; the county's own title, else duchy, kingdom, empire) is rank-matched to vanilla's `province_size` distribution over 7,137 holding provinces (`mappings/province_size_distribution.csv`: 1 = 6528, 2 = 84, 3 = 143, 4 = 233, ...). Ties share one average rank. Written only when > 1 (the default). Military and culture tech have no province-level 1.21 meaning (culture tech is the `cultures` lane's innovations).
3. **County trade goods.** Every county with a province lists goods in `common/trade/county_potential_trade_goods/<prefix>_county_trade_goods.txt`. A good is listed when `sha1(county|good)` falls under vanilla's share of counties of that **capital-barony terrain** that list it (`mappings/trade_good_by_terrain.csv`, 3,549 vanilla counties, mean 2.9 (taiga) to 4.7 (terraced hills) goods each); at least one per county, as in vanilla. Deterministic, byte-stable. `overrides/county_trade_goods.csv` pins a county. Capital barony = the CK2 capital, else the first placed barony.
4. **Trade posts.** CK2 `trade_post` is not a barony (`NON_BARONY_HOLDINGS`); 1.21 has `trade_post = { type = trade_post_location_district owner = <character> }`, which needs a character owner CK2 never gives. Comment only; Faerun has 0.

Dead 1.19 economy text removed: wonder comments naming `special_building_slot`, "CK3 has no republic trade posts", the `<region>_development_growth_factor` rationale (no vanilla region has `generate_modifiers` in 1.21), `title_fields.csv` trade-post row. `modifiers.csv` development rows were already re-mapped by `modifiers-121`.

## Regenerate the tables
`uv run scripts/survey_vanilla_economy_121.py` writes both mappings and `docs/evidence/vanilla_economy_121.md`.

## Limits (`assumed` unless stated)
- Trade goods are conditioned on terrain only; vanilla also follows coast and region (fish on a landlocked county is possible).
- Holding districts are explicit although the engine may add them itself: harmless, and the game test is the proof.
- Vanilla scripts 2-3 more districts per province (villages, military, resources); CK2 has no basis for them, so none are invented. Economy will be thinner than vanilla's start.
- Interpolating between tech dates (CK2 may do so) would move levels by < 0.1 at 1357.

## Placeholder status (user decision 2026-12-02, `docs/DECISIONS.md`)

- The start economy is deliberately **thin** ("For now thin"): no invented districts, no buildings, CK2 supplies none.
- **County trade goods are a placeholder, not a design.** They are a seeded draw from vanilla's own per-terrain shares; the user's words: *"Trade goods will need human intervention for an actual playable mod."* Before a playable release, hand-pin the counties that matter in `addons/faerun/overrides/county_trade_goods.csv` (columns `county,trade_good,note`; a pinned county gets exactly its rows and none of the draw).
- Does the draw follow vanilla's per-terrain distribution? **Yes for the marginals, no for joint structure** (`verified`, `scripts/check_trade_good_distribution.py`, `docs/evidence/trade_good_distribution.md`): over 350 (terrain, good) cells the mean gap between our share of counties listing a good and vanilla's is 1.30 points (max 14.7, wetlands, 38 counties); mean goods per county is within 0.06-0.55 of vanilla's per terrain. Each good is an independent draw conditioned only on the capital barony's terrain, so vanilla's co-occurrence (which goods appear together) and any geography beyond terrain are not reproduced.
