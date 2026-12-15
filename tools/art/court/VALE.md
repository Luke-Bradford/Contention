# Brodek Vale

A 1,024 m road village for the Battle loader. The shop faces the churchyard across
a bend. The west lane links the orchard, mill and dairy. The eastern fields fall
away into a pond and water meadow. The two starting groups use the slice rosters
on opposite approaches. The scenario has no control zones, tickets, scripted
orders or automatic victory.

## Build and check

From the repo root with Python 3.11+ and jsonschema installed, run

```text
python tools/art/court/vale_plan.py
python -m unittest discover -s tools/art/court -p test_vale.py
simcore/build/Release/simcli.exe --data data --map-file Saved/Court/Field/BrodekVale/maps/brodek_vale/map.json --scenario valley --ticks 1200
```

The generator writes the three loader files under
`Saved/Court/Field/BrodekVale/maps/brodek_vale` and a sibling survey at
`Saved/Court/Field/BrodekVale/layout.json`. It reads greybox_01 without
overwriting it. The 45 building IDs, translated doors and footprints are
checked against the original surveys. Run the loader tests again after an
upstream survey or roster change.

For the two detailed exteriors, set `CONTENTION_CC0` to the local ambientCG
library. Use the nine CC0 2K-JPG sets in [vale_surfaces.py](vale_surfaces.py),
one directory per set, with the original Color, NormalGL, NormalDX and
Roughness names. The version used for the art trial was Blender 5.3.

```text
blender -b --factory-startup --python-exit-code 1 -P tools/art/court/vale_street.py
python tools/art/court/vale_views.py
```

`Street` contains two FBXs, importer records and a placement record with
the plan checksum. Run [vale_import.py](vale_import.py) as an Unreal Python
script in an art staging project with the shared importer. Set `CONTENTION_VALE`
to the absolute BrodekVale output directory for a separate checkout and
`CONTENTION_IMPORTER` to the directory containing asset_import.py if needed.
The adapter checks the plan and mesh hashes, stages both meshes and their
materials in `/Game/Bench/BrodekVale`, and writes `Street/import.json`.
Use a fresh staging folder after changing a source texture or material,
as existing materials are reused.

## Battle integration for the Unreal lane

1. Install the generated map directory as a unit in the target project's
   map data. Select `-ContentionMap=brodek_vale -ContentionScenario=valley`.
   Keep greybox_01 available while verifying the variant.
2. Bind each building ID in the report to its named mesh. For a loader that
   resolves by ID, duplicate the 44 existing building packages through the
   registry as `/Game/Environment/Buildings/Meshes/SM_<id>`. Use the new
   `SM_church` for the remaining plot with its 30 by 10 m footprint sockets.
   Use the plot centroid from the map. The survey offset has already been
   applied to the polygon. Do not add it to the transform again.
3. Mount one `SM_ValeStreet` at (50000, -50000, 0) cm, identity rotation,
   scale 1, collision off, for Vale only. Keep the terrain, road and planting
   exclusions from the same plan. The surface includes the footway, signs,
   drive entrances and churchyard path. Avoid a second asphalt overlay.
4. Compare the 14 poses printed by vale_views.py. Check the gate, church
   windows and kerb joins at street level, then check the village and
   opposing approaches from above. Check substitute meshes in the Battle
   log and confirm door placement against the translated cells.

The generator and staging adapter leave live map selection, level packages
and engine code unchanged. The private trial used a copy of Battle with
per-ID mesh bindings. A stationary scenario load checks terrain and data
only. It cannot establish combat quality or frame time.
