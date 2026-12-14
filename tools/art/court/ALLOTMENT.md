# Two winter gardens in Battle

Open **Saved/Art/index.html → Village → Back gardens → Compare**.
At **90 m** the dark furrows behind the pink house run across the slope.
The grocer has a long bed of winter greens, with gaps around the fruit
tree and woodpile. The trailer tracks curve across a gravel apron. A
narrower footpath leads past the shed on the other plot. The comparison
keeps the houses, fences, trees, trailer and shed in the same place.
**Behind the house → Furrows** and **Behind the shop → Leaves** show
what changes at eye level. Both have a low sun view.

## What varies with the address

The [map plan](../../../docs/design/map01-village-density.md) and the
[plot survey](allotment_survey.py) give each plot a different use.
The ground under the buildings, the access routes and the field polygons
constrain the art. A plot can have open soil or a crop according to the
dressing record. The [generator](allotment_form.py) then uses the map ID,
plot ID and separate keys to place stones, earth clods, sticks and litter.
Each [plant](allotment_crop.py) has its own row and column key. Its
angle, size, leaf colour, curled shape and condition are repeatable.
Reworking the gravel leaves every plant where it was.

| Plot in greybox_01 | Pivot in simulation metres | Field cells at 2 m | Shape and use |
|---|---|---|---|
| garden_e1, E1 | 560, 460, 0.10 | 49 | Dug bed, short canes, fruit tree and shed path |
| garden_e2, E2 | 564, 500, 0.10 | 32 | 108 standing heads and 29 cut plants, with a cross path and space at the woodpile |

The 70% cover figure comes from the existing dressing input. It has no
measured canopy coverage result yet. The survey assumes this corner of
the map, its two polygons and their surroundings. Terrain fit uses the
same corner heights and diagonal split as the local terrain mesh.
The [terrain check](allotment_survey.py) compares the Unreal ground
measurement to within 1 mm at five cameras on the fields and yards.
Two meshes sit in the private level. They have no collision hulls,
actor collision or decal reception. Existing terrain still handles
movement. No tree, opening, building model, data or shared package changed.

The [leaf relief](allotment_relief.py) is an original mask, shading and
normal bake for the curved blades. The soil and gravel shaders use local
ambientCG Ground106 and Gravel043 scans under CC0. The [import](allotment_import.py)
reuses the front garden wood and tint materials. It checks actor inventory,
positions and assigned meshes again after reopening Battle.

## Camera checks

[Twenty matched pairs](allotment_check.py) compare the two private runs.
The page shows 18. The shopfront and a return to the close crop camera
are controls. All frames use 1920 × 1080, 100% scale, preset 2 and fixed
exposure per sky. The seven game views cover 40, 90 and 150 m under cloud
and 40 and 90 m in low sun. Both full runs report the same map data hash
`0577f7201ec6d7eb`, 45 dressed props and 197 fence panels.

With both full models, 78,506 pixels changed at 90 m in overcast light
and 28,712 at 150 m. No pixel at the shopfront exceeded the same threshold
of 22 levels in any RGB channel. The repeat view differed by at most 1.69
levels on average, using the largest channel difference per pixel. Each
aerial check also counts changes inside the screen bounds of the beds and
yards. Those boxes can include neighbours and overlap.

The original and worked runs averaged 54.1 and 51.7 fps respectively
with a 60 fps cap. Different frame counts, shader work and the cap make
these runs unsuitable for estimating a rendering budget. Compare uncapped
frame time, memory and GPU cost on the same movement before rollout.

## Distance meshes

[Distance geometry](allotment_far.py) keeps each terrain vertex and
the footprint of every path, stalk and cane. It uses four quads for each
curved leaf and drops the separate stones, clods, litter and grass tufts.
The [tests](test_allotment_far.py) check leaf positions, UVs and colours,
the planting record and the exact ground grids against the full meshes.

| Mesh | Close triangles | Distance triangles |
|---|---:|---:|
| SM_Court_DugPlot | 59,496 | 23,441 |
| SM_Court_WinterGreens | 164,560 | 40,047 |
| Total | 224,056 | 63,488 |

The lighter pair is a separate private asset test. It uses a second copy
of the same level and only allows those two mesh packages to change.
Unreal imported both meshes at the counts above and kept the materials.
**Back gardens** uses the lighter pair for all seven game cameras.
The eleven close views retain the detailed meshes. The shared game
has no automatic switch between these two sets yet.

The [distance check](allotment_far_check.py) matches each camera to
the original and full runs. Against the original map the lighter meshes
changed 78,107 pixels at 90 m and 28,726 at 150 m under cloud. One pixel
crossed the threshold in the shopfront control. To compare detail levels,
the check looks inside each projected plot box at pixels that changed by
more than 22 levels between the original and detailed models. These are
the fractions of that sample changing by more than 22 again.

| View | House bed | House gravel | Shop bed | Shop gravel |
|---|---:|---:|---:|---:|
| 40 m, each plot separately | 0.87% | 0.20% | 4.35% | 0.59% |
| 90 m | 0.49% | 0.02% | 2.32% | 0.43% |
| 150 m | 0.20% | 0.00% | 0.88% | 0.14% |
| 40 m, each plot in low sun | 1.47% | 0.81% | 8.89% | 1.54% |
| 90 m in low sun | 0.89% | 0.12% | 6.07% | 1.39% |

The crop in low sun needs a moving comparison first. The small leaves
look flatter at 40 m. The shorter eight-shot distance sweep averaged
49.8 fps under the same cap. The triangle count dropped by 71.7%.
These runs show no measured frame rate improvement.

## Rebuild on the art machine

Use the checked [private house trial](FALL.md) and its material inputs.
The two copy commands below create fresh folders only. Skip each copy
command when its corresponding copy.json already exists. Work from the
main checkout. The editor scripts respect the shared quiet capture lock.

```powershell
$art='tools/art/court'
$blender='D:/Contention/tools/blender-5.3.0-windows-x64/blender.exe'
python "$art/allotment_project.py" --copy
& "$art/allotment.ps1" -Mode Control
& $blender --background --factory-startup --disable-autoexec --python-exit-code 1 -t 6 --python "$art/allotment_export.py" --
& "$art/allotment.ps1" -Mode Import
& "$art/allotment.ps1" -Mode Allotment
python "$art/allotment_check.py"
python "$art/allotment_far_project.py" --copy
& $blender --background --factory-startup --disable-autoexec --python-exit-code 1 -t 6 --python "$art/allotment_far.py" --
& "$art/allotment_far.ps1" -Mode Import
& "$art/allotment_far.ps1" -Mode Distance
python "$art/allotment_far_check.py"
```

Builds, package records, captures and levels stay in
`Saved/Court/Field/Allotment`. The distance test requires a fresh copy
after changing the full meshes or their dependencies. Follow
[the single page instructions](PROOF.md) to refresh the overview.

## Open work

Grass still breaks through the beds. Soften the hard boundary where
gravel meets paving. Carry the ruts into the approach and break up the
striped ground near the garage. The original trailer stays fixed in this
garden comparison. [Yard trailers](TRAILERS.md) checks its replacement.
The woodpile and empty stretches of lawn remain conspicuous. Review these with the
lighting, camera movement, live decals, save and reload and real cost
before wider use. The [handoff](../../../docs/art/claude-brief.md)
keeps shared integration with Claude. Luke's review is still open.
