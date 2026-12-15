# Mill Lane, Brodek Vale · #916

Use one 150 × 150 m patch to judge how close the village gets to the
photographs. The two village views use the #915 aim points, pitch and
heights. Lighting, renderer and exposure differ. The extra gable view
matches the earlier Blender plot study and has no Battle counterpart.

Open the private `Saved/Court/Organic/MillLane/index.html` locally.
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
  shutters and downpipe. The lawn and paving still look too uniform.

## Rebuild on the art machine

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
gallery in #936 picks up the three frames from MillLane after the page
exists and the gallery is rebuilt.

## Scope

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
