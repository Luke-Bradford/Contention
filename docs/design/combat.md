# Combat rules (v1: designed in #72; #12, #83, #84 and #85 built)

*Direct fire (v0, #12) is in `simcore/src/world.cpp` (`updateCombat`); every number it uses comes from
`data/weapons.csv` and `data/units.csv`. Line of sight and spotting (sections 1 and 2) are **built**
(#83: `simcore/src/los.cpp`, `world.cpp`). Cover (section 3) is **built** (#84: `coverAgainst` in
`los.cpp`, the hit and block rolls in `World::fire`, tests in `simcore/tests/test_cover.cpp`).
Suppression (section 4) is **built** (#85: `applyDamage` and `updateSuppression` in `world.cpp`, tests
in `simcore/tests/test_suppression.cpp`), with three parts deferred (4.7). All #72 numbers are in
`data/combat_rules.json` (schema `data/schema/combat_rules.schema.json`), and the sim issues that build
them are listed at the end. Where a rule says "(built)", it is in the sim; what is still to build is in
4.7 and "Not yet". Background and sources:
`docs/research/09-los-cover-suppression.md`.*

Design aim: **the fight is decided by position, not just range.** A squad that walks across an open
field into a machine gun gets pinned and shot; the same squad behind a wall survives, and a squad in a
hedgerow is invisible until it opens fire. Realistic in shape, fun first in the numbers (each number
that was bent for fun says so).

## Units in the world (built)
- A `SpawnSquad` command can name a **unit type**, an index into `data/units.csv`. The squad then
  gets the unit's `size`. Each member gets the unit's `hp`, and one weapon:
  - everyone carries the first weapon;
  - each further weapon goes to one of the last members, so a 9-man `rifle_556;lmg_556` squad is
    8 rifles and 1 LMG;
  - a one-crew vehicle uses only its first (main) weapon for now.
- A spawn without a unit type is a generic, unarmed 1 hp soldier. The movement benchmark uses these.
- Two soldiers are **enemies** when their squads have different `owner`s. A soldier's **class** is its
  unit's `class` column; `combat_rules.json` → `unit_classes` gives each class its sight and
  suppression settings. A generic soldier counts as `infantry`.

## Terms
| Term | Meaning |
| --- | --- |
| cell | a 2 m × 2 m gameplay grid cell (`kCellSizeM`); a soldier is in the cell its position falls in |
| tick | 1/20 s (`kTicksPerSecond = 20`); "N s" in data means `round(N × 20)` ticks |
| ground soldier | a soldier whose class has `air: false`. Air classes (helicopter, drone) are outside everything on this page for now |
| feature | a hedge, wall, building or hulk occupying a cell (from the map, #73; hulks later). At most one per cell |
| opacity | how much a ray is blocked, 0 = clear; **≥ 1 = no line of sight** |

---

## 1. Line of sight (built, #83)

LOS is a pure function of the grid and two cells: `los(A, B) → opacity`. It is 2D (no height) for
now: a later issue adds ridges and building heights.

### 1.1 The ray walk
The ray runs from the centre of cell A to the centre of cell B. It visits every cell the segment
passes through (a "supercover" line), in integer maths, so every platform gets the same cells:

```
dx = B.x - A.x, dy = B.y - A.y, sx = sign(dx), sy = sign(dy), nx = |dx|, ny = |dy|
(x, y) = A; ix = iy = 0
while ix < nx or iy < ny:
    a = (2*ix + 1) * ny        # when the segment crosses the next vertical cell edge...
    b = (2*iy + 1) * nx        # ...versus the next horizontal one (both scaled by 2*nx*ny)
    if a < b:   x += sx; ix += 1; visit(x, y)
    elif a > b: y += sy; iy += 1; visit(x, y)
    else:       # exactly through a corner: visit both side cells, then the diagonal one
                visit(x + sx, y); visit(x, y + sy)
                x += sx; y += sy; ix += 1; iy += 1; visit(x, y)
```

- `S` = the number of `visit` calls (B itself is the last one). **Intermediate cells** are the visited
  cells other than B. A and B are never intermediate. If A = B, opacity is 0.
- Visiting both side cells at a corner means a diagonal wall of features has no gaps to see through.
- The visited set is the same walked from either end, so `los(A, B) = los(B, A)`.

### 1.2 Opacity
Let `L` = distance between the two cell centres in metres, and `ℓ = L / S` the share of the ray in each
visited cell (2 m for a straight row; a little less on diagonals, where corner ties add cells).

```
opacity = Σ over intermediate cells c of:
            terrain[class(c)].opacity_per_m × ℓ
          + features[feature(c)].opacity      unless that feature has peek = true and
                                              c is within los.peek_cells of A or of B
```

"Within k cells" always means **Chebyshev distance** `max(|cx − ex|, |cy − ey|) ≤ k`.
LOS is **clear** when `opacity < 1`. Opacity is not clamped for the test; for use as a multiplier,
`clear = 1 − min(opacity, 1)`.

What blocks and what does not (values in `combat_rules.json`):

| Thing | Rule | Effect |
| --- | --- | --- |
| Open ground, road, track, field, marsh, water, urban ground | `opacity_per_m` 0 | never blocks (2D: crops and rubble do not stop sight) |
| Forest | `opacity_per_m` 0.02 | each metre of wood adds 0.02: **50 m of forest blocks sight**; 25 m halves visibility |
| Hedge | `opacity` 1.0, `peek` | blocks sight across it, **unless the hedge is within 2 cells (4 m) of either end**: a man right behind a hedge sees out and can be seen |
| Wall (stone/brick, ~1.2 m) | `opacity` 0 | low: does not block sight. It is cover, not a screen |
| Building | `opacity` 1.0, no peek | always blocks. (Firing from inside buildings is garrisoning, a later issue; building cells are impassable until then.) |
| Hulk (vehicle wreck, later) | `opacity` 1.0, `peek` | like a hedge you can also hide behind |

**Realism vs fun:** 50 m of forest is a summer European mixed wood (real sight lines vary 20–100 m).
Hedge "peek" stands in for stance and height, which the 2D model lacks: it makes hedgerows firing lines,
which is what they were (Normandy bocage), and it is easy to read on screen.

### 1.3 Worked example (LOS)
Observer O in cell (10, 50), target T in cell (110, 50): a straight row, L = 200 m, S = 100, ℓ = 2 m.
- A forest band covers x = 60..79 (20 cells, 40 m): opacity = 20 × 0.02 × 2 = **0.8**, clear, but
  visibility is multiplied by 0.2.
- Widen it to x = 60..89 (60 m): 1.2 → **blocked**.
- Instead a hedge at x = 108: within 2 cells of T, so it adds nothing; opacity 0, clear.
- Move the hedge to x = 100: 10 cells from T, 90 from O → adds 1.0, **blocked**.

### 1.4 Tests the sim must pass (LOS)
- **T-LOS-1 (forest depth):** 128 × 128 open grid, O = (10, 50), T = (110, 50). With forest at x = 60..79
  opacity is 0.8 (± 1e-4) and LOS is clear; with x = 60..89, 1.2 and blocked. `los(O,T) = los(T,O)`.
- **T-LOS-2 (hedge peek):** 256 × 128 open grid, hedge cells at x = 100 for all y. In every case the
  hedge lies strictly between O and T:
  (a) O = (10, 50), T = (101, 50) → clear (hedge 1 cell from T);
  (b) O = (10, 50), T = (110, 50) → blocked (hedge 10 cells from T, 90 from O);
  (c) O = (99, 50), T = (190, 50) → clear (hedge 1 cell from O).
  Replace the hedge with a building: (a), (b) and (c) all blocked (no peek).
- **T-LOS-3 (diagonal leak):** a diagonal line of hedge cells (k, 100 − k) for k = 0..100, O = (40, 40),
  T = (70, 70), both far (> 2 cells) from the line: blocked. The walk's visited cells for
  A = (0,0), B = (2,2) are exactly (1,0), (0,1), (1,1), (2,1), (1,2), (2,2) in that order, S = 6.

---

## 2. Spotting and engaging (built, #83)

A soldier can only shoot what **its side has spotted** and what **it can see itself**.

### 2.1 Spot range
For observer O and target T (enemies, both living ground soldiers):

```
R = unit_classes[class(O)].spot_range_m
  × unit_classes[class(T)].signature
  × posture(T)
  × (1 − concealment(T vs O))      # section 3.1: best of T's cell terrain and nearby features
  × (1 − min(opacity(O, T), 1))
O spots T  ⇔  opacity(O, T) < 1  and  distance(O, T) ≤ R
```

`posture(T)`, first that applies (`combat_rules.json` → `posture`):
1. **firing** (2.0): T fired a shot within the last `spotting.fire_reveal_s` (3 s);
2. **pinned** (0.4): T's suppression state is pinned (section 4), lying flat;
3. **moving** (1.0): T's position changed during the previous tick;
4. **stationary** (0.6): otherwise.

Spot ranges (`unit_classes`): infantry and engineers 400 m by eye; MBT and IFV 600 m (sights),
APC and AA 500 m, trucks and artillery 300 m. Signatures: infantry 1.0, trucks and APCs 2.0, IFVs and
AA 2.2, MBTs and artillery 2.5. Units with better optics (recon) need a per-unit column; a later issue.

### 2.2 When it runs
- Every `spotting.update_every_ticks` (5) ticks, on ticks where `tick % 5 == 0`, every living ground
  soldier O checks every living enemy ground soldier T. If O spots T, then
  `spottedUntil[owner(O)][T] = tick + round(memory_s × 20)` (3 s = 60 ticks).
- T is **spotted by side P** while `spottedUntil[P][T] ≥ tick`. Spotting is shared by the whole side.
- Broken and pinned soldiers still observe. The sim may skip pairs further apart than the largest
  possible R (`spot_range × signature × 2.0`) as long as the result is the same.

### 2.3 Engaging (changes the built target rule)
A shooter S may pick target T when T is a living, non-air enemy, `distance ≤ range_m` of S's weapon,
**T is spotted by S's side**, and **`opacity(S, T) < 1`**. Nearest such T wins; ties go to the lower
soldier index (as now). S keeps its target while it is alive and in range (checked every tick, as
now); spotted and LOS are re-checked **when S is ready to fire** (cooldown 0). If they fail, S drops
the target and picks again in the same tick.

### 2.4 Worked example (spotting)
Infantry O at cell (0, 50) in the open; infantry T at cell (51, 50), right behind a hedge at x = 50.
Distance 102 m. The hedge is within 2 cells of T, so opacity is 0, and it gives T concealment 0.6.
- T lies still: R = 400 × 1.0 × 0.6 × (1 − 0.6) × 1 = **96 m** < 102 m → not spotted.
- T fires: R = 400 × 1.0 × 2.0 × 0.4 = **320 m** → spotted at the next spotting tick, and stays
  spotted until 3 s after it stops firing plus 3 s memory.
- T is instead 20 m inside a wood (forest cell, concealment 0.5, 20 m of forest on the ray → 0.4):
  still, R = 400 × 0.6 × 0.5 × 0.6 = **72 m**; firing, R = 400 × 2.0 × 0.5 × 0.6 = **240 m**.
- An MBT moving in the open is seen by infantry at 400 × 2.5 × 1.0 = **1,000 m**.

### 2.5 Tests the sim must pass (spotting)
- **T-SPOT-1 (posture):** open grid, infantry O at (0, 50), enemy infantry T at (150, 50) (300 m),
  stationary. After 10 ticks T is not spotted (R = 240 m). Order T to move east: spotted by the next
  multiple-of-5 tick (R = 400). Stop T again: it stays spotted until 60 ticks after the last
  spotting tick that saw it moving, and is not spotted after that.
- **T-SPOT-2 (fire reveals):** the hedge setup of 2.4: a hedge line at x = 50, O at (0, 50) unarmed,
  T at (51, 50), both infantry, both stationary, no other soldiers. O is O's side's only observer and T's
  only possible target. Three runs of 200 ticks each:
  1. **T unarmed** (holding fire): T is never spotted. R = 400 × 1.0 × 0.6 × (1 − 0.6) = 96 m < 102 m.
  2. **T armed** with a rifle (range ≥ 102 m): T fires its first shot at **tick 0**, and O's side first
     spots T at **tick 5**.
  3. **T armed, `posture.firing` set to 0.6** (same as stationary): T still fires at tick 0 but is
     never spotted. This proves that only the firing posture reveals T.

  Derivation of run 2 (tick order of section 5: spotting, then combat):
  - Tick 0, spotting: T spots O. O is in the open (concealment 0), and the hedge is 1 cell from T, inside
    the 2-cell peek of 1.2, so opacity(T, O) = 0: R = 400 × 0.6 = 240 m ≥ 102 m. O does not spot T yet:
    T has not fired, so it is stationary, R = 96 m.
  - Tick 0, combat: T's cooldown is 0, O is spotted by T's side and in LOS, so T fires.
  - Tick 5 (next `tick % 5 == 0`): T's last shot was 5 ticks ago, within `fire_reveal_s` (60 ticks), so
    posture is firing: R = 400 × 2.0 × (1 − 0.6) = 320 m ≥ 102 m. Spotted.
  - O must still be alive at tick 5. The tick-0 shot hits with p ≈ 0.28 (rifle at 102 m) and the next
    one is not due before tick 20, so give O at least 2 hp, or use a seed whose tick-0 shot misses.

  An earlier draft added a dummy on O's side at (151, 50) as T's target. That cannot work: an armed T
  already sees O and shoots it at tick 0, and the dummy spots T itself, because from the east the hedge
  is *behind* T and gives no concealment (3.1 is directional): R = 240 m ≥ 200 m. Found in #83.
- **T-SPOT-3 (no shooting the unseen):** two armed infantry squads 150 m apart with a building row
  between them: no `Shot` events in 400 ticks. Remove the buildings: shots begin within 5 ticks.

---

## 3. Cover (built, #84)

### 3.1 Which cover a soldier has against a shooter
Cover is **directional**: it only counts if it lies between the soldier and the shooter, close to the
soldier. For target T and shooter (or threat position) Q:

- **Cover cells** = T's own cell, plus every cell the ray walk from T to Q visits that is within
  `los.cover_reach_cells` (2 cells, 4 m) of T.
- **Cover class** = the best (heavy > light > none) of: `terrain[class(T's cell)].cover`, and
  `features[f].cover` for every feature f in the cover cells.
- **Concealment** = the largest of `terrain[class(T's cell)].concealment` and the features'
  `concealment` in the cover cells. Concealment applies to every ground class (a tank in a wood is
  harder to see); cover class applies only to classes with `uses_cover: true` (infantry, engineers),
  everything else is always `none`.

So a wall on the shooter's side protects; the same wall behind the soldier does not; a wall 10 m in
front of him does not either (he is not using it). Getting soldiers *to* the wall: when a squad halts,
each infantry soldier steps to the nearest cell within 16 m that protects it better (`formations.md`
§11, #159; T-COV-4 onwards are there).

### 3.2 What cover does (`combat_rules.json` → `cover`)
| Class | Examples | `hit_mult` | `block_chance` | `block_pen` | `supp_mult` | `recovery_mult` |
| --- | --- | --- | --- | --- | --- | --- |
| none | open, road, field | 1.0 | 0 | 0 | 1.0 | 1.0 |
| light (soft) | hedge, wood, rubble/urban ground | 0.7 | 0 | 0 | 0.8 | 1.5 |
| heavy (hard) | stone wall, building corner, hulk | 0.6 | 0.5 | 2 | 0.5 | 2.0 |

- `hit_mult`: less of the body is exposed, or it is hard to see: the shooter's hit chance is multiplied.
- `block_chance`, `block_pen`: of the shots that do hit, `block_chance` strike the cover instead. The
  round is **stopped** if the weapon's `max(ke_pen, he_pen) ≤ block_pen`, else it **goes through** and
  hits the soldier as normal. With `block_pen` 2, a wall stops rifles (pen 0) and the 7.62 GPMG (1),
  but the 12.7 HMG (3), autocannon, cannon, rockets and ATGMs go through. Soft cover stops nothing.
- `supp_mult`, `recovery_mult`: see section 4.

**Realism vs fun:** single 5.56 mm rounds do not defeat brick or stone walls (US FM 3-06.11) and
heavy machine guns do, so the pen split is real. A real wall stops nearly everything that hits it; the
0.5 is lower than reality so a long firefight still produces casualties.

### 3.3 Hit chance (built, #84; replaces the v0 step 3)
```
p = lerp(acc_short, acc_long, distance / range_m)     # built (#12)
  × (1 − min(opacity(S, T), 1))                       # built (#84): through 20 m of wood: × 0.6
  × cover(T vs S).hit_mult                            # built (#84)
  × state(S).acc_mult                                 # built (#85): suppressed 0.6, pinned 0.3, else 1
```
RNG draws per shot, in this order (the order is part of determinism):
1. `u1` (always): hit if `u1 < p`.
2. Only if hit **and** `block_chance > 0`: `u2`; the cover is struck if `u2 < block_chance`. Then the
   round stops if the pen is ≤ `block_pen`, else the shot counts as a hit.

A stopped round emits a new event `CoverHit` (shooter, target, weapon) instead of `Hit`, so the
presentation can put the impact on the wall. A shot that hits then goes through the penetration and
damage steps exactly as built. Against armoured targets (vehicles), those steps are replaced by facing,
a penetration roll and subsystem outcomes: `vehicles.md` §8 (#136, designed).

### 3.4 Worked example (cover)
GPMG (`acc_short` 0.25, `acc_long` 0.07, `range_m` 900, `ke_pen` 1) fires at 300 m at a rifleman
behind a stone wall; 10 m of the ray crosses a wood edge (opacity 0.2); the gunner is suppressed.
- base = 0.25 + (0.07 − 0.25) × 300/900 = 0.19
- p = 0.19 × 0.8 × 0.6 × 0.6 = **0.0547**
- the wall is struck on half of those, and pen 1 ≤ 2 stops them: chance to hurt him = **0.0274** a shot,
  versus 0.19 if he stood in the open and the gunner was calm (about 7× safer).
- An HMG at the same range: base 0.22 − 0.16 × 300/1500 = 0.188; × 0.8 × 0.6 × 0.6 = 0.054, and pen 3
  goes through the wall: **0.054** a shot. Walls do not save you from the .50.

### 3.5 Tests the sim must pass (cover)
T-COV-1 is in `simcore/tests/test_los.cpp`; T-COV-2, T-COV-3 and the rest are in
`simcore/tests/test_cover.cpp`.
- **T-COV-1 (direction):** open grid, wall cell at (51, 50), T at (50, 50). Shooter at (100, 50): cover
  heavy. Shooter at (0, 50): none. Wall at (55, 50) instead (5 cells away), shooter at (100, 50): none.
  T at (50, 50) on a forest cell, no walls: light from any direction. Same T but class `mbt`: none.
- **T-COV-2 (hit and block rates):** fixed seed, open grid, infantry target T = (50, 50), wall cell
  (51, 50), `rifle_556` shooter at (52, 50) (4 m, calm, opacity 0). Base p = 0.35 + (0.08 − 0.35) × 4/400
  = 0.3473. Over 20,000 shots: (`Hit` + `CoverHit`) / shots = 0.3473 × 0.6 = 0.208 (± 0.01);
  `CoverHit` / (`Hit` + `CoverHit`) = 0.5 (± 0.02); no `CoverHit` does damage.
- **T-COV-3 (pen goes through):** as T-COV-2 with `hmg_127` (pen 3): base p = 0.22 + (0.06 − 0.22) × 4/1500
  = 0.2196; no `CoverHit` events; `Hit` / shots = 0.2196 × 0.6 = 0.132 (± 0.01).

---

## 4. Suppression (built, #85)

Every ground soldier whose class is `suppressible` (infantry, engineers) has a **suppression value**
0..`cap` (100) and a **state**: none, suppressed or pinned. A squad can also be **broken**. Vehicles are
not suppressed for now (crews buttoned up); a later issue gives them "shaken".

### 4.1 Gaining suppression
All points gained in a tick are added at the same time as damage (after every shot of the tick is
resolved), then the value is capped at `cap`.

1. **Fired at:** every shot S fires at T (hit, miss or `CoverHit`) gives T
   `weapon.suppression × cover(T vs S).supp_mult`. `suppression` is the existing column in
   `data/weapons.csv` (rifle 1, LMG 4, GPMG 6, HMG 8, 30 mm 8, tank gun 9–10).
2. **Near misses:** the same shot gives every other living suppressible soldier N on T's side within
   `near_miss_radius_m` (6 m) of T:
   `weapon.suppression × near_miss_frac (0.5) × (1 − distance(N, T) / 6) × cover(N vs S).supp_mult`.
   Bunched-up squads suffer; spread-out ones do not.
3. **Casualties:** when a soldier dies, each living suppressible soldier on its side within
   `casualty_radius_m` (15 m) gains `casualty_points` (10), no cover multiplier.

A soldier that gains more than 0 points in a tick records `lastSuppressedTick = tick` and
`lastThreat` = the position of the shooter of the last shot (in the tick's shooter-index order) that
gave it points. Casualty points set `lastSuppressedTick` but not `lastThreat`.

### 4.2 Recovering
Every tick, after gains are applied, a soldier with value > 0 and
`tick − lastSuppressedTick ≥ quiet_s × 20` (40 ticks) loses
```
decay_per_s (4) × cover(it vs lastThreat).recovery_mult × (rally_mult (2) if tick − lastSuppressedTick ≥ rally_s × 20 (160) else 1) / 20
```
per tick, down to 0. (If it has no `lastThreat`, cover is that of its own cell's terrain.)
So: nothing for 2 s after the last round, then 4 points/s in the open, 6 in light cover, 8 in heavy;
double after 8 s of quiet.

### 4.3 States (hysteresis)
Each tick after decay, in this order:
```
if value ≥ pinned.enter (60):                                  pinned
elif state == pinned and value ≥ pinned.exit (45):             pinned
elif value ≥ suppressed.enter (25):                            suppressed
elif state ≠ none and value ≥ suppressed.exit (15):            suppressed
else:                                                          none
```

| State | `acc_mult` | `cooldown_mult` | `speed_mult` | Also |
| --- | --- | --- | --- | --- |
| none | 1 | 1 | 1 | |
| suppressed | 0.6 | 1 | 0.75 | |
| pinned | 0.3 | 2 | 0.2 (crawl) | spotting posture `pinned` (0.4) |

`cooldown_mult` multiplies the built cooldown: `max(1, round(60 × 20 / rof_per_min × cooldown_mult))`,
so a pinned soldier fires half as often. `speed_mult` multiplies its movement speed; orders still work.

### 4.4 Broken squads
Each tick after states: the squad's **mean** value over its living suppressible members (none → never
broken). A squad that is not broken **breaks** when the mean ≥ `broken.enter_mean` (80); a broken squad
**rallies** when the mean < `broken.exit_mean` (40).
- On breaking: take the member with the highest value (tie: lower index) and its `lastThreat`
  (none → no fall-back). The squad is ordered to move to
  `centroid + normalise(centroid − lastThreat) × fallback_m (50 m)`, clamped into the map, through the
  normal pathfinder. If centroid = lastThreat, no move.
- While broken: members do not fire (they keep no target; cooldowns still count down) and move at full
  speed (ignore `speed_mult`). The fall-back is the player's Fall back order (`orders.md` §6), so it runs
  at the fast pace (2.4 m/s).
- Orders while broken (**PO taste call open**; recommended default, `orders.md` §6.2 rule B): the
  player may steer the run (Fall back, or a Move no closer to the threat); Stop, Engage, Face and moves
  toward the threat are dropped with an `OrderDropped` event; a fire-mode change is kept for the rally.
- On rallying: the squad stops where it is, its members' states apply again, orders work again.

**Fun first:** breaking takes sustained fire on most of a squad (a mean of 80); an MG alone usually
pins its target and frightens its neighbours but leaves the mean near 50. Artillery and flanking fire
break squads. Dropping every order while broken was the first draft; `orders.md` §6.2 softens it to
"steer the run, don't stop it" until the PO decides after a playtest. A slower morale meter
(casualties, leaders, isolation) is a later issue. What #85 left for later is in 4.7.

### 4.5 Worked examples (suppression)
- **MG on a man in the open.** GPMG at 200 rounds/min: a shot every round(1200/200) = 6 ticks, 6 points
  each. Shots at ticks 0, 6, 12, …: after the 5th shot (tick 24) 30 → suppressed; after the 10th
  (tick 54) 60 → **pinned in 2.7 s**. His neighbour 3 m away gains 6 × 0.5 × 0.5 = 1.5 a shot.
- **Same man behind a wall:** 3 points a shot → suppressed after the 9th shot (27), pinned after the
  20th (tick 114, 5.7 s). Cover buys time.
- **A rifle squad on one man:** 8 rifles at 60 rounds/min, 1 point each: 8 points a volley each second →
  suppressed at the 4th volley (3 s), pinned at the 8th (7 s). Rifles suppress, but MGs are the tool.
- **Recovery from 70 (pinned), fire stops at tick 0:**
  open: ticks 40–159 lose 0.2 a tick (70 → 46); from tick 160, 0.4 a tick; value < 45 at **tick 162**
  (8.1 s) → suppressed; < 15 at tick 237 → none.
  heavy cover: 0.4 a tick from tick 40; < 45 at **tick 102** (5.1 s).

### 4.6 Tests the sim must pass (suppression)
Float accumulation may shift a transition by one tick; tests allow ± 1 tick.
- **T-SUP-1 (build-up):** open grid. GPMG shooter at (0, 0) m; infantry target T at (100, 0) m, and two
  unarmed squadmates at (100, 3) and (100, 7) m (both further from the shooter than T, so T stays the
  nearest target); all 1,000 hp so hits do not matter. Counting ticks from the first shot (tick 0):
  T is suppressed from tick 24 (5th shot) and pinned from tick 54 (10th shot). The mate at 3 m has
  1.5 × shots fired; the one at 7 m has 0. Put a wall in the cell west of T's cell (between T and the
  shooter): T is pinned at tick 114 (20th shot).
- **T-SUP-2 (hysteresis and recovery):** set a soldier's value to 70, state pinned,
  `lastSuppressedTick` 0, `lastThreat` 100 m west, then step with no fire. In the open it becomes
  suppressed at tick 162 and none at tick 237. With a wall cell as its west neighbour (heavy cover
  against `lastThreat`): suppressed at tick 102, none at tick 168.
  A soldier at 50 that was never pinned stays suppressed (does not become pinned).
- **T-SUP-3 (effects and breaking):** a pinned shooter's shots are 2× apart in ticks and its measured
  hit rate over 20,000 shots is 0.3 × the calm rate (± 0.01 absolute). A 4-man squad with every value
  set to 85 and `lastThreat` 100 m east, with a spotted enemy in its weapons' range and LOS (so a pinned
  but unbroken squad would fire), breaks the same tick: it fires no `Shot` while broken, moves
  west, and a player move order toward the threat sent while it is broken has no effect (the full
  order rules are T-ORD-10 in `orders.md`); once the mean decays below 40 it rallies and stops where it is.
  Built (#85) except the "move order toward the threat" clause, which is #121's T-ORD-10 (4.7).

### 4.7 Built and deferred (#85)
Everything in 4.1 to 4.6 is built (#85, PR #142), read from `combat_rules.json` → `suppression`, with
these three exceptions. Each is a rule above that the sim does differently **for now**; the issue named
brings it in line, and nothing else needs to change.

| Rule (section) | Designed | Built now | Brought in line by |
| --- | --- | --- | --- |
| Orders while broken (4.4; T-SUP-3's move-toward-threat clause) | `orders.md` §6.2 rule B: steer the run, drop Stop, Engage, Face and moves toward the threat with `OrderDropped` | not filtered: every player order applies to a broken squad as normal. The sim stores `Squad::broken`, `runFrom`, `hasRunFrom` for the filter | #121 (T-ORD-10) |
| Fall-back pace (4.4) | fast pace, 2.4 m/s | "full speed" = 1.6 m/s, the one built foot speed (ignores `speed_mult`) | #118 (paces), then #121 |
| Fall-back path (4.4) | through the normal pathfinder | straight line, like every World move order today; clamped into the map at the edge cell centres | when World move orders use A* paths (the fall-back is a normal move, so it gains pathing with Move) |

Testing note: a weapon with `suppression` 0 gives no points, so a hit-rate test that must not see its
target break and run uses such a weapon (`test_cover.cpp` does).

---

## 5. Order of a tick (built)
1. Commands (built). Orders to broken squads are filtered (`orders.md` §6.2; #121, not built, 4.7).
2. **Spotting** (only when `tick % 5 == 0`).
3. Cooldowns count down (built).
4. **Targets**: keep or pick (2.3); broken squads pick none.
5. **Shots**: hit roll with cover and opacity (3.3, built) and suppression (built, #85); block roll (built);
   penetration (built).
   Shots resolve against the state at the start of the tick.
6. **Apply** damage (built), suppression gains (4.1), casualty suppression for this tick's deaths.
7. **Decay** (4.2), **states** (4.3), **broken / rallied** (4.4).
8. Movement with `speed_mult` (built movement).

New state, all in `World::stateHash()`: suppression value, state, `lastSuppressedTick`,
`lastThreat`, last shot tick, moved-last-tick flag, `spottedUntil` per side, squad broken flag.
`combat_rules.json` is part of the data hash.

**Reference hashes and cover (#84).** The block roll `u2` is drawn only when a shot hits a target with
`block_chance > 0`, that is, a target in heavy cover. Cover needs a map: a `simcli` run with no grid
(the movement benchmark, the armed `--map 2000` run, the demo) is an open plain, so every target's
cover is `none` (`hit_mult` 1.0, no `u2`) and opacity is 0. Those hashes did **not** change with #84.
A run that fights on a map (map 01 with orders, later scenarios) does depend on cover: the extra draw
and the multipliers change its hash, and the sim PR that adds such a run records it. Suppression (#85)
changes state on every run with shots, so #85 changed the armed hash.

**What suppression (#85, PR #142) changed in the reference runs:**

| Run | Changed by #85? | Why |
| --- | --- | --- |
| movement `simcli --seed 1 --squads 250 --size 8 --ticks 2400` | no | no combat rules |
| armed `simcli --seed 1 --squads 250 --ticks 2400 --map 2000 --data data` | yes | suppression changes the fight |
| demo `simcli --seed 1 --ticks 2400 --data data --demo 1` | yes | same |
| map-file `simcli --seed 1 --ticks 2400 --data data --map-file data/maps/greybox_01/map.json --scenario demo` | yes | no shots; only the new hash inputs (suppression rules in the data hash, new state in the state hash) |

**Current hash values: `STATUS.md`, determinism row** (CI's `cross-platform-determinism` log shows
the same). Design docs give command lines and say whether a rule changes them, never the values:
every sim change would make a copied value stale.

## Events
`World::events()` lists what happened in the last step: `Shot`, `Hit`, `Kill` (built), and
`CoverHit` (built, #84), each with the shooter, target and weapon; `StateChanged` (soldier, new state)
and `SquadBroken` / `SquadRallied` (squad) (built, #85); `orders.md` (#115) adds `OrderDropped` (squad,
command type). Presentation uses them for tracers, impacts,
sounds, deaths and UI. They are output only, never read by the sim, and not part of the state hash.

## Which weapons fire directly (built)
Kinds `small_arms`, `mg`, `cannon` and `atgm` fire directly. Kind `he` (mortars, howitzers, rockets,
grenade launcher, breaching charge) and kind `sam` need their own systems: indirect fire, air defence
and demolition. HE and indirect fire (and tank guns firing HE at infantry) are designed in
`indirect-fire.md` (#180, not built); air defence and demolition are later issues.

## Replays (built)
`Replay::dataHash` records `DataTables::contentHash()`, because unit types in commands are indices
into that data. `World::stateHash()` includes it, so the same commands run on different data give a
different hash.

## Cost
Built target picking scans every soldier, so the worst case grows with the square of the soldier
count. Armed reference battle with 2,073 soldiers (`simcli --data data`):

| Map | Before LOS/spotting | With LOS/spotting (#83) | Share of the 50 ms tick budget |
| --- | --- | --- | --- |
| 8 km, few contacts, many searches (1,200 ticks) | 1.36 ms | 2.96 ms | ~6% |
| 2 km (2,400 ticks) | 0.45 ms | 1.03 ms | ~2% |

Measured on the Windows home server, average per tick, **no gameplay grid** (an endless open plain:
without a grid `losOpacity` returns 0 without walking any cells). Spotting is an O(n²) pair scan every
5th tick, cheapest checks first (distance vs range, then concealment, then the LOS walk; pairs the side
already spotted this tick are skipped). The added cost all lands on the spotting tick, so that tick
costs about 5× the added average: 1.36 + 5 × 1.6 ≈ 9 ms on the 8 km map, still under 20% of the budget.

**Not measured yet:** LOS over a real grid. Once maps load (#90) every ray walks up to ~1,000 cells
(1 km); that cost comes on top of the numbers above and must be measured in that PR. A spatial grid and
LOS caching come when numbers demand them (results must not change).

## Map features (for #73)
The grey-box map format (#73) must use the feature ids `hedge`, `wall`, `building` (and later `hulk`)
and the terrain classes of `data/terrain.csv`, so `combat_rules.json` covers every value. When a map is
loaded, features become a per-cell layer: a line feature (hedge, wall) marks every cell the walk of
1.1 visits along each segment, including both end cells; a building marks every cell whose centre is
inside its footprint. One feature per cell; if two overlap, building > wall > hedge. The full map
format, rasterisation rules and the movement cost of crossing features (`data/features.csv`) are in
`docs/design/maps.md` (#73).

## Not yet
Height (ridges, building heights, hull-down), stance chosen by the soldier, garrisoned buildings,
smoke, night, optics per unit, detection that builds over time, hit locations, vehicles firing all
their weapons, indirect fire and its suppression (designed: `indirect-fire.md`, #180), air defence, a slow morale meter. Armour facing,
penetration roll, subsystem damage, vehicle "shaken" and crew bail-out are designed in
`vehicles.md` §8 (#136, not built).

## Implementation issues
Filed after this page merges: LOS and spotting, cover in the hit roll, suppression and broken squads
(`role:sim`), and the validator checks for `combat_rules.json` (`role:lead`, merges before the sim reads
the file). Each issue points at its sections of this page and their tests.
