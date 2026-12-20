# Ardent track contact on Brodek Vale · 20 Dec 2026

On the local art machine, open `Saved/Art/index.html?treads`. Start at
40 m. Compare **Before** and **After** and follow the bend back from
the tank. At 150 m check that the fresh turn is distinct from old farm
traffic. **Compare crops** returns to the [field surfaces](FURROW.md).

## Where the motion comes from

`tread_trace.cpp` loads Vale, the valley rules and the normal ADC main
battle tank. It submits only a spawn and a move. It omits the opposing
force and the rest of the deployment. The sim supplies every position
and hull heading. The turret bearing in the study is fixed. The full
battle, sight rules, firing, damage and pathfinding are unchanged.

The gallery shows two stills per height in an isolated Unreal project.
Both use the final pose at tick 600, the same ground mesh, vegetation
placements, lights and camera. Before leaves the field undisturbed.
After shows the accumulated belt marks and compressed grass. The
private mask represents this drive only. Never import it into a game.
The unpublished **Control** pass repeats the undisturbed frame so that
temporal noise can be measured before comparing Before and After.

## Unreal handoff

1. Keep one `CourtTread::Trail` per observed Ardent hull. Pass consecutive
   sim ticks to `advance` with map XY in metres, yaw from +X toward +Y
   in radians, visibility, a receiving-surface callback and a shared
   `Field<N>` or other writer. A stop leaves the last print. A pivot
   sweeps both belts, tapering pressure at the ends of each skid.
   Belt spacing, shoe pitch and contact lengths are
   specific to the Run 13 ADC main battle tank.
2. Call with visibility false or reset on lost contact. Also reset on
   ID reuse and before seeking. Clear the whole cache and its uploaded
   contents on match or viewer changes and rewind. Never reconstruct
   unseen movement. Apply the viewer's permissions to the receiver at
   stamp and display time. Reject hidden, unknown, water and structure
   samples with `Bed{}`. This offline test has no fog of war.
3. Classify the surface at the sample, not the hull centre. Trial values
   are turf 0.22, soil 0.47 and paving 0 for the decorative wetness.
   Paving takes rubber scuffs only. Repeated prints retain the strongest
   channel values. Page coordinates and `pack` offsets are texels.
   Rows run north from the SW corner. Use linear RGBA8, R = 255 minus
   compression, G = turned earth, B = loose straw, A = 255. Neutral
   is (255, 0, 0, 255). Upload changed pages and clear old GPU mappings
   on reuse. Rebuild mips before displaying. A read never refreshes a page.
4. On a fresh Vale ground graph, call `tread_material.connect(mat, traffic_tex)`
   once before recompiling. This takes the existing final colour,
   roughness and normal as inputs. Filtered height derivatives bend
   the tangent normal across the grooves and fade at distance. Check
   the +X east, +Y south tangent assumption on the game terrain.
   Keep the existing traffic, crater and ground
   parameters on the same dynamic material. Bind `TreadMask`, then
   `TreadArea` (west m, south m, reciprocal square width in metres, 0),
   then `TreadAmount` = 1. Default strength is zero. Allow one extra
   texture sample. Test the disabled cost too.
5. Fit the hull to **drawn** ground under seven stations per belt.
   `tread_grade.fit` gives a least-squares plane. The study places the
   lowest ground residual at the pad bottom, 17.5 mm below the mesh root.
   Yaw is negated in UE. Resolve pitch and roll separately for each
   heading on the same plane. Carry the turret socket, barrels, damage
   attachments, loose parts and firing origins with the transform.
   At rest the 14 samples span 7.8 cm of residual relief. This rigid
   fit needs a limit on sharp banks. It has no suspension.
6. The grass study uses 16 m patches of the existing Bough clumps.
   Scatter uses the crop plan, verge, rut, puddle and soil masks.
   Update decorative roots from the retained pressure at the root
   and four nearby points. Clear or restore transforms with the page.
   The 96 by 80 m sample is rural. A wider rollout needs exclusion
   masks for structures, paving and water and a measured instance budget.
   Young scrub scales with the grass growing around it. Low
   ornamental scrub is swept separately by the 6.64 × 3.84 m hull
   envelope with a 72 cm branch margin. In this isolated route it can
   bend even between the belts. Don't apply the offline full-history
   query to hidden actors. Change no collision, concealment, navigation
   or authoritative trees.

## Reproduce

Use a fresh scratch directory in Saved. From the repository root in an
MSVC developer shell with CMake, Ninja, NumPy and Pillow available, run

```powershell
$d = "Saved/Court/TreadTest"
$a = "tools/art/court"
cmake -S simcore -B "$d/Core" -G Ninja -DCMAKE_BUILD_TYPE=Release -DSIMCORE_BUILD_TESTS=OFF -DSIMCORE_BUILD_TOOLS=OFF
cmake --build "$d/Core" --target simcore
cl /std:c++20 /O2 /MD /EHsc /fp:precise /DNDEBUG /I simcore/include "$a/tread_trace.cpp" /Fo"$d/trace.obj" /Fe"$d/trace.exe" "$d/Core/simcore.lib"
& "$d/trace.exe" "$d/Drive"
& "$d/trace.exe" "$d/Control" --control
python "$a/tread_encode.py" "$d/Drive"
python "$a/tread_sward.py" Saved/Court/Organic Saved/Court/Furrow916Kit "$d/Drive"
cl /std:c++20 /O2 /MD /EHsc /fp:precise /W4 /WX "$a/test_tread_contact.cpp" /Fo"$d/test.obj" /Fe"$d/test.exe"
& "$d/test.exe"
cl /std:c++20 /O2 /MD /EHsc /fp:precise /W4 /WX "$a/tread_cost.cpp" /Fo"$d/cost.obj" /Fe"$d/cost.exe"
& "$d/cost.exe" "$d/Drive/poses.txt"
python -m unittest discover -s $a -p test_tread.py
```

Compare the printed final hashes and the first four columns of each
`poses.txt` (tick, east, north, heading). The control skips the trail
call, prints zero samples, keeps column five at zero pages and writes
no mask. Both runs require unused output paths.

Use [the private field setup](FURROW.md) with a fresh isolated Reload
project below `$d`. Include the six [Ardent](ARDENT.md) and three
[Spur](SPUR.md) packages under their original Install/Content paths
relative to the private Content folder. Verify `ardent_install.json`
and `spur_install.json`. The material overlay is transient in the
editor session. Point `CONTENTION_VALE_GROUND` at Furrow916Kit.
The original Organic folder is a sibling of the scratch directory.
In the editor Python commandlet, use absolute Path objects and call
`tread_study.install(root, root / "Drive")` and
`tread_study.record(root, root / "Drive", root / "Frames")`.
Here root is the scratch directory. On reload call record alone with
a new output directory. Use the editor lock with the 60 second gap.

## Cost and limits

With seed 1 the isolated route covered 33.51 m, touched four 16 m
pages and ended at hash `1c2decddc68086e6`. The control with the
observation call disabled matched all 501 poses and the final hash.
One page has 192 KiB of raw ink. The study reserves 24 pages (4.5 MiB)
plus indexing and uses a 1024² RGBA8 window (4 MiB before mips).

Local MSVC Release, five timed repeats, 1,050 ticks per row. All hulls
move together with 16 m offsets on constant turf after one warm-up.
These times include CPU stamping and page reuse only.

| Hulls | Pages used / available | Median µs | p95 µs | Max µs |
| --- | --- | --- | --- | --- |
| 1 | 4 / 24 | 4.4 | 73.4 | 334 |
| 8 | 18 / 24 | 89.3 | 938.2 | 1,886.2 |
| 32 | 24 / 24 | 789.5 | 3,035.2 | 5,459.7 |
| 32 | 48 / 96 | 184.2 | 2,402.4 | 4,904.1 |

The 24-page pool discards active tracks in the 32-hull run. The
96-page pool reserves 18 MiB and fits this layout. Both are test
sizes. Test dispersed vehicles, turns, hidden movement, camera pans,
page churn, GPU uploads, grass and frame time with the battle renderer
before choosing a shipping budget. Live integration, the moving
camera review and PO acceptance remain open.

## Staging check

The four published 1920 × 1080 comparison frames reproduced byte for
byte on reopening the private UE 5.8 project. Four pixels changed in
the extra 150 m control frame. This camera uses the field study's target
grade mesh and fixed light. In this view the drive lowers 128 decorative
instances. The foreground shrub still overlaps the road wheels in
projection. Its root lies about 3.8 m from the centreline at the stop,
outside the swept envelope. Also check the regular tread pattern behind
the hull, flat junction and sparse canopy against the live camera.

Median synchronous scene capture plus pixel readback, 18 samples after
60 warm-up captures and four discarded timings per view, in ms

| Camera | Before | After | Reload before | Reload after |
| --- | --- | --- | --- | --- |
| 40 m | 5.401 | 5.775 | 5.580 | 5.760 |
| 150 m | 4.967 | 5.398 | 5.326 | 5.586 |

These measurements include neither gameplay nor a moving texture
upload. Both sides already include the extra vegetation and fittings.
Do not treat the differences as a shipping frame budget.
