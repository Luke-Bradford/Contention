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
| observed | point P is observed by side S when some living ground soldier o of S has `distance(o, P) ≤ eye(o)` (the class's `spot_range_m`, or the unit's own under recon optics, `combat.md` §2.6, #325) and `opacity(cell(o), cell(P)) < 1` (`combat.md` §1.2), except that the cells of the building or prop P is in add no feature opacity (§1.1, #1208). Pinned and broken soldiers still observe. Posture, signature and concealment do **not** apply: you are watching ground, not spotting a man |
| triangular draw `tri(s)` | `(u_a + u_b − 1) × s` with two `rng.unit()` draws `u_a`, `u_b` in that order. Range −s..s, peaked at 0, mean of its absolute value `s / 3`. No trig, no rejection loop, a fixed number of draws |

### 1.1 Seeing the building or prop P is in (#1208, lead ruling 2026-12-20; sim #1212, not built)
**Rule.** Let **F(P)** be the map entry that owns cell(P): the building whose footprint holds cell(P)
(`maps.md` §3, the sim's `buildingAt`), else the polygon prop entry whose cells hold it (`props.md` §2: a
vehicle, shed, pile or bales entry), else none. A cell with a building or prop feature but no map entry
(a grid built by hand in a test) has no owner. Owners come from the map's entries alone, whether or not
the destruction rules are loaded. The observed ray from cell(o) to cell(P) sums `combat.md` §1.2 exactly as today, with one change:

```
an intermediate cell c that F(P) also owns adds no feature term
(F(P) ≠ none; "owns" = the same building, or the same prop entry, not the same type)
```

Everything else on the ray counts as today: the terrain term of every intermediate cell (F(P)'s included),
the smoke term of every cell (`combat.md` §6.6: intermediate cells in full, the two end cells half, F(P)'s
cells included), the weather term `k × L` (`weather.md` §4.1; blast dust is not read, §5.3), the elevated
exemptions (`buildings.md` §7.2), and the feature term of every cell F(P) does not own. The end cells are
never intermediate (`combat.md` §1.1), so cell(P) and cell(o) add no feature term, as today.

**Why.** A building or a shed is opaque (`combat.md` §1.2: opacity 1.0, no peek), so today a cell deeper
than its near row is hidden from every observer on the near side, and a mission aimed at a house's centre
is blind unless someone sees through to that cell. The #713 capture hit this (#1206): a guided mortar aimed
at a garage's centre fired every round at `spread_first_m` (60 m) instead of `spread_final_m` (4 m), with
its watcher 20 m away. **Realistic:** an observer adjusts onto the face he sees, and a lasing spot sits on
the visible wall; seeing the building is seeing where the rounds land. **Fun first:** the rounds go where
the player clicked. The rule keeps P where it was put (no silent move to a visible cell), so the HUD ring
and the impacts stay at the click.

**Where it applies.** The one observed test (§1), so every rule that reads it: a guided round's spread
(§3.3, `n = 0`), an adjusting tube's adjust wait and its count k at impact (§3.3), and the same for smoke
missions (`combat.md` §6.5). Buildings and props alike, both sides, the player's orders and the opponent
AI's (`opponent-ai.md` §7 sends `FireMission` at a contact's `pos`, which can be inside a house; the same
test decides whether that mission is observed, and the AI code does not change).

**Where it does not.** Line of sight for spotting, engaging, hit chance and cover (`combat.md` §1.2, §2,
§3) is unchanged: seeing a house's wall does not let anyone see or shoot the men behind it. The HUD's
observed label is a separate hint (§9, `weather.md` §6) and does not change with this rule.

**Edge cases.**
1. **P on a cell two features claim.** Cannot happen on a loaded map: each cell has one feature by
   precedence, `building > shed > vehicle > pile > bales > wall > hedge > fence` (`props.md` §2.1 rule 3),
   and F(P) is the entry whose feature the cell reads: a building if the cell is in a building footprint,
   else the prop entry (the loader keeps a cell only in the entry whose type wins it). Map rules keep props
   apart (`props.md` §4); if a map still gives one cell to two prop entries of the same type, F(P) is the
   one with the lower entry index (first in the map file), as the sim's per-cell prop table already
   records it.
2. **Adjoining features** (a terrace of houses; a prop against a house only on a hand-built grid, since
   `props.md` §4 keeps props 2 cells clear of everything). Only F(P)'s own cells are exempt. A
   ray that crosses the neighbouring house still adds its 1.0: seeing the end house of a terrace does not
   observe the middle one.
3. **A footprint that is not convex** (an L-shaped farmhouse). Every cell F(P) owns is exempt wherever it
   lies on the ray, so an observer who sees one wing observes a P in the other. One building is one target.
4. **A garrisoned house whose near wall is visible.** An observer outside who sees the near face (nothing
   else on the ray adds up to 1, and `distance(o, P) ≤ eye(o)`) observes any P in that house: mortaring a
   garrison works when the house is watched. A soldier garrisoned in a house observes every P in his own
   house. A soldier garrisoned in house A looking at house B: A's cells on the ray count as today (F(P) is
   B), so A's interior still blocks a ray that crosses it.
5. **Smoke still blinds.** Smoke anywhere on the ray, F(P)'s cells included, counts as today: "smoke the
   enemy's eyes" (`combat.md` §6.5) is unchanged. So does fog (`weather.md` §4).
6. **Peek features and damage.** F(P)'s cells add nothing whatever their `peek` (vehicle, pile, bales) and
   whatever their damage state: the exemption follows ownership, not the cell's current feature. A
   building in any state of `buildings.md` §19, or a prop in any state including `gone`, still owns its
   cells; whatever feature term they would add is dropped, and their terrain term still counts.
7. **P on a hedge, wall or fence.** Hedges, walls and fences are line features and own no cells: F(P) is
   none and nothing changes (a hedge cell within 2 cells of P already adds nothing, by peek; walls and
   fences have opacity 0).
8. **P outside every feature**, including 1 m in front of a wall: F(P) is none, today's rule.

**Worked example (the #713 garage).** Open grid, one shed, `garage_e1` (polygon x 530..536, y 456..460):
its cells are x 265..267, y 228..229. P = (533, 458), cell (266, 229); F(P) = `garage_e1`. Watcher (a
rifleman, eye 400 m) at (533, 435), cell (266, 217), 23 m away. The ray is the column x = 266, intermediate
cells y = 218..228.
- Today: (266, 228) is a shed cell, opacity 1.0, so the ray's opacity is 1.0, not < 1: **blind**, a
  guided round flies at 60 m.
- With §1.1: (266, 228) belongs to `garage_e1` = F(P), so it adds nothing; opacity 0: **observed**, every
  guided round at 4 m.
- A second shed entry with cells x 265..267, y 224 between them: (266, 224) is not F(P), so it adds 1.0:
  **blind**, as today.
- A smoke cloud on (266, 228) whose smoke term on the ray is at least 1: **blind**, as today.

**Measured (design prototype, main `d1b912d`).** A scratch copy of simcore with this rule behind a switch,
everything else as main; with the switch off all 13 simcli reference runs match `docs/determinism-runs.md`.
- **The slice** (`slice.md` §9.15), seeds 1-1,800, AI vs AI: ADC 46.4 % → 46.6 % of decided games (836 →
  838 wins, all decided), 15 hashes and 2 winners change. Few missions aim inside a feature: the AI aims at
  the mean of a contact's spotted men (`opponent-ai.md` §3.2), which is rarely inside a house. Of 141,947
  launches (the run with the rule off), 1,453 had P inside a building or prop (ADC 435 of 45,632, EDP 1,018 of 96,315), and 39 of
  those changed from blind to observed. Slice seed 1 holds (`10cc8d939d4da23d`).
- **The village garrison run** (`simcli --village 2`: EDP's heavy mortar shells three garrisoned buildings
  at their centres): 5 of its 24 launches become observed, the garrison is driven out (men inside at the
  end 14 → 1) and the dead go 7 : 10 → 16 : 20 (ADC : EDP); hash `236829afca125495` → `db38bfc5a242d5c6`.
  This is the rule doing its job: a watched house can be shelled. The other 12 reference runs hold.
- The 908 simcore unit tests all pass with the rule on: #1206's test gives the garage as bare shed cells,
  which own nothing (above), so T-HE-12 gives it as a prop entry. With that one change, #1206's far-row
  watchers (23 m and 17 m) observe P, the guided round's spread is 4 m, not 60, and all 4 rounds of each
  run land inside the 4 m / 2 m box: T-HE-12 (a) passes on the prototype.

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
- **T-HE-12 (seeing the shed P is in, §1.1, #1208):** the #1206 setup (`simcore/tests/test_optics.cpp`: the
  repository data, open 320 × 320 grid, `garage_e1` given to the world as a **prop entry** (its map entry,
  cells from the map loader) and not only as `Feature::Shed` cells: a bare feature cell has no owner and
  stays blind, which is what #1206's test does today,
  `adc_guided_mortar` at (480, 200), rifle squads holding fire). Watcher squad at (533, 435), mission at
  (533, 458), P's cell (266, 229):
  (a) P is observed and `missionSpread` is 4 (`spread_final_m`) on the first launch tick, and all 4
      impacts are within 4 m along and 2 m across the line of fire (the #1206 box check). The same with the
      watcher at (533, 441). This **replaces** #1206's far-row
      assertion (blind, 60 m); its near-row control (P = (533, 457)) stays observed.
  For (b) and (c) the only watcher is **one soldier placed at (533, 435)** (`WorldTestAccess::place`, as
  T-HE-4 places its observer): a squad's wedge spreads its men ±6 m, and a man off the column x = 266 sees
  past a 3-cell blocker. Both are checked on the first launch tick (a 60 m round may damage the second shed
  later in the mission).
  (b) Add a second shed prop entry, polygon x 530..536, y 448..450 (cells x 265..267, y 224): not observed,
      spread 60. Isolation: the same with the second entry removed: observed, spread 4.
  (c) Instead of (b), smoke on cell (266, 228) whose smoke term on the ray is at least 1 (any way the
      test can place it, through the same code as `combat.md` §6.6): not observed. Isolation: no smoke:
      observed, spread 4.
  (d) Direct LOS is unchanged: `sightOpacity` (and spotting) between cells (266, 217) and (266, 229) is
      still ≥ 1 with the garage alone, while (a) holds.
- **T-HE-13 (buildings, adjoining and the count k):** T-HE-4's setup and tables (`test_indirect.cpp`:
  destruction cleared), with **no building damage** (no `building_damage` points, so no cell turns `ruin`:
  a ruin cell has peek and within 2 cells of P would add nothing anyway), and the observer placed at
  (750, 500), cell (375, 250), **not** `test_indirect.cpp`'s (800, 550) (from there the ray runs down
  column x = 400 inside H3 only). P = (800, 500), cell (400, 250) with a building entry H1 (a map building, so `buildingAt`
  returns it) whose footprint is the polygon x 796..806,
  y 496..506 (cells x 398..402, y 248..252): the ray crosses H1's cells (398, 250) and (399, 250).
  (a) `RoundLaunched` ticks and `missionSpread` before each launch are T-HE-4's observed timeline exactly
      (160, 322, 484, 564, …; 50, 31, 12, 12, …): k counts impacts inside H1.
  (b) Split the footprint into two adjoining buildings, H2 = x 796..800 (cells x 398..399) and H3 = x
      800..806 (cells x 400..402), same y; P stays in H3. H2's cells add 1.0 each: T-HE-4's no-observer
      timeline (160, 240, …, 880, all s = 50). Isolation: P at (798, 500), cell (399, 250) in H2: the
      intermediate H2 cell (398, 250) is exempt, observed timeline again.
  (c) The same as (a), but the only observer is an infantryman seated in a slot of H1 at tick 0 by test
      access (any slot cell of H1, before the `FireMission`), in place of the one at (750, 500): observed
      timeline.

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

**S-OBS, #1212 (§1.1, designed in #1208):** the observed check skips F(P)'s feature term. Tests T-HE-12, T-HE-13. Moves the
village garrison reference run (§1.1 "Measured"); no new state.

Unreal (`role:unreal`), after S1: order bar button, `T` key, cursor, range rings, mission marker, card
labels, launch flash, incoming whistle and ring, impact effects and decal, shellfire toast (§9).

Design follow-up (this lane, after S1): add a mortar section per side to map 01's `scenario_demo.json`
so the grey-box battle has indirect fire.
