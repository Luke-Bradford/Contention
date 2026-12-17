# Eight engineers at the hedge · Brodek Vale · #916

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

## After the blast · pending Unreal integration

The separate `Cut` folder has three 346-triangle patches for the
ground where an entire cell has gone. Snapped stems rise less than
27 cm. Short splinters show lighter wood where the bark has broken.
Branches fan out on both sides of the row. Loose leaves, chips and
the remaining growth use the same vertex paint as the standing hedge.

The [breach renderer](../../Source/Contention/Private/ContentionMapView.cpp)
places ten sticks and five leaf clumps per hedge cell with `NewBlocks`.
[Other hedge damage](../../Source/Contention/Private/ContentionMapViewScenery.cpp)
has separate drawing logic and skips the duplicate debris after a
breach. Both still use the existing shapes. Check the proposed patch
in place of those blocks at both heights before adopting it. The
private Blender inspection shows three distinct piles. At close range
individual folded sprays still look angular.
