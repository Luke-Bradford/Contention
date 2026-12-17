# Battle contact tests, 17 December · #916

Open **Latest → Truck hit** in the private `Saved/Art/index.html`.
The Crossroads hedge films have moved off the current page. Keep the
two originals in `Saved/Court/Contact916/Brush40` and `Cross40` for
the foliage check. The earlier Teams film is archived in
`Saved/Court/Contact916/Teams40`. [The newer Vale exchange](vale-rifle-contact.md)
occupies its place. All films in the following test are
1920 × 1080 at 30 fps with icons and sound off. Each starts at frame
zero of an uninterrupted Unreal Battle capture. This is a private art
stage on `3158b9b`. No shared packages changed. Neither this work nor
the earlier footage has PO acceptance.

## Crossroads · where the squad goes

* **Hedge**, 40 m. Switch between new and original at the
  wire, then at the rear pair. Both films start at 8.5 s in the game.
  The new version retains the map's straight line. It replaces solid
  lumps with stems, sprays of retained leaves and straw. The shadow
  still reads dark. Nothing bends on contact.
* **Teams**, 40 m. This is a second seed and a different angle. The
  still is frame 224, with five men moving left and four stationary.
  Frames 137 and 273 mark the changes of role at steps 290 and 381.
  Team movement ends at step 431. These times come from the log.
  The pose blends can finish later. This film starts at 10 s.
* **Spacing.** At step 426, soldiers 124 and 128 come within 0.5 m.
  Their centres stay that close through step 513, reaching 0.24 m at
  step 457. The film ends just before step 440. The closest approach
  comes from the trace after the film. Inspect the 23 s still as well.
* **Looks.** The log finds four model variants per faction. It falls
  back to plain equipment for the ADC drybag and bedroll and the EDP
  pannier and wrap. At frame 165, three runners share the same leg
  position. New clips [start at zero](../../Source/Contention/Private/ContentionSoldierAnimInstance.cpp).
  Check the gait against foot contact before changing the timing.
  A moving crossing currently [selects crouch walk](../../Source/Contention/Private/ContentionUnitArt.cpp)
  for an unpinned, unwounded man outside a dive.

### Reproduce the paths

Build [hedge_trace.cpp](../../tools/art/court/hedge_trace.cpp) as a C++20
executable with the public simcore include path and simcore library.
Run from the project root. It writes CSV to stdout and the phase changes
and tick 1200 hashes to stderr. Check that the exit code is zero.
Each seed runs independently. The trace follows the spawned squad
and retains casualties with `alive=0`. For these exact results use the data
and simcore from `3158b9b`. Recheck member indices and hashes after
scenario changes such as #1018. The console launch argument and hash
identify seed 11. The battle startup message prints a literal seed 1.

Use `greybox_01`, `slice`, no AI, no fog, fixed step and 30 fps. Spawn
`adc_rifle_squad` for side 0 at (300,300) at 5 s and `edp_mg_team`
for side 1 at (300,420) at 5.5 s. Select squad 28 at 8 s. Order
`Move 300 380` at 8.3 s, clear selection at 8.4 s. Camera centres
and yaw use `Contention.CameraLook`, followed by `CameraGame 40`.

| Seed | Centre and yaw | Frames | Trace and revised Battle hash | Moving team |
| --- | --- | ---: | --- | --- |
| 1 | (300,306), −48° | 300 | `8ecee1b93dd9fd4f` | No bound phase |
| 11 | (300,308), 18° | 360 | `984cb73f411e8056` | 120, 121, 123, 125, 127 then 122, 124, 126, 128 |

Both seed 1 films log 38 muzzle flashes and 38 impacts. The original
capture stops at 32 s, before the hash checkpoint. The matching hash
is for the revised stage and independent simulation. The trace counts
175 soldier steps in hedge cells for seed 1. All nine cross
`hedge_s_west` on row 150. No gap accounts for these paths.

[Map trim](../../Source/Contention/Private/ContentionMapViewTrim.cpp)
puts three wires 1.05 m toward an adjacent field at 0.5, 0.85 and 1.15 m
above ground. For columns 146–153 on row 150, `StableHash("fence 150 12", 293) % 100`
is 3. Only columns 150–153 have an adjacent field, on the south. At
y = 299.95 m the paths of 121, 123, 125 and 127 cross near x = 302.60,
305.01, 304.97 and 305.19 m. These are simulation positions, before any
drawn offset. Check the rendered bodies and wire together in the engine.

### After the roster change

These are **simulation checks only** on `6dad95c`. Squad 28 now
contains 125–133. Neither seed 1 nor 11 changes team in this run.
At seed 1 four paths still cross the southern wire, now 126, 128,
130 and 132. Soldier 125 starts in the hedge. Both seeds show a
different overlap later on near (300.8,375.1), as the squad reaches
the end of the move. Living soldiers 129 and 133 pass within 7 cm
of each other. At seed 1 their centres are under 0.5 m apart on steps
1032–1041 with a minimum at 1036. At seed 11 the interval is
1043–1052 with a minimum at 1048. Look at the drawn bodies as well.
The 24 cm separation in the **Spacing** entry is specific to the
earlier capture.

For a current rush and hold replay use seed 6. At step 310 the moving
members are 125, 126, 128, 130 and 132. At 401 the other four move.
The rush ends at 451. Keep both teams in view through 23 s. Track
the arrival separately around 52 s in seeds 1 and 11. The tick 1200
hashes are `99e72c3c802b9c5d` (1), `aaa4c6a201421c24` (11) and
`994f197d2369c2bc` (6). Step numbers in the CSV are zero-based.

## Vale · truck and gun

**Truck hit** switches height at the same instant. Run `brodek_vale`,
`valley`, seed 1, no AI, normal fog, camera (510,518) at −22° and
`CameraGame 40` or `150`. At 11 s spawn `adc_ifv` on side 0 at (511,505),
select squad 28 at 12 s and hold fire at 12.4 s. Spawn `edp_logistics`
on side 1 at (508,532) at 13 s. Clear selection at 13.5 s. Start the
300-frame burst at 16 s, select 28 at 17.9 s, fire at will at 18 s
and clear selection at 18.05 s. Take aftermath stills at 28, 34, 50
and 61 s. The off-screen launcher uses `-nosound`. Labels give the
requested zoom. The camera files report 40.02 m and 146.67 m above
terrain before the burst. At the wider setting the fire makes the kill
obvious, but the thin hoop damage largely disappears. The roads, hedges
and repeated right angles are still easy to pick out.

The earlier shared-content run reported placeholder boxes for this
truck. The stage loads the correct hull, damaged and wreck packages.
The log records four muzzle flashes. The first missing autocannon
report is logged at frame 68. At frame 74 the simulation records
`brewed_up` at tick 368 and two crew out. The simulation hash at tick
1200 is `71e18b21b8d642c9`. The logs count four impacts and one
penetration. Eight of 12 scheduled sounds start. Four autocannon
reports have no files. These are scheduling counts only.

At 40 m the intact canvas covers the bed and the wreck exposes bent
hoops. The canvas vanishes in one swap. The muzzle flash is near the
turret and a straight edge cuts the base of the flame. The
[effects code](../../Source/Contention/Private/ContentionVfxComponent.cpp)
uses a vehicle height above the shooter position and a fixed 200 cm
above the target for the wreck. Check barrel and wreck sockets against
the rendered pose. Keep hit outcome and fire timing with the simulation.
This test does not exercise the immobilised state, moving wheels,
detachment, glass, persistent ground marks or a cold wreck.

## Private import

* [Truck release](../../tools/art/court/vale_hauler.json) in
  `Saved/Court/ValeHauler`. The sound truck and the collapsed front
  suspension each have 32,128 triangles. The scorched wreck has 23,608.
  The importer rotates the truck −90° in UE and maps Fire, Smoke and
  three hatch anchors to the same axes. Static vertex paint is for
  this contact test. Check wheel motion before a moving trial.
* [Winter hedge release](../../tools/art/court/vale_briar.json) in
  `Saved/Court/ValeBriar`. Seven two-metre scatter variants use
  3,804–4,260 triangles each. Keep their X axis along the row. Use
  two-sided vertex colour with instanced mesh support. Keep the
  existing instance grouping by cell so a breach can still clear a
  section. A breach has yet to be tested with this set.

Run background Blender with `vale_hauler.py -- <Court> <new truck folder>`
and `vale_briar.py -- <new hedge folder>` to make new versions. Record
new digests separately before importing. The current import is pinned.
In a fresh isolated project under `Saved/Court` with physical, unlinked
`Content/Units/Vehicles` and `Content/Environment/Dressing/Meshes`,
set `CONTENTION_VALE_HAULER` and `CONTENTION_VALE_BRIAR` to the
release folders. Run `vale_hauler_import.py` via the Python commandlet
under the editor lock. Leave both sets of target names vacant. Check
`Saved/vale_hauler_import.json` and `Saved/vale_briar_import.json`
before launching Battle. Leave the shared game and earlier combat
deliveries intact. Unreal owns integration.

## Cost of effects on the original dressing

Single 1080p off-screen, uncapped passes on the 2080 Ti. Same Vale
camera, seed and scenario as above, no vehicle orders, no frame dumps
or fixed timestep. Tick 1200 hash `46729815b594539c` in all four
runs. Only the loaded runs submit the cosmetic commands.

Start CSV profiling at 22 s with `-csvGpuStats`. Place 30
`FxImpact mortar_81` commands in one frame at 31.5 s, a 6 by 5 grid
starting at (490,502) with 8 m spacing. At 43.5 s place five
`FxWreck brew` sources at (512−i,500+9i) for i from 0 to 4. Repeat
the volley at 54.5 s. Stop CSV at 65 s. The 4 s `FrameWindow` samples
start at 31 and 54 s. The CSV GPU means use the slightly wider
intervals between the command markers, 31 to 35.5 and 54 to 58.5 s.
Both sets include the first impact frame. Use the final CSV column
header and match the CSV ID against the run log.

| Height | Effects | Mean GPU quiet → loaded, ms | Loaded fps | Loaded p95, ms | Worst quiet → loaded, ms |
| --- | --- | --- | ---: | ---: | --- |
| 40 m | Volley | 11.96 → 14.45 | 64.9 | 18.73 | 26.28 → 25.23 |
| 40 m | Volley and fires | 12.00 → 14.77 | 63.2 | 19.88 | 44.17 → 47.90 |
| 150 m | Volley | 11.51 → 13.27 | 69.3 | 17.89 | 30.14 → 25.66 |
| 150 m | Volley and fires | 11.67 → 13.48 | 67.6 | 19.30 | 65.25 → 44.76 |

The long frames also occur in quiet runs. A collection event is close
to the longest combined frame in both 40 m files. These figures cannot
isolate the hitch or the cost of one emitter. The game counter peaks
at 227 and 226 effect particles. Get separate Niagara counts and repeat
with several villages, firing dust and an actual battle replay before
setting a budget.

## Cost of the new hedge

Hold the replacement for profiling. Two more passes used the same
loaded commands, tick 1200 hash and settings, with the private hedge
and truck imports. The truck was not spawned. These are single runs.

| Height | Volley and fires, original → new | GPU mean, ms | p95, ms | Worst, ms |
| --- | --- | --- | --- | --- |
| 40 m | 63.2 → 54.9 fps | 14.77 → 17.00 | 19.88 → 28.11 | 47.90 → 49.48 |
| 150 m | 67.6 → 67.2 fps | 13.48 → 13.64 | 19.30 → 19.17 | 44.76 → 46.51 |

Even before the volley, from the 24 s to 31 s markers at 40 m, mean
GPU time rose from 11.95 to 14.13 ms. The largest change in the GPU
counters was `LumenSceneUpdate`, 0.211 to 2.548 ms. The base pass
rose from 0.361 to 0.379 ms. At 150 m the same Lumen counter was
0.243 and 0.239 ms. There was also a 138 ms frame during ignition at
40 m, outside the table window. Check repeatability and isolate the
two-sided material, Lumen representation and geometry cost before
choosing a version. Check gaps, breaches and shadows again if any
of those change.
