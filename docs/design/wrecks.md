# Wrecks: destroyed and immobilised vehicles become cover (v1: #1319 designed, not built; build issues #1334, #1335, #1337, §15)

*Today a destroyed vehicle is never cover: `combat.md` §1.2 lists "Hulk (vehicle wreck, later)", `simcore` has
`Feature::Hulk` with its sight row (`combat_rules.json` → `features.hulk`) and its movement row (`features.csv`
`hulk`), and `map.cpp` says "Hulk is never placed by a map". This page makes the sim place hulks. A vehicle that
dies, or is immobilised, lays its hull's footprint on the World's own grid as hulk cells in the tick it happens. A
brewed-up one burns first: its cells give no cover, a fire cloud hides it, and the heat keeps men away. Cover,
sight, movement, the cover search, the drills and the HUD then read hulk cells like any other feature. New numbers:
`data/combat_rules.json` → `hulks` (§10). Research, prototype and measurements: `docs/research/53-wrecks.md`; the
worked examples' expected values: `docs/research/53-wrecks-examples.py`.*

Design aim: **a dead tank changes the ground.** The PO (ADR-0013, 2026-12-21) wants squads that "make good use of
available terrain and destroyed vehicles for cover". After a vehicle fight the field has steel on it: men go to
ground behind the wreck, it hides what is behind it, and tanks must go round it. A burning wreck is the other way:
for three minutes it is a smoke screen nobody can shelter at. **Realistic in shape** (the hull's real size, its
armour stops what it would stop, a stopped tank is cover too), **fun first** in four places named below: one cover
row for every hull (§4.1), a fire of three minutes, not hours (§5.2), heat that moves men but hurts nobody (§5.4),
and hulks that are never destroyed or moved (§16).

## 1. Terms
| Term | Meaning |
| --- | --- |
| cell, tick, opacity, cover cells | as `combat.md` (Terms, §1, §3.1) |
| vehicle | a soldier whose class is a key of `vehicle_damage.crew` (mbt, ifv, apc, truck, artillery, aa): an armoured target (`vehicles.md` §8.1). Air classes are never vehicles here |
| hulk | the record of one vehicle's wreck: its vehicle, its stage, the tick its stage began, its cells (§8) |
| hulk cell | a cell of a hulk. Its grid feature is `Feature::Hulk` (cold) or `Feature::BurningHulk` (burning) |
| stage | `cold` or `burning` (§5) |
| heat cell | a cell within Chebyshev distance `burning.heat_cells` (2) of any cell of a burning hulk (§5.4) |
| hull rectangle | the rectangle `length_m` × `width_m` of the vehicle's class (§3.1), centred on its position P, long axis along its hull heading h |

## 2. When a vehicle becomes a hulk
In the **hulk step** (§8.1) of the tick it happens:
1. **Dies** (`vehicles.md` §8.5 step 1: hp runs out, `knocked_out` or `brewed_up`): a hulk is placed (§3). Fate
   `brewed_up` makes it `burning` (§5); `knocked_out` makes it `cold`.
2. **Is immobilised** (`vehicles.md` §8.5 step 2, `mobility`) and lives, when `hulks.immobilised` is true: a `cold`
   hulk is placed. The vehicle never moves again (built), so its footprint is fixed. It is still alive: it spots,
   fires, is shot at and can die. When it later dies, it keeps its hulk and its cells; fate `brewed_up` turns that
   hulk `burning` (§5) on the death tick, fate `knocked_out` changes nothing.
3. Nothing else makes a hulk: a disarmed (firepower) or shaken vehicle is not one, nor is a vehicle that is merely
   halted.

**Why an immobilised vehicle is cover (the issue's question).** Men shelter behind a stopped tank (lead vehicles
covering dismounted infantry is how armour and infantry clear a street, research §1), and the rule costs nothing new:
the cells are the same as the wreck it may become. It is still the target: fire at it does not touch the men behind
it in this sim (direct fire hits only its target; HE has its own blast rules), so the danger of standing next to a
target is not modelled (§16). A vehicle that is only halted gives no cover: its cells would have to follow it.

`hulks.enabled` false, or the block absent, or no `vehicle_damage` rules: no hulk is ever placed, bit for bit as
before (§12).

## 3. Footprint

### 3.1 The rule
Data per vehicle class (`hulks.footprint_m.<class>`): `length_m` (hull length along the heading, gun excluded) and
`width_m` (across it).

| class | `length_m` | `width_m` | mean cells (area / 4) | reference |
| --- | --- | --- | --- | --- |
| mbt | 7.6 | 3.6 | 6.8 | modern main battle tank hulls: 6.9–7.9 m by 3.6–3.8 m |
| ifv | 6.8 | 3.2 | 5.4 | tracked and wheeled IFVs: 6.5–7.6 m by 3.1–3.6 m |
| apc | 7.4 | 2.9 | 5.4 | 8×8 APCs: 7.0–7.9 m by 2.7–3.0 m |
| truck | 6.0 | 2.5 | 3.8 | light tactical vehicles: 4.6–6.2 m by 2.2–2.5 m |
| artillery | 7.2 | 3.4 | 6.1 | self-propelled guns: hull 6.2–7.5 m by 3.2–3.5 m (wheeled guns longer, capped) |
| aa | 7.4 | 3.3 | 6.1 | gun and missile air-defence vehicles on tank or 8×8 hulls |

With P the vehicle's position and h its hull heading (`soldierHeading`, kept normalised by the mover) at the hulk
step, and `cp = cell(P)`, the **footprint** is, for every cell c = `(cp.x + dx, cp.y + dy)` with dx, dy in −2..2,
in row order (dy outer, dx inner), the cells for which all hold:
1. c is in the grid;
2. c's centre `C = (2c.x + 1, 2c.y + 1)` is inside the hull rectangle, or c = cp:
   ```
   d      = C − P                                  # Scalar
   along  = h.x × d.x + h.y × d.y
   across = h.x × d.y − h.y × d.x
   inside ⇔ |along| ≤ length_m × 0.5  and  |across| ≤ width_m × 0.5     # inclusive
   ```
   Each operation in this order, in `Scalar` (float), so every platform gets the same cells (ADR-0003; no
   trigonometry: h is already a vector). `length_m × 0.5` and `width_m × 0.5` may be computed once at load;
3. c **can take a hulk** (§3.2).

This is `maps.md` rule P (a cell belongs to a polygon when its centre is inside it), so the mean cell count over
positions is the hull's area / 4 exactly (research §3): a tank lying square on the grid with P on a cell centre
covers 3 cells in a row (6 × 2 m), the same tank with P on a cell corner 8 (8 × 4 m). Its own cell is always in,
so a hulk is never empty unless that cell cannot take one either (§3.2).

**Why the 5 × 5 block is enough (and why it matters).** The schema keeps `length_m ≤ 8` and `width_m ≤ 4`, so every
point of the rectangle is within `√(4² + 2²) = 4.47 m` of P on each axis, and a cell centre three cells from cp is
at least 5 m from P on that axis. Every footprint cell is therefore within **Chebyshev 2 of cp** (the oracle checks
28,800 placements at 8 × 4 m: never 3). With `los.peek_cells` 2, a hulk cell never adds opacity to a ray that
starts or ends at its own vehicle (`combat.md` §1.2: peek cells within 2 of either end add nothing): a live
immobilised vehicle is never hidden by its own hulk, and never hides its own targets.

### 3.2 Cells that cannot take a hulk
A cell is skipped (it keeps what it has) when, at the hulk step:
- its grid feature is not `None` (a hedge, wall, building, prop, ruin, trunk, destruction row, or another hulk's
  cell: the first hulk keeps a shared cell, whatever the stages);
- it is a cell of a building (`buildings_.at(c)`: a breach gap's `None` cell inside a facade too), or
- its terrain is water.

A **gone** line cell (a hedge, wall or fence a tank crushed, feature `None`) **does** take a hulk: a tank killed in
the gap it made plugs it. Its line state stays in the cell damage table under the hulk (§8.3).

### 3.3 Worked examples (`53-wrecks-examples.py`)
| # | vehicle | P | h | footprint |
| --- | --- | --- | --- | --- |
| E1 | mbt 7.6 × 3.6 | (101, 101) | east (1, 0) | 3 cells: (49,50) (50,50) (51,50) |
| E2 | mbt | (100, 100) | east | 8 cells: x 48–51, y 49–50 |
| E3 | mbt | (101, 101) | north-east (0.70710677, 0.70710677) | 7 cells: (49,49) (50,49) (49,50) (50,50) (51,50) (50,51) (51,51) |
| E4 | truck 6.0 × 2.5 | (101, 101) | north (0, 1) | 3 cells: (50,49) (50,50) (50,51) |
| E5 | mbt | (100.5, 101.3) | east; a wall at (49, 50) | 7 cells: (48,50) (50,50) (51,50) (48,51) (49,51) (50,51) (51,51) |
| E6 | ifv 6.8 × 3.2 | (101, 101) | east | 3 cells: (49,50) (50,50) (51,50) |

E1 against E2: the across half-width 1.8 m misses the next row's centres (2 m) when P is on a centre and reaches two
rows when P is on a cell edge (1 m each side). Over positions it averages out (§3.1).

### 3.4 What is already standing there
- **Men** stay where they are. Hulk cells are passable on foot (§6), so nobody is pushed. A man whose cover cell is
  now a hulk cell keeps it, as a man on a wall cell does (`formations.md` §11.4); he has the hulk's cover from every
  side until his squad next takes cover. Bailed-out crews and dismounting passengers appear at P, on a hulk cell,
  and walk off it (crews fall back, `vehicles.md` §8.6).
- **Props** keep their cells (§3.2).
- **Another living vehicle** standing in a footprint cell (vehicles drive through one another; a column killed nose
  to tail overlaps) drives out freely: the built guard refuses a step only *into* a blocked cell, and a vehicle
  already standing in one moves (`vehicles.md` §9.7 "as built"; `Pathfinder` starts from an impassable cell). A
  vehicle whose route crosses new hulk cells plans again (§6); if it still meets one, the guard holds it there:
  back-off, and after `maxBackoffs` a `MoveFailed` (built, §13).

## 4. Cover and sight of a cold hulk

### 4.1 The rows (unchanged data)
A cold hulk cell reads the existing rows, as `combat.md` §1.2 and `maps.md` §4 already define them:

| Row | Value | Effect |
| --- | --- | --- |
| `combat_rules.json` → `features.hulk` | cover `heavy`, concealment 0.3, opacity 1.0, peek | blocks sight like a hedge (a man right behind it sees out and is seen), heavy cover from the side it lies on |
| `features.csv` `hulk` | foot ×2.0, wheeled impassable, tracked impassable, drawn 2.5 m | men climb over or go round; vehicles go round |

So: `hit_mult` 0.4, `block_chance` 0.5, `supp_mult` 0.4, `recovery_mult` 2.0 (the `heavy` row of `cover`), and HE
`cover_exposure.heavy` 0.4 (`indirect-fire.md` §5.2). Cover stays directional (`combat.md` §3.1): the hulk protects
a man only when it lies between him and the shooter within `cover_reach_cells` (4 m).

**Fun first: one row for every hull.** A burnt-out light truck and a tank hull read the same in sight and cover
class, so the HUD's one "heavy" means one thing. What the hull is made of matters only for what goes through it
(§4.2).

### 4.2 What a struck round does: the hull's armour stops it (new rule)
`combat.md` §3.3 step 2: a hit on a man in heavy cover draws `u2`; the cover is struck if `u2 < block_chance`, and the
round is stopped if `pen ≤ block_pen` (2), else it goes through. The struck cell is the one `destruction.md` §3.3
already finds (`struckCell`: the man's own cell if it holds a heavy feature, else the first heavy feature cell on the
walk toward the shooter within reach). New: **when the struck cell is a cell of a hulk (cold; a burning hulk gives no
cover, so it is never struck), the round is stopped if**

```
pen ≤ max(cover.heavy.block_pen, armour[stop_armour] of the hulk's vehicle's unit)
```

with `hulks.stop_armour` = `side` (the `armour_side` column of `units.csv`; `none` = the `heavy` row's `block_pen`
alone). No new draw: `u2` is drawn exactly as built.

| hulk (`units.csv`, every faction) | `armour_side` | stops (pen ≤) | goes through |
| --- | --- | --- | --- |
| main battle tanks | 6–10 | rifles (0), GPMG (1), HMG (3), 30 mm autocannon (5) | tank guns, rockets, ATGMs |
| IFVs, APCs; the heavier artillery and air-defence vehicles | 3–4 | rifles, GPMG, HMG | autocannon and up |
| light vehicles: trucks, LTVs, the lighter artillery and air-defence vehicles | 0–2 | rifles, GPMG (the heavy row's 2) | HMG and up, as a wall |

**Realism:** a tank's side armour defeats heavy machine-gun and light autocannon fire; a burnt-out truck is an engine
block and little else. Shaped-charge and kinetic rounds through a hull "go through" here, which overstates what
reaches a man lying behind 3.6 m of tank (research §2); fun first, the round still has to hit him (`block_chance`).

### 4.3 HE, smoke, height
- **HE** (`indirect-fire.md` §5.2, direct_soft and indirect): `cover_exposure` by the cover class, `heavy` 0.4 for a
  cold hulk, as for a wall; a burning hulk (`none`) 1.0. No new rule.
- **Smoke** is not cover (`combat.md` §6.6); a hulk is.
- **Height in sight** (`height-sight.md`, designed): features stay 2D, so a hulk blocks with opacity 1 whatever the
  heights (§2.5 there). Hulks are **low** features for an elevated pair (`buildings.md` §7.2, `isLowFeature`), as
  `combat.md` already lists: a man upstairs sees over a hulk. `BurningHulk` is low too.

### 4.4 Worked examples (still rifleman behind cover, calm shooter, clear line, 200 m; research script)
| shooter (pen) | hits (× heavy `hit_mult`) | hurts behind a wall | behind any MBT hulk (side 6–10) | behind a light-vehicle hulk (side 0–2) |
| --- | --- | --- | --- | --- |
| `rifle_556` (0) | 0.01858 | 0.00929 | 0.00929 | 0.00929 |
| `gpmg_762` (1) | 0.02520 | 0.01260 | 0.01260 | 0.01260 |
| `hmg_127` (3) | 0.02384 | 0.02384 | **0.01192** | 0.02384 |
| `autocannon_30` (5; kind cannon: no `man_target` factors) | 0.17000 | 0.17000 | **0.08500** | 0.17000 |

The rifle numbers: `0.35 + (0.08 − 0.35) × 200/400 = 0.215`; range factor `1 / (1 + (200/150)²) = 0.36`; × 0.6
stationary × 0.4 heavy = 0.01858; half struck and stopped = 0.00929 (`combat.md` §3.6). Each hulk column holds for
every vehicle of its class: the script uses the class's lowest side armour (MBT 6, light vehicle 2 after the floor),
and every pen in the table is at or below 6. An APC or IFV hulk (side 4) stops the first three rows like an MBT and
lets the autocannon through (0.17000).

### 4.5 A live immobilised vehicle and its own hulk
Its own hulk cells must not help it:
- **Cover:** vehicles have `uses_cover` false, so their cover is `none` anyway (built).
- **Concealment** applies to every ground class (`combat.md` §3.1), and spotting multiplies the spot range by
  `1 − concealment` (`combat.md` §2.1). When the target t of a spotting check is a vehicle, `coverAgainst`'s
  concealment for t **skips the cells of t's own hulk** (it still counts every other feature, another hulk
  included). Without this an immobilised tank would be 30 % harder to spot because it was hit.
- **Sight:** own hulk cells are within peek of the vehicle (§3.1), so they never add opacity to its rays.

## 5. A burning hulk

### 5.1 The row
While `burning`, the hulk's cells hold the new grid feature **`Feature::BurningHulk`** = 11, appended after `Ruin`;
like `Ruin`, never in a map file (`featureFromName` has no name for it, as for `Ruin`): only a World's own grid
holds it.
**`kFeatureCount` becomes 12**, so the destruction slots (`destructionFeature(slot)` = `kFeatureCount + slot`, today
11 + slot) move to 12 + slot and `kGridFeatureCount` grows by one. What that touches, all in S-HULK (or U-HULK for
`Source/`):
- the `static_assert` on the feature count in `data.cpp` (the values no map holds become None, Ruin, BurningHulk);
- every `switch` over `Feature`: `isLowFeature` (`los.h`: `BurningHulk` is low), `featurePriority` (`map.cpp`:
  0, never placed by a map);
- the two content-hash loops over `0 … kFeatureCount − 1` in `DataTables::contentHash` (`terrain.featureMultiplier`
  and `CombatRules::features`) **skip `BurningHulk`**: its row is hashed with the `hulks` block, as the destruction
  rows are hashed with theirs, so data without the block keeps its content hash;
- the presentation's per-type arrays sized `kFeatureCount` (`ContentionMapView.cpp`) and the overlay colour test
  (`ContentionPropsTests.cpp`): U-HULK.

Its rows come from `hulks.burning.row`:

| Key | Value | Why |
| --- | --- | --- |
| `cover` | `none` | nobody shelters at a burning vehicle: no hit, block, suppression or HE benefit |
| `concealment` | 0.3 | as a cold hulk |
| `opacity`, `peek` | 1.0, true | flames and hull still block sight, as a cold hulk |
| `mult_foot`, `mult_wheeled`, `mult_tracked` | 6.0, 0, 0 | paths go round it (as a burning car, `destruction.md` §4); vehicles cannot pass |

`CombatRules::features[BurningHulk]` is filled from this row at load. Its movement multipliers go into the loaded
`DataTables::terrain.featureMultiplier[BurningHulk]` once both files are read, so every World's copy of the terrain
rules (`config_.data->terrain`, `destrTerrain_`, `ruinTerrain_`: all are copies of it) carries the row and no
rebuild, whichever copy it uses, can give a burning hulk cell another cost. Without the block the entry stays at its
default (the cell never exists).

### 5.2 How long
`burning.burn_s` = **180 s** (3,600 ticks) from the tick it began, `tb`. In the hulk step of the first tick with
`tick − tb ≥ round(burn_s × 20)`, the hulk turns `cold`: its cells become `Feature::Hulk`, costs rebuilt.

**Fun first:** a real brewed-up tank burns far longer (its fuel and ammunition can burn for hours; research §2).
Three minutes denies the wreck for one phase of a fight, matches the wreck fire the presentation already draws
(#907: 150 s of fire fading over 30 s), and then gives the field its cover.

### 5.3 The fire cloud
On the tick it starts burning, one cloud of the built list (`combat.md` §6.2) with source **`Fire`** (built for
building fire, `building-fire.md` §9):

| Field | Value |
| --- | --- |
| centre | cell(P) |
| `rc` | `burning.smoke.radius_m / 2` = 4 cells (a disc 18 m across, 49 cells, as a hand smoke grenade) |
| `startTick` | `tb + 1` (nothing made this tick is active this tick) |
| `buildTicks`, `fadeTicks` | `round(burning.smoke.build_s × 20)` (20 s), `round(burning.smoke.fade_s × 20)` (30 s) |
| `lifeTicks` | `round(burn_s × 20)` |

It is a fire cloud in every way: it blocks sight and blinds observers, is not cover, is neither counted nor removed
by `smoke.max_clouds`, and the weather's `smoke_life_mult` does not apply (`building-fire.md` §9). It is removed in
step 1b of tick `tb + 1 + lifeTicks`, one tick after the hulk turns cold (as a building's fire cloud). A vehicle that
dies burning on another hulk's cells with no cell of its own (§3.2) still makes its cloud.

**Fun first:** real wreck smoke rises in a column and drifts; ours lies as a disc round the wreck, so the player sees
exactly what it hides (`combat.md` §6.2).

### 5.4 Heat
While a hulk burns:
1. **Rank.** `rank(c)` (`formations.md` §11.1) of a heat cell is **0**, whatever its cover or hiddenness. Every
   reader of rank inherits this with no other change (§7): the halt's and the under-fire cover search never choose a
   heat cell (they need a rank above `here`), a man in one counts as "in the open" for the HUD's pip and dots, the
   wounded crawl and the drag never end beside a fire. Without it, cells just behind the burning hull (its opacity 1
   blocks rays to cells beyond peek reach) and cells beside other cover near the wreck still rank 1 or 2, and the
   search would send men to stand by the flames. (`coverRank` reads no smoke: the fire cloud plays no part here.)
2. **Eviction.** In the hulk step of tick `tb`, after every stage change of that step: each squad in index order
   that is not `moving`, not broken, with garrison state `None` and mount state `None`, and with a living member
   whose class uses cover standing in a heat cell of a hulk that began burning this tick, **takes cover as at a
   halt** (`formations.md` §11.3–§11.4, `take_cover.radius_cells`, its reservations; this is §11.2's reason 6). A man
   in a heat cell has `here` = 0, so he moves to the best cell in reach that ranks above 0, if any; his squad-mates
   follow §11.4 as at any halt. Moving squads are left alone (their formation step gives goals as built; a burning
   hulk costs ×6 on foot, so paths go round it), and so is the bailed-out crew, which is running.
3. **No damage.** Heat hurts nobody. **Fun first:** a cook-off can kill men beside a tank (§16); here the
   fire only moves them.

`burning.heat_cells` = 2: a man within 4 m of the burning hull (beyond its cells) is too close.

## 6. Movement
Hulk cells change the grid's movement costs (each changed cell is written as §8.1 step b says, with terrain rules
that carry the `BurningHulk` row, §5.1), and the path finder rescans once per hulk step that changed a cell
(`Pathfinder::refreshCosts`, as the destruction step does):
- **Infantry** path round or climb over: cold ×2.0 (a hulk 2 cells wide costs as much as 4 cells of open ground),
  burning ×6.0.
- **Vehicles** cannot enter a hulk cell (wheeled and tracked 0 in both rows). Goals that fall on one snap to the
  nearest cell they can enter (`snapGoal`, built). **Routes are checked again:** after its `refreshCosts` the hulk
  step runs the destruction step's `repathBlocked` (`destruction.md` §10: a squad with a driving vehicle leader
  that waits for its path or whose remaining route crosses a cell it cannot enter plans again to the same
  destination, or halts with `MoveFailed`), with one change: for the hulk step it tests wheeled **and tracked**
  leaders, each with its own mobility (a parameter; the trunk step's call stays wheeled-only, so no run without hulks
  moves). A vehicle standing on a hulk cell can still leave (the route test skips its first cell; the path finder
  accepts an impassable start). The prototype measured in §11 did not re-plan; S-HULK's re-soak measures it.
  The tight-cell cost (`vehicles.md` §9.3, V1) treats hulk cells as blocked neighbours, so paths keep a cell clear
  of them.

## 7. Use: the cover search, the drills, the opponent AI
**Nothing changes in the search itself: it reads cover generically.** Every halted-squad cover search
(`formations.md` §11.4), the under-fire re-take (§13.4, 6 m), the react-to-contact dive and the bound's dives
(`drills.md` §3, §4), the wounded crawl and the drag (`drills.md` §6) and the HUD's cover rank all call one function,
`World::coverRank`, which reads `coverAgainst` and `losOpacity` on the World's grid `config_.grid`. **The World owns
its grid copy whenever `hulks.enabled` is true** (added to the ownership condition in the World's constructor beside
building damage, breaching and destruction), so hulk cells are never written to a grid another World shares. A cold
hulk cell is a heavy feature with opacity 1, so the cell behind it ranks 2 exactly as the cell behind a wall;
candidates may not be feature cells and the walk to them may not visit one (§11.4 step 3), so men take cover
**behind** a hulk and never climb over it to get there. The only new reads are §5.4's heat rank and §4.5's own-hulk
concealment.

Rules that look for a **wall** by name (`Feature::Wall`: the wall-line formation slots and gates of `formations.md`,
`wallStep`, breaching) do not apply to hulks. Engineers cannot breach a hulk (`engineers.md` Terms: not breachable).

**The opponent AI** (`opponent-ai.md`) picks points, stage positions and stand-offs; it reads no cover itself. Its
squads take cover by the squad rules above, so they use hulks as the player's do. Its vehicle goals snap off hulk
cells (`snapGoal`). Its knowledge stays within the firewall (§3 there): the hulk is on the shared grid, which both
sides see. Nothing changes in `commander.cpp`.

## 8. Order of a tick, state, events, read API, hash, snapshot

### 8.1 Order of a tick (adds to `combat.md` §5, `building-fire.md` §11)
6. Apply (`applyDamage`, ending with passengers and crew bail-outs, as built); then **the hulk step**, before the
   building fire step:
   a. **Cooling:** each burning hulk in creation order whose time is up (§5.2) turns cold;
   b. **New hulks and brew-ups:** each vehicle that died or was immobilised in this apply step, in soldier index
      order: place its hulk (§2, §3) or turn its existing hulk burning (§2 item 2); a hulk that begins burning
      adds its fire cloud (§5.3);
   - **Writing a cell** (here, in a, and in the snapshot restore): set its owner in `hulkAt`, then, when the cell
     rules are on (`cellsOn_`), call `settleCell(c)`, which (with §8.3's priority) sets the stage's feature, hides a
     crater under it and rebuilds the costs with `destrTerrain_`; otherwise `setFeature` to the stage's feature and
     `rebuildCostsAt` with `config_.data->terrain` (the rules `clearGapCell` uses; both carry the `BurningHulk`
     row, §5.1);
   c. if a cell changed in a or b: one `refreshCosts`, then `repathBlocked` for wheeled and tracked leaders (§6);
   d. **Eviction** (§5.4 item 2) for the hulks that began burning in b.

   Hulk cells are on the grid from step 6 of the death tick: the rest of this tick (building fire, building damage,
   destruction, the drills of 7b, movement in 8) and every later tick read them. Spotting and shots of this tick
   already ran against the start of the tick, as for every apply-step change.
1b. The fire cloud is removed with the others (§5.3).

### 8.2 State (in `World::stateHash()` and the snapshot)
The hulk list in creation order. Per hulk: `vehicle` (u32 soldier index), `stage` (u8: 0 cold, 1 burning),
`stageTick` (the tick its stage began: placement for cold, `tb` for burning), the cell count and each cell (x, y)
in footprint order. Hashed **only when the list is non-empty**, so a run in which no vehicle dies or is
immobilised keeps its state hash (its content hash moves once, §12). Derived, not hashed: the per-cell owner table
(`hulkAt`: vehicle or none), the cells' grid features and costs.

**Snapshot:** the list is always written (its count first, 0 included), so a save needs no presence flag. On
load each value is checked before it is stored, and the load is refused at the first bad one: a non-empty list
when `hulks.enabled` is false; `vehicle` not a vehicle's soldier index, or listed twice; `stage` not 0 or 1;
`stageTick` after the saved tick, or for a burning hulk more than `round(burn_s × 20)` ticks before it; a cell
count over 25; a cell off the grid or owned by an earlier hulk. Then, after the grid's other layers are restored
(lines, trees, craters, ruins, props), the owner table is rebuilt and each hulk cell is written as §8.1 step b
says, then one `refreshCosts`. `kSnapshotVersion` + 1, with one refusal test per check.

### 8.3 Other grid layers under a hulk
`World::settleCell` rewrites a line cell's feature from its line state (`destruction.md` §5). A hulk cell keeps its
hulk feature there: **a cell with an owner in `hulkAt` reads its hulk's stage feature, before the line state and the
trunk**, and its crater waits under it: `settleCell` shows a crater only on a featureless cell (built), which is why
every hulk cell write goes through it when the cell rules are on (§8.1 b). Nothing removes a hulk
(§16), so the line state never shows again.

### 8.4 Events, read API
- Events (output only, not hashed): `HulkPlaced` (vehicle, stage, cell count), `HulkStage` (vehicle, stage) when an
  existing hulk begins burning or cools.
- Read API: `hulks()` (each: vehicle, stage, stageTick, cells), `hulkAt(CellXY)` (vehicle or `kNoSoldier`),
  `hulkBurnTicks()` (for the presentation's fire fade). `smokeClouds()` lists the fire cloud with source `Fire`.

### 8.5 Cost
At most one footprint (25 cell tests) per vehicle loss; the heat test runs only while a hulk burns: a scan of the
burning hulks' cells (≤ 25 each) per `coverRank` call; the slice saw at most five brew-ups in a match in 1,800
prototype matches (research §4.2).

## 9. What the player sees (adds to `hud.md`; Unreal follow-up U-HULK)
- **Cover indicator: nothing new.** The section pip, the in-cover count and the per-man dots read
  `soldierCoverRank` (`formations.md` §11.7), so a man behind a hulk shows "in cover" like a man behind a wall, and
  a man in a heat cell shows "in the open". U-HULK adds a test for it. The other presentation readers of
  `soldierCoverRank` (the battle view's pose choice in `ContentionBattleView.cpp` and `ContentionUnitArt.cpp`:
  kneel or lie in cover, crew set-up) inherit the same: a man behind a hulk poses as in cover, one in a heat cell as
  in the open. Nothing to build.
- **The wreck's fire follows the sim:** a hulk in stage `burning` draws flames and the dark oil column, dying down
  over the cloud's last `fade_s`; cold, no flames. A knocked-out wreck **never catches fire** (the presentation's
  `KoFireChance` roll goes: the sim says it is cold, and men may shelter at it). Its grey deck smoke stays a thin
  thread: it blocks nothing in the sim. The fire cloud is drawn as a building's fire cloud is.
- **Presentation reads the live grid.** Every presentation read of a cell's feature or cover that must agree with the
  sim (the cover impact point `ContentionImpacts::CoverImpactPoint`, its audio and VFX callers, the cover overlay)
  takes `World::grid()`, not the map's static grid (`UContentionSimSubsystem::GetGrid`), or hulk cells, ruins and
  crushed props are invisible to it. That includes `ContentionVfx::SurfaceAt` (its callers in
  `ContentionVfxComponent.cpp` and `ContentionAudioComponent.cpp` pass `GetGrid()` today). Once they read the live
  grid, rounds stopped by a hulk spark on its face (the `vfx.json` `hulk` row exists).
- **Fire clouds are matched by owner, not only by cell.** The building-fire presenter keys `Fire` clouds by centre
  cell (`ContentionVfxBuildingFire.inl`); it must skip a hulk's cloud (a cloud whose centre is a hulk vehicle's
  cell, from `hulks()`), and the wreck presenter draws it.
- `Feature::BurningHulk` gets a colour in the debug overlay and map mesh switches.
- An immobilised vehicle looks as it does today; its cells are cover without any new marker.

## 10. Data: `combat_rules.json` → `hulks` (inert until S-HULK, schema-checked now)
```json
"hulks": {
  "doc": "...",
  "enabled": true,
  "immobilised": true,
  "footprint_m": {
    "mbt":       {"length_m": 7.6, "width_m": 3.6},
    "ifv":       {"length_m": 6.8, "width_m": 3.2},
    "apc":       {"length_m": 7.4, "width_m": 2.9},
    "truck":     {"length_m": 6.0, "width_m": 2.5},
    "artillery": {"length_m": 7.2, "width_m": 3.4},
    "aa":        {"length_m": 7.4, "width_m": 3.3}
  },
  "stop_armour": "side",
  "burning": {
    "burn_s": 180,
    "heat_cells": 2,
    "row": {"cover": "none", "concealment": 0.3, "opacity": 1.0, "peek": true,
            "mult_foot": 6.0, "mult_wheeled": 0, "mult_tracked": 0},
    "smoke": {"radius_m": 8, "build_s": 20, "fade_s": 30}
  }
}
```
Placed before `destruction` (the tree test finds the destruction block by the file's end). The cold rows are the
existing `features.hulk` and `features.csv` `hulk` (§4.1): not repeated here.

**Schema** (`data/schema/combat_rules.schema.json`, this PR): every key required, no others; `footprint_m` keys
exactly the six ground vehicle classes; `length_m` in (0, 8], `width_m` in (0, 4] (the §3.1 reach guarantee);
`stop_armour` one of `front`, `side`, `rear`, `top`, `none`; `burn_s` 1–3600 whole; `heat_cells` 0–4 whole;
`row` as a feature row plus the three multipliers in 0–15.9; `smoke.radius_m` 2–40 even, `build_s` and `fade_s`
1–600 whole.

**Validator checks** (lead issue L-HULK, cross-field, the schema cannot hold them): `length_m ≥ width_m` per class;
the `footprint_m` keys equal `vehicle_damage.crew`'s keys; `burning.smoke.build_s + burning.smoke.fade_s ≤
burning.burn_s`; `los.peek_cells ≥ 2` and `features.hulk.peek` true while `immobilised` is true (§3.1: a live vehicle
is never hidden by its own hulk; both are needed).

**Loader (S-HULK):** the block is optional (absent = `enabled` false); when present every key is required and unknown
keys are refused, as every block. It joins `DataTables::contentHash()`.

## 11. Measured: the slice (prototype, research §4)
Slice, AI vs AI, 1,800 seeds, prototype against `main` 58e228b (research §4.1–4.2):

| | Base | Hulks on |
| --- | --- | --- |
| ADC wins of decided (95 % ±) | 838 (46.6 % ± 2.3) | 797 (44.3 % ± 2.3) |
| sets 1–600 / 601–1200 / 1201–1800 | 46.2 / 45.8 / 47.7 % | 43.8 / 43.8 / 45.2 % |
| median end | 15.8 min | 15.9 min |
| per match: vehicles dead / immobilised alive / brewed up | — | 5.28 / 0.61 / 0.97 |
| per match: hulk cells / rounds struck on a hulk / stopped by armour / squads evicted | — | 22.3 / 0.76 / 0.11 / 0.05 |

What it means for play: a hulk appears in 1,787 of 1,800 matches; men use it (2.8 % of man-seconds in cover are
within two cells of a cold hulk) without it becoming the fight's centre. ADC loses about 2.3 points on every set
(paired sign test z = 1.78, not significant at 5 %), which leaves it at the bottom edge of the lead's 44–52 % band
(`slice.md` §9.10). This page pulls no balance lever: hulks are a rule for both sides, and the ablations (research
§4.4) name no part to retune. S-HULK re-soaks the built rule on 1,800 seeds; if ADC is under 44 % pooled, a slice
balance issue follows.

## 12. Reference runs
S-HULK moves **every `--data` run** once by the content hash (the `hulks` block, like `building_fire`); movement and
pathbench read no data and hold. Behaviour (and so the state hash beyond the content hash) moves only in runs where
a vehicle dies or is immobilised. The prototype (no content-hash term, and no route re-planning, §6) gave
(research §4):

| Run | Vehicles dead / immobilised (hulks) | Hulk cells | Moves | simcli `dead by player` 0:1, before → after |
| --- | --- | --- | --- | --- |
| movement, armed, demo, map 01, hold_wall, mortar duel, breach, crossing, crossing way round | 0 / 0 | 0 | no | unchanged |
| map 01 battle | 1 / 0 | 7 | yes | 2:36 → 2:37 |
| smoke | 1 / 0 | 7 | yes | 2:36 → 2:37 |
| AI vs AI | 1 / 1 (one burns) | 14 | yes | 24:31 → 24:31 |
| village garrison | 1 / 0 | 5 | yes | 16:20 → 12:19 |
| slice | 6 / 0 (two burn; one with no free cell) | 18 | yes | 49:57 → 54:49 |
| delegate | 1 / 0 | 6 | yes | 16:9 → 15:12 |

So S-HULK's PR records new hashes for **map 01 battle, smoke, AI vs AI, village garrison, slice and delegate** by
behaviour, and for every other `--data` run by the content hash alone. pathbench holds.

A data copy with `"enabled": false` must return every run's pre-S-HULK behaviour (only the content hash differs):
S-HULK's ablation.

## 13. Edge cases
| Case | Rule |
| --- | --- |
| A vehicle dies on a cell another hulk owns, with no free cell round it | A hulk with no cells: it still has a record (hashed), and if burning a fire cloud. Its wreck draws over the other hulk |
| Two vehicles die in the same tick, footprints overlapping | Index order: the lower index takes the shared cells (§3.2) |
| An immobilised vehicle is killed and immobilised in one tick | It dies (`vehicles.md` §8.5: its other marks are ignored): one hulk, its fate's stage |
| An immobilised hulk brews up later | Its cells turn burning; the fire cloud and eviction as for a new burning hulk |
| An immobilised vehicle with passengers | They dismount on hulk cells (foot passable) |
| A vehicle on a gone hedge or wall cell (its own lane) | The cell takes the hulk (§3.2, §8.3): the gap is plugged |
| A vehicle killed with its position on a building, water or a prop cell | That cell is skipped; the rest of the footprint stands |
| A man on a footprint cell when it is placed | Stays (§3.4); on a burning one he is in a heat cell and the eviction moves his squad if halted |
| A man's cover cell becomes a heat cell later (a nearby hulk brews up) | Eviction, if his squad is halted (§5.4) |
| A vehicle whose path runs through a new hulk | It plans again to the same destination in the hulk step (§6); with no way round, `MoveFailed` (the player re-orders; the AI re-issues on its next think). A route planned while the search is pending is checked the same way |
| A vehicle standing in a new footprint | Drives out (built, §3.4) |
| The vehicle's crew bails out | At P, on a hulk cell, falling back away from the killer (built); burning: they are not evicted, they are running |
| Ram, grenades, struck-round points, HE points | A hulk cell takes none: hulks are not destructible (§16). A struck round on a hulk cell gives no destruction points |
| A fire mission aimed at a hulk | Not exempt from the observed check (`indirect-fire.md` §1.1: only buildings and props own cells) |
| A hulk in a building fire's or another hulk's fire cloud | Clouds do not add up (`combat.md` §6.2); nothing else |
| Victory, tickets | Unchanged: a hulk is a dead (or living immobilised) vehicle as today |
| `hulks.enabled` false | No hulk, no state, no `BurningHulk` cell: bit for bit as before except the content hash |
| `hulks.immobilised` false | Only deaths place hulks |
| `burning.heat_cells` 0 | Only the burning hulk's own cells are heat cells (they are feature cells: never candidates anyway) |
| `burn_s` reached while no squad is near | The hulk cools; nothing else |

## 14. Tests the sim must pass (T-HULK; `simcore/tests/test_hulks.cpp`, arrives with S-HULK)
Open grid 128 × 128 of `open` terrain, map 01's data tables, `vehicle_damage` with one outcome forced to 100 on every
facing where a test says so, and targets that must survive at hp 1,000,000 (as T-VDM). Vehicles stationary unless
said. "Kill tick" = the tick of the `Kill` event.
- **T-HULK-1 (footprint, pure function):** `hulkFootprint(P, h, length, width, canTake)` returns exactly §3.3's
  E1–E6, in that order (E5 with `canTake` false at (49, 50)). And at 8 × 4 m, 1,000 random positions and headings
  (fixed seed): every cell is within Chebyshev 2 of cell(P).
- **T-HULK-2 (placed on the death tick):** `adc_mbt` at (101, 101) heading east, `knocked_out` 100, a `cannon_120`
  shooter 100 m north (side). On the kill tick, after the step: cells (49,50), (50,50), (51,50) are `Feature::Hulk`,
  nothing else changed; `passable(·, Tracked)` and `(·, Wheeled)` false there, foot cost = open × 2.0;
  `HulkPlaced`(vehicle, cold, 3); `hulks()` has one entry, stageTick = kill tick. The state hash differs from the
  same run with `enabled` false; a snapshot saved the tick after and reloaded ends on the same hash (the
  `simcli_snapshot_*` pattern).
- **T-HULK-3 (cover and sight):** E1's hulk (cells (49,50), (50,50), (51,50)) placed by a kill as T-HULK-2.
  Rifleman T at cell (50, 51), just north of the hull. Shooter cell (50, 0), south (the hull between them):
  `coverAgainst(T, S)` heavy. Shooter cell (50, 100), north (the hull behind T): `none`.
  `losOpacity((50, 10), (50, 60))` ≥ 1 (the hull cell (50, 50) is 40 and 10 cells from the ends);
  `losOpacity((50, 10), (50, 51))` = 0 (it is 1 cell from T: peek). Isolation: the same calls before the kill give
  `none` and 0.
- **T-HULK-4 (stop armour):** E1's hulk, T (rifleman, hp 1,000,000, his suppression cleared every tick through
  the test access so his posture stays stationary) at (50, 51), a calm shooter at
  (50, 48) (6 m south; the ray from T visits the hull cell (50, 50), in reach). 20,000 shots, fixed seed:
  `rifle_556`: (`Hit` + `CoverHit`) / shots = 0.0829 (± 0.01; `combat.md` §3.6: 0.34595 lerp, range factor
  1 / 1.0016, × 0.6 stationary, × 0.4 heavy), `CoverHit` / (`Hit` + `CoverHit`) = 0.5 (± 0.02). `hmg_127` (pen 3):
  (`Hit` + `CoverHit`) / shots = 0.0526 (± 0.01) and the `CoverHit` share 0.5 (± 0.02). Isolation: with
  `stop_armour` `none`, or an `adc_ltv` hulk (side 1) in the same cells, the HMG's `CoverHit` share is 0.
- **T-HULK-5 (burning):** as T-HULK-2 with `brewed_up` 100. On the kill tick the three cells are `BurningHulk`;
  `coverAgainst((50, 51), (50, 0))` is `none`; the foot cost of each is the open cost × 6.0; `HulkPlaced`(vehicle,
  burning, 3); one new cloud: source `Fire`, centre (50, 50), rc 4, startTick kill + 1, lifeTicks 3,600, buildTicks
  400, fadeTicks 600. On tick kill + 3,599 the cells are still `BurningHulk`; on kill + 3,600 they are `Hulk` and
  `HulkStage`(vehicle, cold) is out; the cloud is gone after step 1b of kill + 3,601 and present after step 1b of
  kill + 3,600.
- **T-HULK-6 (heat rank):** wall cells at (50, 52) and (50, 54), then T-HULK-5's brew-up. The heat cells are x
  47–53, y 48–52. During the burn, against Q at cell (50, 100): `coverRank((50, 51))` = **0** (a heat cell; the wall
  (50, 52) in reach would make it 2) and `coverRank((50, 53))` = 2 (the wall (50, 54); not a heat cell). On tick
  kill + 3,600 (cold): `coverRank((50, 51))` = 2. Isolation: with `heat_cells` 0, `coverRank((50, 51))` = 2 during
  the burn.
- **T-HULK-7 (eviction):** no walls. A halted 3-man rifle squad whose men stand at (49, 52), (50, 52), (51, 52) with
  those cells as their cover cells, and Q at cell (50, 0) by rule 1 (a member's `lastThreat` there and his
  suppression above 0, both set through the test access before the kill tick: rule 1 reads `lastThreat` only while
  suppression is above 0, `seenThreat`). T-HULK-5's brew-up: after the kill tick's step their cover cells are (49,
  53), (50, 53), (51, 53): each is hidden from (50, 0) by a burning hull cell 3 cells away (rank 2), outside the heat
  cells, at distance² 1. Isolation: with `knocked_out` 100 instead (a cold hulk), nobody's cover cell changes.
- **T-HULK-8 (immobilised):** `mobility` 100, target hp 1,000,000, E1's position and heading. On the penetration tick
  E1's three cells become `Hulk` and the vehicle lives (`hulks()` names it, stage cold). Spotting: an infantry
  observer due north at 0.85 × R0, where R0 is the distance at which it spots the vehicle on open ground with
  `enabled` false: it spots it (its own hulk does not conceal it, §4.5). A second vehicle killed (`knocked_out`) with
  its hulk at (49–51, 52) (E1 moved 4 m north): the same observer no longer spots the first (that hulk's concealment
  0.3 counts: 0.85 > 0.7). Then `brewed_up` 100 on the immobilised vehicle: on its kill tick its three cells become
  `BurningHulk`, `HulkStage`(vehicle, burning), one fire cloud. With `immobilised` false: no hulk on the mobility
  tick.
- **T-HULK-9 (squads use it):** E1's hulk; one enemy start zone covering every cell with y ≥ 60; a halted one-man
  rifle squad at the centre of cell (47, 47) takes cover (`Stop`). Q is guessed by rule 3: cell (47, 97), 100 m
  north. His own cell ranks 0 (the ray north stays in column 47), so he moves: to **(49, 47)**, hidden from (47, 97)
  by the hull cell (49, 50), 3 cells from it (rank 2), the nearest rank-2 candidate (distance² 4; (49, 48) is also
  rank 2, by the hull's cover, at distance² 5). His walk visits (48, 47) and (49, 47): no hulk cell. No man's cover
  cell is ever a hulk cell. Isolation: without the hulk he stays (rank 0 everywhere in reach).
- **T-HULK-10 (vehicles):** a `Move` for a tracked vehicle whose straight path crosses E2's hulk (placed before the
  order) routes round it (no path cell is a hulk cell). A living vehicle standing in a footprint cell when it is
  placed drives out on its next `Move`.
- **T-HULK-11 (off):** with the block **absent**, an armed vehicle fight gives the same final state hash as before
  S-HULK (an absent block adds nothing to `contentHash`, as `blast_dust`). With `enabled` false, every T-HULK
  scenario places no hulk, and the same fight gives the same kill events, tick for tick, and the same soldier
  positions and hp as with the block absent (its state hash differs only through the content hash).


## 15. Build order and issues
1. **L-HULK, #1334** (`role:lead`): the validator checks of §10, merged before S-HULK reads the block.
2. **S-HULK, #1335** (`role:sim`): §2–§8 and §12–§14: loader, `Feature::BurningHulk`, the hulk step, footprint, stop
   armour, own-hulk concealment, fire cloud, heat rank and eviction, `settleCell` priority, hash, snapshot, events,
   read API, T-HULK; records the reference hashes and runs the ablation of §12.
3. **U-HULK, #1337** (`role:unreal`, after S-HULK): §9.

## 16. Not yet
Wrecks that can be destroyed, pushed or towed (a tank shoving a hulk, engineers clearing a road); the brew-up as a
blast (cook-off fragments hurting men beside the vehicle); danger from fire aimed at a live immobilised vehicle
spilling onto the men behind it; fires spreading from a hulk to buildings, props or fields; a hulk per hull type
(sight and cover by class); halted (not immobilised) vehicles as moving cover; wrecks placed by a map or a battle file
(`campaign-battles.md`); air wrecks.
