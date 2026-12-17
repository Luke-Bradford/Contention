# Vale infantry crossing (#916)

The PO rejected the Breach film. Keep the recording as a regression case. A passing route test
alone does not qualify a film for the gallery.

## Repeat the run

From the repository root, build simcore in Release and run the test binary with
`--test-case=*Vale breach*,*vertical cut*`. The first case uses the valley scenario on
Brodek Vale with seed 14 and no AI orders. Tick 100 spawns the engineers at (493, 483),
tick 167 orders a breach at (493, 497), and tick 873 sends the automatic formation to
(493, 517) at fast pace. The test samples every step to tick 1500, including the halt.
The other case sends a wedge west and east through a vertical cut.
Run `--test-case=*wall climb*` for the stationary plant, landing, a mid-climb
snapshot, both axes and directions, an explicit stop, a gap and a parallel route.

In the rejected run only two of eight passed through the three cleared cells. Six used
the remaining hedge. Some centres entered the part of west_4 beyond the last blocked
cell centre. Two follower slots landed in the churchyard wall. These are movement
errors and survive a change of camera or animation.

## Movement

* A foot soldier near a blocked building cell checks the closest polygon edge of the
  neighbouring buildings. A static bit per cell skips this work away from facades. Allow 32
  cm from the face for the body. An existing overlap may move out. A follower yields beside
  a facade if a teammate already occupies the space, except during door, ramp or charge
  work. Between converging followers the lower index has priority. A soldier at his goal
  keeps his place. The test uses a 60 cm minimum between centres on this specific advance.
  General crowd avoidance is still separate work.
* On a straight, contiguous engineer cut crossed by the leader's route, followers narrow by
  rank, wait if ahead and clear the far edge before spreading out. The approach is local to
  the cut. Each squad checks up to four waypoints either side of its current one. The grid
  still controls walkability. A remaining hedge or a low wall can still be crossed where the
  rules allow it. Corners, disconnected cuts and routes that miss the opening retain
  existing path following.
* Settled follower slots on walls, hedges and fences prefer adjacent open ground toward the
  leader. The halt preview uses the same placement rule. An explicit destination for the
  leader is still authoritative.
* Positions and goals can change replay hashes. The rules derive from the current grid,
  static faces, the squad path and existing breach records. No extra saved state or change
  to sight, weapon penetration, garrison capacity, material costs or vehicle paths.

## The wall is a separate action

After #1042 all eight crossed the hedge, but a fast man still covered the wall
cell in about 0.6 s. The presentation lifted him during that run. The back
slot of the automatic wedge remained on the approach side.

On a path across a standing wall, a foot soldier now slows down, stops before
the face and supplies a bearing for the Unreal pose. His centre holds still
through the plant, advances perpendicular to the wall with an eased start and
finish, then holds through recovery. The duration uses the cell width and
twice the wall height at walking speed. Running does not accelerate the lift.
He cannot pick a direct-fire target during this action. A gap has no such
action. Neither does an order to move parallel to a straight wall.

The action needs a moving squad with a path. It excludes a charge placer,
a dragger, pinned men and squads reacting to fire. An explicit stop or loss
of the wall cancels it on the next movement pass. It does not plan a detour
for an injured man. An isolated cell or corner uses the main movement axis.
Polygons, vehicles, fences and damaged wall states have different problems.

The last wedge slots at a wall or one cell short of it can fold inward on
the far side when the leader has gone well beyond it. Preview and arrival
use the same check. It looks for an open cell along a straight run. It does
not reserve space against another squad.

A climb in progress has a direction, takeoff offset, elapsed ticks and
duration. It contributes to the world hash. Snapshot version 30 stores
the climb. During a plant the centre is stationary while the underlying
walking pace is positive. A restored clock advances through that pause.
As with earlier version changes, the loader rejects version 29 snapshots.

For the seed 14 orders above, run `hedge_trace --vale-gap`. The leader
occupies wall row 254 on steps 1077–1119. Check the stationary positions
on either side of y = 509. The rear man leaves that row on step 1203.
All eight reach the far side by the halt. This is a single route with
no opposing orders. Building fire (#1048) changed the hash after filming.
The soldier positions in the two traces agree to four decimal places.

| Simulation | Tick 1200 | Tick 1800 |
| --- | --- | --- |
| `441351b` in the films | `11d32904f8592254` | `b6c37617c986c173` |
| `65fe546` with fire | `4522b08bf80150ef` | `177e8fda3cddaa1c` |

## Follow a gate the leader uses

The leader's normal path costs still decide whether to cross a wall or
walk through an opening. When that route passes between two standing wall
ends one to three clear cells apart, the followers narrow through the
opening. This works without an explosive breach record. The scan uses
the same local waypoint window and 24 m reach as the engineered cut. It
does not search the whole map or find an alternative gate for each man.

One unopposed example used a 2 m opening directly ahead of eight soldiers.
The leader walked through but seven followers started climbs. After fixing
the route, two men still turned back. With no known opponent the squad
had guessed a threat ahead and chosen shelter on the approach side.
The automatic search against a guessed threat now avoids walking back
through such a gate. Orders to move back through it still work. The cover
search against a known threat and the rules for dragging remain unchanged.

Use the wall gate test in `test_pathmove.cpp` to check both axes, opposing
directions, a single open cell, and a wider opening reached by a detour.
Check all eight positions through the passage and after the halt.
This test does not exercise a queue under fire or a blocked gate.

## Visual check

Use the actual battle at 40 m and 150 m. Keep the charge, movement through the gap,
wall crossing, landing and regroup in view. Check the wall in both directions and
watch a soldier moving parallel to it. Check cleared cells against an intact section.
Look for boots intersecting stone, hands leaving the weapon and sideways sliding.
A close view can diagnose a failure. The PO judges the game cameras.
