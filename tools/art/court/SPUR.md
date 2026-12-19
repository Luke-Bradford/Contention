# Short Ardent side plates

19 December 2026 · #916 · Unreal staging

Use **Field edge** on `Saved/Art/index.html?trees` to compare the old
and short skirts under the same light. **Now** and the film also use
the [updated pasture](PASTURE.md). For the isolated comparison use
the commands below with the original Marl field. Use **Tank film** or
`Saved/Art/index.html?armour` for the six-second sequence. **Battle tank**
is a separate game capture. Only the local study uses this kit.

## Handoff

Verify the 11 root files in `Saved/Court/Spur916Kit` against
`spur_release.json` and the three packages under `Install` against
`spur_install.json`. Use [Ardent](ARDENT.md) for the driving frame,
marked material, carrier, turret rack and history. Keep its
`ArdentDamage916` install intact. The Spur packages at
`/Game/Bench/Court/Spur` reference its masked plate material. Choose
one set per tank. Exclude the fixed fittings in `Ardent916` throughout.

Load **Deep, Lift, Fold** in that order in a shared
`CourtDoor::Spur::Set`. Use the three matching raw files for steel
contacts. Include `spur_sides.h` and keep both kit directories on the
private include path. Pass the set to `Ardent::History::record` in place
of the single plate mesh. Use `Spur::station[i]` to select the rendered
mesh for each seat and keep that index on release. If any part is
missing, keep the whole earlier set. No new damage decisions.

The rubber returns no longer all cut across the upper road wheels.
They end around 92, 102 and 96 cm above the nominal track plane.
Each mesh carries 532 triangles, including the turned-under edge.
The three matching flight shapes have 56, 57 and 56 supports. A sparse
directional set missed part of the curl on landing. Each new support
set includes both rows along the hem. The shader adds two samples of
the existing soil scan to the study hull and uses local position for
dust, scorched paint and soot. The three small ground marks are
192 triangles each. They use the actual contact position, motion and
impulse on this soil. Real surfaces and backing geometry vary in play.

## Public check

From a checkout with Python, NumPy and C++20 on PATH run

```powershell
python -B -m unittest discover -s tools/art -p test_ardent_contact.py
python -B -m unittest discover -s tools/art/court -p test_spur.py
```

For a standalone MSVC build, use fresh output directories under Saved.

```powershell
python -B tools/art/court/ardent_export.py --tables Saved/ArdentCheck
python -B tools/art/court/spur_export.py --tables Saved/SpurCheck
cl.exe /nologo /EHsc /std:c++20 /O2 /DCOURT_SPUR /Itools/art/court /ISaved/ArdentCheck /ISaved/SpurCheck /FoSaved/SpurCheck/test.obj /FeSaved/SpurCheck/test.exe tools/art/court/test_ardent_sides.cpp
Saved/SpurCheck/test.exe Saved/SpurCheck
```

Append `Saved/Court/Steel907/Mesh` to the last command for the private
driving hull. Both sets of fourteen positions passed. Low shots at
85 cm passed under all three. At 96 cm only Deep intercepted the
test shot. At 114 cm all three did. These are presentation tests.

## Private reproduction

1. In Blender 5.3 use `spur_export.py -- <new folder>` for a candidate.
   Use the pinned release for the comparison. In a fresh physical
   [Marl](MARL.md) project with the moving Ardent installed, run
   `spur_import.run(kit)` with the Spur release path. Reload separately
   under the shared lock with 60 seconds clear between runs. Editor
   LOD0 matched every contact face within 0.000007 cm. Use the raw files
   for runtime tracing. The check reads editor mesh data.
2. Make the [Marl grid](MARL.md). Compile `ardent_trace.cpp` with the
   include paths and define above. Supply the Steel mesh directory,
   Spur release path, grid and a fresh trace directory in order. For
   the control omit the define and use the moving Ardent kit and same
   grid. The hit comes from a fixed line and penetration verdict.
3. In separate editor runs use `marl_study.record(root, dest, oldTrace)`
   for the control and `spur_study.record(root, kit, dest, trace)` for
   the film. Use a fresh destination each time. For the fallen tree
   add `samples=(0,), views=(40,150), fallen=True`. Use the Ardent
   sound and encoding commands with the new trace and frame 98 for
   the turret contact. Keep ignition, turret flight and landing separate
   from the solved plate.
4. The plate leaves seat 4 at frame 25. Strong impacts at ticks 78, 117
   and 163 after release drive sound, dust and marks. At 30 Hz these
   first show at frames 45, 55 and 66. The plate holds from tick 233
   (frame 84). Comparing the 288 distinct vertices at all 620 ticks
   against the triangulated ground gave less than 0.66 mm intrusion.
   Run `python -B tools/art/court/spur_ground.py <trace-directory>`
   to repeat that check on the study strip. The test allows up to
   1 mm of intrusion at any tick and 1 mm of air at rest because the
   solver interpolates a 5 cm grid. The measured final clearance was
   −0.064 mm.

## Cost and limits

Rail and rack plus fourteen plates use 21,672 LOD0 triangles per tank
in five groups, down from 23,520 in three. `spur_study.profile` uses
the [Ardent probe](ARDENT.md) with 24 stationary tanks. Median paired
cost of enabling the fittings, in ms for draw plus synchronous readback
at 1920 × 1080 on a plain floor, repeated twice per height

| Height | Original plates | Short plates |
| --- | --- | --- |
| 40 m | 0.398, 0.303 | 0.334, 0.356 |
| 150 m | 0.340, 0.305 | 0.297, 0.256 |

These timings exclude the new hull finish, field, marks and effects.
The passes overlap in cost. Measure a busy game view before deciding a
distance cut. The control stills remain at 40 and 150 m. At 18 m the
film provides an inspection view only.

The study camera also returned 8.540 ms intact and 11.739 ms burning
at 40 m, 10.482 and 12.806 ms at 150 m. The prior strip in separate
runs returned 8.273 and 12.157, then 9.183 and 14.202 ms. Both include
synchronous readback. The 150 m intact pass was slower by 1.299 ms.
The compared runs had different capture lengths. Do not attribute the
difference to one shader or to the plate meshes alone.

At 40 m the wheel rims and missing sheet are clearer. The panel turns
edge-on near frame 41. Check it broadside on either side of that frame.
At 150 m the hit flash is brief and the detached turret and fire carry
the change. Open faults include an almost rectangular foredeck, strips
of mottling near the turret, very dark airborne fittings, a level turret
landing, sharp track fade and repeated grass fans. The soft meadow and
the right-angle join to the field need another environment pass. The
shot does not establish live battle quality or PO acceptance.
