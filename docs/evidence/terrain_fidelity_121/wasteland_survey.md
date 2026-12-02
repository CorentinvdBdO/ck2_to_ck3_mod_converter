# Wasteland survey (CK2 source, Faerun)

Script: `scripts/survey_wasteland.py` (generated, do not hand-edit).

- land provinces in provinces.bmp: 2337; wasteland (land, no county): **212**
- definition.csv colours shared by two or more provinces: 0 (every wasteland province has its own bitmap colour)
- wasteland pixels: 1610308 (11.81 % of the bitmap, 15.10 % of painted)
- province size px: min 1, median 1558, max 240989
- connected wasteland regions: 503; regions made of 2+ provinces: 27 (largest 12 provinces, 377303 px)
- elevation above the surrounding passable land (topology.bmp levels): median 12.0, p10 -2.4, p90 22.7; share above ring 83.3 %
- dominant terrain.bmp category per province: {'mountain': 147, 'hills': 21, 'plains': 19, 'desert': 10, 'glacier': 10, 'jungle': 2, 'coastal_desert': 1, 'steppe': 1, 'marsh': 1}

Per-province rows: `wasteland_survey.csv`.
