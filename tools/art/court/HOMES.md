# Brodek's outer plots

Open the main checkout's `Saved/Art/index.html`. In **Village → Cottage and barn**, choose
**Compare** to see the two buildings under the same sky. Their doors, yards and roof slopes
are visible separately. **Outer plots at height** pairs the game views. **Both plots** covers
the north of the village with the cottage on the left and barn on the right. The map keeps
the two trial meshes distinct from files present in the main checkout.

## Architectural survey

| Feature | Rendered cottage | Farm barn |
|---|---|---|
| Map ID | village_cottage | village_barn |
| Centroid in metres | 448.5, 569.5 | 562, 540 |
| Wall line | 9 × 7 m | 12 × 8 m |
| Eaves and ridge | 3.5 and 7 m | 4 and 7 m |
| Front | East, door 0.5 m south of centre | West, gate 1 m south of centre |
| Surface | Lime over brick, clay tiles | Brick to 2.5 m, vertical boarding and steel sheets |
| Source geometry | 29,968 triangles, ten slots | 21,480 triangles, seven slots |
| Window IDs | 10 | 7 |

The plan comes from `map.json` and `dressing.json` for greybox_01. Use the centre of
each required entry cell projected onto its named face to locate the opening. The dressing
plan sets the ridge, even where the simulation has a separate height. The chimney pots
reach 7.846 m. No changes to the map, collision, access, occupation or damage thresholds
are part of this test.

The visual references are the credited `render_house-3.jpg`, `barn-3.jpg` and
`barn-4.jpg` in `D:/Contention/work/assets-r17-village/refs/photos`. The adjacent
`credits.json` and `MEASUREMENTS.md` record provenance and scale cues. The references
informed the plastered gable, proportions of the openings, deep verge, vertical boarding,
weathered gates and change in material across the eaves. The measured construction plan
takes precedence for wall and roof materials. All geometry is authored here. The private
Court CC0 scans supply the surface detail. See [the material proof](PROOF.md).

The cottage uses a covered entry with steps and stays, a repaired patch around a brick
stack, wood stacked at the west return and a garden seat. The barn has a loft hatch, a
sliding pair on a track, one patched leaf, trestle, pallets and differently weathered
replacement sheets. The doors and props are fixed exterior geometry. The two assemblies
share the map survey code, material sources and weather field method. Their shapes and
fittings are separate. Source parts retain names for later separation in damage studies.

## Reproduction

Use the [private Battle project](FIELD.md) with the verified runtime, yard props and the
intact Granary base. Allow each quiet command to finish before opening another editor.
The control moves only recognised private trial packages out of the copied Content tree.
The normal game files stay in place.

```powershell
$art = "tools/art/court"
$blender = "D:/Contention/tools/blender-5.3.0-windows-x64/blender.exe"
.\tools\art\court\homesteads.ps1 -Mode Control
& $blender --background --factory-startup --disable-autoexec --python-exit-code 1 -t 12 --python "$art/export_homes.py"
python "$art/home_weather.py"
.\tools\art\court\homesteads.ps1 -Mode Import
.\tools\art\court\homesteads.ps1 -Mode Homes
python "$art/home_check.py"
python -m unittest discover -s tools/art/court
python "$art/gallery.py" --proof --works --fog --house --field --homes
```

The before and after runs use the same scenario and runtime as the house trial. Both
draw 45 dressed props. The first log reports 11 named building meshes and two procedural
buildings. The second reports 13 named meshes. Unreal prints “run-20 model” for the
named intact path regardless of the model's actual origin. The package hashes, material
paths, Blender readback, survey, three UV sets and position checks disambiguate the two
new imports. The source counts above differ from Unreal's processed mesh statistics.

There are 17 matched pairs at 1920 × 1080. The game cameras use 40, 90 and 150 m settings.
Their world-space eye heights are recorded separately from clearance above sloping terrain.
The first 15 poses use the overcast rig at EV 11.45. The last two use a low sun at EV 12.45
facing the respective entrances. Sun angles differ for the two façades. Use the cloudy
views for a lighting comparison. The camera and frame checks are for alignment and model
visibility. They do not measure art quality or uncapped performance.

## Review still needed

The wall and roof geometry now clears the two gable intersections seen in the first
cottage capture. The tested margin to the roof plane is at least 47 mm on the cottage
and 62 mm on the barn, excluding external gutters. The [vegetation trial](VERGE.md)
clears the bench and replaces solid hedges in the current page. The boundary of the
field is still too straight. The barn needs stronger colour variation across the doors and
finer transitions from service yard to grass. The model trial covers intact exteriors.
Per-location damage, animation, performance, shared-content integration, independent
review and Luke's acceptance remain open.
