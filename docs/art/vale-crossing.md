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

## Visual check

Use the actual battle at 40 m and 150 m. Keep the charge, movement through the gap,
wall crossing, landing and regroup in view. Check the wall in both directions and
watch a soldier moving parallel to it. Check cleared cells against an intact section.
Look for boots intersecting stone, hands leaving the weapon and sideways sliding.
A close view can diagnose a failure. The PO judges the game cameras.
