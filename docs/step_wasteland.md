# Wasteland: what CK2 has, what CK3 wants, what the converter does

Lane `terrain-fidelity-121` (2026-12-02). The playtest said: "in CK2 all wasteland
shares one colour in the county/province map; CK3 treats each impassable area as
its own province; this caused much of the Thay plateau trouble". Audited end to
end; the premise is **half right**, and the half that is wrong matters.

## 1. What CK2 actually has (`verified`)

- **The bitmap has no shared wasteland colour.** `Faerun/Faerun/map/provinces.bmp`
  holds exactly two colours that are not a `definition.csv` row: white (2,949,448
  px, the padding) and black (16,786 px, the drawn lines, `provinces.fill_undefined_lines`).
  Every one of the **212 wasteland provinces** (land, not sea/lake/river, no
  `title = c_x` in `history/provinces`, 2337 land provinces in all) has its own
  unique colour; **0** `definition.csv` colours are shared
  (`scripts/survey_undefined_colours.py`, `scripts/survey_wasteland.py`).
- The "one colour" is a **render setting**: the CK2 install's own
  `localisation/JadeDragon.csv:4644-4645` names two options, `wastelands_transparent_option`
  ("Transparent Wastelands") and `wastelands_adjacent_option` ("Realm-colored
  Wastelands"). Wasteland is simply the land with no county; CK2 draws it grey.
- `map/default.map` has no wasteland key (CK2 and CK3 alike; CK3 spells it
  `impassable_mountains`, vanilla's own `# WASTELAND` section is just that list,
  `game/map_data/default.map:312-319`).
- Faerûn's wasteland is **15.1 % of the painted area** (1,610,308 px). 147 of the
  212 provinces vote `mountain` on `terrain.bmp`, 21 `hills`, 19 `plains`,
  10 `desert`, 10 `glacier`. 83.3 % of them sit *above* the passable ring around
  them (median +12 topology levels): they are plateau and range, not hollows.
  27 wasteland regions are several provinces wide (largest 12 provinces).
  Two outliers are not terrain at all: ids 2381 `Arandron` (133,746 px) and 2382
  `Katashaka` (240,989 px), land with no neighbour ring and no history file.

## 2. How a wasteland pixel flows through the converter (`verified`, build 29)

| stage | what happens to a wasteland pixel |
|---|---|
| id raster | its own CK2 id, smoothed like every province (`province-edges`); never merged with another wasteland |
| CK3 province | one province per CK2 wasteland (no barony split: no holding, no county) |
| `default.map` | listed in `impassable_mountains` (`build.py`, decision 2026-09-08, "Province N has no associated title") |
| terrain | per-province majority vote; **not** forced to mountains. Output: mountains 147, hills 21, plains 18, taiga 10, desert 10, wetlands 6, jungle 2, drylands 1 (`docs/evidence/terrain_fidelity_121/impassable_terrain.txt`); vanilla's 1185 impassable provinces carry plains 328, hills 115, mountains 80, floodplains 56, ... and 500 with the default |
| water mask | not water: `water_mask` is sea, lake and river provinces only |
| heightmap | ordinary land. Output: **0.64 %** of wasteland px within 300 levels of the water level against **1.36 %** for other land; mean 16,030 against 9,545 levels, p5 6,544 (`scripts/audit_wasteland_output.py`, `docs/evidence/terrain_fidelity_121/wasteland_output_audit.txt`) |
| paint | per-pixel class from `terrain.bmp`, same as any land |

So wasteland is **not** water-pinned and not merged, and each wasteland province
is already its own CK3 impassable province with its own terrain, which is what
vanilla does. The "Thay plateau trouble" the playtest attributed to wasteland
was lakes and river provinces on the plateau (a hole through a global water
level, `docs/step_map_heightmap.md` section 2h) and the drawn black lines; both
fixed in earlier lanes and neither is a wasteland property.

## 3. Differences from vanilla that remain (`verified`)

- **Province size.** Vanilla's impassable provinces: median 1,099 px, p95
  31,878; ours median 5,635, p95 102,814, max 921,999 (Katashaka). The canvas is
  8320x6784 for one continent, so every Faerûn province is ~2.5x a vanilla one
  (all provinces: median 2,688 px against 1,004). Wasteland is not an outlier
  except those two.
- **Fragmentation.** A province drawn in several pieces is not a wasteland
  defect: vanilla has 624 of 12,955 provinces in 2+ pieces, ours 280 of 4,280,
  mostly seas (`scripts/measure_province_fragments.py`,
  `docs/evidence/terrain_fidelity_121/fragments_*.csv`).

## 4. Decision (assumed, `docs/DECISIONS.md` 2026-12-02)

No pipeline change for wasteland: the data refutes the shared-colour premise and
every pass already treats a wasteland province as its own impassable land
province. Splitting the two giants (Katashaka, Arandron) into vanilla-sized
pieces would mean inventing province borders the CK2 author never drew; deferred
to a human (`overrides/`) rather than done by the converter.
