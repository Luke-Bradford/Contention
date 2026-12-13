# Destruction v2: damage where it lands, and ground the fight shapes (#833 designed, not built)

*Buildings and the ground break **where and how** they are hit. v1 (`destruction.md`, #610, built) gave each
building one pool of points, a holed flag per face and a half that falls; the presentation then swapped one
whole-building mesh per state, which the PO saw in the 2026-12-13 playtest as "blocky buildings, not demolished
versions". v2 adds, as sim state: a **wall section** per 2 m bay and storey, a **roof cell** per 2 m square of roof,
**points per floor** so the top storey can come down on its own, **blasts inside a room** that hurt the men there and
nobody else, a **tank ram**, **hand grenades through windows**, **crater depth** and **rubble spill** as a ground
height men stand in, and (Post-slice) **ruts** that build up with passes. It also fixes the contract the engine hands
the art: per hit, the building, section, storey, building-local point and frame, effect class and resulting state,
so damage is drawn where it landed (Codex's answer of 2026-12-13, §11). Numbers: §3 (the `destruction_v2` block,
added by the first sim issue, §15). Research, sources and the oracle: `docs/research/46-destruction-v2.md`.*

**PO direction 2026-12-13:** buildings and the ground must break where and how they are hit: a direct mortar hit
on a roof, a grenade through a window, an RPG at a wall, a tank shell, a tank driving into the side of a house;
ground blown out by explosions and tank tracks in mud.

Read with: `destruction.md` (v1: matrix, points, faces, halves, craters, §12 tick order, §13 hash), `buildings.md`
§1-§11 (slots, doors, HE on a garrison) and §19 (states 0-4), `construction.md` §5 (walls cap cover and scale
points), `engineers.md` §6 (the charge), `indirect-fire.md` §4-§5 (direct HE, blast), `combat.md` §3.3 (struck
rounds).

**Design aim: you can read where a house was hit, and it matters there.** The window the RPG hit is the bad
window; the bay the tank shot twice is a hole you can run through; the mortar opens the roof first and kills on
the second bomb; a grenade empties one room and leaves the walls standing; a tank noses into a house and the
infantry go in through the gap behind it. **Fun first:** few states per section (intact, holed, breached; roof
intact, holed, open), points you can count, no new randomness except one draw per man where a wall or floor comes
down on him and one per grenade (did it go in the window), nothing that blocks a moving unit, and the whole-building
states of v1 still decide when the house stops being a house. **Realism:** the triggers and the effects are the real
ones in kind (shaped charges make small holes, HE makes big ones, charges and rams make doorways, roofs stop the
first bomb and not the second, floors split a blast, a grenade in a room is lethal in the room), with times and
counts shortened so a house falls in a minute of tank fire, not an afternoon.

---

## 1. Terms
| Term | Meaning |
| --- | --- |
| tick, cell, b, cells(b), facade cell, door cell, slot, floors(b) | as `buildings.md` §1 and `destruction.md` §1 |
| face(c) | the face a facade cell belongs to (`destruction.md` §8.1: the edge of b's polygon nearest its centre; ties the lower face index) |
| **bay** | a facade cell seen from its face. The bays of face f are its facade cells ordered by `t(c)` = (centre(c) − v_f) · (v_{f+1} − v_f), ascending (ties: y, then x). `bay(c)` = its index on its face. A face may have no bay (a short step, `village_house_1` face 3) |
| **wall section** (b, c, k) | the 2 m bay c of b on storey k, `0 ≤ k < floors(b)`. There is exactly one per slot. Map 01: 603 (§12) |
| **roof cell** (b, c) | cell c of b (every cell, facade or not) as the roof over the top storey. Map 01: 561 |
| WP, RP | the points of a wall section and of a roof cell, integers `0 ≤ P ≤ destruction.max_points` |
| FP(b, k) | the points storey k of b holds (§6) |
| FS(b) | one storey's share of SP: (number of cells of b) × `building_damage.points_per_cell_floor` |
| standing(b) | storeys of b still standing by §6: `floors(b)` at load, falls one at a time |
| floorsNow(b) | `min(floors_s(b), standing(b))` (`buildings.md` §19.4 `floors_s`): the storeys that hold slots |
| top(b) | `floorsNow(b) − 1`, the top storey that holds slots |
| hit P | the points a hit gives b: the matrix entry × the wall's `points_pct` (`construction.md` §5.3); a hit with P = 0 does nothing here either |
| wall hit, roof hit | where a hit lands (§4) |
| group | `bullet`, `shaped`, `blast`, `charge` (`construction.md` §1) and the new **`ram`** (§8) and **`grenade`** (§7) |
| n̂(f), d̂(f), L_f | outward unit normal of face f (the side away from b's interior); the unit vector from v_f to v_{f+1}; the face's length in metres |

## 2. What v2 changes
| | v1 (built) | v2 |
| --- | --- | --- |
| Where a building is damaged | D(b) and one face per hit | D(b), the face, **and a wall section or roof cell, and a storey** (§4) |
| A slot's cover row | state(b)'s, or state 2's when its face is holed | the worst of: state(b), face holed → 2, **its section holed → 2, breached → 3** (§5.1) |
| Doors | every outside 4-neighbour is a door, 1 man / 0.5 s | the same, plus **breach doors**: the doors of a bay breached on storey 0 let 2 men in per 0.5 s, and a `Garrison` aimed at that bay uses it (§5.2) |
| Upper floor lost | only at state 2 | also when **that storey's own points** reach half its share (§6) |
| HE inside a building | every man inside: `f(d) × he_inside` | the same **× a storey factor**: a roof burst hurts the top storey, a wall hit its own storey, 0.3 per storey between; the first bomb on an intact roof cell bursts on the roof (× 0.5) (§7.1) |
| Grenades | smoke only | **frag grenades thrown into windows**, a room blast on one storey, no structural damage (§7.2) |
| Tanks and houses | building cells impassable to everything | the same, plus **`Ram`**: an MBT noses into a house wall and leaves a breach (§8) |
| Craters | a cover/movement overlay, flat | the same overlay, **plus a depth** units stand in (§9.1) |
| Rubble | ruin cells of b only | plus **spill** on b's door cells at states 3-4 (§9.2) |
| Ruts | none | Post-slice: a per-cell rut level from vehicle passes, terrain and wetness (§10) |
| What the engine gets | `BuildingDamaged`, `BuildingFaceHoled`, `CellDamaged` | plus `BuildingHit`, `SectionDamaged`, `RoofDamaged`, `FloorLost`, `BuildingRammed`, `GrenadeThrown`, a building-local frame per section and a ground offset field (§11) |

Everything else in `buildings.md` §19 and `destruction.md` stays: SP, D(b), states 0-4 and their thresholds, the
collapse rolls, the half that falls, ruin cells, the matrix, props, lines, woods, trees.

## 3. Data: `combat_rules.json` → `destruction_v2`
A new top-level block (the `destruction` loader rejects unknown keys, so v2 does not add keys there). It is added
on a data branch and merged **with** the first sim issue (§15), which reads it; a later sim issue that needs a key
reads it then. Tables without the block play exactly as v1 (T-DV2-1). Schema: a `destruction_v2`
property in `data/schema/combat_rules.schema.json`, on the same branch.

```json
"destruction_v2": {
  "doc": "docs/design/destruction-v2.md (#833)",
  "section": {"holed_points": 8, "breached_points": 40, "holed_state": 2, "breached_state": 3,
              "breach_kill": 0.25, "breach_supp": 30, "breach_door_interval_mult": 0.5},
  "roof": {"holed_points": 8, "open_points": 24, "intact_burst_mult": 0.5},
  "floors": {"collapse_pct": 50, "between_mult": 0.3, "collapse_kill": 0.1, "collapse_supp": 30},
  "grenade": {"weapon": "frag_grenade", "carriers": ["infantry", "engineer"], "per_squad": 4,
              "min_range_m": 10, "throw_range_m": 25, "max_floor": 1, "in_window": [0.7, 0.4],
              "delay_s": 2, "cooldown_s": 10, "inner_m": 3, "outer_m": 10, "supp_radius_m": 15,
              "room_exposure": 0.9, "out_offset_m": 0.5},
  "ram": {"classes": ["mbt"], "max_wall_cm": 40, "points": 40, "half_bays": 1, "upper_pct": 50,
          "reach_m": 1.5},
  "ground": {"crater_cm": {"crater": -30, "crater_large": -100},
             "spill": {"cm": 40, "cover": "light", "concealment": 0.2,
                       "mult_foot": 1.5, "mult_wheeled": 2.0, "mult_tracked": 1.2}},
  "ruts": {"pass_points": {"wheeled": 10, "tracked": 15}, "terrain_pct": {"open": 60, "field": 100,
           "track": 40, "forest": 60, "urban": 0, "road": 0, "marsh": 150, "water": 0},
           "wetness_pct": {"dry": 25, "wet": 100, "frozen": 0}, "max_cells": 65536,
           "states": [{"id": "none"},
                      {"id": "rutted", "points": 30, "cm": -10, "mult_foot": 1.0, "mult_wheeled": 1.3, "mult_tracked": 1.0},
                      {"id": "churned", "points": 120, "cm": -25, "mult_foot": 1.2, "mult_wheeled": 2.0, "mult_tracked": 1.1}]}
}
```

| Key | Meaning | Section |
| --- | --- | --- |
| `section.holed_points`, `breached_points` | WP thresholds of states 1 and 2 of a wall section | §5 |
| `section.holed_state`, `breached_state` | the `building_damage.states` row a slot on a holed / breached section reads at least | §5.1 |
| `section.breach_kill`, `breach_supp` | a man on a slot whose section becomes breached: kill chance, suppression | §5.1 |
| `section.breach_door_interval_mult` | door interval × this through a breach door | §5.2 |
| `roof.holed_points`, `open_points` | RP thresholds of roof states 1 and 2 | §5.3 |
| `roof.intact_burst_mult` | a roof hit on an intact roof cell bursts on the roof: × this | §7.1 |
| `floors.collapse_pct` | the top standing storey falls at `FP ≥ collapse_pct % × FS` | §6 |
| `floors.between_mult` | blast exposure × this per storey between the burst and the man | §7.1 |
| `floors.collapse_kill`, `collapse_supp` | men on a storey that falls: kill chance, suppression | §6 |
| `grenade.*` | §7.2 | §7.2 |
| `ram.*` | §8 | §8 |
| `ground.crater_cm` | ground offset of a showing crater, by crater state id | §9.1 |
| `ground.spill` | the rubble-spill overlay and its offset | §9.2 |
| `ruts.*` | §10 (Post-slice; the first sim issue loads and checks it, nothing reads it until the ruts issue) | §10 |

All points are integers, chances in [0, 1], multipliers > 0 (passability never shrinks, `destruction.md` §3.3),
offsets in whole centimetres in [−200, 200].

## 4. Where a hit lands (step 5)
Every hit that today adds P > 0 to D(b) (`destruction.md` §3.3, §8; `construction.md` §5.3; `engineers.md` §6)
now also lands on **one wall section or one roof cell**, and the same P goes to D(b) (capped at SP as built), to a
face, to that section or roof cell and to one storey. One rule per delivery:

| Hit | Lands on | Storey k | Face (changes `destruction.md` §8.1 for wall hits) |
| --- | --- | --- | --- |
| **Struck round** on a garrisoned man m in b (`destruction.md` §3.3) | wall section (b, slotCell(m), slotFloor(m)) | slotFloor(m) | face(slotCell(m)), as built |
| **Indirect impact** (`delivery: indirect`) with cell(I) in b | **roof cell** (b, cell(I)) | top(b) | the face nearest I, as built |
| **Direct impact** (`direct`, `direct_soft`) with cell(I) in b | wall section (b, c*, k*), c* below | the target's slotFloor if the target is garrisoned in b, else 0; capped at top(b) | face(c*) |
| **Charge** (`engineers.md` §6) on b | wall section (b, A, 0), A the charge's aim cell (a facade cell) | 0 | face(A) |
| **Ram** (§8) | wall sections (b, c, 0) and (b, c, 1) of the rammed bays | 0 (and 1) | face(c) |
| **Grenade** (§7.2) | nothing (P = 0: a room blast is not structural) | | |

**c\* of a direct impact:** cell(I) if it is a facade cell of b; else the target's slot cell if the target is
garrisoned in b (the round came in through his window, scatter carried it deeper); else the facade cell of b
nearest I (squared distance from its centre; ties y, then x).

**Splash along the wall** (k(W) = `destruction.splash_cells[W]`): a wall hit with k(W) ≥ 1 also gives ⌊P / 2⌋ to
the sections of the **same face and storey** whose bay is within k(W) of bay(c*) (clipped to the face). An indirect
hit with k(W) ≥ 1 gives ⌊P / 2⌋ to the **roof cells of b** within k(W) cells (Chebyshev) of cell(I). Splash goes to
sections and roof cells only, not again to D(b), the face or the storey: the building's points stay those of v1.

**Storey points:** FP(b, k) += P, once per hit (not for splash).

**The hit point on the bay**, for the presentation (§11): `u` = clamp(round(10 × (t(I) − t(c*)) / L_f + 10),
0, 20) decimetres from the bay's start, where t is the projection of §1 (I itself for impacts and charges; the bay
centre, 10, for struck rounds, rams and splash). Stored with the section whenever its state rises (§12), so the hole
stays where the hit that made it landed.

**A ruined building** (state 4) takes no section, roof or storey points (as D, `destruction.md` §12.1). **Fallen
half** (state 3): sections whose cell is in the fallen half keep their points and take no more; the presentation
draws them fallen (§11.3).

## 5. Section and roof states, and what each does
States go only up (`destruction.md` §3.3), and change only in the destruction step (§12), so every shot and blast
of a tick meets the house as it was at its start.

| Section state | WP | What it is | Rules |
| --- | --- | --- | --- |
| 0 `intact` | 0 | | as v1 |
| 1 `holed` | 8 | a hole you can fire through and fragments come in by (shaped charge, HMG burst, 30 mm) | the slot reads at least state 2's row (§5.1) |
| 2 `breached` | 40 | the bay is gone to a gap a man walks through | at least state 3's row; on storey 0 its doors are **breach doors** (§5.2); a man on its slot rolls `breach_kill` when it happens |

| Roof state | RP | What it is | Rules |
| --- | --- | --- | --- |
| 0 `intact` | 0 | | a roof hit here bursts on the roof (§7.1) |
| 1 `holed` | 8 | a hole the size of a bomb's burst | the next roof hit here bursts inside |
| 2 `open` | 24 | the roof over this 2 × 2 m is gone | as holed (presentation: sky through) |

### 5.1 Cover on a damaged section (changes `destruction.md` §8.2)
A man on slot (c, k) of b reads the cover row and `he_inside` of building state
`max(state(b), face holed ? holed_state : 0, section holed ? holed_state : 0, section breached ? breached_state : 0)`
(states 2 and 3 of `building_damage`), then the slot wall's caps of `construction.md` §5.2. **When his section
becomes breached** (destruction step, §12) a living man on it draws `rng.unit()`: `< breach_kill` → killed outright,
`Kill` from the hit's firer (as `buildings.md` §19.5 step 2); a survivor gains `breach_supp` (30) points (no
`supp_mult`, capped as built). The wall he was behind has just blown in. He keeps the slot (the gap is still the
place to fire from); the garrison reslots by §6.3 only as built.

**Line of sight does not change** with a section or roof state: building cells stay opacity 1 (rooms, floors and
inner walls still block a view through a house), and the man at the slot already sees out of his own cell. **Cover
for men outside** using the building does not change either (a building cell is a building cell until ruin).

### 5.2 Breach doors (changes `buildings.md` §4, §5.1, §10.2)
The **breach doors** of b are the door cells 4-adjacent to a facade cell whose storey-0 section is `breached`.
- A `Garrison` whose `target` lies in a facade cell with a breached storey-0 section gets as D the breach door of
  that cell nearest `target` (squared distance; ties y, then x); any other target picks D as built. **The player
  clicks the hole to go in through it.**
- Each man through a breach door, in or out, sets `nextDoorTick = tick + round(door_interval_s × 20 ×
  breach_door_interval_mult)` (5 ticks): two abreast through a gap, where a doorway takes one.
- Exit doors (`buildings.md` §10.1) are picked as built; a breach door picked that way also gets the short interval.
- Building cells stay impassable to every mobility: a breach is a door, not a road.

### 5.3 Roofs
A roof cell matters to the rules only through §7.1: an intact roof cell takes the first bomb on the tiles. Upper
storeys and their views go by §6 and by state(b), not by roof cells: the roof is the warning, the storey is the loss.

## 6. Storeys come down one at a time (per-floor damage)
In the destruction step, after the building damage step of `buildings.md` §19.5 for b: if `standing(b) ≥ 2` and
`FP(b, standing(b) − 1) × 100 ≥ collapse_pct × FS(b)`, the top standing storey **falls**: `standing(b) −= 1`, emit
`FloorLost` (b, k). At most one storey per building per tick (the points the next storey gets come from later hits).
Storey 0 never falls by this rule: the ground floor is the building, and D(b) decides it.

Then, in soldier index order, every living man inside b with `slotFloor = k`: one draw, `< collapse_kill` → killed
(`Kill` from `lastDamager(b)`), else `collapse_supp` points; he drops to storey `floorsNow(b) − 1` on the same cell,
and every squad in b reslots as `buildings.md` §19.5 step 4 (the same code: shared slots, lower member keeps it,
`reslot_hold_s` cooldown). When the same tick also takes b to a state that loses floors, the drop and reslot run
once, after both; only men on the storey that fell by **this** rule draw `collapse_kill`.

Capacity, slots, elevated and the read API follow `floorsNow(b)` everywhere `buildings.md` §19.4 reads `floors_s`.
When state 2's `floors_lost` comes after a storey has fallen, `floorsNow` = min of the two: a storey is never lost
twice. **Map 01 houses:** FS 72, the upper storey falls at 36 storey points: five 81 mm bombs on the roof, before the
house reaches `structural` at D 58 (§13, case 1). The church (3 storeys, FS 126) loses its belfry storey at 63.

## 7. Blasts inside a building
### 7.1 The storey factor (changes `buildings.md` §8)
For a garrisoned man on storey k of b and a blast whose cell(I) is in b (`he_inside` case):
```
p = f(d) × he_inside(row) × s(k)
s(k) = base × between_mult ^ |k − k_hit|
k_hit = top(b) for a roof hit, the hit's storey for a wall hit (§4)
base  = intact_burst_mult   if roof hit, roof cell (b, cell(I)) intact, and floorsNow(b) = floors(b)
        1                   otherwise
```
A storey lost (by §6 or by state) leaves the remaining top storey without a roof over it: base 1. The outside case
(a burst outside b) is unchanged (0.15). Suppression inside: `weapon.suppression × (1 − d / supp_radius) ×
s(k)`. One draw per man, as built.

**Map 01, `village_house_1`, a 81 mm bomb on the roof at d 7.3 m (f 0.71):** v1 gave every man inside 0.43. v2:
upstairs 0.21 on an intact roof cell, 0.43 once the cell is holed; downstairs 0.06, then 0.13. **Fun:** the first
bomb is the warning and the roof shows it; the garrison that moves downstairs (or out) before the second bomb
lives; mortars on a held house become a sequence the player can read. **Realism:** tiles and battens detonate a
fused bomb above the room (research §2); a timber floor stops most of the fragments of a burst above it.

### 7.2 Hand grenades through windows
A new weapon `frag_grenade` (kind `he`; the grenade sim issue adds its `weapons.csv` row and its matrix row of
zeros but `vehicle` 10, `shed` 10, `bales` 20: a grenade wrecks nothing structural). Carried per squad: an
infantry or engineer squad spawns with `per_squad` (4).

**Who throws (step 5, as a shot).** A living soldier of a carrier squad whose squad has grenades left, who would
fire at target T this tick (cooldown 0, `combat.md` §2.3), with T garrisoned in b, `min_range_m ≤ distance ≤
throw_range_m` (10-25 m, from the thrower to the centre of T's slot cell), `slotFloor(T) ≤ max_floor` (1), the thrower not inside a building, not aboard, not
pinned, not broken, and `tick ≥ grenadeReadyTick(thrower)`: he **throws instead of firing**. His weapon cooldown is
set as for a shot; `grenadeReadyTick = tick + round(cooldown_s × 20)`; the squad's grenades − 1. One draw
`u = rng.unit()`: **in the window** if `u < in_window[slotFloor(T)]` (0.7 storey 0, 0.4 storey 1). Emit
`GrenadeThrown` (thrower, b, slotCell(T), storey, in). It lands `round(delay_s × 20)` (40) ticks later at P:
- **in:** P = centre(slotCell(T)), a **room blast** on storey k = slotFloor(T): every living man inside b on
  storey k with `d = distance(man, P) < outer_m` draws once with `p = f(d) × room_exposure` (inner 3, outer 10);
  suppression `weapon.suppression × (1 − d / supp_radius_m)` to the men of b on storey k. Nobody else is
  touched: walls and floors hold it. No points to anything. `Impact` (thrower, `frag_grenade`, P, interior = true).
- **out** (it hit the frame and dropped at the foot of the wall): P = centre(slotCell(T)) + n̂(face) × (1 +
  out_offset_m), 0.5 m outside the wall line, an ordinary blast (`indirect-fire.md` §5, garrisons by `buildings.md` §8 outside), friendly fire included.
- If b is ruined before it lands, P is the same point and it is an ordinary blast. A target that died or moved
  does not move P.

**Fun:** the answer to a house you have reached is a grenade, and it is cheap only for the squad that crossed the
last 25 m; it clears one room, leaves the house standing and the other storey unhurt. **Realism:** a fragmentation
grenade's killing radius is about 5 m and its casualty radius 15 m in the open; in a room it is lethal to the room
and the walls stop it (research §3). Throws into a ground-floor window go in most of the time; a first-floor window
at 10-25 m less than half.

## 8. Ram: a tank noses into a house
**Command** `CommandType::Ram` (append), `target` a point on building b; the rammed bay c_t is cell(target)
if it is a facade cell of b, else the facade cell of b nearest target (ties y, then x). Refused at the command step
(`OrderDropped`) when: cell(target) is not a cell of b, or state(b) = 4 (it is rubble: drive over it); the squad is
not a single living vehicle of a class in `ram.classes` (`mbt`); b's structure wall (`construction.md` §1) has
`thickness_cm > max_wall_cm` (40: the church's 60 cm stops a tank; without `constructions.json` every wall is
accepted); c_t has no door cell 4-adjacent to it outward along n̂(face(c_t)) (the approach cell A: the neighbour
in the axis direction nearest n̂).

**Accepted:** a normal move to centre(A) (pathfinder, the command's pace). In the crush step (`destruction.md` §12),
when the vehicle's position is within `reach_m` (1.5 m) of centre(A): the **ram** is queued as a hit for step 5 of
the next tick, and the squad halts. The ram hit (group `ram`, read from the wall's `blast` column of `points_pct`):
`P = ⌊points × pct / 100⌋` to D(b), face(c_t) and FP(b, 0); `P` to the storey-0 sections of bays `bay(c_t) ±
half_bays` on that face; `⌊P × upper_pct / 100⌋` to the storey-1 sections above them (if b has two storeys). On a
house (`brick_380`) that is 40 → up to three bays breached on storey 0 (6 m; fewer at a corner), the bays above
holed, D + 40. A queued ram lands even if the tank is killed before the next tick's step 5: it already hit. Men on those
storey-0 slots take the breach roll of §5.1 (0.25 killed, +30). Emit `BuildingRammed` (vehicle, b, c_t).

The tank stays outside: building cells stay impassable, it does not drive through (§16). It is not damaged.
**Fun:** an armoured way into a held house, and the infantry follow it in at two a time; the tank is now parked
nose-in to a building, close enough for an RPG from the floor above. **Realism, and where fun wins:** in towns tanks
more often opened walls with the main gun for the infantry to go through (Fallujah 2004, research §4), which the
tank-shell case already gives; driving a 60 t vehicle into a house wall is cruder and rarer, and thick
masonry (a church) stops it. We keep it because the PO asked for it and it reads at a glance; we stop at the wall
because a tank inside a house is a tank stuck in a cellar.

## 9. Ground: depth and spill
### 9.1 Crater depth
A cell whose crater **shows** (`destruction.md` §6: a ground state > 0, no water, no building, no feature) has the
ground offset `ground.crater_cm[state]` (−30 cm for `crater`, −100 for `crater_large`). The offset is **derived**
from the crater state (no new state, no hash change). Rules:
- the crater overlay of `destruction.md` §6 stays the whole rule effect (cover for the man in it, slower going);
- the offset **does not enter the slope rule** of `maps.md` §4 (`rebuildCosts` reads `heightAt`, never the offset):
  the overlay multipliers already are the crater's cost, and a 1 m hole over 2 m would otherwise read as a 50 %
  grade and shut the cell to wheels;
- the read API gives `groundHeightM(x, y)` = `heightAt` + offset at a cell centre. **Every ground unit is drawn at
  it**: the man in the crater stands in the crater. LOS is unchanged (the sim's LOS has no height, `combat.md`
  §1).

### 9.2 Rubble spill
When b reaches state 3, its door cells 4-adjacent to a facade cell of the **fallen half** get the `spill` overlay;
at state 4, all its door cells. The overlay (light cover, concealment 0.2, foot ×1.5, wheeled ×2.0, tracked ×1.2,
+40 cm) **combines** with the terrain and any crater exactly as a crater does (`destruction.md` §6: the better
cover, the larger concealment, multipliers multiplied, capped at 15.9). It is derived from state(b), fallenHalf(b)
and the static door cells: no new state. Costs of the changed cells are rebuilt in the destruction step with the
ruin's. **A ruined house spills into its street:** wheels slow at it, men lie in it.

What the presentation adds that rules never read (Golden rule 3): the crater rim and spoil (raised earth round a
crater cell, its size from the impact's weapon), scorch, fresh earth colour, the shape of the bowl between cell
centres, rubble pieces in the spill, dust.

## 10. Ruts and mud (Post-slice)
A per-cell **rut** table, entries `{cell, P, state, dir}` kept sorted by cell index (its own table, capped at
`ruts.max_cells`; past it no new entries, as `destruction.md` §16).
- **Passes** (crush step, after movement): each living ground vehicle, in soldier index order, whose cell changed
  this tick adds `⌊pass_points[mobility] × terrain_pct[terrain(c)] × wetness_pct[ground] / 10000⌋` to its new cell
  c (a feature cell or building cell adds nothing); `dir` = the step's axis (0 E-W, 1 NE-SW, 2 N-S, 3 NW-SE).
- **Wetness:** the scenario's optional `ground` (`dry`, `wet`, `frozen`; absent = `wet`), set in the scenario file by
  the ruts issue (`scenario.schema.json`).
- **State** (destruction step): the highest `ruts.states[k].points ≤ P`. Overlay combined as a crater's;
  ground offset `cm` added to the crater's. Event `CellDamaged` (cell, `rut`, state).
- **Map 01 wet field** (pct 100 × 100): a wheeled vehicle adds 10 a pass, a tank 15: `rutted` after 3 truck passes
  or 2 tank passes, `churned` after 12 truck or 8 tank passes. Dry: a quarter (a truck adds 2). Road: never.
- **Fun:** the lane every truck takes turns to mud and slows the next truck: spread your supply runs. **Realism:**
  soft-soil mobility models rate the soil after 1 and after 50 passes (VCI1, VCI50); rut depth grows with load and
  passes, and wet clay fails first (research §5).

## 11. The contract with the presentation
Codex's answer (`docs/art/claude-brief.md` on Codex's working branch `feature/757-benchmark-mcp`, not yet on
`main`; heading "Codex reply for #833", 2026-12-13; summarised here and item by item in research §7): independently replaceable sections
by facade, floor and bay plus roof plane and bay; the renderer gets authoritative section state and an opening
boundary, rebuilds dirty sections from cumulative state, coalesces within a frame; ground as a signed height field
with an origin, spacing, revision and changed rectangles; ruts as track paths and depth. v2 is designed to that.

### 11.1 Identity and frames (static, from the map; computed by the sim at load and by tools alike)
| Item | Definition |
| --- | --- |
| building id | the map entry's `id` and its index b |
| section id | (face f, bay j, storey k); string `"<building id>/w<f>.<j>.<k>"`; index `sectionIndex(b, c, k)` = (rank of c in b's facade cells sorted y, then x) × floors(b) + k |
| roof id | cell c; string `"<building id>/r<x>.<y>"` |
| building-local frame | origin v_0 of the polygon, x̂ = d̂(0), ŷ = ẑ × x̂ (counter-clockwise), ẑ up; metres; ground 0 = `heightAt` of the building's lowest cell |
| section frame | origin = v_f + d̂(f) × (t(c) / L_f − 1), on the wall line at the bay's start; tangent d̂(f); normal n̂(f); up ẑ; storey base height k × `floor_height_m` (3.5) |
| roof frame | the cell square `[2x, 2x+2] × [2y, 2y+2]` at the top of the walls (`height_m` of the map entry), normal up |
| layers, material | the building's construction (`construction.md` §4: walls, upper walls, skin, roof); the section's course by its storey height (`wallAt`) |
| cosmetic seed | `hash(map id, building id, section id)`: stable across replays and reloads; the presentation may use it freely |

### 11.2 Events (output only; never read by the sim; one id each)
Every event carries **`(tick, seq)`**, seq its index in the tick's event list: a stable event id for dedupe on
replay. New events:

| Event | Fields | When |
| --- | --- | --- |
| `BuildingHit` | b, kind (wall / roof), section or roof id, storey, I (sim metres; struck rounds: centre(c) + n̂ × 1 m at the storey's aim height), group, weapon, P, interior (false) | every hit of §4 with P > 0, in step 5 (chips, scorch, dust, debris: the cosmetic layer) |
| `SectionDamaged` | b, section id, storey, state (1 holed, 2 breached), u (dm), group | a wall section's state rose (destruction step); one per section per tick |
| `RoofDamaged` | b, roof id, state | a roof cell's state rose |
| `FloorLost` | b, storey | §6 |
| `BuildingRammed` | vehicle, b, bay c_t | §8 |
| `GrenadeThrown` | thrower, b, slot cell, storey, in | §7.2; its landing is an `Impact` with `interior` true when in |
| `Impact` | gains `interior` (bool) | true only for a grenade in a window |

Built events keep their meaning: `BuildingDamaged` (b, state), `BuildingFaceHoled`, `CellDamaged` (crater and rut
cells, the changed ground rectangles), `PropDamaged`, `TreeDamaged`.

### 11.3 Read API (const; enough to rebuild everything from a snapshot)
`sectionCount(b)`; `sectionAt(b, i)` → {cell, face, bay, storey, P, state, u}; `roofState(b, c)`, `roofPoints(b, c)`;
`floorPoints(b, k)`, `floorsStanding(b)`, `floorsNow(b)`; `buildingRevision(b)` (§12); `sectionFallen(b, i)` (derived:
its cell is in the fallen half, or its storey ≥ floorsStanding(b), or state(b) = 4); `breachDoors(b)`;
`groundOffsetCm(cell)` and `groundHeightM(x, y)`; `groundRevision()`; `spillAt(cell)`; (Post-slice) `rutAt(cell)` →
{P, state, dir}; per squad `grenadesLeft(s)`.

### 11.4 What the presentation does with it (the art lane's side, for Codex)
- **Buildings:** on load or snapshot, build every building from `sectionAt` / `roofState` / `floorsStanding` /
  state(b); then, per frame, rebuild the sections and roof cells named by that frame's `SectionDamaged` /
  `RoofDamaged` / `FloorLost` / `BuildingDamaged` events (coalesced per section, with the neighbours at a shared
  edge), and apply `BuildingHit` marks (chips, scorch, cracks) to the section's surface at I. `buildingRevision`
  tells it a building is out of date. The opening of a section is drawn from its **state, u and construction**:

  | Section state | Canonical opening (section frame: u along the bay from its start, v up from the storey base) |
  | --- | --- |
  | holed, storey 0 or 1 | an irregular hole about 0.6 m across, centred at (u, 1.0 m) (u clamped to [0.4, 1.6] m), its edge the construction's `holed` step (`construction.md` §6) |
  | breached, storey 0 | the bay open from the floor to 2.2 m, the full 2 m wide, ragged top |
  | breached, storey ≥ 1 | the bay open from 0.4 m to 2.8 m over the storey base, the full width |
  | fallen (derived) | the section gone; rubble of its construction below it |
  | roof holed / open | a hole of about 1 m / the whole 2 × 2 m cell open, rafters showing |

  The exact edge, chips and debris are the art's (cosmetic seed). A grenade (`interior` true) leaves the outside as
  it was: smoke and dust from the window only. State 4 draws the existing whole ruin (Codex: keep it for the final
  state). The rule of truth holds: nothing drawn is read back.
- **Ground:** the field is `heightAt + groundOffsetCm` at cell centres (2 m spacing, origin (0, 0) at the map's
  south-west corner, +x east, +y north, metres; the offset in cm). Changed cells arrive as `CellDamaged` (crater,
  rut) and with `BuildingDamaged` at states 3-4 (spill); `groundRevision()` rises once per tick in which any offset
  changed. The presentation keeps its own finer mesh between the cell centres (Codex's trial: 16 m tiles at 0.25 m
  vertex spacing, dirty-tile uploads), shapes crater bowls and rims from the `Impact` point and weapon, and draws ruts
  as continuous tracks from the vehicle positions it sees each frame, with depth from the rut state and the track
  direction from `dir` after a reload.

## 12. Order of a tick, state, hash, budget
**Tick** (adds to `destruction.md` §12, `buildings.md` §19.8):
5. Shots (struck rounds land on sections, §4); grenade throws (draw `u`); grenades landing this tick (room blasts);
   impacts and charges (roof and wall hits, storey points, splash); queued ram hits.
6. Apply; the destruction step: for each building in index order: the building damage step (`buildings.md` §19.5);
   then its section states (bays in section index order: breach rolls, events), roof states, the storey rule (§6),
   one drop-and-reslot for the building; spill cells (§9.2); then props, cells as built. Costs rebuilt and
   refreshed once.
8. Movement; the crush step: rams that reached reach_m are queued (§8); (Post-slice) rut passes.

**State** (in `World::stateHash()` and the snapshot):
| Per | Stored | Bytes (map 01) |
| --- | --- | --- |
| wall section | WP (u16), state (u8), u (u8) | 603 × 4 = 2,412 |
| roof cell | RP (u16), state (u8) | 561 × 3 = 1,683 |
| building | FP per storey (u16 × floors), standing (u8), revision (u32) | 24 × 2 + 13 × 5 = 113 |
| squad | grenades left (u8) | ≤ 1 per squad |
| soldier | grenadeReadyTick (u32) | 4 per infantry soldier |
| grenade in flight | thrower, b, P, storey, in, landing tick | ≤ 1 per thrower at a time |
| squad (ram) | ram target b, c_t, A; `ramming` flag | while ordered |
| (Post-slice) rut cell | cell (u32), P (u16), state (u8), dir (u8) | ≤ 65,536 × 8 = 512 KB cap; a slice game: a few thousand |

Fixed v2 state on map 01: under 5 KB, hashed in index order. Crater depth, spill and `sectionFallen` are derived and
add nothing. `revision(b)` rises once per destruction step in which any section, roof cell, storey or state of b
changed. `groundRevision` is a World counter (hashed). The `destruction_v2` block joins
`DataTables::contentHash()` when the sim reads it; every `--data` reference hash moves once, and runs with HE on
buildings play differently (the lead re-records them).

**Sim cost:** a hit finds its section through a static per-cell table (facade rank, face, bay) built at load: O(1);
splash ≤ 2 × 2 + 1 bays or ≤ 5 × 5 roof cells; the grenade check runs only for a soldier whose target is garrisoned.
Nothing here walks the grid.

**Presentation budget** (to measure, Codex's trial numbers, unmeasured): 64 near ground tiles of 16 m at 0.25 m
(524,288 triangles before culling), a 128² RGBA8 mask per near tile (4 MiB), 4 dirty tile uploads a frame; section
rebuilds are **rule swaps** (`destruction.md` §16: drawn the frame the state changes, never queued), at most one
per changed section per frame; test 64 visible craters and 256 overlapping track segments, then double both, at 40
and 90 m. `vfx.json` keys follow from those measurements in the Unreal issues (§15), not before.

**RNG:** one draw per man on a section that becomes breached, per man on a storey that falls, per grenade thrown,
per man in a room blast; nothing else.

## 13. The PO's five cases on map 01 (`village_house_1`, b 3)
`village_house_1`: polygon `[[478,462],[498,462],[498,470],[486,470],[486,468],[478,468]]`, `brick_380` (all groups
100 %), 36 cells, 2 storeys, 23 facade cells, 46 sections, 36 roof cells, SP 144 (states at 22 / 58 / 101 / 144),
FS 72, the upper storey falls at 36. Faces and bays (oracle, research §6): face 0 south (y 462) 10 bays (239..248,
231); face 1 east (x 498, the road side) 3 bays (248, 232), (248, 233), (248, 234); face 2 north of the wing 5 bays
(247..243, 234); face 3 none; face 4 north of the main range 4 bays (242..239, 233); face 5 west 1 bay (239, 232).
An EDP rifle squad holds it; ADC attacks from the road to the east.

1. **A direct mortar hit on the roof.** `mortar_81` at (490, 465), cell (245, 232), an interior cell: a roof hit.
   P 8: D 8, FP(3, 1) 8, roof cell (245, 232) **holed** (`RoofDamaged`). The burst was on intact tiles: the men
   upstairs within 18 m take `f(d) × 0.6 × 0.5` (a man at (497, 463), d 7.3: **0.21**; v1 0.43); downstairs × 0.3
   more (0.06). A second bomb into that cell bursts inside: upstairs **0.43**, downstairs 0.13. After the **fifth**
   bomb anywhere on the roof, FP 40 ≥ 36: the upper storey falls (`FloorLost` (3, 1)): each man up there draws 0.1
   and gains 30, all drop to storey 0 and the squad reslots; nobody sees over the hedges any more. D 40: state 1
   (`light`), not yet `structural` (58).
2. **A grenade through a window.** An ADC rifleman at (509, 465), 11 m from the east wall, has target a man at slot
   (248, 232) storey 0 (centre (497, 465)). He throws: 0.7 in. In: 2 s later a room blast at (497, 465) on storey 0:
   that man 0.9; a man at (495, 463) (d 2.8) 0.9; one at (489, 463) (d 8.2) 0.23; nobody upstairs is touched. The
   house takes no points; the outside is unchanged (`Impact` interior). Out (0.3): it bursts at (498.5, 465), at the foot
   of the east wall, 10.5 m from the thrower (outside its 10 m: he is safe); the garrison takes it as a burst
   outside (0.15). `min_range_m` 10 is why: from 5 m, a grenade off the frame would hurt the thrower one throw in six.
3. **An RPG at a wall.** `at_rocket` at a man upstairs at (244, 234) on the wing's north face, a struck round:
   P 8 to D, face 2 and section (244, 234, 1) → **holed** (`SectionDamaged`, u 10): that window now reads the state-2
   row (hit 0.45, block 0.5) and `he_inside` 0.7; the next window along is as good as before. Four more struck RPGs on
   that window: 40 → **breached**: he draws 0.25, gains 30, and the window reads the state-3 row. (Research §1: a shaped-charge
   rocket's hole in masonry is small, often too small to fire through; it takes several to open a gap.)
4. **A tank shell.** An MBT 300 m east fires `cannon_120` HE at the man at (248, 232) storey 0; I lands at (496.5,
   465.2), cell (248, 232), a facade cell: a wall hit, P 20 to D, face 1, FP(3, 0) and section (248, 232, 0) →
   **holed**; the men on storey 0 take `f(d) × 0.6`, upstairs × 0.3. A round that scatters deeper, to (494.5, 465)
   (cell (247, 232), interior): c* = the target's slot cell (248, 232) again. The second hit there: 40 → **breached**:
   the man on the slot draws 0.25 and gains 30; door cell (249, 232) becomes a **breach door**. D 40 (`light`); the
   sixth round (120) is `partial_collapse` as v1.
5. **A tank into the side of the house.** The MBT gets `Ram` at (497.5, 465): c_t = (248, 232) (bay 0 of face 1),
   A = (249, 232). It drives there; within 1.5 m of (499, 465) it rams: storey-0 sections of bays 0 and 1, (248, 232)
   and (248, 233), +40 → **breached** (bay −1 does not exist; the corner (248, 231) belongs to face 0); storey-1
   sections above +20 → **holed**; D 40 (`light`); the men on those two ground slots draw 0.25 each and gain 30.
   `BuildingRammed`. An ADC rifle squad given `Garrison` at (497, 465.5) enters by D (249, 232) at one man every 5
   ticks: 9 men in 2 s, if the house is theirs to take (`buildings.md` §5.2: one side per building; the defenders
   must be out or dead first). The tank sits nose-in at (499, 465).

## 14. Tests the sim must pass (T-DV2)
B0 of `buildings.md` §15 (cells x 50..59, y 50..55; 2 storeys; facade 28; SP 120, FS 60, storey falls at 30, with §15's
test values) on a 128 × 128 open grid. Faces and bays: face 0 south 10 bays (50..59, 50); face 1 east 5 bays
(59, 51..55); face 2 north 9 bays (58, 55) → (50, 55); face 3 west 4 bays (50, 54) → (50, 51); 32 door cells.
Men A (slot (55, 55) storey 1, centre (111, 111)) and B (slot (54, 55) storey 0, (109, 111)) of one squad, 1,000 hp,
unless stated. Impacts by the T-HE hook; struck rounds by T-DESTR-12's runs or a test hook that adds a struck round's
points (same code). Rates: 20,000 trials, ± 0.01.

- **T-DV2-1 (data):** the block loads; each bad key fails naming its path (thresholds not ascending, a chance out
  of [0, 1], `in_window` not `max_floor + 1` long, a ram class not in `units.csv`, a grenade weapon not of kind `he`,
  an unknown key). Without the block: T-DESTR-12's and T-BLD-13's runs give the World hash they give today.
- **T-DV2-2 (sections from the map):** B0 as above (56 sections, 60 roof cells, section of (55, 55) storey 1 = face
  2, bay 3); map 01 gives §12's table and research §6's per-building table exactly (603 sections, 561 roof cells).
- **T-DV2-3 (struck rounds):** `at_rocket` struck rounds on A: after 1, section (55, 55, 1) P 8 `holed`, one
  `SectionDamaged` (u 10), A reads cover 0.45 / 0.5 and `he_inside` 0.7 (B0 in state 0), B reads `garrison.cover`;
  after 5, P 40 `breached`: A gains exactly 30, `Kill` rate over trials 0.25; A's row is state 3's. `hmg_127`: holed
  after 8 struck rounds. `rifle_556`: nothing.
- **T-DV2-4 (roof and storeys):** `mortar_81` at (111, 107) (cell (55, 53), interior): after 1, roof (55, 53) P 8
  `holed`, FP(0, 1) 8, D 8; after 3, roof `open`; after 4, FP 32 ≥ 30: `FloorLost` (0, 1) on that tick, `floorsNow` 1,
  capacity 6, A on (55, 55) storey 0, +30, `Kill` rate 0.1, cooldown ≥ 40; D 32 (state 1). A 5th impact: no second
  `FloorLost`. The same 4 impacts at (101, 101) (cell (50, 50), a corner: roof hits all the same).
- **T-DV2-5 (storey factor):** fresh B0, A and B, one `mortar_81` at (111, 107): hit rates A **0.28**, B **0.0812**;
  with roof (55, 53) set `holed` first: A **0.56**, B **0.1623**; v1 for reference 0.56 / 0.5411. A `cannon_120` at
  (111, 109) aimed at B (storey 0): B `f × 0.6`, A × 0.3. B0 loaded at D 48 (state 2, one storey): T-BLD-19's numbers
  unchanged (base 1).
- **T-DV2-6 (direct HE lands on a bay):** `cannon_120` at (111, 111) aimed at A: section (55, 55, 1) +20 `holed`,
  FP(0, 1) 20; a second: `breached`, A's breach roll. At (111, 109) (interior) aimed at A: section (55, 55, 1); with no
  garrisoned target: section (55, 55, 0) (nearest facade cell, d² 4). u of (110.4, 111) on face 2 (running west): 16.
- **T-DV2-7 (splash):** a breach charge with A = (55, 55): (55, 55, 0) +60 `breached`, bays 2 and 4 of face 2
  ((56, 55), (54, 55)) storey 0 +30 `holed`, storey 1 nothing, D + 60 once. `howitzer_155` at (111, 107): roof cells
  within 2 of (55, 53) +22 (the centre +45), and FP(0, 1) 45 ≥ 30: the upper storey falls the same tick.
- **T-DV2-8 (breach doors):** an empty B0 after T-DV2-7's charge: a 9-man squad's `Garrison` at (111, 111.5): D = (55, 56); entries 5 ticks
  apart. `Garrison` at (101, 101): D as built, 10 ticks. An exit through (55, 56): 5 ticks.
- **T-DV2-9 (grenades):** an enemy man C on slot (55, 55) storey 0; a player-0 rifleman at (111, 121) (10 m from
  C's slot centre) with target C: throws (not fires); `GrenadeThrown`; in-rate 0.7; in: landing on tick + 40, hit
  rates of player-1 men on storey 0: on (55, 55) 0.9, on (53, 55) 0.7714,
  on (51, 55) 0.2571, on (50, 55) 0, anyone on storey 1 or outside 0; D, sections, faces unchanged. Out: an `Impact`
  at (111, 112.5). Target on storey 2 (a 3-storey test building) or the thrower at 9 m or 26 m: he fires instead. Grenades 4 → 0,
  then he fires. Cooldown: no second throw within 200 ticks.
- **T-DV2-10 (ram):** an `mbt` squad at (111, 140), `Ram` at (111, 110.5) (cell (55, 55)): c_t (55, 55), A (55, 56); on arrival the
  next tick: (54..56, 55) storey 0 +40 `breached`, storey 1 +20 `holed`, D 40, `BuildingRammed`; the tank stays at
  A, B0's cells stay impassable. Refused: a wheeled vehicle, an `ifv`, an infantry squad, a ruined B0, a B0 with
  structure wall `brick_600`, a bay whose outside neighbour is a wall cell.
- **T-DV2-11 (ground):** T-DESTR-11's craters give `groundOffsetCm` −30 / −100 and costs exactly T-DESTR-11's (no
  slope effect). A wall cell with a crater under it: 0 until the wall is gone. B0 hooked to 120: 32 spill cells,
  +40, costs foot round(1.2 × 1.5 × 16) = 29, tracked round(1.4 × 1.2 × 16) = 27 (wheels: the tight-cell cost
  next to a building, as built, from round(1.6 × 2.0 × 16) = 51);
  at state 3 (low half fallen) only the low half's door cells.
- **T-DV2-12 (contract):** every event of §11.2 with its fields; `(tick, seq)` unique in a run; after a snapshot round
  trip the read API of §11.3 returns the same values; `buildingRevision` rises once per step with a change.
- **T-DV2-13 (determinism):** a replay with mortars, a tank, a ram and grenades on B0: same hash twice; `fromReplay`
  matches; Linux = Windows.
- **T-DV2-14 (slice soak, reported, not a gate):** the slice AI vs AI soak on the PR's main and the PR, same seeds
  (at least 600): win shares, median end tick, per game the number of section, roof and storey changes and buildings
  reaching each state. The storey factor makes the first mortar bomb on a held house half as deadly upstairs: the
  lead decides on a balance follow-up.
- **T-RUT (Post-slice):** passes, terrain and wetness numbers of §10, `dir`, the cap, the overlay and offset, hash.

Tests that change with v2 (the sim issue updates them, from this page): every test that pins `buildings.md` §8
exposures for **indirect** HE in an **intact** building (now × 0.5 on an intact roof cell, × 0.3 per storey
between), and T-DESTR-12's face of an impact (now face(c*) for direct hits).

## 15. Build order and issues
All filed without `ai-ready`: the lead releases them. Data: branch `feature/833-destruction-v2-data` (the
`destruction_v2` block of §3 and its schema), brought in by #848.
1. **#847 (role:lead, validator, M5), before the data:** `destruction_v2` cross-checks: thresholds ascending,
   `in_window` length `max_floor + 1` and `max_floor < garrison.max_floors`, `grenade.weapon` in `weapons.csv`
   (once #850 adds it), ram classes in `units.csv` with tracked mobility, `ground.crater_cm` keys the crater states,
   `ruts.terrain_pct` keys = `terrain.csv` classes, passability never shrinks for spill and rut states.
2. **#848 (role:sim, M5), after #847:** loader for `destruction_v2` (the data branch), sections, roof cells, storey
   points and the storey rule, §5.1 cover and breach roll, §5.2 breach doors, §7.1 storey factor, events and read
   API of §11, hash. T-DV2-1-8, 12-14.
3. **#849 (role:sim, M5), after #848:** `Ram` (§8). T-DV2-10.
4. **#850 (role:sim, M5), after #848:** hand grenades (§7.2): the `weapons.csv` row and matrix row, carriers, the
   throw, the room blast. T-DV2-9.
5. **#851 (role:sim, M5), after #848:** ground offsets and spill (§9). T-DV2-11.
6. **#852 (role:unreal, M5), after #848:** buildings drawn by section from §11 (events, read API, frames), grey-box
   openings until Codex's section kit arrives; the debug overlay shows WP / RP / FP. The section kit itself is the
   art lane's (Codex).
7. **#853 (role:unreal, M5), after #851:** ground height from `groundHeightM` (craters, spill) on the battle ground
   mesh, units placed on it, dirty tiles; measure Codex's trial budget.
8. **Post-slice:** #854 (role:sim) ruts (§10, scenario `ground`); #855 (role:unreal) rut and track marks.

## 16. Not yet
Driving through a house (a tank inside a building); men moving between storeys or rooms by choice; rooms as sim data
(a room blast reaches by distance on its storey); assault inside a building (`buildings.md` §17); stairs; floors
falling on the men below; fire spreading through a house; repair; engineers clearing rubble and spill; craters
filling with water; persistence of sections, roofs and storeys between campaign battles (with #618).
