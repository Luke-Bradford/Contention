# Eight engineers at the hedge · Brodek Vale · #916

**17 December 2026 · failed review.** The PO saw soldiers walk
through the house, crouch in a blown gap and start through the wall
at the end of the film. The gallery has retired that still and both failed films.
Keep the recordings in `Saved/Court/ThornTest/Web` for regression
checks. For the longer replay see [the crossing](vale-crossing.md).
All measurements below describe the original tests.

Before judging motion, inspect the west house with its corners at
(480,478) and (489,485). After the order at step 873, centres 121, 122
and 124 occur strictly inside that rectangle. For 124 this lasts from
944 to 983. The churchyard wall follows y = 509. At step 1799,
124 and 125 are still at y = 509.12 and 509.59. Check whole segments
against the actual footprint and the drawn bodies against the mesh.
A valid centre in an adjacent grid cell can still put a shoulder or
a rifle in the building.

## Who uses the opening?

On `c99a010` the engineer section cuts three two-metre cells from
`hedge_39` on the church road. The same section then gets a fast move
to the far side. **Two of eight** take the opening. The other six
move through intact plants. The simulation controls those paths.
The hedge model cannot change them.

[The game controller](../../Source/Contention/Private/ContentionPlayerController.cpp)
sends `Formation::Auto`. A separate run passed `Formation::Column` on
just the final Move. No game footage uses this second order.

| Measure | Same order as the player | Column in simcore only |
| --- | ---: | ---: |
| Through the gap | 2 | 7 |
| Through intact hedge | 6 | 0 |
| Still south at step 1799 | 0 | 1 |
| Closest pair after the order | 26 cm | 9 cm |
| Tick 1200 hash | `23bb765c9f1077d1` | `9e1ff106d1be741d` |
| Tick 1800 hash | `42b1fee8011ff7a0` | `7f155053d6c51348` |

The charge is placed at step 551 and opens cells (245…247,248)
at 851. Compare integer columns and rows after the order at step
873. All eight are north of the hedge by step 1078 with Auto.
All eight are alive in both traces.

| Member | Auto steps in row 248 | Column steps in row 248 |
| --- | --- | --- |
| 120 | 999–1010, gap | 999–1010, gap |
| 121 | 1015–1030, hedge | 1009–1024, gap |
| 122 | 1001–1015, hedge | 1026–1042, gap |
| 123 | 1024–1038, hedge | 1053–1065, gap |
| 124 | 1047–1059, hedge | Never enters the row |
| 125 | 1042–1055, hedge | 1092–1103, gap |
| 126 | 1009–1022, gap | 1068–1080, gap |
| 127 | 1065–1077, hedge | 1115–1127, gap |

These are **soldier centres**. For each member filter the CSV to steps
873–1799 inclusive, then row 248. Every gap sample has `breached=1`,
`hedge=0` and hedge state 3. Each of the 86 samples in intact plants
has `breached=0`, `hedge=1` and state 0. In the column run 124 gets
as far as y = 495.63 m. The near edge of the hedge is y = 496 m.

For spacing, take the minimum Euclidean distance in metres between
living members on the same step from 873 onwards. In both cases it is
121 and 122, on steps 899 and 897 respectively, **before** reaching
the row. Check the bodies at the start of the move as well as at the
opening. Counting only successful crossings would miss both problems.

## Reproduce

Build [hedge_trace.cpp](../../tools/art/court/hedge_trace.cpp) with C++20
against the matching simcore library and its public include directory.
From the project root run `hedge_trace --vale-gap` and
`hedge_trace --vale-column`. Each writes CSV to stdout and diagnostic
times and hashes to stderr. Both pairs of repeated CSVs matched byte
for byte on the staging PC. These results cover one section and one
seed in an isolated test with no enemy ordered to fire.

In a private Battle copy use `brodek_vale`, `valley`, seed 14, no AI,
no fog, fixed step and 30 fps. Hide the HUD. Use game camera 40
at (493,493), yaw −110°, or 150 at (500,504), yaw −103°.

| Game second | Command |
| ---: | --- |
| 5 | `Contention.Order spawn adc_combat_engineers 0 493 483` |
| 8 | `Contention.Select 28` |
| 8.3 | `Contention.Breach 493 497` |
| 8.4 | `Contention.Select` |
| 40.5 | `Contention.CaptureBurst 420 Gap40` or use `Gap150` |
| 43.3 | `Contention.Select 28` |
| 43.6 | `Contention.Move 493 517 fast` |
| 43.7 | `Contention.Select` |

## Winter hedge trial

[Seven sections](../../tools/art/court/vale_thorn.py) keep the existing
scatter names and foot pivots. Each has nine groups of rising stems,
short lateral shoots, folded sprays of leaves and tufts at ground
level. The low part of the crown changes position along each section.
The one-sided vertex colour material has one slot. There are 1,387 to
1,468 triangles per section. This trial leaves the
[previous release](../../tools/art/court/vale_briar.json) and the
shared content unchanged.

1. In Blender run `vale_thorn.py` with a new output directory after
   `--`. The exporter reopens all ten files. The private delivery
   is `Saved/Court/ValeThorn` including `Cut`. A new FBX export can have different
   byte hashes. Compare the geometry and review new records before
   changing any pins.
2. For this release use the files that match
   [vale_thorn.json](../../tools/art/court/vale_thorn.json) and
   [vale_thorn_cut.json](../../tools/art/court/vale_thorn_cut.json). Set
   `CONTENTION_VALE_THORN` to the delivery root. Under the editor
   lock with the 60 second gap, run
   [vale_thorn_import.py](../../tools/art/court/vale_thorn_import.py)
   in a new physical staging worktree under `Saved/Court` with an
   empty `Content/Environment/Dressing/Meshes` directory. Keep all
   shared content unmounted during import. Inspect
   `Saved/vale_thorn_import.json` for the ten names, materials and
   triangle counts.
3. Restore the remaining environment assets to the private stage,
   leaving those ten meshes and their material in place. Preserve
   the same [kits](vale-rifle-contact.md) and [pose copies](vale-stride.md)
   for both sides of a comparison. No authored opening is added.

## After the blast · original and revised debris

The separate `Cut` folder has three 346-triangle patches for the
ground where an entire cell has gone. Snapped stems rise less than
27 cm. Short splinters show lighter wood where the bark has broken.
Branches fan out on both sides of the row. Loose leaves, chips and
the remaining growth use the same vertex paint as the standing hedge.

The [breach renderer](../../Source/Contention/Private/ContentionMapView.cpp)
originally placed ten sticks and five leaf clumps per hedge cell with
`NewBlocks`. The [longer replay](vale-obstacles.md) uses the optional
cut pieces instead. If they are missing, the blocks remain the fallback.
[Other hedge damage](../../Source/Contention/Private/ContentionMapViewScenery.cpp)
has separate drawing logic and skips the duplicate debris after a
breach. The private Blender inspection shows three distinct piles.
At close range individual folded sprays still look angular.

## Original private Battle results

Both 1920 × 1080 films cover 420 consecutive frames at 30 fps with
motion blur off. Both have one blast, two audio starts, no HUD and
no recorded sound. The two logs match the Auto trace at tick 1200.
The blast is reported at frame 63 and three cells cut at 64. Look
at frame 68 for the bright green leaf blocks and at 303 for the
section splitting around the opening. The measured heights were
39.92 and 150.69 m. Smoke masks most of the opening at 150 m.
The standing models imported with zero warnings or errors. The
Battle logs retain the pre-existing Python startup errors.

At 40 m the outline is uneven and the track is visible through the
stems. From above, the same hard turn and repeated row are visible.
The private Slepotice oblique and Drslavice aerial views in
`Saved/Court/Organic/HouseFire` have deeper tree groups and much
more varied plot edges. Use these for the shape and depth of the
boundaries. Their foliage is from a different season.

The [church road load test](vale-rifle-contact.md#performance-at-the-church-road)
used the same kits and strides for both runs. The 1200 and 2400
hashes matched the earlier test. This is one pass per version. The
control process waited through a CPU benchmark during startup. Use
the four-second frame windows, never the process lifetime.

| Shots and five fires | Stock fps / p95 ms | Hedge trial fps / p95 ms |
| --- | --- | --- |
| 40 m | 57.2 / 20.67 | 51.6 / 22.46 |
| 150 m | 66.9 / 18.33 | 65.5 / 17.09 |

Hold the replacement. The near run has a 105 ms outlier and the
group window already had a 120 ms frame before the volley. Repeat
under controlled load and check several villages with the Unreal
lane. No shared game deployment or PO acceptance.

## Brush animation handoff

The eight named `A_PushThrough` sequences are private in
`Saved/Court/ValeBrush/Content`. File hashes are in `brush.json`,
SHA-256 `ea434de4a617e66b5eefcc25232c54c6b790f5474c956c2ce864bffab4ac00fd`.
They use the [stride](vale-stride.md) A_Walk copies, moving the
shoulder forward under branches and counter-turning the neck. The
lower body keeps the full walk. All 86 steps through standing hedge
exceeded 2.3244 m/s, the nominal crouch cap of 2.98 × 0.6 × 1.3.
For this check multiply the distance from the preceding CSV position
of that member by 20. This is a speed comparison, not a boot slip
measurement.

Run [the bake](../../tools/art/court/vale_brush_bake.py) with
`CONTENTION_BRUSH=bake` and then `verify` under the same staging
and editor restrictions. The first run gave eight animation
compression dependency warnings on duplicate FBX import data. The
reload completed without warnings or errors. The two reports matched
for all 4,048 sampled joint positions. The head is 5.8 to 11.7 cm
lower than in the walk. The change in hand separation and the change
in the foot positions were each below 0.1 cm. These checks say
nothing about collision, contact or whether the player selects
the right action. Footstep cues still need the stride handoff.

The [private preview](../../tools/art/court/vale_brush_preview.py)
requires the verified copies and `CONTENTION_BRUSH=preview`.
For a close check set the camera to (487,496), yaw −136°, height
12 m, and take 180 frames starting at 48.5 s. Film the control first.
The preview substitutes the new motion in the disposable copy of
A_CrouchWalk for the entire test. It stretches 45 intervals to 59 to
compensate for the fallback player's 1.3× cap. This substitution
affects **every use** of the crouch walk, including on cleared ground
if the player still requests it. It cannot fix the movement choice.
Discard these substitutions after filming. Only the separately named
A_PushThrough copies are candidates for the Unreal lane.
