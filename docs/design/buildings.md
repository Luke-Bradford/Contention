# Buildings: infantry garrisons (v1: #201; S1 built #247, S2 built #259, S3 #227)

*Infantry entering, fighting from and leaving buildings. Numbers: `data/combat_rules.json` → `garrison`
(schema `data/schema/combat_rules.schema.json`). Background, sources and why each number:
`docs/research/21-garrisoning.md`. Rules this page changes are marked "changes `combat.md` §x" (or
`indirect-fire.md`, `formations.md`, `orders.md`, `hud.md`); everything else there applies unchanged to
garrisoned soldiers. S1 (buildings in World) and S2 (the garrison lifecycle) are built; S3 (fighting
from inside, §7–8) and the Unreal side are not. The sim and Unreal issues are in §18; rulings made while
building S2 are marked (#257).*

Design aim: **a building is a strongpoint you must work to take.** A squad in a house is hard to hit with
rifles and machine guns, sees over hedges from upstairs, and can only shoot out of the sides that face the
enemy. The answer is the heavy machine gun, HE (mortars, tank guns) and suppression until the squad breaks
and has to run out into the open. Getting in and out is the risky moment: one man through the door every
half second. Realistic in shape (doctrine: a squad per house, upper floors for observation, rifles do not
go through masonry, the .50 does); fun first in the simplifications (no door data: any outside cell is a
door; capacity from the footprint; whole squads only; **buildings are indestructible in M1**).

## 1. Terms
| Term | Meaning |
| --- | --- |
| tick | 1/20 s; "N s" in data means `round(N × 20)` ticks |
| building b | a `building` feature of the map, numbered `b = 0, 1, …` in **map file order** among buildings |
| cells(b) | the cells rule P gives b's polygon (`maps.md` §1). Buildings never share a cell (validator, §18 item 1) |
| facade cell | a cell of b with at least one 4-neighbour (E, W, N, S) that is not a cell of b |
| door cell | a cell that is not a building cell of any building, is in the grid, is passable on foot, has no feature, and is a 4-neighbour of a cell of b. Every door cell of b is a door; there is no door data (fun first) |
| floors(b) | `clamp(floor(height_m / floor_height_m), 1, max_floors)` |
| capacity(b) | `min(max_capacity, floor(|cells(b)| × 4 × floors(b) / m2_per_soldier))` soldiers (4 = m² per cell) |
| slot | a pair (facade cell, floor), floor 0 = ground. b has `|facade(b)| × floors(b)` slots |
| inside | a soldier is inside b when it holds a slot of b (sim state per soldier) |
| occupants(b) | living soldiers inside b |
| elevated | a soldier inside a building on a slot with floor ≥ 1 |
| garrisoned squad | a squad with garrison state `Garrisoned` (§2) |
| seeker | `formations.md` §11.1: a living member whose class has `uses_cover: true` |
| Q, Qc | the squad's threat point and its cell (`formations.md` §11.3), stored in the built `coverThreat` |

## 2. Data: `combat_rules.json` → `garrison`
| Key | Value | Meaning |
| --- | --- | --- |
| `floor_height_m` | 3.5 | metres of building height per floor |
| `max_floors` | 3 | floors are capped here (a tower is not a block of flats) |
| `m2_per_soldier` | 40 | floor area per soldier for capacity |
| `max_capacity` | 24 | no building holds more |
| `door_radius_m` | 2.0 | a man this close to his door cell's centre can go in |
| `door_interval_s` | 0.5 | one man through the door per this many seconds, per squad (10 ticks) |
| `reslot_s` | 5.0 | a garrison re-picks its windows this often (100 ticks) |
| `reslot_hold_s` | 2.0 | a man who changes slot cannot fire for this long (40 ticks) |
| `elevated_spot_mult` | 1.2 | an elevated observer's spot range is multiplied by this |
| `cover` | `hit_mult` 0.4, `block_chance` 0.6, `block_pen` 2, `supp_mult` 0.4, `recovery_mult` 2.5 | the cover row of every garrisoned soldier (§7.3); same meaning as `combat.md` §3.2 |
| `he_exposure` | `inside` 0.6, `outside` 0.15 | blast exposure of a garrisoned soldier (§8) |

Map data is unchanged: `height_m` (already in every building) now feeds floors; `kind` stays presentation
only. Squad garrison state per squad: `None`, `Approaching` (order accepted, nobody inside yet),
`Entering` (some inside, some outside), `Garrisoned` (every living member inside), `Exiting`.

## 3. Buildings on the map
Computed once at map load, in integer maths; never changes in M1 (buildings are indestructible).

**Map 01** (from an independent Python rasteriser of these rules; `T-BLD-1`):

| b | id | height | cells | floors | capacity | facade cells | slots | door cells |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 0 | farmhouse | 8 | 70 | 2 | 14 | 30 | 60 | 34 |
| 1 | farm_barn | 9 | 150 | 2 | 24 | 46 | 92 | 50 |
| 2 | farm_shed | 4 | 48 | 1 | 4 | 24 | 24 | 28 |
| 3 | village_house_1 | 7 | 66 | 2 | 13 | 30 | 60 | 34 |
| 4 | village_house_2 | 7 | 63 | 2 | 12 | 28 | 56 | 32 |
| 5 | village_church | 12 | 128 | 3 | 24 | 44 | 132 | 48 |
| 6 | village_house_3 | 7 | 70 | 2 | 14 | 30 | 60 | 34 |
| 7 | village_house_4 | 7 | 70 | 2 | 14 | 30 | 60 | 34 |
| 8 | village_shop | 8 | 84 | 2 | 16 | 34 | 68 | 38 |
| 9 | village_house_5 | 7 | 75 | 2 | 15 | 28 | 56 | 32 |
| 10 | village_workshop | 6 | 135 | 1 | 13 | 44 | 44 | 48 |

Total building cells 959, as `maps.md` T-MAP-6. A village house holds one 9-man rifle squad plus a 3-man
gun team; the church and the barn two and a half squads; the shed one small team. A building with
capacity 0 (a footprint under 10 m² per floor) cannot be garrisoned.

## 4. The order: `Garrison`
- **Command:** `CommandType::Garrison = 9` (append only). Uses the existing `target` (a point on the
  building) and `pace` (as `Move`, `orders.md` §3; default normal). The building is the one whose cell
  contains `target`.
- **Refused at the command step** (`OrderDropped` (squad, Garrison)), checked in this order:
  1. `target`'s cell is not a cell of any building (or the World has no grid);
  2. the building's capacity is 0, or it has no door cell;
  3. some living member's class has `uses_cover: false` (vehicles; mixed squads do not exist);
  4. the squad is broken (the broken filter of `orders.md` §6.2 runs first; Garrison is not a run);
  5. the squad already has a member inside that building, or is `Approaching` it.
  Room and enemy occupants are **not** checked here (the player may not know; you find out at the door,
  §5.2).
- **Accepted, nobody inside any building** (state `None` or `Approaching` another building): door D = the
  door cell of b nearest the centroid's cell (squared cell distance; ties: lower y, then lower x). The
  squad's cover cells are cleared (`formations.md` §11.5) and it gets a normal move to the centre of D
  with the command's pace, through the pathfinder (`formations.md` §10). State `Approaching`, building b.
- **Accepted while some member is inside a building:** the squad exits first (§10) and the Garrison is
  its stored order.

## 5. Getting in
### 5.1 The door step (each tick, after movement; §11)
For each squad in squad index order with state `Approaching` or `Entering` (building b, door D), for each
living member m **not inside**, in member order:
- if `distance(m, centre(D)) ≤ door_radius_m` and `tick ≥ squad.nextDoorTick`:
  - if the state is `Approaching`, first run the **first-entry check** (§5.2); if it fails, stop here;
  - m **enters**: it takes a slot (§6.2) and is placed at the slot cell's centre; its cover cell is cleared;
    `squad.nextDoorTick = tick + round(door_interval_s × 20)` (10).
- After the loop: if every living member is inside, state `Garrisoned` and emit `GarrisonEntered`
  (squad, b).

So at most one man enters per squad per tick, one every 10 ticks. Two squads at two doors of the same
building enter in parallel.

### 5.2 First-entry check (when the first man reaches the door)
Refuse (`OrderDropped` (squad, Garrison), state `None`, the squad **halts**: it takes cover by
`formations.md` §11.2 rule 2, as a `Stop`) if:
1. any occupant of b is owned by another player (one side per building; there is no assault inside in M1:
   drive them out with fire, §9); or
2. `occupants(b) + outside(b) + n > capacity(b)`, where n = the squad's living members and outside(b) =
   the living members **not inside** of the *other* squads that are `Entering` b. (They have claimed
   room; `Approaching` squads have not.)

Otherwise: state `Entering`; `squad.garrisonStartTick = tick`; **Q** is set by `formations.md` §11.3
rules 1–4, computed now from the living members' positions before m is placed (rule 3 guesses toward
the nearest enemy start zone; with no zones, rule 4 uses the squad's heading: the way it came, pointing
into the building and beyond; the tests below have no zones, so they use rule 4, #219); the squad's move ends (`moving` = false, **not a halt** for `formations.md` §11.2: nobody
takes cover); every living member still outside gets the centre of D as its goal and walks there as a
cover seeker walks (`formations.md` §11.4: `soldierSpeed` × its suppression `speed_mult`).

**Stragglers that cannot see the door (#257).** A straight walk to D can run into a building (in the
village run of #226, a man behind the church walked into its wall forever, so the squad never left
`Entering`). So the squad **keeps its approach path** (the waypoints it walked to D) until it is
`Garrisoned`; it is not walked any more (`moving` stays false, so `squadPath()` is empty and the HUD draws
no path line). Each tick, a straggler whose straight walk to D is not clear (`walkClear`, `formations.md`
§10.1 rule 6) gets as its goal the **latest** waypoint of that path it *can* walk straight to (the #143
breadcrumb rule, `followerGoal`, with D in place of the slot goal); none → D stays, and the blocked-step
rule (`formations.md` §10.1 rule 7) keeps him out of the wall. The path is dropped when the state leaves `Entering`
(`Garrisoned`, an exit, a refusal).

**Realism vs fun:** stacking at the door is real and is the risk; the 0.5 s interval keeps a 9-man
squad's entry to 4 s once the first man is at the door.

## 6. Inside
### 6.1 Where a garrisoned soldier is
Its position is the centre of its slot cell (2D; the floor only matters for being elevated and for
drawing). It does not move (the movement step skips soldiers inside). Two men may share a cell on
different floors. Everything that uses a soldier's position or cell (range, LOS, spotting, blast distance,
capture points (`scenarios.md` §3: a garrison holds a point whose circle covers its slots), centroid)
uses this one.

### 6.2 Slot order and taking a slot
The **slot order** of squad s in b: every slot of b sorted by
1. squared cell distance from the slot's cell to Qc, ascending;
2. floor, **descending** (upper floors first: they see further);
3. cell y, then x, ascending.

A slot is **free for s** when no living soldier of another squad holds it. An entering man takes the
first slot in the order that **no living soldier** holds. Validator (§18 item 3) guarantees slots ≥ capacity,
so there is always one.

### 6.3 Re-picking windows (reslot)
For each squad in `Entering` or `Garrisoned`, in squad index order, on ticks where
`tick > garrisonStartTick` and `(tick − garrisonStartTick) % round(reslot_s × 20) == 0`, and also at once
when a `Face` is accepted (§6.4):
1. Update Q by `formations.md` §11.3 rules 1 and 2 (who is shooting at us; nearest spotted enemy). If
   neither applies, keep Q (a guess is never re-made). For `Face`, Q = the Face point instead.
2. k = living members inside. T = the first k slots of the slot order that are free for s.
3. Members inside whose slot is in T keep it. The others, in member order, take the slots of T not yet
   taken, in slot order.
4. Every member whose slot changed is placed at its new slot cell's centre and gets
   `cooldown = max(cooldown, round(reslot_hold_s × 20))` (40 ticks): moving between rooms, not firing.

With an unchanged Q, nobody moves (step 3). After a death, the survivors keep their windows unless a
better one freed up.

### 6.4 Orders while some member is inside (state `Entering`, `Garrisoned` or `Exiting`)
| Order | Effect |
| --- | --- |
| `Move`, `FallBack`, `Garrison` (another building) | exit (§10) with it as the stored order |
| `Garrison` (the same building) | `Entering`/`Garrisoned`: refused (§4 rule 5); `Exiting`: refused too (M1: no turning back at the door) |
| `Stop` | `Entering`/`Garrisoned`: no effect, no event (a garrison is already "in cover"). `Exiting`: the stored order becomes Stop (§10.3) |
| `SetFireMode`, `Engage` | as built (`orders.md` §4); inside men pick targets from their windows |
| `Face` | `Entering`/`Garrisoned`: Q = the point, reslot now (§6.3): the player turns the garrison toward a threat. `Exiting`: refused |
| `FireMission`, `Smoke` | refused (`OrderDropped`): no mortars under a roof, no grenades from windows in M1 |

## 7. Fighting from inside
### 7.1 Arcs come from the walls (no new rule)
The LOS walk (`combat.md` §1.1) never counts its end cells, and every other building cell has opacity 1
with no peek. A man on the north facade therefore sees north and is hidden from the south by his own
house; a corner cell sees two sides; a shot along the wall that clips a building cell is blocked. The
enemy's line to him is the same ray (LOS is symmetric), so he can only be shot from the sides he can
shoot at.

### 7.2 Elevated soldiers see over hedges (changes `combat.md` §1.2)
`los(A, B)` gains one input: **elevated**, true when the soldier at A or the soldier at B is elevated
(§1). When elevated, **hedge and hulk** cells, and map props of every type (`props.md` §2.1, #248), add
no opacity anywhere on the ray (they are low; walls already add none). Forest, buildings, smoke and everything else count as now. Ground-to-ground LOS is
unchanged. Elevated is a property of the pair, so LOS stays symmetric: the man upstairs who sees over the
hedge can be seen over it.

Spotting (`combat.md` §2.1) by an elevated observer O: `R` is multiplied by `elevated_spot_mult` (1.2).
Fire missions' "observed" (`indirect-fire.md` §1) uses the same: an elevated observer counts out to
`spot_range_m × 1.2` with elevated LOS. The church is the village's observation post.

### 7.3 Cover and concealment (changes `combat.md` §3.1)
- **Cover row** of a garrisoned soldier against any shooter or threat: `garrison.cover`, not the cover
  class of §3.1. It replaces `cover(T vs S)` in the hit roll and block roll (`combat.md` §3.3), the
  fired-at and near-miss suppression multipliers (§4.1 rules 1–2), and recovery (§4.2).
  `block_pen` 2: a stopped round is `CoverHit` as built (the presentation puts the impact on the wall).
- **Concealment** is computed as built (§3.1): his cell is a building cell, so it is at least the
  building's 0.5. A garrison that holds fire is hard to find; one that fires is seen (posture firing 2.0).
- Garrisoned soldiers are never cover seekers (`formations.md` §11 does nothing for them; they have no
  cover cell).

### 7.4 Pinned and suppressed inside
Suppression states apply as built (`combat.md` §4.3): a pinned man stays at his window and fires at 0.3
accuracy and half rate; posture pinned for spotting. `speed_mult` does nothing inside (no movement).

## 8. HE against a garrison (changes `indirect-fire.md` §5.2–5.3)
For a garrisoned soldier, a blast at I with `d < outer_m`:
```
p = f(d) × he_exposure.inside    if cell(I) is a cell of HIS building    (through the roof or a window)
p = f(d) × he_exposure.outside   otherwise (including a burst in another building)
```
No posture factor (no lying flat away from it in a small room) and no directional cover class. One draw
per soldier, as built. Suppression points: `weapon.suppression × (1 − d / supp_radius_m) × m`, with
`m = 1` for a burst inside his building and `m = garrison.cover.supp_mult` (0.4) otherwise. `lastThreat`
as built (I for indirect rounds, the shooter for direct HE).

- **Direct HE** (`indirect-fire.md` §4, tank guns firing HE at soft targets) aims at the man's slot-cell
  centre; its scatter along the line of fire lands some rounds in the building (inside) and some short of
  the wall (outside). Tanks are good at emptying houses, as in reality.
- **Buildings are indestructible in M1**: no damage state, no collapse, no rubble, no holes. The rule above
  is the whole effect of HE on a garrison. (Building damage is §17.)
- **Vehicles** cannot enter buildings (building cells stay impassable to every mobility class).

**Realism vs fun:** a mortar round on a roof bursts in the top floor; outside, walls stop nearly all
fragments. 0.6 inside is lower than "standing in the open" because walls and floors split the room.

## 9. Breaking inside
A squad that breaks (`combat.md` §4.4) while any member is inside exits (§10) with the fall-back as its
stored order: the fall-back point is computed as built at the break, from the centroid of all living
members (inside men at their slots) and the threat. Broken men do not fire (built), inside or out. This
is how a garrison falls: suppress it (HMG, HE) until it breaks, then it runs out into the open.

**No `lastThreat`, no run (#257; intended, not a gap).** If the member with the highest value has no
`lastThreat` (`combat.md` §4.4: casualty points set none), the break has no fall-back, so there is no exit:
the squad stays in its state, does not fire, and rallies inside (garrison `recovery_mult` 2.5). An
`Entering` squad keeps entering (its stragglers keep walking to D: the door step does not look at broken).
Why: it is the same rule as in the open (broken with no threat → no run, it goes to ground where it is),
and a building is the best ground to go to; running out in a guessed direction would be the opposite of
what shaken men do when they cannot tell where the fire comes from. It is rare: casualty points are 10
per death within 15 m, so the squad must lose about eight men without one round passing near a survivor.
Fun: the garrison is still out of the fight (no fire, and broken men do not hold capture points,
`scenarios.md` §3.1); fire that lands after the break does not start a run (built: a squad breaks once);
the player can still order it out (`orders.md` §6.2 rule B accepts any `Move` when `hasRunFrom` is false;
it becomes the exit's stored order). *For #121 (rule B, not built yet):* a `Move` that the broken filter
turns into a run is stored **as a run** (pace fast, `fallingBack` true when it starts, §10.2), not as the
plain Move the player sent.

**Rallying during the exit.** A squad that rallies while `Exiting` with the fall-back stored finishes the
exit, but the stored order becomes `Stop` (the run ends at the rally, as built): once the last man is out it
halts by the door and takes cover. If the leader is already out and running, it halts as a rally does.

## 10. Getting out
### 10.1 Starting the exit
When an exit starts (an order of §6.4, or breaking), state `Exiting` and:
- **stored order** = the order (Move with its pace and target, FallBack, the fall-back of §9, Garrison
  to another building, or Stop);
- **exit door** X = the door cell of the squad's building nearest the order's point (squared cell
  distance; ties: lower y, then lower x). The point is the Move target, the fall-back point, or the
  Garrison target; for Stop, the current X is kept. A new order while `Exiting` replaces the stored order
  and re-picks X;
- members outside (an `Entering` squad's stragglers) stop walking to the old door and hold.

### 10.2 The door step for exits (each tick, after movement, before entries; §11)
For each `Exiting` squad in squad index order, if `tick ≥ nextDoorTick` and a living member is inside:
the next man out is the **leader** if he is inside, else the lowest member index inside. He gives up his
slot, is placed at the centre of X, and `nextDoorTick = tick + 10`. He walks from the next tick.

**The stored order starts** on the first tick the leader is outside (at once if he already was): it is
given to the squad as if just commanded (the broken filter does not run again). Men still inside are
skipped by movement and formation until they are out; each then follows as a normal formation member.

**A stored `Garrison` is the exception (#257):** a squad has one garrison state, so the approach to the
other building begins (§4, from the squad's centroid then) only on the tick the **last** man is out, after
`GarrisonExited`. Until then the men already out hold at X.

When no living member is inside: state `None`, emit `GarrisonExited` (squad, b). If the stored order was
Stop, the squad halts now (take cover, `formations.md` §11.2 rule 2); if it was Garrison, its approach
starts now.

**One man per door interval, in or out:** `nextDoorTick` is shared, so an exit ordered less than 10 ticks
after the last entry waits for it (tests that say "out at tick t" order the exit at least 10 ticks after
the last man went in).

### 10.3 Under fire
Men still inside keep the garrison cover and keep firing from their windows (unless broken); men already
out are ordinary soldiers in the open. A 9-man squad takes 4 s to empty a house: leaving under an MG is
costly, which is the point.

## 11. Order of a tick (adds to `combat.md` §5, `orders.md` §7, `indirect-fire.md` §8)
1. Commands: broken filter, then validity, including `Garrison` (§4) and §6.4's table.
2. Spotting (elevated LOS and range, §7.2). 3. Cooldowns.
4. Targets (elevated LOS). 5. Shots (garrison cover, §7.3), impacts (§8), launches.
6. Apply. 7. Decay (garrison `recovery_mult`), states, broken/rallied; **a squad that breaks with men
   inside starts its exit** (§9).
8. Movement (soldiers inside skipped), then:
   a. **exits** (§10.2), squads in index order;
   b. **entries** (§5.1), squads in index order;
   c. **reslots** due this tick (§6.3), squads in index order.

## 12. New state, events, read API
- **Static (per map, not hashed as state; part of the loaded map):** per cell its building index or none;
  per building `floors`, `capacity`, facade cells, door cells (sorted y, then x).
- **Per soldier:** `slotBuilding` (index or none), `slotCell`, `slotFloor`.
- **Per squad:** `garrisonState`, `garrisonBuilding`, `door` (D or X), `nextDoorTick`,
  `garrisonStartTick`, stored order (type, target, pace). Q reuses `coverThreat`.
- All of it in `World::stateHash()`. The `garrison` block joins `DataTables::contentHash()` once the sim
  reads it.
- **Events** (output only, never read by the sim, not hashed): `GarrisonEntered` (squad, building),
  `GarrisonExited` (squad, building); refusals reuse `OrderDropped` (squad, Garrison).
- **No new RNG draw.** Entry, slots, reslot and exit are deterministic.
- **Read API for Unreal** (const, pure reads): `buildingCount()`; `buildingAt(cell)` (optional index);
  `buildingFloors(b)`, `buildingCapacity(b)`, `buildingOccupants(b)` (count of living soldiers inside),
  `buildingOwner(b)` (player of the occupants, or none); `soldierSlot(i)` (optional {building, cell,
  floor}); `squadGarrison(s)` ({state, building, door}). Existing: `squadCoverThreat(s)` returns Q.

## 13. What the player sees (adds to `hud.md`; Unreal grey box)
- **Order:** right click on a building with infantry selected = `Garrison` (normal pace); double right
  click = fast, Ctrl + right click = careful, as moves (`orders.md` §2). Right click on an enemy soldier
  inside a building is still Engage (soldiers are picked before the building). No new key: leaving is any
  move order.
- **Cursor** over a building while infantry is selected: an "enter" cursor and `14 room` (capacity minus
  own occupants; enemy occupants are not shown: fog of war). Red with `FULL` when the selected squads'
  living men exceed the free room as far as the player knows (a hint only; the sim decides at the door).
- **Garrisoned soldiers** are drawn at their slot: the slot cell centre moved 0.8 m toward its first
  outside 4-neighbour in the order E, N, W, S (onto the wall face), at height `floor × 3.5 + 0.5` m,
  crouched behind the window. Muzzle flashes come from there (shots use the soldier's position).
  Fog of war as built: enemy garrisoned soldiers show only while spotted.
- **Building badge** (own garrisons only): a roof marker in the owner's faction colour and `9/14`
  (occupants / capacity). An enemy building shows nothing until one of its occupants is spotted; then the
  roof marker in the enemy colour, without the count.
- **Order label** (`hud.md` §5.3), new rule after rule 2 (falling back): `Approaching` and `Entering`
  → `Entering 3/9` (inside / living; small card `Enter`); `Garrisoned` → `Garrisoned` (small card `Garr.`,
  big card line 3 appends the building's kind, e.g. `· house`); `Exiting` → `Exiting 5 inside` (small card
  `Exit`). Broken stays rule 1.
- **Cover pip** (`formations.md` §11.7): a garrisoned squad always shows the filled shield; the close-band
  dots are not drawn for men inside.
- **Toasts** (`hud.md` §9.2): `Rifle Squad 2 entered the church` on own `GarrisonEntered` (white);
  `Rifle Squad 2 left the church` on `GarrisonExited` when it was broken (yellow); a refused Garrison
  flashes the card as every `OrderDropped`.
- Entering and leaving need no animation in the grey box: a man disappears at the door and appears at his
  window (and the reverse).

## 14. Worked examples
### 14.1 A rifle squad takes village_house_1 (b 3, capacity 13)
9 men approach from the south at normal pace; D = the door cell south of the house nearest their
centroid. The leader is within 2 m of D's centre first: no EDP soldier inside, `0 + 0 + 9 ≤ 13`: `Entering`.
Q: no suppression, no spotted enemy, so the guess toward EDP's start zone (north; with no zones, straight
ahead, also north). The leader takes the north
facade slot nearest Qc, upper floor. The other 8 converge on D and go in at 10-tick intervals: the last man
is in **4 s** after the leader (if he is close enough by then), and `GarrisonEntered` fires. The 9 hold
the first 9 slots: about 5 cells (10 m) of the north wall, upper and ground floor. A 3-man MG team then
fits (`9 + 3 = 12 ≤ 13`); a second rifle squad does not (`9 + 9 = 18`): `OrderDropped` at the door, it takes
cover beside the house.

### 14.2 What the house buys (GPMG at 300 m, base hit 0.19; HMG base 0.188)
| | open | behind a wall | garrisoned |
| --- | --- | --- | --- |
| GPMG: chance to hurt per shot | 0.19 | 0.19 × 0.6 × 0.5 = 0.057 | 0.19 × 0.4 × 0.4 = **0.030** |
| GPMG: shots to pin (6 points × supp_mult) | 10 | 20 | 25 (2.4 a shot: 60 at the 25th) |
| HMG: chance to hurt per shot (pen 3 goes through) | 0.188 | 0.113 | **0.075** |

Recovery inside: 4 × 2.5 = 10 points/s after 2 s quiet, 20 after 8 s.

### 14.3 A mortar on the house (`mortar_81`: inner 3, outer 18, suppression 20, supp radius 35)
A man at a window; a round bursts **in the house** 4 m from him: `p = (18 − 4)/15 × 0.6 = 0.56`, and 20 ×
(1 − 4/35) = **17.7** suppression points. A round bursting **outside** 6 m from him: `p = 0.8 × 0.15 =
0.12`, points 20 × (1 − 6/35) × 0.4 = **6.63**. (Halted in the open at 6 m: 0.48 and 16.6.) A ten-round
mission on a house pins and thins the garrison; the walls still save most of it.

### 14.4 Breaking out
The garrison's mean suppression reaches 80 under HMG and mortar fire from the north: it breaks. The
fall-back point is 50 m south of its centroid; X = the south door nearest it. The leader is out at once,
the squad's fall-back move starts, and the others follow one every 0.5 s, running at the fall-back pace.
The last man of 9 leaves 4 s after the first; until then he is inside, safe-ish, and not firing (broken).

## 15. Tests the sim must pass (T-BLD)
Unless stated: 128 × 128 grid (256 m), open terrain; building **B0** = polygon
`[[100,100],[120,100],[120,112],[100,112]]`, height 7 → cells x = 50..59, y = 50..55 (60 cells), floors 2,
capacity `60 × 4 × 2 / 40 = 12`, 28 facade cells, 56 slots, 32 door cells; generic infantry soldiers;
squads of player 0; combat rules as shipped. Ticks allow ± 2 (a path request and float accumulation);
rates use 20,000 trials. Where a test needs an impact at an exact point it uses the T-HE test hook
(`indirect-fire.md` §10).

- **T-BLD-1 (buildings from the map):** map 01 gives the §3 table exactly (index, cells, floors,
  capacity, facade cells, slots, door cells). B0 gives the numbers above. A building
  `[[10,10],[14,10],[14,14],[10,14]]` height 3 has 4 cells, 1 floor, capacity `4 × 4 / 40 = 0`.
  `buildingAt` is none off buildings and b on every cell of b.
- **T-BLD-2 (entering):** a one-man squad spawned at (111, 79) is given `Garrison` at (110, 106) on tick 0.
  D = (55, 49) (centroid cell (55, 39); squared distance 100, nothing nearer). He walks north at 0.08 m a
  tick and is within 2 m of (111, 99) after 225 moves: he enters on **tick 224**, at slot (55, 55) floor 1
  (Q guessed: (111, 97) + (0, 1) × 100 → Qc (55, 98); nearest facade cell (55, 55), upper floor first), at
  position (111, 111); `GarrisonEntered` (0, 0) the same tick; state `Garrisoned`; `buildingOccupants(0)`
  = 1; `buildingOwner(0)` = player 0. A 4-man squad from the same place: entries at least 10 ticks
  apart, the leader first; the four slots held are the first four of the slot order for the Q set at the
  first entry (two adjacent north-facade cells on row y = 55, upper floor before ground floor in each;
  which two depends on the formation's centroid, so the test computes them from the stored
  `squadCoverThreat`); `GarrisonEntered` after the 4th; no member gets a cover cell.
- **T-BLD-3 (arcs):** on B0's grid, opacity from facade cell (55, 55): to (55, 75) clear (0); to (55, 40)
  blocked (cells (55, 54..50) are B0); to (75, 55) blocked. From the corner (59, 55): to (75, 55) clear and
  to (59, 75) clear. Symmetric both ways.
- **T-BLD-4 (elevated):** add hedge cells (x, 60) for x = 40..70. `los((55,55), (55,70))` is blocked
  ground-to-ground (hedge 5 cells from A, 10 from B) and clear (0) when elevated. After T-BLD-2, an enemy
  soldier spawned at (111, 141) (cell (55, 70)), stationary in the open: the garrisoned man spots it at
  the first spotting tick (R = 400 × 1.2 × 0.6 = 288 m ≥ 30 m), and the enemy spots him (R = 400 × 0.6 ×
  (1 − 0.5) = 120 m ≥ 30 m). With B0's height set to 3.5 m (1 floor, capacity 6, he is on floor 0) neither
  ever spots the other.
- **T-BLD-5 (cover):** after T-BLD-2 (target 1,000 hp, unarmed), a `rifle_556` shooter (enemy) at
  (111, 115), 4 m north: (`Hit` + `CoverHit`) / shots = 0.3473 × 0.4 = **0.139** ± 0.01;
  `CoverHit` / (`Hit` + `CoverHit`) = 0.6 ± 0.02; no `CoverHit` does damage. With `hmg_127`: no `CoverHit`;
  `Hit` / shots = 0.2196 × 0.4 = **0.0878** ± 0.01. Each rifle shot gives the target 1 × 0.4 = 0.4 points.
- **T-BLD-6 (HE):** the man of T-BLD-2. A `mortar_81` impact at (111, 107) (cell (55, 53), in B0, d = 4):
  p = **0.56**, points **17.7143**; at (111, 117) (cell (55, 58), outside, d = 6): p = **0.12**, points
  **6.6286**; each within 1e-4. With the man pinned: the same p. 20,000 impacts at (111, 107):
  `Hit` / impacts = 0.56 ± 0.01. A second building B1 `[[100,120],[120,120],[120,130],[100,130]]` and an
  impact in B1's cell (55, 61) at (111, 123), d = 12: p = (18 − 12)/15 × 0.15 = 0.06 (outside: not his
  building).
- **T-BLD-7 (room and refusals):** B0, capacity 12. Squad A (9 men) garrisons. Then: squad B (4 men,
  player 0) `Garrison` → accepted, `OrderDropped` (B, Garrison) when its first man reaches the door
  (`9 + 4 > 12`), B halts and takes cover outside; squad C (3 men, player 0) → enters (12); an enemy squad
  D (1 man) → dropped at the door (enemy inside). Refused at once: a target outside any building; the
  4-cell building of T-BLD-1 (capacity 0); an `adc_mbt` squad; a broken squad; A again (already inside).
  Two friendly squads of 7 and 6 whose first men reach two doors of an empty B0 on the same tick: the
  lower squad index enters; the other is dropped (`7 + 6 > 12`).
- **T-BLD-8 (exiting):** after T-BLD-2, `Move` to (111, 141) on tick t: X = (55, 56) (target cell
  (55, 70), squared distance 196); the man is placed at (111, 113) on tick t, `GarrisonExited` on tick t,
  state `None`; from tick t + 1 he walks north. With the 4-man squad: men out at ticks t, t + 10, t + 20,
  t + 30, the leader first; the leader starts the move at tick t + 1 while the others are still inside;
  `GarrisonExited` at t + 30. `Stop` to a garrisoned squad: nothing changes, no event.
- **T-BLD-9 (breaking inside):** the 4-man squad of T-BLD-2 garrisoned; set every value to 85,
  `lastThreat` (111, 211). It breaks that tick. Its men are on row y = 55, so the centroid is (cx, 111)
  with 108 ≤ cx ≤ 115, the fall-back point F is 50 m from it directly away from the threat (within 2 m
  of (cx, 61), cell row 30; the test computes F by `combat.md` §4.4 and checks X against it), and X = (fx, 49) with fx = F's cell x (the door straight above F's cell,
  squared distance 361; fx is in 50..59). Men are placed at X's centre at 10-tick intervals,
  leader first; no `Shot` from any member while broken; it runs
  south. A garrisoned squad that is pinned but not broken stays inside.
- **T-BLD-10 (reslot and Face):** the man of T-BLD-2 armed with `rifle_556`. At tick g + 1 (g = his entry
  tick) spawn an unarmed friendly spotter at (91, 61) and an unarmed enemy at (111, 61), both stationary
  (20 m apart: spotted at the next spotting tick). At g + 100: Q = (111, 61), Qc (55, 30); his slot becomes
  (55, 50) floor 1, position (111, 101); his first `Shot` at the enemy is no earlier than g + 140. At
  g + 200 nothing changes (same Q). `Face` (111, 211) at tick g + 250: back to (55, 55) floor 1 the same tick.
- **T-BLD-11 (orders inside):** a garrisoned mortar section: `FireMission` → `OrderDropped`; `Smoke` →
  `OrderDropped`; `SetFireMode` HoldFire → no `Shot` from the garrison; `Garrison` to B0 again → dropped.
  A World with no grid: every `Garrison` → `OrderDropped`.
- **T-BLD-12 (determinism):** a scenario where one side garrisons B0 and the other attacks with a rifle
  squad, an HMG and a mortar section: two runs give the same hash; `fromReplay` matches; Linux = Windows
  (the existing CI compare).

## 16. Edge cases
| Case | Rule |
| --- | --- |
| Path to D fails (`MoveFailed`) | state `None`; the squad halts as built (takes cover) |
| Every member dies outside while `Approaching` | squad dead; nothing else |
| Members die so that every living one is inside | `Garrisoned` + `GarrisonEntered` at the next door step |
| Every man inside dies while `Exiting` | `None` + `GarrisonExited` at the next door step |
| Squad breaks while `Approaching` (nobody inside) | garrison cleared, the built fall-back runs |
| Leader dies inside | built succession; the new leader leads the exit |
| Straggler with a building between him and D | heads for the latest approach waypoint he can walk straight to (§5.2, #257); the squad reaches `Garrisoned` |
| Breaks inside, highest member has no `lastThreat` | no exit; stays inside, holds no point, rallies there (§9, #257) |
| `Garrison` (another building) while `Exiting` | stored; the approach starts when the last man is out (§10.2, #257) |
| Rallies while `Exiting` with the fall-back stored | stored order becomes Stop: out, then halt and take cover by the door (§9) |
| A door cell becomes occupied by soldiers | nothing: soldiers do not block cells |
| Smoke on the building | as built: smoke adds opacity on the ray (`combat.md` §6.6), elevated or not |
| Two buildings 1 cell apart | each has its own doors; a cell can be a door of both |
| Capture point circle over a building | garrisoned men count by their slot positions (§6.1) |
| A garrison with nobody to shoot at | holds, reslots every 5 s only if Q changed |
| Reference runs | no reference run sends `Garrison`: behaviour unchanged; the new state changes every reference hash once (S2) and the `garrison` block the data hash (S1) |

## 17. Not in M1 (later issues)
Building damage, collapse and rubble; holes blown by HE or breaching charges; door data in maps; clearing
a building room by room (assault, grenades, flamethrowers); enemy squads inside the same building;
spawning a scenario force inside a building (a `garrison` field on `forces`, design follow-up); the
opponent AI using buildings (`opponent-ai.md` follow-up); vehicles parking inside or behind buildings
for cover (hull-down); wooden vs masonry buildings (`kind` stays presentation); stairs, floors as
separate rooms, roof positions; height LOS from building heights for soldiers outside.

## 18. Build order and validator checks
**Validator (role:lead, before S1 reads the maps):**
1. Map: no cell is in two buildings (rule P); the loader also fails on it.
2. Map: every building has at least one door cell (§1).
3. Map: every building has `facade cells × floors ≥ capacity` (slots for every man).
4. `combat_rules.json` → `garrison`: `door_radius_m ≥ 1.0` (a man can always reach within it of a cell
   centre he walks to); `reslot_hold_s < reslot_s`.

Sim (role:sim):
1. **S1 buildings in World:** per-cell building index, floors, capacity, facade and door cells; load
   `garrison`; read API of §12 for buildings; loader error on overlapping buildings. T-BLD-1. No behaviour
   change; the data hash changes once.
2. **S2 garrison lifecycle:** `Garrison` command, approach, door step, first-entry check, slots, reslot,
   `Face`, orders while inside (§6.4), exit, breaking inside, state, events, read API. T-BLD-2, 7–12.
3. **S3 fighting from inside:** elevated LOS and spotting (§7.2), garrison cover row (§7.3), HE exposures
   (§8; needs `indirect-fire.md` S1). T-BLD-3–6.

Unreal (role:unreal, after S2): §13 (right-click order, cursor, men at windows, badge, labels, toasts).
