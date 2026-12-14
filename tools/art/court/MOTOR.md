# ADC light transport in Battle

The [current Battle study](DRIVE.md) uses the later exterior and new wheels.
It replaces the two original groups on the page and adds movement. The
measurements here describe the initial cab pass. Keep its model and
private project as sources. The shared game packages and scenario are
unchanged. Visual approval remains open.

## What changed

The installed windows looked like cloudy painted panels and daylight showed
through the split between the doors. The revised model uses the eight actual
window openings, inset glazing with a dark edge, inner panels, headlining,
seat backs and headrests. The doors have a closed seam. The mirrors have
brackets. Wipers, handles, step treads and recessed vents help show scale.
A copy of the original finish gets irregular dry road dirt, concentrated
low down. Soft sky reflections change with view angle.

The starting point is the project's Run 13 ADC light transport. The source
meshes are `D:/Contention/work/634/army/adc_ltv_intact_hull_lod{0,1,2}.fbx`.
The cab fittings were built here. The pickup reference
`D:/Contention/work/assets-r12-civ/refs/pickup/shape/pickup_102.jpg`
informed seat depth and reflections. No source photograph or markings
were applied to the body. The materials reuse the project's ambientCG
Concrete034 and Metal064 maps for surface variation.

| Body detail | Installed triangles | Revised triangles | Wheel triangles retained |
|---|---:|---:|---:|
| Near | 37,404 | 42,996 | 24,824 |
| Middle | 16,428 | 19,208 | 9,160 |
| Far | 3,980 | 5,076 | 1,200 |

Each body goes from one material section to three. Paint, interior and
transparent glass draw separately. Blender reopens the FBXs to check the
wheel positions and pivot and animation data. Dust coordinates and exposure
masks occupy the fourth and fifth UV channels. Unreal reads the three detail
levels back and checks material order, sections, triangle counts, UV counts and
unchanged attachment transforms. See `Build/body.json` and `body.json` under
`Saved/Court/Field/Motor`. The close source scene is `Build/Transport.blend`.

## Checks in Unreal

The starting vehicle is on greybox_01 in the slice, seed 1, data hash
`0577f7201ec6d7eb`. No orders were given. Both sets use the same private
Daylight project inputs and compatible executable from `bcad17c13dea`,
build `53a5c87e-becf-4637-91fe-778a97de0175`. The engine build changed during
development, so both sets were captured again. The original body matched
the shared package byte for byte. See `runtime.json` and the two
`Deployment/*/files.json` records. Both versions run with the same
1920 × 1080 Epic settings at 100%, dynamic resolution off, fog of war off
and texture streaming off. Ten poses are overcast, one has low sun.

The eleven pairs check camera transform, exposure, lighting commands,
scenario and the presence of the actual vehicle in Battle. At 40, 90 and
150 m, respectively 6,959, 1,717 and 714 pixels differed by more than 22
levels in any RGB channel. Of those, five, zero and zero were outside the
vehicle region. Most of the fine detail is only visible close up.

A separate static test forces near, middle, far and near again from two
angles. It caught floating mirrors on the far body. The rebuilt supports
and lining now pass the same check. The share of compared pixels changing
by more than 24 levels from near to far is 4.15% from the side and 3.08%
from above. The near repeat changed 0.009% and 0.000%. Automatic selection
in motion, wheel travel and damage transitions are still unverified.
The cab is empty. The arches and mirrors are still angular, the camouflage
looks soft at close range and the shaded side reads dark under low sun.


## Rebuild on the art machine

From the repository root, start with the verified [Daylight](DAYLIGHT.md)
trial, original Run 13 FBXs and the project textures. Each PowerShell runner
reserves the editor and releases it on exit. Leave other sessions' reservations
alone. The Control command restores the original body **in the private trial**,
so always stage again before capturing Motor. Only use the runtime line if
the source build needs updating. It assumes the compatible compiled checkout
used for these shots is still available. Changing runtime requires a new pair.

```powershell
python tools/art/court/motor_project.py --copy --full
python tools/art/court/motor_project.py --runtime .claude/worktrees/unreal-188
.\tools\art\court\motor.ps1 -Mode Control
& 'D:/Contention/tools/blender-5.3.0-windows-x64/blender.exe' --background --factory-startup --disable-autoexec --python-exit-code 1 -t 12 --python tools/art/court/motor_export.py
.\tools\art\court\motor_stage.ps1
.\tools\art\court\motor_detail.ps1
.\tools\art\court\motor.ps1 -Mode Motor
python tools/art/court/motor_project.py --full --mode Motor
python tools/art/court/motor_check.py
python -m unittest discover -s tools/art/court
python tools/art/court/gallery.py --proof --works --fog --house --field --homes --verge --grove --sheds --saloon --shop --kit --loads --fronts --daylight --skyline --motor
node Saved/Art/one.cjs
```


## Timing on 13 December

Median of three six-second windows per height. Each window starts after the
camera settles. Four camera markers two seconds apart supply frame counts
and elapsed time. No screenshots, frame cap or changes of light during these
runs. The starting field was overcast throughout.

| Height | Installed fps | Revised fps | Difference in median ms per frame |
|---|---:|---:|---:|
| 40 m | 70.12 | 69.45 | +0.14 |
| 90 m | 66.74 | 67.50 | −0.17 |
| 150 m | 68.02 | 69.48 | −0.31 |

Peak process working set was 6,085 MiB installed and 6,130 MiB revised. The
uncooked body package grew from 3,291,859 to 4,854,631 bytes plus 67,201 bytes
across three local materials. Package size and process memory measure different
things. This is one run per version, installed first. The variation between
windows and the fixed order make a small cost hard to isolate. These are
whole-scene figures with a stationary transport. Measure actual detail
selection, draw counts, GPU time, streaming and several moving vehicles
together before using the cab more widely.

The last two commands need all the other current art studies on disk and
the local Edge test harness. The full publish refreshes the existing single
page. `motor_survey.py` is an optional Blender inspection of the original.

For timing, use a fresh `Saved/Court/Field/Motor/Bench` after rebuilding the
source trial. Preserve earlier measurements separately. The second project
checks its source timestamps and the hashes of the inputs recorded at capture.
It holds the same materials for both runs. Only the selected body changes.

```powershell
.\tools\art\court\motor_perf.ps1 -Mode Control
.\tools\art\court\motor_perf.ps1 -Mode Motor
python tools/art/court/motor_perf.py
```
