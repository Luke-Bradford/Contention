# Ardent at the field turn

19 December 2026 · #916 · Unreal 5.8 staging · no HUD

In `Saved/Art/index.html?trees`, **Before** is the [previous cut
field](PASTURE.md) with [short armour](SPUR.md). Compare **Now**
at 150 m for the headland, worn bends and young growth. At 40 m
check the green strip, the displaced soil beside the running gear
and the separation of barrel, armour and deck. **Hit** and **Wreck**
use the same new take. **Fallen** remains a separate oak end pose.

**Tank film** (`?armour`) plays one prescribed penetration, cook-off
and launch. The camera and projectile outcome are fixed. The plate and
turret follow separate rigid contact calculations. Sound comes from
the existing verified guide cuts. All three views play the same trace.
There are no new damage, cover, sight or movement decisions. **Battle
tank** shows #1187 in Vale at 15:24 UTC, with a loose Spur plate below
and left of the tank. The new turret solver and paint are staging only.

## Reading the film

| Event | First visible frame at 30 Hz | Source |
| --- | ---: | --- |
| Side plate struck | 25 | Spur steel trace |
| Turret released | 30 | Study input |
| Sheet hits the ground | 45 | Tick 78 after the hit at 120 Hz |
| Sheet holds still | 84 | Spur |
| Housing hits the verge | 96 | Tick 524 after release at 240 Hz |
| Gun reaches the crown | 103 | Tick 582 |
| Rest confirmed | 119 | Tick 706 |

Frame numbers start at zero. The guide places audio on the actual
contact ticks. The housing and gun each drive a separate soil mark,
clods and dust using position, impulse and slip. The standing stems
in the old drop patch are grouped by which contact reaches them first.
The scene still reserves this patch. A battle implementation needs
dynamic vegetation and pooled surface marks wherever pieces can land.

The earlier throw was hand fitted to this strip and came within
0.02 mm of the ground at rest. The purpose of the solver is to handle
other launches, attitudes and ground. The ground tests check vertices
against the rendered triangles. They cannot rule out intersections
through a triangle interior or between ticks.

## Handoff to Unreal

- Verify the private `Saved/Court/Keel916Kit/ring.txt` and the three
  source meshes against [the pins](keel_release.json). The file starts
  with 874, then the hull and detached Turret sockets, estimated centre
  above the ring, diagonal inverse inertia at unit mass, and 874 XYZ
  support offsets about that centre. All lengths are cm. See
  [the trace reader](keel_trace.cpp). The bounds centre would bias the
  pivot towards the muzzle. Use only with the matching Wreck13 top
  and ArdentDamage916 rack. Keep the old packages and hashes intact.
- Include `keel_flight.h`. Supply the battle's mounted ring pose
  in the **detached mesh axes**, actual launch and angular velocity
  to `CourtDoor::TurretFlight::release` only after the confirmed
  separation. Call `tick` at 240 Hz with a world XY ground sampler
  returning the height and upward unit normal in the same space.
  An optional `above` predicate must conservatively reject only points
  more than 0.15 cm clear. Use the ring position returned in
  `pose().hinge` minus the rotated top socket for mesh translation.
  Keep the rack attached at the ring. Stop sampling on rest.
- Keep the existing throw fallback on unavailable meshes, missing
  terrain or invalid release. This prototype handles a rigid rack
  and gun against ground only. No hull, building, tree, other debris
  or vehicle collision, yielding fittings, burial, flexible aerial or
  rigid body damage simulation. Air spin stays constant. The mass proxy,
  friction and rolling resistance are visual estimates for this soil.
  An inverted throw could land on accessories. Check that case before
  use in battle. No support table for another vehicle is implied.
- Share the [surface logic](keel_skin.py) with the moving plates
  only. The study changes the master in memory, preserving its hole
  and heat inputs. Keep the Run13 and Wreck13 turret pivots separate.
  The local gate and crop patterns belong to this particular strip.
  Map the principles to the actual plot, road, wetness, tree and
  damage records. Never tile the entire test across the map.

## Reproduce

From the repository root run the public tests with Python, NumPy and
a C++20 compiler available.

```powershell
python -B -m unittest discover -s tools/art -p test_ardent_contact.py
python -B -m unittest discover -s tools/art/court -p test_keel.py
```

For private verification follow [Spur](SPUR.md) and [Pasture](PASTURE.md)
in a fresh, physical Reload project. Keep the editor lock and continuous
60-second gap. Use absolute Path objects in Unreal. Let `root` be
the study folder under `Saved/Court`, with the Spur trace under
`root / "finalTrace"`. In a separate commandlet run
`keel_scan.scan(root)`. In the shell let `$s` refer to that study folder.

```powershell
python -B tools/art/court/keel_table.py "$s/geometry.json" "$s/table"
cl.exe /nologo /EHsc /O2 /std:c++20 "/Fo$s/trace.obj" "/Fe$s/trace.exe" tools/art/court/keel_trace.cpp
& "$s/trace.exe" "$s/table" "$s/flight.txt"
python -B tools/art/court/keel_clearance.py "$s/geometry.json" "$s/flight.txt"
python -B tools/art/court/brew_sound.py D:/Contention/work $s solved "$s/finalTrace" "$s/flight.txt"
```

Render `keel_study.record(root, root/"movie", root/"flight.txt")`.
For the oak use a fresh destination and add
`views=(150,40), samples=(0,), fallen=True`. For the prior field
use `spur_study.record` with `field=hay_field`. Keep 180 frames for
each film and encode with `brew_encode.py` as in [Brew](BREW.md).
The site updates the same ten WebPs and three MP4s.

## Checks and cost

Launch overrides after the output path take world velocity in cm/s and
spin in rad/s. The first row is the default. Only this row was filmed.

| Velocity | Spin | First reported contact | Rest confirmed |
| --- | --- | ---: | ---: |
| −390, −112, 1025 | −0.75, −0.85, 2.05 | 524 | 706 |
| −400, −112, 1035 | −0.23, 0.18, 2.35 | 543 | 808 |
| 274, −355, 946 | 0.54, 0.28, −1.67 | 485 | 973 |
| −408, −112, 1040 | 0.72, −0.66, 1.88 | 533 | 878 |
| −402, −107, 1015 | 0.18, 0.37, 1.79 | 499 | 912 |

The first sparse test missed the lower ring and rear overhang. The
revised five traces stayed within 0.01 mm intrusion on all 12,128
rendered vertices at 1,201 samples each. Standalone MSVC /O2,
eight sequential flights with field sampling, took 24–60 ms total
per group, from release to sleep. This excludes rendering and audio.

There are 185 trees, 1,748 shrubs and 11,250 ground plants,
up from 179, 1,619 and 11,250. Long grass increased from 139,952
to 240,680 triangles before culling. The soil material gained one
texture read. Monitor the cost of those blades and the field shader.

**Regression to investigate** — at 150 m with the wreck the median
draw plus one synchronous pixel read rose from 12.73 to 13.47 ms.
The intact view went from 9.91 to 9.78 ms. At 40 m the intact view
went from 10.21 to 9.81 ms and the wreck from 12.71 to 12.60 ms.
The 18 m diagnostic rose from 8.93 to 10.92 ms intact and from
13.12 to 13.30 ms with fire. These are individual commandlet runs
with forced detail, uncontrolled machine load and no game simulation.
Repeat in Vale with normal LOD, overlapping throws, smoke, active
fire and the full camera pan before making a budget decision.

The distant tree line still shows similar crowns, the tank has broad
rectangular surfaces and the wreck vent catches a hard orange edge.
The soil at 150 m reads more clearly than the smaller pieces. The
scene has no accepted photo match or PO verdict. Keep these items
open alongside live combat and audio integration.
