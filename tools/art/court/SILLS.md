# Window planting

Open **Saved/Art/index.html → Village → Window planting → Compare**.
The upper windows on the [house beside the car](ROSE.md) have a timber
trough with trailing ivy and two pots of dormant grasses. **Porch** shows
a clay pot, an old tin and a glazed pot beside a bare sill. **Neighbours**
uses the [three copies on Mill Lane](LANE.md). **Ochre house** brings
the nearest door closer. These are Blender studies. The [private Battle
comparison](BLOOM.md) fits these arrangements to the actual house and
gives the corner house its own planting.

## Making the copies distinct

The single-house comparison is art directed. [The plants](sill_form.py)
use a stable key from the map, building and opening to shape the leaves.
The four selected opening numbers are 39, 40, 50 and 51. All other
unrelated faces stay on the original house. The sky and surface scans
come from the house and garden studies. Reusing existing scans gave the
wood, pottery and metal the same scale of wear as the porch.

For Mill Lane [the selector](sill_slots.py) chooses one to three planted
openings per house, gives each a subtle change in warmth and brightness
and leaves at least one sill clear. It checks the neighbouring plot before
placing the next group. A test looking diagonally along the street showed
why avoiding the same window alone was insufficient. The same pair of
grass pots still appeared on both sides of a gap. Prefer a different
plant where the small library allows it, then avoid matching positions.
The three houses have six objects sharing three plant meshes and a shared
house shell. No object uses a private copy of the material for its tint.

Use the complete ordered street only when first dressing empty lots.
Save the resolved choices by address. Changing a street by inserting a
lot could otherwise change its neighbours. A missing component masks its
own stored key. Never recalculate the street on damage, reload or zoom.
The tests cover 250 adjacent addresses and independent removal on 256
addresses. The placement rules apply only to the surveyed gable.
Other houses need checked supports, opening numbers and clearance.

## Distance check

[The small models](sill_distance.py) keep the same anchors, bends and
tints. The ivy uses one triangle per leaf, the grass keeps two bends
and each pot has nine sides. All three use one shared vertex colour
material in Blender. The source models have 21,809 triangles in total.
The distance set has 1,930. Sharing a material still requires measurement
of actual draw calls, shadows and foliage shading in Unreal.

[The projection check](sill_scale.py) uses the saved 1920 × 1080 Battle
game cameras for this house. Sixteen rays per pixel check coverage and
occlusion by the studio house, with camera height relative to its flat
ground. Fractions below are pixel equivalents, rounded to a tenth.

| Camera | Detailed coverage | Reduced coverage | Area covered by only one version |
|---|---:|---:|---:|
| 40 m | 607.4 | 577.6 | 72.5 |
| 90 m | 136.5 | 130.4 | 15.2 |
| 150 m | 50.6 | 48.6 | 5.3 |

The winter grass has the largest relative silhouette change. The ivy
loses fine stems. Check these during a moving transition. This geometric
test leaves out other buildings, terrain, anti-aliasing, lighting and
shadow changes. It gives no game timing or recommended switch distance.

## Unreal handoff

The [three exports](sill_export.py) use metres with the front facing
−Y. The pivot is at the wall on the centre line of the sill.
`Distance/components.json` gives each opening's origin relative to
the house and the basis for the exported component. Apply the basis
in Blender axes before converting to the engine's units and axes.
Each FBX has a separate handoff record with its bounds and slot.

The [private import](sill_import.py) uses a fresh project copied from
the [surface study](REVEAL.md). All three models share one two-sided
material and vertex colours. Automatic collision generation on the
building preset gave the ivy a hull. The separate decorative import
disables this at source. A second editor process reopened the saved
packages. The three meshes had zero simple collision shapes, 543,
1,038 and 349 triangles respectively, and 86, 18 and 43 distinct RGB
values in the exported render data. The colour counts verify variation.
Exact colour fidelity needs a rendered check. Disable collision on the
placed components as well.
The three distance packages stay in `/Game/Bench/Field/Sills/Distance`.
The fitted Battle comparison uses the full geometry. Check each distance
model at the same cameras before selecting it for a transition.

## Rebuild

Use the [house and three plots](ROSE.md) and their saved game cameras.
The output folder is `Saved/Court/Field/Rose/Sills`. The three Blender
files are `RoseSills.blend`, `RoseDistance.blend` and `SillRow.blend`.

```powershell
$blender='D:/Contention/tools/blender-5.3.0-windows-x64/blender.exe'
& $blender --background --factory-startup --disable-autoexec --python-exit-code 1 -t 10 --python tools/art/court/sill_views.py -- Sills Door Lane Ivy Grass Pots
& $blender --background --factory-startup --disable-autoexec --python-exit-code 1 -t 10 --python tools/art/court/sill_scale.py
& $blender --background --factory-startup --disable-autoexec --python-exit-code 1 -t 10 --python tools/art/court/sill_row.py -- Along Tin
& $blender --background --factory-startup --disable-autoexec --python-exit-code 1 -t 10 --python tools/art/court/sill_reopen.py
python tools/art/court/sill_check.py
& $blender --background --factory-startup --disable-autoexec --python-exit-code 1 -t 10 --python tools/art/court/sill_export.py
python tools/art/court/sill_trial.py --copy
.\tools\art\court\sill_import.ps1 -Mode Import
.\tools\art\court\sill_import.ps1 -Mode Readback
python tools/art/court/sill_trial.py
```

Use the whole gallery command in [the house guide](ROSE.md) to update
the one review page. Keep scenes and renders private.
