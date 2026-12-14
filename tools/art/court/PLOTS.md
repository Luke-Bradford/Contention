# Nine unequal village plots

Open **Saved/Art/index.html → Village → Nine houses → Compare**.
**All nine** shows the rooflines and plot widths. **Along the street**
looks at the cottage with the long wall and garden seat. **At the gate**
looks between that house and the green door. The comparison holds the
winter lighting, render settings and cameras fixed across all three views.
The baseline uses three finishes in rotation, nine tall houses and equal
street widths. The current pictures combine form, placement, paint and
garden changes. Use **Cottages and houses** to isolate building height.

These are Blender studies of an alternative village layout. Battle still
uses its existing parcels and fronts. The [original nine houses](BANK.md)
supply the facade, fixings, chimneys, render and tile finishes. The same
four houses have a lower roof. The entrance moves with the shell.

## Repetition without colour

The [address test](test_repeat_variation.py) checks the nine base
assignments before changing plot widths, height or orientation. All
nine have different combinations of entry canopy, flue position and
dormer presence. Seven wall colour families cover the nine plots.
The two Straw houses at 31 and 35 and the two Madder houses at 34
and 38 each use different shutter and planter arrangements within
their pair. Contiguous houses use different weathering sources.
The source street assigned weather 17 to both Straw houses. Changing
strength left identical patches. The current nine use separate local
fields and different offsets on the tileable plaster as described below.

Across 4,096 generated address records the same rules produce 1,641
distinct combinations when counting only canopy, flue position,
dormer presence and width, attic boarding, skylights, shutters and
planters. This counts settings. The test does not render that many
houses. The critical check is whether neighbours are recognisable
in silhouette from the intended play height.

## Same porch

Open **Village → Same porch** for all four entrances together.
Switch between **Repeated** and **By address** to see the fittings
and weathering change. **Compare** pairs both versions of each house.
Select a picture to enlarge that address. **All four** returns to the set.
Each pair uses the same house, camera position relative to
the door, lighting, paint, garden and geometry of the main building.
The four baseline views share a red letterbox under the same canopy.
The revised houses share the awning mesh. A separate letterbox mesh
appears in green, blue and red, at different positions with individual
numbers. No. 37 leaves it out. At No. 37 compare the loss of render
below the left sill. At Nos. 31 and 35 check the wall grain between
the door and window. **One house, three plots** shows an earlier,
wider study of three copies standing next to one another.

[The fittings](street_fittings.py) use separate draws for placement,
paint and plaster texture coordinates. [The scene](street_lime.py)
splits the four letterbox parts from the source porch once. It keeps
one mesh for the five full-height buildings, one for the four cottages,
one for the four metal awnings and one for the three fitted letterboxes.
The three number labels are separate text objects. The original
source scene stays intact. Only the six repeating plaster inputs
move together. This keeps normal, roughness and colour detail aligned.
Courses of brick, the door and the actual weather charts stay fixed.

[Weathering](street_weather.py) bakes separate rain and plaster loss
patterns for each address, using the existing wall and drain survey.
The cottage has no rear wing or upstairs rooms. Its attic moves down
2.41 m. Its charts remap the shorter facade back to the original UVs.
The removed storey repeats a narrow strip at the cut to protect
texture filtering. The nine front wall pairs have nine different
rain hashes and nine different coat hashes. [The tests](test_street_weather.py)
also check two addresses with the shell held constant. They verify
the opening list, clearance at the door, the texture seam, independence
from repainting and the local camera.

[The frame check](street_show.py) also samples 364 × 397 pixels of bare
plaster between the window and the letterbox at x 576–939, y 176–572
in each 1920 × 1080 pair. At No. 35, 22.4% of these pixels changed by
more than 12 levels in at least one colour channel. In the shade at
No. 31 the same figure was 2.6%. The effect in shadow is subtle.
This excludes the fitting itself. The sidewalk edge, similar pots,
upper storeys and clean roof planes still give away the repeated shell.

The previous three pairs used 4,096 × 2,048 texels per map. Nine
2,048 × 1,024 pairs need 75% of that texel count at the top level.
This measures only the two sets of fields. For larger streets test a
small shared set of repair and leak patterns, local offsets and
optional fittings in Battle with
Claude. Preserve real drainage, opening IDs, damage states, attachment
support and the installed game's placement IDs. A new seed per frame
would cause visible changes as the player moves.

## Which buildings need the variation

All three [private Battle runs](DRIVER.md) logged 15 intact buildings.
Thirteen used authored models, including all seven houses. Only the two
field barns were procedural. [The map renderer](../../../Source/Contention/Private/ContentionMapView.cpp)
draws the authored model before it reaches the generated wall tint.
The [procedural house](../../../Source/Contention/Private/ContentionBuildingMesh.cpp)
already cycles five tints and two roof materials by list position.
[House finishes](PATINA.md) now carries one address record across five
authored damage states in private Battle. The next check needs the
same treatment on the generated replacement. Verify against a reordered
building list and a live save with Claude.

## Fitting houses to land

The [street plan](street_lots.py) gives each address an explicit boundary,
door position, orientation and fence line. The nine plots have varying
widths from 10.8 to 19.6 metres. The two 90° turns are at 31 and 36.
Both have a side entrance with a return path. The shorter shell is about
13.9 metres long including the overhang. It would overlap a neighbour's
land if turned in the original 12.5 metre plots.

The [assembly](street_assemble.py) moves the house, trim and furniture
as one group. Garden paths, fences, pots, plants and hedges fit the new
boundaries. The [winter planting and seat](street_border.py) reuse
the self-built [Battle garden kit](FRONTAGE.md). Blender saved and
reopened the scene. The smallest lateral clearance measured on visible
house objects was 0.88 m at number 33. This is a check on the bounds
of the house parts. Plants, gate access, sight lines and vehicle clearance
need checking in the game. The same gables, upper window spacing, dark
glazing, plain verges and regular road edge remain conspicuous.

For gameplay, the map must own the new plots, floor counts, doorways and
orientations. Keep their local opening locations and damage IDs together.
Random paint, grime and planting can then use the saved address. Claude
owns those runtime changes. Luke's review is pending.

## Rebuild locally

Start with the signed [nine-house source](BANK.md#rebuild) and its Eaves
scene. The six-thread, CPU-only render writes under
`Saved/Court/Field/Rose/Row/Bank/Plots`. The page update checks the
new and original files before replacing the existing Nine houses entry.

```powershell
$art='tools/art/court'
$blender='D:/Contention/tools/blender-5.3.0-windows-x64/blender.exe'
& $blender --background --factory-startup --disable-autoexec --python-exit-code 1 -t 6 --python "$art/street_assemble.py" -- Row Approach Gate
if ($LASTEXITCODE) {throw 'Check the street'}
python "$art/street_check.py"
```

For the current street, keep the original layout and run the following
after it. For a changed layout, run the new bake and captures before
republishing. [The final check](street_show.py) refuses mixed inputs.

```powershell
python "$art/street_weather.py"
& $blender --background --factory-startup --disable-autoexec --python-exit-code 1 -t 8 --python "$art/street_lime.py" -- 35 37 31 39 Gate Approach Row
if ($LASTEXITCODE) {throw 'Check the nine addresses'}
& $blender --background --factory-startup --disable-autoexec --python-exit-code 1 -t 8 --python "$art/street_lime.py" -- control 35 37 31 39
if ($LASTEXITCODE) {throw 'Check the controls'}
python "$art/street_show.py"
```
