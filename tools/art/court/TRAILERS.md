# Trailers at the shop and the farm

Open **Saved/Art/index.html → Village → Yard trailers → Compare**. Choose
**Shop** and **Farm** to see each site with the green trailer originally
assigned to both. **Wheels and cargo** looks into the bed and under the
mudguard. **Trailers at height** pairs both sites from above. Units lists
the same three comparisons with the civilian vehicles.

The private Battle level is the [worked garden trial](ALLOTMENT.md)
with the detailed ground. The comparison keeps the original map, terrain,
buildings, props and level in place. A fresh private copy substitutes
two mesh packages in the existing dressing lookup. The captures include
other work in progress, especially the tractor and woodpile. The original
garden comparison keeps its old trailer fixed to isolate the ground change.

## What chooses a trailer

[The map view](../../../Source/Contention/Private/ContentionMapViewProps.cpp)
looks up consecutive mesh numbers from zero, uses a stable hash of the
feature ID and dressing seed to pick a slot, then
[fits the long axis](../../../Source/Contention/Private/ContentionProps.cpp)
to the plot. Both bodies point towards +X in Blender. The authored map and
dressing seed 244 give the following results on this build.

| Location | Centre in simulation metres | Plot | Hash | Slot and yaw |
|---|---|---|---:|---|
| trailer_e2 | 554, 497 | 4 × 2 m | 3615659428 | 0 at 0° |
| farm_trailer | 227, 387 | 6 × 2 m | 916633755 | 1 at 180° |

The [survey](trailer_project.py) rejects changes to those sites or a slot
mismatch. Both fit without scaling inside the 30 cm overhang allowed on
each side. The size match follows from the two current IDs and the two
slots. The engine's choice uses the hash alone. Adding another variant
or changing the seed could put the long body on a short plot. Keep that
constraint in the handoff before assigning any further sites.

## Models and finish

| Original model | Size in metres | Triangles | Details |
|---|---|---:|---|
| SM_prop_trailer_0 | 4.187 × 2.051 × 1.307 | 35,800 | One axle, low faded blue-green panels, replacement plank, bent mudguards, open crates and coiled line |
| SM_prop_trailer_1 | 5.968 × 2.409 × 2.179 | 37,014 | Tandem axles, high timber sides, weathered uprights, sagging cover, seams, rope and iron eyes |

The [chassis and wheels](trailer_kit.py) and [bodies](trailer_body.py) are
original geometry. The project supplies the [mesh helpers](saloon_kit.py).
The [export](trailer_export.py) bevels boards and exposed frames, bakes
occlusion, edge wear and dirt onto a 1024² chart in Blender, assigns linear
vertex colours and a second UV set, and reopens each FBX. The three
sections on each mesh use the private library's ambientCG CC0 Metal064,
Wood099 and Concrete034 scans. The small number plates are fictional.

[Unreal import](trailer_import.py) checks both material lists, pivot
bounds and full mesh counts. The original asset retained a collision hull
and Nanite settings on reimport. Both trial assets have no collision hulls
and Nanite disabled. The editor commandlet uses the project's existing
method of creating the mesh editor subsystem, which produces a deprecation
warning. All six materials need instanced mesh support even though only one
instance of each is present. The first draft displayed the Unreal fallback
checkerboard without that setting. The saved materials are checked on
[reopen](trailer_registry.py) and the capture rejects material warnings.

[The contact test](trailer_contact.py) samples the lowest mesh vertices
under both axles or the single axle and both support legs. It uses the
surveyed rotations, the map view's 4 cm sink and the saved gravel apron
triangles at the shop. At the farm it assumes the level urban yard and
checks ground height at four camera points. Tyres reach 7.4 to 13.6 mm
below the local surface. The shop foot reaches 4.6 mm into the gravel
and the farm foot 6 mm into the yard. This measures mesh placement.
Trailers do not have simulated suspension or detachable loads in this test.

## What the captures show

Both private runs used the same 1,024 m map, seed 1, data hash
`0577f7201ec6d7eb` and Battle tick 1,200 hash `74c59d1b4c411375`.
They logged 45 dressed props and 197 fence panels. Twenty-two matched
views are visible. Two more pairs check the shopfront and a return to
the shop trailer camera. One pixel at the shopfront differed by more
than 22 levels in any RGB channel. On return, the higher of the two mean
maximum-channel differences was 2.81 levels on the 0–255 scale.

At the game camera, the check counts changed pixels in each projected
trailer box at the same threshold. The boxes include ground and shadows.
These measurements locate a change and give no rating for visual quality.

| Camera preset | Shop | Farm |
|---|---:|---:|
| 40 m, overcast | 7,421 | 12,716 |
| 90 m, overcast | 1,926 | 3,263 |
| 150 m, overcast | 660 | 1,250 |
| 40 m, low sun | 10,007 | 17,897 |

These are 1920 × 1080 frames at 100% render scale and preset 2.
The original and revised sweeps averaged 40.9 and 48.3 fps under
a 60 fps cap. The machine's workload and shader preparation can vary.
Measure uncapped frame time over matching warmed runs before making a
performance claim. Both models still use full geometry at distance.

The close check prompted changes to the tied cover, rear reflectors,
support feet, tail lights and number plates. Inspect the sharp folds in
the lower canvas and the brightness of the new fittings under low sun.
The tractor by the barn and the uniform woodpile at the shop make the
difference in detail particularly visible. [Farm tractor](TRACTOR.md) shows the same farm after a second private
change. The woodpile remains open.

## Reproduction

Use the checked [private garden study](ALLOTMENT.md) on the art machine.
Work from the main checkout. Skip the copy command when the signed
`Saved/Court/Field/Trailers/copy.json` exists. The control is the
unchanged full garden trial. All editor runs use the shared quiet capture
lock. Run commands in order and inspect any failure before continuing.

```powershell
$art='tools/art/court'
$blender='D:/Contention/tools/blender-5.3.0-windows-x64/blender.exe'
python "$art/trailer_project.py" --copy
& "$art/trailers.ps1" -Mode Control
& $blender --background --factory-startup --disable-autoexec --python-exit-code 1 -t 6 --python "$art/trailer_export.py" --
& $blender --background --factory-startup --disable-autoexec --python-exit-code 1 -t 6 --python "$art/trailer_contact.py" --
& "$art/trailers.ps1" -Mode Import
& "$art/trailers.ps1" -Mode Trailers
& "$art/trailer_read.ps1"
python "$art/trailer_bundle.py"
python -m unittest discover -s tools/art/court
```

The [single gallery](PROOF.md) detects a signed trailer capture and
checks the [matched frames](trailer_check.py) before including them.
The [bundle](trailer_bundle.py) follows the saved meshes' Unreal
dependencies. It excludes the level, scenario, binaries and shared game data.
Read the [handoff](../../../docs/art/claude-brief.md) before choosing a
test build. Keep the archive, editable models, captures and Unreal packages
private. No wider integration or art acceptance is implied.
