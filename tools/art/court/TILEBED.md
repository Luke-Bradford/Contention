# Clay courses at game distance

In the private **Saved/Art/index.html** choose **Village → Barn roof → Compare**.
**Full detail** has individually pressed tiles on the entire roof.
**Lighter roof** has overlapping strips through the middle and individual tiles
on the verges, eaves and ridge. **Fighting → Roof damage → Compare** uses
the lighter model for all four alternatives. The three-barn lineup in Blender
still shows the [original choices](PANTILE.md).

The individual colours in the bake use the same building, slope, row and
column as the original. The [course builder](tilebed_courses.py) darkens each
joint in the colour map. A second texture describes the curve of a rolled
tile. The continuous age field and two fine Concrete034 textures carry over
from the original roof. Each sheet has physical lips at the closest detail.
The technique softens the joints close up and adds two texture samples.
An initial test left a dark outline around intact tiles near possible breaks.
The current intact roof has no individual tiles at either site. Only lifted,
lost or broken tiles leave a run. This also allows a lighter intact mesh.

## Geometry

| Model | Earlier triangle counts | Revised triangle counts |
|---|---:|---:|
| Intact | 185,714 / 80,960 / 15,468 | 24,642 / 8,176 / 840 |
| Lower | 185,294 / 80,720 / 15,422 | 25,494 / 8,684 / 1,092 |
| Upper | 184,750 / 80,416 / 15,370 | 26,902 / 9,490 / 1,418 |
| Both | 184,330 / 80,176 / 15,324 | 27,754 / 9,998 / 1,670 |

The intact mesh is 986,870 bytes in the editor. Its previous counterpart
was 10,074,647 bytes. The revised material and two new textures together
take about 3 MB on disk. The other three textures are reused. The counts
describe the three authored source levels. Nanite remains enabled.
These measurements establish neither drawn triangles nor GPU memory.
Check cooked frame cost and texture streaming on the gaming PC.

All three levels keep the other seven slots and source buffers. Thin
tile returns get a small local UV chart. No collapsed texture triangles
remain on either clay UV set in full precision or the simulated float16
conversion. The combined barn still produces a tangent warning.
Existing non-clay geometry has collapsed texture triangles, including
some in the timber, brick and painted trim. Check inherited slots before
assigning the warning to a single part. The commandlet still needs the
deprecated subsystem fallback. The importer flags the source LOD naming
pattern but the imported counts match the exported meshes.

## Camera test

The [checker](tilebed_check.py) compares the full roof and four alternative
meshes over 26 views per run in the private Battle project. The shape of
the inner north slope defines a common screen area. The [sampling code](tilebed_motion.py)
measures the maximum absolute RGB difference at each pixel after moving
the camera away and back. For the two small moves at 150 m it projects a
351 × 106 grid of identical surface points into both images and samples
bilinearly. Lower differences indicate a steadier image. Static captures
with a fixed light leave continuous motion and runtime streaming untested.

| View | Mean change, full geometry | Mean change, lighter | Samples over 22, full / lighter |
|---|---:|---:|---:|
| Return at 40 m | 1.36 | 1.43 | 3 / 1 |
| Return at 90 m | 1.84 | 1.68 | 1 / 0 |
| Return at 150 m | 2.04 | 1.75 | 22 / 0 |
| 150 m, east 4.4 cm | 5.48 | 2.14 | 209 / 0 |
| 150 m, east 8.8 cm | 5.06 | 2.70 | 112 / 0 |

At 150 m the standard deviation of mean RGB on the north slope falls from
11.14 to 9.16. Some reduction in shimmer comes with a softer image. At
40 m the average return difference increased slightly. Examine the close
views beside the play views before accepting either treatment.

The exposed upper battens now end in uneven slivers. Some loose chips
still need visible support. The soffit remains sealed. The [two sites](PANTILE.md)
keep the same 124 affected addresses. Each complete mesh is selected
before launch with the game reporting state 0. Variation at arbitrary
locations and live state changes still need engineering and testing.

## Rebuild

Use the restored Pantile project as the immutable reference. Start from
a fresh private directory and run one editor at a time with the shared lock.

```powershell
$art='tools/art/court'
python "$art/tilebed_project.py" --copy
python "$art/tilebed_export.py"
& "$art/tilebed.ps1" -Mode Control
& "$art/tilebed.ps1" -Mode Import
foreach ($mode in 'Laid','Both','Slip','Tear') { & "$art/tilebed.ps1" -Mode $mode }
& "$art/tilebed_read.ps1"
python "$art/tilebed_bundle.py"
python "$art/gallery.py"
```

Use the manifest in `Saved/Court/Field/Tilebed/barn_roof.zip` for a
closed, disposable test project. Check the seven slot prerequisites.
Keep all package paths. Overlay exactly one state at a time. The four
meshes share the same package name. No shared assets were changed.
