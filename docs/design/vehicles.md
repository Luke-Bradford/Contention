# Vehicle rules: movement (v1: #13 built; #79 designed, built in #97 and #98), damage (v1: #136 designed, built in #149 and #150), paths (#155 designed; built in #161 and #162, as-built notes #563)

*Movement is sections 1–7. Damage by facing and subsystem is section 8 (#136; built in #149, PR #366, and #150, PR #500; as-built check #762).
Following A* paths (clearance, corners, three-point turns) is section 9 (#155; built in #161, PR #552, and #547 + #162, PR #560).
Anti-tank missiles are section 10 (#367); indirect fire against heavy armour is section 11 (#530).*

*The kinematic mover is built (#13, `simcore/src/vehicle.cpp`). Its chassis numbers and the
wheeled/tracked choice were placeholders (`WorldConfig::tracked/wheeled` and an interim map by unit class,
`vehicleMobility()`); this page moved both into data (#79), built in #97 (PR #532): the loader reads
`mobility.csv` into `DataTables::chassis` and each unit's `units.csv` `mobility`, and the placeholders
are deleted. The cornering limit (§4.4) is built in #98 (PR #540). Background and sources:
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
| heading | unit vector the hull points along; the vehicle only moves along it; it reverses only in the manoeuvres of §9 |
| angle off the nose | angle between the heading and the direction to the current goal point |
| curvature k | 1 / turn radius (1/m); 0 = straight on |

## 2. Data
### 2.1 `data/mobility.csv`: one row per ground mobility type (built, #97)
Existing column `max_grade_pct` stays. New columns, in this order after it (the #98 and §9 columns follow them):

| Column | Unit | Meaning | foot | wheeled | tracked |
| --- | --- | --- | --- | --- | --- |
| `accel_ms2` | m/s² | speed gained per second while below target speed | 0 | **1.5** | **1.2** |
| `decel_ms2` | m/s² | speed lost per second while braking | 0 | **5.0** | **4.0** |
| `turn_rate_degs` | °/s | tracked: hull yaw rate at any speed, including standing still | 0 | 0 | **20** |
| `min_turn_radius_m` | m | wheeled: tightest turn; yaw rate = speed / radius | 0 | **9** | 0 |
| `pivot_angle_deg` | ° | tracked: stop and pivot when the goal is more than this off the nose | 0 | 0 | **45** |

The file on `main`, exactly: the #97 columns above, then `max_lateral_accel_ms2` (§4.4, #98), then
`tight_cost_mult` and `manoeuvre_speed_ms` (§9.2, #161 and #162):
```csv
id,max_grade_pct,accel_ms2,decel_ms2,turn_rate_degs,min_turn_radius_m,pivot_angle_deg,max_lateral_accel_ms2,tight_cost_mult,manoeuvre_speed_ms
foot,100,0,0,0,0,0,0,1,0
wheeled,40,1.5,5.0,0,9,0,3.0,8,2.0
tracked,60,1.2,4.0,20,0,45,3.0,8,2.0
```
- The `foot` row is all zeros: infantry do not use the vehicle mover. Zeros (not blanks) because every
  column is a number in every row; the schema forces them to 0 so nobody tunes a value that does nothing.
- A column that does not apply to a chassis is 0 (wheeled has no turn rate, tracked no radius). The
  schema enforces this too, so the mover can keep using `minTurnRadius > 0` to mean "wheeled".
- Changes from the #13 placeholders: wheeled accel 1.8 → **1.5**; tracked turn rate 30 → **20°/s**
  (fun first: still at the quick end of real pivots; see research 10). Everything else is kept.
- Max speed is not here: it stays per unit, `speed_offroad_kmh` in `units.csv` (built). Road speed comes
  with terrain-aware movement (later).

### 2.2 `data/units.csv`: new column `mobility` (built, #97)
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

## 3. Which ground vehicles are tracked (#79; built, #97)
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
wheeled. **As built (#97, PR #532):** every `--data` reference hash moved, because the data's content
hash changed; for the demo and armed runs that was all. Behaviour changed in the map 01 battle, smoke,
AI vs AI, slice and delegate runs, from the new chassis numbers (tracked turn rate 30 → 20°/s, wheeled
accel 1.8 → 1.5 m/s²). The slice's ADC win share went from 47.4 % to 45.6 % on 1,200 seeds (sim lane,
#529).

## 4. Movement rules
### 4.1 Speed (built)
Each tick the mover picks a **target speed**, then moves the current speed toward it by at most
`accel_ms2 × dt` (speeding up) or `decel_ms2 × dt` (slowing down), dt = 0.05 s. Target speed is the
lowest of:
1. max speed = `speed_offroad_kmh / 3.6` (m/s);
2. when stopping at the last waypoint: `sqrt(2 × decel × max(d − 0.5 × arriveRadius, 0))`, the speed
   from which the vehicle can still brake to a stop about half an arrive radius short of the goal;
3. the turn limits in 4.2–4.4.

### 4.2 Tracked turn plan (built; numbers from data, #97)
- Goal more than `pivot_angle_deg` off the nose → target speed 0, and the hull yaws toward the goal at
  `turn_rate_degs` (it may still be rolling to a stop while it turns). This is the **pivot**.
- Otherwise drive the arc through the goal (curvature k = 2·sin(angle off nose)/distance), at a speed
  no higher than `turn_rate / k` so the arc fits the turn rate (a tank never orbits its goal).
- Yaw per tick is at most `turn_rate × dt`.

### 4.3 Wheeled turn plan (built; numbers from data, #97)
- Never turns without moving; yaw per tick = distance rolled × curvature, curvature ≤ 1 / `min_turn_radius_m`.
- Goal ahead and reachable: follow the arc through it. Goal ahead but inside the turning circle: drive
  past it. Goal behind: drive on until it is comfortably outside the circle, then loop back at the
  tightest turn (a U-turn). No reversing here; on a path a standing vehicle may K-turn instead (§9.6).
  A moving carrot (not the path's last point) inside the circle is not driven past: rule V2 (§9.4) turns
  at full lock toward it.

### 4.4 Cornering speed limit (built, #98, PR #540)
New column `max_lateral_accel_ms2` in `mobility.csv`: **3.0** for wheeled and tracked, 0 for foot.
Whenever a vehicle is turning with curvature k > 0 this tick, its target speed is also capped at
`sqrt(max_lateral_accel / k)` (from lateral acceleration a = v² · k).
- Wheeled: k is the curvature the turn plan chose (4.3). The mover chooses k **before** it updates
  the speed (built, #98; before #98 it did it after), so the cap applies on the same tick.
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
   (18.7 km/h). Without the cap (as built before #98) it would loop at full speed: 16.7 m/s on 9 m = 31 m/s²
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
  rejects it, and so does the loader (built, #97; the mover also parks an invalid chassis).
- The unit's `mobility` also chooses the pathfinding cost layer (`PathRequest::mobility`) for its paths,
  so a tracked artillery piece now climbs 60% grades and crosses tracked-only terrain.
- No reversing order, no road speed, no terrain speed multipliers on the mover yet (all later issues);
  reversing exists only in the §9 manoeuvres.

## 7. Build order (sim issues, done)
1. **#97 (`role:sim`, built, PR #532):** read the new columns (§2.1, §2.2) and the `mobility` column, use
   them instead of `WorldConfig::tracked/wheeled` and `vehicleMobility()`, delete the placeholders. The
   same PR adds the columns to the two CSV files (the loader rejects unknown and missing columns, so data
   and loader land together) and lists the new columns in the schemas' `required`.
2. **#98 (`role:sim`, built, PR #540), after #97:** the cornering limit (§4.4) with its `max_lateral_accel_ms2`
   column.
3. Path following (§9): #161 then #162, see §9.13 (built, PRs #552 and #560).

---

## 8. Damage by facing and subsystem (#136; built in #149, PR #366, and #150, PR #500; as-built check #762)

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
  light ATGM; `loiter_munition`). The command-guided `atgm_command` and `atgm_heavy` strike the facing
  they see (#367, §10.2). Artillery hitting the roof comes with indirect fire
  (`indirect-fire.md` §5.4, #180: a round within `vehicle_hit_m` strikes `top` with `he_pen`); what
  that is meant to do to a tank, and the numbers that decide it, are §11 (#530).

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
| top | 10 | 20 | 15 | 20 | 25 | 10 |

Why these shapes: a frontal penetration most often hits the turret front (gun, optics: firepower) or
stuns the crew; side and rear hits find running gear and engine (mobility) and fuel and ammunition
(brew-up); top attack strikes the turret roof and engine deck from above, and since it penetrates every
roof its kill share is kept below side and rear (§10.3: one top-attack missile should cripple, not
always kill). Kill shares:
front 25%, side 40%, rear 45%, top 35% (55% until #367, §10.3). **Fun first:** the spread is wider than reality so the player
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

**Crew rows** (added by sim issue B, §8.12, together with a new unit role `crew`; built, #150, PR #500).
At the end of `data/units.csv`, exactly (with #97's `mobility` column, `foot`, after `speed_offroad_kmh`):
```csv
adc_vehicle_crew,adc,Vehicle Crew,infantry,crew,4,1,6,5,foot,0,0,0,0,rifle_556,0,dismounted vehicle crew with personal weapons
edp_vehicle_crew,edp,Vehicle Crew,infantry,crew,4,1,6,5,foot,0,0,0,0,rifle_545,0,dismounted vehicle crew with personal weapons
psa_vehicle_crew,psa,Vehicle Crew,infantry,crew,4,1,6,5,foot,0,0,0,0,rifle_bullpup,0,dismounted vehicle crew with personal weapons
scu_vehicle_crew,scu,Vehicle Crew,infantry,crew,4,1,6,5,foot,0,0,0,0,rifle_556,0,dismounted vehicle crew with personal weapons
dsa_vehicle_crew,dsa,Vehicle Crew,infantry,crew,4,1,6,5,foot,0,0,0,0,rifle_556,0,dismounted vehicle crew with personal weapons
iof_vehicle_crew,iof,Vehicle Crew,infantry,crew,4,1,6,5,foot,0,0,0,0,rifle_556,0,dismounted vehicle crew with personal weapons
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
  the new `vehicle_damage` block is ignored until sim A reads it (checked on the home server: demo and
  armed `--map 2000` hashes same as `main`; current values in `docs/determinism-runs.md`). Sim A changes the demo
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

   | weapon (pen) | Ardent `adc_mbt` (24/8/4/4) | Bronya `edp_heavy_mbt` (26/10/4/5) | Bulwark `adc_apc` (6/4/3/1) | Vigil `adc_ltv` (2/1/1/0) |
   | --- | --- | --- | --- | --- |
   | 125 mm `cannon_125` (24) | 0.25 / 1 / 1 / 1 | 0 / 1 / 1 / 1 | 1 / 1 / 1 / 1 | 1 / 1 / 1 / 1 |
   | 120 mm `cannon_120` (26) | 0.75 / 1 / 1 / 1 | 0.25 / 1 / 1 / 1 | 1 / 1 / 1 / 1 | 1 / 1 / 1 / 1 |
   | RPG `at_rocket` (18) | 0 / 1 / 1 / 1 | 0 / 1 / 1 / 1 | 1 / 1 / 1 / 1 | 1 / 1 / 1 / 1 |
   | 30 mm `autocannon_30` (5) | 0 / 0 / 0.5 / 0.5 | 0 / 0 / 0.5 / 0.25 | 0 / 0.5 / 0.75 / 1 | 1 / 1 / 1 / 1 |
   | HMG `hmg_127` (3) | 0 / 0 / 0 / 0 | 0 / 0 / 0 / 0 | 0 / 0 / 0.25 / 0.75 | 0.5 / 0.75 / 0.75 / 1 |
   | rifle `rifle_556` (0) | 0 | 0 | 0 | 0 / 0 / 0 / 0.25 |

   (Top only matters for top-attack weapons and indirect HE, §11; the column shows what the armour would
   give. MBT roofs were 2 and 3 until #530.) An RPG team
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
scales with margin; ammunition remaining; fires that spread; hulks as map features: `wrecks.md` (#1319, designed);
re-crewing; repair by engineers; partial M-/F-kills (slowed, slower reload); shooters refusing targets
they cannot penetrate; per-unit crew size (3-man autoloader tanks). Carried infantry in a hit IFV/APC: `transport.md` §8 (#324).

### 8.12 Build order
1. **`role:lead`:** validator checks 1–3, 4a, 5, 6 for `vehicle_damage` (below). Merges before any
   sim code reads it.
2. **`role:sim` A:** load `vehicle_damage`; facing, penetration roll, outcomes and their effects
   (§8.2–8.5, §8.7); `Bounce`, `Penetration`, `VehicleDamaged` events; T-VDM-1 … 7 (minus the
   bail-out parts), 9, 10, 11. A knock-out simply kills the vehicle.
3. **`role:sim` B, after A:** crew bail-out (§8.6), `CrewBailed`; the bail-out parts of T-VDM-7 and
   T-VDM-8. The same PR adds role `crew` (loader + units schema) and the six crew rows, because the
   loader rejects an unknown role (data and loader land together, as #97 did). Sim A must not resolve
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

---

## 9. Vehicles on paths: clearance, corners, three-point turns (#155; built: V1 in #161, PR #552; V2–V5 in #547 and #162, PR #560)

*Builds on the path follower of #143 (PR #156: A* paths, `pathWaypoints`, `pursuePath` with a
`max(6 m, 0.6 s × speed)` look-ahead carrot) and needs the chassis columns (#97) and the cornering limit
(§4.4, #98). Background, numbers and the prototype runs: `docs/research/16-vehicle-paths.md`.*

*As built (#563): the rules below are the sim's. Where the build differs from or adds to the design, an
"As built" note says so: §9.2 (both columns required), §9.3 (which hashes change), §9.4 (the last
segment, and the final-leg speed cap that is gone), §9.6 (braking to a stand for a K-turn), §9.7
(a block off a path; a vehicle already in a blocked cell), §9.8 (where the state lives), §9.10 (test
grids, wording, prototype tick counts), §9.11 (a dropped reverse leg).*

**Design aim (fun first, realistic in shape):** a vehicle ordered across the village drives *down the
middle* of gaps, slows for corners, and turns round in a tight spot with a short shunt instead of
swinging a 9 m loop through a wall. It never drives into a cell it cannot enter. The player can still
park a vehicle hard against a wall (cover), and a vehicle still squeezes through the only gate if
that is the only way.

### 9.1 Terms
| Term | Meaning |
| --- | --- |
| blocked cell (for m) | a cell impassable for mobility m (`GameplayGrid::passable` false), or outside the map |
| tight cell (for m) | a passable cell with at least one blocked cell (for m) among its 8 neighbours |
| carrot | the look-ahead point `pursuePath` steers at (#156) |
| reachable carrot | `d = 0`, or `dot(h, c) ≥ 0` and `2·|cross(h, c)| / d² ≤ 1 / min_turn_radius_m`, where `h` is the unit heading, `c` = carrot − position, `d = |c|` (the arc through the carrot is no tighter than the chassis can turn; the same test as `needed ≤ maxCurve` in `stepVehicle`) |
| manoeuvre | a reversing or forward leg driven at walking pace outside normal path following: a K-turn leg (§9.6) or a back-off (§9.7) |
| handedness | world x east, y north. Angles are counter-clockwise positive; `cross(a, b) > 0` means b is to the **left** of a; turning "clockwise" means to the right |

The reachable test deliberately has **no** 5% slack: `stepVehicle`'s `1.05 / radius` band only decides how a *moving* vehicle steers (V2); the K-turn uses the strict circle, so a carrot in the band starts a K-turn only if it is also more than 45° off the nose.

### 9.2 Data: two new `mobility.csv` columns (build: #161 and #162)
Placed after `max_lateral_accel_ms2` (#98), in this order:

| Column | Unit | Meaning | foot | wheeled | tracked |
| --- | --- | --- | --- | --- | --- |
| `tight_cost_mult` | integer ≥ 1 | path cost multiplier of a tight cell (§9.3) | 1 | **8** | **8** |
| `manoeuvre_speed_ms` | m/s | speed of K-turn legs and back-offs, forward or reverse | 0 | **2.0** | **2.0** |

The schema (`data/schema/mobility.schema.json`) already lists both columns as optional, with `foot`
forced to `1` / `0` and the vehicles to `≥ 2` / `> 0`. The sim PR that first reads a column (#161, #162) adds it to
the CSV and to the schema's `required` (the loader rejects unknown columns, so data and loader land
together, as in §7). **As built:** both columns are in `mobility.csv` and in the schema's `required`
(`tight_cost_mult` with #161, `manoeuvre_speed_ms` with #162), with the values above.

Engine constants (not balance, `WorldConfig` next to `vehicleLookaheadMinM`): `cornerWindowM = 12`,
`standingSpeed = 0.5` m/s, `kturnMaxLegs = 4`, `backoffM = 3`, `maxBackoffs = 3`.

### 9.3 Rule V1: clearance cost on vehicle paths (#161)
After `rebuildCosts` has built every cost layer (terrain × feature, slope, quantisation), for
m ∈ {wheeled, tracked} and every **tight** cell (for m):
```
cost'(cell) = min(cost(cell) × tight_cost_mult[m], 254)        # 254 = round(15.9 × 16), kMaxCostMultiplier
```
- Tightness is decided on the layer **before** this step (so the result does not depend on cell order).
  Integer maths only. The foot layer never changes (`tight_cost_mult` = 1 for foot, and only wheeled and
  tracked are processed).
- Only the **cost** changes: a tight cell stays passable. Everything that asks "can I enter this cell"
  (`passable`, goal snapping, `walkClear`, the foot step rule of #156, §9.7) is unchanged.
- Effect: A* keeps vehicles one cell off walls, hedges (for wheels), buildings and the map edge where
  it can (a cell next to a wall costs as much as 8 open cells), so the path's centreline is at least
  3 m from any blocked cell. Through a gap 1 or 2 cells wide it still goes if there is no cheaper way.
- Tightness is per mobility. Hedges, walls, forest and marsh are passable for tracked (×2.0, ×2.5,
  ×3.0, ×4.0), so for tanks only cells next to buildings, water, hulks, too-steep cells or the map edge
  are tight; for wheels hedges, walls, forest and marsh make their neighbours tight too.
- The costs are in the grid fingerprint, so every gridded hash changes. **As built:** that is the
  map-file runs and also the mortar duel (`simcli --duel 1`), whose open 1,024 m grid has tight cells
  along the map edge.

**Worked example.** Open ground costs 19 foot, 26 wheeled (1.6 × 16 = 25.6 → 26), 22 tracked. A cell
next to a building costs 208 wheeled (26 × 8) and 176 tracked; a field cell (32 wheeled) next to it
costs min(256, 254) = **254**. A cell next to a hedge costs 208 wheeled but stays 22 tracked (the hedge
is passable for tracks).

### 9.4 Rule V2: wheeled steering toward a carrot inside the turning circle (#162)
`stepVehicle`'s wheeled plan drives **straight on** when the goal is ahead but well inside the turning
circle (`needed > 1.05 / radius`). That is right for a goal the vehicle must stop on (it drives past and
loops back), and wrong for a moving carrot: a truck more than `L²/(2r)` off its path (2 m at L = 6 m)
never steers back onto it. New rule: when **`stopAtGoal` is false** (the carrot is not the final
point) and the goal is ahead (`cosA ≥ 0`) but `needed > 1.05 / radius`, use the **tightest turn**
toward it (`curve = 1 / min_turn_radius_m`). With `stopAtGoal` true nothing changes.

**As built (#162, PR #560, decision 2):** `pursuePath` passes `stopAtGoal` true **only when the carrot is
the path's last point** (the vehicle is within one look-ahead of the end, so the carrot is `P[n−1]`
itself). On the last segment but further from its end, the carrot is a point on the way like any other,
so V2 applies there too. Before #162 the whole last segment counted as "stop on the carrot": V2 never
applied on it, and `stepVehicle` braked for the carrot 6 m ahead, which held every vehicle on its final
leg to `sqrt(2 × decel × (6 − 0.5 × arriveRadius))` = sqrt(2 × 5 × 5.5) = **7.4 m/s** wheeled and
sqrt(2 × 4 × 5.5) = **6.6 m/s** tracked (a bug against this rule, not a design). **That cap is gone:**
vehicles drive the final leg at chassis speed, and `pursuePath`'s own path-end cap (the §4.1 item 2
formula over the path length left) brakes them for the end. The prototype tick counts quoted in §9.6
and §9.10 (304, 720, 662) were taken with the cap.

### 9.5 Rule V3: slow for corners ahead (#162, after #98)
**Corner radius per waypoint.** For the path `P[0..n−1]` a vehicle follows (`Squad::path`), every
interior waypoint `i` (1 ≤ i ≤ n − 2) gets a radius `R_i`, computed once when the path arrives (a pure
function of the path; recomputing it every tick gives the same values):
```
W  = cornerWindowM (12 m)
A  = the point W metres back along the path from P[i]  (P[0] if the path is shorter)
B  = the point W metres forward along the path from P[i] (P[n−1] if shorter)
la = |P[i] − A|,  lb = |B − P[i]|;   if la = 0 or lb = 0: no corner (R_i = ∞)
u  = (P[i] − A) / la,  w = (B − P[i]) / lb,  cr = |cross(u, w)|,  dt = dot(u, w)
cr = 0 and dt > 0 → R_i = ∞ (straight on);  cr = 0 and dt ≤ 0 → R_i = 0 (doubles back)
else R_i = min(la, lb) × (1 + dt) / cr
```
(`(1 + dt) / cr` is 1 / tan(β/2) for a bend of β; R is the radius of the arc tangent to both chords at
distance `min(la, lb)` from the waypoint. No trig: `+ − × /` and `sqrt` for the two lengths.)

**Corner speed.** Wheeled: `v_c = sqrt(max_lateral_accel × max(R, min_turn_radius_m))`. Tracked:
`v_c = min(sqrt(max_lateral_accel × R), turn_rate_rad × R)` (0 when R = 0). R = ∞ → no limit.

**Approach cap.** Each tick, for a vehicle following a path, with `next` = `pathNext`:
```
s_i   = |P[next] − pos| + Σ_{k=next+1..i} |P[k] − P[k−1]|         (path distance to waypoint i)
L(v)  = max(vehicleLookaheadMinM, vehicleLookaheadS × v)          (the #156 look-ahead, 6 m / 0.6 s)
cap_i = sqrt(v_c,i² + 2 × decel × max(s_i − L(v_c,i), 0))
reach = maxSpeed² / (2 × decel) + L(maxSpeed)
```
A path of fewer than 3 points has no interior waypoint and so no corner cap. The target speed is also
capped at `min cap_i` over every waypoint `i` with `max(next, 1) ≤ i ≤ n − 2`
and `s_i ≤ reach` (stop the scan at the first waypoint past `reach`). It is applied where
`pursuePath` already caps `maxSpeed` for the end of the path. Why `s_i − L`: the vehicle starts turning
when its carrot rounds the corner, one look-ahead before the waypoint, so that is where it must be
down to `v_c`.

**Worked examples** (wheeled: lateral 3.0, radius 9, decel 5; tracked: lateral 3.0, 20°/s =
0.349066 rad/s):

| Path around waypoint | R | wheeled v_c | tracked v_c |
| --- | --- | --- | --- |
| 90° corner, both legs ≥ 12 m: (0,−20) → (0,0) → (20,0) | 12.0 | sqrt(3 × 12) = **6.0** | min(6.0, 4.189) = **4.189** |
| 45° bend: (0,−20) → (0,0) → (14.14,14.14) | 12 × 1.70711 / 0.70711 = **28.971** | **9.323** | min(9.323, 10.113) = **9.323** |
| straight on | ∞ | none | none |
| doubles back: (0,−20) → (0,0) → (0,−10) | 0 | sqrt(3 × 9) = **5.196** | **0** |
| 90° corner, short leg in: (0,−4) → (0,0) → (20,0) | **4.0** | 5.196 (radius floor) | min(3.464, 1.396) = **1.396** |
| road jog (A* staircase): (0,0) → (0,10) → (2,12) → (2,30), at (0,10) | **112.60** | 18.38 | 18.38 |
| same jog, at (2,12) | **127.80** | 19.58 | 19.58 |

Approach cap for a wheeled vehicle 30 / 20 / 6 / 3 m from a 90° corner (v_c = 6.0, L(6.0) = 6 m):
sqrt(36 + 10 × 24) = **16.613**, sqrt(36 + 140) = **13.266**, **6.0**, **6.0** m/s. The road jog
caps a 70 km/h (19.44 m/s) truck only slightly, which is why the window is 12 m: at 8 m the same jog
read as R ≈ 54 m and slowed trucks to 46 km/h on a straight road (research 16 §4).

### 9.6 Rule V4: the K-turn (wheeled, #162)
A wheeled vehicle that is **standing** and whose carrot it cannot reach turns round with short legs at
full lock, alternately reversing and driving forward, instead of swinging a loop.

**Start.** In normal driving, before `stepVehicle`, a wheeled vehicle following a path starts a K-turn
when all hold: `|speed| ≤ standingSpeed` (0.5 m/s); the carrot is not reachable (§9.1); the carrot is
more than 45° off the nose (`dot(h, c) < 0.70710678 × d`); and not (the carrot is the last waypoint and
`d ≤ arriveRadius`). Then: speed = 0; **side** `s = +1` if `cross(h, c) ≥ 0` (carrot on the left, or
dead ahead or behind) else `−1`, fixed for the whole K-turn; leg 1 = **reverse**; leg budget =
`min_turn_radius_m` metres.

**Each tick of a leg** (direction `g` = −1 reverse, +1 forward; the carrot is still recomputed from the
current position with the usual look-ahead, and `pathNext` still advances):
1. *Leg over?* It ends when the carrot has become reachable (**K-turn done**), or the budget is used up,
   or the previous tick was blocked (step 4). While ending, the speed moves toward 0 by `decel × dt`;
   once it is 0: K-turn done → back to normal driving; else if this was leg `kturnMaxLegs` (4) → normal
   driving (the §4.3 plan takes over); else start the next leg in the other direction with a fresh
   budget, and do not move this tick.
2. *Otherwise* the speed moves toward `g × manoeuvre_speed_ms` by `accel × dt`.
3. Move: `Δd = speed × dt`; the heading turns by the angle `s × |Δd| / min_turn_radius_m`
   (counter-clockwise positive; reversing and driving forward both swing the nose toward the side `s`,
   which is how a three-point turn works); then `pos += heading × Δd`. Rotate with the existing
   small-angle polynomials (`sinSmall`/`cosSmall`), never `std::sin`.
4. *Guard* (§9.7): if the new position is in a blocked cell, the move is undone, speed = 0 and the leg is
   over (budget 0). In a K-turn leg this also adds 1 to `backoffs` and, if `backoffs > maxBackoffs`,
   fails the move (`MoveFailed`) exactly as in §9.7; a back-off leg ended by the guard does not count
   again (its block was already counted).
5. Otherwise budget −= |Δd|.

`speed` becomes signed: negative while reversing (`VehicleState::speed` comment changes). Normal driving
never sees a negative speed: legs end at standstill.

**As built: brake before a K-turn (#162, PR #560, decision 1).** The start condition above needs the
vehicle standing. A wheeled vehicle **under way** on a path whose carrot meets the other three
conditions (not reachable, more than 45° off the nose, and not the last waypoint within `arriveRadius`)
gets **target speed 0** for that tick (`kturnWanted`: the chassis `maxSpeed` passed to `pursuePath` is
0). It still steers on its normal plan while it brakes at `decel`, and once `|speed| ≤ standingSpeed` the
K-turn starts as above. Without this, a truck that got a new path while moving, or whose last waypoint
was inside its turning circle, kept swinging the 9 m loop at 5.2 m/s through whatever was beside the
path (12 of the 13 failed moves left in PR #560's 48 slice seeds after V4).

**Why the 45° condition:** at standstill the look-ahead is 6 m, so any carrot more than 19.5° off the
nose is "unreachable"; without the 45° floor a truck 3 m beside its path would shunt instead of simply
pulling across (V2 handles that).

**Worked example (open ground).** Truck standing at (101, 101) facing north, path due west. Tick 1:
speed −0.075 (1.5 × 0.05), heading turned 0.075 × 0.05 / 9 = 0.000417 rad counter-clockwise →
(−0.000417, 1.0), position (101, 100.99625). It reverses about 4.7 m, swinging its nose west, until the
carrot is reachable, brakes, and drives off: one leg. The prototype arrives at (21, 101) in 304 ticks
(taken with the final-leg cap of §9.4, which is gone; T-VPATH-8 checks arrival within 400 ticks).

### 9.7 Rule V5: never into a blocked cell; back-off (wheeled and tracked, #162)
**Guard.** No vehicle move (normal driving, a K-turn leg or a back-off) may put the vehicle's position
in a blocked cell (for its mobility). In normal driving, if the position after `stepVehicle` is in a
blocked cell: undo the tick's move (position **and** heading back), speed = 0, `backoffs += 1`, and:
- if `backoffs > maxBackoffs` (3): the move fails: the squad halts where it stands and a `MoveFailed`
  event goes out (the #156 `failMove`, which also clears the path);
- else a **back-off** leg starts: reverse at `manoeuvre_speed_ms` for `backoffM` (3 m), using the leg
  steps of §9.6 (steps 1–5) with: wheeled turns its nose toward side `s` (from the carrot, as §9.6);
  tracked does not turn (heading unchanged). It ends on budget or guard; at standstill it returns to
  normal driving (no next leg, no "done" check).

`backoffs` counts every block on the current path (normal driving, K-turn legs) and resets to 0 **only**
when the squad gets a new path: ending a K-turn (done or after leg 4) or a back-off leaves it as it is,
so a later block in normal driving adds to the same count. The guard is a safety net: with V1–V4 the map 01
runs below never trigger it.

**As built (#547 and #162, PR #560):**
- **The guard refuses a step from a cell the vehicle can enter into one it cannot** (or off the map). A
  vehicle already standing in a blocked cell (spawned there, or the cell changed under it) moves freely,
  so it can drive out (decision 3).
- **A vehicle is blocked while it is not on a path** too: a halted vehicle rolling to its rest point, a
  Face pivot, or a dropped reverse leg braking (§9.11). The step is undone (position and heading, speed
  0) and the vehicle's goal becomes where it stands, so it does not push at the same cell every tick.
  There is no count, no back-off and no `MoveFailed`: there is no move to fail (decision 4).
- `backoffs` (and any manoeuvre) is cleared by each move order and each halt (`clearManoeuvre`, from
  `orderMove()` and `stopSquad()`). `orderMove()` is the one place a path is requested, so "each new
  path" is "each move order".
- A chassis with `manoeuvre_speed_ms` 0 cannot back off: its first block fails the move. Only a table
  built by hand can say this; the loader refuses 0 for a vehicle (decision 7).
- In PR #560's 48 slice seeds the guard still acts 14 times and one move fails: it is rare, not never.

### 9.8 New state, events, hash
Per vehicle (with `VehicleState`, or beside it in the World's arrays): `manoeuvre` (none / K-turn /
back-off), leg direction (reverse / forward), side `s`, leg budget (m), legs used, `backoffs`; `speed`
may be negative. All of it goes into `stateHash()` **when the World has a grid** (gridless worlds never
use paths, so the movement and armed reference hashes do not change). Corner radii are derived from the
hashed path and are not hashed. No new event: a failed back-off reuses `MoveFailed`.
**Invariant:** a manoeuvre (and so a negative speed) only happens on a path, and paths only exist when
the World has a grid, so gridless worlds never hold any of this state (T-VPATH-13 checks it).

**As built (PR #560):** the six fields live on `Squad` (a vehicle squad is one vehicle): `manoeuvre`,
`manoeuvreDir`, `manoeuvreSide`, `manoeuvreLeft` (leg budget, m), `manoeuvreLegs`, `backoffs`. They are
hashed on gridded worlds only and saved in the snapshot (format **12**; a format 11 blob, or one whose
manoeuvre state cannot be, is refused). The five engine constants of §9.2 are `WorldConfig` fields in the
snapshot's config fingerprint; `worldConfigError()` refuses a non-finite or non-positive `backoffM` or
`cornerWindowM` and a non-finite or negative `standingSpeed`. Corner radii are recomputed every tick for
the waypoints within reach (§9.5 allows it), so there is no cached state.

### 9.9 Map 01 gates (#161 applies it, built; also in `maps.md`)
The farm track (`half_width_cells` 0) cut 1–3 cell gaps in the farm wall and the field_w hedges: foot
gaps, not gates (research 16 §3). Three short track entries, **after `track_farm`** in `terrain`, widen
the three crossings:
```json
{"id": "gate_farm", "class": "track", "line": [[260, 420], [236, 406]], "half_width_cells": 1},
{"id": "gate_field_w_east", "class": "track", "line": [[446, 506], [434, 505]], "half_width_cells": 1},
{"id": "gate_field_w_south", "class": "track", "line": [[296, 444], [284, 436]], "half_width_cells": 1}
```
Gaps become: `wall_farmyard` (123, 204..208), `hedge_w_east` (220, 251..254), `hedge_w_south`
(142..148, 220). New T-MAP-6 counts are in `maps.md`. Because T-MAP-6 is a sim test, the map edit
lands in the same PR as the test change (#161).

### 9.10 Tests the sim must pass (T-VPATH)
Synthetic grids use open terrain everywhere unless stated (foot 19, wheeled 26, tracked 22 per cell);
"blocked" cells are `building` features. Cell (x, y) covers metres [2x, 2x+2) × [2y, 2y+2).

**As built (#563):** a `GameplayGrid` side must be a multiple of 32 cells, so T-VPATH-1 … 3 run on
**32 × 32** grids with the layouts below (`simcore/tests/test_map.cpp`); the far-corner edge probe of
T-VPATH-1 is (31, 31), and the rows and columns of buildings in T-VPATH-2 and 3 run the full 32 cells.
Every expected cost and path is the same. The prototype tick counts quoted here and in §9.6 (304, 720,
662) were taken with the final-leg speed cap that #162 removed (§9.4); the tests' bounds (400 and 1,000
ticks) hold without it.

**#161 (V1, gates):**
- **T-VPATH-1 (tight costs):** 16 × 16 cells (32 × 32 as built), building at (8,8), hedge at (3,12),
  field terrain at (9,9). Expect:

  | cell | foot | wheeled | tracked | why |
  | --- | --- | --- | --- | --- |
  | (8,8) | 0 | 0 | 0 | building |
  | (7,7), (9,8) | 19 | **208** | **176** | next to the building |
  | (9,9) field | 22 | **254** | **208** | next to the building; wheeled 32 × 8 capped |
  | (6,8) | 19 | 26 | 22 | two cells away |
  | (3,12) hedge | 77 | 0 | 45 | hedge itself (tracked passable, not tight) |
  | (4,12), (4,13) | 19 | **208** | 22 | next to the hedge: blocked for wheels only |
  | (5,12) | 19 | 26 | 22 | |
  | (0,5), (15,15) (as built (31,31)) | 19 | **208** | **176** | map edge |
  | (1,1) | 19 | 26 | 22 | |

  Every cell's `passable()` is the same as without the rule.
- **T-VPATH-2 (keeps off the wall):** 24 × 12 cells (32 × 32 as built), buildings along rows y = 3 and y = 8 (all x): a
  corridor y 4..7. Wheeled A* from (1,4) to (22,4) returns exactly
  (1,4), (2,5), (3,5), …, (22,5), (22,4) with cost **7644** (364 + 20 × 260 + 2080). With V1 off the
  path is the straight row y = 4, cost 5460. (Both optima are unique, checked by Dijkstra.)
- **T-VPATH-3 (still squeezes):** 24 × 12 cells (32 × 32 as built), buildings along column x = 12 except (12,6). Wheeled
  A* from (2,6) to (21,6): `Found`, the straight row y = 6 through the gap, cost **10400**
  (16 × 260 + 3 × 2080; cells x = 11, 12, 13 are tight). With V1 off: the same cells, cost 4940.
- **T-VPATH-4 (map 01 + gates):** T-MAP-6 with the new counts and gap cells (`maps.md`); the map-file
  hash changes (record it in the PR).

**#162 (V2–V5; on map 01 with the gates):**
- **T-VPATH-5 (steering, V2):** wheeled chassis (accel 1.5, decel 5, radius 9, lateral 3.0, max
  19.44 m/s) at (0,0) heading (0,1), speed 5. One `stepVehicle` toward (4,3) with `stopAtGoal` false:
  speed **5.075**, heading **(0.028191, 0.999603)** (turned 5.075 × 0.05 / 9 = 0.028194 rad clockwise,
  i.e. right, toward the carrot at (4,3)),
  position **(0.007153, 0.253649)** (± 1e-4). Same call with `stopAtGoal` true: heading stays (0, 1),
  position (0, 0.25375) (today's "drive past" rule).
- **T-VPATH-6 (corner radius and speed, V3):** the table and approach caps of §9.5 (± 1e-3); a 2-point
  path (no interior waypoint) gives no corner cap.
- **T-VPATH-7 (corner, behaviour):** 64 × 64 cells, all blocked except an L-shaped corridor 10 m wide:
  cells x 29..33 for y ≤ 51, and y 47..51 for x ≥ 29 (corner centre at (63, 99)). Order a truck
  (`adc_ltv`, 70 km/h) from (63, 3) facing north to (125, 99), and a tank (`adc_mbt`, 48 km/h) the same
  way. Each arrives within 1 m; its position is never in a blocked cell; it is never nearer than
  **1.25 m** (truck) / **1.85 m** (tank) to a blocked cell; while within 10 m of (63, 99) its speed is
  at most **8.0** m/s (truck) / **7.0** m/s (tank). Prototype: 2.14 / 2.10 m, 7.4 / 6.2 m/s. Isolation:
  without V3 the truck takes the corner at 14.8 m/s (1.39 m) and the tank at 12.7 m/s, 0.15 m from the
  wall, needing a back-off; without V1 both pass within 0.3 m.
- **T-VPATH-8 (K-turn, V4):** 64 × 64 open cells with a building block at cells x ≤ 50, y 53..60 (metres
  x < 102, y 106..122, just north-west of the start). Truck at (101, 101) facing north, ordered to
  (21, 101). Tick 1 (as built: the first tick the vehicle moves on its path, after the path arrives):
  speed −0.075, heading (−0.000417, 1.0) ± 1e-5 (reversing, nose swinging west).
  Exactly one leg, no back-off; arrives within 1 m; never nearer than 2 m to the block (prototype 4.55 m,
  304 ticks). Isolation: without V4 the truck loops north-west into the block and needs two back-offs
  (0.03 m).
- **T-VPATH-9 (no K-turn at 30°):** open grid, truck at (61, 21) facing north, a hand-made path
  [(61, 21), (86, 64.30127)] (30° east of north). On tick 1 its speed is +0.075 (no K-turn: the carrot is
  unreachable but only 30° off), and it never reverses on the way.
- **T-VPATH-10 (guard and back-off, V5):** 64 × 64 open cells, buildings along column x = 30 (metres
  60..62, every y). A hand-made path [(41, 65), (101, 65)] runs through it. Truck at (41, 65) facing east:
  it never has a position with x ≥ 60; it backs off 3 times; on the 4th block the squad halts and one
  `MoveFailed` goes out; speed 0. Same for a tank: each back-off leaves its heading bit for bit as it was
  when the back-off started (it does not turn). As built the check is "unchanged by the back-off", and the
  heading is (1, 0) to within 1e-6, not exactly: the drive up to the wall can round x to 0.99999994.
- **T-VPATH-11 (#155 cases on map 01):** `adc_ltv` spawned at (512, 505) facing north, ordered to the
  farmyard (225, 400); and spawned at (510, 440) facing north, same order. Each: arrives within 1 m in at
  most 1000 ticks (prototype 720 and 662); its position is never in a wheeled-blocked cell and never
  nearer than **1.25 m** to one (prototype 1.98 m both); no back-off. Isolation (prototype): without V1
  0.66 / 0.46 m; without V2 0.01 / 0.00 m with back-offs; without V4 case 1 never arrives (4 back-offs at
  the churchyard wall); without the gates 0.29 / 0.27 m at the farm gate.
- **T-VPATH-12 (no regressions on map 01):** the #156 vehicle trips (truck up the road through the
  y 300 gap, truck onto the ridge track, tank into the village, tank cross-country) still pass, with the
  truck never nearer than 1.25 m and the tank never nearer than 1.85 m to a cell blocked for it
  (prototype: nothing blocked within 8 m on three trips; the tank into the village 2.4 m).
- **T-VPATH-13 (determinism):** two runs of T-VPATH-11 case 1 give identical `stateHash()` every 50
  ticks, and a `fromReplay` copy matches; the hash differs from a run where the K-turn state is perturbed
  (side flipped) at tick 5, so the new fields are hashed. Perturbing each other new field (leg direction,
  budget, legs used, backoffs, a negative speed) also changes the hash. The gridless movement, armed
  and demo reference hashes are unchanged and no squad in them ever has a negative speed.

### 9.11 Edge cases
- **Vehicle starts in a tight cell** (parked against a wall): A* leaves through tight cells at their
  price; nothing special.
- **Destination in a tight cell** (park against a wall): allowed; only the last cells cost more.
  Destination in a blocked cell: #156 goal snapping, unchanged.
- **Only way is a 1-cell gap:** the path takes it (T-VPATH-3); a truck may then graze the gate posts
  visually (hull wider than 2 m). Map rule: **gaps meant for vehicles are at least 3 cells (6 m) wide**;
  narrower gaps are foot gaps.
- **K-turn boxed in** (blocked both ways): each leg ends at the guard at once, and every K-turn leg the
  guard ends also adds 1 to `backoffs` (§9.6 step 4), so after the 4th block the move fails with
  `MoveFailed`, whether the blocks came from K-turn legs, back-offs or normal driving.
- **New order during a manoeuvre:** the manoeuvre is dropped (state reset to none, backoffs 0) and the
  vehicle waits for its new path as #156 says; it keeps its current (possibly negative) speed only until
  the next tick, when the normal plan or a new K-turn sets it (a K-turn starts by setting speed 0).
  **As built (PR #560, decision 5):** a Stop or a new order during a reverse leg drops the state at once,
  and while the speed is still negative the vehicle only brakes toward 0 at `decel`, rolling back as on a
  leg's ending ticks (a wheeled one at full lock with its nose swinging left, the cleared side `s` = +1;
  a tracked one straight); the turn plans and the K-turn start never see a negative speed.
- **Gridless worlds and point goals** (`stepVehicle` without a path): no change (no tight cells, no
  corners, no K-turn, no guard; V2 only applies when `stopAtGoal` is false).
- **Tracked vehicles** never K-turn (they pivot); V1, V3 and V5 apply to them.

### 9.12 Not yet
A real vehicle footprint (hull rectangle swept against the grid); per-unit width (a 4x4 through a
gap an MBT cannot take); reversing as an order (back out of a fire position keeping the front armour
forward); road speed; vehicles avoiding each other.

### 9.13 Build order (done)
1. **#161 (`role:sim`, sim A, after #97):** V1 (§9.3) with `tight_cost_mult` (data + loader + schema `required`),
   the map 01 gates (§9.9) with T-MAP-6, T-VPATH-1 … 4. Built: PR #552.
2. **#162 (`role:sim`, sim B, after #161 and #98):** V2–V5 (§9.4–9.8) with `manoeuvre_speed_ms`, T-VPATH-5 … 13.
   Built with #547 (the guard): PR #560.
3. No validator change: the schema covers both columns.

---

## 10. Anti-tank missiles: launchers, guidance, flight, smoke (#367; flight #384 and warning #385 built)

*Follows §8 (#149). Background, sources and the data pass's measured variants: `docs/research/31-anti-tank-missiles.md`.
§10.1–10.3 are data (PR #389, measured in §10.4); §10.5–10.7 are rules for the sim lane (one issue each,
§10.9). §10.5 and §10.6 are built and carry an "As built" note each (#496).*

Design aim: **a missile team is a threat a tank can answer.** One team, one launcher; a guided missile takes
seconds to arrive, and a tank that sees it coming can hide in its own smoke. Top attack is the expensive
exception that ignores where the tank faces, but no longer kills by itself every time.

### 10.1 One launcher per team (data, built rule)
`combat.md` "Units in the world" gives every member the first weapon and each further weapon to one of the
last members. An AT team whose only weapon was a missile was therefore three launchers. Each team now
lists a personal weapon first, so exactly one member (the last) carries the missile:

| unit | before | now (members 1, 2, 3) |
| --- | --- | --- |
| `adc_at_team` | `atgm_light` (3 launchers) | `rifle_556;atgm_light`: rifle, rifle, LT-2 |
| `edp_at_team` | `atgm_light;at_rocket` (2 + RPG) | `rifle_545;at_rocket;atgm_command`: rifle, RPG, LT-3 |
| `psa_at_team` | `atgm_light` | `rifle_bullpup;atgm_light` |
| `scu_at_team` | `at_rocket;atgm_light` | `at_rocket;atgm_command` (2 RPG + 1 LT-3, as before but command guided) |
| `iof_at_team` | `atgm_light` | `rifle_556;atgm_command` |
| `dsa_atgm_team` | `atgm_heavy` | `rifle_556;atgm_heavy` |

`scu_raid_group` and `scu_ifv` swap their second weapon to `atgm_command` too (inert today: a vehicle fires
only its first weapon). **Realism:** a real team is a gunner plus an assistant with reloads. The riflemen
hold fire with the team (`opponent-ai.md` §6.3) and keep the team alive when infantry close in. Killing the
gunner (last member) disarms the team: aim for him is not modelled, so it happens when he is the casualty.

### 10.2 Two kinds of light ATGM (data)
New `weapons.csv` row (and `vfx.json` `weapons` → `missile`):
```csv
atgm_command,LT-3 wire-guided light ATGM,atgm,2000,2,0.80,0.65,8,0,24,8
```
| weapon | guidance (§10.4) | attack | range | pen | carried by |
| --- | --- | --- | --- | --- | --- |
| `atgm_light` LT-2 | fire-and-forget | **top** (in `top_attack_weapons`) | 2,500 m | 28 | ADC, PSA teams |
| `atgm_command` LT-3 | command (wire) | facing seen (§8.2) | 2,000 m | 24 | EDP, SCU, IOF teams |
| `atgm_heavy` HT-5 | command (beam) | facing seen | 5,000 m | 32 | IFVs, DSA team |

LT-3 against an Ardent (24/8/4): front m = 0, P = 0.25; side and rear always. Against a Kordan (20/7/3):
always. (The front case is a tie, pen 24 = armour 24: retuning either number moves it to 0 or 0.5, so re-check this table when Ardent armour or LT-3 pen changes.) So an EDP team must flank an Ardent, or catch it side-on, as an RPG must; an ADC team with LT-2 can
hit a Kordan from anywhere. **Taste call (lead):** which factions get top attack (western-style ADC and PSA
here) is flavour, not realism; it lives in `units.csv`, one cell per team.

### 10.3 Softer top-attack row (data)
`vehicle_damage.outcomes.top`: `no_effect 10, shaken 20, mobility 15, firepower 20, knocked_out 25,
brewed_up 10` (was 5/15/10/15/30/25). Kill share 35% (was 55%). Every top-attack hit penetrates an MBT
roof (top 4–5, 2–3 until #530, vs pen 28), so the row alone decides: at 55% one missile killed more often
than not, and with hp (damage 8 vs hp 9–11) a second penetration always kills anyway. **Fun first:** one
top-attack missile now usually cripples (mobility, firepower, shaken: 55%) and gives the player a turn to
react; the second one kills. **Realism:** in the band of real outcomes (separated ammunition and blow-out
panels often mean a mission kill with the crew alive; carousel tanks burn).

### 10.4 Measured result
All rows: AI vs AI, 36,000 ticks, seeds 1–100. Slice = `simcli --seed N --data data --map-file
data/maps/greybox_01/map.json --scenario slice --ticks 36000 --ai 0,1`; AI demo = the same with
`--scenario demo`.

**The data pass (§10.1–10.3), on PR #366's code** (#367; every variant in
`docs/research/31-anti-tank-missiles.md` §3):

| run | `main` before #149 | PR #366 | PR #366 + §10.1–10.3 |
| --- | --- | --- | --- |
| slice: MBT survival (median) | 523 s | 446 s | 592 s |
| slice: MBTs killed by missiles | 61 | 68 | 29 |
| slice: MBT kill share | 19% | 16% | 19% |
| slice: wins ADC / EDP | 53 / 47 | 39 / 61 | 47 / 53 |
| AI demo: MBT survival / kill share | 239 s / 27% | 242 s / 26% | 255 s / 28% |

**The rules (§10.5, §10.6), as built.** The first three columns are the sim lane's, from the bodies of
PR #494 and PR #495; the last is measured for #496 with simcli built from main `9481cf6`. Two MBTs a
match, 200 in all. **Survival** = the median over all 200 MBTs of the tick it died, or the tick the match
ended for one that lived. **By missiles** = MBT deaths whose killing hit was an `atgm_*` weapon. **Kill
share** = kills by MBTs / all kills. simcli prints a `missiles ...` and an `mbt ...` line with the counts.

| slice | main `616d82f`, no `missiles` block | + §10.5 (PR #494) | + §10.6 (PR #495) | main `9481cf6` |
| --- | --- | --- | --- | --- |
| MBT survival (median) | 182 s | 468 s | 603 s | **784 s** |
| MBTs dead (of 200) | 131 | 118 | 107 | **104** |
| MBTs killed by missiles (LT-3 + LT-2) | 28 (20 + 8) | 13 (7 + 6) | 8 (0 + 8) | **1** (1 + 0) |
| MBT kill share | 15.8% (1,702 / 10,740) | 17.1% (1,817 / 10,605) | 17.1% (1,814 / 10,598) | **16.0%** (1,738 / 10,857) |
| wins ADC / EDP (draws) | 46 / 54 | 48 / 52 | 48 / 52 | **49 / 50 (1)** |
| missiles launched / hit / lost target / lost guidance / lost smoke | – | 344 / 94 / 96 / 106 / 11 | 345 / 75 / 80 / 143 / 16 | **143 / 54 / 31 / 41 / 9** |

| AI demo | main `616d82f`, no `missiles` block | + §10.5 (PR #494) | + §10.6 (PR #495) | main `9481cf6` |
| --- | --- | --- | --- | --- |
| MBT survival (median) | 276 s | 275 s | 276 s | **428 s** |
| MBTs dead (of 200) | 99 | 96 | 96 | **97** |
| MBTs killed by missiles | 3 | 0 | 0 | **0** |
| MBT kill share | 27.1% (1,628 / 6,018) | 27.1% (1,628 / 6,009) | 27.2% (1,633 / 6,005) | **27.2%** (1,670 / 6,145) |
| wins ADC / EDP (draws) | 54 / 41 (5) | 53 / 41 (6) | 53 / 41 (6) | **50 / 42 (8)** |
| missiles launched / hit / lost target / lost guidance / lost smoke | – | 74 / 26 / 23 / 11 / 1 | 75 / 22 / 24 / 18 / 1 | **88 / 26 / 32 / 21 / 1** |

How to read it:
- Columns 1–3 are one experiment: the same code with and without each rule. Flight time alone halves
  missile kills of MBTs in the slice (28 → 13); the warning and smoke reflex end kills by command missiles
  (7 → 0 LT-3). The win split stays inside 40 / 60 throughout.
- The 182 s in column 1 is not the 592 s of the data pass: main had moved between them (transport, rides,
  formations, engineers). Neither is wrong; they are different mains.
- The last column is **not** a missile effect either. Between PR #495 and `9481cf6` main took, among
  others, the slice's new start boxes (#492) and force change (#506), so it is the state of the game, to
  compare the next change against. On it the 104 dead MBTs fell to: `cannon_120` 43, `mortar_120_guided`
  18, `cannon_125` 16, `autocannon_30` 13, `mortar_120` 11, and one each to `at_rocket`, `hmg_127` and
  `atgm_command`. (The 29 to mortars are #530: §11 measures them on 1,200 seeds and changes the data.)
  In the slice 17 `MissileWarning`s went out, in 10 of the 100 matches; 201 discharger
  salvos were fired in all, so at most 17 of them were the reflex and the rest the AI's own rule
  (`opponent-ai.md` §7).
- The rest of each launched count missed, was stopped by cover, or was still in flight at the end (on
  `9481cf6`: 8 of 143 in the slice and 8 of 88 in the AI demo, none of them in flight).

In the slice tanks now live longer than before #149 (784 s against 523 s) for a slightly smaller share of
the kills (16% against 19%), on mains that differ in much else. The toy demo's first-second deaths were a
spawn problem, not a missile one (§10.7).

### 10.5 Missile flight (rule; built, #384 / PR #494)
New block `combat_rules.json` → `missiles` (added by #383, §10.9, after its validator
check):
```json
"missiles": {
  "weapons": {
    "atgm_light":   {"guidance": "fire_and_forget", "speed_mps": 140, "min_range_m": 150},
    "atgm_command": {"guidance": "command",         "speed_mps": 200, "min_range_m": 80},
    "atgm_heavy":   {"guidance": "command",         "speed_mps": 300, "min_range_m": 100}
  },
  "smoke_lost_ff": 0.5,
  "warning_classes": ["mbt", "ifv"],
  "warning_react_s": 1.0
}
```
A weapon with a `missiles.weapons` row is a **missile**; everything else (rifles, guns, `at_rocket`,
`loiter_munition` for now) keeps instant resolution.
1. **Min range.** A missile shooter may pick target T only if `distance ≥ min_range_m` (inclusive), on top
   of §2.3 of `combat.md`. (Real arming distances; top attack needs room to climb.)
2. **Launch** (when the shot would be fired, cooldown as built): emit `Shot` as built. Draw **nothing**.
   Store a pending missile {shooter, target, weapon, launch position L = shooter's position, hit chance p
   = the built hit chance at this tick (range, posture, suppression, shaken, cover: everything `combat.md`
   §3.3 multiplies), impact tick = `tick + max(1, ceil(distance × 20 / speed_mps))`}. Pending missiles are
   kept in launch order (ties: shooter index).
3. **Impact**, at the start of the shooting step of the impact tick, each due missile in launch order:
   - target dead → emit `MissileLost` (reason `target`). No draws.
   - `command`: shooter dead, or `opacity(shooter now, target now) ≥ 1` (smoke, a building in the way)
     → `MissileLost` (reason `guidance`). No draws.
   - `fire_and_forget`: if `opacity(L, target now) ≥ 1`: **`u0 = rng.chance(smoke_lost_ff)`**; true →
     `MissileLost` (reason `smoke`). The seeker flies on without the shooter.
   - otherwise: §8.4 from step 1 with hit chance p (`u1`), and for an armoured target facing from L to the
     target's position and heading **now** (top for top attack, as built). `Hit`, `Bounce`,
     `Penetration`, damage and marks as built; marks land in this tick's apply phase.
4. Pending missiles are state: hashed in `World::stateHash()` (only when the list is not empty, so runs
   without missiles keep their hash) and saved in snapshots (version bump).

**As built** (#384, PR #494; `simcore/src/missile.cpp`). Rules 1–4 are built as written. What the rules
left open, as the lead ruled on PR #494, plus one choice of the sim lane's (the last):
- **Min range, both ways.** A nearer target inside `min_range_m` is passed over for one beyond it, and a
  target already picked is dropped once it comes inside. **Contact** (`orders.md` §1, the careful pace's
  halt) ignores min range: only target picking honours it.
- **Suppression is given at launch**, with the `Shot` (no draw is involved), not at impact.
- **A soft (unarmoured) target at impact:** after the hit roll, the built cover draw uses the target's
  cover row **at impact** against the launch cell (the cell of L), the same convention as "facing from L,
  heading now". The stored hit chance p already holds the launch-time cover `hit_mult`.
- **Aboard a carrier** (`transport.md` §6): a target that went aboard during the flight → `MissileLost`
  (reason `target`), no draw. A command shooter who went aboard → `MissileLost` (reason `guidance`), no draw.
- **A miss emits nothing** (the hit roll fails: no event). `World::missiles()` lists the missiles in
  flight (shooter, target, weapon, L, impact tick); one that leaves the list without a `Hit` or a
  `MissileLost` missed. That is what the presentation reads (#388).
- **Data hash:** the whole `missiles` block is in the data content hash, the two warning keys of §10.6
  included.
- **Flight ticks are capped at one hour** (72,000 ticks), so a tiny `speed_mps` cannot overflow.
- **The launch floor.** A fire-and-forget missile's line is taken from L **at the floor the shooter stood
  on at launch** (stored with the missile): one fired from an upper floor still passes over a hedge after
  the shooter has left the building (`buildings.md` §7.2). A command missile's line is the shooter's own,
  where and on whatever floor he is at impact.

Worked example: LT-3 at an Ardent 1,000 m away, launched tick 500 → impact `500 + ceil(1000 × 20 / 200)`
= tick **600** (5 s). LT-2 at 1,000 m: `ceil(20000 / 140)` = 143 ticks (7.1 s; real Javelin 4.6 s at
1,000 m, 14.5 s at 2,000 m: one average speed, **fun first**, so the flight is long enough to see).
HT-5 at 3,000 m: 200 ticks.

### 10.6 Launch warning and the smoke reflex (rule; built, #385 / PR #495)
1. When a **command** missile is launched at a living target whose class is in `warning_classes`, emit
   `MissileWarning` (target, shooter). (A laser warner, or a crew that sees the launch; fire-and-forget
   missiles are passive and give no warning.)
2. If the target's squad has discharger charges and could fire them now (`combat.md` §6.4: charges > 0,
   cooldown over) and no reflex is already pending for that squad, schedule a **smoke reflex** at
   `tick + round(warning_react_s × 20)` (20 ticks).
3. On that tick, before orders are applied, the squad fires its dischargers toward the missile's launch
   point L exactly as a `Smoke` order would (same checks, same charge use, same cooldown, same
   `SmokeLaunched` with source `discharger`). If a check fails then (charges gone, squad dead), nothing
   happens. It is a crew reflex, like taking cover (`formations.md` §11), so it is not a logged command:
   it follows from state.
4. Pending reflexes are state (hashed when non-empty, saved).

**As built** (#385, PR #495; `simcore/src/missile.cpp`). Rules 1–4 are built as written, with these
details: `MissileWarning` also carries the weapon; "could fire them now" in rule 2 is exactly: the squad's
smoke source is `discharger`, a charge is left, and the cooldown is over; a check that fails on the reflex
tick gives no `OrderDropped` (it is not an order); reflexes fire in the order they were scheduled, first
thing in the step. `World::smokeReflexes()` lists the pending ones.

**What it does (as built).** Launch at tick t. The salvo fires at the start of tick t + 20
(`warning_react_s` 1.0); its three clouds are active from t + 21 (`delay_s` 0.05) and the middle one lies
on the line, 30 m from the tank toward L. For a line along a grid axis (T-ATGM-6's case, 2 m of ray a
cell, `combat.md` §6.6): a cloud covers only its centre cell (opacity 0.25 × 2 = 0.5) until its age is 9,
when its radius becomes one cell (`combat.md` §6.2: `floor(4 × 10 / 40)` = 1; three cells: opacity 1.5).
So the line is closed from tick **t + 30**, and a command missile is lost when its flight is **30 ticks or
more**:

| missile | speed | flight ticks | lost when launched from | strikes from |
| --- | --- | --- | --- | --- |
| LT-3 `atgm_command` | 200 m/s | `ceil(d / 10)` | more than **290 m** | 80 m (min range) to 290 m |
| HT-5 `atgm_heavy` | 300 m/s | `ceil(d / 15)` | more than **435 m** | 100 m to 435 m |

In general: lost when `ceil(d × 20 / speed_mps) ≥ round(warning_react_s × 20) + 10`, if the tank has a
charge and its cooldown is over, and nothing else moves the line. T-ATGM-6 pins both sides: from 300 m
(30 ticks) lost, from 200 m (20 ticks, the salvo's own tick) it strikes. Two charges per battle = two
saves; a third missile, or one launched inside the cooldown (5 s), gets no new salvo (a screen still
standing can block it all the same).

**Decision (#496): the built distances stand.** The first version of this section estimated "about 3 s to
fly (≥ 600 m for LT-3, ≥ 900 m for HT-5)"; that was a loose reading of `build_s` 2, and the rule is the
opacity above. The lever to get 600 m back is data, `warning_react_s` 2.5 (50 + 10 = 60 ticks: LT-3 lost
beyond 590 m, HT-5 beyond 885 m). Measured for #496 on main `9481cf6`, seeds 1–100, against §10.4's last
column:

| `warning_react_s` | slice wins ADC / EDP (draws) | slice MBT survival | slice MBTs killed by missiles | slice missiles hit / lost guidance (of 143) | AI demo wins (draws) | AI demo MBT survival |
| --- | --- | --- | --- | --- | --- | --- |
| 1.0 (built) | 49 / 50 (1) | 784 s | 1 | 54 / 41 | 50 / 42 (8) | 428 s |
| 2.5 | 49 / 50 (1) | 802 s | 1 | 58 / 39 | 51 / 41 (8) | 387 s |

Every one of the 200 final hashes differs, but no slice seed changes its winner and one AI demo seed
does: nothing a hundred seeds can tell apart. The reflex is rare in the slice (17 warnings, in 10 of 100
matches; at most 17 of the 201 discharger salvos are its own). So the number is chosen on feel, not
balance, **fun first**: at 1.0 s the rule a player learns is simple and visible ("a guided missile at a
tank with smoke left is wasted unless you are within about 300 m; make it spend its two salvos, or get
close"), and it serves this section's aim, a threat a tank can answer: with 2.5 s the answer would fail
against every LT-3 launch inside 590 m. **Realism:** 1 s is on the fast side: it is an automatic warner
firing the launchers, not a crew spotting a wire-guided launch by eye. **Taste call (PO, at the slice
playtest):** if guided missiles feel useless against tanks, raise it. Changing the value later is one data
cell; it moves every `--data` hash and T-ATGM-6's two distance cases in
`simcore/tests/test_missile.cpp`, so it is a design + sim change together, not a quiet retune.

**Fun first:** the reflex is automatic for every player's tanks (a toggle can come later); the AI's
pre-emptive rule (`opponent-ai.md` §7) stays as it is.

### 10.7 Spawn heading and toy-demo spacing (rules, `role:sim`, #363)
- **Heading.** A scenario force may give `"face": [x, y]` (metres); its squad spawns with heading
  `normalise(face − at)`. Without it, a force faces the centre (vertex mean) of the **nearest other side's
  `start_zone`** (nearest by distance from `at` to that centre; ties: lower player). With no sides (toy
  demo, tests, reference battle) the built (0, 1) stays, except the toy demo, which gives player 1 (0, −1).
  `SpawnSquad` gains an optional heading; absent = (0, 1). `face` is a point like `at` (whole metres,
  inside the map; `data/schema/scenario.schema.json`, #383). **`face` equal to `at` is an authoring error:
  the validator rejects it** (#382, lead ruling); the sim's fallback for it, (0, 1), stays as a safety net.
- **Toy demo layout (#387, revised by #416).** `submitDemoSkirmish` (open plain, no map, 14 squads)
  places the forces as below. The infantry keep their original lines, 500 m apart; only the MBTs move back,
  250 m each, so they start 1,120 m apart, beyond the 900 m at which a stationary MBT is seen; nobody fires
  before the advance (tick 40). **The MBTs hold in overwatch until tick 1,200 (60 s)**, then advance to
  their original targets; everyone else advances at tick 40 as before. Spawn headings as above (player 1
  (0, −1)). Each squad's Move goes to (its spawn x, advance y).

  | Player | Unit | Spawn (x, y) | Advance y | Move at tick |
  | --- | --- | --- | --- | --- |
  | 0 | `adc_rifle_squad` ×4 | (−90, 0), (−30, 0), (30, 0), (90, 0) | 260 | 40 |
  | 0 | `adc_mg_team` | (−60, −25) | 230 | 40 |
  | 0 | `adc_at_team` | (60, −25) | 230 | 40 |
  | 0 | `adc_mbt` | (0, −310) | 200 | **1,200** |
  | 1 | `edp_rifle_squad` ×4 | (−90, 500), (−30, 500), (30, 500), (90, 500) | 240 | 40 |
  | 1 | `edp_mg_team` | (−60, 525) | 270 | 40 |
  | 1 | `edp_at_team` | (60, 525) | 270 | 40 |
  | 1 | `edp_mbt` | (0, 810) | 300 | **1,200** |

  Squad order (and so squad indices) is the table's, as built. Against PR #408's table, only the 12
  infantry spawn rows (back to the pre-#387 values) and the MBTs' Move tick change.

  **Why (measured on main `ad3933b`, with #386's heading, 40 seeds, 2,400 ticks, #416; re-run on `5028c1c`
  with #419's formation heading: every count below identical).** #387 moved *every*
  spawn back 250 m. That cured the tick-0 MBT deaths but made the demo one-sided: at 1.4 m/s (5 km/h off
  road) the infantry lines, now 1,010 m apart, cannot close in 120 s, so the only fight is the tank duel
  as both MBTs advance at tick 40 (an MBT dies before tick 600 in 40 of 40 seeds, the first at tick 46).
  The ADC MBT is the stronger (120 mm, penetration 26, against the EDP front 20; the EDP 125 mm's 24 only
  equals the ADC front 24); on seed 1 it kills the EDP MBT at about tick 46, then it and the ADC MG pin
  EDP's infantry where they stand (ADC MG and MBT: 1,172 of the 1,231 EDP dead). Ablations (both sides take losses / total dead player 0 :
  player 1 / MBT deaths before tick 600):

  | Variant | Both lose | Dead 0 : 1 | MBT dead < 600 |
  | --- | --- | --- | --- |
  | PR #408 (all spawns 250 m back, all move at 40) | 7/40 | 50 : 1,231 | 40 |
  | as #408, MBTs move at 600 | 6/40 | 11 : 1,206 | 0 |
  | no MBTs, infantry at the original lines | 40/40 | 1,270 : 925 | – |
  | infantry original lines, MBTs 250 m back, move at 600, both `edp_mbt` | 40/40 | 998 : 1,097 | 0 |
  | infantry original lines, MBTs 250 m back, move at 600 | 37/40 | 307 : 1,441 | 0 |
  | **this layout (MBTs move at 1,200)** | **40/40** | **1,377 : 1,188** (54 %) | **0** (first 1,011) |
  | same, seeds 41–80 | 40/40 | 1,397 : 1,287 (52 %) | 0 (first 1,106) |
  | MBTs never move (overwatch all game) | 40/40 | 1,367 : 1,106 | 0 |

  The infantry fight is roughly even on its own (row 3), so the layout gives it the first minute. The tanks then join a fight already under way instead of
  deciding it alone. Moving them at 1,800 instead of 1,200 changes nothing measurable (40/40, 54 %); at
  600 the ADC tank still decides it. **Fun first:** on open ground, real tanks would lead or move with the
  infantry; the demo holds them back so the showcase shows both arms. Mirrored forces (one faction both
  sides) also balance it, but drop the two-faction look the Unreal showcase is for.

### 10.8 Tests the sim must pass
Open plain unless said; outcomes off and hp 1,000,000 targets where a test needs survivors (§8.9 terms).
- **T-ATGM-1 (flight time):** a one-member unit armed only with `atgm_command` (test data, as T-VDM-4) placed exactly at (0, 0), stationary `adc_mbt` exactly at (1000, 0), so distance = 1,000.0 m (no squad spread): first
  `Shot` at tick t, its `Hit` (or nothing on a miss) at t + 100, no `Hit` in between. `atgm_light`: t + 143 (`ceil(142.86)`; the test must not use a multi-member team, whose spread changes the distance).
- **T-ATGM-2 (min range):** target at 79 m: no `Shot` from `atgm_command` in 600 ticks; at 80 m: shots.
- **T-ATGM-3 (command loses in smoke):** as T-ATGM-1; on the launch tick a third squad drops discharger smoke
  midway so the line is blocked (opacity ≥ 1) by t + 100: `MissileLost`(guidance), no `Hit`, and the Rng
  state after the tick equals a run where the missile was lost to a dead shooter (no draw). Without the
  smoke: a hit roll happens (isolation).
- **T-ATGM-4 (fire-and-forget through smoke):** 1,000 `atgm_light` launches into a blocked line: lost share
  0.5 ± 0.05; `atgm_command` the same: lost 1.0.
- **T-ATGM-5 (shooter dies in flight):** shooter killed on t + 50: command → `MissileLost`(guidance);
  fire-and-forget → resolves.
- **T-ATGM-6 (warning and reflex):** `adc_mbt` squad with 2 charges, `atgm_command` from 1,000 m:
  `MissileWarning` on t, `SmokeLaunched`(discharger) on t + 20, charges 1, `MissileLost` on t + 100.
  `atgm_light`: no warning, no smoke. From 300 m (impact t + 30): smoke still fires, and the built opacity
  decides: the line is closed at t + 30, so `MissileLost` with no draw (as built; §10.6 "What it does").
  From 200 m (impact t + 20, the salvo's own tick): smoke fires, the line's opacity is still 0, the missile
  resolves.
- **T-ATGM-7 (state):** hash differs with one missile in flight vs none; a snapshot mid-flight round-trips
  to the same final hash; replay determinism.
- **T-SPAWN-1:** a force with `face` east of `at` spawns heading (1, 0); slice forces face their enemy zone
  centre; toy demo player 1 faces (0, −1); reference battle unchanged (armed hash moves only through data).
- **T-DEMO-1:** toy demo, seeds 1–40: no `Shot` before tick 40; at tick 40 the MBT hulls are 1,120 m apart
  (± 2 m spawn jitter, > 900 m); at tick 1,200, before that step runs, each living MBT is still within 2 m
  of its spawn point (no Move reaches it earlier). Measured: no `Shot` before tick 40 in seeds 1–80.
- **T-DEMO-2 (balance, #416):** toy demo, seeds 1–40, 2,400 ticks each, counting dead soldiers per player
  at the end and `Kill` events whose target is an MBT: (a) both players have at least one dead in at least
  30 seeds; (b) player 0's share of all dead over the 40 seeds is between 0.40 and 0.60; (c) no MBT is
  killed before tick 600 in any seed. Measured on the prototype: 40/40; 1,377 / 2,565 = 0.54; first MBT
  kill at tick 1,011. Seed 1 ends 43 : 26 dead (the existing "both sides take losses" test, unchanged, still
  holds). **Mutant:** with PR #408's table (all spawns 250 m back, all Moves at 40), (a) gives 7/40, (b)
  0.04 and (c) fails (40 MBT kills before tick 600, the first at 46), so the test catches the one-sided demo.
Every sim PR re-measures T-AI-12, T-SLICE and the §10.4 table (100 seeds) and reports moved hashes.

### 10.9 Build order
1. **This PR (#367):** §10.1–10.3 data. Merges after PR #366. Moves every `--data` hash (data content).
2. **#382 (`role:lead`):** validator checks for `missiles`: every key a `weapons.csv` id of kind `atgm`;
   `warning_classes` are `unit_classes` keys with `air: false`.
3. **#383 (`role:design`), after 2:** the `missiles` block and its schema (no hash change: unread).
4. **#384 (`role:sim`), after 3:** §10.5, T-ATGM-1 … 5, 7. Built (PR #494).
5. **#385 (`role:sim`), after #384:** §10.6, T-ATGM-6. Built (PR #495).
6. **#386 (`role:sim`, #363):** §10.7 heading, T-SPAWN-1, with `face`, which #383 adds to the scenario schema.
7. **#387 (`role:sim`, PR #408):** §10.7 toy demo layout as revised by #416, T-DEMO-1, T-DEMO-2. Moves
   the demo hash only (and the Unreal `-ContentionBattle` parity hash with it).
8. **#388 (`role:unreal`), after #384/#385:** a missile you can watch fly (launch flash, smoke
   trail, flight from `Shot` to the impact tick), `MissileLost` (missile veers and hits the ground),
   `MissileWarning` (HUD warning on the vehicle card).

### 10.10 Not yet
APS (hard kill); gunner suppression during command flight; loitering munition flight (`loiter_munition`
stays instant); reload/ammunition count; per-unit warners; player toggle for the smoke reflex; ATGMs
choosing a weapon by range (a team with RPG and LT-3 fires each member's own weapon, as built).

---

## 11. Indirect fire against heavy armour (#530; data, built rule)

*The rule is built (`indirect-fire.md` §5.4 with §8.3–8.5 here; `World::blast`). This section says what it
is meant to do to a tank and which data values decide that, and records the data pass of #530.
Background, the measurement that prompted it and the levers tried:
`docs/research/36-indirect-fire-against-armour.md`.*

Design aim: **a mortar rattles a tank; it does not hunt it.** Tanks are killed by tank guns, missiles and
rockets: by something that has to see them and can be seen. A mortar bomb on the roof shakes the crew
every time, sometimes breaks a track or the gun, and seldom kills; the same bomb on an APC or IFV kills
it. So shellfire on a parked tank is a reason to move it, and a way to blunt it while the AT team gets
into place, but not a way to remove it from 8 km away. Realistic in shape (plain HE needs a direct hit,
and an MBT's roof is much thicker than an IFV's), fun first in the numbers (§11.6).

### 11.1 The rule, in order (all built)
For one indirect round landing at I, and one armoured target at distance d (`indirect-fire.md` §5.4):
1. `d ≤ vehicle_hit_m`: **roof hit.** `Hit`, then §8.4 steps 3–6 with facing `top` and `pen = he_pen`:
   `m = he_pen − armour_top`, P from §8.3, `u3` drawn always.
   - No penetration: `Bounce`; the vehicle is **shaken** if the weapon's `damage ≥ shake_min_damage`.
   - Penetration: `pendingDamage += damage`, then the `top` outcome row (`u4`).
2. `vehicle_hit_m < d ≤ inner_m`: **near miss.** No hit, no draw; shaken if `damage ≥ shake_min_damage`.
3. Further: nothing. Vehicles are not suppressed; shaken (half accuracy, double reload, 10 s, §8.5) is
   what shellfire does to them instead.

A tank dies from a roof hit in two ways only: the outcome is `knocked_out` or `brewed_up` (35 % of
penetrations, §8.4), or the hp it has left is at most the bomb's `damage`.

### 11.2 The data values that decide it
| Value | Where | Now | What it decides |
| --- | --- | --- | --- |
| `armour_top` | `units.csv` | MBTs **4** (Bronya **5**); IFVs 2 (the two fire-support variants 1); APCs 1; LTVs and trucks 0 | the margin m, so P(penetration). Read only by this rule and by `top_attack_weapons` (pen 20 and more: P = 1 against every roof) |
| `he_pen` | `weapons.csv` | `mortar_81` 3; `mortar_120` 4; `mortar_120_guided` **4**; howitzers 8; `rocket_122` 5 | the other half of m |
| `damage` | `weapons.csv` | `mortar_81` 6; `mortar_120` 8; `mortar_120_guided` **8** | hp taken by a penetration; shakes on a bounce or near miss when ≥ `shake_min_damage` (6) |
| `vehicle_hit_m` | `combat_rules.json` → `he.weapons` | 81: 2 m; 120s: 3 m | how close counts as on the roof |
| `spread_final_m`, `spread_first_m`, `adjust_rounds` | same | 81: 12 / 50 / 2; 120: 15 / 60 / 2; guided: 4 / 60 / 0 | how often an aimed round is a roof hit (§11.3). The guided bomb's whole advantage is here |
| `mission_rounds`; `rof_per_min` | same; `weapons.csv` | 81: 10 at 15/min; 120: 8 at 10/min; guided: 4 at 4/min | how many chances a mission gets, and how long the tank has to leave |
| `outcomes.top`, `pen_band`, `shake_min_damage`, `shaken.duration_s` | `combat_rules.json` → `vehicle_damage` | 10 / 20 / 15 / 20 / 25 / 10; 3; 6; 10 s | what a penetration does (shared with top-attack missiles, §10.3) |

Bold = changed by #530: every MBT's `armour_top` + 2 (was 2, Bronya 3), and the guided bomb's `he_pen`
6 → 4 and `damage` 9 → 8.

**The two rules of thumb the data must keep** (re-check both when any value above changes; a validator
check is #535):
- **R1: no mortar bomb penetrates an MBT roof better than 1 time in 4.** `max(he_pen of mortars) −
  min(armour_top of MBTs) ≤ 0`. Today 4 − 4 = 0: P = 0.25; against a Bronya 4 − 5: never.
- **R2: no mortar bomb kills a full-hp MBT by hp alone.** `max(damage of mortars) < min(hp of MBTs)`.
  Today 8 < 9. (Before #530 the guided bomb's 9 was the Kordan's 9: every penetration a kill.)

Howitzers and rockets are outside both on purpose: a 152 or 155 mm shell (pen 8, damage 12) penetrates
every roof and kills by hp; a 122 mm rocket (pen 5, damage 8) penetrates an MBT half the time. Neither
can fire on map 01 (`indirect-fire.md` §2); they arrive with off-map support, which gets its own pass.

**Why the guided bomb is the plain bomb.** The GM-120 is a laser-guided HE bomb: "on target from the first
round when someone lases it, a plain mortar round when nobody does" (`indirect-fire.md` §3.3). Guidance
puts the same warhead on the point; it does not make it an anti-armour round. A dedicated top-attack
mortar bomb (shaped charge, seeker) would be a new weapon id listed in `top_attack_weapons`, priced like
a missile; no unit carries one (§11.7).

**Why MBT roofs are 4.** An IFV's roof is 2. A tank's turret roof and engine deck are thicker (research
36 §2, inferred from published layouts, no trial data), and at 2 the data could not tell a tank from an
IFV under shellfire. 4 is the smallest value that puts the 120 mm bomb at the bottom of the penetration
band (m = 0) while a howitzer shell still goes through (m = 4).

### 11.3 Worked examples
Roof-hit chances are for a round aimed exactly at a vehicle that does not move (two triangular draws,
`indirect-fire.md` §3.4; numeric integration, research 36 §3).

1. **Penetration and kill chance of one roof hit** (full hp; kill = P × 0.35 when `damage` < hp, else P):

   | bomb (pen, damage) | Ardent, Kordan (top 4; hp 10, 9) | Bronya (top 5, hp 11) | Warden, Drovna IFV (top 2, hp 8) | Bulwark, Sevrin APC (top 1, hp 6) |
   | --- | --- | --- | --- | --- |
   | `mortar_81` (3, 6) | m −1: P 0, shaken | P 0, shaken | m 1: P 0.5, kill 0.175 | m 2: P 0.75, kill 0.75 |
   | `mortar_120`, `mortar_120_guided` (4, 8) | m 0: P 0.25, kill **0.0875** | m −1: P 0, shaken | m 2: P 0.75, kill 0.75 | m 3: P 1, kill 1 |
   | `howitzer_155` (8, 12) | m 4: P 1, kill 1 | m 3: P 1, kill 1 | P 1, kill 1 | P 1, kill 1 |

   (A 120 mm bomb kills an IFV or APC by hp: 8 ≥ 8 and 8 ≥ 6; the 81 kills an APC by hp, 6 ≥ 6, and
   takes 6 of an IFV's 8, so it kills that only by outcome.)
2. **One guided round at a parked Kordan, observed.** s = 4 m: roof hit 0.921. Penetration 0.25. So per
   round: shaken only 0.691; penetrated 0.230, of which killed 0.081, crippled (`mobility` 15 or
   `firepower` 20 of 100) 0.081, shaken 0.046, no effect 0.023; missed the roof 0.079 (a near miss inside
   5 m still shakes). Before #530: 0.921 killed.
3. **The whole guided mission** (4 rounds, 15 s apart, the Kordan never moves, hp 9). It dies on a kill
   outcome or on its second penetration (8 + 8 ≥ 9). With z = 1 − 0.921 × 0.25 = 0.770 (no penetration)
   and s = 0.921 × 0.25 × 0.65 = 0.150 (penetrated, alive): P(alive) = z⁴ + 4 s z³ = 0.351 + 0.273 = 0.624.
   **Dead: 0.376**, and shaken throughout. A tank that sits through a guided mission dies 3 times in 8;
   one that moves a hull length after the first bomb is missed by the rest (aimed 6 m off: roof hit 0.025).
4. **A plain 120 mission on a parked Ardent**, eight rounds at the ranged-in spread (s = 15 m: roof hit
   0.191, so penetration 0.048 a round): **dead 0.147** by the same sum; expected roof hits 1.5, each one
   10 s of shaken. Before #530 (P 0.75): 0.456.
5. **`mortar_81` on any MBT:** never penetrates (R1); shakes on every roof hit and on every near miss
   within 3 m (damage 6 = `shake_min_damage`).

### 11.4 What the player should see
- A tank under mortar fire is **shaken** (HUD marker, half accuracy, double reload): the cue to move it.
  Mortar fire on an enemy tank is how you blunt it for the AT team.
- Parking an APC or IFV where the enemy's recon team can see it is still fatal.
- The guided section's job is the one in `slice.md` §2: "shell what the side sees", first round on
  target, where the plain 120 needs two ranging rounds. It is not a second AT team.

### 11.5 Measured (main `a8c5b09`, slice, AI vs AI)
`slice.md` §9 command, 36,000 ticks, sets A = seeds 1–600 and B = seeds 601–1,200, 2,400 MBTs. "Before" =
main's data, "after" = this PR's, same binary (simcli of `a8c5b09` with research 36 §5's log patch).
`a8c5b09` has #97 (chassis from data). The levers were ablated one at a time on `bdc6a75`, before #97
(research 36 §4); the same before / after pair on `544c5bc`, also before #97, gave wins 568 / 631 / 1 →
553 / 646 / 1 (47.4 % → 46.1 % of decided) and mortar kills 397 of 1,164 dead MBTs (34.1 %) → 93 of 995
(9.3 %).

| Measure | before, A | before, B | before, A + B | **after, A** | **after, B** | **after, A + B** |
| --- | --- | --- | --- | --- | --- | --- |
| wins ADC / EDP / draw | 278 / 321 / 1 | 269 / 331 / 0 | 547 / 652 / 1 | 276 / 323 / 1 | 264 / 335 / 1 | 540 / 658 / 2 |
| ADC share of decided matches | 46.4 % | 44.8 % | 45.6 % | 46.1 % | 44.1 % | **45.1 %** |
| MBTs dead | 560 | 568 | 1,128 | 470 | 489 | 959 |
| MBT survival, median | 877 s | 880 s | 878 s | 960 s | 958 s | 958 s |
| **MBTs killed by mortars (share of dead)** | 205 (36.6 %) | 196 (34.5 %) | 401 (35.5 %) | 35 (7.4 %) | 53 (10.8 %) | **88 (9.2 %)** |
| of them `mortar_120` / `mortar_120_guided` | 75 / 130 | 81 / 115 | 156 / 245 | 22 / 13 | 39 / 14 | 61 / 27 |
| killed by `cannon_120` / `cannon_125` / `autocannon_30` | 230 / 71 / 37 | 231 / 73 / 46 | 461 / 144 / 83 | 288 / 81 / 44 | 284 / 79 / 50 | 572 / 160 / 94 |
| `atgm_light` (top attack) on MBTs: hits / penetrations / kills | 4 / 4 / 2 | 3 / 3 / 1 | 7 / 7 / 3 | 4 / 4 / 2 | 4 / 4 / 1 | 8 / 8 / 3 |
| killed by `atgm_command` / `at_rocket` / `hmg_127` | 7 / 5 / 3 | 13 / 4 / 4 | 20 / 9 / 7 | 8 / 6 / 6 | 13 / 3 / 6 | 21 / 9 / 12 |
| MBT share of all kills | 15.5 % | 16.0 % | 15.8 % | 16.9 % | 17.2 % | 17.0 % |
| seed 1 | | | EDP on tickets at 21,120, `1534bcb917bb80c9` | | | EDP on tickets at 21,120, `41541b8c5c849905` |

**What mortars still do to MBTs** (A + B). A tick with at least one mortar roof hit on an MBT, by the
outcome applied to the tank that tick:

| | such ticks | shaken only | no effect (penetrated, hp only) | mobility | firepower | knocked out | brewed up |
| --- | --- | --- | --- | --- | --- | --- | --- |
| after: `mortar_120` on the Ardent | 530 | 415 | 12 | 21 | 21 | 54 | 7 |
| after: `mortar_120_guided` on the Kordan | 345 | 289 | 7 | 11 | 11 | 22 | 5 |
| **after: both** | 875 | 704 (80 %) | 19 | 32 | 32 | 76 | 12 |
| before: both | 632 | 128 (20 %) | 25 | 35 | 43 | 364 | 37 |

After #530 a tank is hit on the roof more often than before (875 times against 632 in 1,200 matches,
0.73 a match: it lives to be hit again), is shaken 704 times, crippled 64 times (track or gun) and
killed 88 times. Before, 401 of 632 hits were kills. Near misses that shake without a hit are not in
the table (the log cannot tell them from a tank gun's bounce).

How the rows square with §11.3's 0.0875 a hit, which is for a **full-hp** tank. The plain bomb penetrated
on 133 of its 530 roof hits (25 %, the rule's 0.25) and the guided bomb on 72 of 345 (21 %). "Knocked
out" and "brewed up" are the death fates of §8.5, so they include deaths by hp (a knock-out). Of the
Ardent's 61 deaths, 25 were at full hp 10 (the outcome roll) and 36 on a tank already damaged, 35 of
them with 8 hp or less, where the bomb's 8 damage kills whatever the roll says (§11.1); of the Kordan's
27, 26 were at full hp and 1 at hp 1. "Shaken only" holds the bounces and the penetrations whose outcome
was `shaken`. So the Ardent's 11.5 % a hit is 0.0875 plus second hits on a hull that mortars or guns had
already holed; the Kordan's 7.8 % is the first-hit figure within noise.

**Against the intended level: met.** Target: mortars cause **at most 15 %** of MBT losses in the slice
(tank guns, missiles and rockets the rest), on 1,200 seeds. Measured 9.2 % (88 of 959; 7.4 % and 10.8 %
on the two sets); 35.5 % before. Not over-corrected: 10 % of roof hits still kill and 7 % cripple, and
every one of the 875 at least shakes the crew or takes hp.

**The slice stays inside 40 / 60.** ADC 540 of 1,198 decided (45.1 %; the bound is 480 wins, so 60 above
it), from 547 of 1,199 (45.6 %): 7 wins fewer, under one standard deviation of a 1,200-seed reading
(17 wins). The lower set is 44.1 %. #97 itself took the "before" from 47.4 % (`544c5bc`) to 45.6 %.

**Top-attack missiles are untouched.** `atgm_light` (pen 28) against top 4: m = 24, P = 1 as before:
every hit penetrates, before and after (7 of 7, 8 of 8), and its kills are the same in each set (2 and
1). Set B has one more hit after (4 against 3): the matches themselves differ from the first mortar hit
on. On `544c5bc` hits, penetrations and kills were equal in both sets (3 / 3 / 0 and 12 / 12 / 5).

**Hashes.** Every `--data` reference run moves (`units.csv` and `weapons.csv` are data content); the two
that read no data hold. All 14 of `docs/determinism-runs.md` on `a8c5b09`, home server, seed 1:

| Run | before (main `a8c5b09`) | after |
| --- | --- | --- |
| movement | `b24a0d3b8a47a760` | unchanged |
| armed | `31ecb69ffce19a95` | `237f56c06b2c4709` |
| pathbench | `19d95e23d212954e` | unchanged |
| demo | `057c32e2d42655f0` | `d8b8b45c753914e4` |
| map 01 | `30cb4de9b0054f51` | `34599194aea6e7dd` |
| map 01 battle | `273c9c64dd77109d` | `09b7cbc55f7479f9` |
| hold_wall | `6a77aa0f16d0822d` | `1e38756219823ff9` |
| mortar duel | `093678730b262d57` | `c6d913a13de4a92b` |
| smoke | `f85f22f6ef75dd9b` | `47756ce36d895697` |
| AI vs AI | `c69083c5aa31905f` | `88f198b9b6eb0063` |
| village garrison | `6a23c051358dd41d` | `894084dc802fa3a9` |
| slice | `1534bcb917bb80c9` | `41541b8c5c849905` |
| delegate | `2fa8bb8653edd42f` | `9c6dee70091971ab` |
| breach | `90ff88aab22d7c4d` | `7501e7c02e7b0469` (still `breach dropped 0 placed 1 blasts 1 gaps 1 cells 3`) |

**Tests.** No test changes: `ctest` passes 33 of 33 on this data with simcore of `a8c5b09` (T-HE-8 and
the T-VDM tests use their own test data; T-AI-12, T-DEMO-2 and T-SLICE read `data/` and hold).

### 11.6 Realism against fun
- **Realistic:** plain HE needs a direct hit; a tank's roof resists a mortar bomb that breaks into an
  APC; a hit that does not kill still blinds and stuns (optics, antennas, crew).
- **Fun first:** the roof-hit radius is the whole tank's plan area, where a real kill needs the engine
  deck or a hatch; ranged-in spreads of 15 m and a first-round guided spread of 4 m are tighter than real
  mortars at range; a second penetration always kills (hp is a coarse pool, §8.5).
- **Taste call (for the PO, via the lead):** whether the guided mortar should be a tank killer at all.
  This pass says no: precision HE. If the PO wants ADC to have an indirect anti-armour weapon, it is a
  new top-attack bomb (§11.7), not a bigger number on this one.

### 11.7 Not yet
- **A shelled vehicle moves by itself.** 93 % of mortar roof hits on MBTs land on a tank that has been
  parked for 10 s or more, or cannot move (research 36 §1): the AI never moves a vehicle out of
  shellfire, so "shellfire makes vehicles move" is true only for a human player. Rule for the sim lane:
  #533 (`Post-slice`).
- **The AI's mortar prefers infantry.** 89 % of mortar roof hits on MBTs (research 36 §1) come from
  missions aimed at the tank itself (the AI's mortar picks the contact with the most men, and a vehicle
  counts as one). Rule: #534 (`Post-slice`).
- **A validator check for R1 and R2:** #535 (`role:lead`, `Post-slice`).
- A top-attack guided mortar bomb (seeker, shaped charge, in `top_attack_weapons`); howitzers and rockets
  against armour (off-map support); near misses damaging tracks and optics; airburst.
