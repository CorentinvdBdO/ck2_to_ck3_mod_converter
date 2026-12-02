# Step `races` — race library wiring (lane `race-wiring`, 2026-12-02)

Labels: `verified` = run or seen in the game; `assumed` = reasoned, not tested.

## What it does
- Reads the race library `ck3_fantasy_assets` (`[races] library` in the config; absent = step skipped, core unchanged).
- Writes, per run, into the generated mod:
  - `common/ethnicities/<prefix>_races.txt` — the library's 17 ethnicities (`races emit-ethnicities`).
  - `common/dna_data/<prefix>_races_NN.txt` — one DNA per character that needs one (`scripts/races_bridge.py`, library `Generator`).
  - `gfx/portraits/portrait_modifiers/<prefix>_race_accessories.txt` — pins each DNA character's hair and beard
    (`type = female` on women, the library's female-hair fix).
  - `gfx/portraits/trait_portrait_modifiers/<prefix>_races.txt` — lich/vampire hooks (`races emit-trait-modifiers`), re-bound to the ported CK2 traits.
  - `gfx/portraits/portrait_modifiers/<prefix>_race_ageing.txt` — age scaling for long-lived races (`races emit-age-modifiers`, library `docs/race_ageing.md`): `gene_age = no_aging` while real age x `age_scale` < 60, selected by the race's DNA characters and its culture groups' cultures.
- Step `characters` then writes `dna = <character id>` on every character that got DNA. `dna_data` keys are the CK3 character ids (`fae_<ck2 id>`).
- Step `cultures` points each culture group that has a library race at `<prefix>_<race>`; other groups keep their vanilla ethnicity
  and the `fae_placeholder_<race>` placeholders (now emitted only for races with no library row).

## Contract with the library (`docs/HANDOFF_race_library.md` there)
- Core is mod-agnostic: `ck2ck3.races` + `steps/races.py` + `scripts/races_bridge.py`. The library is only a path; it runs through `uv run --project <library>/tools/ck3portrait`.
- Human input, Faerûn rows in `addons/faerun/overrides/`:
  - `library_race_of_culture_group.csv` — culture group -> library race (21 rows; `review = yes` where the subrace is a lore guess).
  - `library_race_of_trait.csv` — `creature_*` trait -> library race (`refine_by_culture`: a `creature_elf` of a drow culture is a drow).
  - `library_hook_of_trait.csv` — `lich`/`lich_baelnorn`/`archlich` -> hook `lich`; `vampire`/`vampire_spawn` -> hook `vampire`.
- Race of a character: its race trait, else its culture group's race, else nothing (the culture's ethnicity draws the look).
  A **human** gets DNA only when its culture is non-human (then `default_human_race`), or `[races] dna_for_humans = true`; the culture ethnicity already draws humans, and DNA for all 18,124 characters would be ~55 MB.
- Seed = CK2 character id (deterministic); sex = CK2 `female`; apparent age = real age at the bookmark.
- Hooks are **not** baked into the DNA. They are trait-gated modifiers over the race DNA (user decision 2026-12-01: lich/vampire/old/dead are modifiers; a race change is a different DNA).
  The library names the hook trait `<prefix>_hook_<hook>`; the step rewrites it to the ported CK3 trait ids (`lich archlich lich_baelnorn`, `vampire vampire_spawn`).
  Hooks with no CK2 trait (`old`, `dead`) are not emitted: `old` is age-driven (the age modifiers), `dead` is a library trigger hook (`is_alive = no`, `emit-age-modifiers --dead`, not enabled here).
- The converter renders **no** accessory or modifier text itself any more: hair/beard pins come from the library (`pin` in the bridge reply, `portmods.pin_lines`), hook and age modifiers from its emitters (lane `race-wiring-2`).

## Race status (flagged, still emitted)
`docs/evidence/race_wiring/race_status.csv` (library status, culture groups, characters, DNA count per race), regenerated each run.
- `ok`: the six human regions.
- `approximate`: dwarf, elf_moon/sun/wood/drow, half_elf, halfling, gnome, orc, half_orc — vanilla genes pushed toward the race; no pointed ears, tusks, blue/green skin.
- `placeholder`: tiefling (colour/features only; no horns or tail). Aasimar, genasi and dragonborn also map here (decision below).
- No library race (dragons, undead, constructs, beasts, giants, minotaurs...): keep `fae_placeholder_<race>`, no DNA.

## Decisions (all `assumed`, logged in `docs/DECISIONS.md` 2026-12-02)
1. Hook traits = the ported CK2 undead traits, not new `fae_hook_*` traits (a lich is a lich trait holder already).
2. DNA only for non-human races (and humans in non-human cultures).
3. goblin/hobgoblin/bugbear -> `orc`; aasimar/genasi/dragonborn/tiefling -> `tiefling` (races_mapping.md rows).
4. Sun/high elves, wood/sylvan, eladrin -> moon, goblinoid group -> orc, Mulan/Zakharan/Netherese -> calishite: lore guesses, `review = yes`.
5. Long lifespans (lane `race-wiring-2`, `assumed` where not stated): CK3 ages the face by real years. The library's age modifiers swap `gene_age` for `no_aging` while apparent age (real x `age_scale`) is below 60. `verified` in game with probe mods (a dwarf of 100: white hair and deep wrinkles natural, red hair adult emitted; library `docs/race_ageing.md`). Selectors: every character that got DNA of that race, plus the cultures of its culture groups (so a character born in game ages the same way; a human pinned into an elf culture would too, accepted).

## Verified in the real game (2026-12-02, `verified`)
- Full non-map regen + `scripts/regen_nonmap_and_test.sh`: In Game in 36 s, **canary `fae_canary_must_fail` fired, 0 other failures**, 0 `error.log` lines naming `faerun_ck2_to_ck3_converted` (log: `docs/evidence/race_wiring/regen_test.log`). 3,515 DNA entries (27 MB over 3 `common/dna_data` files), 17 ethnicities and the hook file loaded.
- Portraits: `scripts/race_portrait_probe.py` + `scripts/race_play_shots.sh` launch the real generated mod with `-skip -play=k_innarlith` (a real player; `-test` is observer-only, the event window never opens) and show real Faerun characters in an event window, head camera, no hats. Screenshots `docs/evidence/race_wiring/shots/race_bNN.png`; slot order `left, right, lower-left, lower-centre, lower-right`; `manifest.json` has the ids.
  - `race_b01`: fae_20 sun elf, fae_204 moon elf, fae_104 drow (dark skin, white hair), fae_84 dwarf, fae_86 halfling.
  - `race_b02`: fae_91 gnome, fae_107 orc (`creature_hobgoblin`), fae_321 half-orc, fae_215 half-elf, fae_367 tiefling.
  - `race_b03`: fae_2 human (culture path, no DNA), fae_23014 Illuskan (culture path), fae_316 Calishite (culture path), fae_112 lich (culture-drawn look + hook), fae_120 tiefling DNA + lich hook.
  - `race_b04`: fae_2068, vampire hook over human DNA (pale, red-brown eyes).
- The culture path (`ethnicities = { 10 = fae_human_illuskan }`, template replacement) loads and draws faces: `assumed` in the library, now `verified` by b03's three DNA-less characters. Elves have large swept ears, not pointed ones (library limit, unchanged).

## Findings the library owner must hear (library repo untouched here)
1. **FIXED upstream (lane `race-library-2`, `ck3_fantasy_assets` `portmods.py`):** `races emit-trait-modifiers` used `mode = add` and wrote `eye_accessory` as a morph; CK3 1.21 rejected both (`error.log`, `dnamodifier.cpp:74`, `:33`) and the hook entries had no effect in game. The library now emits `mode = replace`, reads gene kinds from the install and writes `eye_accessory` as `accessory = {}`; the converter's `fix_hook_modes` patch is removed. `verified` by the library's own probe mods and by the full regen below.
2. **FIXED upstream:** the accessory name `empty` does not exist (`dnamodifier.cpp:482`, 909 errors): it is a weight row of `all_beards`, not an accessory. The library pins "no beard" as `template = no_beard value = 0.5` and `races validate` fails on any accessory without a definition or outside its template (also the text it emits).
3. ck3-tiger (1.19 on a 1.21 mod) reports `brace-placement` on every library `dna_data` entry (3,515): the library writes `genes={ ... }` without spaces; the game loads them.

## Open
- Long lifespans (see decision 5), horns/tails/tusks/pointed ears (need meshes), `old`/`dead` hooks (no CK2 trait), bookmark portraits still placeholders, no per-race clothing.
- Non-human library races only cover elf/dwarf/gnome/halfling/orc/tiefling; dragonborn, giants, goblins proper, aarakocra... keep `fae_placeholder_<race>` ethnicities and no DNA.
- `dna_for_humans = true` would give all 18,124 characters DNA (about 55 MB); not needed while the culture ethnicity draws humans.
