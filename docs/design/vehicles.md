# Vehicle movement rules (v1: #13 built, #79 designed)

*The kinematic mover is built (#13, `simcore/src/vehicle.cpp`), but its chassis numbers are placeholders
in `WorldConfig` and the wheeled/tracked choice comes from an interim map by unit class
(`vehicleMobility()`). This page moves both into data (#79). Background and sources:
`docs/research/10-vehicle-chassis.md`; the model comes from `docs/research/05-vehicles-air-logistics.md`
§2.2. Where a rule says "(built)" or "(#79)", that is its state.*

Design aim: **vehicles read as heavy machines.** A tank stops and swings its hull round before it
drives off (and shows its side while it does); an 8x8 is quick on the straight but slows for corners and
needs room to turn. Realistic in shape, fun first in the numbers (each number bent for fun says so).

## 1. Terms
| Term | Meaning |
| --- | --- |
| tick | 1/20 s (`kTicksPerSecond = 20`) |
| mobility | how a unit moves: `foot`, `wheeled`, `tracked` (ground, use the grid), or `air` (not a ground mover; own mover later) |
| chassis | the movement numbers shared by every unit of one ground mobility type: one row of `data/mobility.csv` |
| heading | unit vector the hull points along; the vehicle only moves along it (no reversing yet) |
| angle off the nose | angle between the heading and the direction to the current goal point |
| curvature k | 1 / turn radius (1/m); 0 = straight on |

## 2. Data
### 2.1 `data/mobility.csv`: one row per ground mobility type (build: #97)
Existing column `max_grade_pct` stays. New columns, in this order after it:

| Column | Unit | Meaning | foot | wheeled | tracked |
| --- | --- | --- | --- | --- | --- |
| `accel_ms2` | m/s² | speed gained per second while below target speed | 0 | **1.5** | **1.2** |
| `decel_ms2` | m/s² | speed lost per second while braking | 0 | **5.0** | **4.0** |
| `turn_rate_degs` | °/s | tracked: hull yaw rate at any speed, including standing still | 0 | 0 | **20** |
| `min_turn_radius_m` | m | wheeled: tightest turn; yaw rate = speed / radius | 0 | **9** | 0 |
| `pivot_angle_deg` | ° | tracked: stop and pivot when the goal is more than this off the nose | 0 | 0 | **45** |

The file after the change, exactly:
```csv
id,max_grade_pct,accel_ms2,decel_ms2,turn_rate_degs,min_turn_radius_m,pivot_angle_deg
foot,100,0,0,0,0,0
wheeled,40,1.5,5.0,0,9,0
tracked,60,1.2,4.0,20,0,45
```
- The `foot` row is all zeros: infantry do not use the vehicle mover. Zeros (not blanks) because every
  column is a number in every row; the schema forces them to 0 so nobody tunes a value that does nothing.
- A column that does not apply to a chassis is 0 (wheeled has no turn rate, tracked no radius). The
  schema enforces this too, so the mover can keep using `minTurnRadius > 0` to mean "wheeled".
- Changes from the #13 placeholders: wheeled accel 1.8 → **1.5**; tracked turn rate 30 → **20°/s**
  (fun first: still at the quick end of real pivots; see research 10). Everything else is kept.
- Max speed is not here: it stays per unit, `speed_offroad_kmh` in `units.csv` (built). Road speed comes
  with terrain-aware movement (later).

### 2.2 `data/units.csv`: new column `mobility` (build: #97)
Placed after `speed_offroad_kmh`. Values `foot`, `wheeled`, `tracked`, `air`. Every row has one.
Rules (the schema enforces them per row):

| `class` | allowed `mobility` |
| --- | --- |
| `infantry`, `engineer` | `foot` |
| `helicopter`, `drone` | `air` |
| `mbt`, `ifv`, `apc`, `truck`, `artillery`, `aa` | `wheeled` or `tracked` |

`air` exists so every unit says how it moves; the ground mover ignores `air` units exactly as it ignores
helicopters and drones today. When an engineer vehicle arrives it gets its own class (or the class rule
above is widened); it is not modelled yet.

## 3. Which ground vehicles are tracked (#79)
Chosen per unit from its `reference_class` (research 10). **Tracked (17):**

| Faction | Units |
| --- | --- |
| adc | `adc_ifv`, `adc_mbt`, `adc_artillery` |
| edp | `edp_ifv`, `edp_mbt`, `edp_heavy_mbt`, `edp_artillery`, `edp_air_defence` |
| psa | `psa_mbt` |
| scu | `scu_mbt` |
| dsa | `dsa_ifv`, `dsa_mbt` |
| iof | `iof_company_hq`, `iof_ifv`, `iof_mbt`, `iof_artillery`, `iof_air_defence` |

**Every other vehicle row is `wheeled`** (all `truck` and remaining `apc`, `artillery` and `aa` rows,
plus `psa_ifv`, `psa_assault_gun`, `scu_ifv`, `scu_tank_destroyer`). Infantry and engineer rows are
`foot`; drone rows are `air`.

Versus the #13 interim map (mbt/ifv tracked; apc/truck/artillery/aa wheeled), 10 units change:
`adc_artillery`, `edp_artillery`, `iof_artillery`, `edp_air_defence`, `iof_air_defence`,
`iof_company_hq` become tracked; `psa_ifv`, `psa_assault_gun`, `scu_ifv`, `scu_tank_destroyer` become
wheeled. **This changes the demo and armed reference hashes** if any of these are in them.

## 4. Movement rules
### 4.1 Speed (built)
Each tick the mover picks a **target speed**, then moves the current speed toward it by at most
`accel_ms2 × dt` (speeding up) or `decel_ms2 × dt` (slowing down), dt = 0.05 s. Target speed is the
lowest of:
1. max speed = `speed_offroad_kmh / 3.6` (m/s);
2. when stopping at the last waypoint: `sqrt(2 × decel × max(d − 0.5 × arriveRadius, 0))`, the speed
   from which the vehicle can still brake to a stop about half an arrive radius short of the goal;
3. the turn limits in 4.2–4.4.

### 4.2 Tracked turn plan (built; numbers from data in #97)
- Goal more than `pivot_angle_deg` off the nose → target speed 0, and the hull yaws toward the goal at
  `turn_rate_degs` (it may still be rolling to a stop while it turns). This is the **pivot**.
- Otherwise drive the arc through the goal (curvature k = 2·sin(angle off nose)/distance), at a speed
  no higher than `turn_rate / k` so the arc fits the turn rate (a tank never orbits its goal).
- Yaw per tick is at most `turn_rate × dt`.

### 4.3 Wheeled turn plan (built; numbers from data in #97)
- Never turns without moving; yaw per tick = distance rolled × curvature, curvature ≤ 1 / `min_turn_radius_m`.
- Goal ahead and reachable: follow the arc through it. Goal ahead but inside the turning circle: drive
  past it. Goal behind: drive on until it is comfortably outside the circle, then loop back at the
  tightest turn (a U-turn). No reversing yet.

### 4.4 Cornering speed limit (designed; build in #98)
New column `max_lateral_accel_ms2` in `mobility.csv`: **3.0** for wheeled and tracked, 0 for foot.
Whenever a vehicle is turning with curvature k > 0 this tick, its target speed is also capped at
`sqrt(max_lateral_accel / k)` (from lateral acceleration a = v² · k).
- Wheeled: k is the curvature the turn plan chose (4.3). The mover must choose k **before** it updates
  the speed (today it does it after), so the cap applies on the same tick.
- Tracked: k is the arc curvature from 4.2. During a pivot the target speed is already 0, so the cap does
  not matter there.
- Straight on (k = 0): no cap.

### 4.5 Worked examples (tick-by-tick results may differ by one tick from rounding)
1. **Tank pulls away:** tracked, max 48 km/h = 13.33 m/s, accel 1.2. Reaches full speed in
   13.33 / 1.2 = 11.1 s (222 ticks), having covered 13.33² / (2 × 1.2) = 74 m.
2. **Tank stops:** from 13.33 m/s at decel 4.0: 3.33 s, 13.33² / 8 = 22.2 m.
3. **Tank pivots:** standing, goal 90° to the right. 90° > 45° → pivot at 20°/s. After 45° (2.25 s, 45
   ticks) the goal is no longer more than 45° off the nose, so it starts to drive the arc while still
   turning. A full about-turn (180°) takes 9 s.
4. **8x8 U-turn:** wheeled, radius 9 m, lateral cap 3.0 → loop speed ≤ sqrt(3.0 × 9) = 5.2 m/s
   (18.7 km/h). Without the cap (as built today) it would loop at full speed: 16.7 m/s on 9 m = 31 m/s²
   sideways, over 3 g.
5. **Tank on a bend** (turn rate 20°/s = 0.349 rad/s, lateral 3.0):
   - radius 20 m (k = 0.05): turn-rate cap 0.349 / 0.05 = 6.98 m/s; lateral cap sqrt(3 / 0.05) = 7.75 m/s
     → **6.98 m/s** (turn rate binds);
   - radius 40 m (k = 0.025): turn-rate cap 13.96; lateral cap 10.95 → **10.95 m/s** (lateral binds);
   - radius 60 m: lateral cap 13.4 m/s, above a 48 km/h tank's 13.33: no slow-down.

### 4.6 Conversions and determinism (ADR-0003)
- `turn_rate_degs` → rad/s: multiply by π/180 with π as a `Scalar` constant (20°/s = 0.349066 rad/s).
- `pivot_angle_deg` → the mover's `pivotCos` = cos(angle), computed **once at load** without `std::cos`
  (not guaranteed identical across platforms). Schema limits the angle to 10–90°, i.e. 0–π/2 rad, where
  the Taylor series 1 − x²/2! + x⁴/4! − … + x¹²/12! is accurate to better than 1e-6. Check: 45° → 0.70711.
- All other columns are used as read.

## 5. Per-unit overrides: not yet
Every unit of a mobility type shares one chassis row; units already differ by max speed
(`speed_offroad_kmh`). Real spreads (e.g. 7–11 m wheeled radius) are 1–2 grid cells and do not change
how a unit plays. Add an override only when a playtest shows a unit that needs it (likely first
candidate: a sluggish heavy MBT such as `edp_heavy_mbt`). Then: an optional `units.csv` column per
overridden stat, named like the `mobility.csv` column (`turn_rate_degs`, …); empty = use the chassis
row. That is a new design issue, not part of #79.

## 6. Edge cases
- Unit with `mobility` = `foot` or `air`: never uses the vehicle mover (same as infantry and drones today).
- A mobility row the mover cannot use (accel or decel 0, or neither a turn rate nor a radius): the schema
  rejects it, and the loader must reject it too (the mover already parks an invalid chassis, built).
- The unit's `mobility` also chooses the pathfinding cost layer (`PathRequest::mobility`) for its paths,
  so a tracked artillery piece now climbs 60% grades and crosses tracked-only terrain.
- No reversing, no road speed, no terrain speed multipliers on the mover yet (all later issues).

## 7. Build order (sim issues)
1. **#97 (`role:sim`):** read the new columns (§2.1, §2.2) and the `mobility` column, use
   them instead of `WorldConfig::tracked/wheeled` and `vehicleMobility()`, delete the placeholders. The
   same PR adds the columns to the two CSV files (the loader rejects unknown and missing columns, so data
   and loader land together) and lists the new columns in the schemas' `required`.
2. **#98 (`role:sim`), after #97:** the cornering limit (§4.4) with its `max_lateral_accel_ms2`
   column.
