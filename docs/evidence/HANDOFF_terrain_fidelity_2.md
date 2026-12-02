# Hand-off: lane terrain-fidelity-2

Branch `lane/terrain-fidelity-2`; generated mod on `build32-terrain-fidelity-2` (mod repo, from main 5ec2df2).

## Results (all `verified` in game unless marked)
- Blocky snow/ochre patches = NEAREST `detail_index` flips between contrasting materials (still present on 15 July, so not winter). Fix `ck2ck3.map.paint_soften` (sigma 1.5): texel step p99 67 -> 39, >40 5.4 % -> 0.9 % (vanilla 54-58 / 2.2-2.7 %). detail pair 79 -> 118.5 MB, each file < 100 MB.
- Olive-yellow patches = ordinal 5 `debug` written by the relief family table (1.5 % of texels). Now excluded (`FIRST_TERRAIN_ORDINAL`).
- Pink cast = realm colour wash, not terrain: vanilla Orleans (France) is blue-washed the same way at z1 and z4, vanilla Alps/Caucasus (unowned) and our Spine are natural. No define switches it off; the lane-121 probe's `START = 0` was a wrong belief. Probes now set 33/34 anyway.
- Size limit = 32767 distinct tiles (not pixels or rows): 26,979 / 31,420 / 32,058 render, 33,468 / 35,490 do not; 12480x13568 renders. `write_packed` raises, `_write_packed` shrinks from `pack_scale = 0.95`: Faerun packs 15808x12864 (203 Mpx, 28,928 tiles), packed png 15.4 MB (was 12.7 MB at 0.75). The count rule is `assumed` as a cause (binary not read), fits 5/5 probes.
- Summer probe: `[mod] test_start_date = "1357.7.15"` moves the test bookmark (decision logged, assumed).
- Mean RGB of viewport, sea excluded (`colour.md`): our Spine (unowned) 107 104 90, R/G 1.03 B/G 0.86, val 0.42; vanilla Caucasus 113 110 106 (1.03 / 0.96 / 0.44), Alps 121 125 136. Thay/lowland read the realm colour (Thay R/G 1.18, red realm; vanilla Orleans B/G 1.12, blue realm), so they are not a terrain-colour measure.

## Sheets (`docs/evidence/terrain_fidelity_2/`)
- `sheet_thay.png` (vs Caucasus), `sheet_spine.png` (vs Alps), `sheet_lowland_z1.png` and `sheet_lowland_z4.png` (vs Orleans; z4 has no before panel). Regenerate: `scripts/make_tf2_sheets.py`.
- Zoom note: probe zoom 1 is near, 4 is farther; a closer step is 0.

## Open
- Thay's plateau interior is dark purple under trees at every build: realm red plus dense tree meshes in shadow; not isolated further (shadow-tint probe dropped).
- Paint soften sigma is a taste call (1.5); 3-4 smooths more at more rows.
- `heightmap.png` still not shipped; vanilla Orleans z1 control predates the probe-define fix (wash is vanilla's, so unaffected).
- One of four full runs died in `map` (`build._centroids`: `ValueError: 'list' argument must have no negative elements`) with no code change between it and the passing rerun (`full_run_final2.log` vs `final3.log`); cause not found, `assumed` a flake in a seeded step. Rerun if it recurs.
- Final mod: `build34-terrain-fidelity-2` (from mod main 1e67f9a); In Game reached, canary fired, no crash (`final_mod.log`).
