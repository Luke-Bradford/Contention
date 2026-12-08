# Scenarios: objectives and how a match ends (v1: #116 designed)

*Designed here, not built yet; the sim and Unreal issues that build it are in §8. Scenario files and
their sides/forces: `maps.md` → "Scenarios". Numbers live in the scenario file's `victory` block
(schema `data/schema/scenario.schema.json`). Background: `docs/research/13-victory-conditions.md`.*

**One mode in M1: control.** A few capture points on the map. Holding more of them than the enemy
drains the enemy's **tickets**; a side whose tickets reach 0, or that has no living units, loses. A time
limit ends a stalemate. Design aim: give the grey-box a reason to move, and make "who is winning"
readable at a glance (two bars and three coloured circles). **Fun first** (Company of Heroes' victory
points); realism comes from *where* the points are (key terrain: the crossroads village, the walled
farm, the ridge) and from *who* can hold them (soldiers on foot, not tanks).

## 1. Terms
| Term | Meaning |
| --- | --- |
| tick | 1/20 s; "N s" in data means `N × 20` ticks (all `victory` times are whole seconds) |
| side A, side B | `sides[0]` and `sides[1]` of the scenario, in file order. Control needs exactly two sides |
| point | a capture point: centre `at` (whole map metres), radius `radius_m` |
| present | a soldier that counts on a point this tick (§3.1) |
| meter `m` | per point, an integer in `[−C, +C]`: side A pushes it up, side B down |
| `C` | `capture_s × 20` ticks: time for one side to take a neutral point alone |
| owner | per point: A, B or none. Derived from `m` with hysteresis (§3.3) |
| tickets | per side, an integer from `tickets` down to 0 |
| outcome | `running`, or `won` (winner, reason) or `draw` (reason); set once, never changes |

## 2. Data (`scenario_*.json` → `victory`, optional)
A scenario without `victory` has no win condition (a sandbox: tests, benchmarks). With it:

| Key | Map 01 | Meaning |
| --- | --- | --- |
| `mode` | `"control"` | the only mode in M1 |
| `tickets` | 300 | each side's tickets at tick 0 |
| `bleed_interval_s` | 2 | tickets drain once per interval (§4) |
| `capture_s` | 30 | `C` = 600 ticks |
| `time_limit_s` | 1800 | 30 min = 36,000 ticks |
| `points[]` | 3 | `id`, `name` (HUD label), `at` [x, y] metres, `radius_m`, `owner` (player id or `null`) at tick 0 |

`owner` at tick 0 sets the starting meter: `+C` if side A's player, `−C` if side B's, `0` if `null`.

## 3. Capture
### 3.1 Who counts (present)
Soldier `i` is **present** on point P this tick if all hold:
1. alive (`hp > 0`);
2. on foot: its unit class is `infantry` or `engineer`, or it is a generic soldier (no unit type).
   Vehicles, helicopters and drones never count, for either side, even to contest;
3. its squad is not broken (`combat.md` §4.4, built by #85);
4. its owner is side A's or side B's player;
5. `(x − Px)² + (y − Py)² ≤ radius_m²`, with the soldier's position after this tick's movement, in
   `Scalar`. On the circle counts;
6. not aboard a carrier (`transport.md` §6, #324): passengers never count, as the vehicle carrying them.

Pinned and suppressed soldiers count: they are lying on the ground they hold. Broken ones do not: they
are running away. Circles never overlap (validator), so a soldier is present on at most one point.

**Realism vs fun:** tanks not counting is both: armour cannot hold ground alone, and a tank sitting on a
flag would end every match. It also gives infantry its job.

### 3.2 The meter, each tick
`a` = number of side A soldiers present on P, `b` = side B's.
```
if a > 0 and b > 0:   nothing changes                          # contested
elif a > 0:           m = min(m + 1, +C)                       # A pushes
elif b > 0:           m = max(m − 1, −C)                       # B pushes
else:                 m moves 1 toward home, home = +C if owner A, −C if owner B, 0 if none
```
The rate is one per tick whatever the number present: one soldier takes a point as fast as a platoon.
More men only help by winning the fight on it, because any enemy present freezes the meter.

### 3.3 Owner (hysteresis), right after the meter
```
if m == +C:                    owner = A          # captured
elif m == −C:                  owner = B
elif owner == A and m <= 0:    owner = none       # neutralised
elif owner == B and m >= 0:    owner = none
```
So taking an enemy point is two steps: neutralise it (`C` ticks from the full meter to 0), then capture
it (`C` more). An owner whose meter was pushed partway (still the right side of 0) keeps the point, and
the meter refills toward its end once nobody is there. Since `m` moves by at most 1 a tick and `C ≥ 20`,
a point is never neutralised and captured in the same tick.

### 3.4 Worked examples (capture, map 01, `C` = 600)
- **Neutral village, one ADC soldier walks in** and stays alone: after his 600th tick present, `m` =
  +600, owner ADC, **30 s**. If he leaves at `m` = 300, the meter runs back to 0 in 300 ticks (15 s).
- **EDP takes the ADC farm** (owner ADC, `m` = +600) with no ADC soldier present: owner none after 600
  ticks (`m` = 0, *neutralised*), owner EDP after 1,200 (`m` = −600). **60 s** in all.
- **Contested:** one ADC rifleman hiding in the farmhouse yard while four EDP soldiers stand on the farm
  point: the meter does not move. EDP must find and kill or break him. A pinned ADC soldier still holds
  it; a broken one does not.
- **Interrupted:** EDP pushes the ADC farm from +600 to +200 (400 ticks), then is driven off. Owner stays
  ADC throughout; with nobody present `m` climbs back to +600 in 400 ticks.

## 4. Tickets
Every step that makes `tick()` a multiple of `bleed_ticks` = `bleed_interval_s × 20` (40), after every
point's meter and owner are updated:
```
pa = points owned by A, pb = points owned by B
if pa > pb: tickets[B] = max(0, tickets[B] − (pa − pb))
if pb > pa: tickets[A] = max(0, tickets[A] − (pb − pa))
```
Neutral points count for no one. Only the side holding fewer points bleeds, by the difference.

**Map 01:** each side starts owning its home point (ADC the farm, EDP the ridge), the village is
neutral, so at the start no one bleeds. Take the village (2–1): the enemy loses 1 ticket every 2 s,
**300 in 10 min**. Take all three (3–0): 3 every 2 s, **200 s**. Lose your home point while the village
is neutral (0 points against 1): you bleed 1 every 2 s.

**Why the difference, not CoH's "per enemy flag":** with a 1–1 split nobody bleeds, so the match is
about the middle, and a side that holds its own corner is not punished for the map's layout.

## 5. How a match ends
Checked at the end of every step while the outcome is `running`, after tickets (§4):
1. **Losers:** a side loses if it has **no living soldiers** (any unit type, vehicles included) or its
   **tickets are 0**.
2. If both sides lose this step: `draw`, reason `annihilation` if either had no living soldiers, else
   `tickets`. If one side loses: the other `won`, reason `annihilation` or `tickets` (annihilation first
   if both apply to the loser).
3. Else, if `tick()` = `time_limit_s × 20` (36,000): the side with more tickets `won`, reason `time`;
   equal tickets: `draw`, reason `time`.

After the outcome is set, the match is over: meters, owners and tickets stop changing, no more point or
match events. Everything else (movement, combat) keeps stepping so a replay stays a replay; the
presentation stops play (§7).

Annihilation is rare (a side with one tank alive is not annihilated) but it is the edge case the rules
must cover: a side with no living units can never hold a point, so without it the match would bleed out
slowly for no reason.

### 5.1 Worked examples (end)
- ADC completes the village capture on step 4,800 (4:00) and holds 2–1 from then on: EDP bleeds on
  that step (owners update before tickets) and every 40 ticks after, so its 300th ticket goes on step
  4,800 + 299 × 40 = **16,760** (13:58): **ADC wins, tickets**.
- Both sides fight over the village to the time limit, each keeping its home point. ADC held the
  village for 3 min in all, EDP never: EDP lost 180 / 2 = 90 tickets, so at 30:00 ADC has 300, EDP 210:
  **ADC wins, time**.
- The last EDP soldier dies on tick 9,000 while EDP still has 150 tickets: **ADC wins, annihilation**
  on that tick.

## 6. Order of a tick (adds to `orders.md` §7 and `combat.md` §5)
1–8 unchanged (commands, spotting, cooldowns, targets, shots, apply, decay/states/broken, movement).
9. **Points:** for each point in file order, count present soldiers (§3.1), update the meter (§3.2),
   then the owner (§3.3); emit `PointNeutralised` / `PointCaptured`.
10. **Tickets** (§4), when the new `tick()` is a multiple of `bleed_ticks`.
11. **End check** (§5); emit `MatchEnded` when the outcome is set.

Everything is integer except the distance test (one `Scalar` square compare per soldier per point), so
it is cheap and order-independent: counts do not depend on soldier order.

**New sim state, all in `World::stateHash()`:** per point `m` and `owner`; per side `tickets`; the
outcome (state, winner, reason). The victory config (sides A/B, `C`, `bleed_ticks`, time limit, point
centres and radii) is fixed at load and hashed once, like the grid hash. A world with no `victory`
block hashes as before (no reference hash changes until a test or `simcli` loads a scenario with one).

## 7. What the sim exposes (for the HUD)
Read-only, per tick:
- per point (file order): `id`/`name` (from the loaded scenario), centre, radius, `owner` (player or
  none), meter `m` and `C`, and this tick's `a`/`b` counts (so the HUD can show *contested* and who is
  capturing without recomputing presence);
- per side: player id, tickets, starting tickets;
- ticks remaining: `time_limit × 20 − tick()` (0 once over);
- outcome: state, winner, reason.

**Events** (output only, like `SquadBroken`; not hashed): `PointNeutralised` (point, previous owner),
`PointCaptured` (point, new owner), `MatchEnded` (outcome).

**HUD (Unreal, grey box):** the full layout, sizes and the point chips that replace the per-side pips are
in `hud.md` §7.5 and §9 (#135); this list is the summary.
- each point as a ground circle of `radius_m` in the owner's faction colour (`factions.json` →
  `colour`), grey if none; a ring filling with `|m| / C` in the colour of the side the meter leans to; a
  flashing outline while contested (`a > 0 and b > 0`); its `name` above it;
- a top bar: both sides' tickets as bars (faction colours), points held as three small pips each, the
  clock counting down;
- a one-line toast on each `PointCaptured` / `PointNeutralised`;
- on `MatchEnded`: stop stepping the sim, a centred banner "Victory" / "Defeat" / "Draw" (from the
  local player's view) with the reason (*held more ground*, *enemy destroyed*, *time*), and keys to
  restart or quit.

## 8. Build order
- **#128 Sim (`role:sim`):** load `victory` from the scenario (validation in §10), the rules of §3–6, the
  read-only API and events of §7, tests T-SCN-1 to 9. Needs #90 (built). Independent of #85 (the broken
  rule reads the broken flag when it exists).
- **#129 Unreal (`role:unreal`):** the HUD of §7, after the sim issue and after map 01 loads in Unreal (#91).
- **Validator (`role:lead`):** the checks of §10, before the sim issue merges (the validator merges
  before any sim code reads the data). Filed by the lead.

## 9. Grey-box map 01 points (`scenario_demo.json`)
| Point | `at` (m) | Radius | Owner at start | What it is | Nearest/mean rifle squad, ADC · EDP |
| --- | --- | --- | --- | --- | --- |
| **Farm** | (206, 385) | 30 m | ADC | the walled farmyard between the three farm buildings; the walls are 35–40 m out, so the holder stands inside the yard, not on its walls | 325/481 m · 580/697 m |
| **Village** | (512, 520) | 30 m | none | the crossroads in front of the church: the road, the churchyard's east side, the shop | 473/514 m · 458/510 m |
| **Ridge** | (690, 720) | 30 m | EDP | on the ridge track, 30 m below the crest on the slope facing the village; open ground, no cover | 664/720 m · 249/373 m |

All three centres are on open, track or urban cells with no feature; buildings take 28% of the farm
circle and 17% of the village circle (soldiers stand in the rest), none of the ridge's.

**Balance:** the village is equal from both starts (514 vs 510 m on average). The home points are not:
ADC's walled farm has cover, EDP's ridge has none until height LOS gives it overwatch (`maps.md`); EDP
must walk 697 m on average to attack the farm, ADC 720 m to attack the ridge (about 15 s more on foot).
Accepted for a test map; a playtest will move points before it moves terrain.

## 10. Validator checks wanted (`role:lead`, `tools/data/`)
When a scenario has `victory` (the schema covers the shape, keys and ranges):
1. exactly two `sides`;
2. point `id`s unique within the scenario;
3. each point's circle inside the map: `radius_m ≤ x`, `x + radius_m < size_m`, same for y;
4. no two circles overlap: `(x1 − x2)² + (y1 − y2)² > (r1 + r2)²`;
5. each `owner` is `null` or the `player` of one of the sides;
6. each point's centre is not inside a building polygon (rule P) and not on a water cell (water polygons,
   rule P on the centre's cell);
7. each side has at least one force (else it is annihilated on tick 0).

## 11. Tests the sim must pass (T-SCN)
Open 256 × 256 grid (512 m) unless stated; "soldier" = a generic one-soldier squad (counts as on foot);
side A = player 0, side B = player 1. The test builds the victory config directly: one point at
(100, 100) radius 10, `C` = 600, `bleed_ticks` 40, tickets 300, time limit 36,000, unless stated. Each
side has a far soldier at (400, 400) / (450, 450) so no one is annihilated. "After N steps" = `tick()` = N.

- **T-SCN-1 (capture neutral):** A soldier spawned at (100, 100) on tick 0. After 599 steps `m` = 599,
  owner none; after 600, `m` = 600, owner A, one `PointCaptured(0, A)` in that step's events and none
  before.
- **T-SCN-2 (neutralise, then capture):** point owned by B at start (`m` = −600), A soldier on it from
  tick 0: after 600 steps `m` = 0, owner none, `PointNeutralised(0, B)`; after 1,200, owner A.
- **T-SCN-3 (who counts):** with A soldier on the point and B soldier at (105, 100): `m` stays 0 for
  200 steps. Then B's soldier is killed: `m` rises from the next step. Separately: an A MBT alone on the
  point: `m` stays 0; an A soldier at exactly (110, 100) (distance 10 = radius) counts; at (110.01, 100)
  does not; a dead A soldier does not. With #85: a broken A squad on the point does not count; a pinned
  one does.
- **T-SCN-4 (decay home):** A captures half (`m` = 300 after 300 steps), then is removed (killed): `m` =
  0 300 steps later and stays 0. A point owned by A, pushed by B to `m` = 200 (400 steps), then B removed:
  owner stays A all along, `m` = 600 after 400 more steps.
- **T-SCN-5 (bleed):** three points, owners A, A, B at start, no one on any point. B's tickets after 40
  steps: 299; after 12,000: 0, and that step sets outcome `won` A, reason `tickets`, with one
  `MatchEnded`. Owners A, A, A: B at 0 after 4,000 steps. Owners A, B, none: no one bleeds in 1,000 steps.
- **T-SCN-6 (annihilation):** kill B's only soldiers (both) on the same step: outcome `won` A,
  `annihilation`, that step. Kill both sides' last soldiers on the same step: `draw`, `annihilation`.
- **T-SCN-7 (time):** time limit 2,000 ticks, owners A, A, B: after 2,000 steps B has 250 tickets, A 300:
  `won` A, `time`. Owners A, B: `draw`, `time` at 2,000. Nothing ends at 1,999.
- **T-SCN-8 (frozen after the end, hash, replay):** after T-SCN-5's end, 200 more steps change no meter,
  owner, ticket or outcome and emit no point or match events, while soldiers still move under orders.
  `stateHash()` differs when only `m` of one point differs. The same commands give the same hash run twice
  and on Linux and Windows (CI cross-platform check).
- **T-SCN-9 (map 01 load):** loading `scenario_demo.json` gives 3 points in file order farm, village,
  ridge; tickets 300 / 300; farm owner player 0 `m` = +600, village none `m` = 0, ridge owner player 1
  `m` = −600; `C` = 600, `bleed_ticks` 40, time limit 36,000. A scenario with `victory` and three sides,
  or a point `owner` that is not a side's player, or `mode` other than `control`, fails the load
  (nothing spawned). The demo scenario without its `victory` block loads with no win condition.

## 12. Not in M1
Other modes (assault/defend with one attacker, annihilation-only, hold-all sudden win: campaign battles use
assault, meeting, relief and raid, `campaign-battles.md` §5, #270); points that give
resources or reinforcements; capture rate by number of men; vehicles contesting; points that need a
specific unit type; per-point ticket values; a "last stand" rule when tickets are low. Each is a data
field or a mode later, once playtests ask for it.
