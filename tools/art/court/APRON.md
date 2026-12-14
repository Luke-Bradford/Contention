# A worked farmyard

Open **Village → Farmyard → Compare** on the [visual overview](PROOF.md).
Look from the gate towards the barn, then from the 40, 90 and 150 m
game cameras. Choose **Wheel tracks** to inspect the ground below the
tractor and the trailer. **Spare wheels** compares the two pieces of
yard clutter either side of the trailer. Start with **Together**, then
choose **Fitted** and **Bare** for each tyre up close.

## Variation at three scales

- The [survey](apron_survey.py) locates three buildings and their
  entrances, the gate, a planted plot and both parked vehicles. Each
  path has a destination. The [curves](apron_routes.py) meet the rear
  and front axles separately and bend into the trailer's parking space.
  A lighter footpath leads to the farmhouse.
- [Ground fields](apron_press.py) vary gravel, moisture and wear at
  several scales across the full site. A 4,096 square normal map adds
  wheel marks, uneven aggregate and pressed earth. A 2,048 square
  control texture blends two local CC0 scans. Deepest hollows get a
  smoother surface. No surface heights in gameplay change.
- The [model](apron_kit.py) includes flints, straw and small winter
  weeds concentrated at the foot of the barn. Both spares share a mesh.
  A fixed choice in the [material](apron_import.py) keeps or hides the
  metal dish, with a small change in rubber colour. The choice uses
  the world position of the instance pivot, suitable for fixed dressing
  on this map. Moving props need a persistent ID, as in the
  [three tractor study](TRACTOR.md).

## Barn timber

Choose **Village → Barn timber → Compare** to hold the worked yard
still while inspecting the weathered cladding. The [UV check](barn_boards.py)
reads the actual timber triangles along the north side of the run-20
barn from the GLB files. All four source detail levels place 18.705
horizontal repeats over 26 metres, with eight planks per repeat. That
explains the repeated patches of flaking paint across the long wall.
The second texture coordinate set is separate and follows the building.

The [timber material](boards_import.py) keeps the groove locations on
those 173.75 mm boards. It chooses a different strip of wood, offset
along the grain and degree of fading from the board number and wall
orientation. The mapped stains and moss stay on the building. A local
CC0 scan of Wood098 adds finer grain. The material changes only the
timber instance for this barn, including the doors and their trim.
Other buildings, openings, brickwork and the roof are unchanged.
Identical copies of the entire building would still need their own
stable ID or material seed.

## Limits

The ground is one decorative mesh over the existing surface, following
the same corner heights. Its lower faces sit 4 mm above the terrain.
The planted corner is excluded. It has no collision and does not receive
decals. That hides the old straight ruts but could hide gameplay marks too.
The new tracks are static. They cannot follow a moving vehicle. A shared
version would need to blend into the terrain material or separate
permanent and live decals. Test the moving camera, debris, shadows,
contact at the edges, cost, material cooking and distance detail before
considering another site.

## Evidence and review

Both yard comparisons use the same signed tractor scene, copied into
two independent projects with a matching editor build. The runtime
came from the engineering checkout at c6ada1b with three local VFX
edits present when copied. The build ID, binary hashes and changed
filenames are in `Saved/Court/Field/Apron/runtime.json`. The timber
trial starts with a copy of the worked yard.

The [yard checks](apron_check.py) cover 23 matched views, including 21
on the page. The other two check a return to the barn and the shop.
Both logs report the same six tyre placements, 9,132 pieces of dressing,
45 props, 197 fence panels and tick 1,200 hash `74c59d1b4c411375`.
The [timber check](boards_check.py) uses the same 23 camera moves,
including the time between them. Nine views are on the page. A shorter
run changed the trees in the distant shop view. With the original timing,
926 of 2,073,600 pixels there differed by more than 22 in an RGB channel.
The same test on the close barn view counted 508,803 changed pixels.
Both trials still need a cooked and moving-camera review. The capped
off-screen captures do not establish frame cost.

The yard mesh has 21,415 triangles including straw, herbs and stones.
Each spare has 6,544 at a single detail level. There are 1,258 ground
vertices, checked against the mapped heights before and after export.

The first trial used the component pivot. Both centres appeared fitted.
Using the individual instance transform gives a rim by the barn and a
bare casing nearer the gate. The checker now tests the corresponding
pixels in both close views. The second pass darkens the earth and softens
the edge of the gravel. The gate view still shows a facet in the nearest
reflection, blunt grass edges and a tractor with very simple wheels at
that distance. Check the hard edge of the wall, tidy roof patches and
the brickwork below the timber next.

## Reproduction

Use the [signed tractor trial](TRACTOR.md) on the art machine. The
[runtime script](apron_runtime.py) creates a second reference and
pins a matching pair of game builds. Skip that step with an intact
matching pair. Recheck the runtime against the reviewed game commit
if the engineering worktree has moved on. Each Unreal command uses
the shared editor lock and runs off screen. Run these from the main
checkout in order, checking the result of each step.

```powershell
$art='tools/art/court'
$blender='D:/Contention/tools/blender-5.3.0-windows-x64/blender.exe'
python "$art/apron_runtime.py" .claude/worktrees/unreal-819 D:/UE/5.8
python "$art/apron_press.py"
& $blender --background --factory-startup --disable-autoexec --python-exit-code 1 -t 6 --python "$art/apron_export.py" --
& "$art/apron.ps1" -Mode Control
& "$art/apron.ps1" -Mode Import
& "$art/apron.ps1" -Mode Apron
& "$art/apron_read.ps1"
python "$art/apron_bundle.py"
python "$art/barn_boards.py"
python "$art/boards_project.py" --copy
& "$art/boards.ps1" -Mode Import
& "$art/boards.ps1" -Mode Boards
& "$art/boards_read.ps1"
python "$art/boards_bundle.py"
python -m unittest discover -s tools/art/court
```

The yard import uses the same deprecated UE editor subsystem constructor
as the tractor commandlet. Recheck it before an Unreal upgrade. The
[material archive](boards_bundle.py) contains the references for the
new timber separately.

Keep the map, assets, private review media and build products under
`Saved`. The timber comparison uses a separate copy under
`Saved/Court/Field/Boards`. The [yard archive](apron_bundle.py) uses the original Blender meshes,
exports, surface data and the Unreal packages referenced by the two
models. The readback excludes unrelated assets, the map and game code.
The source scans are local ambientCG Ground106, Gravel043 and Metal064
under CC0. No external asset downloads are needed.
