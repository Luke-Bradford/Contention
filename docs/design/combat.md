# Combat rules (v1: designed in #72; #12, #83, #84 and #85 built; smoke designed in #181, built #195-#197; fire at men by range and posture designed in #809, sim #816)

*Direct fire (v0, #12) is in `simcore/src/world.cpp` (`updateCombat`); every number it uses comes from
`data/weapons.csv` and `data/units.csv`. Line of sight and spotting (sections 1 and 2) are **built**
(#83: `simcore/src/los.cpp`, `world.cpp`). Cover (section 3) is **built** (#84: `coverAgainst` in
`los.cpp`, the hit and block rolls in `World::fire`, tests in `simcore/tests/test_cover.cpp`).
Smoke (section 6, #181) is **built** (sim: #195, #196, `simcore/src/smoke.cpp`, tests in
`simcore/tests/test_smoke.cpp` and `test_indirect.cpp`; Unreal: #197; gaps in 6.13). Suppression (section 4) is **built** (#85: `applyDamage` and `updateSuppression` in `world.cpp`, tests
in `simcore/tests/test_suppression.cpp`); the three parts #85 deferred are built since (4.7: #121, #143). All #72 numbers are in
`data/combat_rules.json` (schema `data/schema/combat_rules.schema.json`), and the sim issues that build
them are listed at the end. Where a rule says "(built)", it is in the sim; what is still to build is in
"Not yet" (4.7 lists what #85 deferred, all built since). Background and sources:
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
| feature | a hedge, wall, building or hulk occupying a cell (from the map, #73; hulks are placed by the sim when a vehicle dies or is immobilised: `wrecks.md`, #1319, designed). At most one per cell |
| opacity | how much a ray is blocked, 0 = clear; **≥ 1 = no line of sight** |

---

## 1. Line of sight (built, #83)

LOS is a pure function of the grid, the smoke layer of the current tick (section 6.6) and two cells:
`los(A, B) → opacity`. It is 2D (no height) as
built. Height in sight is designed in `height-sight.md` (#1317, not built): the map's relief between two men blocks
the ray when it rises above it, at heights per stance and vehicle class; a relief-blocked ray reads opacity 1.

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
Smoke adds one more term (section 6.6, #181, built #195); weather and blast dust add theirs in
`weather.md` §4-§5 (#913, designed, not built). One test, and only that one, drops a term: the indirect-fire
**observed** check skips the feature term of the cells of the building or prop the aim point is in
(`indirect-fire.md` §1.1, #1208); spotting, engaging and hit chance read the sum above. LOS is **clear** when `opacity < 1`. Opacity is not clamped for the test; for use as a multiplier,
`clear = 1 − min(opacity, 1)`.

What blocks and what does not (values in `combat_rules.json`):

| Thing | Rule | Effect |
| --- | --- | --- |
| Open ground, road, track, field, marsh, water, urban ground | `opacity_per_m` 0 | never blocks (2D: crops and rubble do not stop sight) |
| Forest | `opacity_per_m` 0.02 | each metre of wood adds 0.02: **50 m of forest blocks sight**; 25 m halves visibility |
| Hedge | `opacity` 1.0, `peek` | blocks sight across it, **unless the hedge is within 2 cells (4 m) of either end**: a man right behind a hedge sees out and can be seen |
| Wall (stone/brick, ~1.2 m) | `opacity` 0 | low: does not block sight. It is cover, not a screen |
| Building | `opacity` 1.0, no peek | always blocks. Building cells stay impassable; infantry inside a building fire from its facade cells, and upper floors see over hedges (garrisons: `buildings.md`, #201, designed) |
| Hulk (vehicle wreck: `wrecks.md`, #1319, designed) | `opacity` 1.0, `peek` | like a hedge you can also hide behind; a burning one gives no cover (`wrecks.md` §5) |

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
AA 2.2, MBTs and artillery 2.5. Units with better optics (recon teams, snipers) override the spot range
and the stationary posture per unit: §2.6 (#325).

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

### 2.6 Recon optics: per-unit spot range and stationary posture (#325; data #422, sim #423)
Spot range and signature are per **class** (§2.1), so a recon team spots like a rifleman. Recon teams and
snipers carry binoculars, spotting scopes, laser rangefinders and hand-held thermals, and are trained to sit
still and unseen; that is their whole job in the slice ("see first: sit in a hedge, spot for the mortar",
`slice.md` §2.1). Research: `docs/research/34-recon-optics.md`.

**Data** (`combat_rules.json` → `optics`; a new block, so the validator learns it first, #421):
```json
"optics": {
  "doc": "Per-unit overrides of unit_classes spot_range_m and posture.stationary (combat.md 2.6, #325).",
  "units": {
    "adc_recon_team": {"spot_range_m": 600, "stationary_posture": 0.35},
    "...": {}
  }
}
```
Each entry has `spot_range_m` (> 0, ≤ 2,000) and may have `stationary_posture` (> 0, ≤ 1; absent = `posture.stationary`). A key of
`units` must be a `units.csv` id whose class is not air (air units are outside ground spotting, §2.1). A unit
not in `units` uses its class's values, exactly as today; so does a generic squad (no unit type).

**What the data may and may not say** (asked by the validator's author, #421; answered in #422). These are the
only constraints; none of the three below becomes a validator check:
1. **An override `spot_range_m` may be below its class's value.** An override *replaces* the class eye, it is
   not a bonus on top. Every shipped row is at or above (600 vs 400, and 600 vs 300 for the truck-class Raid
   Group), but a unit with worse eyes than its class is a legitimate design: a conscript squad, a crew
   buttoned up without a commander's sight. Refusing it would force a new class for each such unit.
2. **An override `stationary_posture` may be above `posture.stationary`.** Same reason: it replaces. A unit
   that cannot hide (a squad hauling a heavy weapon, a bright uniform) could say 0.8. Nor is it bounded by the
   other postures: §2.1's order is "first that applies", not by size, so a still recon man at 0.35 being harder
   to see than a pinned one (0.4) is already accepted above.
3. **`stationary_posture` is allowed on vehicle units.** The Raid Group omits it because a truck does not hide
   like a man; that is this row's call, not a law. A camouflage-netted vehicle sitting in a hull-down scrape is
   real and a later unit may want it (with signature, which stays per class, carrying most of the vehicle's
   visibility). The schema bound (> 0, ≤ 1) holds for every unit.

The checks that do exist: the schema owns each entry's shape (`spot_range_m` required, > 0, ≤ 2,000;
`stationary_posture` optional, > 0, ≤ 1; no other key), and the validator (#421) checks that every key is a
`units.csv` id whose class is not air.

**Rules** (only these two lines of §2.1 change):
```
eye(O)     = optics.units[type(O)].spot_range_m       if type(O) is listed, else unit_classes[class(O)].spot_range_m
stationary(T) = optics.units[type(T)].stationary_posture if type(T) is listed with that key, else posture.stationary
R = eye(O) × signature(class(T)) × posture(T) × (1 − concealment(T vs O)) × (1 − min(opacity(O, T), 1))
```
- `eye(O)` replaces the class spot range **everywhere the class spot range is read for an observer**: §2.2
  spotting, the elevated observer (`buildings.md` §7.2: `eye(O) × elevated_spot_mult`), and an indirect
  squad's **observed** check (`indirect-fire.md` §3.3: some living soldier of the side within `eye(o)` of the
  point with opacity < 1). So a recon team is a forward observer for the side's mortar: a guided round is
  final when the point is observed at launch, an adjusting tube narrows on observed impacts.
- `stationary(T)` replaces `posture.stationary` (0.6) only. Firing (2.0), pinned (0.4) and moving (1.0, times
  the pace's `posture_mult`) are unchanged and keep their order (§2.1: first that applies). A pinned recon
  soldier (0.4) is a little easier to see than a still one (0.35): he is reacting to fire the enemy already
  knows about. Accepted.
- Signature (class) is not overridden: a recon team is four men, as visible as four riflemen once it moves.
- Spotting stays shared by the side (§2.2): what the recon team sees, every shooter and the commander see.

**Values:**

| Unit | Class | `spot_range_m` | `stationary_posture` | Why |
| --- | --- | --- | --- | --- |
| `adc_recon_team` Pathfinder Team | infantry | 600 | 0.35 | binoculars, rangefinder, thermal; fieldcraft |
| `edp_recon_team` Scout Team | infantry | 600 | 0.35 | the same |
| `dsa_recon_team`, `iof_recon_team` | infantry | 600 | 0.35 | the same |
| `psa_drone_team` Drone Recon Team | infantry | 600 | 0.35 | the same optics; its quadcopters are a later system (air spotting) |
| `edp_sniper` Sniper Pair | infantry | 600 | 0.30 | spotting scope; two men in ghillie suits hide better than four |
| `scu_raid_group` Raid Group | truck | 600 | – (absent: `posture.stationary`) | mast optics; a vehicle does not hide like a man |

Vehicle sights stay class values (MBT and IFV 600, APC and AA 500): their thermal sights already see as
far as recon here, and the lone-tank overwatch problem (`opponent-ai.md` §14.4) says not to make tanks see
further. UAVs are air units and outside ground spotting; drones are M6+.

**Why 600 and 0.35. Realism:** magnified optics multiply the range at which a man-sized target resolves
several times over the naked eye (Johnson's criteria; our estimate for 7–10× optics is 2–3× the eye's range, research §2).
**Fun first wins:** map 01 is about 1 km across and the game's eye is already compressed (400 m); 600 m
(1.5×) equals a tank's sights and reaches from the hedge line at y 300 (§2.7) to the farm (318 m) and the ridge (456 m).
Measured on the slice (AI vs AI, 100 seeds, scratch prototype of this rule on main `e7922b7`, research §4):
400 (today) ADC 37 / EDP 63; **600: 41 / 59**; 700: 39 / 61; 800: 31 / 69; 500: 33 / 67 (on `543987d`,
before #407: 46 / 54 today, 600 → 46 / 53, 700 → 32 / 68, 800 → 39 / 61). 600 moves neither build toward
EDP (550 and 650, measured on `543987d` only, are as neutral there) (85 of 100 hashes change and 26 winners flip on `e7922b7`, so it is a real
change that nets out, not an inert one). Above it EDP gains through its adjusting heavy mortar: on
`543987d`, 800 m for EDP's scouts alone gives EDP 61 wins, and 54 when the mortar's observed check keeps
400 m. Quiet tails (`opponent-ai.md` §14.6's metric) fall too: 28 → 24 of 100 at 600. **0.35** makes a still recon team in a hedge invisible to a rifleman beyond 56 m
(96 m at 0.6) and in the open beyond 140 m (240 m): it sees a still enemy squad in the open at 360 m and is
seen at 140 m. The enemy finds it by walking into it, or when it fires (firing posture 2.0 is unchanged:
320 m from a hedge).

**What the AI does with it** (`opponent-ai.md` §5.5): nothing new. Recon stays a line squad in the group,
and its eye helps the group and the mortar. The stationary posture alone barely touches AI vs AI (100 slice
seeds on `e7922b7`: 5 hashes change, 37 / 63 → 38 / 62; on `543987d` none): the AI's recon team is almost
always moving or firing when it matters. It is the player's tool: park the team in a hedge and watch.
Taking recon out of the group (a `Support`-like job at the stage line) was measured and rejected: research §4.

### 2.7 Worked examples (optics, map 01 slice)
Positions in metres. Pathfinder Team (`adc_recon_team`) still in a hedge at (512 m, 300 m), 220 m south of
the village centre (512 m, 520 m); an EDP Motor Rifle Squad still on the village's urban ground
(concealment 0.25) at least 3 cells (6 m) from any building or hedge, so no feature adds concealment; clear
rays (opacity 0) unless said.
- **Pathfinders see the squad:** R = 600 × 1.0 × 0.6 × (1 − 0.25) = **270 m** ≥ 220 m → spotted. An ADC
  rifle squad in the same hedge: 400 × 0.6 × 0.75 = **180 m** → not spotted. (Were the squad next to a
  building, concealment 0.5: 600 × 0.6 × 0.5 = 180 m → not spotted either.)
- **The squad does not see the Pathfinders:** hedge concealment 0.6 (the hedge is within 2 cells of them,
  on the ray toward the village): R = 400 × 1.0 × 0.35 × (1 − 0.6) = **56 m** (without #325: 96 m) → not
  spotted. If the Pathfinders fire: 400 × 2.0 × 0.4 = **320 m** → spotted at the next spotting tick. If they
  get up and move: 400 × 1.0 × 0.4 = 160 m → still unseen at 220 m.
- **The mortar:** the ridge centre (690 m, 720 m) is √(178² + 420²) = **456 m** from the Pathfinders. If
  the ray's opacity is < 1, the ridge is **observed** (456 ≤ 600; today 456 > 400 is not): ADC's guided
  rounds on the ridge land at `spread_final_m`.
- **Upstairs:** the Pathfinders garrisoned in an upper storey (elevated, `buildings.md` §7.2): eye =
  600 × 1.2 = **720 m**.
- **A Sniper Pair still in the open** seen by a rifleman: 400 × 1.0 × 0.30 = **120 m**; moving 400 m.

### 2.8 Tests the sim must pass (optics)
Open 512 × 128 grid (2 m cells; positions below in cells), no features unless said, `combat_rules.json` as
shipped plus the §2.6 rows; spotting every 5 ticks. **Every listed unit is armed** (`units.csv`), and a
soldier that fires takes the firing posture: at tick 0 every typed squad in these tests gets `SetFireMode`
`HoldFire` (`orders.md` §2, §4), so nobody fires. Distances are to the **nearest member** of a squad; a typed
squad spawns in formation around its spawn point, so each case keeps at least 15 m of margin.
- **T-OPT-1 (eye):** ADC `adc_recon_team` spawned at (10, 64), heading (1, 0); EDP generic infantry squad,
  one soldier, stationary at (260, 64) (500 m). R = 600 × 0.6 = 360 m < 500: not spotted after 20 ticks.
  A fresh run with the target at (175, 64) (330 m): spotted by tick 5 (R 360 ≥ 330). Isolation: the same
  two runs with `adc_rifle_squad` in place of the recon team: at 330 m **not** spotted in 20 ticks
  (R = 240 m); a third run at (110, 64) (200 m): spotted by tick 5.
- **T-OPT-2 (stationary posture):** EDP `edp_recon_team` spawned at (10, 64) with heading (1, 0) (facing the observer), so its
  formation trails away from the observer and every member is at least 160 m from it; ADC generic infantry
  squad, one soldier, at (90, 64) (160 m from the spawn point). R = 400 × 1.0 × 0.35 = 140 m < 160: never
  spotted in 200 ticks. Isolation 1: the same with `edp_rifle_squad` in place of the recon team (R = 400 ×
  0.6 = 240 m): spotted by tick 5. Isolation 2: at tick 100 order the recon team to move east toward the
  observer at normal pace (`posture_mult` 1.0): spotted at the first spotting tick after its members have
  moved (R = 400 m).
- **T-OPT-3 (pinned and firing unchanged):** unit test on the posture value for a listed unit: stationary
  → 0.35, pinned → 0.4, firing → 2.0, moving → 1.0 × the pace's `posture_mult`; for an unlisted unit and a
  generic squad → 0.6, 0.4, 2.0, 1.0 × pace.
- **T-OPT-4 (observed):** ADC `adc_guided_mortar` at (10, 20), ADC `adc_recon_team` at (10, 64), fire
  mission at (260, 64): 500 m from the recon team, √(250² + 44²) × 2 ≈ 508 m from the mortar (inside its
  range band, and beyond its own crew's 400 m eye). `observed` is true at launch (500 ≤ 600) and the round
  uses `spread_final_m`. Isolation: `adc_rifle_squad` in place of the recon team: not observed (500 > 400,
  and the crew is 508 m away), `spread_first_m`. Elevated: one assert that an upper-storey recon soldier's
  eye is 600 × 1.2 = 720 (`buildings.md` §7.2's tests cover the multiplier).
- **T-OPT-5 (data):** `optics` is optional; absent = no unit listed. In an entry `spot_range_m` is required
  and `stationary_posture` optional (absent = `posture.stationary`, so it follows that value if it
  changes). Load errors: an unknown key in an entry; `spot_range_m` missing, 0 or 2,001;
  `stationary_posture` 0 or 1.01. The unit-id checks are cross-file and run after `units.csv` and
  `combat_rules.json` are both loaded (as the validator does, #421): an id that is not a `units.csv` id, or
  an air-class unit, is a load error. **Hash:** the entries go into `DataTables::contentHash` only when at
  least one unit is listed (nothing is added for an absent or empty block), so a data set without entries
  gives every reference hash bit for bit as a build without §2.6.

**Hashes:** with the shipped rows the content hash changes, so every `--data` run's hash moves once. Only
runs with a listed unit behave differently: the slice (both recon teams) and the map 01 battle file
(`battle_assault_example.json`, an `adc_recon_team`). Demo, armed, AI vs AI, mortar duel and the others
have no listed unit: same outcomes, only the hash differs.

**Readers of the eye outside the sim.** The HUD's sight ring (Unreal
`ContentionHUDOverlays.cpp` draws it from the class spot range today) must show `eye(O)`: the sim exposes
it per soldier (a public accessor on `World`), and the Unreal lane switches the ring to it (#425).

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
The table is the built set. #809 changes four of its numbers (light `hit_mult` 0.4, `supp_mult` 0.5;
heavy `hit_mult` 0.4, `supp_mult` 0.4), applied with #816: section 3.6.1.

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
Against a man (infantry or engineer) fired at by small arms or an MG, #809 adds a range factor and a posture
factor right after the lerp (section 3.6.2; sim #816).
RNG draws per shot, in this order (the order is part of determinism):
1. `u1` (always): hit if `u1 < p`.
2. Only if hit **and** `block_chance > 0`: `u2`; the cover is struck if `u2 < block_chance`. Then the
   round stops if the pen is ≤ `block_pen`, else the shot counts as a hit.

A stopped round emits a new event `CoverHit` (shooter, target, weapon) instead of `Hit`, so the
presentation can put the impact on the wall. A shot that hits then goes through the penetration and
damage steps exactly as built. Against armoured targets (vehicles), those steps are replaced by facing,
a penetration roll and subsystem outcomes: `vehicles.md` §8 (#136, designed).

### 3.4 Worked example (cover)
As built before #809; the same example with the #809 rules is in 3.6.4.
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

### 3.6 Fire at men: range fall-off, target posture and the new cover numbers (#809, designed; sim #816)
**Why.** The PO's playtest (2026-12-13): "Enemies are too accurate at range, doesn't make for interesting
or fun fire fights." Measured on main `f382574` (3.7): two rifle squads lying still in light cover 300 m
apart wipe one another out in a median 9.8 s, and range hardly matters (100 m: 6.3 s). The aim (#809):
**fire at range pins and wears a squad down and rarely kills outright, so a fight is won by suppression,
flanking and closing in.** Background and sources: `docs/research/42-fire-at-range.md`.

**3.6.1 Data** (`combat_rules.json` → `man_target`, schema-checked; read by simcore once #816 lands):
```json
"man_target": {
  "half_m": {"small_arms": 150, "mg": 200},
  "posture": {"moving": 1.0, "stationary": 0.6, "pinned": 0.3}
}
```
and four numbers in `cover` change (applied by #816, which also updates the tests that copy them):

| `cover` row | `hit_mult` built → #809 | `supp_mult` built → #809 | unchanged |
| --- | --- | --- | --- |
| none | 1.0 | 1.0 | everything |
| light | 0.7 → **0.4** | 0.8 → **0.5** | `block_chance` 0, `block_pen` 0, `recovery_mult` 1.5 |
| heavy | 0.6 → **0.4** | 0.5 → **0.4** | `block_chance` 0.5, `block_pen` 2, `recovery_mult` 2.0 |

Heavy's `hit_mult` falls with light's so heavy cover is never worse than light against a round that goes
through it (HMG, autocannon: pen above `block_pen`); against rifles and GPMGs heavy still halves the hits
again with its block roll. Heavy's `supp_mult` stays below light's.

**3.6.2 The rule.** A shot is **at a man** when the target's class has `uses_cover: true` (infantry,
engineers) and the weapon's `kind` is a key of `man_target.half_m` (now `small_arms` and `mg`). Only then, the hit chance of 3.3 gets two more
factors, applied right after the range lerp, in this order (float operations in this order, so every
platform gets the same bits; no `pow` or `exp`):
```
p  = lerp(acc_short, acc_long, distance / range_m)       # as built
r  = distance / half_m[kind]
p  = p / (1 + r × r)                                      # range factor: 1 at 0 m, 0.5 at half_m, 0.2 at 2 × half_m
p  = p × man_target.posture[posture(T)]                   # posture factor
...then opacity, cover.hit_mult, state(S).acc_mult, shaken, exactly as built (3.3)
```
`posture(T)`, the first that applies (the same tests as spotting's 2.1, without "firing"):
1. **pinned** (0.3): T's suppression state is pinned (4.3), lying flat;
2. **moving** (1.0): T's position changed during the previous tick (the `moved` flag spotting reads; the
   pace's `posture_mult`, which scales spotting's moving posture, is not applied here);
3. **stationary** (0.6): otherwise, which includes a man firing from where he lies and a garrisoned man.

Not at a man (no factor, as built): vehicles of any class (a tank is not a man; armour fights do not
change), and weapons of kinds not listed (`cannon`, `atgm`; HE has its own rules in `indirect-fire.md`).
A missile keeps the `p` it launched with (vehicles.md 10.5), but missiles are kind `atgm`, so this rule
never touches them. Without combat rules loaded nothing changes (v0 rules). If `man_target` is missing
from a hand-built `CombatRules` the factors are 1 (tests that build their own rules keep working).
RNG: no new draws, same order (3.3).

**Why machine guns get 200 m and rifles 150 m.** A bipod or tripod and a beaten zone keep an MG's rounds
on a man further out than a rifleman's; and with 150 m for both, ADC (more rifles, one MG team) won 57.0 %
of slice matches on 1,800 seeds, one 600-seed set at 59.7 %, at the edge of the 40 / 60 bound. With 200 m
for MGs the slice is at 54.9 % and every set inside with three points to spare (3.7). EDP fields three MG
teams and a GPMG in every rifle squad, so the MG number is the faction lever this rule has.

**3.6.3 What the shooter's own suppression does (unchanged, and why).** `suppressed` 0.6 and `pinned` 0.3
(4.3) stay: a pinned man already fires half as often and hits 0.3 as often, so two pinned squads in light
cover at 300 m trade `0.0295 × 0.3 (pinned target) × 0.4 (light) × 0.3 (pinned shooter) = 0.0011` per rifle
round; at half the rate of fire that is one hit in about half an hour per rifleman. Pinned squads are
already harmless at range, so these two numbers were not swept; the issue's targets are met without them.

**3.6.4 Worked examples.** `rifle_556` (0.35 / 0.08, 400 m, 60 rounds/min), `gpmg_762` (0.25 / 0.07,
900 m, 200 rounds/min); target a still rifleman unless stated; calm shooter; no opacity.

| Distance | rifle lerp | rifle range factor (150 m) | rifle, still man, open | rifle, still man, light cover | built (light) | GPMG range factor (200 m) | GPMG, still man, light cover, per round × rounds a second |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 50 m | 0.31625 | 0.9 | 0.1708 | **0.0683** | 0.2214 | 0.9412 | 0.0542 × 3.33 = 0.181 |
| 100 m | 0.2825 | 0.6923 | 0.1174 | **0.0469** | 0.1978 | 0.8 | 0.0442 × 3.33 = 0.147 |
| 200 m | 0.215 | 0.36 | 0.0464 | **0.0186** | 0.1505 | 0.5 | 0.0252 × 3.33 = 0.084 |
| 300 m | 0.1475 | 0.2 | 0.0177 | **0.0071** | 0.1033 | 0.3077 | 0.0140 × 3.33 = 0.047 |

- At 300 m in light cover a rifleman hits a still enemy about once in 140 rounds (built: once in 10); at
  50 m once in 15. A man **moving** in the open at 300 m: 0.1475 × 0.2 × 1.0 = 0.0295.
- The 3.4 example again (GPMG at 300 m, 10 m of wood edge, opacity 0.2, a still rifleman behind a stone
  wall, gunner suppressed): 0.19 × 0.3077 × 0.6 × 0.8 × 0.4 × 0.6 = **0.00673**; half are stopped by the
  wall, so **0.0034** a shot hurts him (built: 0.0274). The HMG (kind `mg`, 0.188 lerp, pen 3 goes through
  the wall): 0.188 × 0.3077 × 0.6 × 0.8 × 0.4 × 0.6 = **0.0067** (built: 0.054).
- Suppression is unchanged per round fired at the open (rifle 1 point, GPMG 6); in light cover a man now
  takes 0.5 of it (was 0.8). With hits ten times rarer, suppression decides the fight: squads in cover
  get pinned, wear down and break, they are rarely shot dead.

**3.6.5 The firefight fixture** (new `simcli --firefight R,COVER_A,COVER_B` mode, #816; the scratch
harness that measured 3.7 is the same set-up). Open terrain grid 512 × 512 cells (1,024 m). Side A
(player 0) `adc_rifle_squad` spawned at (150, 512) m, heading (1, 0); side B (player 1) `edp_rifle_squad`
spawned at (150 + R − 3, 512), heading (−1, 0), and ordered at tick 2 to `Move` to (150 + R, 512) so it is
moving when spotting first runs (otherwise neither side, lying still on rubble, spots the other at 300 m).
COVER `light` makes the cells x ∈ [cx/2 − 15, cx/2 + 15], y ∈ [cy/2 − 20, cy/2 + 20] (cx, cy in metres:
(150, 512) for A, (150 + R, 512) for B; cell index = floor(m / 2)) terrain `urban` (light cover, no opacity); `open` changes
nothing. The fight **ends** on the first `SquadBroken` event or when a squad has no living member,
whichever comes first, at most 8,000 ticks. **Duration** = end tick − tick of the first `Shot`, in
seconds. Per seed print: duration, how it ended (`broken`, `wiped`, `none`), the squad that broke or
died, men alive per side.

**3.6.6 Tests the sim must pass (T-MAN).** Weapon rows as `test_suppression.cpp`'s `rifle_fast` (0.35 /
0.08, 400 m, 1,200 rounds/min so a shot a tick, suppression 0 so the target is never pinned by it); a
dummy target with 1,000,000 hp; open grid; 20,000 shots; tolerance ± 4 standard errors,
`4 × sqrt(p × (1 − p) / 20,000)` for the expected rate p (0.0177: ± 0.0037; 0.1174: ± 0.0091).
- **T-MAN-1 (range factor, still man):** infantry dummy at 300 m: `Hit` / shots = 0.1475 × 0.2 × 0.6 =
  **0.0177**; at 100 m: 0.2825 × 0.6923 × 0.6 = **0.1174**.
- **T-MAN-2 (posture):** at 300 m with the dummy held pinned (suppression set to 100 every tick through
  the test hook): 0.1475 × 0.2 × 0.3 = **0.00885**. With the dummy walking a 20 m back-and-forth Move
  across the line of fire (moving every tick; distance stays 300 ± 1 m, so the lerp moves less than
  0.001): **0.0295**.
- **T-MAN-3 (vehicles and other kinds are not men):** the same rifle at an `mbt`-class target with armour
  0 at 300 m: `Hit` / shots = **0.1475** as built. A `cannon`-kind weapon (0.35 / 0.08, 400 m, 1,200
  rounds/min, suppression 0) at the infantry dummy at 300 m: **0.1475**.
- **T-MAN-4 (cover rows):** T-COV-2's set-up (rifle at 4 m, wall west of T): (`Hit` + `CoverHit`) / shots =
  0.3473 × (1 / (1 + (4/150)²) = 0.99929) × 0.6 × 0.4 = **0.0833**, `CoverHit` share 0.5 (± 0.02 as built); T-COV-3
  (HMG, kind `mg`): `Hit` / shots = 0.2196 × (1 / (1 + (4/200)²) = 0.9996) × 0.6 × 0.4 = **0.0527**. These replace T-COV-2 and T-COV-3's
  numbers; T-SUP-1's wall case becomes 6 × 0.4 = 2.4 points a shot: suppressed at the 11th shot (tick 60),
  pinned at the 25th (tick 144).
- **T-MAN-5 (the #809 targets, firefight fixture 3.6.5, seeds 1–40, real `data/`):**
  - `300,light,light`: median duration **≥ 120 s**;
  - `100,light,light`: median duration **≤ 40 s**;
  - `300,open,light`: median duration **≤ 0.6 ×** the `300,light,light` median, and side A (in the open)
    breaks or dies first in **≥ 28 of 40** seeds.
  Prototype values on these seeds: 157.2 s, 17.0 s, 66.0 s (0.42 ×) and 34 of 40 (3.7). A seed with no end
  counts as 400 s.

**3.6.7 What else moves.** Every number that copies a cover row moves with it: T-COV-2, T-COV-3 and
T-SUP-1's wall case (above), the 3.4 example (kept as the built record; 3.6.4 has the new one), and
`indirect-fire.md`'s HE suppression in cover (it multiplies by `cover.supp_mult` too: a mortar burst now
gives a man in light cover 0.5 of its points, was 0.8; heavy 0.4, was 0.5). Fewer hits on men behind walls
also means fewer struck rounds on those walls (`destruction.md` 3.3). Not changed: spotting, take-cover
choices (they compare cover classes, not multipliers), garrison rows (`buildings.md` 7.3 has its own), the
vehicle hit chance, and the AI. Every reference run with infantry fire changes its hash (#816 records
them in `docs/determinism-runs.md`).

### 3.7 Measured (#809): prototype on main `f382574`
A scratch copy of simcore with the rule behind switches (not in the repo; `D:\Contention\tools\scratch\design-809`:
`proto.py` patches `World::fire`, `duel809.cpp` is the 3.6.5 fixture, `sweep.py` and `soak.py` run them).
The built numbers come from the same build with the switches off (its slice seed-1 hash equals stock
`simcli`'s).

**Firefight fixture, seeds 1–100** (median duration; "broken / wiped / none" is how the 100 fights ended;
"side A lost" counts fights in which A's squad broke or died first):

| Fixture | Built (`f382574`) | #809 | #809: broken / wiped / none | #809: side A lost |
| --- | --- | --- | --- | --- |
| 300 m, light v light | 9.8 s | **148.4 s** (p10 89.3, p25 112.0) | 75 / 23 / 2 | 47 |
| 200 m, light v light | 7.5 s | 50.0 s | 52 / 48 / 0 | 28 |
| 100 m, light v light | 6.3 s | **17.7 s** | 17 / 83 / 0 | 26 |
| 300 m, open (A) v light | 7.8 s | **66.0 s** | 69 / 31 / 0 | 84 |
| 300 m, open v open | 7.3 s | 60.0 s | 71 / 29 / 0 | 32 |
| 100 m, open v open | 4.9 s | 7.0 s | 11 / 89 / 0 | 16 |
| 100 m, open (A) v light | 5.4 s | 12.6 s | 28 / 72 / 0 | 75 |

Built: 92 of the 100 fights at 300 m in cover end in a wipe-out. **Read:** at 300 m in cover the squads now
trade fire for about two and a half minutes and three fights in four end in a break, not a massacre; at
100 m it is over in under 20 s; a squad caught in the open at 300 m loses 84 of 100 in less than half the
time. Close fighting stays lethal (wipe-outs) and is the reward for getting there. Side A wins most close
fights (100 m: 74 of 100 in cover, 84 in the open; built: 56 and 50): ADC's squad is a man larger (9 v 8),
and slower fights let a small edge add up (not isolated further). The slice is where that has to stay
inside the bound.

How the values were found (seeds 1–40 each, medians of `300 light v light` / `300 open v light` / `100
light v light`; both kinds' `half_m` equal until the last step):
- range factor alone (`half_m` 100, built cover): 85 / 63 / 14 s; the open side is hardly worse off;
- + posture (0.5 still, 0.3 pinned): 225 / 166 / 17 s; the open side still gains almost nothing;
- + light cover 0.5 / 0.5: open and cover separate (about 2 ×), but light v light runs too long at `half_m`
  100–120 (270–360 s; 6 to 13 of 40 fights never end);
- `half_m` 150, still 0.6, light 0.4 / 0.5 (heavy follows, 3.6.1): 190 / 77 / 17 s; slice 57.0 % (below);
- MGs to `half_m` 200 (250 tried: 300 m in cover drops to 122 s on 100 seeds, too near the target):
  157 / 66 / 17 s; chosen.

**Slice, AI v AI, seeds 1–1,800** (`simcli --data data --map-file data/maps/greybox_01/map.json
--scenario slice --ticks 36000 --ai 0,1`; ADC's share of decided matches; bound 40–60 %):

| Build | 1–600 | 601–1,200 | 1,201–1,800 | Pool | Draws | Men lost a match, ADC / EDP |
| --- | --- | --- | --- | --- | --- | --- |
| built (`f382574`) | 309 / 291, 51.5 % | 268 / 330, 44.8 % | 298 / 302, 49.7 % | 875 / 923, **48.7 %** | 2 | 53.4 / 54.3 |
| #809, both `half_m` 150 | 358 / 242, 59.7 % | 331 / 269, 55.2 % | 337 / 263, 56.2 % | 1,026 / 774, **57.0 %** | 0 | 53.3 / 55.4 |
| **#809 as specified** (MG 200) | 332 / 267, 55.4 % | 316 / 283, 52.8 % | 340 / 260, 56.7 % | 988 / 810, **54.9 %** | 2 | 53.7 / 55.0 |

Median match length is 17.8 minutes in all three, and the men lost a match hardly move: the slice's
deaths come mostly from mortars, vehicles and close fights (`slice.md` §9.6: each side's mortar took about
40 % of its kills), which this rule does not touch. The PO's complaint is about what he sees between squads,
which the fixture measures. The ADC lean (+6.2 points) is probably the close-fight edge above (not isolated); the slice stays inside
its bound on every set. #816 re-measures on the real build.

**Re-measured on the real build (#816, main `8ae0a50` plus the PR).** `simcli --data data --firefight R,A,B
--seeds N` is the 3.6.5 fixture (it is `runFirefight`, which T-MAN-5 also runs). Medians in seconds; "A lost"
is the seeds in which side A broke or died first; "broken / wiped" is how the fights ended (the rest never ended
within 400 s):

| Fixture | Seeds 1-40: median, A lost | Seeds 1-100: median, A lost | Seeds 1-100: broken / wiped | Prototype (above), seeds 1-100 |
| --- | --- | --- | --- | --- |
| 300 m, light v light | **154.0 s**, 18 | 147.5 s, 47 | 75 / 23 | 148.4 s, 47; 75 / 23 |
| 200 m, light v light | 47.1 s, 11 | 50.0 s, 28 | 52 / 48 | 50.0 s, 28; 52 / 48 |
| 100 m, light v light | **17.0 s**, 5 | 17.4 s, 26 | 17 / 83 | 17.7 s, 26; 17 / 83 |
| 300 m, open (A) v light | **66.0 s** (0.43 x), **34** | 66.0 s, 84 | 69 / 31 | 66.0 s, 84; 69 / 31 |
| 300 m, open v open | 64.0 s, 12 | 59.5 s, 32 | 71 / 29 | 60.0 s, 32; 71 / 29 |
| 100 m, open v open | 7.0 s, 8 | 7.0 s, 16 | 11 / 89 | 7.0 s, 16; 11 / 89 |
| 100 m, open (A) v light | 13.0 s, 28 | 12.4 s, 75 | 28 / 72 | 12.6 s, 75; 28 / 72 |

T-MAN-5's targets (seeds 1-40): 154.0 s (at least 120), 17.0 s (at most 40), 66.0 s = 0.43 x the first (at most
0.6 x), side A lost 34 of 40 (at least 28). The real build reproduces the prototype's 1-100 medians to within
1 s (and 154.0 s against 157.2 s on seeds 1-40).

**Slice, AI v AI, seeds 1-1,800 on the real build** (same command as above; ADC's share of decided matches):

| 1-600 | 601-1,200 | 1,201-1,800 | Pool | Draws |
| --- | --- | --- | --- | --- |
| 322 / 277, 53.8 % | 334 / 266, 55.7 % | 346 / 254, 57.7 % | 1,002 / 797, **55.7 %** | 1 |

Inside 40-60 % on every set. (The prototype's pool was 54.9 %; the real build is main `8ae0a50`, which has
moved since `f382574`.) The map 01 *demo* AI v AI is not the slice: ADC 274 / EDP 120 on seeds 1-400
(69.5 %; before #816 233 / 138, 62.8 %; on main `7929538` plus the rule 79.3 % against 64.1 %); T-AI-12
runs its 40 seeds with the rule and the new cover rows off (floor stays 35 %); follow-up #845. Re-measured on main `a4e4072` plus the PR (after #822-#839, #821): slice 301 / 298 (50.3 %),
287 / 312 (47.9 %), 319 / 281 (53.2 %), pool 907 / 891 (**50.4 %**), no draws; the demo skirmish on the test's
40 seeds is ADC 32 / EDP 8, and with the pre-#816 cover rows plus `man_target` it is still 32 / 8, so the cover
numbers are not what moves it (T-AI-12 is pinned to the pre-#816 rules until #845 fixes the lean).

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
  at the fast pace (2.4 m/s) with `fallingBack` set (built, #121: a broken squad moves by the fast pace
  rule, `World::paceRule()`; the break's own run leaves `Squad::pace` as it was).
- Orders while broken (built, #121: `orders.md` §6.2 rule B, the recommended default; the PO's taste call
  between rules A, B and C stays open until a playtest): the player may steer the run (Fall back, or a
  Move no closer to the threat, which becomes a run at pace fast); Stop, Engage, Face and moves toward the
  threat are dropped with an `OrderDropped` event; a fire-mode change is kept for the rally.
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
  Built (#85; the run at 2.4 m/s with #121, checked in `test_suppression.cpp`; the "move order toward
  the threat" clause with #121, checked as part of T-ORD-10 in `test_orders.cpp`).

### 4.7 Built and deferred (#85)
Everything in 4.1 to 4.6 is built (#85, PR #142), read from `combat_rules.json` → `suppression`. #85
left three rules for later; all three are built now, so the sim matches the text above.

| Rule (section) | Designed | Built | By |
| --- | --- | --- | --- |
| Orders while broken (4.4; T-SUP-3's move-toward-threat clause) | `orders.md` §6.2 rule B: steer the run, drop Stop, Engage, Face and moves toward the threat with `OrderDropped` | as designed: `World::brokenFilter()` runs after the ownership check and the Move-point check, before every other order rule (so before the garrison and transport tables: a broken garrison or a broken `Boarding`/`Aboard` squad given `Stop` gets `OrderDropped`, `orders.md` §6.2). A `Move` it accepts sets `Squad::pace = Fast` and `fallingBack` | #121 (PR #569, T-ORD-10) |
| Fall-back pace (4.4) | fast pace, 2.4 m/s | as designed: a broken squad moves by the fast pace rule (`World::paceRule()`), and the break's run sets `fallingBack` (no fire, `speed_mult` ignored) | #118 (paces), then #121 (PR #569) |
| Fall-back path (4.4) | through the normal pathfinder | as designed: the fall-back is a normal move, and World move orders follow A* paths on the loaded grid; the point is clamped into the map at the edge cell centres | #143 (PR #156) |

Testing note: a weapon with `suppression` 0 gives no points, so a hit-rate test that must not see its
target break and run uses such a weapon (`test_cover.cpp` does).

---

## 5. Order of a tick (built)
1. Commands (built). Orders to broken squads are filtered (`orders.md` §6.2; built, #121, 4.7).
   1b. **Smoke** (section 6.7, #181, built #195): expired clouds removed, the smoke layer rebuilt.
2. **Spotting** (only when `tick % 5 == 0`).
3. Cooldowns count down (built).
4. **Targets**: keep or pick (2.3); broken squads pick none.
5. **Shots**: hit roll with cover and opacity (3.3, built) and suppression (built, #85); block roll (built);
   penetration (built).
   Shots resolve against the state at the start of the tick.
6. **Apply** damage (built), suppression gains (4.1), casualty suppression for this tick's deaths.
7. **Decay** (4.2), **states** (4.3), **broken / rallied** (4.4).
7b. **Drills** (designed, #820): react to contact, bounding, smoke on the move, the drag (`drills.md` §7).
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

**Current hash values: `docs/determinism-runs.md`** (CI's `cross-platform-determinism` log shows
the same). Design docs give command lines and say whether a rule changes them, never the values:
every sim change would make a copied value stale.

## 6. Smoke (#181, built: sim #195, #196; Unreal #197; gaps in 6.13)

Design aim: **smoke buys a crossing.** A squad that must cross an open road under a machine gun throws
smoke and runs; a tank caught by an anti-tank team pops its dischargers and backs off; a mortar lays a
screen so an assault can close. Smoke is short, limited and visible to everyone, so using it is a
decision, and it blinds both sides. Numbers: `combat_rules.json` → `smoke` (schema
`data/schema/combat_rules.schema.json`). Background, sources and why each number:
`docs/research/19-smoke.md`. **Realistic in shape** (grenade ~1 min, discharger screen in seconds, mortar
screen ~2 min, dense smoke blinds), **fun first** in four places, each called out below: no wind, a
uniform disc, the grenade lands where you click, and no thermal sights.

### 6.1 Terms and data
| Term | Meaning |
| --- | --- |
| source | what makes a cloud: `grenade` (thrown by infantry), `discharger` (vehicle salvo), or a **smoke shell** of an indirect weapon (`smoke.shells.<weapon id>`) |
| cloud | one disc of smoke on the grid: sim state (§6.2) |
| `rc` | a cloud's full radius in **cells** = `radius_m / 2` (the validator keeps `radius_m` even) |
| density `d` | how thick a cloud is now, 0..1 (§6.2) |
| `smoke(c)` | the smoke density of cell c this tick: the largest `d` of the active clouds covering c, else 0 |
| carrier | a squad whose unit has a smoke source with charges (`smoke.carriers` by class, `smoke.unit_overrides` by unit id) |

`combat_rules.json` → `smoke`:

| Key | Value | Meaning |
| --- | --- | --- |
| `opacity_per_m` | 0.25 | LOS opacity per metre of ray in density-1 smoke. **4 m of smoke blocks sight** (forest: 50 m) |
| `max_clouds` | 128 | clouds alive (or waiting to start) at once; one more removes the oldest (lowest id) |
| `sources.grenade` | `throw_range_m` 30, `delay_s` 1, `cooldown_s` 10, `radius_m` 8, `build_s` 4, `life_s` 60, `fade_s` 15 | §6.3 |
| `sources.discharger` | `delay_s` 0.05 (1 tick), `cooldown_s` 5, `offsets_m` [[30, 0], [26, 15], [26, −15]], `radius_m` 8, `build_s` 2, `life_s` 45, `fade_s` 10 | §6.4 |
| `carriers` | infantry, engineer: `grenade` × 2; mbt, ifv, apc: `discharger` × 2 | uses per squad per battle (a salvo is one use). Classes not listed carry none |
| `unit_overrides` | `{}` (none yet) | unit id → `{source, charges}`, replacing its class's entry; `source: none` takes smoke away |
| `shells.mortar_81` | `mission_rounds` 3, `radius_m` 16, `build_s` 6, `life_s` 120, `fade_s` 20 | §6.5 |
| `shells.mortar_120` | `mission_rounds` 3, `radius_m` 20, `build_s` 6, `life_s` 150, `fade_s` 20 | §6.5 |

Seconds become ticks as everywhere (`round(s × 20)`); `build`, `fade` and `delay` are at least 1 tick.
A squad's source and charges are fixed at spawn from its unit type (overrides first, then class). A
spawn without a unit type (the generic soldier) carries no smoke. With today's `units.csv` classes this
gives every infantry and engineer squad two grenades
(including mortar sections and bailed-out crews) and every MBT, IFV and APC two salvos. Trucks,
artillery, AA and air carry none.

### 6.2 Clouds (sim state)
A list in creation order. Each cloud: `id` (world counter, +1 per cloud), `source`, centre cell
`(x0, y0)`, `startTick`, and from its source's data `rc`, `buildTicks`, `lifeTicks`, `fadeTicks`.
The centre is the cell the source's point falls in, after clamping the point into the map like an
impact point (`indirect-fire.md` §3.4 step 3).

A cloud is **active** at tick t when `startTick ≤ t`; its age is `a = t − startTick`. Then:

```
r(a) = floor(rc × min(a + 1, buildTicks) / buildTicks)      # integer maths: whole cells, grows in steps
d(a) = min(fadeTicks, lifeTicks − a) / fadeTicks             # Scalar: 1, then falls linearly to 1/fadeTicks
covers cell (cx, cy)  ⇔  (cx − x0)² + (cy − y0)² ≤ r(a)²     # integers; cells outside the map ignored
smoke(c) = max over active clouds covering c of d(a)          # 0 if none; overlapping clouds do not add up
```

A cloud is **removed** in step 1b of the first tick with `a ≥ lifeTicks`. A new cloud that would make
the list longer than `max_clouds` first removes the cloud with the lowest id (waiting clouds count).

Cells covered at full radius: `rc` = 4 (grenade, discharger) → **49 cells** (a disc ~18 m across),
`rc` = 8 (81 mm) → 197 cells, `rc` = 10 (120 mm) → 317 cells.

**Fun first:** no wind. Real smoke drifts downwind and stretches into a plume with a thin edge; ours is a
uniform disc that stays where it lands, so what the player sees is exactly what blocks. Wind is a
later issue: it would move `(x0, y0)` a whole cell at a time, keeping everything else.

### 6.3 Hand smoke grenades: the `Smoke` order
New command `Smoke` (squad, `target` = P). Unreal: `B` arms it, the next left click on ground sends it
(§6.8). Checked in step 1 (`orders.md` §7), after the ownership check; each refusal emits `OrderDropped`
(squad, `Smoke`). First failing rule wins:
1. the squad is broken: dropped (`orders.md` §6.2 rule B: smoke is not running away);
2. the squad's source is none, or its charges are 0: dropped;
3. `tick < smokeReadyTick` (cooldown): dropped;
4. P is outside the map: dropped;
5. source `grenade`: no living member within `throw_range_m` of P (distance ≤ 30 m, inclusive): dropped.
   Source `discharger`: `distance(leader, P) < 1 m` (no direction): dropped.

Accepted (grenade): the **thrower** is the living member nearest P (tie: lower soldier index).
`charges −= 1`, `smokeReadyTick = tick + round(cooldown_s × 20)`, one cloud is added with centre cell(P)
and `startTick = tick + round(delay_s × 20)` (20 ticks: the throw and the fuze), and the event
`SmokeLaunched` (squad, thrower, source, P) is emitted. Nothing else changes: the squad keeps moving or
holding, its fire mode and focus stay. Throwing does not reveal the thrower (no last-shot tick).

- **Pinned squads may throw.** Smoke is what a pinned squad is taught to do; only broken squads cannot.
- **Fun first:** the grenade lands exactly at P: no throw scatter, no RNG draw. The player places a
  screen; it would be frustrating to miss with it.

### 6.4 Vehicle smoke dischargers
The same `Smoke` order to a squad whose source is `discharger` (MBT, IFV, APC). The leader (the vehicle)
fires one salvo toward P: with `u = normalise(P − leader)`, `v = (−u.y, u.x)`, one cloud per entry
`[f, s]` of `offsets_m`, in list order, centred on the cell of `leader + f·u + s·v` (clamped into the map),
`startTick = tick + 1`. Charges, cooldown (100 ticks) and `SmokeLaunched` (squad, leader, source, P) as
in §6.3. P's distance only gives the direction.

The three default offsets put a screen ~46 m wide 26–30 m in front of the vehicle on the line to P. It
blocks a straight line through its middle 10 ticks (0.5 s) after the order (§6.9.3). Any living vehicle
can fire its dischargers, whatever its damage (`vehicles.md` §8: a firepower kill does not stop them).

**Realism:** real dischargers make a curtain in about 2–3 s; ours is faster to read and to use under an
ATGM's flight time. Real vehicles carry 8–12 grenades, one or two salvos: 2 salvos.

### 6.5 Mortar smoke: `FireMission` with a smoke shell
`FireMission` (`indirect-fire.md` §3.1) gets a field `shell`: `HE` (0, default: old replays unchanged)
or `Smoke` (1). An out-of-range value is ignored silently (`orders.md` §7). Validity gains one rule,
**2b**, checked after rule 2 (indirect squad) and before the range rule: `shell = Smoke` and the tube's weapon has no entry in
`smoke.shells`: dropped (today `mortar_81` and `mortar_120`; the guided mortar and the howitzers have none).

A smoke mission is a fire mission in every way (set-up, ranging and shift fire, adjust wait, scatter,
the four launch draws, time of flight, Stop/Move/break end it), except:
- `roundsLeft = smoke.shells[weapon].mission_rounds` (3: the doctrinal three-round volley);
- the squad stores the mission's `shell`, and each round in flight stores it; `RoundLaunched` and
  `Impact` carry it;
- **landing** (step 5b): the ranging count as built; then, instead of a blast, one cloud with centre
  cell(I) and `startTick = tick + 1`. No `Hit`, no damage, no suppression, no vehicle effect.

A new `FireMission` replaces a running one whatever the two shells are (switch from smoke to HE by
ordering again). Ranging belongs to the squad, not the shell: smoke rounds adjust it like HE.

**Realism:** one 81 mm red-phosphorus round gives a screen of 30–40 m for 2–3 min (FAS); ours is
32 m for 2 min. Smoke on the aim point also blinds the squad's own observers (§6.6), so HE ranging on a
smoked point is unobserved: **smoke the enemy's eyes, not your target.**

### 6.6 Smoke in the LOS walk (changes §1.2)
`los(A, B)` now reads the smoke layer of the current tick as well as the grid. For A ≠ B, with `ℓ` as
in §1.2:

```
opacity = (built §1.2 terms)
        + smoke.opacity_per_m × ℓ × ( Σ over intermediate cells c of smoke(c)
                                      + (smoke(A) + smoke(B)) / 2 )
```

- **Endpoint cells count half** (the share of the ray inside them): a man standing in smoke is harder to
  see and sees less, which the built walk could not express. A = B is still opacity 0.
- In density-1 smoke each intermediate cell adds 0.5 on a straight row, so **two cells (4 m) block**. A
  man inside a cloud sees the next cell (0.5) and nothing beyond (1.0 at 4 m).
- Still symmetric: `los(A, B) = los(B, A)`.

Everything that reads opacity reads smoke, with no other change:

| Rule | Effect of smoke |
| --- | --- |
| spotting (§2.1) | `R × (1 − min(opacity, 1))`; blocked ⇒ never spotted. Memory (3 s) still runs out as built |
| engaging (§2.3) | a target behind smoke is dropped when the shooter is ready to fire |
| hit chance (§3.3) | partial smoke on the ray lowers hit chance by the same factor (a cloud's thin edge halves it) |
| observed point (`indirect-fire.md` §1) | smoke between the observer and P (or on P) makes fire unobserved: no adjustment |
| return fire, Engage, halt on contact (`orders.md`) | through spotting and engaging above |

Smoke is **not cover**: it does not change cover class, concealment or blast exposure (a man in smoke
is just as likely to be hit by a shell landing next to him), and taking cover (`formations.md` §11)
ignores it. **Fun first:** all smoke blocks all sight, vehicle thermals included (research §1).

### 6.7 Order of a tick, state, events, read API
Order (adds to §5, `orders.md` §7 and `indirect-fire.md` §8):
1. Commands: `Smoke` validity and salvo/throw (§6.3–6.4); `FireMission` rule 2b (§6.5). New clouds get
   `startTick ≥ tick + 1`, so nothing created this tick is active this tick.
1b. **Smoke:** remove clouds with `a ≥ lifeTicks` (id order), then rebuild `smoke(c)` from the active
   clouds (§6.2).
2.–4. Spotting, cooldowns, targets: read opacity with smoke (§6.6).
5. b. Impacts: smoke shells add their clouds (`startTick = tick + 1`).

New sim state, all in `World::stateHash()`: the cloud list (every field) and the next cloud id; per
squad `smokeSource`, `smokeCharges`, `smokeReadyTick`, the mission's `shell`; per round in flight its
`shell`. `smoke(c)` is derived from the clouds each tick and is **not** hashed (it is rebuilt from hashed
state). The `smoke` block joins `DataTables::contentHash()` once the sim reads it. Adding these changes
the reference hashes once; behaviour does not change (no reference run sends `Smoke`).

Command layout (`orders.md` §7): `CommandType::Smoke = 8` (append only) uses `target`;
`enum class Shell : std::uint8_t { HE = 0, Smoke = 1 }` and a `Command` field `Shell shell = Shell::HE`
(FireMission only).

Events (output only, not hashed): `SmokeLaunched` (squad, soldier, source, P); `RoundLaunched` and
`Impact` gain `shell`. A cloud starting or ending emits nothing: the presentation reads the list.

Read API (const, `hud.md` §10 style): `smokeClouds()` → per cloud `id`, `source`, centre cell,
`startTick`, `lifeTicks`, current `r` and `d` (0 for a waiting cloud, which is listed so the presentation
can show a grenade in the air); `smokeDensity(cell)`; per squad `smokeSource`, `smokeCharges`,
`smokeReadyTick`; the mission and round `shell`.

Cost: rebuilding the layer touches at most `max_clouds` discs (≤ 317 cells each); the LOS walk reads one
more value per cell. Clearing the whole layer every tick is not needed (clear the cells set last tick);
results must be the same either way.

### 6.8 What the player sees (adds to `hud.md`)
- **Order bar** row 2 gets `SMOKE` (B) after `HOLD FIRE`, shown when a selected squad has smoke charges or
  is an indirect squad with a smoke shell. `B` or the button arms it; the next left click on ground sends,
  to each selected squad: an indirect squad with a smoke shell → `FireMission (P, shell Smoke)`; any other
  squad with a source → `Smoke (P)`; others nothing. Esc or right click cancels; the click disarms it.
  `B` joins the order-key `Validate()` (free today: camera uses WASD, arrows, Q, E, F).
- **Cursor while armed:** for each selected squad that would get an order, a preview at the click point:
  a grenade's full disc (radius 9 m, §6.8 last bullet), a vehicle's three discs placed by §6.4 from that
  vehicle, or a mortar's full disc ringed by its current spread (`missionSpread`). White when at least one
  selected squad would accept; otherwise red with the first reason that applies to all of them:
  `NO SMOKE LEFT`, `RELOADING` (seconds left), `OUT OF RANGE` (a hint only: the sim decides, and a refusal
  is the `OrderDropped` flash, `hud.md` §7.4).
- **Card** (`hud.md` §5): `Smoke 2` on big cards, a small `S2` on small cards; nothing for squads with
  no source. Mortar mission labels add `smoke` (`Firing smoke 2 left`, `Ranging smoke 1/2`).
- **Launch:** on `SmokeLaunched`, a grenade arc from the thrower to P over `delay_s` (20 steps), or
  pops at the vehicle with streaks to each disc; only when the launching soldier is own or spotted
  (`hud.md` §8.1). Mortar smoke uses the HE launch and incoming rules of `indirect-fire.md` §9, with a
  softer impact (`Impact.shell = Smoke`: a pop and white burst, no crater, no shellfire toast).
- **Clouds are drawn for every player, fog or not.** Smoke is seen from far away and gives away nothing
  hidden: a waiting cloud is not drawn, and the thrower is shown only by the launch rule above.
- **Matching the sim (rule 3):** each active cloud is drawn as one smoke volume centred on its centre
  cell's centre, footprint radius `2·r + 1` m with the current `r`, opacity proportional to `d`. The
  presentation may ease the radius between whole-cell steps over at most 10 steps (0.5 s) and add
  cosmetic wisps above the cloud, but never draw dense smoke outside the footprint nor leave a covered cell
  visibly clear. Debug overlay (#127): `Contention.Debug Smoke 1` tints every cell with `smoke(c) > 0`,
  alpha = `smoke(c)`; it must sit inside the drawn volume.

### 6.9 Worked examples
**6.9.1 A grenade's life** (`rc` 4, build 80, life 1,200, fade 300 ticks; ages from `startTick`, which is
20 ticks after the order):

| Age (ticks) | `r` (cells) | Cells | `d` | Ray straight through the middle |
| --- | --- | --- | --- | --- |
| 0–18 | 0 | 1 | 1 | 0.5: visible, accuracy and spot range halved |
| 19–38 | 1 | 5 | 1 | 1.5: **blocked** (1 s after the cloud starts, 2 s after the order) |
| 39 / 59 / 79 | 2 / 3 / 4 | 13 / 29 / 49 | 1 | 2.5 / 3.5 / 4.5 |
| 900 | 4 | 49 | 1 | 4.5 (fade starts) |
| 1,050 | 4 | 49 | 0.5 | 2.25 |
| 1,134 | 4 | 49 | 0.2200 | 0.99: clear again, spot range × 0.01 |
| 1,200 | removed | 0 | – | 0 |

A grenade screens a straight line from 2 s to 58 s after the order: about a minute of cover for one use.

**6.9.2 Crossing a road under a machine gun.** Enemy MG at cell (100, 250); a road along rows y = 95..104;
our squad at y = 90 must cross north to y = 110, 300 m from the MG. The thrower at (100, 92) throws at
P = cell (100, 106) (28 m: allowed). At full size the cloud is a disc 9 cells across: x = 96..104 on row 106, y = 102..110 on column 100. A man
crossing at (100, 100) looks up column x = 100 at the MG: intermediate smoked cells y = 102..110, 9 cells,
opacity 4.5: **invisible**. A man at (106, 100), outside the disc's 9-cell width, is seen. Lesson: the
screen is 18 m wide; cross through its shadow, and throw it on the enemy's side of the road.

**6.9.3 A tank pops smoke at an ATGM.** MBT at (200, 200) m, an enemy ATGM team 500 m east at (700, 200).
`Smoke` toward the team: u = (1, 0), v = (0, 1); clouds at (230, 200), (226, 215), (226, 185) m = cells
(115, 100), (113, 107), (113, 92), starting next tick. The ray from the team to the tank runs along
row 100 through (115, 100): age 0 adds 0.5 (`r` 0), age 9 adds 1.5 (`r` = floor(4 × 10 / 40) = 1): the
team loses sight 10 ticks after the order, and its side's spotting memory runs out 60 ticks after the
last spotting tick that saw the tank. The tank then has ~44 s to reverse out of the line of fire.

**6.9.4 Mortar smoke, unobserved.** `mortar_81` 700 m from P with nobody watching: launches at 160, 240
and 320, each with 50 m of scatter (`indirect-fire.md` §6.3), landing 162 ticks later. Three 32 m
discs within ~50 m of P: a ragged screen ~100 m wide for 2 min, with gaps. Observed, the second and
third rounds land closer (31 m, 12 m), a tighter screen but slower to lay.

### 6.10 Tests the sim must pass (T-SMK)
Open grid 256 × 256 cells unless stated; `combat_rules.json` as shipped. Where a test needs a cloud at an
exact place and tick, the sim lane adds a test-only way to add a cloud of source S with centre cell c and
`startTick` t (any form; it must use the same list and layer code as the orders). "Soldier" = infantry
with 1,000 hp and a weapon with `suppression` 0 (as `test_cover.cpp`), range 400 m, unless stated.

- **T-SMK-1 (growth and fade, exact):** grenade cloud at (100, 100), `startTick` 0. Cells covered at ticks
  0, 18, 19, 38, 39, 59, 79, 899: 1, 1, 5, 5, 13, 29, 49, 49; `smokeDensity(100, 100)` = 1 at tick 900;
  0.5 at 1,050; 1/300 at 1,199 (each ± 1e-6); at 1,200 the cloud is gone and every cell is 0. At tick 79,
  (104, 100) is covered and (104, 101) is not (16 ≤ 16; 17 > 16).
- **T-SMK-2 (LOS through a cloud):** full grenade cloud at (100, 100) (age 100). O = (10, 100), T = (190, 100):
  opacity 4.5 (± 1e-4), blocked; along row 104, O = (10, 104), T = (190, 104): 0.5, clear; row 103: 2.5;
  row 105: 0. `los(O, T) = los(T, O)` in each case. Row 100 at age 1,140 (d = 0.2): 0.9, clear; at age 1,130
  (d = 7/30): 1.05, blocked.
- **T-SMK-3 (inside and at the edge):** the same full cloud. (a) O = (100, 100), T = (101, 100): 0.5, clear.
  (b) T = (102, 100): 1.0, blocked. (c) O = (10, 100) in the open, stationary infantry T = (96, 100), just
  inside: opacity 0.25, R = 400 × 0.6 × 0.75 = 180 m ≥ 172 m: T is spotted. Move T to (97, 100): 0.75,
  R = 60 m < 174 m: never spotted. (d) O = T = (100, 100): 0.
- **T-SMK-4 (no fire through smoke, and back):** soldiers O at (50, 100) and T at (150, 100), enemies, 200 m
  apart, stationary; both shoot from tick 0 (R = 240 m). Add a grenade cloud at (100, 100) with
  `startTick` 1,000. There is **no `Shot` on ticks 1,019 to 2,189** (from age 19 the row is blocked; in the
  fade it clears at age 1,134, but R = 240 × (1 − 4.5 d) reaches 200 m only at age 1,189, and spotting runs
  on multiples of 5); both fire again at **tick 2,190** (d = 1/30, R = 204 m). The cloud is gone at 2,200.
- **T-SMK-5 (the Smoke order, grenade):** a one-soldier rifle squad at (100, 100) m, halted. `Smoke` at
  (129, 100) at tick t: accepted, `SmokeLaunched` with this soldier, charges 2 → 1, a cloud with centre
  (64, 50) and `startTick` t + 20; at t + 20 exactly cell (64, 50) has smoke. `Smoke` again at t + 100:
  `OrderDropped` (cooldown); at t + 200: accepted, charges 0; at t + 400: `OrderDropped` (no charges). A
  fresh squad: P at (131, 100) (31 m) → dropped; P outside the map → dropped; the squad broken → dropped;
  the squad pinned → accepted. A truck squad (no source) → dropped. Thrower choice: a two-soldier squad
  with members at (100, 100) and (100, 140) m, P = (100, 165): accepted, the thrower is the second member
  (25 m; the first is 65 m away).
- **T-SMK-6 (dischargers):** MBT at (200, 200) m, `Smoke` toward (300, 200) at tick t: three clouds, ids in
  offset order, centres (115, 100), (113, 107), (113, 92), `startTick` t + 1. An enemy soldier at (700, 200) m:
  `losOpacity` between its cell and the MBT's is 0.5 on ticks t + 1 to t + 9 and ≥ 1 from t + 10. `Smoke`
  again at t + 50: dropped (cooldown 100); at t + 100: accepted; at t + 200: dropped (2 salvos used).
  `Smoke` at a point 0.5 m from the MBT: dropped.
- **T-SMK-7 (mortar smoke):** `mortar_81` squad at (100, 500) m on a 512 × 512 grid, no other soldier on its
  side; an unarmed enemy soldier (suppressible) stands at P = (800, 500). `FireMission (P, Smoke)` at tick 0:
  `RoundLaunched` (shell Smoke) at 160, 240, 320, each with spread 50; `FireMissionComplete` at 320; `Impact`
  (shell Smoke) at 322, 402, 482; after each, one cloud (`rc` 8) with centre cell(I) and `startTick` =
  impact + 1. The enemy soldier gets no `Hit` and its suppression stays 0. The launches draw the same four
  values as HE (same seed, same I as an HE mission). `FireMission (P, Smoke)` from a `mortar_120_guided`
  squad: `OrderDropped`. `shell = 7`: ignored, no event. T-HE-4 still passes (default shell HE).
- **T-SMK-8 (smoke blinds the observer):** `indirect-fire.md` T-HE-4's observed setup (observer at
  (750, 500) m, P = (800, 500), 512 × 512 grid) plus a grenade cloud at cell(P) = (400, 250) with `startTick` 0:
  the ray from the observer's cell (375, 250) has opacity 4 × 0.5 + 0.25 = 2.25, so P is not observed. HE
  launches are at 160, 240, …, 880, all with spread 50 and no adjust wait (the cloud is at d ≥ 0.52 until the
  last round lands at 1,042, opacity ≥ 1.18). Without the cloud: T-HE-4's observed timeline.
- **T-SMK-9 (cap and overlap):** with `max_clouds` 128, adding 129 clouds leaves 128, the lowest id gone.
  Cloud A at (100, 100) aged 1,050 (d 0.5) and cloud B full at (103, 100): `smokeDensity` is 1 at (100, 100)
  (max, not 1.5), 0.5 at (96, 100) (A only), 1 at (107, 100) (B only).
- **T-SMK-10 (determinism):** a replay with grenade, discharger and mortar smoke gives the same hash on two
  runs and on Linux and Windows (the existing CI compare). Adding the smoke state changes the reference
  hashes once; behaviour of the reference runs does not change (none sends `Smoke`).

### 6.11 Not in M1
Wind and drift; plumes, thin edges and smoke rising over buildings; thermal sights that see through plain
smoke (per-source `blocks_thermal` and per-unit optics); smoke from burning vehicles and buildings (a
brewed-up hulk would be a natural source: `vehicles.md` §8, later); white phosphorus burning effects;
artillery smoke (howitzers have no `shells` entry; they cannot fire on map 01 anyway); smoke rounds from
tank guns or grenade launchers; resupply of charges; AI or automatic smoke (vehicles popping smoke on
a laser warning, squads smoking a fall-back): every smoke is a player order in M1.

### 6.12 Build order
Sim (`role:sim`), after the validator checks (lead) merge:
1. **S1 clouds, LOS and the Smoke order:** load `smoke`; carriers at spawn; the cloud list and layer
   (§6.2); the LOS term (§6.6); `Smoke` for grenades and dischargers (§6.3–6.4); events; read API.
   Tests T-SMK-1 to 6, 9, 10. Hashes change once.
2. **S2 mortar smoke:** `shell` on `FireMission`, rounds and events (§6.5). Tests T-SMK-7, 8. Needs
   `indirect-fire.md` S1 (fire missions) first.

Unreal (`role:unreal`), after sim S1: `B` and the order bar button, cursor previews and reasons, card
charges, launch arcs, cloud volumes matching §6.8, the debug overlay; mortar smoke presentation after S2.

All three are built: S1 is #195 (PR #216), S2 is #196 (PR #323), Unreal is #197 (PR #783). The validator
checks for the `smoke` block are #194 (PR #198).

### 6.13 As built and not verified (#197)
What PR #783 built against §6.8, and what it did not check:

| §6.8 item | As built | Checked |
| --- | --- | --- |
| Order bar, `B` | `SMOKE` on row 2 after `HOLD FIRE`, shown only while a selected squad can use smoke; `B` is in the order-key `Validate()`. The armed click sends `FireMission (P, Smoke)` to indirect squads with a smoke shell and `Smoke (P)` to other squads with a source; broken squads are skipped. Esc, right click, a new selection or another armed order cancels | automation tests (key clashes, row 2 width at three screen widths, button absent without smoke); battle-map run: one click sent `Smoke` from a rifle section and an MBT |
| Cursor previews | the discs of §6.8 per squad that would get an order; white if any would accept, else red with `NO SMOKE LEFT`, `RELOADING n s` or `OUT OF RANGE` | white preview seen on the battle map (4 discs); **the red reasons are unit-tested only**, never seen on screen |
| Card | `Smoke 2` / `S2`; mortar `Firing smoke n left`, `Ranging smoke k/n` | automation test (labels); **the mortar labels were not seen on screen** |
| Grenade launch | arc over `delay_s`, a thin trail, a landing puff; only for an own or spotted thrower | battle-map run |
| Discharger launch | the pop that existed before #197: four grey puffs from the vehicle toward P. **Differs from §6.8:** no separate streak to each of the three discs. Accepted as built: the clouds appear one tick later and show where the discs are | not captured on its own |
| Mortar smoke | the HE launch and incoming rules; impact is the existing pop and white burst; the destruction effects skip `Impact.shell = Smoke` (no section mark, no shaken foliage, no crater) | **not seen on screen** (neither `Ranging smoke` nor the impact pop was captured) |
| No shellfire toast | nothing to suppress: **the HUD has no shellfire toast yet**. When one is added, it must skip `Impact.shell = Smoke` | n/a |
| Clouds | one volume per active cloud, footprint radius `2r + 1` m, opacity ∝ `d`, sprites kept inside the footprint, steps of `r` eased (2 m per 0.5 s), waiting clouds not drawn | automation test (footprint, alpha); battle-map run with the overlay: clouds inside the smoked cells |
| Debug overlay | `Contention.Overlay smoke` and `Contention.Debug Smoke 1` tint cells with `smoke(c) > 0`, alpha = `smoke(c)` (so a density-1 cell is fully opaque) | automation test (overlay) |

Unattended checks: `Contention.SmokeArm` console command and `tools/unreal/run_smoke_shots.ps1`. The
mortar presentation and the red reasons are the next things to capture with them.

---

## Events
`World::events()` lists what happened in the last step: `Shot`, `Hit`, `Kill` (built), and
`CoverHit` (built, #84), each with the shooter, target and weapon; `StateChanged` (soldier, new state)
and `SquadBroken` / `SquadRallied` (squad) (built, #85); `orders.md` (#115) adds `OrderDropped` (squad,
command type); smoke (section 6.7) adds `SmokeLaunched`. Presentation uses them for tracers, impacts,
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
inside its footprint. One feature per cell; if two overlap, building > wall > hedge. Map props (cars,
sheds, woodpiles, bales, garden fences) are small features with their own sight, cover and movement
numbers in `data/props.json`: `docs/design/props.md` (#248, designed). The full map
format, rasterisation rules and the movement cost of crossing features (`data/features.csv`) are in
`docs/design/maps.md` (#73).

## Not yet
Height (ridges, building heights, hull-down), stance chosen by the soldier (garrisoned buildings: `buildings.md`, #201),
night, optics per unit, detection that builds over time, hit locations, vehicles firing all
their weapons, indirect fire and its suppression (designed: `indirect-fire.md`, #180), air defence, a slow morale meter. Armour facing,
penetration roll, subsystem damage, vehicle "shaken" and crew bail-out are designed in
`vehicles.md` §8 (#136, not built).

## Implementation issues
Filed after this page merges: LOS and spotting, cover in the hit roll, suppression and broken squads
(`role:sim`), and the validator checks for `combat_rules.json` (`role:lead`, merges before the sim reads
the file). Each issue points at its sections of this page and their tests.
