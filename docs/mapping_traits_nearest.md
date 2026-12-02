# CK2 vanilla traits -> nearest CK3 vanilla trait

Decision 2026-12-01 (`docs/DECISIONS.md`): a CK2 vanilla trait with no exact CK3
equivalent maps to its **nearest vanilla CK3 trait**; it is never ported as a new
trait. The core converter maps CK2-vanilla -> CK3-vanilla; a mod-specific trait stays the
add-on's call (`addons/<mod>/mappings/mod_trait_treatment.csv`).

Target CK3: the installed **1.21.0.3**. `verified`: every `ck3_trait` below is a top-level
block of `game/common/traits/00_traits.txt` (311 ids), by `scripts/check_trait_targets.py`.

## Rule

`mappings/vanilla_traits.csv` `status` (113 rows: the 112 of CK2 `00_traits.txt` plus `eunuch` from `02_traits.txt`):

| status | rows | action |
|---|---|---|
| `exact` | 84 | same concept: dedupe to the CK3 id |
| `nearest` | 28 | no exact CK3 trait: dedupe to the chosen nearest one, one-line rationale per row |
| `sexuality` | 1 | `homosexual`: not a trait in CK3, the character gets `sexuality = homosexual` |
| `drop` | 0 | still supported by the code (`# CK2 trait x: no CK3 counterpart`), no row uses it |

`nearest` = 16 former `approx` (renamed concepts such as `cruel -> sadistic`) + 5 former
`nearest` + **7 former `drop`** (`cavalry_leader`, `heavy_infantry_leader`, `light_foot_leader`,
`experimenter`, `crusader`, `envious`, `stressed`). No CK3 trait *equals* those seven, but a
character keeping a close one beats losing it. Every one of the seven has a stated rationale
below, so none is dropped.

History: CLAUDE.md said `approx`/`none` were ported as new traits (policy of 2026-09-08's
first entry). The code had stopped doing that on 2026-09-08 (second entry); only the invariant
paragraph was stale. What 2026-12-01 changed in behaviour is the seven former `drop` rows.

Forced by CK3 1.21, not by the decision: `eunuch -> eunuch_1` (new `exact` row; 1.21's own `trait_conversion.lookup:21`; no ported eunuch remains), `scholar -> erudite` (`exact`; 1.21 removed `scholar`,
`game/common/traits/trait_conversion.lookup:22` says `scholar = erudite`), and
`mappings/trait_fields.csv`'s `faith_modifier` row is `none` (absent from every 1.21 trait).

## Applied everywhere

One rename map (`ck2ck3.traits.Plan.rename_map`, in `ctx.data["traits"]["renames"]` and
`addons/*/mappings/trait_id_map.csv`, `trait_ck2_to_ck3.csv`) feeds:

* **characters**: `trait = x` in `history/characters` becomes the CK3 id (`port.tables`, `port.characters`);
* **events / decisions / on_actions**: `trait = X`, `has_trait`, `add_trait`, `remove_trait` and the
  bare `<trait> = yes/no` shorthand (`steps.decisions.convert_block`);
* **localisation**: vanilla text wins. A deduped trait's CK2 strings are emitted nowhere (`loc` key-map
  mode `drop`, table `loc_key_renames_traits_vanilla.csv`, 302 keys); only mod-defined traits get a
  `trait_<id>` rename (`loc_key_renames_traits.csv`, 796 keys). Never emit a localisation for a trait
  key vanilla defines. This removed the `duplicate-item` warnings two CK2 traits on one CK3 id caused.

Conflicts (`ck2ck3.traits.conflicts`, `docs/step_traits.md` rule 3, read from CK3's own
`opposites`/`group`/`level`): two CK2 traits landing on one CK3 trait, on opposites, or on two
levels of one group keep the CK2-first-listed one and comment the other
(`# CK2: trait = envious -> greedy (conflicts with already-held greedy; ...)`). Education and
other leveled CK2 traits are tier-for-tier `exact` rows and never meet a `nearest` one.

A related fix: `decisions.convert_block` now treats `modifier = { ... }` as trigger-shaped even
inside an effect block (a `random_list` weight). Without it the three events that became live
through the new rows emitted `add_trait` in a trigger (7 x `error(wrong-use)`).

## The full table (`scripts/render_traits_nearest_table.py`)

| CK2 trait | nearest CK3 trait | rationale |
|---|---|---|
| `aggressive_leader` | `aggressive_attacker` | CK2 commander trait -> CK3 commander trait, both favour attacking |
| `cavalry_leader` | `open_terrain_expert` | CK2 +20% cavalry command; CK3 has no per-unit commander traits, open_terrain_expert is the nearest (cavalry fights best on open ground) |
| `charitable` | `generous` | same concept, renamed in CK3 |
| `cruel` | `sadistic` | same concept, renamed in CK3; CK3 opposite is compassionate |
| `crusader` | `faith_warrior` | CK2 crusader = fought a crusade (martial 2, combat rating +10); CK3 faith_warrior is the fame trait for fighting for the faith |
| `defensive_leader` | `unyielding_defender` | CK2 commander trait -> CK3 commander trait, both favour defending |
| `duelist` | `lifestyle_blademaster` | CK2 duelist -> CK3 blademaster lifestyle trait (level tracks) |
| `envious` | `greedy` | CK2 envious vice (covetous, intrigue +2, liege_opinion -15); CK3 has no envy, greedy is the nearest covetous vice |
| `experimenter` | `logistician` | CK2 commander trait with only a small centre-of-line bonus; logistician is the nearest generic CK3 commander competence |
| `falconer` | `lifestyle_hunter` | CK2 falconer -> CK3 hunter lifestyle; CK3 has no separate falconry trait |
| `flanker` | `flexible_leader` | CK3 has no battle flanks at all; flexible_leader (adapting to terrain) is the nearest commander trait covering the same battlefield-adaptability niche |
| `harelip` | `beauty_bad_1` | CK3 has no harelip trait; beauty_bad_1 is the nearest cosmetic-penalty trait |
| `has_tuberculosis` | `consumption` | CK3 names tuberculosis 'consumption' |
| `has_typhoid_fever` | `typhus` | typhoid fever and typhus are different diseases, but typhus is the nearest CK3 illness and no CK3 typhoid exists |
| `heavy_infantry_leader` | `unyielding_defender` | CK2 +20% heavy-infantry command; no per-unit traits in CK3, unyielding_defender (holding the line) is the nearest heavy-troop niche |
| `hedonist` | `lifestyle_reveler` | CK2 hedonist (Way of Life) -> CK3 reveler lifestyle trait |
| `impaler` | `torturer` | CK2 impaler (cruelty/dread) -> CK3 torturer |
| `inspiring_leader` | `gallant` | CK2 inspiring_leader raised army morale, which CK3 removed entirely; gallant is the nearest commander trait with similar troop-facing appeal |
| `kind` | `compassionate` | same concept, renamed in CK3 |
| `light_foot_leader` | `rough_terrain_expert` | CK2 +20% light-infantry command; no per-unit traits in CK3, rough_terrain_expert is the nearest (skirmishers favour broken ground) |
| `proud` | `arrogant` | same concept, renamed in CK3 |
| `siege_leader` | `military_engineer` | CK2 siege commander -> CK3 military_engineer |
| `slothful` | `lazy` | same concept, renamed in CK3 |
| `slow` | `intellect_bad_2` | CK2 attributes -3 sits between CK3 intellect_bad_1 and intellect_bad_2 (-4) |
| `stressed` | `depressed_1` | CK2 stressed health trait (-health, -stewardship, -intrigue); CK3 stress is a value, depressed_1 is the acquired mental-health trait stress produces |
| `syphilitic` | `great_pox` | CK3 names syphilis 'great pox' (early_great_pox and lovers_pox are the other stages) |
| `trickster` | `strategist` | CK2 trickster is an ambush commander; strategist (general tactical advantage) is the nearest CK3 commander trait |
| `wroth` | `wrathful` | same concept, renamed in CK3 |

Rows are the committed CSV; the 16/5/7 split above is by origin, not by a column. The rationale
text of the 7 former `drop` rows is new (`scripts/apply_nearest_vanilla_traits.py`, kept as the
audit trail of the choice).

## Checks and tools

* `uv run scripts/check_trait_targets.py [--mod DIR]`: every table target and every trait reference
  in a generated mod exists in CK3 `common/traits` or the mod's own (`MISSES: 0`).
* `uv run scripts/trait_output_diff.py <base mod> <new mod> [--csv OUT]`: the output change by kind.
* `scripts/run_nonmap_steps.sh <out dir>`: every default step but `map`, for a scratch run.
* After editing the CSV: `uv run scripts/build_trait_tables.py`, then `uv run scripts/build_loc_key_map.py`.
* Result on Faerûn and the diff by kind: `docs/evidence/HANDOFF_traits_nearest.md`.
