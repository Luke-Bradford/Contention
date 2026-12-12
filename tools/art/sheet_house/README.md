# Sheet-method houses (#743, #744, #746)

One house = four image-model sheets on real, register-sized geometry. Specs in `specs/<id>.json` (footprint `L` x `W`, `eave`, `ridge`,
`ends` hip or gable, which wall faces the camera, trim colours, per-sheet `gain` and `sat`, calibration `regions`).

1. `make_prompts.py --out <gen>`: a prompt per sheet; run each through Codex (see its docstring) to get `<gen>/<id>/<sheet>/<sheet>.png`.
2. `prep_sheets.py --spec ... --gen <gen> [--overlay]`: finds door and window rectangles, writes glass masks, height maps, `openings.json`.
3. `blender -b -P build_house.py -- <spec> <gen> <out>/glb/<id>.glb [preview.png]`: the model (walls cut on the openings, hip or gable roof,
   eave trim, sills, ridge tiles, chimneys; relief is left to normal maps).
4. `python tools/unreal/sheet_house_maps.py --spec <spec> --gen <gen> --out <out>/maps/<id>`: normal maps from the height sheets.
5. `place_sheet_house.py` in the editor (`CONTENTION_HOUSES=...`): imports, materials, places at the register entry.
6. `measure_regions.py --target <png> --game <match frame> --spec ... [--apply]`: calibration of gain and saturation to the target's regions.
