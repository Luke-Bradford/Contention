# Keeping the smoke steady as a fire develops

18 December 2026 · #916, #1035 and #1073 · private UE 5.8 SM6 checks

A rising front used to change the spacing of samples throughout the
column. This let an otherwise stationary part of the smoke change
brightness as the tip rose. M_RoofPlume fixes the sample positions
relative to the plume centre for a given direction, wind and spacing.
The two end intervals only count for their actual length. Short rays
can still change spacing to retain detail. Rays through the stretched
side of a wind-blown column account for the distance travelled in the
density field. Both frames are sampled at each point.

## Unreal handoff

For the current daylight response use the [revised shading](FLARE.md)
in both column materials. The pinned assets below are the baseline.

Add the [single material](plume_release.json) in
`Saved/Court/Plume1035/Install/Content` alongside the
[pinned Roof1035 set](column_release.json). Preserve relative paths.
Try `/Game/Bench/Court/RoofSmoke/M_RoofPlume` on the column batch.
Use M_RoofSmoke for comparison. They share the volume, the 11 controls,
the cube transform and the [placement rules](ROOF_SMOKE.md).
Use one column per burning building. Keep the flame contacts on the
[fallen timbers](GABLE.md), including when there are several bays.
Keep the existing fallback where the material or budget is unavailable.

Use the same game clock, age, wind and visibility. Preserve the sim
cloud centre, density and footprint. Check the first smoke breaking
through the roof, the plume when the roof falls and its tail after
extinction. Measure both materials on the same mixed battle replay at
40 and 150 m. The test with three burning buildings and five wrecks
is particularly useful for sorting and performance.

## Measurements on bb49690 with this change

In a blank UE 5.8 D3D12 project, 15 overlapping columns with staggered
phases and no wind gave the following median extra milliseconds over
a hidden draw. Each run rotated the order across 48 paired samples.
These are synchronous 1920×1080 timings including submission, instance
updates and a pixel readback. They do not isolate GPU time.

| Camera | M_RoofSmoke | M_RoofPlume |
| --- | ---: | ---: |
| 40 m, first | 3.235 | 2.651 |
| 150 m, first | 0.877 | 0.846 |
| 150 m, second | 0.828 | 0.912 |
| 40 m, second | 3.107 | 2.589 |

The near runs saved 17–18%. The distant runs went in opposite directions.
At 320×180, the sum of absolute linear red differences divided by the
original sum ranged from 1.51% to 6.25% across ten single-column cases,
including ignition, wind and extinction. The 88 roof checks passed in
a clean copy with the 11 installed Vale models, four headings and both
heights. These measurements leave battle lighting, combined cost,
sorting and visual acceptance open.

On the source alpha, a separate test compared each method against
midpoints at most 17 cm apart. It holds the gas still and advances the
front 8 cm. For each camera it tests 4,800 rays through each of six
columns. Numbers are mean absolute errors in opacity units (0 to 1).
The old and new values below use the same rays and reference.

| Camera | Single frames, old | Single frames, new | Change, old | Change, new |
| --- | ---: | ---: | ---: | ---: |
| 40 m | 0.0014834 | 0.0022625 | 0.0005458 | 0.0000959 |
| 150 m | 0.0048944 | 0.0046197 | 0.0010773 | 0.0001527 |

The 40 m still has slightly higher error. Both heights track the
change more closely. This estimate excludes compression, early exit,
opaque surfaces and illumination.

On the GPU the corresponding 8 cm growth check used five frozen
plumes at each height (320×180, same exposure, wind and phase per
pair). Against a fine-step shader with the normal lighting and
early exit, the sum of absolute errors in the change of linear red
fell from 4.045 to 0.576 at 40 m and from 0.538 to 0.100 at 150 m.
These are changes during growth. They do not measure the realism of
the underlying fluid simulation.

## Recheck

Run `python -B tools/art/court/plume_check.py Saved/Court/Roof1035`
and `python -B -m unittest discover -s tools/art/court -p test_plume.py`.
Follow the [private commandlet setup](ROOF_SMOKE.md) with copies of
Roof1035 and Environment/Buildings. Use a blank level. With the court
tools directory on sys.path, pass the absolute Roof1035 path as a
Path to `plume_import.run(folder, False)`. This creates only the material.
Reopen with `plume_import.run(folder, True)` for verification.

Run `plume_gpu.compare()` and `plume_gpu.compare(timing=True)` for
the paired checks. In a disposable copy, call
`plume_gpu.growth_check()` once. It writes M_PlumeProbe for the fine
reference. Exclude that asset from the delivery. For the roof survey
use a fresh process and call
`column_gpu.run(vale=True, material='M_RoofPlume')`. Follow the editor
lock and 60 s gap throughout. No review media is written.
