# Squad formation rules (v4: #9, #143, #76, #159 and #810 built; #1346 designed in §14)

*Formation movement is built (#9, PR #77, `World::updateFormations()` in `simcore/src/world.cpp`), but its
numbers are placeholders in `WorldConfig`. This page moves them into `data/formations.csv` (#76) and fixes
two behaviours found while writing it down (§3.4, §4.3). Moving along A* paths on a map is built (#143,
PR #156) and recorded in §10 (#145). Taking cover when a squad halts is designed in §11 (#159). Background
and sources: `docs/research/11-formations.md`, `docs/research/17-taking-cover.md`; the model is Jurney's
Company of Heroes squad formations (`docs/research/03-unit-ai-and-simulation.md` §3.2). Where a rule says
"(built)" or "(#N)", that is its state. Walking along cover and running to it together is §14 (#1346, designed).*

Design aim: **a squad reads as a squad, not a blob and not a crowd.** Spread out enough that one burst
or shell does not take the whole squad, close enough to fit a street, a hedge line or a building's
cover. Followers flow ahead with the leader instead of trailing in a conga line, and a casualty makes
the squad close up, not reshuffle. Realistic in shape, fun first in the numbers (each bent number says so).

## 1. Terms
| Term | Meaning |
| --- | --- |
| tick | 1/20 s (`kTicksPerSecond = 20`) |
| leader | the member who walks straight to the order's destination; everyone else follows it |
| follower | every other living member |
| heading | unit vector the formation faces: toward the point `lead_s` ahead along the leader's route, turning at most `turn_rate_deg_s` (§4.1) |
| formation frame | x metres to the right of the heading, y metres forward (negative = behind the leader) |
| slot | a follower's place in the formation, numbered 1, 2, 3, …; slot 0 is the leader at (0, 0) |
| rank | `(slot + 1) / 2` in integer division: slots 1–2 are rank 1, 3–4 rank 2, … |
| side | odd slots are on the right, even slots on the left |
| behind | how far a follower is behind its slot, measured along the heading only (m; negative = ahead) |

## 2. Data: `data/formations.csv` (#76; read by simcore from #104)
One row per shape. `Auto` (the default order) has no row: it resolves to `wedge` until the sim can
see terrain (§7). Validated by `data/schema/formations.schema.json` (wired into `validate.py` by #102).

| Column | Unit | Meaning | line | wedge | column |
| --- | --- | --- | --- | --- | --- |
| `side_spacing_m` | m | sideways per rank | **3** | **3** | 0 |
| `back_spacing_m` | m | behind the leader per rank (wedge) or per slot (column) | 0 | **2.5** | **3** |
| `lead_s` | s | slots are placed around where the leader will be this far ahead | 2 | 2 | 2 |
| `pace_band_m` | m | distance over which a follower's speed factor reaches its limit (§4.3) | 2 | 2 | 2 |
| `hurry_factor` | × | speed multiplier, well behind the slot | 1.25 | 1.25 | 1.25 |
| `ease_factor` | × | speed multiplier, well ahead of the slot | 0.75 | 0.75 | 0.75 |
| `turn_rate_deg_s` | °/s | most a moving formation's heading turns per second (§4.1, #417) | 90 | 90 | 90 |
| `reslot_deg` | ° | a move order turning the squad more than this re-assigns slots by nearest man (§3.3, #420) | 60 | 60 | 60 |
| `wide_ranks` | ranks | wedge: the first this many ranks widen the arrowhead, later ranks trail straight behind (§13.2, #821) | 0 | **2** | 0 |
| `jitter_m` | m | each follower's fixed per-man slot offset, each axis within ± this (§13.2, #821) | 0.75 | 0.75 | 0.75 |

Shipped in #821 (§13.2): the tight spacings above, `wide_ranks` and `jitter_m`.

Per-row rules (schema): `line` has `back_spacing_m = 0`; `column` has `side_spacing_m = 0`; the other
spacing is > 0; `wedge` needs both > 0. `hurry_factor` 1–2, `ease_factor` in (0, 1], `pace_band_m` > 0,
`lead_s` 0–5, `turn_rate_deg_s` > 0 and ≤ 572 (above that the sim's per-tick cap of 0.5 rad binds,
§4.1), `reslot_deg` 0–90 (§3.3). Pacing and turning are per row so a shape can be tuned on its own later
(a column on a road may want a tighter band); today all three rows carry the same values.

These are the #77 placeholders unchanged (field mapping in #104), plus #411's turn rate and #420's re-slot angle (#417). Why they are what they are: §8.
**Until #104 lands, simcore reads none of this file**: it uses the `WorldConfig` defaults, which equal these values
(`formationTurnRate` 1.5708 rad/s ≈ 90 °/s; `formationReslotCos` 0.5 = cos 60°), so editing the CSV changes nothing in the sim yet.

## 3. Shapes and slots
### 3.1 Slot offsets (built)
For follower slot `s` ≥ 1, with `r = (s + 1) / 2` (integer) and `side = +r` if `s` is odd, `−r` if even:

| Shape | Offset (x, y) in the formation frame |
| --- | --- |
| line | (`side × side_spacing_m`, 0) |
| wedge | (`side × side_spacing_m`, `−r × back_spacing_m`) |
| column | (0, `−s × back_spacing_m`) |

To world metres for heading `h = (hx, hy)`: right of `h` is `(hy, −hx)`, so
`world = (hy, −hx) × x + h × y`. No trigonometry (ADR-0003).

### 3.2 What a 9-man squad looks like (the largest infantry squad in `units.csv`)
| Slot | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| line | (5, 0) | (−5, 0) | (10, 0) | (−10, 0) | (15, 0) | (−15, 0) | (20, 0) | (−20, 0) |
| wedge | (5, −5) | (−5, −5) | (10, −10) | (−10, −10) | (15, −15) | (−15, −15) | (20, −20) | (−20, −20) |
| column | (0, −4) | (0, −8) | (0, −12) | (0, −16) | (0, −20) | (0, −24) | (0, −28) | (0, −32) |

Footprint: line 40 m wide; wedge 40 m wide × 20 m deep; column 32 m long. A 3-man team: line or
wedge 10 m wide, column 8 m.

### 3.3 Who gets which slot
- **Built (#77):** every tick, the living followers in member order take slots 1, 2, 3, … .
- **Designed (#106):** followers keep their side. Each soldier gets a `side` at spawn (the k-th member,
  k ≥ 1, is right if k is odd, left if even: the same slots a fresh squad gets today). Each tick, in
  **line and wedge**, the living right-side followers in member order take slots 1, 3, 5, …, and the
  living left-side followers take 2, 4, 6, …. In **column**, all living followers in member order take
  1, 2, 3, … (single file: closing up never crosses). `side` is sim state and goes into `stateHash()`.
  Sides are not rebalanced: a squad that loses its right arm walks as an echelon (revisit at playtest).
- **Built (#420; angle in data from #104, #417): nearest man on a big turn.** When a Move order is given
  (`orderMove`), let `dir` = (target − leader) / |target − leader| (skip if that distance ≤ `arriveRadius`). If
  `dot(heading, dir) < cos(reslot_deg)`, i.e. the order turns the squad by **more than** `reslot_deg`:
  1. lay out slots 1..k (k = living followers) around the leader's current position along `dir`;
  2. give the followers (rows in ascending member index) the assignment that minimises the **sum of squared
     distances** from where each man stands to his slot (Kuhn-Munkres; exact ties: the lower member index
     takes the lower slot);
  3. store it as the squad's slot order (`Squad::slotOrder`, in `stateHash()` and the snapshot) and **snap the
     heading to `dir`** at once, so each man walks straight to his new slot.

  From then on the slot order holds (the dead drop out of it, as in the built rule) until the next big turn.
  A turn of exactly `reslot_deg` or less keeps the slots and turns at `turn_rate_deg_s` (§4.1). Path corners
  never re-slot (they are not orders). Skipped: a squad with a man inside a building (exits keep their order,
  `buildings.md` §10.2) and a squad with fewer than 2 living followers. `cos(reslot_deg)` is computed once at
  load with the sim's deterministic cosine series (`cosDegreesSeries`, accurate for 0–90°, hence the schema's
  90 cap), never in the step.

  **Worked example (3-man wedge).** Leader at (0, 0) facing north (0, 1); right of north is (1, 0), so slot 1
  (5, −5) is at (5, −5) and slot 2 (−5, −5) at (−5, −5): member 1 stands east, member 2 west. Order to
  (0, −50): `dir` = (0, −1), dot = −1 < cos 60° = 0.5 → re-slot. Facing south, right is (−1, 0): slot 1 is at
  (−5, 5), slot 2 at (5, 5). Squared distances: member 1 → slot 1 200, → slot 2 **100**; member 2 → slot 1
  **100**, → slot 2 200. Best total 200: member 2 takes slot 1 and member 1 slot 2 (slot order 2, 1). Each man's new
  slot is 10 m away on his own side; with the built order each slot would be 14.1 m away and the men would
  cross. The same order 50° off (dot = cos 50° ≈ 0.643 ≥ 0.5): no re-slot, the wedge turns at 4.5° per tick
  (about 0.56 s).
  **With #106 (designed, not built):** a re-slot also sets each man's `side` to his new slot's side, so the
  side rule and the slot order never disagree.

### 3.4 Why #106: the built rule makes a casualty reshuffle the squad
Under the built rule, any death moves every later follower down one slot, and that flips its side.
Nine-man wedge, member 1 (slot 1) dies: members 2–8 run **10, 15.8, 20, 25.5, 30, 35.4 and 40 m**
sideways across the formation. With #106, members 3, 5, 7 each move 7.07 m up their own arm and the
left arm does not move. Worked numbers for leader death and column: §5 examples 5–6.

### 3.5 Leader succession (built)
The leader is the **lowest living member index**. Checked at the start of every formation update; when
the leader is dead, the next living member in index order leads. The new leader keeps walking to the
same destination from where it stands, and the slots are placed around it, so the whole formation
re-centres on it. When every member is dead, the squad has no leader and does nothing.

## 4. Movement (per moving squad, in squad order, every tick, before soldiers move)
### 4.1 Leader and heading (built; turn rate in data from #104)
Goal = the order's destination (on a map, the next waypoint of its path, §10). Walks at `soldierSpeed`
(1.6 m/s, times the pace's `speed_mult`), factor 1 always.

**Heading (built, #411; turn rate to data, #417).** Each tick of a move, the squad faces the point
`predicted` (§4.2): `ahead` metres along the leader's **route** (round the path's corners, not straight on
along the current leg). If `look = predicted − leader` is longer than `arriveRadius` (0.25 m), the heading
turns toward `look / |look|` by at most
```
max_turn = min(turn_rate_deg_s × π / 180 × tick_s, 0.5)     radians this tick (tick_s = 0.05)
```
and lands exactly on it when the angle left is smaller. Otherwise the heading is unchanged, so a halted
squad keeps facing the way it came. The degrees-to-radians step is done once at load (no trigonometry in the
step, ADR-0003); the turn itself is the built `turnToward`.

Worked numbers at 90 °/s: `max_turn` = 1.5708 × 0.05 = **0.0785 rad = 4.5° per tick**. A path corner of 45°
takes 10 ticks (0.5 s); an about-turn (180°) takes 40 ticks (**2 s**). The 0.5 rad cap binds from
10 rad/s = 573 °/s: the schema stops at 572, so every allowed value means what it says.
Why a cap at all: swinging every slot at once at a corner walked the men on the arms backwards across the
formation (#411: soldiers with 3+ walk-backs on slice seed 1, first 6,000 ticks, 34 → 8 with the cap).

### 4.2 Follower goals (built; numbers from data in #104)
```
ahead     = min(soldierSpeed × lead_s, distance(leader, destination))
predicted = leader + heading × ahead
goal(f)   = predicted + world(offset(slot(f)))
```
The goal is the slot around where the leader *will be*, so followers walk alongside instead of
chasing the leader's back. `ahead` stops at the destination, so once the leader is there the slots
are the halt positions. Followers walk straight at their goal (no pathfinding of their own yet: §7).

### 4.3 Follower pace
`behind(f) = dot(leader + world(offset(slot(f))) − pos(f), heading)`: measured against the slot around
the leader's **current** position, along the heading only (sideways shuffling never changes pace).
Speed = `soldierSpeed × factor`.

**Built (#77):**

| behind | factor |
| --- | --- |
| > `pace_band_m` | `hurry_factor` |
| 0 … `pace_band_m` | 1 |
| < 0 | `ease_factor` |

Flaw (measured with a replica of `updateFormations`, one wedge follower 4 m behind its slot, leader
marching straight): it closes to 2.00 m in 5 s, then walks at the leader's speed and stays **1.98 m
behind for ever**. Any squad that falls behind once (spawn, a turn, an obstacle) stays stretched by up
to 40 % of its spacing.

**Designed (#105):** proportional, same three numbers.
```
behind >= 0: factor = 1 + min(behind / pace_band_m, 1) × (hurry_factor − 1)
behind <  0: factor = 1 − min(−behind / pace_band_m, 1) × (1 − ease_factor)
```
| behind (m) | 4 | 2 | 1 | 0 | −0.5 | ≤ −2 |
| --- | --- | --- | --- | --- | --- | --- |
| factor | 1.25 | 1.25 | 1.125 | 1 | 0.9375 | 0.75 |

Inside the band the gap shrinks with time constant `pace_band_m / (soldierSpeed × (hurry_factor − 1))`
= 2 / (1.6 × 0.25) = **5 s**. Replica: 4 m behind → 2.00 m at 5 s → 0.73 m at 10 s → 0.10 m at 20 s.
One metre ahead → 0.37 m ahead at 5 s → 0.02 m at 20 s. Leaders and vehicles keep factor 1.

### 4.4 Halt and stop (built)
When the leader reaches the destination, followers keep walking to their slots (the halt positions)
at their pace factor. The move ends (`moving = false`) on the first tick every living member is within
`arriveRadius` of its goal; from then on the squad's formation is not updated, so **a halted squad does
not close up** after a casualty (only a moving one does). A Stop order ends the move at once, everyone
where they stand.

## 5. Worked examples (wedge, 5 m spacing, `soldierSpeed` 1.6 m/s, tick 0.05 s)
1. **Offset to world.** Heading east `h = (1, 0)`: right = `(0, −1)`. Slot 1 `(5, −5)` →
   `(0, −1) × 5 + (1, 0) × (−5)` = **(−5, −5)**: 5 m behind and 5 m south (to the right when facing
   east). Heading north `(0, 1)`: right = `(1, 0)`, slot 1 → **(5, −5)**.
2. **Goal.** Leader at (100, 50), heading east, 100 m to go: `ahead = min(1.6 × 2, 100)` = 3.2 m,
   predicted (103.2, 50), slot 1 goal **(98.2, 45)**.
3. **Near the end.** Same, but 1.0 m to go: `ahead` = 1.0, predicted = the destination (101, 50), slot 1
   goal (96, 45) = its halt position.
4. **Pace.** Leader at (100, 50), heading east; slot 1 around the leader now is (95, 45). Follower at
   (92, 45): behind = 3 → factor 1.25 (both rules) → 2.0 m/s, 0.10 m per tick. Follower at (94, 45):
   behind = 1 → built 1.0, #105 1.125. Follower at (96, 45): behind = −1 → built 0.75, #105 0.875.
5. **Leader dies (#106).** Members m0–m8; m0 dies, m1 (at (5, −5) from m0) leads. Right = m3, m5, m7 →
   slots 1, 3, 5: relative to m1 they already stand there (0 m). Left = m2, m4, m6, m8 → slots 2, 4, 6, 8
   around m1: each moves (+5, −5) in the formation frame, 7.07 m. (Built rule: m2 takes slot 1, and everyone crosses.)
6. **Column, m3 dies.** Followers m1, m2, m4, m5, … take slots 1, 2, 3, 4, …: m4 onwards each close up
   4 m. Same in both rules.

## 6. Edge cases
| Case | Rule |
| --- | --- |
| Squad of 1 | It is the leader; no slots. |
| All followers dead | Leader walks alone, factor 1. |
| Everyone dead | No leader (`kNoSoldier`); squad skipped. |
| Destination nearer than `soldierSpeed × lead_s` | `ahead` = the remaining distance (§4.2), so goals never overshoot the halt. |
| Leader already at the destination when ordered | Heading unchanged; followers go to their slots around it. |
| Formation change mid-move | Next tick the slots use the new shape; followers walk to them at their pace. |
| Vehicle squads | One member, its leader: formations do nothing; vehicles ignore the pace factor (built). |
| Right side all dead (#106) | Left arm only; not rebalanced (echelon). |
| `lead_s` = 0 | Slots around the leader's current position (allowed; followers then trail). |
| `reslot_deg` = 0 | cos = 1 exactly, so every order re-slots and snaps unless `dot(heading, dir)` comes out at exactly 1; a straight-ahead order whose float `dot` rounds to just under 1 re-slots too. That is harmless (the men take the nearest slots of a formation facing the way it already faces) and deterministic (same floats on every platform, ADR-0003). Measured in §8: fewest walk-backs, slice tilts to EDP. |
| `reslot_deg` = 90 | Only orders more than 90° off re-slot. |
| Casualty after the halt | Nobody moves (§4.4). Closing up at rest belongs with "Arrival" (§7). |

## 7. Not yet (later issues, not part of #76)
- **Auto by terrain:** column on roads, wedge in the open (needs the sim to read terrain under the squad).
- **Slot deformation:** a short step-limited A* to the nearest reachable point to each slot, so a wedge
  squeezes through a gap (Jurney). Today followers walk straight and terrain is not checked.
- **Drift:** small per-soldier wander so lines do not look ruled.
- **Arrival:** reserve final spots, face the threat, prefer cover in the facing. *Cover and reserved
  spots are designed in §11 (#159); facing the threat on arrival is still later.*
- **Reinforcements:** a new member joins the shorter side (#106 keeps that easy).
- **Per-unit spacing** (e.g. a sniper pair tighter than a rifle squad): add an optional per-unit
  override only if playtests ask for it.

## 8. Why these numbers (detail and sources: `docs/research/11-formations.md`)
- **Spacing 5 m (fun first; real is about 10 m).** US Army fire-team doctrine gives about 10 m between
  soldiers in a wedge, less in close terrain or bad visibility. At 10 m a 9-man wedge would be 80 m
  wide, more than a city block, and squads would not fit the cover the maps give them. 5 m keeps the
  squad readable on screen and still keeps neighbours outside most of the near-miss suppression
  radius (6 m: a line neighbour 5 m away gets 1/6 of the near-miss share; in a wedge the nearest
  neighbour is 7.07 m away and gets none; `docs/design/combat.md` §4) while the 15 m casualty-shock radius still
  covers most of the squad, as it should.
- **Column 4 m** (tighter than the 5 m of the open shapes): columns are for roads and streets, where
  frontage is the constraint.
- **Lead 2 s** (Jurney: followers aim at slots around the leader's position about 2 s ahead): 3.2 m at
  walking pace, enough that the squad moves as one body.
- **Turn rate 90 °/s (fun first).** A real fire team changes direction about as fast as men can turn and
  step off, a second or two for a full about-face. 90 °/s gives 2 s for 180°: slow enough that a path's
  corners turn the wedge early and smoothly (the arms swing round instead of the men crossing over, #411),
  fast enough that a squad ordered back the way it came faces the new way before it has walked a body
  length (1.6 m/s × 2 s = 3.2 m, the same as `lead_s`'s look-ahead). Faster tends back toward the uncapped
  swing that caused #411's walk-backs; slower (45 °/s, 4 s for an about-turn) should read as sluggish. Only
  90 °/s was measured (#411); other values are judgement, to revisit at playtest.
- **Re-slot at 60° (lead ruling on measurement, #420).** 100 slice seeds, AI vs AI, `--reversals 6000`
  (walk-backs / soldiers with 3+ walk-backs / ADC–EDP wins): no re-slot 9,126 / 731 / 42–58; re-slot + snap
  at 0° 5,410 / 458 / 34–66, 45° 5,636 / 450 / 38–62, **60° 6,140 / 469 / 40–60**, 90° 7,293 / 573 / 43–57
  (PR #436, on its base before merge). 60° has the fewest walk-backs among the angles that keep the slice
  within 40/60 (about ±5 of noise at 100 seeds); smaller angles cut walk-backs further but tilt the slice to
  EDP. Realism: a squad told to go roughly the way it faces keeps its order; told to go back or hard sideways,
  the men take the nearest position, as real fire teams do.
- **Hurry 1.25×** (2.0 m/s): a jog to regain position, not a sprint. **Ease 0.75×** (1.2 m/s): a visible
  check in stride. **Band 2 m**: under half a spacing, so a slot error smaller than this is never more
  than a gentle correction.

## 9. Build order (sim issues)
1. **#102** (role:lead) validate `formations.csv` against its schema. After this design PR.
2. **#104** (role:sim) load `formations.csv`, delete the `WorldConfig` placeholders. Same numbers, same
   rules: reference hashes unchanged, with one known exception: `turn_rate_deg_s` 90 converted at load is
   90 × π / 180 = 1.5707964 in `float`, not the placeholder's 1.5708, so every run where a formation's
   turn cap binds moves its hash. Accept that move in #104 and report it with an ablation (placeholder set to
   the converted value gives back the #104 hashes); a test pins the loaded rate to 90 × π / 180.
   `reslot_deg` 60 goes through `cosDegreesSeries` (`vehicles.md` §4.6), which need not give exactly the
   placeholder's 0.5: same treatment (report any hash move with the ablation; a test pins the loaded cosine to
   within 1e-6 of 0.5).
3. **#105** (role:sim) proportional pace (§4.3). Hashes change.
4. **#106** (role:sim) followers keep their side (§3.3). Hashes change. Independent of #105.

## 10. Moving on a map: paths (built, #143; recorded by #145)

*Built in PR #156 (`orderMove`, `takePaths`, `followerGoal`, `blockedStep` in `simcore/src/world.cpp`;
`pathWaypoints`, `walkClear` in `path.cpp`). These rules were agreed between the sim lane and the lead while
building, and are recorded here as design. Only a World with a gameplay grid uses them; a gridless World
(the benchmarks, the demo plain) keeps the straight-line move of §4. Vehicles on paths: `vehicles.md` §9.*

### 10.1 The rules
1. **Destination.** A `Move` (or a broken squad's fall-back, `combat.md` §4.4) clamps its point into the
   map at the edge cell centres. If the point's cell cannot be entered with the leader's mobility (foot, or
   the vehicle's), it moves to the centre of an enterable cell in the first of the `goalSnapCells` (16)
   Chebyshev rings round it that has one; within that ring the cell nearest the **leader's cell** wins
   (squared distance in whole cells), ties lowest y, then lowest x (built, #174, PR #505:
   `World::snapGoal`). No such cell, the leader off the
   grid, or an A* result of `NoPath` / `ExpansionLimit` → the squad halts where it stands and the
   `MoveFailed` event (squad) is emitted (`hud.md` toast).
2. **Waiting.** The leader's path is an A* request (leader's cell → destination cell, leader's mobility; on foot
   and not in a hurry it also asks for covered ground, §14.2, #1364).
   While it is queued or searching, the squad holds where it stands (goals = where each member comes to
   rest) and the move cannot end. A newer order or a Stop cancels a queued request; a request already
   being searched finishes and its result is dropped.
3. **Budget.** `WorldConfig::pathExpansionsPerTick` (20,000) A* node expansions per tick over all requests,
   in submission order; `pathMaxExpansions` 0 (no cap per request). Engine settings, not balance data.
4. **Waypoints.** `pathWaypoints()` keeps the second cell, every cell where the direction changes, the
   second-to-last cell, and then the exact destination. Collinear runs are compressed; there is **no
   string-pulling** (each segment is a hop to a neighbour or one straight or diagonal run of path cells).
5. **Leader.** Walks to `path[pathNext]` and moves on to the next waypoint within `arriveRadius`; the
   heading points at the current waypoint; `ahead` (§4.2) is clamped by the remaining *path* length, so
   halt slots are right at the end. If the leader dies mid-path, the move is re-ordered from the new leader
   (it waits for a fresh path).
6. **Followers.** Slots hang off the leader as in §4.2. If the straight walk (`walkClear`, the ray walk of
   `combat.md` §1.1 over passability) from a follower to its slot goal crosses a cell it cannot enter,
   its goal this tick is the **latest** of the leader's waypoints `path[pathNext − 4 .. pathNext]` (from
   `path[0]` early on) it *can* walk straight to (a breadcrumb back through the gap the leader used);
   none → the slot goal stays. A slot goal on a cell the follower cannot enter first moves to a cell
   found by rule 1's ring search, nearest the **follower's** cell (built, #174, PR #505:
   `World::followerGoal`, `kBreadcrumbReach` = 4).
7. **Blocked steps.** On a grid a soldier on foot never steps into a cell it cannot enter, or off the map:
   the step is tried whole, then along x only, then along y only, else it stays put. A diagonal cell
   change also needs both side cells enterable (no squeezing between two blocked corners).
8. **Arrival.** The move ends when the path is found, its last waypoint is reached, and every living
   member is at its goal, where a follower that rule 7 kept from moving at all this tick counts as there
   once the leader is.

### 10.2 Review as design (#145)
Read as a player would see them, rules 1–8 are sound except two cases, filed as sim follow-ups. Both
are built (#174, PR #505) and folded into rules 1 and 6 above; the table keeps the reasons:

| # | Rule | What the player sees | Proposed fix | Issue |
| --- | --- | --- | --- | --- |
| P1 | 1 (snap ties) | Click on a house: the squad goes to its **south-west** corner (lowest y, then x), even when it came from the north, and walks round the house to get there | Within a ring, the lowest squared distance to the **leader's cell** wins; then lowest y, then x | #174 |
| P2 | 6 (breadcrumbs) | A follower whose slot falls inside a building can see none of the recent waypoints, and the oldest one it can see may be the start of the path: on map 01 (demo forces, everyone ordered to the farm at 206, 385), at tick 4,000 a follower at (210.3, 340.9) beside the farm wall had its goal at (201, 63), **278 m back** at the start | (a) a slot goal on a cell the follower cannot enter first snaps to the nearest enterable cell (rule 1's ring search, ties by distance to the follower); (b) breadcrumbs look back at most 4 waypoints before `pathNext`; none clear → the (snapped) slot goal, and rule 7 keeps the follower out of the wall | #174 |

Neither changes a rule's shape, only its tie-break or reach; both change map-run hashes.

## 11. Taking cover when halted (#159, designed)

*Found by #131: in a 4,800-tick map 01 battle (410 shots) no shot met heavy cover, because soldiers
halt where their slot falls and cover only counts within `cover_reach_cells` (4 m, `combat.md` §3.1).
This section makes each soldier of a halting squad step to the nearest cell that protects it, if one is
near. Numbers in `data/combat_rules.json` → `take_cover`. Research, prototype and the ablation behind
every rule: `docs/research/17-taking-cover.md`.*

Design aim: **a squad that stops uses the ground it stopped on.** Men who halt beside a wall get behind
it; men who halt in a wood or a farmyard, or hidden behind a hedge, stay put. Nobody leaves cover or
walks toward the enemy to find "better" cover, and nobody gets up under fire to shuffle (the player
decides that with Move or Fall back). **Realism vs fun:** real infantry at a halt drop into the nearest
cover facing the threat (research §1); the prototype showed that moving under fire, or leaving a spot
the enemy cannot see, costs lives, so the rule only ever moves a man from worse to better.

### 11.1 Terms
| Term | Meaning |
| --- | --- |
| seeker | a living member whose class has `uses_cover: true` (infantry, engineers; generic soldiers count as infantry). Vehicles and every other class never take cover |
| threat point Q | one point per squad per halt (§11.3); `Qc` = its cell |
| rank(c) | how well cell c protects against Q: **2** if `coverAgainst(c, Qc).cover` is heavy **or** `losOpacity(c, Qc) ≥ 1` (Q cannot see c: "hidden"); **1** if the cover is light; **0** otherwise (`combat.md` §3.1 and §1.2, exactly as built, `uses_cover` true) |
| cover cell | per soldier: the cell it has taken cover in, or none. Sim state |
| reserved | a cell is reserved when it is the cover cell of any **living** soldier (any squad, either side) |

### 11.2 When a squad takes cover
A squad takes cover in the step where it **halts**: `moving` goes from true to false, or it gets a
`Stop` (even when it was already halted: X is also "take cover here"). The reasons:
1. arrival (§4.4, §10.1 rule 8), including a broken squad's fall-back run arriving;
2. `Stop` (built), whether it was moving or not;
3. rallying (`combat.md` §4.4: the built rule stops the squad where it is);
4. `MoveFailed` (§10.1 rule 1);
5. the careful pace's halt on contact (`orders.md` §3 rule 4, #118), once built: an ambush advance that
   halts drops its men into the hedge line;
6. a halted squad with a man beside a vehicle that has just brewed up (`wrecks.md` §5.4, #1319, designed): the heat
   drives him out.

It does **not** take cover on spawn, while moving, while waiting for a path, or because it comes under
fire while halted (§11.6). Squads that halt in the same step take cover in **squad index order** (the
order the step processes them), so reservations are deterministic.

**Rallied squads do not resume their last order** (#159 asks). They hold where they rallied and take
cover. Resuming would walk them back into the fire that broke them; the player gives the next order. The
card says `Holding` / `Taking cover` (§11.7), so the squad does not look stuck.

### 11.3 Threat point Q (per squad, at the halt)
First that applies (the same order as `orders.md` §6's fall-back threat, plus a fall-through):
1. the `lastThreat` of the living member with the **highest suppression value > 0** that has one (ties:
   lower soldier index): who is shooting at us now;
2. the position of the living enemy ground soldier **spotted by the squad's side** that is nearest the
   centroid of the squad's living members (squared distance; ties: lower soldier index);
2a. **the final heading** (#910, `orders.md` §5.1): when the squad's last `Move` carried one and nothing since has
   cleared it, `centroid + finalHeading × guess_ahead_m`: the player said which way to face, which beats a
   guess from the map and loses only to a real threat (rules 1-2). It is a guess (`guessed`), like rules 3-4,
   so a man in light cover stays (§11.4 step 2). Numbered 2a so the §11 references to rules 3 and 4 stand;
3. **guessed from the enemy's start zone** (#219): toward the nearest cell of an enemy side's
   `start_zone` (below), `guess_ahead_m` (100 m) from the centroid: where the enemy came from;
4. **guessed from the heading:** `centroid + heading × guess_ahead_m`: the way the squad was going. Only
   when rule 3 gives nothing (no scenario zones, as in unit tests and `--demo`, or the squad stands in an
   enemy zone).

**Rule 3 exactly.** The World holds every scenario side's `start_zone` (§11.8). A side is an enemy when its
`player` differs from the squad's owner. Its **zone cells** are the cells whose centre is inside the
polygon (`maps.md` rule P), computed once when the World is built. Over every enemy side (lower `player`
first) and its zone cells in rule P order (y outer, x inner), take the cell z whose centre `zc` has the
smallest `(zc.x − centroid.x)² + (zc.y − centroid.y)²`; ties keep the first (strict `<`). Then:
- if no enemy side has a zone cell, or `cellOf(centroid)` is a zone cell of **any** enemy side: rule 3
  gives nothing, use rule 4;
- else `Q = centroid + (zc − centroid) × (guess_ahead_m / |zc − centroid|)`. `|zc − centroid| ≥ 1` m
  here (the centroid's cell is not z, so z's centre is at least one cell half-width away on one axis), so
  the division is safe.
Any method that finds the same z may be used (e.g. the nearest point of a rectangle zone, checked against
the scan in a test); the scan is ≤ 512 × 512 cells once per halt with no spotted enemy, which is cheap
enough (hold_wall's EDP band: 30,720 cells).

Why the zone and not the heading: the heading is the direction of the **last leg**, however short. A
3 m step back, a sideways shuffle, or a path's final diagonal set it, and with it the side of a wall the
men chose: in #219, a 4 m step south-west sent two men over the hold_wall wall to the enemy side. The
player always knows where the enemy started (the zones are drawn on the deployment map), so the squad may
too: this reads no hidden knowledge (`opponent-ai.md` knowledge firewall). **Realism vs fun:** real
infantry at a halt orient on the known enemy direction ("the front"), not on the last bound; fun first
because men who face the wrong way look broken.

Q is stored on the squad (`coverThreat`, sim state) for the HUD (§11.7). With rules 3 and 4, Q is a
guess, so only seekers with rank 0 at their current cell may move (§11.4 step 2): a guessed threat never
pulls a man out of light cover or out of a hidden spot.

### 11.4 Each seeker's choice
For each seeker m of the squad, **in member order** (reservations by earlier members apply to later ones):
1. `at` = m's current cell. `here` = rank(at).
2. If `here = 2`, or Q is guessed (rule 3 or 4) and `here ≥ 1`: m stays; its cover cell = `at`. Next member.
3. **Candidates** = every cell c with Chebyshev distance ≤ `radius_cells` (8 cells = 16 m) from `at`
   such that: c is in the grid; c is passable on foot; c has **no feature** (men take cover *behind* the
   wall, not on it; standing on a feature cell would count that feature from every direction); c is not
   reserved by another soldier; the straight walk from `at` to c is clear (`walkClear(at, c, Foot)`,
   the same check as breadcrumbs, §10.1 rule 6); and **no cell of that walk has a feature** (#219): the
   cells `walkRay(at, c)` visits (`combat.md` §1.1: `at` itself is not visited, c is, and both side cells
   at an exact corner are), none with `featureOfCell ≠ None`. Men never climb over a wall, hedge or wreck
   (or squeeze diagonally between two of its cells) to take cover: the walk stays on their side of it. A man standing on a feature
   cell may still step off it, since `at` is not checked.
4. **Best** = the candidate with the highest rank; ties: smallest `(c.x − at.x)² + (c.y − at.y)²`, then
   lowest y, then lowest x.
5. If best exists and rank(best) > `here`: m's cover cell = best, and m's goal = the centre of best. Else m
   stays; its cover cell = `at`.

`at` itself is never a candidate when it holds a feature or is reserved by someone else; a man standing
on a wall cell keeps it (rule 2 or 5 "stays"). A soldier that stays still reserves its cell, so a later
member does not pick the cell under a comrade.

The seeker walks to its goal with the normal walk (built `moveOne`): `soldierSpeed` × its suppression
`speed_mult` (a pinned man crawls at 0.32 m/s), blocked steps as §10.1 rule 7. The squad stays halted
(`moving` false) the whole time; nothing waits for the seekers to arrive.

**Cost.** Once per halt, not per tick: (2 × 8 + 1)² = 289 candidates per seeker, each a `coverAgainst`
walk of at most 3 cells, plus `losOpacity` (up to ~200 cells to Q) only for candidates that are not
already heavy. The sim may visit candidates in the tie order of step 4 and stop at the first one of rank
2 that passes step 3 (no later candidate can beat it): the result is the same. Reserved cells: build a
sorted list of the living soldiers' cover cells once per halting squad (O(n log n)), not a scan per
candidate. Prototype: average tick time unchanged (`docs/research/17-taking-cover.md` §5).

### 11.5 Giving cover up
A soldier's cover cell is cleared (set to none):
- by any order that makes its squad move: `Move`, a re-order from a new leader (§10.1 rule 5), a broken
  squad's fall-back; later `Face` and `FallBack` (#120) the same way;
- when the soldier dies (a dead soldier's cover cell no longer reserves anything; clear it at death).
Nothing else clears it: a squad that halts again (a second `Stop`) runs §11.4 again from where its men
are, and a man in cover counts his own reserved cell as `at` (it is not "reserved by another").

### 11.6 What is deliberately not in it
- **No re-seek under fire** (*replaced by §13.4, #810: a halted squad under fire re-seeks over 6 m, once per
  5 s, at a run; the text below is the #159 history*). The prototype tried two versions, each at most every 5 s: only the men in
  the open who were shot at (hedge scenario 84 dead vs 75 over 10 seeds, wall 81 vs 75), or the whole
  squad (farm 95 vs 42). A man who stands up to move is seen (posture `moving`) and crosses open ground.
  The player moves a squad that is caught badly. Revisit with stance (prone) and a "flanked" rule.
- **No facing on arrival**, no choice of a *firing* position over a hidden one (rank 2 treats "behind a
  building" and "behind a wall" alike). Later, with firing arcs and garrisons.
- **No line-of-sight from the soldier to Q as a requirement**: a man may take cover where he cannot shoot
  back. Fun first: survival over firepower, which the player can override with a Move.

### 11.7 What the player sees (adds to `hud.md`)
- **Order label** (`hud.md` §5.3): new rule between 4 and 5: `Taking cover` while the squad is halted and
  any living member is **walking to cover**: he has a cover cell, his goal is that cell's centre (within
  0.01 m, so float noise does not matter), and he is more than `arriveRadius` (0.25 m) from it. Small card
  word: `Cover`. Only men §11.4 rule 5 *sent* to a new cell qualify: a man who stays (rules 2 and 5
  "stays") keeps the cell he stands in as his cover cell but not its centre as his goal, so he never counts
  (reading only the distance would leave nearly every halted squad on `Cover` for good: PR #204, #210).
  Examples: sent to a cell 6 m away → `Taking cover` until he is within 0.25 m of its centre, then
  `Holding`; stayed at (100.4, 116.5) in a cell centred (101, 117) → never; arrived, then a second `Stop`
  keeps him there (goal still the centre, distance ≤ 0.25 m) → not walking. A man that §10.1 rule 7 keeps
  from moving counts as walking until he gets there or the squad gets an order (§11.5): the label is honest
  about a man still trying.
  **The sim answers this itself** (built, #212 / PR #515; pure reads, no new state, no hash change):
  `World::soldierWalkingToCover(i)` is true when soldier i is alive, has a cover cell, his goal is within
  0.01 m of that cell's centre (`kCoverGoalToleranceM` in `simcore/include/simcore/world.h`; ≤, so exactly
  0.01 m counts) and he is **more than** `arriveRadius` from the centre (exactly 0.25 m is not walking).
  `World::squadTakingCover(s)` is true when squad s is not `moving` and any member is walking to cover:
  the label's whole condition. A moving squad is never taking cover, though one of its men may still
  answer true on his own. Neither read checks its index: pass indices from `squads()`. The HUD is to read
  `squadTakingCover` (#514, Post-slice); until then it works the same rule out itself (`IsWalkingToCover`
  in `Source/Contention/Public/ContentionHudModel.h`), so the label already shows.
- **Cover pip** on own squad icons (`hud.md` §7.1), right of the frame, 8 × 10 px: a **filled shield**
  when the squad is halted and at least half of its living seekers stand at rank 2 against the squad's
  `coverThreat`; an **outlined shield** when at least half stand at rank ≥ 1; nothing otherwise, and
  nothing for a moving squad or a squad with no `coverThreat` yet. Big card line 3 appends
  `· 6 in cover` (count of rank 2).
- **Close band** (`hud.md` §3, 12 m): a 4 px white dot under each own soldier at rank 2.
- Enemy squads show no cover pip (the player does not know).

### 11.8 New sim state and accessors
- Per soldier `coverCell` (cell index or none); per squad `coverThreat` (`Vec2`) and `hasCoverThreat`.
  All in `World::stateHash()`.
- `data/combat_rules.json` → `take_cover` `{radius_cells, guess_ahead_m}` loaded with the combat rules
  (already validated by the schema; `validate.py` checks the file). `radius_cells` 0 turns taking cover off
  (tests use it for isolation).
- Read-only for Unreal: `World::soldierCoverCell(i)` (`std::optional<CellXY>`), `squadCoverThreat(s)`
  (`std::optional<Vec2>`), and `World::soldierCoverRank(i)` → 0, 1, 2 (rank of the soldier's current cell
  against its squad's `coverThreat`; 0 when there is none or the class does not use cover). Pure reads.
  Also `World::soldierWalkingToCover(i)` and `World::squadTakingCover(s)` (`bool`, PR #515): §11.7.
- No new event, no new RNG draw.
- **Start zones (#219):** a new `WorldConfig` input, the scenario's sides (`player` and `start_zone`; a
  pointer to `LoadedScenario::sides` or a copy, as the sim lane prefers), absent by default. Absent or
  empty = no zones = §11.3 rule 3 never applies (every test without a scenario, `--demo`, the reference
  runs). simcli passes it with `--scenario`; Unreal's battle set-up passes it wherever it loads a
  scenario. It is fixed input, but it changes results, so it is hashed like the grid and victory
  config: a content hash of the zones (each side's `player`, then its points in file order) computed
  once at construction and added to `stateHash()` **only when zones are present**, so worlds without a
  scenario keep their hashes (`gridHash_`, `victoryHash_` pattern). Hashing the zone cells instead of
  the points is also fine; say which in the code. `ScenarioSide::startZone`'s comment "no rule reads it
  yet" goes.

### 11.9 Worked example (T-COV-4's map)
128 × 128 open grid; wall cells (x, 60) for x = 40..60. A one-man infantry squad at (101, 101) m is ordered
to (101, 111) m (cell (50, 55)); no enemies.
- Halt at (101, 111). Q is guessed: (101, 111) + (0, 1) × 100 = (101, 211), Qc = (50, 105).
- rank(50, 55): the walk north visits (50, 56), (50, 57) within 2 cells, no feature; open terrain; walls do
  not block sight → **0**. Guessed, but rank 0, so he may move.
- Candidate (50, 58): the walk visits (50, 59), (50, 60); (50, 60) is a wall 2 cells away → heavy, **rank 2**,
  distance² 9. Nothing nearer is rank 2: (50, 57) reaches only (50, 59); (49, 57) and (51, 57) (distance² 5)
  reach y = 59 only; the y = 58 cells other than x = 50 have distance² ≥ 10.
- He walks 6 m to (101, 117): 75 ticks at 1.6 m/s. Every shot from the north now has `hit_mult` 0.6 and half
  of the hits stop in the wall (`combat.md` §3.4: about 7× safer against a GPMG).

**Second example (#219, hold_wall).** `simcli --seed 1 --data data --map-file
data/maps/greybox_01/map.json --scenario hold_wall --advance-to 620,428`, and on tick 600 the ADC Weapons
Team (squad 2, men on cells (305..310, 218), just south of the wall on row 220) is ordered `Move 610,434`.
It halts at about tick 768 with centroid ≈ (612.5, 436.3); nobody is spotted (EDP is ~450 m north).
- **Before #219:** rule 4: the last leg pointed south-west, heading ≈ (−0.73, −0.68), Q ≈ (539.6, 367.9),
  behind the squad. Against that Q the cells north of the wall rank 2, the walk over the wall cell was
  passable (`features.csv` wall foot 3.0), and two men ended on row 221, the enemy side; the third kept
  the wall cell (610.4, 441.1) (T-COV-11).
- **Rule 3:** EDP's zone is y 904–1023 m. Its nearest cell to the centroid is (306, 452), centre
  (613, 905) (rule P: row 452's centre y 905 is inside, row 451's 903 is not; column 306 holds x 612.5).
  `zc − centroid` ≈ (0.5, 468.7), so Q ≈ (612.6, 536.3): due north, where the enemy is. The men take the
  rank-2 cells on row 218 south of the wall; nobody crosses (prototype, which aimed at the zone
  rectangle's nearest point (612.5, 904), 1 m from zc: (609.1, 436.8) cell (304, 218) and
  (618.9, 436.8) cell (309, 218), both rank 2; the third keeps the wall cell).
- **Step 3's new check alone** (heading guess kept) also stops the crossing, but the two men then stay at
  rank 0 on (305, 217) and (308, 216): no cover against a southern guess exists on their side. Both parts
  are needed (`docs/research/17-taking-cover.md` §7).

### 11.10 Tests the sim must pass (T-COV, continuing `combat.md` §3.5)
Unless stated: 128 × 128 grid (256 m), open terrain, wall cells (x, 60) for x = 40..60; generic soldiers
(infantry, unarmed); one-man squads of player 0 spawned at (101, 101) m and ordered on tick 0; combat rules
loaded with `take_cover` as shipped. "Ends at P" = within 0.25 m of P by tick 400 and still there at tick 600.
- **T-COV-4 (halt beside a wall):** ordered to (101, 111): the move ends, then the soldier ends at (101, 117)
  with cover cell (50, 58), and `moving` stays false after the halt. Isolation: with `radius_cells` 0, or 2
  (y = 58 is 3 cells away), he ends at (101, 111) with cover cell (50, 55).
- **T-COV-5 (known threat; already in cover):** add an enemy (player 1) soldier at (101, 201) m, stationary
  (100 m away at tick 0, 90 m at the halt; R = 400 × 0.6 = 240 m, so spotted from tick 0 on). Ordered to (101, 111): ends at (101, 117) as T-COV-4, and
  `squadCoverThreat` = (101, 201) (rule 2, not the guess). Ordered instead to (101, 117): it does not move
  after the halt; cover cell (50, 58).
- **T-COV-6 (reservation):** two one-man squads A (index 0) and B (index 1), both spawned at (101, 101), both
  ordered to (101, 111) on tick 0: they halt on the same tick. A ends at (101, 117), cover cell (50, 58);
  B ends at (99, 117), cover cell (49, 58) (distance² 10; (49, 58) and (51, 58) tie, lower x wins; its
  walk north reaches the wall at (49, 60)).
- **T-COV-7 (hidden counts as cover):** hedge cells instead of walls at (x, 60), x = 40..60. Ordered to
  (101, 111): he stays at (101, 111) (the hedge is 5 cells from him and 45 from Qc: not peeked, opacity 1,
  rank 2). Isolation: if rank ignored line of sight, he would move to (101, 117) (light cover, rank 1).
- **T-COV-8 (guessed threat keeps light cover):** every cell urban (light cover), walls as above. Ordered
  to (101, 111): he stays (rank 1, Q guessed). Add the enemy soldier of T-COV-5 (spotted: R = 400 × 0.6 ×
  (1 − 0.25) = 180 m ≥ 100 m): he moves to (101, 117) (known threat, heavy beats light).
- **T-COV-9 (walk must be clear):** walls only at (x, 60) for x = 54..60, and water cells (52, y) for
  y = 53..59. Ordered to (101, 111): he stays at (101, 111) (every rank-2 cell is east of the water and the
  straight walk crosses it). Isolation: without the water he ends at (109, 117), cover cell (54, 58)
  (distance² 25; its walk to Qc = (50, 105) visits (54, 59), (54, 60) first).
- **T-COV-10 (who, and giving it up):** after T-COV-4 settles, order a Move to (101, 101): its cover cell is
  none at once and it walks back. A vehicle squad (`adc_mbt`) ordered to (101, 111) gets no cover cell and
  `soldierCoverRank` 0. Kill the soldier of T-COV-6 A after it settles, then halt a third squad C the same
  way: C takes (50, 58) (a dead man reserves nothing).
- **T-COV-11 (Stop, feature cells, rally):** a soldier spawned on a wall cell, at (101, 121) m (cell
  (50, 60)), never ordered to move, then told `Stop`: it stays, cover cell (50, 60) (its own cell is rank 2
  although wall cells are never candidates). A squad of 4 generic soldiers spawned at (101, 111) m with
  every value set to 85 and `lastThreat` (101, 211) (the T-SUP-3 set-up of `combat.md` §4.6, threat to the
  north): it breaks and runs south; on the tick it rallies, every living member has a cover cell and
  `squadCoverThreat` = (101, 211) (§11.3 rule 1).
- **T-COV-12 (battle, the #131 gap):** `simcli --seed 1 --ticks 9600 --data data --map-file
  data/maps/greybox_01/map.json --scenario hold_wall --advance-to 620,428` prints `cover hits` > 0 (prototype: 8, from 531 shots;
  0 with `radius_cells` 0). The sim PR records the hash and reruns the 10-seed table of
  `docs/research/17-taking-cover.md` §3 for this scenario: ADC dead with taking cover must stay below
  without (prototype 75 vs 109; with #219's zone guess 72, cover hits 72 vs 55 over the same 10 seeds,
  `docs/research/17-taking-cover.md` §7). The #219 PR changes every `--scenario` hash (zones join
  `stateHash()`, §11.8), so the sim PR records all of them. The #131 run (`--scenario demo --advance-to 512,520`, 4,800 ticks) is
  fought on the move in open fields: the prototype moved 3 men and kept its counts (410 shots, 41 kills,
  51 hits, 0 cover hits); the sim PR records its new hash.
  **Since #682** (plots on map 01, `map01-plots.md`) the unit test checks this 10-seed table, not seed 1's
  ratio: over seeds 1-10, ADC dead with taking cover < without, and cover hits with > without. The seed-1
  check `3 × off < on` (lead ruling on #274) fails with the plots (on 8, off 6; main 7, 1): plot E1 as a
  whole moves the one-seed count (without its entries 11, 1), in a geometry the test calls chaotic. Measured with stock `simcli` (re-slotting on, as the
  line above), seeds 1-10, `radius_cells` 8 vs 0: ADC dead 89 vs 145, cover hits 88 vs 35 (main before #682:
  37 vs 129, 44 vs 6). In the unit test's own set-up (`tcov12Config`, re-slotting off; scratch build of main
  `7f80267`): ADC dead 61 vs 152, cover hits 49 vs 20 (main: 52 vs 141, 48 vs 19).
- **T-COV-13 (determinism):** T-COV-6, T-COV-12 and T-COV-15 run twice give the same hash; `fromReplay`
  matches.

#219 tests. T-COV-4..11 do not change: none of their walks to cover visits a feature cell, and none has
zones. Common set-up as above, with no zones unless stated; zones are given as `WorldConfig` sides
(§11.8), polygons in metres.
- **T-COV-14 (never over the cover):** spawned at (101, 117) m (cell (50, 58)), ordered to (101, 111)
  (cell (50, 55)): heading (0, −1), so Q = rule 4 ≈ (101, 11), Qc = (50, 5), south. Every rank-2 cell is
  north of the wall (row ≥ 61: a wall 1–2 cells south of it) and every straight walk there visits a wall
  cell of row 60 (the candidates span x 42..58, inside the wall's 40..60); no cell is light. He stays:
  ends at (101, 111), cover cell (50, 55), `soldierCoverRank` 0, `squadCoverThreat` within 0.5 m of
  (101, 11). Isolation: without the feature check he ends at (101, 123), cover cell (50, 61) (distance² 36,
  the only rank-2 cell at dy 6; its walk south meets the wall at (50, 60)).
- **T-COV-15 (start-zone guess):** as T-COV-14, plus zones: player 0 `[[0,0],[256,0],[256,40],[0,40]]`
  (south), player 1 `[[0,200],[256,200],[256,256],[0,256]]` (north). Player 1's nearest zone cell is
  (50, 100), centre (101, 201), 90 m north; the centroid's cell (50, 55) is no zone cell. Q = (101, 211)
  (within 0.5 m), and from there it is T-COV-4: he ends at (101, 117), cover cell (50, 58). Isolation:
  using the nearest zone of **any** side (own included) would pick player 0's cell (50, 19), centre
  (101, 39), 72 m south, and he would stay at (101, 111) as T-COV-14.
- **T-COV-16 (zones that give nothing):** as T-COV-15 but (a) player 1's zone is the whole map
  `[[0,0],[256,0],[256,256],[0,256]]` (the centroid stands in it), or (b) only player 0's zone exists, set to
  player 1's north band of T-COV-15. Both use rule 4: he ends as T-COV-14 at (101, 111), threat within
  0.5 m of (101, 11).
- **T-COV-17 (the #219 repro):** `--seed 1`, hold_wall, advance to 620,428 as T-COV-12, and on tick 600
  a `Move` of squad 2 to (610, 434) (a unit test or harness gives the extra command). At tick 1200 no
  player-0 soldier has a cover cell on row ≥ 221 (prototype: 0; before #219: 2, cells (305, 221) and
  (308, 221)), and squad 2's `squadCoverThreat` has y > 500 (prototype ≈ 536).

### 11.11 Edge cases
| Case | Rule |
| --- | --- |
| Squad of vehicles only | Nothing happens (no seekers). Q is still stored |
| Mixed squad (none today) | Only seekers move |
| No grid (gridless World), or no combat rules | Nothing happens: no cells, no cover (`coverThreat` not set) |
| Q (or Qc) off the map (a guess near the edge) | Used as is, not clamped: cells outside the grid are open ground with no feature (`terrainOfCell`, `featureOfCell`, built) |
| Centroid exactly at Q (rule 2) | Q is still that point; rank uses cells, so nothing special |
| Every candidate reserved | The man stays; his own cell is his cover cell |
| Cover cell becomes reserved by someone else | Cannot happen: a reserved cell is never chosen by another |
| A halt while the squad's leader waits for a path | Cannot happen: the move cannot end while waiting (§10.1 rule 2); a `Stop` while waiting is a halt (rule 2 of §11.2) |
| Broken squad halts (fall-back arrived, still broken) | Takes cover (rule 1 of §11.2) against Q rule 1; it still does not fire until it rallies |
| Several enemy sides (none today) | Rule 3 takes the nearest zone cell over all of them; ties: lower `player`, then rule P order |
| An enemy zone with no cell centre inside it (a sliver) | It has no zone cells and gives nothing; the other zones, or rule 4, decide |
| A seeker standing on a feature cell (on the wall) | May step off it to either side (`at` is not checked); stays anyway if its cell ranks 2 (T-COV-11) |
| A rank-2 cell beyond a gap in a hedge or wall | Allowed when the straight walk passes through the gap and visits no feature cell (corner side cells count, so no squeezing diagonally between two wall cells). A cell reachable only round the end of the line is not a straight walk: he stays, and the player moves the squad |
| A man already beyond the wall (the enemy side) at the halt | The rule does not bring him back over it either: he takes the best cover on his side. A halt shape that puts men across the wall is a separate question (#219 note, not designed) |

## 12. Build order for §10.2 and §11 (sim and Unreal issues)
1. **#173 S-COVER** (role:sim): §11.2–11.8 and T-COV-4..13. Loads `take_cover`; new state hashed, so every
   gridded reference hash changes (map-file and #131 runs); gridless hashes do not.
2. **#174 S-SNAP** (role:sim): §10.2 P1 and P2. Independent of S-COVER. Built: PR #505.
3. **#175 U-COVER** (role:unreal, after #173): §11.7 label, pip, card count, close-band dots.
4. When #118 (careful pace) lands, its `ContactHalt` is a halt (§11.2 rule 5): one line, in #118 or after.
5. **#219 follow-ups:** #233 S-COVER-2 (role:sim): §11.3 rule 3, §11.4 step 3's feature check, §11.8 zones and
   their hash, T-COV-14..17; simcli passes the scenario's sides. #234 U-ZONES (role:unreal, after #233):
   the battle set-up passes the scenario's sides into `WorldConfig`, so UE and simcli stay on the same
   hash for scenario runs. No data or validator change.

## 13. Moving like soldiers: tight shapes, cover under fire, a brisker walk (#810, built in #821–#824)

*From the PO's playtest of 2026-12-13 (`docs/playtests/2026-12-13-slice-demo.md`): "soldiers formations look
silly, large v's, no using cover, slow to move". Each complaint was measured with simcli before anything was
changed, and every rule below was prototyped and soaked on the slice. Research, prototype, metrics and the
ablations: `docs/research/43-soldier-movement.md`. The automatic drills of #820 (react to contact, bounding,
smoke, casualties) build on §13.4.*

Design aim: **a squad looks like a squad of soldiers, not a parade and not a flock**: a tight shape that
bends a little at each man, men who get down behind the nearest wall when shot at, and a walk that crosses a
field in about two minutes instead of three. **Realism vs fun** is stated per rule.

### 13.1 What the slice showed (measured, main `c122cc9`)
Slice, AI vs AI, seeds 1–100, stock rules (research §2 defines each number; the soaks are research §3–6):

| What | Today | What the player saw |
| --- | --- | --- |
| Moving squad of 4+ men, mean width × depth (heading frame) | **29.6 × 20.7 m** | "large v's": a 9-man wedge is 40 m wide at 4 ranks of 5 m |
| Mean distance to the nearest squad-mate, moving | 7.26 m | spread like a firing line, not a squad |
| Halted men under fire (suppressed in the last 5 s) standing in the open against **their own shooter** | **62.0 %** (rank 0), only 17.3 % at rank 2 | "no using cover" |
| … of those, with a cover cell (rank ≥ 1, walkable, §11.4 step 3) within 6 m / 16 m | 21.4 % / 46.4 % | |
| Mean speed of infantry in a moving squad | **1.56 m/s** | "slow to move": 300 m of open field takes 3 min 8 s |
| Time a moving squad waits for its path | 0.0 % | (not the cause) |

So the V is the formation numbers (§3.2: 5 m per rank, no cap); the slowness is the walk itself, 1.6 m/s, a
real loaded soldier's quick-time pace; and the cover complaint is mostly the halt rule never running again
once the shooting starts (§11.6), plus a map that has no cover near half the men who need it (that half is
#811's, not this section's).

### 13.2 Spacing and shape (data in `formations.csv`; sim follow-up S-SHAPE)
**New numbers** (fun first; research §3):

| Column | line | wedge | column |
| --- | --- | --- | --- |
| `side_spacing_m` | 5 → **3** | 5 → **3** | 0 |
| `back_spacing_m` | 0 | 5 → **2.5** | 4 → **3** |
| `wide_ranks` (new, wedge only) | 0 | **2** | 0 |
| `jitter_m` (new) | **0.75** | **0.75** | **0.75** |

**`wide_ranks`** (integer ≥ 0; must be ≥ 1 in the `wedge` row and 0 in the others, schema): in a wedge, a
follower of rank `r` stands at `(side × min(r, wide_ranks) × side_spacing_m, −r × back_spacing_m)`. The
first `wide_ranks` ranks form the arrowhead; every later rank trails straight behind the outermost man of
its side. 0 in `line` and `column` (they ignore it). §3.1's wedge formula is the case `wide_ranks` ≥ the
largest rank.

**`jitter_m`** (number, 0–1.5, metres): each follower's slot offset moves by a fixed amount of his own,
`(jx, jy)` in the formation frame, each in `[−jitter_m, +jitter_m]`, so a squad never stands in ruled
lines. From the soldier's World index `i` (fixed at spawn; no RNG draw, no new state), in `uint32`
arithmetic that wraps:
```
h  = (i + 1) × 0x9E3779B1
h ^= h >> 16;   h = h × 0x85EBCA6B;   h ^= h >> 13
kx = h & 1023;  ky = (h >> 10) & 1023
jx = jitter_m × (kx / 511.5 − 1);   jy = jitter_m × (ky / 511.5 − 1)
```
(the divisions in `Scalar`). Added to the slot offset **before** `toWorld`, so it turns with the squad, and
used for the follower's goal and his `behind` (§4.3), so halt positions carry it too. The re-slot assignment
of §3.3 lays out the slots without jitter (the jitter belongs to the man, not to the slot).
The leader (slot 0) gets none: the leader walks the path. A dead man's jitter goes with him; nobody else's
changes (the offset belongs to the man, not the slot).
Worked values, `jitter_m` 0.75: i = 0 → kx 382, ky 808 → (−0.190, +0.435); i = 1 → (932, 251) →
(+0.617, −0.382); i = 2 → (243, 927) → (−0.394, +0.609); i = 4 → (885, 703) → (+0.548, +0.281).

**A 9-man wedge** (leader + 8, `wide_ranks` 2, no jitter): slots 1–8 at (3, −2.5), (−3, −2.5), (6, −5),
(−6, −5), (6, −7.5), (−6, −7.5), (6, −10), (−6, −10): **12 m wide, 10 m deep** (was 40 × 20). A 3-man team:
(±3, −2.5), 6 m wide. A 9-man line is 24 m wide, a 9-man column 24 m long. With jitter each man is within
1.07 m (0.75 √2) of these points, so two men one behind the other in a file stay at least 2.5 − 2 × 0.75
= 1.0 m apart, and men side by side at least 3 − 1.5 = 1.5 m.

**Realism vs fun.** Doctrine spaces a fire team about 10 m apart in the open, less in close terrain (research
§3, and `docs/research/11-formations.md`). 3 m is the close-terrain end, chosen because at the 40–150 m
camera the squad must read as one body: 12 m is about a house frontage. A real squad moves as two fire-team
wedges, one behind the other; `wide_ranks` 2 gives that silhouette (an arrowhead with two files behind it)
without a second leader. The price: 3 m is inside the 6 m near-miss radius (`combat.md` §4), so one burst
suppresses more of the squad, and a shell catches more men. Measured, deaths a match did not rise
(§13.6), and both sides use the same table.

### 13.3 Pace (data in `combat_rules.json`; built, #822)
`WorldConfig::soldierSpeed` (1.6 m/s, a hard-coded stat against golden rule 4) moves to data as
**`orders.walk_mps` = 2.2**: the infantry speed of the `normal` pace. The other paces keep their
`speed_mult`, so `fast` is 3.3 m/s and `careful` 1.1 m/s. Every rule that reads `soldierSpeed` reads
`walk_mps` when the World has combat rules (`orders.md` §3 rule 1, the look-ahead `ahead`, followers'
`hurry`/`ease` factors, men walking to cover); a World without combat rules (benchmarks, gridless unit
tests) keeps `WorldConfig::soldierSpeed` 1.6, so their hashes do not move. Vehicles are untouched (they
use their chassis, `vehicles.md`).

| Pace | Speed (was) | 300 m of open field (was) |
| --- | --- | --- |
| normal | **2.2 m/s** (1.6) | **2 min 16 s** (3 min 8 s) |
| fast | **3.3 m/s** (2.4) | 1 min 31 s (2 min 5 s) |
| careful | **1.1 m/s** (0.8) | 4 min 33 s (6 min 15 s) |
| a follower catching up (`hurry_factor` 1.25) | 2.75 m/s (2.0) | |
| pinned, normal (× 0.2) | 0.44 m/s (0.32) | |

**Realism vs fun:** fun first. 1.6 m/s is real: quick time is 120 steps of 76 cm a minute, 1.52 m/s, and a
loaded soldier's chosen walk is about 1.3–1.5 m/s (research §4). Double time is 2.74 m/s. 2.2 m/s is a hurried
tactical walk between the two, which is what a squad *crossing* ground looks like in a film or a game; a
map at real scale (map 01 is 1,024 m) makes the real walk read as slow motion at the RTS camera. `fast`
at 3.3 m/s is a run with kit, slower than a real 3–5 s rush (4–5 m/s) but kept up for the whole move (no
fatigue in M5).

### 13.4 Taking cover under fire (amends §11.6; data in `take_cover`; sim follow-up S-COVER-3)
A **halted** squad that is shot at runs §11.4 again, against the men who are shooting, over a short radius.
This replaces the first bullet of §11.6 ("No re-seek under fire").

**When.** In the take-cover step (`World::takeCoverAfterHalts`, after the halts of this step have taken
cover), for each squad in index order, when **all** hold:
1. the World has a grid and combat rules, and `take_cover.under_fire_radius_cells` > 0 (whatever
   `radius_cells` is: 0 turns off the halt's search, not this one);
2. the squad is not `moving`, is not broken, is not one of this step's halts (those just took cover), its
   garrison state is `None` and its mount state is `None`;
3. a living member gained suppression points in this step (`lastSuppressedTick` = this step's tick,
   `combat.md` §4: shot at, or a squad-mate fell near him);
4. this step's tick ≥ the squad's `coverRetryTick` (new state, starts at 0).

**Then.** `coverRetryTick = tick + round(under_fire_gap_s × 20)` (5 s → 100 ticks), and the squad takes
cover as in §11.3–11.4 with two differences:
- the candidate radius is `under_fire_radius_cells` (**3**, 6 m), not `radius_cells` (8), visited in the
  same tie order (§11.4 step 4). Build its own offsets list at construction (it is **not** a prefix of the
  radius-8 list: (4, 1), distance² 17, comes before (3, 3), 18);
- Q comes from §11.3 as always. Rule 1 normally applies (a member was just shot at), so Q is the shooter and
  step 2's "guessed" exception does not; a man at rank 2 stays, a man at rank 0 or 1 moves if a strictly
  better cell is in reach. If only casualty points triggered it and nobody has a `lastThreat` yet, Q falls
  through to rules 2–4 as at a halt, and step 2 applies unchanged.
Every other part of §11.4 holds (reservations, no cell with a feature, a clear straight walk that visits no
feature cell). The squad's `coverThreat` becomes the new Q (the HUD's pip, §11.7, then judges against the
real shooter).

**The group dash comes first** (§14.3, #1365): a squad with two or more uncovered men tries to run together to one
block of cover within 16 m; only when it finds none does the search above run.

**The scramble** (from #1365 at a run, §14.4). A man walking to cover in a halted squad (`soldierWalkingToCover`, §11.7) **ignores his
suppression state's `speed_mult`** until he arrives: he gets up and runs the few metres, as real men do,
instead of crawling them at 0.44 m/s across the open. This applies to the walks the halt sends too
(§11.4), not only to this rule. He is still `moving` for spotting (`combat.md` §2.1): getting up has a price.

**Why these numbers** (research §5, slice seeds 1–100, today's formations and walk): the share of halted
men under fire who stand in the open against their shooter falls from 62.0 % to **52.3 %** with this rule
(rank 2: 17.3 % → **24.9 %**), and deaths do not rise (107.1 → 106.9 a match). Variants: only men at rank 0
may move, 53.2 % (rank 2 21.5 %); the same without the scramble, 54.2 % (20.8 %); 8 m (4 cells, rank 0 only,
scramble), 51.8 % (22.0 %) for longer runs in the open. **The #159 prototype** that rejected re-seeking under
fire searched 16 m and walked at the suppressed speed; men died crossing open ground. 6 m, once per 5 s, at
a run, is a dive into the nearest ditch, not a relocation.

**Realism vs fun:** realistic. A soldier under fire goes to ground in the nearest cover without an order;
he does not walk 16 m to a better wall. Fun: the player sees his men react to fire by themselves (the
playtest's "no using cover"), and a squad left in the open at a halt still loses: half of the men in the
open had no cover within 16 m at all, and that is the map's job (#811).

**#820 builds on this.** Its "react to contact" drill extends the trigger to a moving squad (a contact halt,
then this rule) and adds the dive and prone pose, return fire and the contact marker. This section is the
halted case and the sim's cover search; #820 must not define a second one.

### 13.5 What the player sees (Unreal follow-up U-MOVE)
- **Facing the threat at a halt.** A halted infantryman who is not firing and not moving turns, at the
  presentation's turn rate, to face his squad's `squadCoverThreat` (§11.8) when it has one. Today he keeps
  the heading of his last step, so men who stepped sideways into cover face along the wall.
- **Walk and run at the new speeds.** `RunMps` (1.9 m/s, `ContentionUnitArt.h`) is below the new normal
  walk (2.2) and a follower's catch-up (2.75): raise it to **3.0 m/s**, so a normal move walks and only `fast`
  (3.3) and broken or falling-back runs play the run. The walk clip (2.98 m/s native) then plays at 0.74×
  at 2.2 m/s, inside its 0.6–1.2 clamp, instead of at the clamp's floor at 1.6 m/s (1.6 / 2.98 = 0.54).
- **The scramble reads as a run.** A man walking to cover in a halted squad who is suppressed or pinned
  plays the run (not the crawl) at his real speed, then drops to the pose his state gives on arrival.
- No new HUD element: `Taking cover` (§11.7) already shows while men walk to cover, now also under fire.

### 13.6 The whole change on the slice (prototype, research §6)
Slice, AI vs AI, seeds 1–600, the §13.2–13.4 rules together (scratch prototype on main `c122cc9`) against
main:

| | main | #810 |
| --- | --- | --- |
| ADC share of decided games | 51.5 % (309–291) | **51.2 %** (306–292, 2 draws) |
| Moving squad width × depth | 29.5 × 20.6 m | **11.7 × 9.5 m** |
| Nearest squad-mate, moving | 7.25 m | 3.07 m |
| Halted men under fire in the open vs their shooter | 59.3 % | **47.5 %** |
| … at rank 2 | 18.5 % | 34.3 % |
| Infantry speed while moving | 1.57 m/s | **2.14 m/s** |
| Median match length | 17.8 min | 16.6 min |
| Mean soldiers killed a match | 107.5 | 107.9 |

The split does not move (−0.3 points, 3 wins in 600, inside one standard deviation of 12) and stays inside
the lead's 44–52 % band (`slice.md` §9.10); matches end 1.2 min sooner and cost the same men. **Ablation**
(seeds 1–100, in the open / rank 2): today 62.0 % / 17.3 %; the shape and the walk without §13.4, 56.5 % /
24.7 %; all three, 48.5 % / 35.1 %. Each part does its share.

### 13.7 Tests the sim must pass
Unless stated, the §11.10 set-up (128 × 128 open grid, wall cells (x, 60) for x = 40..60, combat rules as
shipped after the change, formations from the shipped `formations.csv`).
- **T-FORM-1 (arrowhead):** `formationOffset(Wedge, s, row)` with side 3, back 2.5, `wide_ranks` 2, jitter
  0: slots 1–8 give exactly the eight points of §13.2. With `wide_ranks` 8: slot 7 is (12, −10) (§3.1).
  Line and column ignore `wide_ranks`.
- **T-FORM-2 (jitter):** the jitter of soldier index 0, 1, 2 and 4 with `jitter_m` 0.75 equals §13.2's
  worked values within 1e-4; soldier index 3 gives kx 237, ky 497 → (−0.402, −0.021). With `jitter_m` 0, every
  goal is the old one (same hash as before the change on a run with a hand-built table that sets 0).
- **T-FORM-3 (footprint):** a 9-man generic squad in wedge, spawned on its slots, ordered 200 m north on
  the open grid: from tick 200 to the halt, every living member stays within 8 m of the leader sideways
  and 12 m behind him (the shape plus jitter plus the pace band).
- **T-PACE-1:** combat rules with `orders.walk_mps` 2.2: a lone soldier walks 100 m east in **907 ± 1**
  ticks at normal (step 0.11 m; `orders.md` §3.1). Without combat rules: 1,247 ticks, as before.
- **T-COV-18 (under fire, moves):** `radius_cells` 0 (no cover at the halt, to isolate the rule),
  `under_fire_radius_cells` 3. A one-man squad of player 0 spawned at (101, 113) m (cell (50, 56)), never
  ordered. An armed enemy (player 1, one man with a small-arms weapon and fire at will) at (101, 213) m.
  When the first shot gives him points, he walks to (101, 117) m, cover cell (50, 58) (rank 2: the walk to
  Qc = (50, 106) meets the wall at (50, 60)), and `squadCoverThreat` is the shooter's position.
  Isolation: `under_fire_radius_cells` 0 → he stays at (101, 113); 1 → he stays ((50, 58) is 2 cells away).
- **T-COV-19 (once per 5 s):** in T-COV-18, `coverRetryTick` = the trigger tick + 100, and a second gain
  before then runs nothing (spy: the soldier's goal does not change when a hand-placed rank-2 cell is made
  free nearer to him in between).
- **T-COV-20 (who not):** the T-COV-18 shooter against (a) the same man in a squad still moving north
  (no trigger while `moving`), (b) a broken squad (no trigger), (c) a man already at (101, 117) with cover
  cell (50, 58) (rank 2: stays).
- **T-COV-21 (scramble):** a man walking to cover in a halted squad while pinned steps
  `walk_mps × 0.05` (0.11 m) a tick, not × 0.2; a pinned man of a *moving* squad still steps 0.022 m.
- **T-COV-22 (determinism):** T-COV-18 and a slice run with the change, run twice, give the same hash;
  `fromReplay` matches; a snapshot taken between trigger and arrival loads back to the same hash
  (`coverRetryTick` is saved).
- **T-SLICE (balance, recorded not asserted):** the sim PR soaks slice seeds 1–600 with stock simcli and
  records the ADC share; outside 44–52 % goes to the lead before merging.
- **simcli `--move-stats`** (read-only; hash unchanged; research §2 has the exact definitions): prints the
  §13.1 numbers, so the PO's three complaints stay measurable after every change.

### 13.8 New data, state and edge cases
- `formations.csv`: columns `wide_ranks` and `jitter_m` after `reslot_deg`; schema: `wide_ranks` integer
  0–8, `jitter_m` number 0–1.5, both required; `wedge` needs `wide_ranks` ≥ 1, `line` and `column` 0
  (the `allOf` rows). The loader's column list grows by two (fixtures that write the header too).
- `combat_rules.json`: `orders.walk_mps` (number, > 0, ≤ 5, required); `take_cover.under_fire_radius_cells`
  (integer 0–8, required; 0 turns §13.4 off), `take_cover.under_fire_gap_s` (number > 0, ≤ 60, required).
  The loader and the data hash take all three.
- New sim state: per squad `coverRetryTick` (Tick), in `stateHash()` and the snapshot. No new event, no RNG.

| Case | Rule |
| --- | --- |
| Squad of 2 or 3 | `wide_ranks` 2 never binds; jitter applies |
| `wide_ranks` binds and a follower dies | His side's later men close up along their file (the slot rule of §3.3 is unchanged) |
| Jitter puts a slot goal on a cell he cannot enter | §10.1 rule 6 snaps it, as any slot goal |
| A shot gains points on a man inside a building or aboard | Garrisoned / mounted squads never trigger (rule 2) |
| Under-fire search finds nothing better | Nobody moves; `coverRetryTick` is still set (no search every tick) |
| Squad halted by a careful pace's contact halt | That step it takes cover as a halt (§11.2 rule 5); §13.4 from the next shot on |
| The scramble and fall back | Falling back already ignores `speed_mult` (`orders.md` §6); unchanged |
| A man walking to cover when the squad gets a move | §11.5: the cover cell clears; he moves with the squad at its pace and his state's `speed_mult` |

### 13.9 Build order (issues filed by the #810 PR)
1. **#821 S-SHAPE** (role:sim): §13.2 and its data and schema (the sim PR carries the `formations.csv` and schema
   edits: the loader rejects unknown columns, so data cannot go first), T-FORM-1..3, `--move-stats`.
2. **#822 S-PACE** (role:sim): §13.3 and its data and schema, T-PACE-1. Independent of S-SHAPE.
3. **#823 S-COVER-3** (role:sim): §13.4 and its data and schema, T-COV-18..22. Independent of both.
4. **#824 U-MOVE** (role:unreal, after S-PACE for the speeds; the facing works today): §13.5.
Each sim PR moves every reference hash that loads data (`docs/determinism-runs.md`) and soaks the slice
(T-SLICE); the last of the three to merge records the combined split against §13.6.

## 14. Using the cover around you: covered routes and the group dash (#1346, designed; build issues in §14.8)
*The PO wants "squads moving in tight formations and making good use of available terrain and destroyed vehicles for
cover" (ADR-0013). Two rules and one speed: a squad on foot walks along cover when it is not in a hurry; a squad
caught in the open runs, together, to a wall that is close enough to be worth it; and men going to cover run.
Research, the measurement and the prototype: `docs/research/55-using-cover.md`. The worked examples are computed by
`docs/research/55-cover-use-examples.py`. Data: `data/combat_rules.json` → `cover_use` (§14.5).*

### 14.1 What the slice shows today (measured, main 20be304e, AI vs AI, seeds 1–600)
"Under fire" = suppressed in the last 5 s, on foot, outside buildings and carriers, sampled once a second; "open" =
rank 0 (§11.1) against the man's own `lastThreat`.
- **39.3 % of the man-seconds under fire are spent in the open**; 44.2 % of the infantry deaths happen there.
- Moving squads account for 70 % of that open time. Of all the open time, 40.5 % is within 6 m of a usable cover
  cell, 54.4 % within 12 m and 15.5 % has none within 24 m.
- The largest piece, 45 %, is men suppressed by a **mortar** burst (up to 50 m from it), most of them walking: the
  drills rightly do not stop them there (`drills.md` §14.1), so only a better **route** helps.
- The film that started this (#1321, 5:55, the street by the churchyard) did **not** show a squad ignoring a wall.
  Its sim replay has one living man in the street; the men lying there are 15 EDP casualties of a tank HE round at
  5:39.6, a guided mortar round at 5:45.8 and a second HE round at 5:52.2. What went wrong is that three EDP squads
  walked up the open street bunched together, and that casualties read as prone soldiers (#1363).

### 14.2 Covered routes (sim follow-up S-ROUTE)
A path request made for a leader on **foot** whose squad's pace is `normal` or `careful`, and who is neither broken
nor falling back, is a **covered** request. For it, A* (`path.h`) charges more for a step into **open ground**:
```
step = cost(cell) × (10 straight | 14 diagonal)                       (built)
step = step + step × open_penalty_pct / 100     when the cell entered is open ground (integer division)
```
A cell is **covered ground** when its terrain class's `cover` is not `none` (forest, urban), or a cell within
Chebyshev `near_cells` (2, the 4 m of `cover_reach_cells`) of it, itself included, holds a feature whose sight row's
`cover` is not `none` (hedge, wall, building, hulk, ruin, the props that give cover). Every other cell is open ground,
craters and spilled rubble too: they give a man cover, but they are not a route.
The penalty only adds cost, so the built heuristic stays admissible and the path is still the cheapest one.

- **`fast`, falling back and broken** squads take the shortest way, as built. That is the player's switch: *Move*
  uses the hedges, *Move fast* goes straight. Vehicles are unchanged.
- It holds whether or not an enemy is known. The issue asked for "when an enemy is known"; a route that changes
  when a contact appears would surprise the player, and infantry keeps to cover before contact too.
- It does not ask *which side* of a wall the enemy is on. That would need a threat per request and a rank per cell.
- `open_penalty_pct` 50 means: open ground counts as half as long again, so a squad accepts at most a 1.5 times
  longer way to stay beside cover.
- **The table** (one flag per cell) is a function of the grid and the rules. Rebuild it in `Pathfinder::scanCosts()`,
  which the constructor, `refreshCosts()` and a resize in `begin()` all reach, so a wall that falls or a hulk that appears
  counts from the next request. The finder takes the sight rows and `route` when it is made; without them no cell is
  charged.
- **State.** The request carries one more bool; it joins `PathQueue::hashInto()` and the snapshot (`kRequestBytes` + 1,
  `kSnapshotVersion` + 1).
- **Preview.** `World::previewRoute()` must draw the route the order will give, so it takes the pace the order would
  carry (default: the squad's own pace). It judges the squad as the order will leave it: a fall-back
  in progress is ignored (a *Move* ends it), and a broken squad previews as `fast` (`orders.md` §6.2). The comment in
  `world.h` that a route does not depend on the pace goes.

**Realism vs fun:** realistic; troops pick covered and concealed routes when they have the time. Fun: the player sees a
squad file along a hedge by itself.

**Worked example.** 64 × 64 cells, all open, a wall on row 26 from x = 16 to 48; from (12, 32) to (52, 32). Open ground
costs 19 on foot. `fast`: straight, 40 steps × 190 = **7,600**, 80.0 m, never beside the wall. `normal`: **9,139**, 86.6 m,
with 33 of its 41 cells beside the wall (straight on would cost 40 × 285 = 11,400).

### 14.3 The group dash (sim follow-up S-DASH)
**When.** In the two places a squad under fire searches for cover: §13.4 (halted) and `drills.md` §3 (the reaction of
a squad on the move). Before that search, the squad tries the dash; if it dashes, that search does not run. The 6 m
dive at the end of a bound (`drills.md` §4) is unchanged.

**The men.** Living members outside buildings and carriers whose class uses cover, not dragging, not bearing. Fewer than
2, a vehicle leader, or a breach placer: no dash. `C` = the mean of their positions, `at` = its cell. Q is §11.3's,
**rules 1 and 2 only**: nobody dashes from a guess.

**Is it needed?** A rank 2 cell counts 1, a rank 1 cell `light_value` (0.5), rank 0 nothing. `here` = the sum over the men
where they stand. If `men − here < gain_men` (2): no dash.

**Which block?** An **anchor** is a cell `a` within `radius_cells` (8, Euclidean: dx² + dy² ≤ 64) of `at` that is
**usable**: in the grid, passable on foot, no feature, not reserved by a living man of another squad, rank ≥ 1 against Q.
With `off` = the vector from `at`'s centre to `a`'s centre and `near = off · (Q − C) / |Q − C|` (0 when Q = C, which a
mortar impact can give):
- halted: `near ≤ forward_m` (12): no long run toward the enemy;
- on the move: `|Q − C| − near ≥ standoff_m` (20), and `off · t / |t| ≥ −back_m` (4), where `t` = the current waypoint
  (the destination without a path) − `C`: a dash never throws the advance away (skip this test when `|t|` = 0).

Its **block** is the usable cells within Chebyshev `block_cells` (2) of it: 10 × 10 m, so the squad stays together. With
`n₂` and `n₁` = the block's cells of rank 2 and 1, `x = min(n₂, men)`, `y = min(n₁, men − x)`:
```
score(a) = x + light_value × y − |off| / metres_per_man
```
Only anchors whose score reaches `here + gain_men` (less 1e-4 for rounding) and that pass `coverWalkClear(at, a)` (§11.4
step 3) compete, and the highest score wins: a blocked anchor gives way to the next best. Visit them y outer, x inner,
ascending; a later one must be strictly better. The three distance limits are the anchor's; a block cell can lie up to 2
cells beyond them.
No anchor: no dash, and the 6 m search runs as built.

**Who goes where.** In member order, each man takes the usable cell of the block, not yet taken, with the highest rank,
then the least squared distance from him to its centre, then the first in y, x order, that is his own cell or has a
clear walk from it. None: §11.4's choice over `under_fire_radius_cells` from where he is, avoiding the taken cells. A new
cell gives him its centre as goal; a man whose own cell is chosen holds where he stands. Each man's cell becomes his
cover cell, and Q the squad's `coverThreat`.

**A squad on the move** stays down until `reactUntil = tick + min(200, round(max(pause_s, far / run + settle_s) × 20))`,
where `far` (m) is the longest of its men's straight distances to their goals and `run` (m/s) is `walk_mps ×
pace.fast.speed_mult`, or `walk_mps` when `run_to_cover` is false. The cap of 200 ticks (10 s) is the most the snapshot
reader accepts for `reactUntil`; a straggler who needs longer walks on with the move. Then the move goes on
(`drills.md` §3 "After"). A halted squad stays halted; `coverRetryTick` is set as in §13.4.

**Realism vs fun:** fun first in the 12 m and 16 m, which is where the dash stops paying in the game (§14.7). Realistic in
shape: a section under fire makes for the nearest cover together.

**Worked example.** §11.10's map (wall cells (x, 60), x = 40..60). Four halted men at (101, 113), (105, 111), (97, 111),
(101, 109), all in the open, shot at from (101, 213). `C` = (101, 111), `at` = (50, 55). The anchor is (50, 58), 6 m ahead:
4 men covered − 0.6 = **3.4**, against 0 + 2 needed. They run to (101, 117), (105, 117), (97, 117) and (99, 117). With the
wall on row 64 instead, the nearest cells behind it are 14 m toward the enemy, over `forward_m`: nobody dashes.

### 14.4 Men going to cover run
With `run_to_cover`, a man for whom `soldierWalkingToCover` is true moves at `walk_mps × pace.fast.speed_mult` (3.3 m/s,
0.165 m a tick), without his follower factor, his squad's pace or his suppression `speed_mult`. Not for rushers (they have
their own rule at the same speed), broken or falling-back squads. A carry's cap on the leader (`crossing.md` §5.4)
still applies. This replaces the scramble's speed in §13.4 and covers every walk to a cover cell: a halt's, §13.4's, a
reaction's and the dash's.

### 14.5 Data: `combat_rules.json` → `cover_use`
| Key | Value | Meaning |
| --- | --- | --- |
| `route.open_penalty_pct` | 50 | §14.2; 0 = the shortest way for everyone |
| `route.near_cells` | 2 | how close to a cover feature is covered ground |
| `dash.radius_cells` | 8 | farthest anchor (16 m); 0 turns the dash off |
| `dash.block_cells` | 2 | half-width of the block |
| `dash.gain_men` | 2 | uncovered men needed to look, and the gain needed to go |
| `dash.light_value` | 0.5 | a rank 1 cell against a rank 2 cell |
| `dash.metres_per_man` | 10 | metres of run that cost one covered man |
| `dash.forward_m` | 12 | halted: most metres nearer to the threat |
| `dash.back_m` | 4 | on the move: most metres back along the route |
| `dash.standoff_m` | 20 | on the move: least distance from the threat |
| `dash.settle_s` | 2 | on the move: seconds down after the last man arrives |
| `run_to_cover` | true | §14.4 |

The block is optional (absent = all of §14 off) and **inert until the sim reads it**: the loader ignores unknown
top-level keys, so no reference hash moves with this data. S-ROUTE writes the loader for the whole block (every key
required, unknown keys refused, the schema's ranges checked) and adds it to the content hash.

### 14.6 Edge cases
| Case | Rule |
| --- | --- |
| Lone soldier, or one survivor | Never dashes; the 6 m search as built |
| Q is a mortar burst (`lastThreat` = the impact) | A halted squad may dash to cover against the burst, by the same rule. A moving squad does not react to mortars (`drills.md` §14.1), so it walks on |
| A burning hulk's heat zone (`wrecks.md` §5.4) | Rank 0 there, so no anchor and no block cell |
| An anchor passes but a man's own walk is blocked | He uses the 6 m search; the others go |
| Move order during a dash | §11.5: cover cells clear, he moves with the squad |
| Shot at again during a dash | Halted: not before `coverRetryTick` (5 s). Moving: not a new contact (`drills.md` §3.1) |
| Destination in the open | The route's last cells are open; the halt search (§11.4, 16 m) takes over |
| No covered ground near the straight line | Every way pays the same penalty: the shortest way wins |
| AI squads | The same rules; the commander changes nothing |

### 14.7 Measured (prototype on main 20be304e; research 55 §4–§6)
Slice, AI vs AI, seeds 1–1,800, no draws, ± = 95 %:

| | Today | With §14 |
| --- | --- | --- |
| Man-seconds under fire spent in the open | 39.4 % | **32.5 %** |
| … moving / halted | 40.2 / 37.8 % | 32.4 / 32.8 % |
| Infantry deaths that happen in the open | 44.5 % | **34.8 %** |
| ADC wins | 46.2 % (± 2.3) | **49.5 %** (± 2.3) |
| Median end | 15.7 min | 15.9 min |
| Dead a match, ADC / EDP | 53.7 / 51.3 | 54.1 / 50.4 |

The balance stays inside the lead's 44–52 % band (`slice.md` §9.10) and moves toward even. **The battle is not less deadly:**
as many men die, more of them fighting from cover. Almost all of the fall in the open share comes from the routes; the
dash is rare in a slice match (8–15) and is worth its place in the moment it happens:

**What the dash is worth** (a 9-man ADC rifle squad halted in the open; an EDP rifle squad 100 m and an MG team 150 m away;
200 seeds, one minute): with a wall 8 m ahead 5.8 of 9 men live instead of 4.4, and 0.8 enemies instead of 1.9. With
an end of wall 6 m or 10 m to the side, 5.9 instead of 5.0 and 5.5 instead of 5.0. Allowed to run 20 m at a wall
16 m ahead, the squad does worse (4.0 instead of 4.8), hence `forward_m` 12 and `radius_cells` 8.

### 14.8 Build order and tests
1. **S-ROUTE** (role:sim, #1364): §14.2, the loader for the whole block, T-USE-1..3.
2. **S-DASH** (role:sim, #1365, after S-ROUTE): §14.3–14.4, T-USE-4..9.

No Unreal work is needed: the screen draws `previewRoute()` for vehicles only, and running men already animate by
speed. That casualties read as prone soldiers is #1363 (Post-slice).

- **T-USE-1 (route):** §14.2's example gives costs 7,600 (`fast`) and 9,139 (`normal`); with `open_penalty_pct` 0 both
  give 7,600.
- **T-USE-2 (who):** on that grid a foot squad's `normal` and `careful` moves pass beside the wall; its `fast` move, a
  fall-back and a tracked vehicle's move do not. `previewRoute()` with the same pace equals the path the order gets.
- **T-USE-3 (live grid):** the example's wall cells set to no feature and `refreshCosts()` run: the next `normal` request
  goes straight, cost 11,400. A request saved in the queue loads back to the same hash.
- **T-USE-4 (dash):** §14.3's example with members at those four points, halted, hp 1,000, one shooter at (101, 213): on
  the first shot tick the goals are the four listed. `radius_cells` 0: the first three goals are the same (the 6 m search
  finds them too), and the fourth man stays at (101, 109).
- **T-USE-5 (limits):** the wall on row 64: no dash. `forward_m` 20: a dash.
- **T-USE-6 (no guess):** the same squad suppressed by casualty points only, with no `lastThreat` and no spotted enemy:
  no dash.
- **T-USE-7 (on the move):** the four men at the same points with a `normal` move to (301, 111) whose path is already
  found; the shooter at (101, 213) opens fire on that tick. The squad reacts and dashes to a block behind the wall;
  the farthest man runs about 8.2 m, so `reactUntil` − tick = 90 (± 1); the move then goes on. With `settle_s` 10 in the
  test's data the pause is 200 ticks, the cap.
- **T-USE-8 (run):** a pinned man walking to a cover cell steps 0.165 m a tick; with `run_to_cover` false, 0.11 m.
  (T-COV-21 and the moving squad's scramble test in
  `test_takecover.cpp` pin 0.11: they set the key false or take the new value.)
- **T-USE-9 (determinism):** a slice run twice gives one hash; a snapshot taken mid-dash loads back to the same hash,
  including T-USE-7's dash whose pause hits the cap.
- **T-SLICE (recorded):** each sim PR soaks slice seeds 1–1,800 and records the ADC share and `--move-stats`; outside
  44–52 % goes to the lead before merging. `--drill react`'s "leader moved at most 10 m" (`drills.md` §9) holds only
  with the dash off.
