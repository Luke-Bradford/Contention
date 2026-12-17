# Engineers: breaching walls, hedges and buildings (v1: #326; sim built #448, AI built #449; Unreal #450 not built)

*Each faction's engineer squad carries breaching charges. A `Breach` order sends the squad to a wall, hedge
or building; one man places a charge; the squad pulls back; the charge goes off. On a wall or a hedge it
blows a gap 3 cells (6 m) wide that wheeled vehicles can drive through and that nobody can see or take
cover behind any more. On a building it damages the house (`buildings.md` §19) and hurts the men inside.
Background, sources and why each number: `docs/research/35-engineer-breaching.md`. Numbers:
`data/combat_rules.json` → `breach` and `ai.levels.*.breach_max_m` (§2; added by data issue #447 after
validator #446, §18). **Status:** the order, the charge, the blast and the gap are in the sim (#448, PR #481);
the opponent AI breaches held houses (#449, PR #483); the player's order key, card, charge prop and gap
cut-out (§13) wait for Unreal #450. Where the sim PRs decided something this page left open, it is marked
**as built**.*

Design aim: **engineers open the way.** The map's walls and hedges decide where vehicles can go (wheels
cross neither, `maps.md` §4) and where infantry can hide. The engineer is the one unit that can change
that: a new crossing for the APCs on the y 300 hedge line, a hole in the wall the enemy MG is lined up
behind, a charge against the house the enemy has garrisoned. **Fun first:** a charge is placed by one man
in 15 s and goes off 15 s later: long enough to be a decision and a risk (the squad stands at the wall
under fire), short enough to use in a fight. **Realism:** the gap is the width of a vehicle lane (one
gap, not a missing wall); three charges per squad (engineers carry few, Normandy taught that explosives
run out long before hedges do, research §2); the men stand back and the blast hurts whoever is close,
friend or foe.

## 1. Terms
| Term | Meaning |
| --- | --- |
| tick | 1/20 s; "N s" in data means `round(N × 20)` ticks |
| engineer squad | a squad spawned with a unit type whose `weapons` list (`units.csv`) contains `breach.weapon` (`breach_charge`). Today: every faction's `*_engineers` row. Generic squads are never engineer squads |
| charges(s) | breaching charges squad s has left: `breach.charges` (3) at spawn for an engineer squad, 0 for every other squad |
| breachable cell | a cell whose feature is `wall` or `hedge`; or a cell of a building b with `state(b) < 4` (`buildings.md` §19). Props (fence, pile, …), hulks and ruin cells are not breachable. Designed (#610, `destruction.md` §5, not built): damaged wall and hedge cells (holed, rubble, thinned, gapped) stay breachable and are gap cells too |
| free cell | a cell in the grid, passable on foot, with no feature and not a building cell (the door-cell test of `buildings.md` §1 without the adjacency) |
| aim cell A | the cell the charge is placed against (§3) |
| placing cell P | a free 4-neighbour of A where the placer stands (§3) |
| stand point S | where the squad goes after the charge is placed (§3) |
| placer | the one member who places the charge (§5) |
| gap cells | the wall and hedge cells a charge removes (§7) |
| breach state | per squad: `None`, `Approaching` (order accepted, nobody at P yet), `Placing` (someone is at P or walking to it) |
| pinned | the soldier's suppression state is pinned (`combat.md` §4.3) |
| centre(c) | the centre of cell c: `(2x + 1, 2y + 1)` |

## 2. Data
### 2.1 `combat_rules.json` → `breach`
| Key | Value | Meaning |
| --- | --- | --- |
| `weapon` | `"breach_charge"` | the `weapons.csv` row that marks an engineer squad and whose `damage`, `suppression` and `he_pen` the blast uses (today 10, 10, 15) |
| `charges` | 3 | charges an engineer squad starts with |
| `reach_m` | 2.5 | the placer works when he is this close to centre(P) |
| `place_s` | 15.0 | placing time: 300 ticks of work |
| `fuse_s` | 15.0 | from placed to the blast: 300 ticks |
| `give_up_s` | 45.0 | a `Placing` squad that has not placed this long after `Placing` began drops the order (§5) |
| `standoff_m` | 20.0 | the stand point is this far back from the charge (§3) |
| `gap_half_cells` | 1 | gap cells are the wall and hedge cells within this Chebyshev distance of A: 3 cells (6 m) across a straight line (§7) |
| `inner_m` | 2.0 | blast falloff, as `indirect-fire.md` §5.1 |
| `outer_m` | 8.0 | … |
| `supp_radius_m` | 25.0 | blast suppression radius, as `indirect-fire.md` §5.3 |
| `vehicle_hit_m` | 1.0 | as `indirect-fire.md` §5.4 (a vehicle parked against the charge) |
| `building_points` | 30 | damage points a charge on a building adds to D(b) (`buildings.md` §19.3) |

`he.not_yet` lost `breach_charge` in the **sim** PR (#448; it is `[]` now), not the data PR:
`DataTables::contentHash()` hashes `he.not_yet`, so that edit moved every `--data` hash and went with the
code that gives the charge its rules. The block is in `DataTables::contentHash()` since the sim reads it
(§12). **As built:** the loader treats the block as optional (as `optics`): tables without it load, hash and
behave as before #448, and no squad has charges.

### 2.2 `combat_rules.json` → `ai.levels.<level>`
| Key | `normal` | Meaning |
| --- | --- | --- |
| `breach_max_m` | 150.0 | the AI sends a `Breach` against a held building only if the target soldier is this close to the engineer squad's centroid (§11). **0 turns AI breaching off** |

### 2.3 Presentation data (in the data since #447)
`vfx.json` → `blasts.breach_charge` and `audio.json` → `blasts.breach_charge`: a blast between `agl_40` and
`mortar_81` in size.

| File | Values |
| --- | --- |
| `vfx.json` (`combat-vfx.md` §5) | flash 2.5 m; column 6 m for 2.5 s; ring 8 m; decal 2 m for 300 s; shake 0.2 within 150 m for 0.5 s |
| `audio.json` (`combat-audio.md` §7.1) | set `blast_medium`, +8 dB (2 dB under `mortar_81`), layers 80 / 500 / 2,000 m, `max_m` 6,000 |

The ring equals `outer_m` (8 m) here; for shells it is smaller (`combat-vfx.md` §5.1). The decal is larger
and longer-lived than a shell of this size leaves: it marks where the gap was blown. The sound keeps the
set's layer distances and differs only in level, as `rocket_122` and the howitzers share `blast_heavy`.
`weapon_classes` stays `none` for it: there is no shot, tracer
or muzzle (`combat-vfx.md` §2). The charge itself is drawn as a prop (§13).

## 3. Where the charge goes (computed when the order is accepted)
1. **A**: let c = cell(target).
   - c is a `wall` or `hedge` cell: A = c.
   - c is a cell of building b with `state(b) < 4`: A = the **facade cell** of b (`buildings.md` §1) with at
     least one free 4-neighbour that is nearest c (squared cell distance; ties: lower y, then lower x). The
     player clicks the house; the charge goes on its outside wall.
2. **P**: among A's four 4-neighbours that are free cells, the one nearest the squad's centroid cell
   (squared cell distance; ties: lower y, then lower x). For a wall or hedge this is the near side of the
   line; for a building it is one of its door cells as the map loaded them (`buildings.md` §1).
3. **S**: `u = normalise(centre(P) − centre(A))` (a unit 4-direction: away from the charge, on the near
   side). For k = ⌊`standoff_m`⌋, ⌊`standoff_m`⌋ − 1, …, 1, 0 (whole metres): `S_k = centre(P) + k × u`;
   S = the first `S_k` inside the grid whose cell is passable on foot and not a building cell (a feature is
   allowed: men can stand behind a hedge). `S_0` = centre(P) is always valid. Computed now and kept.

Worked: the y 300 hedge (`hedge_s_west`), click (400, 301), squad centroid (400, 240) → A = (200, 150),
P = (200, 149) (south side), S = (401, 279) (§14.1).

## 4. The order: `Breach`
- **Command:** `CommandType::Breach = 12` (append only; `Mount` 10 and `Dismount` 11 are taken by
  `transport.md`). Uses the existing `target` and `pace` (as `Move`, `orders.md` §3; default normal).
- **Refused at the command step** (`OrderDropped` (squad, Breach)), checked in this order:
  0. (**as built**) a `Breach` with an out-of-range pace, or to a squad with no living member, is ignored
     outright: no event, nothing changes (as `Garrison` and `Mount`);
  1. the squad is not an engineer squad, or `charges(s) = 0`;
  2. the squad is broken (its own check: the `orders.md` §6.2 broken filter is not built);
  3. the World has no grid, or cell(target) is not a breachable cell;
  4. a member is **inside** a building or **aboard** a carrier (garrison state `Entering`, `Garrisoned` or
     `Exiting`; mount state `Boarding`, `Aboard` or `Dismounting`, once transport #400 is built): get out
     first (fun first: one order, one thing; the player sees why from the card). A garrison or mount
     `Approaching` (nobody inside yet) is **cancelled** by the accepted Breach, as a `Move` cancels it;
  5. no A (a building whose facade has no free neighbour) or no P (§3).
  Enemy presence is **not** checked (the player may not know).
- **Accepted:** any breach the squad already had is replaced (its progress is lost; no charge is spent).
  The squad's cover cells are cleared (`formations.md` §11.5) and it gets a move to centre(P) with the
  command's pace through the pathfinder, as a `Move` (`formations.md` §10). Breach state `Approaching`, A, P
  and S are set **before** the move is ordered (a `MoveFailed` can fire inside the order). **Whenever the
  squad's move fails** (`MoveFailed`, from the order or a later path result) or **is halted by anything but
  arriving** (a careful-pace halt on contact, `orders.md` §3; a rally) while `Approaching`: `OrderDropped`
  (squad, Breach), state `None`; the halt itself runs as built (it takes cover). Sim: a breach hook in
  `failMove` and in the contact halt, as garrison's `cancelApproach` sits in `stopSquad`.

### 4.1 Other orders to a squad with a breach state (`orders.md` §2)
`Move`, `FallBack`, `Stop`, `Garrison`, `Mount`, `Face` and a new `Breach` **cancel the breach** (state
`None`; no charge spent; no event) and then run as built. **As built:** "then run" includes being refused:
a `Garrison` at open ground, a `Mount` on a full carrier or a new `Breach` on an open cell cancels the
running breach and is then dropped (as `transport.md` §4.3 cancels a mount approach); only an order ignored
outright (§4 rule 0) leaves it running. **Breaking** cancels it too, at the moment the
squad breaks (whether or not it has a threat to run from), so a later rally never restarts it. `SetFireMode`, `Engage`, `Smoke` run as built and leave the breach running (a squad can shoot
while one man works). **A charge already placed** (§6) is not the squad's any more: no order recalls it.

## 5. Placing (the breach step, each tick, after movement; §10)
For each squad in squad index order with breach state `Approaching` or `Placing`:
1. **Start.** If `Approaching` and either some living member is within `reach_m` of centre(P), or the
   squad has **arrived** (its leader reached the last waypoint of the move to centre(P), the built `atGoal`
   end of a move; failures and halts were dealt with in §4): state `Placing`; `placeStart = tick`; `progress = 0`; the **placer** = the first living member within
   `reach_m` of centre(P) in member order, else the living member nearest centre(P) (squared distance;
   ties: lower member index). The squad's move is **not** stopped: the rest of the squad arrives and halts
   as built (and takes cover, `formations.md` §11.2), which is where they wait.
2. **The placer** (while `Placing`): his cover cell is cleared and his goal is centre(P), which he walks to
   as a cover seeker walks (`formations.md` §11.4: `soldierSpeed` × his suppression `speed_mult`, blocked
   steps as §10.1 rule 7). He is **not a seeker** while he is the placer: the take-cover step skips him,
   and the formation update (`updateFormations`, which resets each follower's goal to his slot every tick)
   skips him as it skips men inside a building.
3. **Placer lost.** If the placer is dead: `progress = 0` (the charge he was setting is dropped and is not
   counted: it goes with him, fun first), and the new placer = the living member nearest centre(P) (as in
   1). No living member: the squad is dead, nothing more.
4. **Work.** If the placer is within `reach_m` of centre(P) and **not pinned**: `progress += 1`. (Pinned:
   no progress this tick; it resumes when he is no longer pinned.)
5. **Placed** when `progress = round(place_s × 20)` (300): `charges(s) −= 1`; a charge is added to the
   World's charge list (§6) with `blastTick = tick + round(fuse_s × 20)` (300), firer = the placer; emit
   `ChargePlaced` (squad, A, blastTick); breach state `None`; the squad gets a `Move` to S with pace `Fast`
   (they run back; every member's cover cell cleared, as any move). The placer ends his work on that tick.
6. **Give up.** Else, if `tick − placeStart ≥ round(give_up_s × 20)` (900): `OrderDropped` (squad, Breach),
   state `None`, the squad halts as a `Stop` (it takes cover where it is). No charge spent.

So the first man at P places the charge 300 ticks (15 s) after he gets there, if nobody pins him.

## 6. The charge
The World keeps a **charge list**, in the order charges were placed (a later placement goes last; two on
one tick: squad index order). Each entry: A, the building b if A is a building cell (else none), owner
player, firer soldier, squad, `blastTick`. A placed charge never moves and cannot be defused or shot (v1).
The squad may do anything after placing; its death does not stop the charge.

**The blast** (step 5, with the tick's impacts, after shots; charges with `blastTick = tick` in list order,
then removed from the list): an `Impact` at **I = centre(A)**, weapon `breach.weapon`, firer as stored,
resolved exactly as `indirect-fire.md` §5 (one blast, every delivery) with these numbers:
- falloff from `breach.inner_m` / `breach.outer_m`; `damage`, `suppression`, `he_pen` from the
  `weapons.csv` row;
- soft targets §5.2 (posture × cover exposure; cover class against cell(I) as built, with the features as
  they were at the start of the tick: the wall the charge is on still stands for this blast);
  garrisoned men by `buildings.md` §8 (a charge on b's facade is a burst **in his building** for the men
  inside b: `he_inside` of b's state);
- suppression §5.3 with `breach.supp_radius_m`; `lastThreat` = I (as an indirect round: nobody saw a
  shooter);
- vehicles §5.4 with `breach.vehicle_hit_m`;
- `Hit` and `Kill` events from the blast name weapon `breach_charge` (before #448 `Kill` took the firer's
  carried weapon, which would say `rifle_556`; since #448 the sim keeps the weapon of the killing hit per
  victim).
Then, if b is set and `state(b) < 4`: `breach.building_points` damage points are added to D(b) by the same
code as an HE impact's points (`buildings.md` §19.3: `D(b) = min(SP(b), D(b) + points)`, `lastDamager` =
(firer, `breach_charge`)); the blast's own `structure_per_hit` lookup adds 0, since `breach_charge` is not in
that table (validator, §18 item 7, keeps it out so the points are never counted twice), and the damage step (§19.5) runs as built. A charge on a building blows **no gap**
(§9).

## 7. The gap (step 6, after the apply and the building damage step)
**The World owns its grid.** Before #448 the World copied the caller's grid only when the map had buildings
and building damage was on (else it read the shared, const grid). Since #448 it also keeps its own copy
whenever the `breach` rules are loaded, so a gap never writes to a grid another World shares.

For each charge that went off this tick with b none, in list order: the **gap cells** = every cell within
Chebyshev distance `gap_half_cells` (1) of A (clipped to the grid) whose feature is `wall` or `hedge` **now**
(so a second charge on the same gap finds fewer or none). Each gap cell:
- its feature becomes **none** (`setFeature`), its movement costs are rebuilt from its terrain alone
  (`rebuildCostsAt`, `maps.md` §4), so LOS, cover, concealment, cover-cell candidates, walk checks and
  costs all read it as the open cell of its terrain class from now on;
- then, once for the tick, the pathfinder refreshes its costs (`finder().refreshCosts()`, as a ruin does,
  `buildings.md` §19.6).
The World appends `{A, gap cells in (y, x) order}` to its **breach list** and emits `Breached` (A, number
of gap cells). Zero gap cells (all already gone): no entry, no event (the blast still happened).

A straight wall or hedge gives 3 gap cells, **6 m**: the vehicle-gap width of `maps.md` (Gateways: a gap
for vehicles is at least 3 cells, `vehicles.md` §9.3). At a corner (A next to the bend) up to 5 cells go.
A charge at the end of a line takes 2.

What a gap changes, per cell (terrain from the map; costs quantised as built: `round(mult × 16)`):

| Was | foot | wheeled | tracked | sight | cover |
| --- | --- | --- | --- | --- | --- |
| hedge on open | 77 → 19 | impassable → 26 | 45 → 22 | opacity 1.0 (peek) → 0 | light → none |
| wall on open | 58 → 19 | impassable → 26 | 56 → 22 | 0 → 0 | heavy → none |
| wall on urban | 58 → 19 | impassable → 21 | 60 → 24 | 0 → 0 | heavy → light (urban ground is light cover) |

So the gap is a **vehicle lane** and a **window** (through a hedge) and a **hole in a firing line**. Foot
soldiers already cross walls and hedges (slowly); for them the gap saves 3–6 s per crossing and costs the
defender his cover in those 6 m.

## 8. The charge carrier fires a rifle
Before #448 the first-weapon rule (`combat.md` "Units in the world") gave `breach_charge` to the engineer
squad's last member as his only weapon, so he never fired (an 8-man section had 7 rifles). Since #448: **a
member whose weapon is `breach.weapon` fires the unit's first weapon** (he carries a rifle and the charges;
realism: every sapper is a rifleman). Charges belong to the squad (§1), not to him: his death costs no
charges. **As built:** done at spawn: that member's weapon *is* the unit's first weapon from then on
(`soldierWeapon()` reports the rifle), and nothing in the fire code knows about charges. This is the one
part of breaching that changes a match nobody breaches in (§11 "Measured").

## 9. Buildings: why no hole
A building's door cells are already every free cell along its walls (`buildings.md` §1: there is no door
data, fun first; computed once at map load, so a gap next to a house adds **no** door in v1), so a hole "into" a house would add nothing to `Garrison`. What a charge on a house does
instead is what an assault engineer is for: it **hurts the garrison** (inside exposure, `he_inside` 0.6 for an
intact house, from a blast **at** the wall) and **brings the house down a state** (60 points, the
`breach_charge` row of `destruction.md` §3.2: a map 01 village house, SP 144–180, goes `light` with one charge,
`structural` or worse with two and is ruined by three; the church, SP 378, reaches `light` with one (60 ≥ 57)). Holes as door data are later work (§17).

## 10. Order of a tick (adds to `buildings.md` §11, `transport.md` §10)
1. Commands: broken filter, then validity, including `Breach` (§4) and §4.1.
2–4. As built.
5. Shots, impacts, **charge blasts** (§6), launches.
6. Apply; the building damage step (charges add points before it); **then gaps** (§7).
7. Decay, states, broken/rallied as built.
8. Movement (the placer skipped by the formation update, §5.2), then a.–c. as built (garrison exits,
   entries, reslots; passengers; ramp step), then d. **the breach step** (§5), squads in index order, **before
   the take-cover step** (`formations.md` §11.2, `takeCoverAfterHalts`): the give-up halt and the arrivals of
   this tick take cover in the same tick, and the placer is skipped.

## 11. The opponent AI (adds to `opponent-ai.md` §3.4 and §6)
**What it does:** in an assault, an engineer squad that sees enemy soldiers in a house on the target point
walks up to that house and blows a charge on it. Nothing else in v1: the AI does not breach hedges or
walls (choosing a useful gap needs route analysis the commander does not have, `opponent-ai.md` §3.3).

**Granted read** (add to §3.4): the map's buildings (cells, `buildingState`) are public: the player sees
every house and its damage.

**New tactic R4b** (after R4, before R5), for a squad of P that is an engineer squad with job `Attack`, in
this order (every step waits until the tick of the commander's last command to the squad is `< now`, as
`arrived` does, so it never reads the state before its own order has run):
1. **Busy:** if its breach state is not `None`, or a charge it placed is still in the charge list: R5
   sends it **nothing** (otherwise R5's `Move` would cancel the breach, §4.1, or walk it into its own
   blast). R1–R2 still apply first (a pinned engineer falls back, which cancels the breach).
2. **Bookkeeping:** if `breachSent`, breach state `None`, no charge of the squad in the
   list, and `charges = sentCharges` (refused, path failed, gave up, or a pinned fall-back cancelled it):
   `noBreachUntil = now + round(regroup_s × 20)` (30 s); `breachSent = false`. If a charge was placed
   (`charges < sentCharges`) and it has gone off: `breachSent = false`, and the squad's `lastGoal` is
   forgotten so R5's `Move` goes out at once. Then go on to 3. (**As built** the goal is forgotten earlier,
   when the `Breach` is sent: see "As built" below, note 2.)
3. **Try:** if `breachSent` is false, `breach_max_m > 0`, `charges > 0`, the plan's phase is `Assault`, and
   `now ≥ noBreachUntil`: the **candidate buildings** are the buildings b with `state(b) < 4` such that some
   enemy soldier spotted by P now stands on a cell of b (a garrisoned man's position is his slot cell, which
   is a cell of b) and some cell centre of b is within the target point's radius of its centre. Drop a
   candidate if any living soldier of P (another squad) is within `breach.outer_m` of the nearest such
   spotted soldier. Pick the b with the most spotted soldiers in it (ties: the one whose nearest spotted
   soldier is nearest the centroid, then lower b). If its nearest spotted soldier (to the centroid; ties:
   lower soldier index) is within `breach_max_m` of the centroid: send `Breach` with target = the centre of
   that soldier's cell, pace `normal`; `sentCharges = charges`; `breachSent = true`. R5 sends nothing this
   think.

Commander state per squad: `breachSent`, `sentCharges`, `noBreachUntil`, in `Commander::stateHash()` and in
`Commander::save`/`load` (snapshots). `breach_max_m` joins the `AiLevel` parse list and `levelFingerprint`.

**As built (#449, PR #483): three things the steps above left open, all accepted.**
1. **No back-off after a success.** Step 2 sets `noBreachUntil` only when no charge was spent. After a blast
   the squad goes on to step 3 in the same think, so if the house is still a candidate (a spotted enemy in
   it, not ruined, in reach, no friend within `outer_m`) and it has a charge left, the next command is a
   second `Breach`, not R5's `Move`. That is §14.4's "two charges and a minute of work", and it is wanted
   (**fun first:** the AI finishes the job it started; **realism:** a section that has just blown a wall and
   still takes fire from the house goes again). A squad can therefore spend all three charges on one house:
   a village house is `structural` or worse after two (§9); three are 180 points, which ruins every map 01
   village house (SP 144–180, `buildings.md` §19.4 table). R5's `Move` follows the blast only when step 3 sends no
   `Breach` (the house is no longer a candidate, or no charge is left).
2. **`hasLastMove` is cleared when the `Breach` is sent**, not only after a successful blast: the `Breach`
   has replaced the commander's `Move` as the order that placed the squad (`opponent-ai.md` §4.3). So after a
   **failed** breach too (refused, no path, gave up, cancelled by a fall-back) R5's `Move` goes out at the
   next think and the squad walks on to its assault slot, instead of standing where the failure left it for
   the 30 s back-off. The back-off stops a new `Breach`, not the attack.
3. **R4b is the opponent commander's only.** A delegation's group commander (`delegation.md`) runs `Take`
   with the same plan and `Assault` phase, but never sends `Breach`. **Design ruling (#482): keep it so.**
   A delegated group never spends the player's charges, because:
   - a squad has three charges for the whole battle and they are what the engineer is for (the design aim
     at the top of this page).
     Where they go (a lane for the APCs, an MG's wall, a held house) is the player's plan, like "which
     point" (`delegation.md` §6);
   - R4b only knows one use, a charge on a held house. A group that spent them there would take away the
     two uses the AI cannot judge (§11 "What it does"), and the player would find out from an empty card;
   - a charge on a house damages a building the player may want to garrison next (`buildings.md` §19), and
     in a campaign battle that damage is kept (§16);
   - it costs the player nothing to do it himself: `Breach` is one order, and any order takes the squad
     back (`delegation.md` §5 rule 1).
   The delegated engineers still assault as a line squad, every man firing a rifle (§8). **Taste call for the PO**
   (`delegation.md` §14 item 6): if delegated attacks stall on garrisoned houses in playtests, the other
   answer is an opt-in ("this group may use charges"), which is `Post-slice` work, not a default.
   Pinned by T-AI-ENG-1's group-commander case (§15). No sim change, so no issue is filed.

**Measured (as expected: none in AI vs AI; true until #1051's build, `opponent-ai.md` §5.7, after which an AI
holder garrisons and the other side's engineers may breach it).** The AI never garrisons (`buildings.md` §17),
so in the slice soak (`slice.md` §9) no building ever holds an enemy and R4b never fires: PR #483 gives main `50e2495`'s
hash on all 13 reference runs and the same 100-seed slice result (46 / 54), and T-AI-ENG-3 checks seeds 1–5
command by command. The only change breaching brought to AI vs AI is §8's extra rifle per engineer squad,
which PR #481 measured on the slice: 50 / 50 on main `9806d21` → 46 / 54 (seeds 1–100; inside the ±5 wins
a 100-seed split swings by, `slice.md` §9.5). Against a human, an engineer squad goes for the house the
player holds on the point, which is what a player who garrisons the village church should fear.

## 12. New state, events, read API, hash
- **Per squad:** `charges`, `breachState`, A, P, S, `placeStart`, `progress`, placer (soldier index or
  none).
- **World:** the charge list (§6) and the breach list (§7).
- All in `World::stateHash()` and in snapshots (`saveSnapshot`/load; version bump). Loading a snapshot
  re-applies the breach list to the World's own grid copy (§7; each gap cell: feature none, costs rebuilt; one
  cost refresh) before anything else reads it. The `breach` block joins `DataTables::contentHash()`.
  **As built:** the World's breach state is hashed only when the block is loaded (§2.1); snapshot version 8
  (#448), 9 with the commander's memo (#449). `breach_max_m` is **not** in the content hash: AI levels never
  were; it is in the commander's `levelFingerprint` and hash (§11), and a commander snapshot saved under
  another `breach_max_m` is refused.
- **Events** (output only): `ChargePlaced` (squad, A, blastTick), `Breached` (A, gap cells); the blast is an
  `Impact` (weapon `breach_charge`) with its `Hit`s and `Kill`s as built; refusals are `OrderDropped`
  (squad, Breach).
- **RNG:** only the blast's draws (`indirect-fire.md` §5.2 and §5.4 as built) and the building collapse rolls
  (§19.5). Placing draws nothing.
- **Read API (const, for Unreal):** `squadCharges(s)`, `squadBreach(s)` ({state, A, P, progress,
  `round(place_s × 20)`}), `charges()` (list: A, owner, squad, firer, blastTick; the commander's Busy check reads the squad), `breaches()` (list: A, gap cells),
  `isBreachedCell(cell)`.
- **Reference hashes (as built, PR #481 on main `9806d21`):** every `--data` run moved once (new content
  hash, new state); the movement run (no data) and pathbench did not. The ablation asked for here was run:
  with the new fields out of `stateHash()`, the block out of the content hash, main's `he.not_yet` and §8
  off, all 13 reference runs gave main's hash; with §8 on, only the slice moved (the one run that spawns
  engineer squads). #449 (PR #483) moved none. A breach run for the cross-platform list:
  `simcli … --scenario slice --breach 400,301 --ticks 4800` (§14.1; `--breach X,Y` gives player 0's engineer
  squads the order on tick 1).
- **A path search in progress when a gap opens** keeps running on the changed costs, as for a ruin
  (**as built**; deterministic; §16 "paths are not re-planned").

## 13. What the player sees (adds to `hud.md`; Unreal)
- **Order:** with engineer squads selected, key `N` (free today; add to `ContentionOrderSettings`, checked by
  `Validate()`) then left click on a wall, hedge or building = `Breach` (normal pace; Shift: fast). The cursor
  shows `Breach` over a breachable cell and `No` elsewhere; over a building it highlights the facade cell A
  that §3 will pick. Esc cancels.
- **Card:** `Charges 2` on an engineer squad's card; `Placing 9 s` (seconds left, from `progress`) while
  `Placing`; `Breaching` while `Approaching`.
- **Charge:** a satchel prop at A's wall face on the P side from `ChargePlaced` until the blast, with the
  owner's countdown `12 s` above it. **Own charges only**: the enemy sees the placer kneeling at the wall,
  never the countdown (it is not a unit; fog of war has nothing to spot).
- **Blast:** as an HE impact (`combat-vfx.md` §3 blasts, `combat-audio.md`), from `vfx.json` / `audio.json`
  `blasts.breach_charge` (§2.3).
- **Gap:** on `Breached`, the wall or hedge mesh over the gap cells is cut out and a low rubble strip (wall)
  or a litter of torn branches (hedge) is drawn on them; the debug overlay draws breached cells. Snapshots
  and replays draw gaps from `breaches()` at load.
- **Toast** (#140): `Sapper Section: breach blown` (own), `Wall breached` (enemy breach seen).

## 14. Worked examples (map 01, from `D:\Contention\tools\scratch\design-326\oracle.py`, the `maps.md` rasteriser)
### 14.1 A second crossing for the APCs (ADC, y 300 hedge)
ADC's Combat Engineer Section stands at (400, 240), south of `hedge_s_west`. `Breach` at (400, 301):
A = (200, 150), P = (200, 149), S = (401, 279), I = (401, 301). The squad walks 59 m (≈ 37 s at 1.6 m/s);
the first man at P works 15 s; they run back 20 m at the fast pace; 15 s after placing, the blast. Gap cells
(199..201, 150), all hedge on open ground: wheeled impassable → 26. The road gap at x 500–530 was the only
wheeled crossing of the y 300 line; now a Bulwark can cross 100 m west of it, out of the MG's line on the
road. From order to gap: ≈ 37 + 15 + 15 = **67 s**. An EDP rifleman crouched (halted) behind the hedge
4 m north of I, at (401, 305): the charge's hedge cell is 2 cells from him on the ray, so light cover
(0.85): p = (8 − 4)/6 × 0.6 × 0.85 = **0.34**. At 6 m, (401, 307), that cell is 3 cells away (no cover):
p = 2/6 × 0.6 = **0.20**.

### 14.2 The east field wall (`wall_east_field`, y 440)
`Breach` at (620, 441) from (620, 400): A = (310, 220), P = (310, 219), S = (621, 419), gap (309..311,
220), wall on open: wheeled → 26, and the 6 m of heavy cover the north side lined up behind is gone.
Whoever holds that wall loses it as a firing line at the gap: a charge is an answer to an MG behind it.

### 14.3 The churchyard wall (stand point clipped)
`Breach` at (492, 515) from (504, 490): A = (246, 257), P = (246, 256), centre (493, 513), u = (0, −1).
`S_20` = (493, 493) is in `village_house_2` (its main range, x 490–498, y 486–498); k steps down to 15:
(493, 498), cell (246, 249), free: **S = (493, 498)**, 17 m from I: the squad shelters in the lane between the
house and the wall. Gap (245..247, 257), wall on urban: wheeled → 21.

### 14.4 A charge on a held house (`village_house_1`, b 3, SP 144, states at 22 / 58 / 101 / 144)
An EDP squad of 9 holds the house (`buildings.md` §14.1). ADC's engineers at (487, 430) get `Breach` at
(487, 463): A = (243, 231) (south facade), P = (243, 230), S = (487, 441). The blast at (487, 463): a man in
the slot on A's cell (d 0) is hit with p = 1 × 0.6 = **0.6**; one 2 cells along the facade (d 4) with
(8 − 4)/6 × 0.6 = **0.4**; beyond 8 m nothing. Each man within 25 m gains up to 10 suppression (× 1
inside). D = 60: `structural` at once: the upper floor goes, the men on it drop and reslot, everyone +20
(`buildings.md` §19.5). A second charge: D = 120, `partial_collapse` (from 101). Two charges and a minute of
work against the wall of a house that sees the street: a strong move that costs a squad if the house sees the engineers coming.

### 14.5 Timeline of one breach (§5, ticks)
Order accepted (on any tick from 1, §15); first man within 2.5 m of centre(P) on tick t₀ (Placing, progress 1 on t₀);
placed on **t₀ + 299** (progress 300), `ChargePlaced`, blastTick = t₀ + 599; the blast and the gap on tick
**t₀ + 599** (step 5, then step 6). If he is pinned for 40 ticks in between: placed on t₀ + 339.

## 15. Tests the sim must pass (T-ENG)
Unless stated: 128 × 128 grid (256 m), open terrain; a **wall** line of cells (x, 50) for x = 45..55; one
`adc_combat_engineers` squad (8 men, player 0, charges 3) spawned at (101, 70) facing north; combat rules
as shipped plus the `breach` block of §2; ticks allow ± 2 (a path request and float accumulation); rates
use 20,000 trials with a test hook that **sets off a charge** at A for firer F in step 5 by the same code as
a placed charge's blast and gap ("hook A").

**Ticks (as built, `simcore/tests/test_breach.cpp`).** A squad is spawned by a `SpawnSquad` command, which
runs in the step of the tick it is given on, so a squad spawned on tick 0 exists **from tick 1**, and tick 1
is the first tick an order can name it. Every "the order" below is therefore given **on tick 1** (an
earlier version of this page said tick 0, which no order to a spawned squad can be); `simcli --breach` does
the same. Nothing else depends on it: every time below is counted from t₀, not from the order. The rate
tests use an unarmed one-man infantry dummy with 1,000,000 hp where this page said "a 1 hp generic soldier":
same class, posture and cover, and it survives 20,000 trials.

- **T-ENG-1 (refusals):** `OrderDropped` (squad, Breach) and nothing else changes for: a `Breach` from an
  `adc_rifle_squad`; from the engineers with charges 0; from the engineers broken; at (101, 81) (open
  cell); on B0 of `buildings.md` §15 added to the grid: at B0's cell after it is ruined (hook), and with a
  member garrisoned in B0; at a wall cell whose four neighbours are all
  wall or building cells. A `Breach` at (101, 101) is accepted: A = (50, 50), P = (50, 49), S = (101, 79),
  state `Approaching`.
- **T-ENG-2 (placing and timing):** the accepted order of T-ENG-1 on tick 1, pace normal. Let t₀ be the
  first tick a member is within 2.5 m of (101, 99). Then: state `Placing` on t₀; `ChargePlaced` (0,
  (50, 50), t₀ + 599) on **t₀ + 299**; `squadCharges` 2; state `None`; the squad's move goal is (101, 79)
  with pace fast; the blast (`Impact` at (101, 101), weapon `breach_charge`) and `Breached` ((50, 50), 3) on
  **t₀ + 599**. After it: cells (49..51, 50) have feature none, foot cost 19, wheeled 26, tracked 22; cells
  (48, 50) and (52, 50) are still wall (foot 58, wheeled impassable); `isBreachedCell((50, 50))`;
  `breaches()` = [{(50, 50), [(49, 50), (50, 50), (51, 50)]}]. No engineer is hurt (all ≥ 8 m from I:
  the test checks `Hit` count 0 for player 0).
- **T-ENG-3 (pinned and lost placer):** as T-ENG-2, but the placer's suppression is held at the pinned
  level (test hook) for ticks t₀ + 100 .. t₀ + 139: placed on t₀ + 339. Separately, the placer is killed
  (hook) on t₀ + 150: progress restarts; the new placer is the living member nearest (101, 99); placed 300
  work ticks after he is first within 2.5 m; charges still 3 until then. A `Move` on t₀ + 200 instead:
  state `None`, no `ChargePlaced` ever, charges 3.
- **T-ENG-4 (give up):** a `Breach` whose P the squad can reach but whose placer is held pinned from the
  start: `OrderDropped` (squad, Breach) on `placeStart + 900`; charges 3; the squad halted.
- **T-ENG-5 (the charge outlives its squad):** kill every engineer (hook) on the tick after `ChargePlaced`:
  the blast and the gap still happen on blastTick; the `Impact` names the dead placer as firer.
- **T-ENG-6 (blast rates):** hook (50, 50) with a player-1 dummy soldier (above), halted, at (101, 107)
  (d = 6; no wall cell within 2 cells of him on the ray to I): `Hit` / trials = 2/6 × 0.6 = **0.200 ± 0.01**;
  pinned (held): 2/6 × 0.35 = **0.117 ± 0.01**; at (101, 117) (d = 16): no draw; suppression gained at
  d = 6, halted: 10 × (1 − 6/25) = **7.6** (× 1, no cover); `lastThreat` = (101, 101).
- **T-ENG-7 (sight and cover through a gap):** a **hedge** line (x, 50) for x = 40..60 instead of the wall.
  Before hook (50, 50): `los((101, 70), (101, 130))` ≥ 1 (blocked: (50, 50) is 15 cells from both ends);
  after: 0 (clear); `los((95, 70), (95, 130))` still blocked ((47, 50) is hedge). A soldier at (101, 103)
  (cell (50, 51)) has cover `light` against a shooter at (101, 70) before (the ray visits (50, 50) within
  2 cells) and `none` after.
- **T-ENG-8 (wheels through the gap):** the wall of T-ENG-2 extended to x = 0..127 (the whole width). An
  `adc_ltv` (wheeled) ordered from (101, 70) to (101, 130): `MoveFailed` before the hook; after hook (50, 50) on
  tick t, the same order on tick t + 1 gets a path through (50, 50) (the pathfinder refreshed).
- **T-ENG-9 (gap shape):** hook at the end cell (55, 50) of T-ENG-2's wall: gap (54, 50), (55, 50): 2 cells.
  An L wall (45..55, 50) + (50, 51..55): hook (50, 50): gap (49, 50), (50, 50), (51, 50), (50, 51): 4 cells.
  A second hook at (50, 50): `Impact`, no `Breached`, no change. Hook on an open cell is not possible by order
  (T-ENG-1) and does nothing but the blast through the hook.
- **T-ENG-10 (building):** B0 of `buildings.md` §15 (cells x 50..59, y 50..55), no wall; the T-BLD-2 man of
  player 1 garrisoned at slot (55, 55) floor 1, position (111, 111). The engineers (player 0) spawned at
  (111, 140) get `Breach` at (111, 111): A = (55, 55), P = (55, 56), S = (111, 133). On the blast: `Impact`
  at (111, 111); D(B0) = 30 (state 1, `BuildingDamaged` (0, 1)); no `Breached`; B0's cells unchanged. Rates
  (hook (55, 55), 20,000 trials): the man is hit with **0.600 ± 0.01** (inside, d 0). A `Breach` at
  (101, 101) (cell (50, 50), a corner): A = (50, 50); free neighbours (49, 50) and (50, 49); the squad's
  centroid cell (55, 70) is nearer (49, 50) (436 < 466): P = (49, 50). A second hook: D 60, state 2.
- **T-ENG-11 (carrier fires):** an `adc_combat_engineers` squad's last member (weapon `breach_charge`)
  fires `rifle_556` at an enemy in range: `Shot` events from him with weapon `rifle_556`.
- **T-ENG-12 (determinism and saves):** T-ENG-2's scenario plus an enemy squad behind the wall: two runs
  give the same hash; a snapshot taken between `ChargePlaced` and the blast, and one taken after the gap,
  reload to the same final hash; `fromReplay` matches; Linux = Windows.
- **T-AI-ENG-1 (assault breach):** AI for player 0 with a plan in `Assault` on a point whose circle covers
  B0; a spotted player-1 soldier garrisoned in B0, 60 m from the engineers' centroid: the engineers get
  `Breach` at the centre of his cell; while `Approaching`/`Placing` and until the blast, the commander sends
  them no `Move`; after the blast R5's `Move` goes out at the next think. With `breach_max_m` 0: no `Breach`.
  **As built:** the test kills the garrisoned man with the blast (hook), because with him alive the next
  command is a second `Breach`, not the `Move` (§11 "As built" 1). It also checks: `breach_max_m` 30 waits
  until he is within 30 m; a stage point in sight and reach of the house sends no `Breach` before `Assault`;
  with a reaction longer than a think the commander does not read the squad before its own order has run;
  the commander saves and loads mid-breach to the same hash; and **a group commander with the same squad
  and `Take` of the point reaches `Assault` with the man spotted and in reach and sends no `Breach`,
  charges still 3** (§11 "As built" 3).
- **T-AI-ENG-2 (no friendly fire, no spam):** as T-AI-ENG-1 with a player-0 soldier standing within
  8 m of the target soldier: no `Breach`. With the engineers unable to reach P (walled in): one `Breach`,
  `OrderDropped`, then no other `Breach` for 30 s. **As built:** the friendly soldier is a one-man support
  team at 6 m (a line squad standing on the point would become its holder and there would be no assault),
  with a control at 12 m that does get the `Breach`; "walled in" is a house with no free cell at any wall,
  so the `Breach` is refused (§4 rule 5), and every later `Breach` comes at least 600 ticks after the one
  before. Not pinned by a test yet: that R5's `Move` goes out after the refusal (§11 "As built" 2; noted
  on #486, the open issue for this test file).
- **T-AI-ENG-3 (AI vs AI unchanged):** `--scenario slice --ai 0,1` seeds 1–5: no `Breach` command is ever
  sent (no garrisons). **Replaced by v2 with AI garrisons** (`opponent-ai.md` §5.7, §13, #1051): holders now go
  into buildings, so R4b may breach them in AI vs AI.

## 16. Edge cases
| Case | Rule |
| --- | --- |
| Two engineer squads on one wall | independent breaches; each blast is its own impact; the second gap may overlap the first (§7 takes only cells still wall or hedge) |
| A charge whose wall a tank already crosses | nothing special: walls are not destroyed by tracks in v1 |
| A soldier standing on a gap cell when it opens | he now stands on an open cell; nothing moves him |
| A soldier's cover cell next to a gap | kept; his cover is read live (`combat.md` §3.1) and may now be less |
| A path in progress through the gap's area | paths are not re-planned; the next path request sees the gap (as a ruin) |
| Charge on a building that is ruined before the blast | the blast happens; no points (state 4); no gap |
| Garrisoned own men in the building | allowed: friendly fire is real (the AI never does it, §11) |
| Charge against a building cell whose facade neighbours are all walls | §3 picks the facade cell with a free neighbour; none at all → refused (rule 5) |
| Breach while the squad is `Approaching` a building to garrison | the breach cancels the garrison approach (as a `Move` does) |
| Map edge | A on the edge: P from the in-grid neighbours; S clipped by the in-grid test of §3 |
| Snapshots | §12: gaps re-applied at load |
| Campaign battles | a gap does not persist between battles in v1 (`map_state` keeps building damage only, `buildings.md` §19.10); charge damage to buildings does persist (it is D(b)) |

## 17. Not yet
Wire and mine fields (an obstacle and its clearing: the engineer's second job, `factions.md`; needs an
obstacle feature, mine detection and a clearing order: its own issue); bridging; digging in; clearing
rubble (state 5, `buildings.md` §19.1); repairs; the AI breaching for routes; holes as door data; charges
on vehicles; gaps kept between campaign battles; defusing or shooting a placed charge. Obstacles: #451.

## 18. Build order and validator checks
Done: 1 (PR #458), 2 (PR #465), 3 (PR #481), 4 (PR #483). Open: 5 (`M5 Slice`), 6 (`Post-slice`).

1. **`role:lead`, #446:** validator for `breach` and `ai.levels.*.breach_max_m` (below). Merges first.
2. **`role:design`, #447, after 1:** the `breach` block and `breach_max_m` in `combat_rules.json` with the schema;
   `blasts.breach_charge` in `vfx.json` and `audio.json`. `he.not_yet` is **not** touched here (it is
   hashed). No hash change: the sim reads named keys only.
3. **`role:sim`, #448, after 2:** §3–§10, §12 (and §8's rifle), and the data edit `breach_charge` out of
   `he.not_yet` (it moves the content hash, so it rides with the code); T-ENG-1 … 12. Moves hashes as §12 says, with the
   ablation.
4. **`role:sim`, #449, after 3:** §11; T-AI-ENG-1 … 3. Moves no reference hash (no garrisons in AI runs): the PR
   shows the slice hash unchanged.
5. **`role:unreal`, #450, after 3:** §13.
6. **`role:design`, #451:** wire and mine obstacles (§17), not slice-blocking.

Validator checks (JSON Schema: `weapon` a string; `charges` 1–10; `reach_m` 1–5; `place_s` 1–120; `fuse_s`
1–120; `give_up_s` > 0 and ≤ 600; `standoff_m` 0–100; `gap_half_cells` 0–3; `inner_m` ≥ 0; `outer_m` > 0;
`supp_radius_m` ≥ 0; `vehicle_hit_m` ≥ 0; `building_points` 0–1000; `breach_max_m` 0–2000; all keys
required):
1. `breach.weapon` is a `weapons.csv` id of kind `he` and is not a key of `he.weapons` (it has no
   delivery). It may be in `he.not_yet` (it was until #448 took it out).
2. `inner_m < outer_m`; `outer_m ≤ supp_radius_m`; `vehicle_hit_m ≤ inner_m` (as `he.weapons`).
3. `standoff_m > outer_m` (a squad at S is out of its own blast).
4. `give_up_s > place_s`; `reach_m ≥ garrison.door_radius_m` (a man walking to a cell centre gets within it).
5. Every unit whose `weapons` contain `breach.weapon` has class `engineer`.
6. `vfx.json` and `audio.json` `blasts` have a `breach.weapon` key (whatever check makes `blasts` cover
   `he.weapons` today extends to it).
7. `breach.weapon` is not a key of `building_damage.structure_per_hit` (its points are
   `breach.building_points`; both would count twice, §6).

