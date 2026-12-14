# Three barns and one roof in Battle

Open **Saved/Art/index.html** and choose **Village → Three barns → Compare**.
The left barn in the wide shot stays fixed. Switch between the repeated
farm and three addresses. The lumber, clay, damp and positions of repairs
change. The middle roof has two zinc ventilators. The right roof has a
timber one. This comparison uses Blender, the existing run 20 barn mesh,
ambientCG Wood098, Concrete034, Concrete042A, Bricks105 and Ground108
and the Poly Haven overcast soil sky. The modelled vents are studio examples.
Door and window positions still give away the shared structure.

**Village → Barn roof → Compare** compares [lighter courses](TILEBED.md)
with this full reference on the single
[boarded farm barn](APRON.md) in a private Battle project. **From the yard**,
**40 m**, **90 m** and **150 m** show how much of it reads at a distance.
**Other slope** shows the drier face. The light changes for the last
three views. **Fighting → Roof damage → Compare** puts the intact roof
beside either local loss and both at once. The lighter mesh adds torn ends to
the battens. The felt is still closed. The original soffit remains in place.

## Variation and identity

[Course generation](pantile_kit.py) uses the building address, slope,
row and column for the 6,160 tiles. These addresses refer to choices in
the mesh generator. There are no separate tile actors. A run of clay
has a shared tone, with smaller differences in pressing and overhang.
A separate repair centre sits on each slope. The [weather map](pantile_weather.py)
uses the same centres to leave the recent patches drier. UV0 locates the
continuous age field, including a reserved dry strip for the sheltered
surfaces. UV1 locates the fine grain. The material uses vertex colour for
the clay and a local CC0 Concrete034 pair for surface breakup.

Addresses 0, 6 and 2 are explicit studio examples. Only address 0 is on
the game plot. Assign a persistent art ID with a saved version and
resolved choices at placement. Keep it through streaming, reload,
distance changes and damage. Avoid choosing again on each render.
The studio test keeps both camera transforms, positions, lighting and
ground constant. It checks source hashes and output images, including
the stable left third of the wide view.

## Local changes

| North slope | Map centre in metres, east / north / up | Lost | Broken | Raised |
|---|---|---:|---:|---:|
| Slip | 214.81 / 373.885 / 6.896 | 15 | 14 | 8 |
| Tear | 227.97 / 371.350 / 8.930 | 35 | 29 | 23 |
| Both | Both sites | 50 | 43 | 31 |

Each test boots the game with one saved alternative at the original
barn path. Battle reports the intact building at state 0 in every run.
Neither arbitrary locations, intermediate structural failure nor live
simulation triggers are covered. The combined patch keeps the same
individual tile IDs and removes two short sections of exposed batten.
Row 0 is nearest the ridge. Column 0 is at the west end.

## What the captures show

Five runs of 21 matched poses each used scenario slice with the same
data hash `0577f7201ec6d7eb` and tick 1200 hash `74c59d1b4c411375`.
At 40 m the Slip run changed 2,091 pixels in the lower region and
zero in the upper. Tear changed 3,323 in the upper and zero in the
lower. Both changed 2,084 and 3,323. In low sun the single changes
were 2,135 and 3,363, again with zero in the other area. At 90 m the
single changes were 519 and 1,002 with 18 in the other area each time.
At 150 m raw changes also occurred outside the intended patch. Using
the darker backing test below, the two single changes measured 85
and 218, with zero and two in the other area. These are image differences
in projected boxes. They do not establish which simulation events fired.

## Cost and limitations

| Barn | LOD0 triangles | LOD1 | LOD2 |
|---|---:|---:|---:|
| Earlier | 24,806 | 8,828 | 472 |
| Laid | 185,714 | 80,960 | 15,468 |
| Slip | 185,294 | 80,720 | 15,422 |
| Tear | 184,750 | 80,416 | 15,370 |
| Both | 184,330 | 80,176 | 15,324 |

The three authored levels are read back from the mesh descriptions.
Nanite remains on. These counts do not measure triangles drawn at any
given camera. The intact package is about 10 MB. Capture runs use a
60 fps cap and differing background load. Measure cost in a cooked
build. Prototype a far material with baked courses and retain geometry
at silhouettes, ridge and broken edges before duplicating this roof.
The original barn has eight slots, no simple hulls and 8/8/6 sections.
All four versions preserve that arrangement. The crest drops 3 mm.

The import reports a naming warning, deprecated subsystem construction
and degenerate tangents. [Source audit](pantile_uv.py) finds no collapsed
clay texture triangles at full precision. A simulated float16 conversion
collapses 56,202 of 176,000 on UV0 at LOD0 and 38,716 on UV1. Several
inherited surfaces have collapsed UVs even at source precision. Check
actual mesh settings, the cooked result and grazing light. The source
experiment alone cannot establish the cause of each Unreal warning.

## Rebuild privately

Start with the checked Boards project. Use the matching 5.8 runtime.
Run one editor job at a time using the shared lock. Keep game assets,
maps, scripts, generated reports and media in the private checkout.

```powershell
$art='tools/art/court'
$blender='D:/Contention/tools/blender-5.3.0-windows-x64/blender.exe'
python "$art/pantile_project.py" --copy
python "$art/pantile_export.py"
python "$art/pantile_row.py"
& $blender --background --factory-startup --disable-autoexec --python-exit-code 1 -t 5 --python "$art/pantile_studio.py" --
& "$art/pantile.ps1" -Mode Control
& "$art/pantile.ps1" -Mode Import
foreach ($mode in 'Laid','Both','Slip','Tear') { & "$art/pantile.ps1" -Mode $mode }
& "$art/pantile_read.ps1"
python "$art/pantile_bundle.py"
python "$art/gallery.py"
```

[Validation](pantile_check.py) checks 21 poses per run, the original
barn and four alternatives, other meshes, map, simulation hash, light,
camera return, the separate shop and each projected location. At
40 and 90 m it counts pixels with an absolute channel change above 22.
At 150 m the edges differ even away from the changed tiles. It reports
the same raw metric separately and tests for exposed backing with
mean RGB darkening above 42. This is a visibility check only. A moving
camera and normal streaming still need checking.

The [private archive](pantile_bundle.py) under
`Saved/Court/Field/Pantile/barn_roof.zip` contains four alternatives,
the roof material, three texture packages, twelve GLBs, one mask and
a manifest. Use the checked Boards project or match the listed slot
prerequisites. Overlay exactly one state's Content directory in a
closed disposable project. All four use the same game package name.
Reopening the intact project checks the material reference graph.
The shared game stays untouched. Luke's acceptance is open.
