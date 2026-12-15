# Brodek Vale

**Saved/Art/index.html → Places** includes the current parish church,
main street, village, pond and western lane. The full 1,024 m study
remains under `Saved/Court/Field/BrodekVale`. The `Engine` subfolder
has fourteen Unreal captures. The adjacent Blender stills use the same
[cameras](vale_views.py) except for the orthographic atlas.

## Reusing Brodek

Battle selects an intact mesh by feature ID and checks its footprint.
The first trial gave each plot a new ID and a rectangular plan. All 45
silently used generated buildings. The earlier 13 Brodek assets were
present in the project. The new layout moves their surveyed polygons,
parts, construction and entrance cells together in two-metre increments.
For instance, the church keeps the west tower, 18 m nave and east chancel
within its original 30 m length. The original tower roof reached 26 m.

The [private binder](vale_models.py) duplicates intact mesh packages
under the names Battle expects and records their sources, hashes and
slot bindings in `Battle/models.json`. The church, farmhouse and
houses 2 and 3 use the earlier Run 20 runoff masks on lime render.
In the later masks, dirt forms heavy vertical bands beneath the
windows at street scale. Only private material instances changed.
The original packages remain in place. These copies are a review
workaround. A production map should
resolve more than one plot to the same model. The gallery checks the
draw log and package hashes before publishing an Unreal capture.
Per-plot damage variants remain outside this trial.

## Parish church and main street

The trial substitutes a [new stone church](vale_parish.py) for the intact
church binding. The square west tower, crenellated parapet, stepped slate
roofs and Gothic tracery follow Luke's example of an older parish church.
The survey still determines the building outline, placement and simulation.
The study has 44 existing building instances and one new church exterior.
The intact church now swaps as a single building. Matching damage states,
construction types and every opening still need review. The
[clock tower](vale_steeple.py) is retained as an earlier design option.
Its captures are archived in `Clock` alongside `OpenStreet` and `Placeholder`.

The game paints a track ribbon and wheel marks along each drive. Each
track now stops at the first cell adjoining the asphalt. A separate
built-up strip reserves the paved ground from verge planting. The
[street mesh](vale_street.py) follows the elevation triangles and adds
a worn surface, gravel margins, dropped crossings, drainage channels,
one footway, garden gates, roadside lamps and signs. The drain is a
surface detail. The new kerbs and fences have no simulation collision.
The street mesh belongs to the dedicated Vale copy of Battle.umap. Keep
other scenarios out of that copy. A shared implementation should select
this dressing by map and divide it into smaller sections for culling.

The [surface list](vale_surfaces.py) uses the local CC0 ambientCG sets
Road013A, Asphalt031, Gravel043, Concrete049, PavingStones151, Bricks113A,
Bricks108A and Wood098 with colour, normal and roughness maps. Both
renderers use the same metre-scaled UVs. The private Unreal importer
checks material slots and records the local bindings. This art study
has no performance budget approval or production LODs.

## Design

The smaller roadside holdings mark the two ends of the settlement. The
southern approach passes the orchard farm. The northern approach passes
the dairy. Both meet at the church, shop and Mill Lane. The village is
the shared middle of the level. Its buildings sit on a shoulder above
the pond. The western lane winds through smaller fields between the
woods and the mill. The east has long open views over cropped ground
with shallow rises. Judge those views in play before claiming balance.

The [plan](vale_plan.py) writes a separate `brodek_vale` map and
`valley` scenario under `Saved/Court/Field/BrodekVale/maps`. It has
45 buildings, 24 large agricultural parcels, individual gardens, three
farm courts and two outlying holdings. The heights use the maximum of
ten parabolic ridge profiles, matching the existing game format. The
[Blender terrain](vale_land.py) samples the continuous profiles every
metre. The simulation uses two-metre cells. Small differences at road
and building edges are expected. The pond surface is at local zero and
the western high ground rises to 34 m.

The 14 [Blender views](vale_render.py) use ten Run 20 GLBs from
`CONTENTION_BUILDINGS_R20` (default `D:/Contention/work/assets-r20-map01-buildings`)
with the new parish church and the measured cottage and barn from [Homes](HOMES.md). Battle uses
installed versions including later edits to some houses. Materials,
lighting, foliage, farm equipment and secondary props differ. Garden
details, fences, the dairy silos and additional shrubs are visual studies.
Check the entrances, the full
extent of the plots, shoreline, repeating roofs, woodland density and
road surface before accepting the art.

## Scenario

The new sandbox preserves the existing two rosters with starting rows
adjusted to the fields. There is no victory block, capture radius, timer
or ticket drain. The default AI does not pick a commander for such a
scenario. Current tests verify loading, connected roads, elevations and
both starts. They do not prove an AI match, a win condition or balance.
The original `greybox_01` data, control scenarios and campaign defaults
remain intact. The checked map ran for 1,200 ticks in simcli with 28
squads and 120 personnel. The private Battle project loaded the same
map, dressing and scenario files. The draw log reported 45 intact models
and 24 dressed yard props. The street layer now places the 42 grave
markers around a paved walk. The game uses winter trees
for the village. The field edges and some repeated house pairs still
look too regular. Check the thresholds on sloping sites at close range.

The intended game direction is to displace the opposing side and
account for the loss of its fortifications and resupply capacity. Those
are scenario and simulation requirements. Keep ownership circles and
ticket scoring out of the design. Open questions include what counts
as withdrawal, which built objects are still usable, how supply
availability is reported and how the AI and campaign resolve a result.
No thresholds have been assumed.

## Local reproduction

From the repository root, with the existing [ground assets](BRODEK_DEMO.md)
and the private Bracken project available, run the following in PowerShell.

```powershell
$art = "tools/art/court"
$env:CONTENTION_CC0 = "D:/Contention/tools/cc0/ambientcg"
$folder = "Saved/Court/Field/BrodekVale"
python "$art/vale_plan.py"
python "$art/test_vale.py"
simcore/build/Release/simcli.exe --data data --map-file "$folder/maps/brodek_vale/map.json" --scenario valley --ticks 1200
& 'D:/Contention/tools/blender-5.3.0-windows-x64/blender.exe' -b --factory-startup --python-exit-code 1 -P "$art/vale_render.py"
python "$art/vale_gallery.py"
node "$art/check_prototype.cjs"
```

The optional Unreal check uses merged source `cd8099d`, private copied
Bracken packages, the local ground and crown fade materials and the
installed 5.8 engine. This creates its own project under the study
folder. Keep it out of public Git.

```powershell
python "$art/vale_trial.py"
$project = (Resolve-Path "$folder/Battle/Trial/Contention.uproject").Path
& 'D:/UE/5.8/Engine/Build/BatchFiles/Build.bat' ContentionEditor Win64 Development "-Project=$project" -NoEngineChanges -WaitMutex -MaxParallelActions=8
& "$art/vale_models.ps1"
& 'D:/Contention/tools/blender-5.3.0-windows-x64/blender.exe' -b --factory-startup --python-exit-code 1 -P "$art/vale_street.py"
& "$art/vale_models.ps1" -Street
& "$art/vale_capture.ps1"
python "$art/vale_gallery.py"
node "$art/check_prototype.cjs"
```

The offscreen session uses the standard capture utility. The private copy
adds the hidden-window flag. It does not change the shared launcher.
The gallery only includes Unreal images when the capture is current.
After the private build, a local interactive inspection uses the same
map and scenario arguments.

```powershell
& 'D:/UE/5.8/Engine/Binaries/Win64/UnrealEditor.exe' $project /Game/Maps/Battle -game -windowed -ResX=1600 -ResY=900 -ContentionBattle -ContentionMap=brodek_vale -ContentionScenario=valley
```
