# Squad formation rules (v1: #9 built, #76 designed)

*Formation movement is built (#9, PR #77, `World::updateFormations()` in `simcore/src/world.cpp`), but its
numbers are placeholders in `WorldConfig`. This page moves them into `data/formations.csv` (#76) and fixes
two behaviours found while writing it down (§3.4, §4.3). Background and sources:
`docs/research/11-formations.md`; the model is Jurney's Company of Heroes squad formations
(`docs/research/03-unit-ai-and-simulation.md` §3.2). Where a rule says "(built)" or "(#N)", that is its state.*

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
| heading | unit vector the formation faces: leader → destination, updated while the leader is more than `arriveRadius` (0.25 m) from it |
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
| `side_spacing_m` | m | sideways per rank | **5** | **5** | 0 |
| `back_spacing_m` | m | behind the leader per rank (wedge) or per slot (column) | 0 | **5** | **4** |
| `lead_s` | s | slots are placed around where the leader will be this far ahead | 2 | 2 | 2 |
| `pace_band_m` | m | distance over which a follower's speed factor reaches its limit (§4.3) | 2 | 2 | 2 |
| `hurry_factor` | × | speed multiplier, well behind the slot | 1.25 | 1.25 | 1.25 |
| `ease_factor` | × | speed multiplier, well ahead of the slot | 0.75 | 0.75 | 0.75 |

Per-row rules (schema): `line` has `back_spacing_m = 0`; `column` has `side_spacing_m = 0`; the other
spacing is > 0; `wedge` needs both > 0. `hurry_factor` 1–2, `ease_factor` in (0, 1], `pace_band_m` > 0,
`lead_s` 0–5. Pacing is per row so a shape can be tuned on its own later (a column on a road may
want a tighter band); today all three rows carry the same values.

These are the #77 placeholders unchanged (field mapping in #104). Why they are what they are: §8.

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
### 4.1 Leader (built)
Goal = the order's destination. Walks at `soldierSpeed` (1.6 m/s), factor 1 always. Heading =
(destination − leader) / distance while that distance > `arriveRadius`; otherwise unchanged (so a
halted squad keeps facing the way it came).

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
| Casualty after the halt | Nobody moves (§4.4). Closing up at rest belongs with "Arrival" (§7). |

## 7. Not yet (later issues, not part of #76)
- **Auto by terrain:** column on roads, wedge in the open (needs the sim to read terrain under the squad).
- **Slot deformation:** a short step-limited A* to the nearest reachable point to each slot, so a wedge
  squeezes through a gap (Jurney). Today followers walk straight and terrain is not checked.
- **Drift:** small per-soldier wander so lines do not look ruled.
- **Arrival:** reserve final spots, face the threat, prefer cover in the facing.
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
- **Hurry 1.25×** (2.0 m/s): a jog to regain position, not a sprint. **Ease 0.75×** (1.2 m/s): a visible
  check in stride. **Band 2 m**: under half a spacing, so a slot error smaller than this is never more
  than a gentle correction.

## 9. Build order (sim issues)
1. **#102** (role:lead) validate `formations.csv` against its schema. After this design PR.
2. **#104** (role:sim) load `formations.csv`, delete the `WorldConfig` placeholders. Same numbers, same
   rules: reference hashes unchanged.
3. **#105** (role:sim) proportional pace (§4.3). Hashes change.
4. **#106** (role:sim) followers keep their side (§3.3). Hashes change. Independent of #105.
