# Smoke above a building fire · #1035 and #916

17 December 2026. Private UE 5.8 D3D12 test. The original #1035 path
emitted rotating cards from the centre of a building fire. The
volume replaces the dense rising part of that column.
Keep the scattered window sources, sparks, light, roof puffs and final
smoulder. The ground cloud must still follow the sim disc exactly.

The [current shading](FLARE.md) uses Ember to darken sooty folds
during the fire. Rebuild with `tools/unreal/setup_roof_column.py`.
The following measurements refer to the original private pack.

## Unreal handoff

[File hashes](column_release.json) pin the private `Saved/Court/Roof1035`
delivery. Preserve the paths under `Install/Content`. The 2D slice texture
is an editor source for the volume. The drawn material uses the volume.
Keep the current method if the assets are unavailable or the budget is
exceeded.

Create the batch before its first view and reuse the slots. In the
single-frame commandlet a new component created after other draws
returned zero per-instance values. This also happened when the earlier
actors were hidden instead of removed. A batch allocated at setup
passed before and after spawning and removing occluders. The late
creation case is still open for an in-game check.

Use a dedicated batch of `/Engine/BasicShapes/Cube` with
`/Game/Bench/Court/RoofSmoke/M_RoofSmoke`. Disable collision and cast
shadows. The shader assumes a 100 cm cube centred at its pivot. Give
each instance 11 floats in the following order. The same names are
scalar parameters when testing a single mesh.

| Index | Input | Meaning |
| ---: | --- | --- |
| 0 | Cycle | Fractional phase. One loop takes 64/12 s. Offset by building seed and use the game clock. |
| 1 | Load01 | Clamped 0–1 column strength from the existing fire stage and cloud density. |
| 2, 3 | CosYaw, SinYaw | Unit vector along UE world wind XY, also the local +X of the cube. In calm conditions choose a fixed heading. |
| 4 | Lean | Horizontal travel per metre of rise, clamped to 0–1.25. Try wind speed divided by the column rise speed. |
| 5, 6 | SunX, SunY | Direction towards the sun, projected onto the cube's local X and Y axes. Retain the horizontal magnitude. Use zero in full overcast. |
| 7 | Skylight | Ambient gain. Start at 1 in daylight and tune under the battle exposure. |
| 8 | Ember | Fire strength for glow and soot, 0–1. Zero on a cold source. |
| 9, 10 | StartM, EndM | Visible height range in metres, 0 to 32 for an established plume. |

Rotate the cube to the heading. With `s = Lean`, set scale to
`(18 + 32*s, 18, 32)` and its centre in cm to
`root + 1600*(s*CosYaw, s*SinYaw, 1)`. The shader shears the field
inside the bounds. Updating yaw or lean requires updating the transform
and payload together. Ease gusts and keep the last heading near calm.
Advance EndM up from zero on ignition using the rise speed. Use the
age of the existing fire on reload. When it stops, let the last smoke
rise away by advancing StartM. Respect visibility and reset the batch
on map changes. Do not double up the current column and this one.

Use the [Vale roof measurements](column_roots.json) only while the
listed model is drawn intact on Brodek Vale. Keys are the actual mesh
names without SM_. Eleven installed models cover 32 plots. The two
Homes models and 13 individual Farmsteads alternatives use Blender FBX
measurements for the remaining four cottages and nine barns. Confirm
those after import. Use the entry matching the drawn model.

* Keep CloudCell, visibility, density and the ground disc unchanged.
  For the **visible column only**, start at the centre of that cell,
  add east_m in world X, and set Z to BaseM + root_m. Convert metres
  to cm once. Skip GroundLiftCm and the extra metre and jitter used
  for the old cards. The 10 cm model sink is already included.
* Only west_3 and west_7 shift 2 m east. The bounding box centre cell
  falls outside those L-shaped houses. One adjacent cell places the
  plume over the taller wing. The other 43 plots stay centred.
* local_en_m is a cross-check from the polygon area centroid, east
  and north in metres. Never add it again. In mesh coordinates the
  corresponding point is (east, -north). At that point roof_m is the
  height of the highest triangle over the building base. For the UE
  meshes, check every source LOD and use the lowest result between
  LODs. The 2.1 m inset lets the roof hide the developing plume.
  The church's steep ridge needs 3.2 m.
* Stop applying the entry on a model change. Follow the surviving
  storeys and then rubble. On shells, unknown models or changed
  footprints, fall back to the current path. Do not move the sim
  fire or use these values for sight or cover.

## What moves

Blender solved 184 frames from the three west_6 roof vents. The baker
resamples the lower 20.48 m of the solve into a 32 m presentation
volume, narrows the root and carries smaller folds upward through the
loop. It compensates for the growing plume head during the overlap.
Each of 64 fields has 48 × 48 × 64 samples. The volume stores a sky and
side light estimate in red, signed horizontal light differences in green
and blue, and square-root extinction in alpha. The material blends two
adjacent fields. Warm light falls off with height. The lighting is an
approximation and casts no shadows on the village.

A back-face ray stops at the camera and opaque scene depth. This keeps
smoke behind roofs and allows a view from inside the volume. Translucent
glass and ordering with other effects still need live checks. Explicit
vertex interpolation carries the eleven per-instance values. Recheck
independent updates, culling, reset and reuse in the live batch on the
shipping shader model.

## Cost and checks

UE reported 9 MiB for the resident volume. The material uses at most
36 steps near and 20 far, with two filtered volume reads per step and
an early exit in dense smoke. The full box still incurs raster cost.
Measure close views into smoke, long wind trails, overlapping columns,
translucent ordering and the three-fire, five-wreck case with the
Unreal lane. No live frame time or approval yet.

In a blank SM5 project the GPU checker reads a 240 × 135 linear target
at the two game heights and a 50° horizontal field of view. The table
uses summed red signal after subtracting the same scene with the volume
off, relative to a clear view. The first two columns use a wall. The
last two use a copy of the installed village_house_1 mesh, both for the
first 3.5 m of growth and for the full column.

| Height | Wall in front | Wall halfway through | House, first 3.5 m | House, full |
| --- | ---: | ---: | ---: | ---: |
| 40 m | 0% | 84.12% | 49.63% | 95.98% |
| 150 m | 0% | 76.92% | 46.10% | 98.10% |

The same check tests motion, wrap, warm light with no daylight, sun
direction, wind, camera entry and growth. The offline pack check also
measures the side opacity of all 64 frames. Mean absolute change per
pixel at the wrap was 0.01641, against 0.01695 for the median adjacent
pair. These checks do not assess the look of the full battle.

## Rebuild in private scratch

The first two commands run inside Blender. Use Blender 5.3 with bpy,
NumPy and openvdb available to its bundled Python. The final three use
standalone Python with NumPy and Pillow. Run from the repo root with
an unused output path and Blender on PATH.

```powershell
$out = 'Saved/Court/ColumnRebuild'
blender -b --factory-startup -t 4 --python-exit-code 1 --python tools/art/court/column_gas.py -- "$out/Gas"
blender -b --factory-startup -t 4 --python-exit-code 1 --python tools/art/court/column_bake.py -- "$out/Gas" "$out/field.npy"
python -B tools/art/court/column_bake.py "$out/field.npy" "$out/Pack"
python -B tools/art/court/column_check.py "$out/Pack"
python -B -m unittest discover -s tools/art/court -p test_column.py
```

The importer pins the release index. A new simulation, platform or
encoder may need a new pin after checking the result. Two conversions
from the same cache here matched. Set `CONTENTION_COLUMN` to the
absolute Pack path. Use a fresh private UE project with Python and
Interchange and a copy of the installed Environment/Buildings house
and its dependencies. Respect the shared editor lock and 60 s gap.
Run [column_import.py](column_import.py) as a D3D12 rendering commandlet
with `-AllowCommandletRendering`. Reopen with `CONTENTION_COLUMN_VERIFY=1`
and run it again. Run [column_gpu.py](column_gpu.py) on a blank untitled
level in that project. Check the log for material compilation errors
and the final `COLUMN1035 checked camera response` line.

For the full Vale pass include a copy of Environment/Buildings in the
private project. Use the game's D3D12 SM6 target with static lighting
disabled. In the small default SM5 project M_BuildingL exceeded the
sampler limit when loading the other houses. In the commandlet, with
the court tools folder on sys.path, call `column_gpu.run(vale=True)`.
This exercises each installed model at both heights from four sides.
The probe compares the first 3.5 m of growth and the full column with
the same view with the building hidden. It reads the relative red
signal, so a tower between the camera and the plume can lower both.
Look for the final camera response line and any compile failures.

In the SM6 pass on 17 December the 88 views passed. Median relative
signals at 40 m were 51.8% for early growth and 96.2% for a full plume.
At 150 m they were 52.9% and 98.3%. Placing this same volume at the
old column point left 99.6–100% of early smoke visible. That comparison
uses the fixed origin without the old random offsets. It measures
contact in an isolated scene, with no claim about the old flipbook
appearance. The tower hides nearly all early smoke from the west at
40 m. Check it against the surrounding village in battle.
