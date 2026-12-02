# Hand-off: lane terrain-fidelity-121

Branch `lane/terrain-fidelity-121`; generated mod on `lane/build30-terrain-fidelity` (mod repo).

## Headline
- `verified`: builds 20-29 draw NO terrain in game. The 16640x13568 packed heightmap floods every land pixel (seven probes, `docs/evidence/terrain_fidelity_121/diagnosis/`). Fix: `[map.heightmap] pack_scale = 0.75` (12480x10176).
- Sheets: `docs/evidence/terrain_fidelity_121/sheet_{thay,spine,lowland}.png` = before | after | vanilla, same zoom step (z1). Raw: `before_z1/`, `after_z1/`; winter/summer and zoom-4 variants in `before*/`.
- Wasteland (`docs/step_wasteland.md`): premise refuted, no pipeline change; decision in `docs/DECISIONS.md`.
- Erosion (`docs/step_map_heightmap.md` 2k): flat-class channel share 0.0064 -> 0.0216/0.0234 (vanilla 0.0144-0.0156); ridged classes were already 1.04-1.17x.
- Paint (`docs/step_map_paint.md` 12): distinct materials per 24 km window 6 -> 11 (vanilla 8); TGA pair 79 MB (was 54).

## Open
- Which limit (pixels 204.5-225.8 Mpx, or rows 12288-13568) was not bisected; 0.75x is safe, a larger one is untested.
- Our January bookmark shows snow everywhere at close zoom (`before_z1_summer/` shows a July date does not change the flooded look; with terrain visible, winter snow is real). A human may want a summer `test_default`.
- Paint rows per window still 38 vs vanilla 254 (RLE size trade).
- Katashaka/Arandron (ids 2381/2382) are 240k/134k px wasteland provinces; splitting is a human `overrides/` call.
- Other lanes' `docs/step_map_heightmap.md` 2e/2i claims about 2x being shipped now read "processed at 2x, packed at 0.75x".
