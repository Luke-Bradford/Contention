# Vehicle rules: movement (v1: #13 built, #79 designed) and damage (v1: #136 designed)

*Movement is sections 1–7. Damage by facing and subsystem is section 8 (#136, designed, not built).*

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

---

## 8. Damage by facing and subsystem (#136, designed)

*Replaces the built armour step in `World::fire` (`combat.md` §3.3, "a hit damages the target only if
that penetration reaches its armour", front armour always). Background and sources:
`docs/research/15-vehicle-damage.md`. Numbers: `data/combat_rules.json` → `vehicle_damage` (schema
`data/schema/combat_rules.schema.json`). Armour per facing is the existing `armour_front/side/rear/top`
columns of `units.csv`; penetration is the existing `max(ke_pen, he_pen)` of `weapons.csv`.*

Design aim: **where you hit a tank matters more than how often.** A tank facing the enemy shrugs off
most fire; the same tank caught side-on by an RPG team loses its tracks or burns. A hit tank can be
crippled without dying, and a knocked-out one leaves a crew to deal with. Realistic in shape (real kill
categories, real crew-loss rates), fun first in the numbers (each one bent for fun says so).

### 8.1 Terms
| Term | Meaning |
| --- | --- |
| armoured target | a soldier whose unit's `class` is a key of `vehicle_damage.crew` (`mbt`, `ifv`, `apc`, `truck`, `artillery`, `aa`). Everything in §8 applies only to these. Infantry, engineers and generic soldiers keep the built rule exactly (no new RNG draws) |
| facing | which armour a hit strikes: `front`, `side`, `rear` or `top` |
| margin m | `pen − armour[facing]`, integers (`pen = max(ke_pen, he_pen)` as built) |
| outcome | what a penetration does: `no_effect`, `shaken`, `mobility`, `firepower`, `knocked_out`, `brewed_up` |
| hull heading h | the vehicle's unit heading vector (`headX`, `headY`, built by the mover; kept normalised) |

### 8.2 Facing
For shooter S at position Ps hitting target T at Pt with heading h:
```
d = Ps − Pt;  dist = |d|;  c = dot(h, d)
if weapon id is in vehicle_damage.top_attack_weapons:
                                 facing = top       # checked first; nothing below overrides it
elif dist == 0:                  facing = front
elif c ≥ cosF × dist:            facing = front     # within front_half_arc_deg (40°) of the nose
elif c ≤ −cosR × dist:           facing = rear      # within rear_half_arc_deg (30°) of the tail
else:                            facing = side
```
- `cosF = cos(front_half_arc_deg)`, `cosR = cos(rear_half_arc_deg)`, computed **once at load** with the
  Taylor series of §4.6 (both angles are 10–90°): cosF(40°) = **0.76604**, cosR(30°) = **0.86603**.
- No square roots beyond `dist`, which the shooter already computes (`World::fire` gets `distance`).
  The test uses the positions at the start of the tick, like the rest of the shot.
- Boundaries are inclusive: exactly 40° off the nose is front, exactly 30° off the tail is rear.
- Front and rear arcs: front 80° total, rear 60°, each side 110°. **Fun first:** real tanks protect
  about ±30° frontally; ±40° makes "face the enemy" forgiving, and wide sides reward flanking.
- Only weapons in `top_attack_weapons` ever strike `top` for now (`atgm_light`, the fire-and-forget
  light ATGM; `loiter_munition`). Artillery hitting the roof comes with indirect fire.

### 8.3 Penetration roll
```
m = pen − armour[facing]
P = 0                                   if m < 0
P = min(1, (m + 1) / (pen_band + 1))    if m ≥ 0          # pen_band = 3
```
| m | < 0 | 0 | 1 | 2 | ≥ 3 |
| --- | --- | --- | --- | --- | --- |
| P | 0 | 0.25 | 0.5 | 0.75 | 1 |

- "pen < armour never penetrates" is kept from the built rule, so a tooltip saying *can't penetrate* is
  always true. What changes: at m = 0, 1 or 2 the built rule always penetrated; now it is a 1-in-4,
  2-in-4 or 3-in-4 chance. **Realism:** real penetration varies with impact angle, hit spot and round;
  a soft edge is more honest than a step.
- P values are exact in binary floating point (quarters), so `rng.chance(P)` is the same on every
  platform.

### 8.4 One shot against an armoured target (RNG order is part of determinism)
1. `u1` hit roll (built, `combat.md` §3.3). Miss: stop. Armoured classes have `uses_cover: false`, so
   their cover is `none` and no `u2` is drawn (built).
2. Emit `Hit` (built, unchanged).
3. Facing (§8.2) and P (§8.3).
4. **`u3` = `rng.chance(P)`, drawn on every hit on an armoured target**, even when P is 0 or 1, so the
   RNG stream does not depend on armour or penetration values (the same convention as the built `u2`).
5. **No penetration:** emit `Bounce` (shooter, target, weapon). If the weapon's `damage ≥
   shake_min_damage` (6: rockets, ATGMs, tank guns; not autocannon, MGs or rifles), mark the target
   **shaken** for this tick (§8.5). No hp damage, no `lastHitBy`. Stop.
6. **Penetration:** emit `Penetration` (shooter, target, weapon). `pendingDamage += damage` and
   `lastHitBy = shooter` (both built). **`u4` = `rng.below(100)`**; walk the facing's row of
   `vehicle_damage.outcomes` in the fixed order `no_effect, shaken, mobility, firepower, knocked_out,
   brewed_up`, summing weights; the outcome is the first whose running sum is > `u4`. Mark it on the
   target for this tick (several hits in one tick mark several outcomes).

Outcome weights (percent; each row sums to 100):

| facing | no_effect | shaken | mobility | firepower | knocked_out | brewed_up |
| --- | --- | --- | --- | --- | --- | --- |
| front | 15 | 25 | 10 | 25 | 15 | 10 |
| side | 10 | 15 | 25 | 10 | 25 | 15 |
| rear | 5 | 10 | 35 | 5 | 25 | 20 |
| top | 5 | 15 | 10 | 15 | 30 | 25 |

Why these shapes: a frontal penetration most often hits the turret front (gun, optics: firepower) or
stuns the crew; side and rear hits find running gear and engine (mobility) and fuel and ammunition
(brew-up); top attack strikes the crew compartment and ammunition from above (deadliest). Kill shares:
front 25%, side 40%, rear 45%, top 55%. **Fun first:** the spread is wider than reality so the player
learns "flank it" from what they see.

### 8.5 Applying outcomes (the apply phase, `combat.md` §5 step 6)
Damage still lands as built (`hp −= pendingDamage`, in soldier index order). Then, for each armoured
target j that was alive at the start of the apply phase, in index order:
1. **Dies** if `hp ≤ 0`, or it is marked `knocked_out` or `brewed_up`. Fate = `brewed_up` if marked
   `brewed_up`, else `knocked_out` (so hp running out is a knock-out). Set hp = 0, clear its target,
   emit `Kill` once (as built; killer = `lastHitBy`, always a penetrating shooter) and `VehicleDamaged`
   (j, fate), and queue a bail-out (§8.6)
   with the killer's position **now** (before `lastHitBy` is reset). Its other marks are ignored.
2. Otherwise, each mark it carries, in this order:
   - `mobility`: if not already **immobilised**: immobilised = true, speed = 0 at once (no braking: a
     thrown track stops a tank in a few metres), emit `VehicleDamaged` (j, mobility). An immobilised
     vehicle never moves or turns again: the mover skips it, its heading stays fixed (it can be flanked),
     and any later `Move`, `FallBack` or `Face` order for its squad is dropped with `OrderDropped`
     (`orders.md`). A repeat `mobility` does nothing more.
   - `firepower`: if not already **disarmed**: disarmed = true, target cleared, emit `VehicleDamaged`
     (j, firepower). A disarmed vehicle never fires again (the combat loop skips it as if it had no
     weapon). It can still move, spot and be shot. Today a vehicle has one weapon (its main gun); when
     vehicles carry several (later), firepower takes out the main weapon only.
   - `shaken` (from an outcome or from a heavy bounce, §8.4 step 5): `shakenUntil = tick +
     round(shaken.duration_s × 20)` (10 s = 200 ticks), refreshed, not stacked; emit `VehicleDamaged`
     (j, shaken). While `tick < shakenUntil`, when j fires: its hit chance × `shaken.acc_mult` (0.5) and the cooldown
     after each shot is `max(1, round(1200 / rof_per_min × shaken.cooldown_mult)) − 1` (× 2, the same
     shape as the suppression `cooldown_mult`, `combat.md` §4.3).
   - `no_effect`: nothing (the hp damage already landed).
3. Clear all marks.

**Realism vs fun:** hp stays as a coarse structure pool (research 15 §5): light weapons wear down light
vehicles, and with today's placeholder hp a 120/125 mm penetration (damage 9) destroys any vehicle with
hp ≤ 9. Shaken is a crew effect, so it also applies to unarmed vehicles (where it changes nothing yet).

### 8.6 Crew bail-out
After the apply loop, for each queued bail-out in vehicle index order:
1. `n = crew[class]` (mbt 4, ifv 3, apc 2, truck 2, artillery 4, aa 3) and `p = bail_survive[fate]`
   (knocked_out **0.75**, brewed_up **0.25**). Draw `rng.chance(p)` n times; `k` = the number of
   successes. (n draws always, so the stream depends only on the class.)
2. If k ≥ 1: spawn a new squad (owner = the vehicle's owner, unit type =
   `crew_units[faction of the vehicle's unit]`, e.g. `adc_vehicle_crew`) with **k members** (not the
   row's `size`), every member at the vehicle's position, each with the row's hp and weapon as a normal
   spawn. New soldiers and the squad are appended (indices after all existing ones). Then the squad
   receives a `FallBack` exactly as `orders.md` §6 defines it, with the threat point = the killer
   position queued in §8.5 (if there was no killer, §6's own threat rules apply). The new squad moves in
   step 8 of the same tick. (If `FallBack` is not built yet when this is, use a normal `Move` to the
   same destination; switch to `FallBack` when it lands.)
3. Emit `CrewBailed` (vehicle, new squad or none, k), also when k = 0, so the presentation can say
   "crew lost".

The crew are ordinary infantry from then on (they spot, fight with personal weapons, gain suppression
and count for anything infantry counts for). Re-crewing a vehicle is not modelled.

**Crew rows** (added by sim issue B, §8.12, together with a new unit role `crew`). Appended at the end
of `data/units.csv`, exactly (plus the `mobility` value `foot` if #97 has landed by then):
```csv
adc_vehicle_crew,adc,Vehicle Crew,infantry,crew,4,1,6,5,0,0,0,0,rifle_556,0,dismounted vehicle crew with personal weapons
edp_vehicle_crew,edp,Vehicle Crew,infantry,crew,4,1,6,5,0,0,0,0,rifle_545,0,dismounted vehicle crew with personal weapons
psa_vehicle_crew,psa,Vehicle Crew,infantry,crew,4,1,6,5,0,0,0,0,rifle_bullpup,0,dismounted vehicle crew with personal weapons
scu_vehicle_crew,scu,Vehicle Crew,infantry,crew,4,1,6,5,0,0,0,0,rifle_556,0,dismounted vehicle crew with personal weapons
dsa_vehicle_crew,dsa,Vehicle Crew,infantry,crew,4,1,6,5,0,0,0,0,rifle_556,0,dismounted vehicle crew with personal weapons
iof_vehicle_crew,iof,Vehicle Crew,infantry,crew,4,1,6,5,0,0,0,0,rifle_556,0,dismounted vehicle crew with personal weapons
```
Size 4 = the largest crew (the spawn overrides it with k), hp 1, the faction's rifle as a personal
weapon, cost 0. Why a new role and not `rifle`: the armed reference battle (`submitReferenceScenario`)
spawns every `rifle`-role unit in turn, so crew rows with role `rifle` would join it and change its hash
and mix. `crew` must be added to `kUnitRoles` (`simcore/src/data.cpp`) and the `role` enum of
`data/schema/units.schema.json` in the same PR. Crew are not meant to be bought; when a purchase screen
exists it skips role `crew`.

**Realism:** 0.75 per man is about 1 man lost per knocked-out 4-man crew, in line with US WWII loss
data (0.78 casualties per non-burning tank). **Fun first:** 0.25 for a brew-up is harsher than the data
(1.28 per burning tank, 5-man crews), so a brew-up reads clearly worse.

### 8.7 New state, events, hash
- Per soldier, only for armoured targets: `immobilised` (bool), `disarmed` (bool), `shakenUntil` (tick).
  All in `World::stateHash()`, hashed inside the existing `if (drives_[i])` block of `World::stateHash()` (where heading and speed
  are hashed) so infantry-only
  runs keep their hash. Per-tick marks are cleared every tick and need not be hashed.
- Events (output only, never read by the sim, not hashed): `Bounce`, `Penetration` (shooter, target,
  weapon); `VehicleDamaged` (vehicle, outcome); `CrewBailed` (vehicle, squad or none, count). `Hit` and
  `Kill` stay as built.
- **Hashes:** the design PR changes none: the loader reads only named keys of `combat_rules.json`, so
  the new `vehicle_damage` block is ignored until sim A reads it (checked on the home server: demo
  `1774d081b18083fc` and armed `--map 2000` `7757853fa0eed708`, same as `main`). Sim A changes the demo
  hash (tanks fight there: `u3`/`u4` draws, outcomes). Sim B changes every `--data` hash (six new
  `units.csv` rows are new data content) and the demo again (bail-out draws, new squads). Each PR records
  its new reference hashes.

### 8.8 Worked examples
1. **Facing.** Tank at (0, 0) heading east (h = (1, 0)). Shooter at:
   (100, 50) → 26.6° off the nose → **front**; (100, 83) → 39.7° → **front**; (100, 84) → 40.03° →
   **side** (c = 100, cosF × dist = 0.76604 × 130.60 = 100.04); (0, 100) → **side**; (−100, 57) → 29.7°
   off the tail → **rear**; (−100, 58) → 30.1° → **side**; (−100, 0) → **rear**; (0, 0) → **front**.
   An `atgm_light` from anywhere → **top**.
2. **Penetration chances** (front / side / rear / top):

   | weapon (pen) | Ardent `adc_mbt` (24/8/4/2) | Bronya `edp_heavy_mbt` (26/10/4/3) | Bulwark `adc_apc` (6/4/3/1) | Vigil `adc_ltv` (2/1/1/0) |
   | --- | --- | --- | --- | --- |
   | 125 mm `cannon_125` (24) | 0.25 / 1 / 1 / 1 | 0 / 1 / 1 / 1 | 1 / 1 / 1 / 1 | 1 / 1 / 1 / 1 |
   | 120 mm `cannon_120` (26) | 0.75 / 1 / 1 / 1 | 0.25 / 1 / 1 / 1 | 1 / 1 / 1 / 1 | 1 / 1 / 1 / 1 |
   | RPG `at_rocket` (18) | 0 / 1 / 1 / 1 | 0 / 1 / 1 / 1 | 1 / 1 / 1 / 1 | 1 / 1 / 1 / 1 |
   | 30 mm `autocannon_30` (5) | 0 / 0 / 0.5 / 1 | 0 / 0 / 0.5 / 0.75 | 0 / 0.5 / 0.75 / 1 | 1 / 1 / 1 / 1 |
   | HMG `hmg_127` (3) | 0 / 0 / 0 / 0.5 | 0 / 0 / 0 / 0.25 | 0 / 0 / 0.25 / 0.75 | 0.5 / 0.75 / 0.75 / 1 |
   | rifle `rifle_556` (0) | 0 | 0 | 0 | 0 / 0 / 0 / 0.25 |

   (Top only matters for top-attack weapons; the column shows what the armour would give.) An RPG team
   cannot hurt a tank from the front but always penetrates its side; a 30 mm IFV can kill an APC from the
   side and a tank only from behind; an HMG cannot hurt a tank at all.
3. **Tank duel, 1,500 m, both hull-on.** Kordan (`edp_mbt`, 125 mm: acc 0.75→0.50 over 3,000 m, 7/min =
   a shot every 171 ticks) at Ardent's front: hit 0.625 × pen 0.25 = **0.156** a shot. Ardent (120 mm:
   0.80→0.55, 8/min = every 150 ticks) at Kordan's front (20, m = 6): hit 0.675 × pen 1 = **0.675**, and
   damage 9 ≥ Kordan's hp 9, so every penetration kills. The Kordan must flank: at Ardent's side it
   penetrates on every hit (0.625 a shot), leaves hp 1 and kills outright 40% of the time (side
   knocked_out 25 + brewed_up 15).
4. **Outcome roll.** Front penetration, `u4` = 47: running sums 15 (no_effect), 40 (shaken), 50
   (mobility) → 47 < 50 → **mobility**. `u4` = 50 → firepower; 89 → knocked_out; 90 → brewed_up.
5. **RPG at a tank's front.** `at_rocket` (18) vs 24: m = −6 → P = 0, `Bounce`; damage 7 ≥ 6 → the
   crew is **shaken** for 10 s: half accuracy, and the Ardent's next shot comes 300 ticks after the
   last instead of 150. Same RPG at the side (8): `Penetration`, hp 10 − 7 = 3, plus a side outcome.
6. **30 mm on an APC's side.** pen 5 vs 4: m = 1, P = 0.5. Damage 3 vs hp 6: the second penetration kills
   (unless an outcome already did); about 4 hits on average.
7. **Bail-out.** Ardent knocked out: 4 draws at 0.75 → expected 3 survivors, all 4 lost only 0.4% of
   the time (0.25⁴). Brewed up: 4 draws at 0.25 → expected 1, none 32% of the time (0.75⁴).

### 8.9 Tests the sim must pass (T-VDM)
Statistical tests: fixed seed, tolerance as given. "Outcomes off" means test data with every
`outcomes` row set to `no_effect: 100`. Targets that must survive get hp 1,000,000 in test data.
- **T-VDM-1 (facing, pure function):** `facingOf(h, Pt, Ps, topAttack)` returns exactly the results of
  §8.8 example 1 (all nine cases, including both boundary pairs, the zero-distance case and top attack).
- **T-VDM-2 (pen chance, pure function):** with `pen_band` 3: m = −1 → 0, 0 → 0.25, 1 → 0.5, 2 → 0.75,
  3 → 1, 10 → 1; with `pen_band` 1: m = 0 → 0.5, 1 → 1.
- **T-VDM-3 (outcome pick, pure function):** front row: `u4` 0 and 14 → no_effect; 15, 39 → shaken;
  40, 49 → mobility; 50, 74 → firepower; 75, 89 → knocked_out; 90, 99 → brewed_up. Rear row: 4 →
  no_effect, 5 → shaken, 15 → mobility.
- **T-VDM-4 (facing decides, isolation):** open plain, no grid. Outcomes off. Target `adc_mbt` at (0, 0),
  stationary, heading east. Shooter: one-member unit armed only with `at_rocket` (test data), 100 m away,
  so hit p = 0.55 + (0.20 − 0.55) × 100/300 = 0.433. Shooter east (100, 0): over 400 shots, **0**
  `Penetration` and `Bounce` = `Hit`. West (−100, 0) and north (0, 100): `Penetration` = `Hit` (every hit
  penetrates). Isolation: if facing were ignored (always front), the west and north cases would give 0.
- **T-VDM-5 (penetration rate):** outcomes off. `cannon_125` shooter 10 m east of an `adc_mbt` heading
  east (front, m = 0). Over 4,000 hits: `Penetration` / `Hit` = 0.25 (± 0.02, 3σ), and every `Hit` is
  followed by exactly one `Bounce` or `Penetration`. Same with the target heading north (side, m = 16):
  ratio 1.
- **T-VDM-6 (outcome draw):** the outcome pick uses `rng.below(100)` (not `chance`, not a float sum):
  100,000 picks from one seeded `Rng` with the side row give shares within ± 0.01 of 0.10, 0.15, 0.25,
  0.10, 0.25, 0.15. (Catches `≥` for `>` in the walk: that would shift every boundary by one.)
- **T-VDM-7 (outcome effects):** test data sets one outcome to 100 on every facing; `cannon_120`
  shooter 100 m east of target T, side-on (T heading north; m = 26 − 8, P = 1). Where a case needs
  quiet after the first hit, the test removes the shooter's weapon on the tick after its first
  `Penetration`:
  - `mobility`, T (hp 1,000,000) moving north at full speed: on the tick of the first `Penetration`, T's
    speed is 0; its position and heading never change in the next 400 ticks; a `Move` order to T's squad
    gives `OrderDropped`. A second `mobility` gives no second `VehicleDamaged`.
  - `firepower`, T armed and in range of the shooter: no `Shot` from T after the penetration tick
    (400 ticks).
  - `shaken`, T armed with `hmg_127` (a shot every 8 ticks) firing at a target with hp 1,000,000: after
    the penetration tick its shots are 16 ticks apart until `shakenUntil` (200 ticks later), then 8 again
    (shooter's weapon removed, so shaken is not refreshed).
  - `knocked_out` with `bail_survive.knocked_out` 1.0: `Kill`, `VehicleDamaged`(knocked_out),
    `CrewBailed` count 4 (mbt); a new squad of 4 `adc_vehicle_crew` soldiers, owner = T's owner, all at
    T's position on the spawn tick, falling back to T's position + 50 m directly away from the shooter
    (west). With 0.0: `CrewBailed` count 0, no new squad.
  - `brewed_up` with `bail_survive.brewed_up` 1.0: as above (the data, not the outcome, decides the
    count); fate in `VehicleDamaged` is brewed_up.
- **T-VDM-8 (hp death is a knock-out):** outcomes off, `bail_survive.knocked_out` 1.0. `cannon_120`
  (damage 9) at an `adc_ifv` (hp 8): the first `Penetration` gives `Kill`, `VehicleDamaged`(knocked_out)
  and a crew squad of 3.
- **T-VDM-9 (heavy bounce shakes):** `at_rocket` at an `adc_mbt`'s front: `Bounce` and
  `VehicleDamaged`(shaken). `hmg_127` at the same front: `Bounce`, no `VehicleDamaged`.
- **T-VDM-10 (top attack):** test data: `adc_mbt` with front 99, top 0. `atgm_light` from the front:
  every hit penetrates (top used). Remove `atgm_light` from `top_attack_weapons`: none do (isolation).
- **T-VDM-11 (infantry untouched):** an infantry-only armed fight (rifles and MGs, no vehicle units)
  gives the same final hash as before this change, with the new data loaded.

### 8.10 Edge cases
- A target with a heading of (0, 0) cannot happen (the mover keeps it normalised); a generic soldier is
  never armoured.
- A firepower-killed or immobilised vehicle is still alive: it counts for victory, spotting and as a
  target. Shooters keep shooting it (no "is it worth it" rule yet).
- A vehicle that dies with marks for mobility or firepower in the same tick just dies.
- Crew of a vehicle killed by a shooter that died the same tick: the killer's position is still known
  (positions do not change in the apply phase).
- Air units are never armoured targets (they are not targeted at all yet).
- Bounces do not set `lastHitBy`, so the killer is always a shooter that penetrated.

### 8.11 Not yet
KE penetration falling off with range; ERA, APS and slat; hit location by turret/hull; damage that
scales with margin; ammunition remaining; fires that spread; hulks as map features (`combat.md` "hulk");
re-crewing; repair by engineers; partial M-/F-kills (slowed, slower reload); shooters refusing targets
they cannot penetrate; per-unit crew size (3-man autoloader tanks); carried infantry dismounting from a
hit IFV/APC.

### 8.12 Build order
1. **`role:lead`:** validator checks 1–3, 4a, 5, 6 for `vehicle_damage` (below). Merges before any
   sim code reads it.
2. **`role:sim` A:** load `vehicle_damage`; facing, penetration roll, outcomes and their effects
   (§8.2–8.5, §8.7); `Bounce`, `Penetration`, `VehicleDamaged` events; T-VDM-1 … 7 (minus the
   bail-out parts), 9, 10, 11. A knock-out simply kills the vehicle.
3. **`role:sim` B, after A:** crew bail-out (§8.6), `CrewBailed`; the bail-out parts of T-VDM-7 and
   T-VDM-8. The same PR adds role `crew` (loader + units schema) and the six crew rows, because the
   loader rejects an unknown role (data and loader land together, as #97 does). Sim A must not resolve
   `crew_units` (its ids do not exist until B).
4. **`role:lead`, right after B:** validator check 4b below (it would fail on `main` before B).
5. **`role:unreal`, after A (and B for crews):** show `Bounce` (spark, ricochet) vs `Penetration`
   (impact flash); immobilised / gun out / shaken markers on the vehicle and in the HUD; a burning hulk
   for brewed_up; the crew squad appearing and running.

Validator checks (for the lead; JSON Schema already covers ranges, keys and types):
1. Each `outcomes` row sums to exactly 100.
2. Every `top_attack_weapons` id exists in `weapons.csv` with a direct-fire kind (`small_arms`, `mg`,
   `cannon`, `atgm`).
3. The keys of `crew` are exactly the ground vehicle classes: classes in `unit_classes` with
   `air: false` and `uses_cover: false`.
4. (a) The keys of `crew_units` are exactly the faction ids of `factions.json`. (b) **After sim B:** each
   value is a `units.csv` id with that faction, class `infantry`, role `crew`, `size ≥ max(crew)`, and a
   direct-fire first weapon; and every role-`crew` row is named by `crew_units`.
5. `front_half_arc_deg + rear_half_arc_deg < 180` (the side arc is not empty).
6. `bail_survive.brewed_up ≤ bail_survive.knocked_out` (a brew-up is never safer).
