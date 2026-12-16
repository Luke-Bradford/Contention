# Burnt wreck geometry trial for #907 and #916

15 December 2026. One Motorpool exterior, `SM_adc_mbt_burnt`. The full
25,427,452 byte FBX has 637,769 triangles. These proposals keep the same
local origin, metre units, front −Y, BurntSteel slot and five cosmetic
effect anchors. The two new FBXs have distinct names. Existing deliveries,
battle assets and simulation state are unchanged.

| Proposed view | Triangles | FBX bytes | Lowest silhouette overlap | Largest 95th percentile depth error |
| --- | ---: | ---: | ---: | ---: |
| 40 m | 36,610 | 1,642,076 | 98.437% | 0.2147 m |
| 150 m | 17,630 | 735,228 | 97.758% | 0.3231 m |

## How the comparison works

[Generate](wreck_lod.py) from the exact private FBX and sidecar. Average
nearby points and linear Paint colours on a 66 mm or 118 mm grid. Preserve
the original facing where merging flips a triangle. Repack the mesh and
rebuild per-face metre UVs with the combat exporter. This can weld nearby
surfaces. Keep the source for closer views. Never use the trial geometry
for collisions, interaction, sight or gameplay damage.

Reimport each FBX in a clean scene. Cast rays through pixel centres inside
the source bounding box in the 1920-pixel-wide RTS projection from
[game_camera.py](game_camera.py). Aim at the local origin from eight
azimuths at 45° increments, skipping back faces for up to 24 intersections
per ray. Compute intersection over union of the occupied pixel masks.
On pixels where both meshes have a front surface, compare the first visible
depth along the ray. Report the worst of the eight views per measure. The
[record](wreck_lod.json) includes all sixteen results, comparison settings,
original hashes and both reduced mesh records. The thresholds are local
study criteria. A silhouette pass does not judge lighting, seams, paint,
shadow quality or the transition in motion.

## Reproduce and hand off

Use Blender 5.3 with its bundled Python and NumPy. From the art checkout
use the private Court directory. Point `$trial` at a new directory.

```powershell
$a = 'tools/art/court'
$c = 'Saved/Court'
$trial = "$c/Organic/WreckTrial"
blender -b --factory-startup --disable-autoexec --python-exit-code 1 -P "$a/wreck_lod.py" -- "$c/Combat/Import/Vehicles" $trial
python -m unittest discover -s tools/art -p test_wreck_lod.py
python "$a/wreck_shape.py" "$c/Organic/WreckLOD"
```

The final command checks the **delivered** private folder against the public
record. New FBX bytes can differ between exports. Keep the pinned release
intact. Run the shared importer rules on both JSON records. Check that
the Fire, Smoke and three Hatch sockets match the source. The Unreal lane
owns import, LOD selection and profiling.

Test ten wrecks from a fixed path in Brodek Vale. Compare the existing
battle wreck, full source with Nanite and these candidates at 40 m and
150 m. Hold effects, seed, resolution and weather constant. Check a slow
zoom across the transition for a popping silhouette or a shifting fire
source. Record game thread, render thread and GPU frame times, resident
memory and draw calls with effects disabled and then enabled. Compare
the same warmed runs. Geometry counts cannot predict the winning option.
Keep the feature open pending live captures, timings and PO acceptance.
