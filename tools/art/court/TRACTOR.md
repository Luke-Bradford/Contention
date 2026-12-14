# Three tractors

Choose **Vehicles → Three tractors → Compare** on the [visual overview](PROOF.md). **Together** shows three copies from one camera. **Toolbox**
shows the blue example up close. **Identical** uses the red mesh at
all three positions. **By vehicle** varies the fittings and finish with
the positions, sky and cameras held still. This scene is in Blender.

Choose **Farm tractor** on the same page to see the red model next to
the [covered trailer](TRAILERS.md) in a private copy of Unreal Battle.
**Compare** switches back to the original tractor on the same plot.
**Tractor details** shows the glass, steps, wheels, roof and grille.
**Tractor at height** covers the 40, 90 and 150 m game cameras.
The shared checkout still has its original mesh.

## Choices for each copy

Each address has a fixed ID. The [selector](tractor_kit.py) combines
the ID and each choice separately with the existing art hash. That
keeps the paint the same if a beacon is added or a vehicle disappears
elsewhere. The wear setting influences the enamel pigment and ground
film. A repair puts a lighter, mismatched lid on the engine bay.
The [cab](tractor_cab.py) includes separate options for the vent,
beacon and box. The [frame](tractor_body.py) takes a row of weights
or a smaller bumper. The body, tyres and seating stay the same size.

| Example | Panels | Roof | Other fittings |
|---|---|---|---|
| Farm | Faded red, replacement bonnet | Ivory with amber beacon | Cast weights |
| Second yard | Blue | Blue with raised hatch | Toolbox and weights |
| Third yard | Green, replacement bonnet | Grey | Short bumper |

Only the farm ID exists in Battle. The two other IDs are examples
for the [lineup](tractor_row.py). Colours are from a limited local
palette. The lineup uses procedural wear and local CC0 surfaces under
a Poly Haven overcast sky. Unreal has a separate material and wear
bake. The two environments do not give equivalent photometric results.

For the engine, choose the finish once from a persistent vehicle ID.
Store the resolved options with a version so later palette edits
cannot change an existing vehicle. Keep that identity through movement,
save, reload, changes of detail and damage. A moving vehicle cannot
use its current position as its identity. Choose permitted attachment
sets and keep the geometry consistent with the available footprint.
A nearby duplicate can share some details. Avoid matching every
prominent detail, as in [Nine houses](BANK.md).

## Battle evidence

The [trial](tractor_project.py) is an independent copy of the signed
two-trailer project. The farm prop occupies the 4 m square centred
at (218, 388). The current dressing seed 244 gives the feature hash
4236718435. The prop faces south. Only the existing tractor slot and
its private materials change. The terrain, props, units, scenario,
game DLL and map packages stay the same. No game state is read from
the mesh. This parked model has no baked collision hull or animation.

The [exporter](tractor_export.py) lays the three bodies out temporarily
for a single 1,536 pixel square wear, dirt and occlusion texture. It
then returns each body to the same pivot and verifies its FBX, vertex
colours, metric and wear coordinates. All three levels have enamel,
trim and glazing sections. The [import](tractor_import.py) enables
instanced materials and binds the three meshes to one Unreal asset.
The high, middle and far levels contain 31,284, 8,680 and 1,956
triangles respectively. The lowest points under the four wheels
extend 10.59 to 11 mm into the mapped level yard after the prop sink.
That is a static vertex check. The actual level selected in each
frame and visual transitions in motion need a runtime check.

The [frame checks](tractor_check.py) compare 22 pairs. Twenty are visible.
One returns to the front camera after viewing the shop, and one checks
the distant shop for unrelated changes. Both runs use 1920 × 1080,
preset 2 and 100% scale, seed 1, data hash `0577f7201ec6d7eb` and
tick 1,200 hash `74c59d1b4c411375`. They report 45 dressed props and
197 fence panels. The unrelated crown fade material is absent in this
private level. Both runs keep solid tree crowns.

In the overcast run, 9,238, 2,140 and 823 pixels in the projected
vehicle box changed by more than 22 levels in at least one RGB channel
at 40, 90 and 150 m. The same counts in low sun at 40 and 90 m were
11,853 and 2,881. The box includes shadows. These checks locate a
visible change. They do not measure quality. The distant shop showed
1,070 changed pixels across the frame. The larger mean absolute
difference on returning to the same front view was 3.15 levels on
a 0–255 scale, using the largest channel difference per pixel.

In the 40 m view the roof and cab stand out. The straight ground
tracks miss the parked vehicles, the barn boards repeat and the two
spare tyres stand upright on their own. Address these across the
yard. The control and trial sweeps averaged 30.0 and 25.5 fps under
a 60 fps limit. Startup time, shader work and other machine load
differed. Run matched, warm uncapped passes before drawing a conclusion
about cost.

## Reproduction

Run from the main checkout on the art machine. Start with the signed
[trailer project](TRAILERS.md). Skip the first Python command if
`Saved/Court/Field/Tractor/copy.json` already exists. Run each command
in order and check its exit code. The Unreal scripts use the existing
quiet capture lock.

```powershell
$art='tools/art/court'
$blender='D:/Contention/tools/blender-5.3.0-windows-x64/blender.exe'
python "$art/tractor_project.py" --copy
& "$art/tractor.ps1" -Mode Control
& $blender --background --factory-startup --disable-autoexec --python-exit-code 1 -t 6 --python "$art/tractor_export.py" --
& $blender --background --factory-startup --disable-autoexec --python-exit-code 1 -t 6 --python "$art/tractor_row.py" --
& "$art/tractor.ps1" -Mode Import
& "$art/tractor_read.ps1"
& "$art/tractor.ps1" -Mode Tractor
python "$art/tractor_bundle.py"
python -m unittest discover -s tools/art/court
```

The [registry check](tractor_registry.py) reopens the saved model and
follows all referenced project packages. A reimport initially retained
an old wear texture as an extra dependency. The [enamel material name](tractor_slots.py)
now includes the wear texture digest. The [bundle](tractor_bundle.py)
rejects extra packages and excludes the rest of the level. The mesh
editor subsystem constructor emits an Unreal deprecation warning in
the commandlet. The source art uses original geometry and local CC0
Metal064 and Concrete034. The comparison ground uses Ground108.

Keep captures, Blender files and Unreal packages private. Review the
angular mirrors, bright hub plates, uniform dust on the sidewalls and
the isolated upright spare tyre in the yard. Verify the moving camera,
material cost, cooked result and persistence with Claude before reuse.
A wider rollout needs Luke’s review.
