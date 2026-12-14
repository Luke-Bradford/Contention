# Nine houses on one street

The [current layout](PLOTS.md) uses the cottages and the address finishes
on unequal land. This note describes the two earlier source sets. In **Three on repeat**,
the three [Mill Lane](LANE.md) finishes and their fittings repeat every
third house. **By address** gives nine households separate choices.
The two sets share the same structural mesh, positions, road, gardens,
winter light and cameras. The comparison holds the larger setting still
to isolate the changes on the houses.

- **Along the street** looks across the first gardens. Compare the upper
  window, the dormer and the shelter over the nearest green door.
- **All nine** shows the length of the street, the colours of the tiles,
  chimney positions and roof windows. Several runs of similar ridges
  remain. A row this regular would suit a planned estate. Mix different
  profiles and setbacks when dressing a whole village.
- **At the gate** is an eye-level view behind the fence at number 37.
  Look at the paint, door fittings, wood grain and damp staining.

This is a fictional street in Blender. **Gardens in Battle** in the
same menu returns to the two actual house locations on the private map.
The buildings, sight lines and simulation in the shared game are unchanged.

## Cottages and houses

Select **Cottages and houses → Compare → All nine** to see the roofline.
**At the porch** shows number 36 from the road. Compare the unchanged
door, step and garden with the height of the ridge. **At the gate** looks
back from the next garden.

The [ridge choice](eaves_check.py) uses the same neighbour rule as the
paint. Addresses 31, 33, 36 and 39 share a [shorter shell](eaves.py).
The ground floor keeps its doors and windows. The loft, roof lights,
dormers, chimneys and verge boards move down 2.41 m. The rear wing,
upper windows and their fittings leave the assembly. The full-height
houses keep their original mesh. Each cottage has eleven glazed openings.
The readback checks the opening list, upper fittings, chimney contact,
timber and dormer attachment. All four pairs use the same cameras, winter
light, paint, roof finishes, gardens, sampling and layout on both sides.

This changes the floor count and footprint. For Battle, allocate the
matching type in the authored map before placing windows, collision,
navigation or damage regions. A decorative choice like a coat of paint
can safely be made independently of the simulated size. Preserve each
resolved choice with its address when the palette changes. Different
street bearings and more entrance layouts are still needed.

## Choosing parts

A [plot](bank_plots.py) has a fixed street ID and cadastral number. A
different seed controls each of the major choices. Wall colour, tile,
joinery, wear, rooms, shutters, flower boxes, canopy, chimney and loft
can vary without replacing the shell. The nine plots have seven families
of limewash, three entrance treatments, four dormers and three boarded
gables. A house can have both additions. The two new [roof pieces](bank_roof.py)
sit on the surveyed roof and west gable. The boarding leaves space around
the attic opening. The dormer replaces the roof lights on its slope.

For paint, the choice at each address must differ from the two lots on
either side. For tile family, entrance, weather map and stack position,
it must differ from the next lot on either side. To settle ties, a
permanent priority per address and feature decides who chooses first.
Only choices of higher priority count, so the choice for an empty or
destroyed lot can be reproduced without drawing it. This works for
consecutive numbers on a straight frontage. Real maps need an explicit
neighbour list or a resolved layout for bends, corners and irregular
sites. Keep a resolved record when the catalogue changes.

The [scene](bank_views.py) reads the signed three-house source. Both
collections share one shell and one [chimney assembly](bank_set.py).
The chimney moves parallel to the ridge with its cap and flashing.
The lift follows the bow of the existing roof. Material overrides share
three sets of rain and coating masks. Repeating marks under sills and
the same upper windows are still visible. No per-frame draw is involved
in choosing a house. The gardens use [existing components](lane_garden.py)
picked for the intact address, with the same paths and pots in both sets.

## Checks and limits

The [readback](bank_readback.py) opens the saved file, checks the shared
data and placement of all 18 instances, and tests the chimney against
the roof. It checks that the new boards and dormer pieces meet the house
or an attached part before the edge bevel. There are 439 such pieces
across six houses. This does not test hidden faces or weather sealing.
The [opening check](bank_slots.py) matches the six west window boxes and
five shutter pairs to the surveyed window centres using their actual
transforms. All eleven meet the shell. It unlinks each instance alone,
then all eleven cumulatively, and verifies the remaining object transforms,
mesh links and material assignments. It restores them in memory, reorders
the collection and reopens the original file. The record in `openings.json`
contains the resolved choices, local offsets and stable IDs such as
`study/bank/39/W/52/box`. This tests the scene and its authored parts.
Live removal, damage, save and reload in Battle still need engine work.

[Frame checks](bank_check.py) compare the full-resolution pairs, camera
positions, hashes, door alignments and lot records. [Tests](test_bank.py)
cover reordering, incomplete streets, independent repainting, 1,024
addresses on two sample streets and the fitted garden parts.

The study does not measure runtime cost. A shared shell reduces duplicate
geometry, but the distinct material overrides and small pieces still need
a draw and memory budget in Unreal. Check appearance at 40, 90 and 150 m,
the shadow under a moved stack, roof joins, bright dormer caps, repeated
hedges, the straight road verge and opening IDs after damage before reuse.
See the [production list](PRODUCTION.md).

## Rebuild

Use the existing three-house source and the local materials and plants in
[Mill Lane](LANE.md). Work from the main checkout. Outputs stay in
`Saved/Court/Field/Rose/Row/Bank`. The private project and the map are
not needed for rendering this street.

```powershell
$art='tools/art/court'
$blender='D:/Contention/tools/blender-5.3.0-windows-x64/blender.exe'
foreach ($script in 'bank_views','bank_readback','bank_slots') {
    & $blender --background --factory-startup --disable-autoexec --python-exit-code 1 -t 8 --python "$art/$script.py" --
    if ($LASTEXITCODE) { throw $script }
}
python "$art/bank_check.py"
& $blender --background --factory-startup --disable-autoexec --python-exit-code 1 -t 6 --python "$art/eaves.py" -- Row Approach Gate
& $blender --background --factory-startup --disable-autoexec --python-exit-code 1 -t 6 --python "$art/eaves_street.py" -- capture
python -m unittest discover -s tools/art/court
```

Use the [combined gallery command](ROSE.md#rebuild) to publish the checked
pairs to the existing page.
