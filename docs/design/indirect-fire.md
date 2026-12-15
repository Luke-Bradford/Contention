# HE and indirect fire: mortars, artillery, grenade launchers (v1: #180 designed)

*Rules for weapons of kind `he` (`data/weapons.csv`) and for big tank guns firing HE at soft targets.
Today the sim skips kind `he` entirely (`isDirectFire` in `simcore/src/world.cpp`; `combat.md`
"Which weapons fire directly"). Numbers: `data/combat_rules.json` → `he` (schema
`data/schema/combat_rules.schema.json`). Background, sources and why each number:
`docs/research/18-indirect-fire.md`. Nothing here is built yet; the sim and Unreal issues are in §12.*

Design aim: **HE digs infantry out of cover, and the player feels it coming.** A mortar section is the
answer to a squad behind a wall: walls help against blast only on the side the round lands, and a
squad that stays put under a ranging mortar gets bracketed and pinned. But mortars are slow (set-up,
ranging, time of flight), need somebody to watch the target to be accurate, and rounds land where
the target *was*: moving out of the beaten zone is the counter. Realistic in shape (bracketing,
observed vs unobserved fire, lying flat saves lives), fun first in the times (shorter than real; each
bent number says so).

## 1. Terms
| Term | Meaning |
| --- | --- |
| tick | 1/20 s; "N s" in data means `round(N × 20)` ticks (`combat.md` Terms) |
| HE weapon | a weapon id that is a key of `he.weapons`. Its `delivery` is `indirect`, `direct` or `direct_soft` |
| indirect squad | a squad whose leader's weapon (the unit's first weapon) has `delivery: indirect`. Its leader is the **tube**; the other members are crew and never fire (§3.5) |
| mission point P | the ground point a fire mission is aimed at (world metres) |
| impact point I | where one round actually lands: P plus scatter (§4) |
| round | one indirect projectile in flight: sim state from launch to impact (§3.6) |
| soft target | a living ground soldier whose class has `uses_cover: true` (infantry, engineers; generic soldiers) |
| armoured target | a living soldier whose class is a key of `vehicle_damage.crew` (`vehicles.md` §8.1) |
| observed | point P is observed by side S when some living ground soldier o of S has `distance(o, P) ≤ eye(o)` (the class's `spot_range_m`, or the unit's own under recon optics, `combat.md` §2.6, #325) and `opacity(cell(o), cell(P)) < 1` (`combat.md` §1.2). Pinned and broken soldiers still observe. Posture, signature and concealment do **not** apply: you are watching ground, not spotting a man |
| triangular draw `tri(s)` | `(u_a + u_b − 1) × s` with two `rng.unit()` draws `u_a`, `u_b` in that order. Range −s..s, peaked at 0, mean of its absolute value `s / 3`. No trig, no rejection loop, a fixed number of draws |

## 2. Data: `combat_rules.json` → `he`
Shared numbers:

| Key | Value | Meaning |
| --- | --- | --- |
| `deflection_ratio` | 0.5 | scatter across the line of fire is this × the scatter along it (rounds fall long and short more than left and right) |
| `reuse_radius_m` | 50 | a new mission within this distance of the squad's ranging point keeps its ranging (§3.3, "shift fire") |
| `short_crew.min_crew` | 2 | an indirect squad with fewer living members than this... |
| `short_crew.cooldown_mult` | 2 | ...fires this many times slower |
| `posture_exposure` | moving 1.0, halted 0.6, pinned 0.35 | §5.2 |
| `cover_exposure` | none 1.0, light 0.85, heavy 0.4 | §5.2 |
| `not_yet` | `[]` | kind-`he` weapons with no rules yet; a soldier who carries one keeps not firing it. Empty since #448: `breach_charge` was its one entry until placed charges were built (`engineers.md`, #326) |

Per weapon (`he.weapons.<id>`). Indirect:

| Weapon | `min_range_m` | `setup_s` | `tof_base_s` | `tof_per_km_s` | `spread_first_m` | `spread_final_m` | `adjust_rounds` | `mission_rounds` | `inner_m` | `outer_m` | `supp_radius_m` | `vehicle_hit_m` |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `mortar_81` | 80 | 8 | 6 | 3 | 50 | 12 | 2 | 10 | 3 | 18 | 35 | 2 |
| `mortar_120` | 200 | 15 | 7 | 3 | 60 | 15 | 2 | 8 | 5 | 28 | 50 | 3 |
| `mortar_120_guided` | 200 | 15 | 7 | 3 | 60 | 4 | 0 | 4 | 5 | 28 | 50 | 3 |
| `howitzer_152` | 1500 | 30 | 10 | 2 | 100 | 25 | 2 | 6 | 8 | 40 | 70 | 4 |
| `howitzer_155` | 1500 | 30 | 10 | 2 | 100 | 25 | 2 | 6 | 8 | 40 | 70 | 4 |
| `rocket_122` | 3000 | 30 | 12 | 2 | 150 | 60 | 1 | 12 | 5 | 30 | 55 | 3 |

Direct (`direct`: fires like a gun at a picked target, every target; `direct_soft`: a `cannon` that fires
HE only at soft targets and keeps the built armour-piercing shot against armoured ones):

| Weapon | `delivery` | `spread_near_m` | `spread_far_m` | `inner_m` | `outer_m` | `supp_radius_m` | `vehicle_hit_m` |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `agl_40` | direct | 2 | 15 | 1 | 6 | 12 | 0.5 |
| `cannon_105`, `cannon_120`, `cannon_125` | direct_soft | 1 | 6 | 3 | 15 | 30 | 1 |

Everything else comes from `weapons.csv` as it is: `range_m` (max range), `rof_per_min`, `suppression`,
`he_pen`, `damage`. The `acc_short` / `acc_long` columns are **not** used by HE delivery (the scatter
replaces the hit roll); for `direct_soft` cannons they still drive the armour-piercing shot.

- Autocannons (`autocannon_*`) stay plain direct fire: their HE is in their numbers already.
- **Which units this touches today:** mortar sections (all six factions), artillery and rocket units, and
  every MBT (its main gun). `agl_40` is the second weapon of `iof_apc`, which only fires its first weapon
  (`combat.md` "Units in the world"), so it changes nothing until vehicles fire several weapons; its rules
  are here so that day needs no design.
- **Map 01 is too small for artillery** (1,024 m, diagonal 1,448 m < `howitzer` min range 1,500 m): on
  it, howitzers and rockets can never fire. Off-map fire support is §11. Realism: real tube artillery
  fires from kilometres behind the line; parking it in a 1 km fight is the thing the min range stops.

## 3. Indirect fire (mortars, howitzers, rockets)

### 3.1 The order: `FireMission`
New command `FireMission` (squad, `target` = P, `shell`: HE by default; smoke shells are `combat.md` §6.5, #181). Unreal: `T` arms it, the next left click on ground sends
it (§9). Checked in step 1 of the tick (`orders.md` §7), after the ownership check and the broken filter;
each refusal emits `OrderDropped` (squad, `FireMission`):
1. the squad is broken: dropped (`orders.md` §6.2 rule B: it is not steering the run);
2. the squad is not an indirect squad (§1): dropped;
3. P is outside the map, or `distance(tube, P)` is `< min_range_m` or `> range_m`: dropped. Both bounds
   inclusive (exactly 80 m is fine for an 81).

Accepted: the squad **halts** exactly as for `Stop` (`moving` false; it takes cover, `formations.md`
§11.2 reason 2), `missionActive` = true, `missionPoint` = P, `roundsLeft` = `mission_rounds`, and
ranging (§3.3) is kept or reset. A new `FireMission` replaces a running one. Fire modes (`orders.md` §4)
do not apply to indirect fire: a mission is an explicit order, so `HoldFire` does not block it.

**Ending a mission.** `Stop` ends it (ranging kept). `Move` or `FallBack` ends it and **resets** ranging
(the tube moved). Breaking (`combat.md` §4.4) ends it and resets ranging. The last round launched ends it
(`FireMissionComplete` event, ranging kept). Rounds already in flight always land.

**Face** (`orders.md` §5) does **not** end a mission, and ranging is kept (the tube turns, it does not
move). While the squad re-slots (`moving` true) the tube does not launch; the end of the turn is a
halt, so it restarts set-up (§3.2). Turning a mortar squad costs one set-up, not the mission. (#186)

### 3.2 Set-up and rate of fire
- `setUpTick`: the tick the squad last went from **moving to halted** (arrival, including the end of a
  `Face`; `Stop` or `FireMission` given to a moving squad; `MoveFailed`; rallying), or its spawn tick.
  Only a real transition counts: `Stop` or a new `FireMission` to a squad already halted does **not**
  restart it, so shifting fire needs no new set-up (only the adjust wait of §3.3). Taking-cover steps
  (`formations.md` §11) do not reset it. (#186) **Designed change (#912, `arcs.md` §6, not built):** a
  `FireMission` whose bearing lies outside the mortar's laid sector (`arcs.mortars` → `lay_half_deg`) re-lays
  the tube and does restart it.
- The tube does not launch while the squad is `moving` (a `Face` re-slot included).
- The tube may launch when: the mission is active, `tick ≥ setUpTick + round(setup_s × 20)`, the tube's
  cooldown is 0 (built cooldown, step 3), and the **adjust wait** (§3.3) does not hold it.
- After a launch, the next launch is no earlier than `max(1, round(1200 / rof_per_min × m))` ticks later
  (the same interval as built direct fire, `combat.md` §4.5), with `m` = the
  tube's suppression `cooldown_mult` (`combat.md` §4.3: pinned 2) × `short_crew.cooldown_mult` if the
  squad has fewer than `min_crew` living members. (`mortar_81`: 15/min → 80 ticks, 4 s.)
- If the tube dies, leader succession (built, `formations.md` §3.5) makes the next member the tube.
  Mission, ranging and `setUpTick` belong to the squad and carry on.

### 3.3 Ranging (bracketing)
The squad keeps a **ranging point** R and a count **k** of observed impacts on it.
- On an accepted `FireMission` at P: if the squad has a ranging point and `distance(R, P) ≤
  reuse_radius_m`, keep k and set R = P ("shift fire"). Else R = P and k = 0. Reset (§3.1) clears R and k.
- **Spread** of the next launch, with `n = adjust_rounds`:
  ```
  n ≥ 1:  s = spread_first_m − (spread_first_m − spread_final_m) × min(k, n) / n
  n = 0:  s = spread_final_m  if P is observed by the squad's side at the launch tick, else spread_first_m
  ```
  (`n = 0` is the guided mortar: on target from the first round when someone lases it, a plain mortar
  round when nobody does.)
- **Counting:** when a round lands (§3.6) and its `rangingPoint` equals the squad's current R, and R is
  observed by the squad's side at that tick (state at the start of the tick), k += 1.
- **Adjust wait:** while `k < n` and P is observed at the launch tick and a round of this squad is in
  flight, the tube waits. Observed adjustment is one round at a time, each watched before the next; this
  is the real bracketing procedure. **Unobserved fire never waits and never improves:** every round has
  spread `spread_first_m`. You can shell a wood you suspect; you will not hit much.

### 3.4 Launch (RNG order is part of determinism)
For an indirect squad allowed to launch (§3.2), in squad index order, in step 5c (§8):
1. `u = normalise(P − tube)`, `v = (−u.y, u.x)`. (`distance(tube, P) ≥ min_range_m > 0`, so no divide by 0.)
2. Four draws: `a = tri(s)` (`u_a`, `u_b`), then `b = tri(s × deflection_ratio)` (`u_c`, `u_d`).
3. `I = P + a·u + b·v`, clamped into the map like the fall-back point (`combat.md` §4.4: edge cell centres).
4. `landTick = tick + max(1, round((tof_base_s + tof_per_km_s × distance(tube, P) / 1000) × 20))`.
5. Store the round (§3.6), `roundsLeft −= 1`, set the tube's cooldown (§3.2), record the tube's
   **last shot tick** (so firing reveals it: `combat.md` §2.1 posture `firing`), emit `RoundLaunched`
   (squad, tube, weapon, P). If `roundsLeft` = 0: mission ends, emit `FireMissionComplete` (squad).

### 3.5 Who fires
Only the tube fires. Crew members of an indirect squad never pick direct-fire targets (they carry the
mortar by the built spawn rule, and `he` weapons are never direct fire). They spot, take cover, suppress
and die as normal infantry. **Fun first:** one tube per section keeps a mortar section one thing to order;
a real section has two or three tubes.

### 3.6 Rounds in flight (sim state)
A list in launch order. Each round: `id` (from a world counter, +1 per launch), `owner`, `squad`,
`firer` (soldier index of the tube at launch), `weapon`, `I`, `landTick`, `rangingPoint` (the squad's R
at launch). In step 5b of every tick, every round with `landTick == tick` lands, in list order: blast at I
(§5), ranging count (§3.3), emit `Impact` (firer, weapon, I, indirect = true), remove it. A round lands
even if its squad is dead by then; `firer` is still the killer for `Kill` events (kill credit, as built).

## 4. Direct HE (grenade launchers, tank HE)
A shooter whose weapon has `delivery: direct`, or `direct_soft` against a **soft** target, picks its target
exactly as built (`combat.md` §2.3, fire modes `orders.md` §4), and fires on its built cooldown. The shot
replaces the built hit roll, block roll and damage step:
1. `d = distance(S, T)`, `u = (T − S) / d`, `v = (−u.y, u.x)`.
2. `s = (spread_near_m + (spread_far_m − spread_near_m) × d / range_m) / acc_mult`, where `acc_mult` is the
   shooter's suppression `acc_mult` (`combat.md` §4.3; 1 for vehicles) × `vehicle_damage.shaken.acc_mult` if
   the shooter is shaken (`vehicles.md` §8.5).
3. Four draws: `a = tri(s)`, `b = tri(s × deflection_ratio)`. `I = T + a·u + b·v`, clamped into the map.
4. Emit `Shot` (as built) and `Impact` (S, weapon, I, indirect = false). Blast at I now (§5), in shooter
   index order with the other shots of the tick; effects are pending until the apply step as built.

`direct_soft` against an armoured target: the built armour-piercing shot (`combat.md` §3.3, `vehicles.md`
§8.4), unchanged. No blast. (A tank loads HE for infantry and AP for tanks: the crew's choice, made for them.)

Direct HE gives **no** built "fired at" or near-miss suppression (`combat.md` §4.1 rules 1–2); its
suppression is the blast's (§5.3).

## 5. Blast (one impact at I; the same for every delivery)
Positions are those at the start of the tick (like shots). Victims are every **living ground** soldier,
**either side** (friendly fire is real: keep your squads out of the beaten zone), in soldier index order.
`d = distance(soldier, I)`.

### 5.1 Falloff
```
f(d) = 1                                   if d ≤ inner_m
     = (outer_m − d) / (outer_m − inner_m)  if inner_m < d < outer_m
     = 0                                   if d ≥ outer_m
```

### 5.2 Soft targets
For a soft target with `d < outer_m`:
```
p = f(d) × posture_exposure[posture] × cover_exposure[cover class of it vs cell(I)]
```
- posture, first that applies: `pinned` (its suppression state is pinned: flat on the ground), `moving`
  (it moved during the previous tick, built flag), else `halted`.
- cover class: `coverAgainst(cell(soldier), cell(I))` exactly as built (`combat.md` §3.1, directional: a
  wall between the man and the burst counts; a wall behind him does not). If I is in the soldier's own
  cell, the ray has no cells and only its own cell's terrain counts.
- **One draw** `rng.unit()` for every such soldier (even when p is small): hit if `< p`. A hit is
  `pendingDamage += damage`, `lastHitBy = firer`, emit `Hit` (firer, victim, weapon). With infantry hp 1,
  a hit is a casualty.

**Realism vs fun:** lying flat cuts the risk to about a third (WWII field manuals: standing 1, lying 1/3;
research §3), hence `pinned` 0.35. `halted` 0.6 is a crouch/kneel: a halted squad is lower than a walking
one. A wall stops fragments from its side (0.4); hedges and woods stop few (0.85). Garrisoned soldiers use `buildings.md` §8 instead (#201). **Apart from garrisons, no overhead cover
exists in M1**: building cells are impassable and there are no trenches; a round on a building cell bursts
there like anywhere else (walls of that building still shield men beside it, by the cover rule).

### 5.3 Suppression
Every living **suppressible** soldier with `d < supp_radius_m` gains, with the tick's other gains
(`combat.md` §4.1):
```
points = weapon.suppression × (1 − d / supp_radius_m) × cover(it vs cell(I)).supp_mult
```
`lastThreat` = **I** for indirect rounds (you run from the shells, and take cover against them), the
**shooter's position** for direct HE (you saw the tank). Impacts resolve after all shots of the tick
(§8), so an impact that gives points sets `lastThreat` over a shot of the same tick. Casualty suppression
(`combat.md` §4.1 rule 3) applies to blast deaths as built.

### 5.4 Armoured targets
- `d ≤ vehicle_hit_m`: a **direct hit on the roof**. Emit `Hit`, then `vehicles.md` §8.4 steps 3–6 with
  facing = `top` and `pen = weapon.he_pen` (not `max(ke_pen, he_pen)`: HE has no kinetic penetrator):
  draw `u3`, and `u4` if it penetrates; bounce shakes if `damage ≥ shake_min_damage`.
- `vehicle_hit_m < d ≤ inner_m`: no hit, no draw; if `damage ≥ shake_min_damage`, mark the vehicle
  **shaken** for this tick (applied in `vehicles.md` §8.5, emits `VehicleDamaged` (j, shaken)).
- Further away: nothing. Vehicles are not suppressed (`combat.md` §4).

`vehicles.md` §8.2's "Artillery hitting the roof comes with indirect fire" is this rule. **Realism:**
artillery kills tanks with near-direct hits only; an 81 mm round (pen 3) never penetrates an MBT roof
(top 4 since #530; it was 2, and half the hits went through), a 120 mm bomb (pen 4) one time in four, a
155 (pen 8) always; anywhere close it rattles the crew. What shellfire is meant to do to a tank, the
data values that decide it and the measured result: `vehicles.md` §11.

## 6. Worked examples
### 6.1 Blast on a soft target (`mortar_81`: inner 3, outer 18, suppression 20, supp radius 35)
A rifleman 6 m from I: `f = (18 − 6) / 15 = 0.8`.
- halted in the open: `p = 0.8 × 0.6 × 1.0 = 0.48`; pinned: `0.8 × 0.35 = 0.28`; walking: `0.8`.
- halted, wall between him and I: `0.8 × 0.6 × 0.4 = 0.192`; the same wall on his far side: 0.48.
- suppression, open: `20 × (1 − 6/35) = 16.57`; behind the wall: `× 0.5 = 8.29`.

### 6.2 A round into a column
Nine men walking in a column 5 m apart along y = 0 (x = 0, 5, …, 40); a round lands at (20, 1), 1 m off the
5th man. Distances: 1; √26 = 5.099 (×2); √101 = 10.05 (×2); √226 = 15.03 (×2); √401 = 20.02 (×2).

| d | f(d) | p walking | p halted | p pinned | suppression |
| --- | --- | --- | --- | --- | --- |
| 1 | 1 | 1 | 0.6 | 0.35 | 19.43 |
| 5.099 | 0.8601 | 0.8601 | 0.5160 | 0.3010 | 17.09 |
| 10.05 | 0.5300 | 0.5300 | 0.3180 | 0.1855 | 14.26 |
| 15.03 | 0.1980 | 0.1980 | 0.1188 | 0.0693 | 11.41 |
| 20.02 | 0 | 0 | 0 | 0 | 8.56 |

Expected casualties: walking **4.18**, halted **2.51**, pinned **1.46** (sum p over all nine). Every man
gains 8.6–19.4 points: three such rounds suppress the whole squad. Lesson the player learns: don't walk
in a column under mortar fire; get down; get out.

### 6.3 A mission, tick by tick (`mortar_81`, observed)
Mortar squad halts at tick 0, tube at (100, 500) m; friendly observer 50 m from P = (800, 500) m, open
ground. `distance` = 700 m. Ready at tick 160 (8 s). Time of flight `round((6 + 3 × 0.7) × 20)` = 162
ticks. Cooldown 80.

| Round | Launch tick | k at launch | spread s | Lands | Why it waits |
| --- | --- | --- | --- | --- | --- |
| 1 | 160 | 0 | 50 | 322 | set-up |
| 2 | 322 | 1 | 31 | 484 | adjust wait: round 1 in flight until 322 (impacts, step 5b, come before launches, 5c) |
| 3 | 484 | 2 | 12 | 646 | adjust wait for round 2 |
| 4–10 | 564, 644, 724, 804, 884, 964, 1044 | 2 | 12 | +162 each | cooldown only: fire for effect |

`FireMissionComplete` at tick 1044; the last round lands at 1206. First fire-for-effect round lands 32.3 s
after the halt. **Fun first:** a real 81 mm adjust-fire mission takes minutes; this is about half a minute.

Same mission, **no observer**: launches at 160, 240, 320, …, 880 (every 80 ticks), all with s = 50, no
waits. Faster, and much less accurate.

### 6.4 Direct HE: MBT `cannon_120` (range 3,000 m) at a rifleman 600 m away, calm
`s = 1 + (6 − 1) × 600/3000 = 2 m`: I within 2 m along the line of fire and 1 m across. The man is within
inner 3 m: halted in the open `p = 0.6`. A mate 5 m from I: `f = (15 − 5)/12 = 0.833`, `p = 0.5`.
Suppression 9 × (1 − d/30) to everyone within 30 m.

## 7. New state, events, commands
- **Command:** `CommandType::FireMission = 7` (append only), uses the existing `target`; `shell` (HE / Smoke) is added by `combat.md` §6.5 (#181).
- **Squad:** `missionActive`, `missionPoint`, `roundsLeft`, `hasRanging`, `rangingPoint`, `rangedCount` (k),
  `setUpTick`.
- **World:** the rounds-in-flight list (§3.6) and the next round id.
- All in `World::stateHash()`. The `he` block joins `DataTables::contentHash()` once the sim reads it.
- **Events** (output only, never read by the sim, not hashed): `RoundLaunched` (squad, tube, weapon, P),
  `Impact` (firer, weapon, I, indirect flag), `FireMissionComplete` (squad); blast victims reuse `Hit`,
  `Kill`, and `vehicles.md` §8's `Penetration`, `Bounce`, `VehicleDamaged`. `OrderDropped` for refused
  missions.
- **Read API for the HUD** (`hud.md` §10 style, const): the squad mission fields above; `missionSpread(q)`
  = the s the next launch would use (§3.3); `roundsInFlight()` (owner, weapon, I, landTick).

## 8. Order of a tick (adds to `combat.md` §5 and `orders.md` §7)
1. Commands: `FireMission` validity (§3.1).
2. Spotting. 3. Cooldowns (the tube's too).
4. Targets (direct fire, including `direct` / `direct_soft`).
5. a. **Shots** in shooter index order; direct HE resolves its blast here (§4).
   b. **Impacts**: rounds with `landTick == tick`, in list order (§3.6).
   c. **Launches**: indirect squads in squad index order (§3.4).
6. Apply damage, suppression (including blast), casualty suppression, vehicle outcomes.
7. Decay, states, broken/rallied (a squad that breaks here ends its mission, §3.1).
8. Movement.

## 9. What the player sees (adds to `hud.md`)
- **Order bar** row 1 gets `FIRE MISSION` (T), shown only when the selection has an indirect squad. `T` or
  the button arms it; the next left click on ground sends `FireMission` to every selected indirect squad
  (others ignore it; no flash for them). Esc or right click cancels. `T` joins the order-key `Validate()`.
- **Cursor while armed:** a reticle; while the cursor is inside every selected indirect squad's range
  band it is white, otherwise red with `OUT OF RANGE` (a hint only: the sim decides, an out-of-range
  click gets the `OrderDropped` flash). The selected squads' min and max range rings are drawn on the
  ground while armed.
- **Own mission marker:** a dashed circle at P of radius `missionSpread(q)` in the squad's faction colour
  (it shrinks as the mission ranges in), and the card's order label (`hud.md` §5.3): `Setting up` (before
  ready), `Ranging 1/2` (k < n, observed), `Firing 7 left`, `Firing blind 7 left` (P not observed), `Holding`
  after `FireMissionComplete`. A thin line from the squad to P while selected.
- **Launch:** muzzle flash and thump at the tube on `RoundLaunched` if the tube is own or spotted
  (`hud.md` §8.1: unspotted enemy tubes show nothing).
- **Incoming:** an enemy round in `roundsInFlight()` whose I is within its `supp_radius_m` of any own
  soldier gets, for its last **40 steps (2 s)**, an incoming whistle sound at I and a faint pulsing ring of
  radius `outer_m` at I. Own rounds always show their ring for the last 40 steps. **Fun first:** you hear a
  shell for a second or two; the ring makes "get out of there" readable. Rounds landing far from own men
  show nothing until impact (no leak of enemy fire plans).
- **Impact:** explosion, dust and a crater decal at I on `Impact` (decals cosmetic, capped by the
  presentation). **Toast** (`hud.md` §9.2): `Rifle Squad 2 under shellfire` (yellow) when an `Impact` with
  indirect = true lands within `supp_radius_m` of a member, first time or after 600 steps without one;
  it replaces that squad's `under fire` toast for that event.
- **Not shown:** where an unseen enemy mortar is (counter-battery radar is §11).

## 10. Tests the sim must pass (T-HE)
Open grid 512 × 512 cells (1,024 m) unless stated. "Soldier" = infantry with 1,000 hp unless stated, so
hits do not kill. Where a test needs a round to land at an exact point, the sim lane adds a test-only way
to resolve one impact of weapon W at I for firer F (any form; it must use the same code as §3.6). Ticks
allow ± 1 for float accumulation; rates use 20,000 trials and the tolerance given.

- **T-HE-1 (falloff and exposure, exact):** `mortar_81`: p = 1 at d = 0 and d = 3; 0.8 at d = 6 (moving);
  0.48 halted; 0.28 pinned; 0.192 halted with a wall cell between soldier and I (soldier (100, 100), wall
  (101, 100), I at the centre of cell (103, 100), 6 m away); 0.48 with the wall at (99, 100) instead; 0 at d = 18 and d = 20.
  Each within 1e-5.
- **T-HE-2 (blast rate):** one halted soldier, 20,000 impacts at d = 6 in the open: `Hit` / impacts =
  0.48 ± 0.01. Exactly one RNG draw per soldier within `outer_m` per impact: a second soldier at d = 30
  (outside 18) does not change the first soldier's hit sequence for the same seed.
- **T-HE-3 (scatter):** 20,000 launches at a fixed P with s = 50 (k = 0, unobserved), tube due west of P:
  every `|a| ≤ 50` along x and `|b| ≤ 25` along y; mean of a within 0 ± 1; mean `|a|` = 16.67 ± 0.5; mean
  `|b|` = 8.33 ± 0.3. Launch draws exactly four `rng.unit()` values.
- **T-HE-4 (mission timeline):** §6.3 exactly: `RoundLaunched` ticks 160, 322, 484, 564, 644, 724, 804, 884,
  964, 1044; `missionSpread` before each launch 50, 31, 12, 12, …; `Impact` ticks each launch + 162;
  `FireMissionComplete` at 1044. No observer: launches 160, 240, …, 880, all at s = 50.
- **T-HE-5 (validity):** `mortar_81` squad at (100, 500) m: P at 79 m → `OrderDropped`; at 80 m → accepted;
  P outside the map → dropped; a rifle squad's `FireMission` → dropped; a broken mortar squad's → dropped.
  An accepted mission halts a moving squad the same tick.
- **T-HE-6 (shift fire and resets):** after §6.3 completes (k = 2), a new mission 30 m from P launches
  its first round with s = 12 and no adjust wait, on the first tick its cooldown allows (no new set-up:
  the squad was already halted; same after a `Stop` to the halted squad); one 60 m away starts with s = 50 and waits. After a
  `Move`, a mission at the old P starts at s = 50. `Stop` mid-mission: no further `RoundLaunched`; the
  rounds already in flight still produce their `Impact`. `Face` mid-mission (§3.1): the mission stays
  active, no `RoundLaunched` while `moving`, and the next launch is no earlier than the halt tick +
  `round(setup_s × 20)`.
- **T-HE-7 (suppression):** §6.2's column, all halted, one impact at (20, 1): suppression values 19.43,
  17.09, 14.26, 11.41, 8.56 at the five distances (± 0.01, by symmetry the pairs equal); every member's
  `lastThreat` = I. Same with a direct-HE shot: `lastThreat` = the shooter.
- **T-HE-8 (vehicles):** a tank of the test's own data (top armour 2; the real MBTs are 4 since #530,
  `vehicles.md` §11) at I: over 20,000 impacts of `mortar_81` (he_pen 3, m = 1), `Penetration` / `Hit` =
  0.5 ± 0.01. MBT 2.5 m from I: no `Hit`, `VehicleDamaged`
  (shaken) every impact. 4 m: nothing.
- **T-HE-9 (direct HE):** MBT with `cannon_120` and an enemy soldier 600 m east, calm: every `Impact` is
  within 2 m (x) and 1 m (y) of the soldier; `Shot` and `Impact` per shot; no `CoverHit`. The same MBT
  against an enemy MBT: built AP path (`Hit`/`Penetration`/`Bounce`), no `Impact`.
- **T-HE-10 (friendly fire, firing reveals):** a round landing among the firer's own squad hurts it. An
  enemy infantry observer 500 m from the tube in the open does not spot it before it fires (stationary
  R = 400 × 0.6 = 240 m) and spots it at the first spotting tick after its first launch (firing R = 800 m).
- **T-HE-11 (determinism):** a scenario with a mortar section on each side, each firing a mission at the
  other's rifle squads, gives the same hash on two runs and on Linux and Windows (the existing CI compare).

## 11. Not in M1
Off-map artillery and air support (call-ins on a timer; the only way artillery fits map 01), counter-battery
fire and radar, illumination rounds (smoke rounds: `combat.md` §6.5, #181), ammunition and resupply (rounds are **unlimited**: a
mission's `mission_rounds` is a sheaf, not a magazine), the player choosing the number of rounds or a
sheaf shape (linear, open), airburst, tree bursts in woods (they would make forest *worse* than open under
shellfire), trenches, foxholes and overhead cover, building damage (HE against garrisons: `buildings.md` §8, #201), craters as
terrain, mortars firing from carriers, mortars firing at will at spotted targets without an order, breaching
charges (demolition), under-barrel grenade launchers (no unit carries one), vehicles firing their second
weapon (`agl_40`).

## 12. Build order
Sim (`role:sim`), after the validator (lead):
1. **S1 blast + indirect missions:** load `he`; `FireMission`; set-up, ranging, launch, rounds in flight,
   impacts; blast (§5) for soft and armoured targets; events; read API. Tests T-HE-1 to 8, 10, 11. Needs
   vehicle damage by facing (`vehicles.md` §8) for §5.4; until that lands, §5.4 uses the built armour step
   against `armour_top` and the shaken mark waits for it (note it in the PR). Reference hashes change once
   (new state and the `he` block in the hashes); behaviour does not: no reference run sends `FireMission`,
   and the MBTs' `direct_soft` is S2.
2. **S2 direct HE:** `direct` and `direct_soft` (§4). Test T-HE-9. Changes the demo and armed hashes (MBTs
   fire HE at infantry).

Unreal (`role:unreal`), after S1: order bar button, `T` key, cursor, range rings, mission marker, card
labels, launch flash, incoming whistle and ring, impact effects and decal, shellfire toast (§9).

Design follow-up (this lane, after S1): add a mortar section per side to map 01's `scenario_demo.json`
so the grey-box battle has indirect fire.
