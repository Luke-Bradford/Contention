# Firing arcs: gun traverse, crew-weapon arcs, set-up and mortar lay (v1: #912 designed; sim and Unreal issues in §12)

*Infantry watch all round; vehicles, machine-gun teams, anti-tank teams and mortars are **directed**: the way the
player faces them decides what they can hit at once, and anything else costs time. A vehicle's gun swings to its
target at a fixed rate; a machine-gun or missile team fires only inside an arc around its facing, needs a few
seconds to set up after it halts and to pack up before it moves; a mortar fires inside a laid sector and re-lays
for anything outside it. Numbers live in `data/combat_rules.json` → `arcs` (§2). Research, real values and their
sources: `docs/research/47-firing-arcs.md`. Designed here, not built: §12 lists the issues that build it.*

Design aim: **facing is a decision, not decoration.** Today `Face` only shapes the formation on the ground
(`orders.md` §5): every man and vehicle fires at the nearest target all round, at once. After this page the
player who points his machine gun down the right street, or his tank's gun at the gap in the hedge, wins the
first seconds of the fight; the player who did not pays them in traverse and set-up time. Nothing here forbids a
directed unit from answering a threat behind it: it is slower, never blind (§5.3, §4.3). **Realism vs fun** is
stated per number in §2 and per rule.

## 1. Terms
| Term | Meaning |
| --- | --- |
| tick | 1/20 s; "N s" in data means `round(N × 20)` ticks |
| bearing | a direction on the map as a unit vector (x east, y north); "θ° off" a vector is the unsigned angle between them, 0–180° |
| gun | the weapon mount of a vehicle listed in `arcs.turrets` (§3): a turret, or a remote weapon station. It has its own yaw, separate from the hull |
| gun yaw `Y` | the gun's world bearing (sim state, per vehicle soldier) |
| guard | where the gun points when it has no target: **hull** (straight ahead of the hull, the default) or a fixed world **bearing** `G` set by an order (§4.2) |
| traverse | how fast the gun turns, `traverse_degs` (°/s) |
| directed team | an infantry squad listed in `arcs.teams` (§5); its **directed weapons** are the ones listed there. Its other men (riflemen) are not directed |
| arc | the cone a directed team's directed weapons may fire into: `arc_deg` wide, centred on the squad's `heading` (`formations.md` §4.1). `arc_deg` 360 = no cone |
| set up | a directed team is set up when it is halted and `tick ≥ setUpTick + round(setup_s × 20)`. `setUpTick` is the built per-squad field of `indirect-fire.md` §3.2, now used for directed teams too (§5.2) |
| packing up | a directed team that was halted and got an order that moves it waits `teardown_s` before its men walk (§5.4) |
| re-aim | a halted directed team turns itself toward a shooter outside its arc (§5.3); it then sets up again |
| lay `L` | a mortar squad's laid bearing (§6); missions within `lay_half_deg` of it need no re-lay |
| listed / unlisted | a unit id that appears in `arcs.turrets` or `arcs.teams` is listed. **An unlisted unit behaves exactly as today** (all round, no set-up, no traverse) |

## 2. Data: `combat_rules.json` → `arcs`
Optional block (absent = no unit is directed, everything as today). The sim ignores it until the loader issue
(§12, S-ARC-1) reads it, so this PR moves no hash.

### 2.1 `arcs.turrets`: one entry per vehicle unit id
| Unit (slice) | `traverse_degs` | One full turn | Real value it stands for | Realism vs fun |
| --- | --- | --- | --- | --- |
| `adc_ltv` Vigil, `edp_ltv` Lisan | 60 | 6 s | remote weapon stations slew at 60°/s or more; the Bradley turret's 60°/s is the sourced floor | real (floor) |
| `adc_apc` Bulwark, `edp_apc` Sevrin | 60 | 6 s | as above (HMG on a remote station) | real (floor) |
| `adc_ifv` Warden | 60 | 6 s | Bradley turret: 6 s per 360°, 60°/s maximum slew | real |
| `edp_ifv` Drovna | 36 | 10 s | BMP-2 turret: 360° in 10.28 s (35°/s) | real |
| `adc_mbt` Ardent | 40 | 9 s | M1 turret: 9 s per 360° (Leopard 2 about the same) | real |
| `edp_mbt` TK-9 Kordan | 30 | 12 s | T-72 / T-90 class: about 24°/s (15 s) in a weak source | **fun first**: slower than the Ardent (the faction difference is real and readable) but not by the full gap, so a Kordan that sees first still wins a duel it should win (§9) |

Vehicles not in the slice stay unlisted until a design issue gives them a row (§11). The hull's own turn rate is
unchanged: tracked hulls pivot at `mobility.csv` → `turn_rate_degs` 20°/s; wheeled hulls cannot pivot
(`vehicles.md` §4). Research §1 explains why 20°/s stays.

### 2.2 `arcs.teams`: one entry per infantry unit id
| Unit (slice) | `weapons` | `arc_deg` | `setup_s` | `teardown_s` | Real value | Realism vs fun |
| --- | --- | --- | --- | --- | --- | --- |
| `adc_mg_team`, `edp_mg_team` | `gpmg_762` | 90 | 3 | 2 | bipod: the gunner drops and fires in seconds and can swing his body through a wide arc; a tripod in the sustained-fire role is laid on a 100-mil (6°) traverse-and-elevation arc and takes far longer to bring into action | **fun first**: the bipod's speed with a wider-than-tripod arc. 90° is one street or one field edge at 100–300 m, wide enough to cover a sector, narrow enough that the flank matters |
| `edp_at_team` | `atgm_command` (LT-3, wire-guided, tripod) | 90 | 15 | 5 | Metis-M class: 15–20 s from travelling to firing position and back | set-up real (low end); **fun first** on the arc (a tripod launcher's own traverse is not published; 90° matches the MG) and on packing (5 s, the gunner grabs the launcher and goes) |
| `adc_at_team` | `atgm_light` (LT-2, fire-and-forget, shoulder) | 360 | 8 | 0 | the launch unit must power up and the missile's seeker must be cooled before a lock; no published seconds figure | **estimate**: 8 s stands for power-up and seeker cool-down; no arc (shoulder-fired, all round) |

The other men of these teams (the AT teams' riflemen, the EDP team's RK-9 rocket) are not directed. Rifle,
recon, engineer and crew squads are unlisted: infantry watch all round.

### 2.3 `arcs.mortars`: one entry per indirect weapon id
| Weapon | `lay_half_deg` | Re-lay costs | Real value | Realism vs fun |
| --- | --- | --- | --- | --- |
| `mortar_81`, `mortar_120`, `mortar_120_guided` | 15 | the weapon's `setup_s` (`he.weapons`: 8 s for the 81 mm, 15 s for the 120 mm) | the bipod's traverse mechanism gives about ±100 mils (±5.6°); beyond that the crew moves the bipod round the baseplate (a large deflection shift) | **fun first**: ±15° is the mechanism plus one bipod shuffle; a re-lay costs one set-up, the same as turning the squad (`indirect-fire.md` §3.1) |

### 2.4 `arcs.ai_reface_s`
10 s: the shortest time between two AI re-faces of one directed team (§8).

### 2.5 Validation (`tools/data/validate.py`, role:lead issue L-ARC, §12)
The schema checks shapes and ranges. Cross-file checks the validator gains (lead issue, merged before S-ARC-1):
1. every `turrets` key is a `units.csv` id whose `mobility` is `wheeled` or `tracked` and whose class is not air;
2. every `teams` key is a `units.csv` id whose `mobility` is `foot`; each of its `weapons` is in that unit's
   `weapons` list; no weapon is listed twice;
3. every `mortars` key is a `weapons.csv` id with an indirect row in `combat_rules.json` → `he.weapons`
   (one with `setup_s`).

## 3. Who is directed
| Unit | Arc rule | Time cost of a target outside it |
| --- | --- | --- |
| infantry squads (rifle, recon, engineers, crews), and the riflemen of directed teams | none: all round, as today | none |
| listed vehicles | the gun traverses to any bearing (no limit; every slice gun is a turret or a remote station) | traverse time, §4 |
| listed teams | directed weapons fire only inside the arc | Face or re-aim, then one set-up, §5 |
| mortars listed in `arcs.mortars` | missions inside the laid sector | one set-up to re-lay, §6 |

## 4. Vehicles: gun yaw and traverse
### 4.1 The gun step
For each listed, living, not-disarmed vehicle soldier V, in soldier index order, **in step 4 of the tick
(targets, `combat.md` §5), right after V keeps or picks its target and before it would fire**:
1. **Desired bearing `D`:** if V has a target this tick, `normalise(pos(target) − pos(V))`; else the guard: the
   hull heading if guard is `hull`, else `G`.
2. **Slew:** `step = traverse_degs × kRadiansPerDegree × 0.05` radians (one tick; computed once at load, the
   schema's 360°/s cap keeps it at most 0.314 rad, inside the helper's 0.5 rad range). `Y = turnToward(Y, D, step)`,
   the built helper the hulls and formation headings use (`simcore/src/vehicle.cpp`, `vehicles.md` §4.6): no angle
   is computed and no libm call is made. It **snaps** (returns `D` exactly) when `dot(Y, D) ≥ cosSmall(step)`;
   otherwise it rotates `Y` by `step` with `cosSmall`/`sinSmall`, toward the side the sign of `cross(Y, D)` gives
   (a tie, `D` exactly behind, turns counter-clockwise: left). The angles in §4.3 explain the counts; the code never
   measures them.
3. **Fire gate:** V may fire this tick only if step 2 snapped (`Y == D`). If it did not, V keeps its target and
   does not fire; its cooldown counts down as usual (built step 3), so a gun that arrives with its cooldown at 0
   fires on the tick it snaps.

The target rule itself is unchanged (`combat.md` §2.3: nearest engageable target, kept while alive and in range):
the gun swings to the nearest threat. **Fun first:** a gun that chose targets by how far it must turn would be
cleverer but harder to read; "the tank turns to the closest enemy" is what the player expects.

**Hull turns and the gun.** The gun yaw is a world bearing: when the hull turns, `Y` does not turn with it (the
gun is stabilised). When the guard is `hull`, `D` is the hull heading, so a gun with nothing to shoot follows the
hull round at its traverse rate. A target can lie at any bearing from the hull: no turret limit in the slice.

**Spawn:** `Y` = the vehicle's spawn heading; guard `hull`.

**Frozen guns.** A disarmed vehicle (`vehicles.md` §8.5) or a destroyed one keeps `Y` as it was: no slew. An
immobilised vehicle's gun still slews. A vehicle with passengers or none: no difference.

**Missiles** (`vehicles.md` §10): an IFV's missile, when vehicles fire more than their first weapon, launches
from the same gun and passes the same gate. Today a vehicle fires only its first weapon (`combat.md` "Units in
the world"), so the gate covers the autocannon, the HMG and the main gun.

**Smoke dischargers** (`combat.md` §6.4) are not on the gun: they fire as built, whatever `Y`.

### 4.2 Guard: what sets it
| Order or event | Guard after it |
| --- | --- |
| spawn | `hull` |
| `Face(P)` to a **tracked** listed vehicle | bearing `G = normalise(P − pos(V))`; the hull also pivots to P as built (`orders.md` §5) |
| `Face(P)` to a **wheeled** listed vehicle | bearing `G` as above. **Changes `orders.md` §5:** today `OrderDropped`; now the order is accepted, the hull does not move (`moving` unchanged, no stop) and only the gun turns. The other refusals stand (P within `arriveRadius`, off the map, not finite) |
| `Face(P)` to a wheeled **unlisted** vehicle | `OrderDropped`, as today |
| `Move` with a final heading `H` (#910) | bearing `G = H` from the moment the order is accepted |
| `Move` without a final heading, `Mount`, `Dismount`, `FallBack` | `hull` |
| `Stop`, `Engage`, `SetFireMode`, `Smoke` | unchanged |

**Why a world bearing:** a crew told to watch the bridge watches the bridge while the driver repositions; the
player's arrow means a place on the map, not "left of the hull".

### 4.3 Worked examples (vehicles)
1. **Ardent, target behind its right shoulder.** `Y` north, an enemy rifleman becomes engageable 135° to the
   right. `step` = 40 × π/180 × 0.05 = 0.034907 rad (2°). At the start of the k-th tick of the swing the angle
   left is 135 − 2(k − 1)°; it is ≤ 2° first at k = 68 (1°), so the gun snaps and, cooldown 0, fires on the
   **68th tick (3.40 s)** after the target was picked. A Kordan (30°/s, 1.5° a tick): 135 − 1.5(k − 1) ≤ 1.5 at
   k = 90, so the **90th tick (4.50 s)**. The same Ardent with its gun already guarded within 2° of that bearing
   fires on the first tick.
2. **Vigil told to watch east while parked facing north.** `Face(P)` with P due east: accepted, hull still north,
   guard `G` east. 60°/s = 3° a tick: 90 − 3(k − 1) ≤ 3 at k = 30; the gun points east on the **30th tick**.
3. **Kordan driving north, guard `hull`, nothing to shoot, the driver turns it 90° right at 20°/s.** The hull
   turns 1° a tick; the gun may turn 1.5°, so each tick it snaps to the hull heading. The gun step (step 4) comes
   before movement (step 8), so the gun reads the heading the hull had at the end of the last tick: it lags the
   hull by one tick and points east the tick after the hull does.

## 5. Directed teams: arc, set-up, re-aim, packing up
### 5.1 The arc
A directed weapon (the weapon of a member, listed in the team's `weapons`) may keep or pick a target T only when,
besides every built test (`combat.md` §2.3, `orders.md` §4.1), T is **inside the arc**:
```
inside  ⇔  arc_deg ≥ 360  or  dot(heading, normalise(pos(T) − pos(member))) ≥ cos(arc_deg / 2)
```
`heading` is the squad's (`formations.md` §4.1). `cos(arc_deg / 2)` is computed once at load with the built
`cosDegreesSeries` (`simcore/src/data.cpp`: a Taylor series in `+` and `×` only, the same on every platform,
accurate to 1e-6 on 0–90°); for a half-angle above 90° it is `−cosDegreesSeries(180° − half)`. Never `std::cos`
(ADR-0003). The same applies to the mortar's `lay_half_deg` (§6). At run time the test is one dot product and a
comparison. Exactly on the edge counts as inside. A kept target that leaves
the arc is dropped and the member picks again in the same tick, like any failed keep test. A member with `pos(T) ==
pos(member)` cannot occur (two soldiers are never in the same spot when one is an enemy in range) and needs no rule.

**Garrisoned** directed teams (`buildings.md`, garrison state `Garrisoned`): no arc test; a house's arcs come from
its walls and windows (`buildings.md` §7.1). Set-up still applies (§5.2).

### 5.2 Set-up
A directed weapon fires only while its team is **set up** (§1) and the squad is not `moving`. That adds two rules
to the built fire step:
- **No fire on the move, at any pace** (the normal pace's `fire_on_move` does not apply to directed weapons). A
  directed weapon on the move picks no target and drops the one it had, as a fast-pace shooter does.
- **No fire until set up:** `tick ≥ setUpTick + round(setup_s × 20)`.

`setUpTick` is the built per-squad field (`indirect-fire.md` §3.2) with the built meaning: the tick the squad last
went from moving to halted (an arrival, the end of a `Face` or a re-aim, `Stop` to a moving squad, `MoveFailed`,
rallying), or its spawn tick. Taking-cover steps do not reset it. Directed teams use it exactly as mortars do; the
sim already sets it for every squad (`stopSquad`, spawn, arrival). **New:** the tick a squad's garrison state
becomes `Garrisoned` also sets it (a team that walks into a house sets up at its windows).

**Realism vs fun.** 3 s for a machine gun is the bipod's real speed; 15 s for the LT-3 is the real Metis-class
figure; both are short enough that the player sees the team drop, set up and open up (§10).

### 5.3 Re-aim: answering fire from outside the arc
A halted directed team that is shot at from outside its arc, with nothing to shoot inside it, turns to face the
shooter by itself. In the drills step (`drills.md` §7, step 7b), for each listed team S in squad index order,
before the drills of §3–§5 of that page, when all hold:
1. S is halted (not `moving`), not broken, not `fallingBack`, garrison state `None`, fire mode not `HoldFire`;
2. S is set up (§5.2) (a team still setting up finishes first; it turns at the next shot after that);
3. S was **shot at this tick** (`drills.md` §1, the mark that sets `lastShotAt`);
4. no directed member of S has a target after step 4 of this tick;
5. the threat point `Qr` = where this tick's **contact shooter** (`drills.md` §1: the shooter of the first shot
   in the tick's shot order that made S shot at) stood when he fired (the point `drills.md` §3 records as
   `contactPoint`, here taken on every such tick, not only on a new contact) lies **outside** the arc, tested from
   the squad's centroid with the rule of §5.1, and more than `arriveRadius` from the leader.

**Then** S turns exactly as if the player had sent `Face(Qr)` (`orders.md` §5: cover cells released, the men
re-slot round the leader, the end of the turn is a halt, which sets `setUpTick`, so the team sets up again), and
emits `ArcReaim` (`squad` = S, `at` = `Qr`). The squad's fire mode, focus and orders are unchanged.

**Cost:** the turn's re-slot (a few seconds, `orders.md` T-ORD-8) plus one `setup_s`.
**Realism vs fun.** Realistic: a crew under fire from its flank swings the gun round; nobody waits for an order.
**Fun first** on the trigger: only fire **at the team** turns it, not every enemy that walks past outside the arc.
The player's arc decides what the team watches; the team only looks after itself.

### 5.4 Packing up
A directed team with `teardown_s > 0` that is **halted** when it accepts a `Move`, `Mount` or `Garrison` order
(or any order that sets it moving, except `Face`, `FallBack` and a break's run) sets `packUntil = tick +
round(teardown_s × 20)`. While `tick < packUntil` the squad is `moving` with its new order, but the formation step
gives no member a new goal (as a drills reaction holds them, `drills.md` §3): nobody walks; directed weapons do
not fire (the squad is moving, §5.2); the riflemen fire as the pace allows. At `tick = packUntil` the move goes on.
- A second moving order during the wait does not restart it.
- `Stop` during the wait: the squad halts where it is; that halt is a transition and sets `setUpTick` (a team that
  packed up and was told to stay sets up again).
- `Face`: no packing (the team turns where it stands). `FallBack` and a break's run: no packing (**fun first**:
  the crew grabs the gun and runs; a fall back that waited 2 s would be a trap).
- A moving team given another `Move`: no packing (it is already packed).

### 5.5 Worked examples (teams)
1. **MG team arrives.** Its leader halts at tick 1,000 (`setUpTick` = 1,000). `setup_s` 3 → 60 ticks: no gun
   fires before tick 1,060. An enemy 40° off the heading at 300 m: inside the 90° arc (cos 40° = 0.766 ≥ cos 45° =
   0.707); the first burst comes at 1,060 if the gun's cooldown is 0. An enemy 50° off (0.643 < 0.707): no target.
2. **Flanked.** The same team, set up, heading north. An enemy rifle squad 90° to the east fires at it at tick
   1,200; nobody of the team has a target. In the drills step of tick 1,200 the team re-aims toward the shooter:
   `ArcReaim`, the men re-slot facing east. Say the re-slot ends (the halt) at tick 1,230: set up, and first
   burst, no earlier than 1,290, 4.5 s after the first shot at it. Had the player faced it east, it would have
   fired back on the first tick it was allowed (the eastern squad in range and spotted).
3. **Moving off.** The team, set up, gets `Move` at tick 2,000. `teardown_s` 2 → `packUntil` = 2,040: its men
   stand until 2,040 and walk from tick 2,040's movement step on.
4. **LT-3 team.** Halts at tick 3,000; `setup_s` 15 → the missile can launch from tick 3,300 (plus the missile's
   own rules, `vehicles.md` §10). An LT-2 team that halts at the same tick launches from 3,160, at any bearing.

## 6. Mortars: the laid sector
Per indirect squad whose tube weapon is in `arcs.mortars`: a lay `L` (bearing), set and changed only here.
- **At every halt that sets `setUpTick`** (§5.2's list; spawn included): `L` = `normalise(P − tube)` if the squad
  has an active mission at P (`indirect-fire.md` §3.1), else the squad's `heading`. The tube is the squad's leader
  (the built rule: `indirect-fire.md` §3.2, leader succession).
- **On an accepted `FireMission` at P while halted** (HE or smoke): `b = normalise(P − tube)`. If `b` is within
  `lay_half_deg` of `L` (the §5.1 test with `arc_deg = 2 × lay_half_deg`), nothing more: the built shift-fire rule
  applies (no new set-up). Otherwise **re-lay**: `L = b`, `setUpTick = tick`. **Changes `indirect-fire.md` §3.2:**
  a `FireMission` to a halted squad still does not restart set-up, unless its bearing is outside the laid sector.
- `P == tube` cannot be accepted (`min_range_m` > 0).
- Ranging (`indirect-fire.md` §3.3) is unchanged: a re-lay keeps the ranging point and `k` (the tube turns, it
  does not move).
- **Worked example.** ADC's guided mortar at (300, 20), heading north, `L` north after spawn. Mission at (500,
  500): `b` = (200, 480)/520, 22.6° east of north, outside ±15°: re-lay, `L` = `b`, launches wait 15 s (300
  ticks). Next mission at (450, 520): 16.7° east of north, 5.9° from `L`: inside, no wait beyond the built adjust
  wait. Mission at (100, 600): 19.0° west of north, 41.6° from `L`: re-lay.

## 7. Order of a tick (adds to `combat.md` §5)
- Step 1 (commands): guard changes (§4.2); `packUntil` (§5.4); mortar re-lay (§6).
- Step 4 (targets): the arc test is part of keep-or-pick (§5.1); directed weapons on the move or not set up pick no
  target (§5.2); then each listed vehicle's gun step (§4.1) gates its shot.
- Step 7b (drills): re-aim (§5.3), first, for each listed team in squad index order.
- Step 8 (movement): the packing-up hold (§5.4). Every halt, wherever in the tick it happens (`Stop` in step 1,
  an arrival in step 8), sets `setUpTick` as built and, for mortars, `L` (§6).

## 8. Opponent AI and delegated groups (`opponent-ai.md` §6.4)
1. **Vehicles face on arrival too.** R5's arrival `Face` (§6.4: "infantry only") now also goes to listed vehicles:
   F as there (nearest fresh contact, else nearest enemy home point), the same 45° test against the **guard**
   (the gun's resting bearing: `G`, or the hull heading when the guard is `hull`). A tracked vehicle pivots its
   hull and sets the guard; a wheeled one only sets the guard (§4.2). Unlisted vehicles: as today (skipped).
2. **Directed teams re-face.** At each think, for a halted listed team with arc below 360°: if it has no fresh
   contact (`opponent-ai.md` §3.2) inside its arc (tested from the centroid, §5.1) within its directed weapon's
   `range_m`, and has one outside it within that range, send `Face(nearest such contact)`, at most once per
   `ai_reface_s` per squad. The arrival `Face` counts as one. **Fun first:** the AI uses its machine guns as
   sensibly as a player who watches them, but no faster than every 10 s (each `Face` costs the team its cover and
   one set-up, `opponent-ai.md` §6.4's reason).
3. **Mortars:** no new AI rule. The AI fires missions where it fires them; re-lays cost it time as they cost the
   player.
4. **Knowledge firewall** (`opponent-ai.md`): the commander reads its own squads' arcs through the World's read API
   (§9), never an enemy's.
5. **Support teams move careful (S-ARC-3 #1015, built; §9.2).** Every `Move` the commander sends a squad with job
   `Support` (`opponent-ai.md` §5.5) has pace `careful` instead of `normal`, a delegated group's too (Take and Hold,
   `delegation.md` §4.2: the same commander). Nothing else changes: the careful pace
   is the built one (`orders.md` §3: half speed, harder to see, and the halt on contact by sight, "as if it got
   `Stop`"). After such a halt the squad is halted with the same goal, so R5 sends no new `Move` (the built
   re-issue test: the goal must move more than `reissue_m`, or the pace change) and the squad counts as arrived:
   the arrival `Face` (rule 1, §6.4 of that page) turns it to the contact, it sets up (§5.2) and fires; when the
   plan's stage point moves on, R5 sends the next careful `Move`, and the team packs up (§5.4) and follows.
   **Realism:** a support-by-fire element moves until it meets the enemy, goes firm and shoots; it does not fire
   its machine gun walking. **Fun:** the teams the player faces now shoot from somewhere, and a team that halted
   short of its stage point is a target the player can find. Measured in a scratch build in §9.1 and after the
   build in §9.2.

## 9. New state, events, reads, hashes
- **Per vehicle soldier (listed):** gun yaw `Y` (`Vec2`), guard mode (uint8: 0 hull, 1 bearing), `G` (`Vec2`).
- **Per squad:** `packUntil` (Tick, 0); mortar `L` (`Vec2`) and `hasLay`. `setUpTick` exists.
- **Per AI squad memory:** last re-face tick, stored beside the commander's `faced` flag and treated as it is in
  the hash and the snapshot.
- All in `World::stateHash()` and the snapshot round trip; `Vec2` hashes as `x` then `y`.
- **Event:** `ArcReaim` (`squad`, `at`). Output only, never read by the sim.
- **Reads for Unreal** (pure, `world.h`): `soldierGunYaw(i)` (optional bearing: listed vehicles only),
  `soldierGuard(i)` (optional bearing, `G` or none for `hull`), `squadArc(s)` (optional {centre bearing, `arc_deg`}:
  listed teams), `squadSetUp(s)` (enum: `none` unlisted, `moving`, `packing`, `setting_up` with the tick it ends,
  `ready`), `squadLay(s)` (optional {bearing, `lay_half_deg`, re-lay ends at tick}), and for planning (#909, #911)
  `unitArc(unitType)` (the data row) so the drag ghost can draw an arc before the order is sent.
- **RNG:** none. No rule here draws.
- **Hashes:** the loader alone (S-ARC-1) moves only the data hash of `--data` runs (the block is now read). The
  rules move every reference run that spawns a listed unit (the slice does; each sim PR lists which others do).
  The movement benchmark spawns generic soldiers only and does not move. The sim PRs record the new values in
  `docs/determinism-runs.md`. Checked for this PR (worktree build of main `b291787` plus this data): the armed,
  demo, mortar-duel and slice runs give the same hash with and without the block.

**Balance.** Designed expecting ADC to gain (EDP fields three MG teams to ADC's one, the slower turrets and the
slower missile set-up), with three levers in order: (1) `edp_mbt` and `edp_ifv` traverse to ADC's; (2) the MG arc
90 → 120°; (3) `edp_at_team` `setup_s` 15 → 10. **Measured after the build (#1010, §9.1): ADC 62.2 % on
seeds 1–600 (60.4 % on 1–1,800), and none of the three is the lever**; the cause is the no-fire-on-the-move rule
of §5.2 meeting an AI that walks its teams, and the fix is in the slice's force mix.

### 9.1 Measured after the build (#1010)
Slice, AI vs AI, `simcli --seed N --data <data> --map-file data/maps/greybox_01/map.json --scenario slice --ticks
36000 --ai 0,1`, ADC share of decided matches (every match was decided unless a draw is listed). Build: main
`4ac8f75` (after #929); each variant is a data copy of main on that binary, or a scratch copy of `simcore` with one
switch, run on the same seeds 1–600 as the sim lane's table. **Reading the numbers:** on one set
of 600 seeds the share of a variant sits about 2 points (one standard deviation) from its own long-run value, and
the matches are chaotic (a small change gives a fresh draw on most seeds), so two variants on the same 600 seeds
differ by up to about 6 points from noise alone. Only bigger gaps, or a gap repeated on disjoint sets, are read as
effects.

**Where the 12.7 points come from.**

| Build (seeds 1–600) | ADC share | Reading |
| --- | --- | --- |
| no `arcs` block (`simcli --arcs 0`) | **49.5 %** | the slice before #928: the same seed-1 hash as main `30cc77d` and `49fd813` (#898), `ff807d5814733c28`. #898 measured 49.5 % on this set too: **no drift from #909, #910 or #999**; everything since is arcs |
| main `6e85349` (#928, vehicles), sim lane | 55.8 % | |
| main `4ac8f75` (#929), shipped data | **62.2 %** | 373 / 227 |
| turrets emptied | 58.8 % | within noise of shipped |
| every turret 360°/s (traverse all but instant) | 62.3 % | the traverse rate moves nothing |
| lever 1: `edp_ifv` 60, `edp_mbt` 40 | 61.2 % | inert |
| mortars emptied | 59.2 % | within noise |
| teams emptied | 56.3 % | the teams are the largest part |
| team arcs 360 | 61.0 % | lever 2 (arc 120) gave 60.8 %, sim lane |
| team `setup_s` and `teardown_s` 0 | 60.8 % | lever 3 (`edp_at_team` 10 s) gave 62.2 %, sim lane |
| arcs 360 **and** set-up and teardown 0: only §5.2's "no fire on the move" left | **61.3 %** | the cause |

Arc width, set-up, packing, re-aim and the AI re-face cost a point between them. The AI re-face was switched off
once, in a scratch copy and on the force-19 roster below: 50.3 % against that roster's 50.1 %, with 407 of the 600
seeds playing differently and 64 winners changed, so it is no lever. Re-aim was not ablated alone (under one a match,
below). The turrets cost both sides about
the same (Ardent kills a match 14.5 → 12.2, Kordan 10.8 → 8.6) and move the share by no more than noise. What is
left with every team number neutral is the rule that **a directed weapon does not fire while its squad is moving**.

**Why that rule favours ADC: the AI walks its teams.** Per team and match (seeds 1–600, shipped data; "ready" =
halted and set up; times in seconds of the team's life while the match runs):

| Team (count) | Alive | Moving | Packing | Setting up | Ready with a target | Ready, none | Re-aims | AI Faces (arrival and re-face) | Moves | Directed kills |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `adc_mg_team` (1) | 613 | 344 | 6 | 13 | 3 | 248 | 0.06 | 0.90 | 4.1 | 0.50 |
| `adc_at_team` (1) | 608 | 375 | 0 | 21 | 1 | 211 | 0 | 0.45 | 3.9 | 0.02 |
| `edp_mg_team` (3) | 536 | 337 | 5 | 11 | 4 | 180 | 0.13 | 0.84 | 4.3 | 0.27 |
| `edp_at_team` (2) | 546 | 300 | 16 | 45 | 2 | 183 | 0.03 | 0.86 | 4.5 | 0.02 |

- Every team spends **55–63 % of its life moving**: `Support` goes to the plan's stage point and follows it each
  time the plan moves (`opponent-ai.md` §5.5), at the normal pace. On seeds 1–120, 98 % of that time is walking (the
  contact pause and bounding, `drills.md` §3–§4, are 2–5 s a match), and for 48–54 s of it an MG team has a spotted
  enemy inside its arc and range: before arcs it fired then, as a normal-pace mover does; now it may not.
- Packing up and setting up cost 16–61 s a match; re-aims are 0–0.13 a match and AI Faces under one: small.
- Kills a match by unit type, no arcs → shipped: EDP's three MG teams **4.34 → 0.81**, ADC's one 1.47 → 0.50; ADC's
  rifle squads, no longer pinned by three machine guns, 5.76 → 9.90 (EDP's 5.72 → 7.32). EDP lost about 3.5 kills
  a match of machine-gun fire, ADC about 1: the side with three teams pays three times.
- **Seed 1, EDP MG team (squad 19)**, for colour: it packs at tick 40, walks to the stage point (583, 827) for 131 s,
  sits ready 54 s with nobody in sight, packs and follows the stage south to (570, 650) (82 s), sits ready 87 s (enemies
  its side has spotted are inside its arc from tick 6,800, but its men pick no target), and is walked away again at
  tick 7,280:
  one burst all match.
- **Garrisoned teams fire all round (no window arcs, §5.1):** no team garrisoned in any of the 600 matches (the AI
  does not garrison on the slice), so it does not matter here.

**The fix: EDP's east MG team becomes a rifle squad** (`scenario_slice.json` force 20 at (760, 990),
`slice.md` §4 and §9.12). A rifle squad's PKM is not a directed weapon (§2.2: only the teams' listed weapons are),
so the squad's machine gun fires on the move as the team's did before arcs, and the line squads are six a side
again.
Data only, index-stable (squad 20 keeps its place in the file). Stock `simcli` of main `4ac8f75`; the shipped row's
first set is the sim lane's and this page's 1–600 run, the rest are new; ADC / EDP / draw:

| Variant (data only) | Seeds 1–600 | 601–1,200 | 1,201–1,800 | 1–1,800 |
| --- | --- | --- | --- | --- |
| shipped | 373 / 227 / 0, 62.2 % | 366 / 234 / 0, 61.0 % | 349 / 251 / 0, 58.2 % | 1,088 / 712 / 0, **60.4 %** |
| force 13 (far west MG team) → rifle squad | 321 / 279 / 0, 53.5 % | | | |
| force 19 (middle MG team) → rifle squad | 300 / 299 / 1, 50.1 % | 332 / 267 / 1, 55.4 % | 323 / 277 / 0, 53.8 % | 955 / 843 / 2, 53.1 % |
| forces 13 **and** 19 → rifle squads | 251 / 349 / 0, 41.8 % | 254 / 346 / 0, 42.3 % | 266 / 333 / 1, 44.4 % | 771 / 1,028 / 1, 42.9 % |
| **force 20 (east MG team) → rifle squad** | **303 / 297 / 0, 50.5 %** | 315 / 285 / 0, 52.5 % | 311 / 289 / 0, 51.8 % | **929 / 871 / 0, 51.6 %** |

Force 20 is the one swap inside 44–52 % on 1,800 seeds; it sits near the top of the band (one set at 52.5 %), and
the next step, two teams, overshoots to 42.9 %. Force 19 looked best on seeds 1–600 alone (50.1 %) and is 53.1 % on
1,800: the reason this page judges on three sets. Median end tick 19,000 → 18,640; mean dead ADC / EDP 54.0 / 55.8 →
55.3 / 60.4 (EDP's fourth rifle squad dies in the open more often, and holds the points more often).

**Realism vs fun.** The rule stays: a machine gun on a bipod or tripod is not fired walking, and a team that halts
to set up is what makes facing a decision (§5). What is wrong is the AI's use of its teams: a support-by-fire
element moves until it meets the enemy, then goes firm and shoots. A scratch build where every `Support` squad
moves at the careful pace (half speed, halts on contact by sight, `orders.md` §3) restores EDP's machine guns
(three teams 0.81 → 3.60 kills a match, nearer the 4.34 before arcs) and gives **50.8 %** on seeds 1–600 with the
shipped roster; with an MG team swapped as well (force 19, measured before force 20 was chosen) 43.0 %, below the
band. That is the better rule and a sim change, so it is filed as a follow-up (§12, S-ARC-3 #1015) and the slice is
balanced by data now; S-ARC-3's PR undoes the swap of force 20 and measures the slice again.

### 9.2 Measured after S-ARC-3 (#1015)
Rule 5 of §8 built (every `Move` to a `Support` team is careful). Slice, AI vs AI, the command of §9.1, on one
binary of the PR's code on main `6dad95c` (after #1010's data; a scratch copy that also prints kills by unit type,
with the PR's own seed-1 hashes); each row is a data copy. The scratch build of §9.1 had the same rule: its 50.8 % on seeds 1–600 with the MG roster is reproduced exactly. ADC / EDP / draw and
ADC share of decided matches:

| Roster (data) | Seeds 1–600 | 601–1,200 | 1,201–1,800 | 1–1,800 | Median end tick | Mean dead ADC / EDP | EDP MG teams' kills a match |
| --- | --- | --- | --- | --- | --- | --- | --- |
| #1010's (force 20 a rifle squad) | 254 / 346 / 0, 42.3 % | 256 / 344 / 0, 42.7 % | 282 / 318 / 0, 47.0 % | 792 / 1,008 / 0, 44.0 % | 18,720 | 54.7 / 57.2 | 1.98 (two teams) |
| **force 20 an MG team again (shipped)** | **305 / 295 / 0, 50.8 %** | 291 / 309 / 0, 48.5 % | 295 / 305 / 0, 49.2 % | **891 / 909 / 0, 49.5 %** | 19,120 | 54.1 / 51.4 | 3.48 (three teams) |

Without the rule (§9.1, main `4ac8f75`): #1010's roster 51.6 % on seeds 1–1,800, the MG roster 60.4 %.
**Decision: force 20 is an `edp_mg_team` again** (`scenario_slice.json`, `slice.md` §4 v5, §9.13): inside 44–52 %
on every set and 49.5 % pooled; #1010's swap with the rule is 44.0 % pooled with two of the three sets below the
band. Kills a match by the shooter's unit type, seeds 1–1,800 (a scratch `simcli` that counts `Kill` events; the
shipped one does not print them): EDP's three MG teams 3.48 (§9.1: 4.34 before arcs, 0.81 with arcs and the
normal pace), ADC's one MG team 0.41 (0.50); EDP's rifle squads 7.33 and ADC's 7.94 (§9.1, arcs at the normal pace: 7.32 and 9.90).

**The map 01 demo soak (T-AI-12).** The rule shifts the 40-seed skirmish on map 01 that T-AI-12 judges (one MG
and one AT team a side) from ADC 16 / EDP 22 / 2 draws to ADC 27 / EDP 11 / 2 draws, below its 35 % floor for
EDP. On the shipped tables (`simcli` of main and of the PR, `--scenario demo --ai 0,1`, seeds 1–400) the demo goes
from ADC 297 / EDP 102 / 1 draw (74.4 %) to 312 / 86 / 2 (78.4 %): already outside 40–60 on main.
T-AI-12 already runs pinned to older rules (#821's formations, #816's fire at men; balance is judged on the slice,
`opponent-ai.md` §14.8), so it now also runs with the rule off (`AiLevel::supportCareful`, which only a test sets);
re-balancing that skirmish under the rule is #1026 (Post-slice, design).

## 10. What the player sees (Unreal follow-up U-ARC; adds to `hud.md` §7)
| # | Item | Reads | Done when |
| --- | --- | --- | --- |
| H-1 | **Gun from the sim.** A listed vehicle's turret mesh yaws to `soldierGunYaw` (interpolated between ticks), never toward a target on its own. Unlisted vehicles keep today's look | `soldierGunYaw` | a capture of an Ardent swinging 135° to a target and firing on the tick it arrives |
| H-2 | **Guard tick.** A selected listed vehicle with guard `bearing` draws a short chevron 12 m out along `G` (side colour, 50 % alpha) | `soldierGuard` | capture at 40 m and 90 m |
| H-3 | **Arc fan.** A selected directed team draws its arc on the ground from the centroid: a filled fan to 40 m (side colour, 15 % alpha) and its two edges as dashed lines to the directed weapon's `range_m`, clipped to the visible ground | `squadArc` | capture of an MG team on a hedge, fan and edges legible at 40 m and 150 m |
| H-4 | **Set-up ring.** The squad icon of a listed team shows a ring that fills over `setup_s` while setting up and empties over `teardown_s` while packing; full ring = ready, no ring = moving. Selection panel state line: `SETTING UP 2 s`, `PACKING`, `READY` | `squadSetUp` | capture of a team halting and the ring filling |
| H-5 | **Re-aim flash.** On `ArcReaim` the team's icon flashes once and the fan swings with the men | `ArcReaim`, `squadArc` | capture of a flanked team turning |
| H-6 | **Mortar lay.** While the fire-mission cursor (T) is up for a selected mortar squad: its laid sector's edges, dashed, to the weapon's `range_m`; the cursor is white inside it and amber outside, with `RE-LAY 15 s` (the weapon's `setup_s`) | `squadLay` | capture of the cursor crossing the edge |
| H-7 | **Drag ghost (#911).** While right-drag sets a facing for a selection with listed units: each directed team's fan, each listed vehicle's guard chevron, at the ghost position along the dragged arrow | `unitArc`, the drag heading | the #911 capture shows the fans |
| H-8 | **Face cursor (V).** For a selected directed team, the Face cursor shows the fan it would get and `SET UP 3 s` | `unitArc` | capture |

## 11. Not yet
- Casemate guns and turret limits (`psa_assault_gun`); hull-mounted MGs; firing more than a vehicle's first
  weapon (`combat.md` "Units in the world").
- Elevation limits (a gun that cannot depress over a crest, or elevate to a top floor); vertical arcs.
- Units outside the slice: their rows follow when a slice-like battle uses them.
- A player "hold arc" toggle that forbids re-aim; arc width chosen by the player.
- Setting up time in the open versus in cover; ammunition, barrel changes.
- Hull turn rate per unit (`vehicles.md` §5, per-unit overrides).

## 12. Build order (issues filed by the #912 PR; all in `Post-slice`, not `ai-ready`, until the lead moves them)
| Id | Lane | What | Depends on |
| --- | --- | --- | --- |
| L-ARC #927 | lead | validator cross-file checks of §2.5, and test fixtures | — |
| S-ARC-1 #928 | sim | load `arcs` (data structs, deterministic cosines at load); vehicles: gun yaw, traverse, guard, the fire gate (§4); `Face` for wheeled listed vehicles; reads `soldierGunYaw`, `soldierGuard`, `unitArc`; tests T-ARC-1–4, 11, 12 | L-ARC |
| S-ARC-2 #929 | sim | teams: arc test, set-up, no fire on the move, packing up, re-aim, `ArcReaim` (§5); mortar lay (§6); the AI rules (§8); reads `squadArc`, `squadSetUp`, `squadLay`; tests T-ARC-5–10, 13; the slice soak of §9 | S-ARC-1 |
| U-ARC #930 | unreal | §10 H-1–H-8 | S-ARC-1 (H-1, H-2), S-ARC-2 (the rest), #911 (H-7) |
| S-ARC-3 #1015 | sim | **done**: AI `Support` squads move careful (§8 rule 5); undo #1010's force-20 swap and re-measure the slice (§9.2); test T-ARC-14 (§13) | S-ARC-2; filed by #1010 in `Post-slice`, moved to M5 by the lead |

## 13. Tests the sim must pass (T-ARC)
Fixtures use an open map (no grid features), combat rules from `data/`, side spotting forced where a test says
"spotted" (the test sets `spottedUntil`). "The k-th tick" counts the tick the target is first picked (or the order
is applied) as the 1st. Counts may be off by one from float rounding: the tests accept ±1 tick, as `vehicles.md`
§4.5 does.
- **T-ARC-1 (traverse):** an `adc_mbt` at (300, 300) heading north, gun north; one spotted enemy rifleman at
  (300 + 200 sin 135°, 300 + 200 cos 135°) = (441.42, 158.58), in range, nothing else. The first `Shot` by the
  MBT comes on the 68th tick (±1) after it picks the target. With `edp_mbt`: the 90th (±1). With the gun already
  at 134° (set by the test): the first tick.
- **T-ARC-2 (guard, wheeled `Face`):** an `adc_ltv` at (300, 300) heading north, halted, no enemies. `Face` at
  (400, 300): no `OrderDropped`, hull heading north unchanged (within 1e-6), position unchanged, `soldierGuard`
  east, gun east on the 30th tick (±1). The same with an unlisted wheeled vehicle (test data with the LTV removed
  from `arcs.turrets`): `OrderDropped`, as `orders.md` T-ORD-8.
- **T-ARC-3 (guard reset):** after T-ARC-2, `Move` to (300, 400): `soldierGuard` none (hull); once moving north the
  gun turns back to north at 3° a tick.
- **T-ARC-4 (gun and hull turn apart):** an `edp_mbt` at (300, 300), halted, hull and gun north, no enemies.
  `Face` at (400, 300): the hull pivots east at 1° a tick and is east on the 90th tick (±1, `orders.md` T-ORD-8);
  the gun turns at 1.5° a tick toward `G` (east) and is east on the 60th tick (±1), while the hull heading is then
  still about 60° (between 55° and 65°). From then on `soldierGunYaw` stays east within 1e-6 every tick while the
  hull finishes its pivot.
- **T-ARC-5 (arc):** an `adc_mg_team` (3 men) halted at (300, 300), heading north, set up (spawned 200 ticks
  before). A spotted enemy 300 m from the centroid at bearing 40° (the men stand within 5 m of the centroid, so
  each man's angle to it is within 1° of 40°): MG `Shot`s. The same at 50°: no MG target. An unlisted
  `adc_rifle_squad` in the MG team's place does shoot at 50°.
- **T-ARC-6 (set-up):** the MG team walks 20 m north and halts at tick `t_h` (`setUpTick` = `t_h`), the enemy
  placed 300 m from the halt point at 40°: no MG `Shot` before `t_h + 60`, a `Shot` at `t_h + 60` (cooldown 0).
  No MG `Shot` while it walks (pace normal).
- **T-ARC-7 (packing up):** the set-up MG team gets `Move` to (300, 350) at tick `t`: every member's position at
  `t + 39` equals his position at `t` (exactly); the leader has moved by `t + 41` (a pending path may take the
  extra tick). `FallBack` instead: he has moved within 2 ticks. `Stop` at `t + 10`: nobody has moved,
  `setUpTick = t + 10`.
- **T-ARC-8 (re-aim):** the set-up MG team (north) and an enemy `edp_rifle_squad` at bearing 90°, 250 m, spotted,
  that shoots it; no enemy in the arc. The tick the team is first shot at: `ArcReaim` with `at` = that shooter's
  position; the team's heading ends east (within 1e-3); no MG `Shot` before the end of the re-slot + 60 ticks;
  MG `Shot`s after.
- **T-ARC-9 (re-aim not taken):** T-ARC-8 with the team on `HoldFire`: no `ArcReaim`, heading unchanged. With an
  enemy also inside the arc (a target exists): no `ArcReaim`. With the team not yet set up when first shot at:
  no `ArcReaim` that tick; it re-aims on the first tick it is set up and shot at again.
- **T-ARC-10 (mortar lay):** §6's worked example: an `adc_guided_mortar` at (300, 20) spawned heading north,
  halted 400 ticks; `FireMission` (500, 500) at tick `t`: `setUpTick = t`, first launch no earlier than `t + 300`.
  Then `FireMission` (450, 520): `setUpTick` unchanged. Then (100, 600): `setUpTick` = that tick.
- **T-ARC-11 (unlisted unchanged):** the armed gridless run (`simcli --seed 1 --squads 250 --ticks 2400 --map 2000
  --data data`) with `arcs` removed from the data and with `arcs` present gives the same state hash if that run
  spawns no listed unit; the PR says which it is. The movement benchmark hash does not move.
- **T-ARC-12 (frozen gun):** an `adc_mbt` disarmed by the test (`vehicles.md` §8.5) with a target 90° off: `Y`
  unchanged over 100 ticks.
- **T-ARC-13 (LT-2, no arc):** an `adc_at_team` halted at `t_h`, an enemy `edp_mbt` spotted behind it (180°), in
  range beyond the missile's arming distance: the LT-2 launches at `t_h + 160` (±1), not before.
- **T-ARC-14 (careful support, S-ARC-3 #1015; built in `test_arcs_teams.cpp`; the goal there is its side's point, which
  takes the same branch of the commander as a stage point):** a commander test on an open map: an AI `Support`
  `edp_mg_team` with a stage goal 400 m away; every `Move` the commander sends it has pace `careful`. An enemy
  rifle squad becomes visible
  to it about 300 m away inside its arc: the team halts (not `moving`) on the tick the careful halt fires, the
  commander sends it no `Move` while its goal is unchanged, sends the arrival `Face` if the contact is more than 45°
  off its heading, and the team's first MG `Shot` comes no earlier than the halt + 60 ticks (`setup_s` 3). A
  `Vehicle` job squad's `Move` keeps pace `normal`.
- **Determinism:** two runs of the slice to tick 6,000 give the same hash; the snapshot round trip at tick 3,000
  restores `Y`, guard, `packUntil`, `L` and continues to the same hash.
