# Height in line of sight: crests, folds and reverse slopes (v1: #1317 designed, not built; issues #1322-#1326, §14)

*The sim's line of sight has been 2D since #83: relief raises the ground Unreal draws, but it hides nothing.
This page makes the ground block sight. A ray from a man's eye to his target is blocked when the ground
between them rises above it, with the eye and the target at heights that come from what each man is doing
(standing, crouched, lying flat) or from the vehicle's class. It joins every check that already reads
`combat.md` §1's opacity, with no new state. Numbers: `data/combat_rules.json` → `height_sight` (§2.1).
Research, the prototype and the measurements: `docs/research/52-height-sight.md`.*

Design aim: **the ground decides who sees whom.** A squad behind a crest is out of sight and out of the fight;
a man on the crest sees the slope below him and is seen from all of it. Convex slopes have dead ground at their
foot, so a commander who wants to see the bottom of a hill posts his men forward of the top (the military
crest), and a defender who wants to stay hidden until the enemy tops the rise sits on the reverse slope. Lying
flat hides a man behind ground that a standing man is seen over. **Realistic in shape** (real eye heights, real
vehicle heights, ground as the map draws it), **fun first** in three places called out below: one height per
stance stands in for a whole body (§2.1), the test is pass or fail with no partial view (§2.5), and woods,
hedges and buildings keep their 2D rules whatever the ground under them (§2.5).

## 1. Terms
| Term | Meaning |
| --- | --- |
| cell, tick, opacity | as `combat.md` (Terms): 2 m cells, 1/20 s ticks, opacity ≥ 1 = no line of sight |
| `H(c)` | the ground height of cell c in metres: `GameplayGrid::heightAt` of the map's relief (`maps.md` §2, §3), 0 for a cell off the grid (§2.2) |
| sight height `h(s)` | the height above `H` of soldier s's eye when he looks, and of the point that must be seen when he is looked at (§2.1). One number per soldier per moment, used both ways |
| stance | standing, crouched or prone: which of the three heights an infantryman or engineer has (§2.1) |
| relief-blocked | the ray between two cells is blocked by the ground (§2.2) |
| hull-down | a vehicle whose sight point can be seen but whose hull cannot (§6) |

## 2. The rule (changes `combat.md` §1.2)

### 2.1 Sight heights (`combat_rules.json` → `height_sight`)
| Key | Value | Meaning |
| --- | --- | --- |
| `enabled` | true | false or the block absent: no relief test anywhere (the 2D rule, bit for bit) |
| `stance_m.standing` | 1.6 | eye of a standing man (adult male standing eye height is about 1.63 m, research §2) |
| `stance_m.crouched` | 1.1 | eye of a kneeling or crouched man |
| `stance_m.prone` | 0.4 | eye of a man lying flat, propped on his elbows behind a rifle |
| `class_m.<class>.sight_m` | mbt 2.4, ifv 2.6, apc 2.3, truck 2.5, artillery 2.3, aa 2.6 | a vehicle's sights: roof of the turret, cupola or cab (research §3) |
| `class_m.<class>.hull_m` | mbt 1.6, ifv 1.9, apc 1.9, truck 2.0, artillery 1.8, aa 1.9 | top of the hull: what is hidden when only the sights show (§6; not read before S-HLOS-2) |
| `aim_point_m` | 2.0 | height above `H(P)` of an indirect fire mission's aim point when the "observed" check looks at it (§2.4) |
| `hull_down.hit_mult` | 0.5 | hit chance of a direct shot at a hull-down vehicle (§6) |

**Which height a soldier has.** `h(s)` is read when a check runs, from state the sim already holds:

1. A ground **vehicle** (class mbt, ifv, apc, truck, artillery, aa): its class's `sight_m`, whatever it is doing.
2. An **infantryman or engineer** (and a generic soldier, who counts as infantry), the first that applies:
   1. **prone** (`stance_m.prone`): his suppression state is pinned (`combat.md` §4.3: lying flat; the same test
      as spotting's posture). A wounded man (`drills.md` §6) is hp 0, "dead for every other rule", and is never an
      observer or a target of any check in §2.4; he is prone only where the casualty rules ask for cover (§2.4);
   2. **standing** (`stance_m.standing`): he moved during the previous tick (the `moved` flag spotting reads)
      and the pace his squad moves by is `normal` or `fast`: the pace `movePace()` resolves to, so a broken squad
      counts as `fast` (`orders.md` §6.2), as spotting's posture already does;
   3. **crouched** (`stance_m.crouched`): otherwise. This is a man who moved at the `careful` pace (`orders.md`
      §3: half speed, hard to see), and every man who did not move: a rifleman holding still or firing from
      where he is (spotting's "stationary") is in this row.
3. A soldier **inside a building** (`buildings.md` §1) adds `slot floor × garrison.floor_height_m` (3.5) to the
   height of 2: an elevated rifleman on floor 1 at his window has `1.1 + 3.5 = 4.6` m. His ground is `H` of his
   slot cell (`buildings.md` §6.1: his position is its centre).
4. **Air** classes (helicopter, drone) are outside ground sight altogether (`combat.md` Terms); passengers aboard
   a carrier are never observers or targets (`transport.md` §6). Neither reaches this rule.

**Realism vs fun.** One height per stance, used both for the eye and for the point seen, is a stand-in for a
body: a standing man is seen when his eyes would be, so a crest that hides him to the brow hides him. It keeps
sight symmetric (§4), which players read as fair: "if I can see him, he can see me". The careful pace counts as
crouched because that is what it is for (orders.md §3 already makes him hard to see); a man who stands still is
crouched rather than standing because a man under fire who stops gets down.

### 2.2 The relief test
For a ray from cell A to cell B with sight heights `hA` and `hB` (A ≠ B; A = B is never blocked):

```
if B.x < A.x or (B.x == A.x and B.y < A.y):      (losOpacity()'s own end order, unchanged)
    swap A and B, and swap hA and hB with them
D  = B − A                       (cells, signed 64-bit integers)
H(c) = heightAt(c) on the grid, 0 for a cell off it (as terrainOfCell() treats it as open ground)
L2 = D·D                         (> 0)
zA = H(A) + hA                   (Scalar, one add)
zB = H(B) + hB
for each intermediate cell c of combat.md §1.1's walk from A to B, in walk order:
    t = (c − A)·D                (64-bit integer, 0 < t < L2 for every intermediate cell)
    f = Scalar(t) / Scalar(L2)
    z = zA + (zB − zA) × f       (Scalar: subtract, multiply, add, in that order)
    if H(c) > z: the ray is relief-blocked; stop
```
- `z` is the ray's height above the point of the A→B line nearest c's centre; `H(c)` is sampled at the cell
  centre (`maps.md` §2's relief is smooth, so the sample is the ground).
- The ends never block: A's and B's own ground is under the eye and the target.
- "Greater than", not "greater or equal": ground exactly at the ray's height does not block.
- Integers: for maps up to 4,096 m (2,048 cells a side), `L2 ≤ 2 × 2048² = 8,388,608 < 2²⁴`, so `Scalar(t)` and
  `Scalar(L2)` are exact; the loader caps a map at that size (`maps.md` "Coordinates"). A hand-built test grid or a
  ray end off the grid can exceed it; the conversion then rounds to nearest, which is still the same bits on every
  platform, so nothing more is needed for determinism (the exactness only keeps the worked examples simple).

### 2.3 With the opacity sum
`losOpacity` (`los.h`) gains two inputs, `hA` and `hB` (in the order of its `a` and `b`), and runs the relief test
inside its existing walk, before a cell's terrain and feature terms:

- **Relief-blocked: the result is exactly `1`**, and the walk stops at the blocking cell. Every caller only
  compares the opacity with 1 or uses `1 − min(opacity, 1)` (§2.4), so 1 means "no line of sight" and nothing
  else. Weather adds its `k × L` term after it (`weather.md` §4.1), so a relief-blocked ray under weather reads
  `1 + k × L`; still blocked.
- **Not relief-blocked: the built sum, the same bits as now** (terrain, features with peek and the elevated
  rule, smoke, the exemption of `indirect-fire.md` §1.1).
- **No heights given** (the default for both, written as a negative value): no relief test, the built bits. The
  test runs only when **both** heights are ≥ 0; one negative height means none. Without a grid, or with
  `height_sight` absent or `enabled` false, the World passes none.

### 2.4 Which checks read it
Every sight check passes heights except the two noted. The pair is (the one at the ray's first argument, the one
at its second), as the call already orders them.

| Check (as built) | Where | Heights |
| --- | --- | --- |
| spotting, `spots()` (`combat.md` §2.1) | `world.cpp` | `h(O)`, `h(T)` |
| the crossing cue, `knownEnemySees` (#1286, #1306) | `world.cpp` | `h(O)`, and `h(T)`: with a projected pace (#1306), an infantryman or engineer is judged moving at that pace as `movePace()` resolves it (broken: fast), so standing for `normal` or `fast` and crouched for `careful`; pinned is not projected, as the #1306 ruling says for the posture; a vehicle has its `sight_m`. Without a projected pace, `h(T)` as now |
| target choice and `canEngage` (`combat.md` §2.3) | `world.cpp` | `h(S)`, `h(T)` |
| hit chance, `fire()` (`combat.md` §3.3: `p × (1 − min(opacity, 1))`) | `world.cpp` | `h(S)`, `h(T)` |
| command-guided missile at impact (`vehicles.md` §10.5: the operator must see the target) | `missile.cpp` | `h(shooter)`, `h(target)`, both now |
| fire-and-forget missile's smoke check | `missile.cpp` | **none**: the missile flies above the ground line and its seeker looks down; relief does not lose it |
| indirect fire "observed" (`indirect-fire.md` §1) | `indirect.cpp` | `h(o)`, and `aim_point_m` above `H(cell(P))` |
| `coverRank(c, q)` "hidden" (`formations.md` §11.1) | `world.cpp` | gains a height for c, default `stance_m.crouched`; q is always `stance_m.crouched`. Its callers below |
| ↳ formation cover slots (`rank`, `hidden`), taking cover, `soldierCoverRank`, `soldierCoverRankAgainst`, the best cover near a man | `world.cpp` | c crouched (the default) |
| ↳ casualties: the crawl (`startCrawl`), the drag, and `nearestSafeCell` for both (`drills.md` §6) | `world.cpp` | c `stance_m.prone`: a wounded man lies flat |
| ↳ smoke on the move, the "open crossing" test (`drills.md` §5): `coverRank(x, q)` and its `sightOpacity(q, x)` | `world.cpp` | crossing point x `stance_m.standing` in both, threat q crouched; the leader's own test (`coverRank(lead, q)`) c crouched |
| simcli's `screenBlocked` count (`sightBlocked`, a tool statistic) | simcli | **none** (it measures smoke, not ground) |

Spotting's range factor `(1 − min(opacity, 1))` and the hit chance's need nothing more: a relief-blocked ray is
opacity 1, so both are 0, exactly as for a ray through 50 m of wood.

**Why the aim point is 2 m up.** A mortar burst throws its flash and smoke well above the ground, so an observer
sees a round land just over a low fold; 2 m keeps a real reverse slope unobserved (a crest higher than the ray at
2 m) without making every dip in a field a blind spot for the mortar.

**Why taking cover reads crouched.** A man choosing a cover cell is getting down; the threat is a remembered
point, not a man with a known stance. With relief in `coverRank`, dead ground counts as "hidden" (rank 2), so
`take_cover` and the drills now send men into folds and behind crests with no new rule. The cover rank is also what
Unreal's cover indicators and move-drag ghosts show (`soldierCoverRank`, formation slots), so those change with it
(U-HLOS, #1325, checks them). The open-crossing test passes standing for the crossing point in both its calls:
with crouched in `coverRank`, a point hidden only from a crouched man would count as cover and the standing men
crossing it would get no smoke.

### 2.5 What it does not do (v1)
- **Features keep their 2D rules.** Woods, hedges, walls, buildings, props and smoke block as now, whatever the
  heights of the ends: a man on a hill does not see over a hedge or a wood in the valley below (except upstairs,
  `buildings.md` §7.2, unchanged). Sight over features from high ground is §15's first "not yet": it needs a height
  per feature and per tree, and it would let a crest overlook the whole village.
- **No partial view.** The test is pass or fail at one height. A standing man whose legs are hidden by a fold is
  seen as a whole; one whose eyes are hidden is not seen at all. Vehicles are the one exception (§6).
- **The ground is the map's static relief.** Crater depth and the rubble spill of `destruction-v2.md` §9
  (`World::groundHeightM`) are not read: they are under 1 m, they already give cover through their overlays, and
  keeping `H` static keeps the test free of state (§4).
- **No height in movement, range or blast.** Distances stay 2D, as now.

## 3. Ground heights: which field
**The sim reads `GameplayGrid::heightAt`, the relief of the map file** (`maps.md` §2: the highest parabolic ridge
contribution, 0 elsewhere), fixed for the battle. It is already in the grid fingerprint (`GameplayGrid` hash), so
the heights a battle plays on are the heights its replay and its hash were made with.

**Map 01 and proof court:** Unreal draws the ground from the same cells (`ContentionMapMesh.cpp`: each mesh
corner is the mean of the four cell centres around it), so the drawn crest is the sim's crest to within a few
centimetres on the ridge's steepest grade (10 %, `maps.md` §2). What the player sees is what the sim does.

**Brodek Vale:** the drawn landform is Codex's art grade laid over the sim's heights (#933), and #944 measured
14.6 % of its 1 m vertices more than 1.2 m from the sim's ground, up to 3.3 m: the Mill Lane cut is drawn 3 m deep
and is flat in the sim; the folds west of the water meadow are drawn 3 m higher. 1.2 m is more than the gap
between a crouched and a prone man (0.7 m), so with this rule the Vale would show men hidden by a drawn crest that
the sim does not have, and the reverse (golden rule 3). **This design does not need #944 to be built** (map 01
is consistent), **but the Vale must not be played with height in sight until #944 is resolved**: either the sim
takes its heights from the grade (a height grid file for `brodek_vale`), or the grade is capped to the sim's
ground. §12 rules on the Vale crossing.

## 4. Determinism
- **Integers and `Scalar` only**, in the order written in §2.2: one integer dot product, one division, one
  subtraction, one multiplication and one addition per cell, all IEEE single precision (`Scalar` is `float`;
  simcore builds with `-ffp-contract=off` and `/fp:precise`, so no fused multiply-add). No `sqrt`, no trigonometry.
- **Symmetric**: the ray is always computed from the lexicographically smaller end, with that end's own height
  (§2.2), exactly as `losOpacity` already orders its sum. So `los(A, hA, B, hB) == los(B, hB, A, hA)` bit for bit,
  and a man who sees another is seen by him (when their stances are those heights).
- **Stable order**: the walk is `combat.md` §1.1's, unchanged; no new container.
- **No new state.** Heights come from the grid (hashed in the grid fingerprint) and from state already in
  `World::stateHash()` (suppression state, `moved`, the squad's pace, wounded, slot building and floor, unit
  class). Nothing new is stored, so `stateHash()` and the snapshot format are unchanged.
- **Data**: the `height_sight` block joins `DataTables::contentHash()` when the sim reads it (S-HLOS-1), **only
  when it is present and `enabled` is true**, as `man_target` is hashed only when enabled: data with the block
  absent or switched off keeps today's hash. Until S-HLOS-1 it is inert (the loader reads named keys only).

## 5. Cost and budget
Spotting runs every 5 ticks for every observer and every enemy whose distance passes the range test, and each
such pair whose concealment leaves a range walks the ray (`combat.md` §2.1). The relief test adds one height read,
an integer dot product and four float operations to each cell the walk already visits, and it can stop the walk
early. Measured on a scratch build (§9.1): **+28 % on the slice and +23 % on a Brodek Vale battle** with the test
computed on every ray and its result thrown away (the upper bound); about +9 % on the slice and −3 % on the Vale
with the rule on, because blocked rays stop early. In absolute terms that is 0.07 ms a tick on the slice and 0.13
ms on the Vale fight, against a 50 ms tick.

**Budget (S-HLOS-1's acceptance):** on the timing set of research §4.1 (slice seeds 1–4 and the Vale advance
seeds 1–4, interleaved, one run at a time), the mean simcli ms per tick with the rule on is at most **1.35 ×** the
same binary's with `enabled` false; the runs with no grid or a flat one (movement, armed, mortar duel, demo) are
within **1.05 ×**. No cache is needed to meet it.

**Allowed shortcut (same result).** The sim may skip the relief test of a ray when no cell can block it: with
`Hmax` the highest `H` of the grid (computed once when the World gets its grid), a ray with
`Hmax ≤ min(zA, zB) − 0.01` cannot be relief-blocked. Proof: every intermediate cell has `0 < f < 1`, so the
exact ray height is at least `min(zA, zB)`, and the three rounded operations move it by less than 0.001 m for any
height under 1,000 m (a float's spacing there is 6.1e-5 m); `H(c) ≤ Hmax < z`. The same holds per 64 m chunk
(`kChunkCells`) for a coarse-then-fine walk. On a flat map (`Hmax` = 0, every sight height ≥ 0.4) every ray skips
the test. A cache per cell pair or a horizon map is **not** wanted: soldiers move every tick, and the budget is met
without one.

## 6. Hull-down (S-HLOS-2: designed, built after S-HLOS-1)
A vehicle shows its sights before its hull. When a direct shot is resolved (`World::fire`, the same place as
`combat.md` §3.6's factors) against a target vehicle V that the shooter S sees (the ray at `h(S)`, `sight_m(V)`
is not relief-blocked), the sim runs the relief test once more with V's height set to `hull_m(V)`. If that ray is
relief-blocked, V is **hull-down** against S:

```
p = p × hull_down.hit_mult        (0.5)
```
applied as one more multiplication right after the built line `p *= (1 − min(opacity, 1)) × cover.hit_mult`
(`combat.md` §3.3; a vehicle's cover row is `none`, hit_mult 1) and before the shooter's `acc_mult`.
- Only relief makes a vehicle hull-down; a wall or a hedge does not (they have no height, §2.5).
- Spotting is unchanged: a hull-down tank is spotted at the range of a stationary tank (its posture already says
  so). Its own fire is unchanged: its gun is at its sights.
- Missiles keep the `p` they launched with (`vehicles.md` §10.5), so hull-down at launch counts and hull-down at
  impact does not. No new draw; RNG order unchanged.
- One extra ray per shot at a vehicle, not per spotting pair: negligible.

**Why 0.5.** A tank hull-down shows its turret front, about a third to a half of its frontal area, and the best
armour it has; the sim has no hit location yet, so the whole effect is one factor on the chance to hit. Fun first:
it makes a crest a tank position and gives a player a reason to stop a tank just short of the top.

## 7. Fire
- **Direct fire uses the same test.** A shooter picks only targets it sees (`combat.md` §2.3), and the hit chance
  multiplies by `1 − min(opacity, 1)`, so a relief-blocked target is never picked and never hit.
- **A target that drops behind a crest.** Bullets and shells are resolved in the tick they are fired (no flight
  time), so no shot is in the air when the target moves. The shooter's next shot re-checks spotted and sight when
  it is ready to fire (`combat.md` §2.3): the target is dropped and the shooter picks again. His side still
  counts him spotted for `memory_s` (3 s), but that alone lets no one shoot at him (`canEngage` needs sight).
- **Missiles.** Command-guided: the operator must see the target at the impact tick, now with relief, so a
  target that drives behind a crest during the flight is lost (`MissileLost`, reason guidance), as one hidden by
  smoke is. Fire-and-forget: unchanged (§2.4).
- **HE.** Direct-delivery HE (`fireHe`, `indirect-fire.md`: a tank's HE, the `agl_40` grenade launcher) has no
  opacity factor; it scatters and bursts. Sight gates it only through target choice and `canEngage`, which now
  read relief: an HE gunner never picks a target behind a crest. Hull-down (§6) lives in `World::fire` and does not
  apply to `fireHe` shots (a burst beside a hull-down vehicle is a blast, not a hit on its turret). Indirect fire
  needs no sight of its own; its "observed" check reads relief at the aim point's 2 m (§2.4), so a reverse slope
  is an unobserved target (`indirect-fire.md` §1).
- **Shots do not hit the crest.** A blocked ray is not fired, so no round strikes the ground in between; there
  is no ricochet or grazing fire in v1.

## 8. Worked examples
Expected values are computed in `Scalar` as §2.2 writes them (`docs/research/52-height-sight-examples.py`).

### 8.1 A bank across the line
A 256 × 64 open grid, all heights 0 except column x = 100 (every y) at 1.3 m. O in cell (50, 32), T in cell
(150, 32): D = (100, 0), L2 = 10,000. The only intermediate cell that can block is (100, 32): t = 5,000,
f = 0.5, `z = (zO + zT) / 2`.

| O | T | z at the bank | Result |
| --- | --- | --- | --- |
| crouched 1.1 | standing 1.6 | 1.35 > 1.3 | **seen** (by 5 cm) |
| crouched 1.1 | crouched 1.1 | 1.1 < 1.3 | relief-blocked |
| crouched 1.1 | prone 0.4 | 0.75 < 1.3 | relief-blocked |
| standing 1.6 | standing 1.6 | 1.6 > 1.3 | seen |
| MBT 2.4 | prone 0.4 | 1.4 > 1.3 | seen |

The same ray walked from T to O gives the same results: §2.2 always starts from the smaller end, (50, 32).

### 8.2 The crest, the military crest and the dead ground
A ridge as `maps.md` §2 builds one, crest along a column: every row of cells has `H(x) = 8 × (1 − d² / 160²)` for
`d = |(2x + 1) − 601|` m < 160 m, else 0 (map 01's ridge, height 8 m and half width 160 m, laid north–south; cell
x = 300 is the crest, H 8.0; x = 340 is H 6.0; x = 360, 3.5; x = 370, 1.875; x = 380 and beyond, 0). Every man is
crouched (1.1 m) on the same row.

| Observer | Target | Result | First blocking cell (H, ray z) |
| --- | --- | --- | --- |
| crest x = 300 | x = 340 (80 m down) | seen | |
| crest x = 300 | x = 350 (100 m) | seen | |
| crest x = 300 | x = 370 (140 m, near the foot) | relief-blocked | x = 317 (7.639, 7.613) |
| crest x = 300 | x = 380 (160 m, the foot) | relief-blocked | x = 314 (7.755, 7.700) |
| crest x = 300 | x = 400 (200 m, the flat beyond) | relief-blocked | x = 321 (7.449, 7.420) |
| forward x = 330 (60 m down, H 6.875) | x = 370, 380 or 400 | seen | |

A parabolic ridge is convex everywhere, so its upper slope hides its foot from a man on the top. A man 60 m down
the forward slope sees all of it: that is the military crest (research §1). The same rays run the other way: a
crouched man on the flat at x = 400 does not see a crouched man on the crest. Behind the crest is the reverse
slope: from x = 400 a tank's sights (2.4 m) see a standing man at x = 290 (20 m behind the top) and not at
x = 285 (30 m behind) or x = 280.

### 8.3 Map 01: the crossing tank (`crossing.md` §2)
The EDP tank at (900, 680) stands on the ridge's south flank: `H` = 7.52 m, sights 9.92 m above 0. The lane is
the main road at x ≈ 513, between the hedge rows (y 618–742), where `H` rises from 0 to 4.3 m onto the ridge's
west end. With relief, the ridge's west end lies between them. Sampled every metre of road (research §4.3), the
2D rule shows the tank the road at y 620–657, 664–741 and 750–751; with relief it sees a standing
man only at y 620–627, a crouched man at 620–621, a man lying flat nowhere, and the Bulwark (APC, 2.3 m) at
y 620–637 and in four gaps between y 670 and 697 that add up to 12 m. The lane of the crossing test closes. §12
says what changes.

## 9. Measured (prototype on `main` a35811a)
A scratch copy of simcore with §2's test in `losOpacity` and the stance heights of §2.1 behind an environment
switch (switch off: every reference value of `main`, checked). Details, scripts and the timing table: research §4.

### 9.1 Cost
| Run (seeds 1–4 × 2, one at a time) | 2D (main) | test on every ray, result ignored | rule on |
| --- | --- | --- | --- |
| slice, ms per tick (mean / median) | 0.253 / 0.217 | 0.324 / 0.294 | 0.276 / 0.223 |
| Vale advance (`--advance-to 510,512`, 6,000 ticks) | 0.582 / 0.487 | 0.717 / 0.608 | 0.566 / 0.442 |

The slice walks 4.2 million rays a battle, 160 cells each; the Vale fight 1.3 million of 219 cells. The rule-on
runs play different battles, so only the middle column is a like-for-like cost.

### 9.2 How much ground hides
Random pairs 50–400 m apart anywhere on the map (20,000 each), the share that the 2D rule leaves clear and the
relief then blocks:

| Map | both standing | both crouched | both prone | MBT on a standing man |
| --- | --- | --- | --- | --- |
| map 01 (one 8 m ridge) | 5.5 % | 7.8 % | 13.3 % | 4.3 % |
| Brodek Vale (ten ridges, 9–34 m) | 10.6 % | 17.4 % | 39.2 % | 7.3 % |

### 9.3 The slice
Seeds 1–1,800 (`--scenario slice --ticks 36000 --ai 0,1`, every game decided), `main` a35811a against the
prototype with the rule on: **ADC wins 46.6 % of decided games on `main` and 46.1 % with height in sight** (838 to
830 of 1,800; 95 % interval ±2.3 points), sets of 600: 46.2 / 45.8 / 47.7 to 46.3 / 46.8 / 45.2. Median battle
15.8 to 15.7 min; mean dead ADC 53.8 to 53.6, EDP 51.2 to 51.3. Every seed's hash changes and 742 winners flip:
the battles are re-rolled, not tilted. The slice stays inside the 44–52 % band (`slice.md` §9.10); the rule needs no
balance lever.

## 10. Reference runs that will move
`docs/determinism-runs.md`. S-HLOS-1 adds the `height_sight` block to the content hash, so **every `--data` run
moves by hash** (13 of the 15: movement and pathbench read no data). The sim lane's ablation splits it as before:
the new binary on a data copy without the block must return `main`'s values on all 14 simcli runs. With the block
and its hash term, the prototype's play changed in **7 runs** and held in 7:

| Run | Plays differently? | Why |
| --- | --- | --- |
| movement, armed, demo | no | no map file: no grid (movement, armed), or no ray that crosses ground above its ends (demo: 14,912 rays, none relief-blocked) |
| map 01 | no | the forces are out of each other's range for its 2,400 ticks: no ray is walked |
| mortar duel | no | an open flat grid |
| breach | no (3,840 rays relief-blocked, outcome the same) | the charge is placed and blown before the ridge matters |
| crossing | no (every ray of its 18,000 ticks relief-blocked, outcome the same) | no orders: the platoon never leaves the copses, which the woods already hid |
| map 01 battle, smoke | yes (seed 1: dead ADC:EDP 2:36 to 37:1) | EDP's eastern squads advance over the ridge; who sees whom first on its convex slope changes |
| hold_wall, AI vs AI, village garrison, slice, delegate | yes | fights on or across the ridge's flanks (village garrison: half its 374,000 rays relief-blocked) |

The map 01 battle's swing is one seed of a fight that is decided by who sees first; §9.3 is the measure that
counts. The crossing run holds because nothing moves in it; the crossing test as a player plays it does not
hold (§8.3, §12).

## 11. Overlap with #829 (ditches, sunken lanes, folds, orchards)
**Two designs.** This page is the sight rule over whatever height field the map has. #829 is about the shapes
the map format cannot yet make: the relief of `maps.md` §2 only raises ground (`max(0, …)` of ridges), so a ditch
or a sunken lane, which is ground *below* its surroundings, needs a new map entry (a cut along a polyline with a
depth and a floor width), plus the cover, movement and drawing rules #829 lists. A **fold** needs nothing new: it
is a low ridge entry, and with this rule it hides. So: #829 builds on S-HLOS-1 and stays Post-slice; the "ground
fold" row of its table is answered here, and its ditch and sunken lane get their sight from §2 once the cut entry
exists. Its orchard row is unrelated to height.

## 12. The crossing, and a crossing on the Vale
- **Map 01.** With relief, the tank at (900, 680) no longer watches the lane (§8.3): the ridge it stands on hides
  the road from it. The crossing test was placed by the 2D rule; it is re-sited **right after S-HLOS-1 merges**
  (#1326: a data change to `scenario_crossing.json`, the tank's place re-measured with research §4's oracle built on
  the merged rule, so the lane is again about 110 m of road at 350–400 m). Between the two merges the crossing has
  an easy lane. Until S-HLOS-1 the crossing plays as measured in `crossing.md` §8, and in that version the tank
  shoots through ground the player can see drawn: the inconsistency #1317 was opened for.
- **Brodek Vale: yes, once two things are done.** A crossing on the Vale becomes possible when (1) S-HLOS-1 is
  built, so its hills hide, and (2) #944 is resolved, so the hills the player sees are the hills the sim has
  (§3). Then the Vale's lanes and folds make the covered approaches that map 01's hedges make now, and a Vale
  crossing needs its own placement and measurement (route, tank site, the same oracle). Not before: with only (1),
  the Mill Lane cut would be drawn 3 m deep and be flat in the sim, so a carrier hidden on screen would be shot.

## 13. Tests the sim must pass (T-HLOS)
- **T-HLOS-1 (bank, §8.1):** the five rows of §8.1's table, each as `losOpacity` with the two heights: seen = the
  built 2D opacity (0 here), blocked = exactly 1. Each also with the ends swapped and the heights with them: the
  same bits. With no heights given: 0 for all five.
- **T-HLOS-2 (crest, §8.2):** the six rows of §8.2's table on a 512 × 64 grid built with `setHeight` from the
  formula (every row y alike), evaluated as `maps.md` §2's exact form does (integers, then one double multiply and
  divide, then `Scalar`), as the research script does.
- **T-HLOS-3 (stance in spotting):** a 256 × 64 open grid, heights 0 except column x = 87 (every y) at 1.3 m,
  `combat_rules.json` loaded. O a generic (unarmed, infantry) soldier of player 0 alone at (101, 65) m (cell
  (50, 32)), stationary; T a generic soldier of player 1 at (249, 65) m (cell (124, 32)), 148 m away, so the bank
  is half way (t / L2 = 37 × 74 / 74² = 0.5). Every case is in range without the bank (R = 400 × posture: 240 m
  stationary or careful, 400 m at the normal pace, 160 m pinned, all ≥ 148 m), so only the bank decides.
  Each case runs 200 ticks. (a) T is ordered at tick 0 to `Move` to (249, 115) m at the normal pace: spotted at
  the first spotting tick after he moves (standing 1.6 against crouched 1.1: z ≈ 1.35 > 1.3 on every ray of the
  walk, since the bank stays half way). (b) The same Move at the careful pace: not spotted in 200 ticks (crouched:
  z = 1.1 < 1.3). (c) T stationary: not spotted in 200 ticks. (d) The Move of (a) with T kept pinned for all 200
  ticks (the suppression tests' way of pinning a man, re-applied so recovery cannot unpin him): not spotted
  (prone). Each case with the bank removed: spotted within the first 10 ticks after he moves (or, for (c), at
  tick 0).
- **T-HLOS-4 (garrison floor):** a building whose slot cells stand on ground at H 0, a 2.5 m bank half way to a
  crouched enemy 100 m away on open ground: a man in a floor 1 slot sees him (z = (4.6 + 1.1) / 2 = 2.85 > 2.5),
  a man in a floor 0 slot of the same facade cell does not (1.1 < 2.5).
- **T-HLOS-5 (fire):** two armed rifle squads 150 m apart on open ground with a 2 m bank between them and every
  man stationary: no `Shot` in 600 ticks. Remove the bank: shots begin within 5 ticks (T-SPOT-3's shape).
- **T-HLOS-6 (missile):** a command-guided missile whose target drives behind a 3 m bank during the flight is lost
  with reason guidance; the same flight with a fire-and-forget missile is not lost to relief.
- **T-HLOS-7 (observed):** an open grid, observer o crouched (stationary) at cell (50, 32), aim point P at the
  centre of cell (150, 32) (200 m, inside his 400 m eye), a bank across column x = 135 (30 m before P): ray height
  there `1.1 + (2.0 − 1.1) × 0.85 = 1.865`. Bank 3 m: P is not observed. Bank 1.3 m: observed.
- **T-HLOS-8 (off):** through the World (the switch is the World's: `losOpacity` itself never reads `enabled`),
  with `enabled` false or the block absent: every T-LOS, T-SPOT and T-HLOS-3 to 7 case behaves as built (T-HLOS-3
  to 7: as with the bank removed), and the 14 simcli reference runs give `main`'s values, hashes included (§4).
- **T-HLOS-9 (shortcut):** if the sim implements §5's shortcut, a flat 512 × 512 grid walks no relief test (a
  counter or a test hook), and T-HLOS-1 to 7 are unchanged with and without it.
- **T-HLOS-10 (hull-down, S-HLOS-2):** a 256 × 64 open grid, MBT S in cell (50, 32), MBT V in cell (100, 32)
  (100 m), a bank across column x = 75 at 2.1 m:
  V is seen (z at the bank 2.4 > 2.1), and hull-down (to V's hull: (2.4 + 1.6) / 2 = 2.0 < 2.1), so a shot's p is
  half that of the same shot with the bank at 1.9 m.

## 14. Build order and issues
All filed into `Post-slice` without `ai-ready` (the lead moves them; see §12 for why S-HLOS-1 matters to the
crossing test).
1. **#1322 validator (`role:lead`)**: §2.1's cross-field checks that a schema cannot make: `prone < crouched <
   standing`; `hull_m ≤ sight_m` for every class; every ground vehicle class of `unit_classes` has a `class_m` row
   and every row is one. Merged before S-HLOS-1 reads the block.
2. **#1323 S-HLOS-1 (`role:sim`)**: §2–§5, §7 and T-HLOS-1 to 9; reads `height_sight` into `CombatRules` (content
   hash); exposes `h(s)` for Unreal; reference runs and the 1,800-seed slice soak in the PR.
3. **#1326 crossing re-site (`role:design`)**: §12, right after #1323.
4. **#1325 U-HLOS (`role:unreal`)**: the LOS overlay (`ContentionHUDOverlays.cpp`) passes the selected soldier's
   `h(s)` and a standing target, so its rays turn blocked where the sim's do; check on map 01 that the crossing cue
   (#1257) matches. No new drawing: map 01's ground is already the sim's.
5. **#1324 S-HLOS-2 (`role:sim`)**: §6 and T-HLOS-10, after #1323.
6. **#944** (exists): the Vale's ground, before any Vale scenario uses height in sight (commented). **#829**
   (exists): ditches and sunken lanes build on #1323 (§11, commented).

## 15. Not yet
- Sight over features from high ground (a height per hedge, wall, building and wood; trees' crowns): the step that
  gives map 01's ridge its overwatch of the village (`maps.md`, Ridge row).
- Partial exposure for men (crest cover: a man whose body is hidden and whose head is not gets cover, as hull-down
  does for vehicles).
- Height in distances, ranges and blasts; plunging and grazing fire; rounds that strike the crest.
- Crater depth and rubble in the height field (`destruction-v2.md` §9).
- Ditches, sunken lanes and banks as map entries (#829, §11).
