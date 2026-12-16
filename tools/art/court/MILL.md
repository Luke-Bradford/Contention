# Mill Lane, Brodek Vale · #916

Use one 150 × 150 m patch to judge how close the village gets to the
photographs. The two village views use the #915 aim points, pitch and
heights, retained in #933. Lighting, renderer and exposure differ. The extra gable view
matches the earlier Blender plot study and has no Battle counterpart.

Open the private `Saved/Court/Organic/MillParish/index.html` on the art machine.
The gallery in #936 lists only the latest complete set. Earlier
studies remain available on disk for the comparison slider.
Choose the earlier Blender study or original Battle shot, then drag the
divider. The reference photos retain the authors and licence links from
the private archive. Compare grouping and scale across villages. These
are different sites, seasons and lenses.

- At 40 m follow the ruts from the ditch to the asphalt, then the ground
  contact under the hedge, shop and shelter. Look for hard changes in
  gravel, grass coming through the entrance and detached objects.
- At 150 m look for repeated tree crowns and regularly spaced buildings.
  The straight churchyard edge and areas beyond the patch still need work.
- At the west gable inspect the individual tile rows, plaster streaks,
  shutters and downpipe. Check the lawn, paving ends and the route to the drive.

## Rebuild the original comparison on the art machine

Run from the checkout root with Blender 5.3 and Python with NumPy.
Point the variables at local private files. The source scene is the
original #925 study, with `StreetPass/maps/brodek_vale/map.json` beneath
the scene directory. The script checks the scene digest in `mill_site.json`,
the map against `vale_study.json` and the five existing ambientCG colour
images against `mill_scans.json`. Each scan sits under
`<scans>/<id>/<id>_2K-JPG_Color.jpg`. No downloads or purchases are needed.

```powershell
$organic = 'Saved/Court/Organic'
$out = "$organic/MillLane"
$scans = 'D:/Contention/tools/cc0/ambientcg'
$battle = 'D:/Contention/work/915/a'
$refs = 'D:/Contention/work/house-bench/refs'
$blender = 'D:/Contention/tools/blender-5.3.0-windows-x64/blender.exe'
& $blender -b -t 10 --factory-startup "$organic/ValeOrganic.blend" --python-exit-code 1 -P tools/art/court/mill_stage.py -- $out $scans
if ($LASTEXITCODE -ne 0) { throw 'Render failed' }
python tools/art/court/mill_review.py $out $battle $refs
python -m unittest discover tools/art/court -p "test_mill*.py"
```

Use a fresh child of the same private Organic directory for a repeat
render. The full study uses 1920 × 1080 and 36 samples. Append `--draft`
to the Blender command for 1440 × 810 and 10 samples. The comparison
requires the earlier frames in `matched/buildings` and `buildings-full`
under Organic, the two #915 PNGs, and the reference photos and
`credits.json`. It links to the files on that machine. The separate
gallery in #936 uses the first complete published release in its priority list.

## Rebuild the terrain pass

Keep the previous MillLane frames for the before views. The terrain
study uses the same cameras, scene, sun and exposure. It also needs
three CC0 displacement maps from the same ambientCG sets, identified by
`mill_displacements.json`. From the checkout root with the variables above
and a fresh destination, run the following commands.

```powershell
$out = "$organic/MillTerrain"
$battle = 'D:/Contention/work/933/after'
& $blender -b -t 10 --factory-startup "$organic/ValeOrganic.blend" --python-exit-code 1 -P tools/art/court/mill_stage.py -- $out $scans --terrain
if ($LASTEXITCODE -ne 0) { throw 'Terrain render failed' }
python tools/art/court/mill_review.py $out $battle $refs --terrain
if ($LASTEXITCODE -ne 0) { throw 'Terrain review failed' }
```

The terrain flag selects the #933 label. Use the #933 after directory
for that command. Open the new private page directly or rebuild the main
gallery in the separate art checkout. The slider starts fully on the
new frame. Selecting Unreal reveals the Battle comparison for the two
village views. The third camera has a previous Blender view only.

The grade starts with the metre grid from the preceding study.
Within the 150 m square, six intervals per metre resolve wheel depressions,
banks and planting rows. A continuous sampling function seats the new
grass and detail meshes. The colour and soil masks sample at 12 points
per metre, taper into the old ground and also shade the gravel entrance.
The old path ribbons and turning discs inside the study no longer draw
over the new trails. Compare the arc into the shop, churchyard grass,
furrows and wheel marks beside the hedge. At the southern boundary the
track still transitions to the previous map surface.

## Late autumn and object inspection

Keep the MillTerrain frames. With the same original scene, inputs and
variables as above, use a fresh output directory. The extra CC0 files
and licences are listed in `mill_autumn_inputs.json`. The sky is under
`<scans>/../polyhaven/hdri/overcast_soil_puresky/`.

```powershell
$out = "$organic/MillAutumn"
$battle = 'D:/Contention/work/934/after'
& $blender -b -t 10 --factory-startup "$organic/ValeOrganic.blend" --python-exit-code 1 -P tools/art/court/mill_stage.py -- $out $scans --autumn
if ($LASTEXITCODE -ne 0) { throw 'Autumn render failed' }
python tools/art/court/mill_review.py $out $battle $refs --autumn
if ($LASTEXITCODE -ne 0) { throw 'Autumn review failed' }
```

The autumn option includes the fine terrain. The mood comes from the Vale
dressing record. Wetness and light are artistic approximations. The late
autumn tree library covers only the four species in this patch and its
margin. Individual mapped trees have bare crowns. Mapped hedges retain
ivy and privet over woody stems. Lower rails and ground cover are dressing.
The solid shelter at (521, 508) and the delivery trailer at (548, 491)
have separate meshes with map IDs. Cars, garages and the coop also keep
their own identities. Matching them to damage in Battle requires an engine
binding. The study itself renders only their intact state.

Choose **Inspect game objects**, then click a base or use the list. White
outlines pick out one 2 m cell. Map features, terrain and trees come from
the intact survey. The 76 by 76 cells include a metre beyond each edge.
Coloured outlines project cell corners onto the Blender ground using the
saved camera matrix for each frame. They can fall behind walls and roofs.
The review checks the map and frame digests against `camera_grid.json`.
Keep that file with the private pictures.

Sight and cover use the data tables. Impact labels use the same initial
prop aliases as ContentionVfx::SurfaceAt. The study cannot predict a shot,
show active damage, or confirm which effects have been imported. Building
garrisons, smoke, proximity, elevation and damaged cells need a Battle check.

## Churchyard, ground and a night lighting comparison

Keep MillAutumn for the previous daytime views and use the CC0 inputs
already listed above. No extra scans or purchases are needed.

```powershell
$out = "$organic/MillParish"
$battle = 'D:/Contention/work/934/after'
& $blender -b -t 20 --factory-startup "$organic/ValeOrganic.blend" --python-exit-code 1 -P tools/art/court/mill_stage.py -- $out $scans --parish
if ($LASTEXITCODE -ne 0) { throw 'Churchyard render failed' }
python tools/art/court/mill_review.py $out $battle $refs --parish
if ($LASTEXITCODE -ne 0) { throw 'Churchyard review failed' }
```

The parish option includes the autumn pass and replaces its grass colour
with a continuous field. It uses a second projection of each ground scan.
The lawn, ditch, cultivated ground and small beds have different planting.
The wall follows the five runs of wall_churchyard and keeps the gate open.
It has a damp footing, limewashed face and individually pitched coping
tiles. This wall is a single offline mesh. Battle still needs its own
damaged wall sections.

The two village cameras have three lighting choices. Day compares the
new result with MillAutumn or #934. At night the slider compares the
lights-on and lights-off pictures at identical exposure. The lights are
four lamp arms, selected windows and porch pools. These are fixed looks
with an assumed amount of moonlight, independent of gameplay. The gable
remains a daylight detail view. Keep all three 1920 × 1080 day pictures,
the four 1440 × 810 night pictures and camera_grid.json together. The
inspector checks the night hashes and matrices before reusing the day
ground projection. The reference photos remain daylight references.

## Scope of the original study

The scene changes in memory. The ditch and banks taper to zero towards
the main road. Soil, gravel and moisture follow the wheel paths. Six
pairs of branch and leaf meshes are instanced for the planting study.
The shop, greenhouse, roadside furniture, parked car detailing and
surface paint explore scale and use. The west gable has its own geometry.
Street material and lighting changes can be visible beyond the patch.

All outputs are private. No simulation data or export package changes.
The foliage and verge density are for offline comparison only. The
engine team needs to measure frame time and check the same views in
Battle before adopting a treatment. Keep #933–935 and #941 independent.
