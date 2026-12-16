# Player orders (v1: #115 designed; Move and Stop built in #94; paces #118, fire control #119, face and fall back #120 and broken squads #121 built)

*The order set for M1 squads and vehicles in the playable grey-box. Move (right click) and Stop (X) are
built (#94, `CommandType::Move` / `Stop` in `simcore/include/simcore/command.h`); the paces of §3 are
built in the sim (#118, PR #169), and fire control (§4: fire modes, Engage, `OrderDropped`) too (#119,
PR #176), and so are Face and Fall back (§5, §6: #120, PR #193) and the orders to broken squads (§6.2
rule B: #121, PR #569). The sim and Unreal issues that build this page are in §9. Numbers are in
`data/combat_rules.json` → `orders` (schema `data/schema/combat_rules.schema.json`). Background and
sources: `docs/research/12-player-orders.md`. Where a rule says "(built)" or "(#115)", that is its state.*

Design aim: **few orders, each a clear trade.** Every order the player has is a choice between speed,
being seen and shooting back; none is free. Out of scope: vehicle crew orders (garrisons: `Garrison`, `buildings.md` §4, #201),
abilities (grenades; smoke is `combat.md` §6, #181), queued waypoints (§8).

## 1. Terms
| Term | Meaning |
| --- | --- |
| tick | 1/20 s; "N s" in data means `round(N × 20)` ticks |
| squad | the unit the player orders (infantry squad, or a one-member vehicle squad) |
| centroid | mean position of the squad's living members |
| pace | how a squad moves: `normal`, `fast` or `careful` (§3) |
| fire mode | when a squad's members may pick targets: fire at will, return fire, hold fire (§4) |
| focus | an enemy squad the player told this squad to shoot first (§4.3) |
| contact | a member *could* engage someone: a living enemy ground soldier is spotted by its side, within the member's weapon range, and `opacity < 1` (`combat.md` §2.3), whatever the fire mode |
| broken, pinned, suppressed | suppression states, `combat.md` §4 (built, #85; orders while broken built in #121, §6.2) |
| `OrderDropped` | new output event (squad, command type): a valid order for the player's own squad that a rule refused. Same channel as `SquadBroken`; never read by the sim |

## 2. The order set
| Order | `Command` (sim) | Input (Unreal) | What it does |
| --- | --- | --- | --- |
| Move (built) | `Move`, `pace = Normal` | right click on ground | walk to the point (§3) |
| Move fast (built) | `Move`, `pace = Fast` | double right click on ground | sprint, no shooting on the move (§3) |
| Move careful (built) | `Move`, `pace = Careful` | Ctrl + right click on ground | half speed, hard to see, halts on contact (§3) |
| Stop (built) | `Stop` | X | halt where everyone stands |
| Engage (built) | `Engage`, `targetSquad` | right click on an enemy soldier | shoot that squad first; does not move (§4.3) |
| Fire at will (built) | `SetFireMode`, `FireAtWill` | Z | default: shoot anything allowed (§4) |
| Return fire (built) | `SetFireMode`, `ReturnFire` | C | shoot only at enemies shooting at this squad (§4) |
| Hold fire (built) | `SetFireMode`, `HoldFire` | G | never shoot; stay hidden (§4) |
| Face (built) | `Face`, `target` | V (toward the cursor) | turn the formation (or a tracked hull) to face a point (§5); for directed units it also sets the firing arc or the gun's guard (`arcs.md`, designed #912) |
| Fall back (built) | `FallBack` | R | run 50 m directly away from the threat (§6) |
| Fire mission (built) | `FireMission`, `target` | T, then left click on ground | indirect squads only: shell a point (`indirect-fire.md` §3, #180) |
| Mount (built) | `Mount`, `targetSquad`, `pace` | right click on an own carrier | walk to the carrier and board it (`transport.md` §4.1) |
| Dismount (built) | `Dismount` | U | get out at the ramp; any move order to a passenger squad also does (`transport.md` §4.2) |
| Breach (built) | `Breach`, `target`, `pace` | N, then left click on a wall, hedge or building | engineer squads only: place a charge, pull back, blow a gap or hit a house (`engineers.md` §4, #326) |
| Screen moves (designed, #820) | `SetScreen`, `on` | `SCREEN` toggle on the order bar | a squad with grenades smokes its own crossings of open ground in view of a known enemy (`drills.md` §5) |
| Smoke (built) | `Smoke`, `target` (indirect squads: `FireMission`, `shell = Smoke`) | B, then left click on ground | throw a smoke grenade, fire the vehicle's dischargers toward the point, or fire a smoke mission (`combat.md` §6, #181) |

"(built)" in this table means the sim handles the `Command` (`World::apply` in `simcore/src/world.cpp`). Which
Unreal inputs exist is tracked by §9's Unreal issues (#122 and #123 are still open).

- Every order goes to **every selected squad** (#94). Group moves keep the built layout spread (#94) for all
  three paces. Engage and Face send the same target to each selected squad.
- **WASD pans, X stops: kept.** All keys live in `Config/DefaultGame.ini`
  `[/Script/Contention.ContentionOrderSettings]`; the existing `Validate()` must also reject a clash
  between the new keys and the camera or each other. R, V, Z, C, G and Ctrl are free today.
- Double right click: the first click already sends a normal Move; the second, within the settings'
  double-click time (0.3 s suggested), sends `Move` with `pace = Fast` to the second click's point.
  The later command simply replaces the earlier one.
- Right click on an enemy soldier (picked like selection: nearest soldier of an enemy squad within
  `ClickRadiusPixels`) is **Engage**, not a move there. #94's PR noted this gap.
- Shift + right click: in M1 the same as right click (no queue, §8).

## 3. Move paces (`orders.pace`, `orders.walk_mps`) (built in the sim, #118 / PR #169; walk speed #822)
| Pace | `speed_mult` | `posture_mult` | `fire_on_move` | `halt_on_contact` | Infantry speed |
| --- | --- | --- | --- | --- | --- |
| normal | 1.0 | 1.0 | yes | no | **2.2 m/s** (built, #822; was 1.6) |
| fast | 1.5 | 1.2 | **no** | no | **3.3 m/s** (was 2.4) |
| careful | 0.5 | 0.6 | yes | **yes** | **1.1 m/s** (was 0.8) |

**Built (#822, `formations.md` §13.3):** `soldierSpeed` below is `orders.walk_mps` (2.2, `combat_rules.json`)
whenever the World has combat rules; `WorldConfig::soldierSpeed` (1.6) applies only to Worlds without them.
The worked examples of §3.1 use 2.2 m/s.

Rules (each applies while the squad is moving under that pace; a squad's pace is stored on the squad and
set by every `Move`, `Face` sets `normal`, `FallBack` sets `fast`):

1. **Speed.** An infantry member's step per tick is
   `soldierSpeed × pace.speed_mult × follower pace factor (formations.md §4.3) × state.speed_mult (combat.md §4.3) / 20`.
   The formation's look-ahead uses the paced speed too: `ahead = min(soldierSpeed × pace.speed_mult × lead_s, remaining)`.
   A **vehicle**'s target speed is `chassis max speed × min(pace.speed_mult, 1)`: fast is the same as
   normal (a vehicle already drives at its chassis maximum, `vehicles.md`), careful is half.
2. **Being seen.** In `combat.md` §2.1, the `moving` posture becomes `posture.moving × pace.posture_mult`
   of T's squad. Firing and pinned postures are unchanged (they come first). So a careful mover is as hard
   to see as a man standing still (1.0 × 0.6 = 0.6), and a sprinter is easier (1.2).
3. **Shooting on the move.** If `fire_on_move` is false, members of a *moving* squad pick no target and
   drop the one they had (cooldowns still count down). The tick after the move ends they pick targets
   again by their fire mode.
4. **Halting on contact.** If `halt_on_contact` is true, then in step 4 of the tick (§7), after targets are
   picked, a moving squad any of whose living members has **contact** stops as if it got `Stop`. Contact
   ignores the fire mode, so a careful squad on hold fire halts silently: an ambush advance. A careful
   move ordered while already in contact halts the same tick; to reposition under fire, use normal or fast.

**Realism vs fun:** 3.3 m/s (2.4 before #822) is a loaded soldier's sustained run; real rushes are faster but short. No
fatigue in M1, so fast's price is not shooting and being seen; fun first. Careful at half speed is a
crouched advance (Combat Mission's Hunt), and its halt-on-contact is the feature: the player can creep
toward a hedgerow without walking into the open.

### 3.1 Worked examples (pace)
- A lone soldier walks 100 m east. Step per tick: normal 0.08 m, fast 0.12 m, careful 0.04 m. It is
  within the 0.25 m arrive radius after `ceil(99.75 / step)` steps: **907 / 605 / 1,814 ticks**
  (45 s / 30 s / 91 s). Without combat rules (1.6 m/s, no pace rows) the walk takes 1,247 ticks.
- A pinned soldier ordered to move fast: 2.2 × 1.5 × 0.2 = **0.66 m/s**. Pinned men do not sprint; fall
  back (§6) is how to get them out.
- An enemy rifleman 300 m away in the open sees a careful mover at R = 400 × 1.0 × 0.6 = **240 m** (not
  spotted), a normal one at 400 m, and a sprinter at 480 m.

## 4. Fire control (built in the sim, #119 / PR #176)
Each squad has a `fireMode` (default `FireAtWill`) and an optional `focusSquad`. Both are sim state.

### 4.1 Which targets a member may pick
In `combat.md` §2.3, a shooter S of squad Q may pick target T only if **all** of these hold (first
failing rule wins; checked in this order):
1. Q is not broken (`combat.md` §4.4).
2. Q is not moving with a pace whose `fire_on_move` is false, and Q is not falling back (§6).
3. Q's fire mode is not `HoldFire`.
4. If Q's fire mode is `ReturnFire`: `lastShotSquad[T] == Q` and `tick − lastShotTick[T] ≤ round(return_fire_s × 20)`
   (5 s = 100 ticks). `lastShotSquad[T]` is new per-soldier state: the squad of the target of T's most
   recent shot, written in the shots step (step 5) whenever T fires.
5. The built rule: living non-air enemy, within range, spotted by S's side, `opacity < 1`.

When a rule fails for S's current target, S drops it. Return fire is **per squad**: an enemy shooting
at the squad next door does not count. (Using `lastShotSquad` from the shots step means the check does
not depend on the order soldiers are processed in.)

### 4.2 What the modes are for
| Mode | Use | Cost |
| --- | --- | --- |
| Fire at will (default) | the built behaviour | fires at the first thing it can, and firing reveals it (posture 2.0) |
| Return fire | hold a position without starting fights; answer whoever opens up | gives the enemy the first shot |
| Hold fire | ambush, scouting, sneaking past | does not shoot back at all |

### 4.3 Engage (target priority)
`Engage(targetSquad)` sets `focusSquad = targetSquad` **and** `fireMode = FireAtWill` (the player
clearly wants fire). Valid only if `targetSquad` is a squad index that exists, is owned by another
player, and has a living member; otherwise the order is dropped with `OrderDropped`.

With a focus, target picking (§4.1 rules 1–5 still apply) becomes:
- among the allowed targets, the **nearest member of the focus squad** wins (tie: lower soldier index);
- if no member of the focus squad is allowed (out of range, not spotted, behind a building), the nearest
  allowed target of any squad, as built;
- when S is ready to fire (cooldown 0) and its current target is not in the focus squad, it picks again,
  so it switches as soon as a focus member becomes allowed.

The focus is cleared when the focus squad has no living members (checked in step 4), by `Stop`,
`FallBack`, a new `Engage` (replaces it), and when Q breaks. `Move` and `SetFireMode` keep it (move
while still shooting that squad; hold fire pauses it). **Only the player's `Stop` command clears it, not
a halt:** a careful move that halts on contact (§3 rule 4, "stops as if it got `Stop`") stops moving but
keeps `focusSquad` (ruling, lead, 2026-12-07; built in #119: `World::stopSquad` leaves the focus, only
the `Stop` command clears it). The halt is the squad reacting to the enemy, so it must not
undo the player's choice of whom to shoot. Example: Q moves careful with focus F, a member gains contact
with squad G; Q halts, focus stays F, and Q shoots an F member as soon as one is allowed, G only until then. An Engage on a squad that is not spotted is
accepted: the focus applies once it is.

M1 has no class-based priority (anti-tank weapons choosing tanks): every weapon still prefers the
nearest allowed target. A later issue, once weapons can choose.

## 5. Face (`Face`, target point P) (built in the sim, #120 / PR #193: `World::orderFace`)
Turns the squad to face P where it stands. P must be finite and inside the map.
- **Infantry squad:** `destination = leader position`, `heading = normalise(P − leader)`, `moving = true`,
  pace normal. The built heading rule only turns the heading while the leader is more than `arriveRadius`
  from its destination (`formations.md` §4.1), and the leader is already there, so the heading stays as
  set while the followers walk to their new slots. A moving squad given Face halts with its leader where
  it is. If P is within `arriveRadius` of the leader: `OrderDropped`, nothing changes (vehicles too:
  the same check, with the vehicle as its squad's leader).
- **Cover** (`formations.md` §11.2, §11.5): Face releases its men's cover cells like any move; the end of
  the turn (the move ending) is a halt, so the men re-pick cover there, and a guessed threat Q now lies
  along the new facing. No special rule: Face is a move of zero length for the leader.
- **Fire mission** (`indirect-fire.md` §3.1): Face does not end it; the tube waits while the squad
  re-slots, and the halt at the end restarts set-up.
- **Tracked vehicle** (`pivot_angle_deg > 0` for its mobility, `vehicles.md`): `moving = false`, target
  speed 0, and the hull yaws toward P at `turn_rate_degs` (as a pivot; it may still be rolling to a stop)
  until the remaining angle is no more than one tick's turn, then snaps to face P exactly.
- **Wheeled vehicle** (cannot pivot): `OrderDropped`. Drive it round instead. **Designed change (#912,
  `arcs.md` §4.2):** a wheeled vehicle listed in `arcs.turrets` accepts `Face`: the hull stays as it is and only
  the gun's guard turns to P. Unlisted wheeled vehicles keep `OrderDropped`.
- **No living member:** ignored silently, no `OrderDropped` (as `Move`; there is no one to show it at).

Facing sets the formation's shape on the ground, which matters for cover (a line facing a hedge puts every man
behind it), and the hull's armour facing (`vehicles.md` §8.2). Firing arcs are designed in `arcs.md` (#912, not
built): there the facing is a machine-gun or missile team's arc, a vehicle gun's guard and a mortar's lay.

### 5.1 Final heading on a Move (`Move.finalHeading`, #910)
A `Move` may carry a **final heading**: the way the squad faces when it arrives. The client sets it from a
right-click-hold-drag (the drag direction); every unit type may carry one. It is a field on the command, so a
replay records it and nothing else changes: **no new order**.
- **Field:** `Command::finalHeading` (a `Vec2`, appended to the layout; snapshot version 27). `(0, 0)` = none
  (the default, so every old replay is unchanged). Read on `Move` only. A non-zero value is normalised; one
  that is not finite, or whose length is below 1e-6, is **none**: the order itself is not dropped (the drag
  is a hint, the destination is the order).
- **Arrival, infantry:** the formation turns to the heading once the leader is within `arriveRadius` of the end
  of the path, at the formation's own turn rate (`formations.md` §4: `turn_rate_deg_s`), the followers walking
  to their slots on the way round. The move ends, as any move, when every living member is at its goal: so
  the squad halts (and takes cover, `formations.md` §11.2) already facing the heading. Before that the
  heading follows the route as always (§4.1 of `formations.md`).
- **Arrival, tracked vehicle** (no minimum turn radius): when the move ends and the hull has stopped, it
  pivots in place to the heading as a `Face` does (§5; the pivot is a yaw at `turn_rate_degs`, and the hull
  snaps to the heading). **Wheeled vehicle** (minimum turn radius above 0): the heading is ignored (it cannot
  pivot, as `Face` is refused for it); `arcs.md` §4.2's gun guard is the later place for it (#912).
- **Not carried:** a `Move` that first has to leave a building (`buildings.md` §6.4) or a vehicle (`transport.md`
  §4.3) ignores the heading: the exit's own move comes first and is the order that is stored. A later issue may
  carry it.
- **Memory:** the squad keeps the heading (`finalHeading`) while it stands: the next order that moves it
  (`Move`, `FallBack`), `Face`, `Stop`, or a halt that is not an arrival (MoveFailed, contact) clears it.
  `formations.md` §11.3 rule 2a reads it for Q.
- **A line order** (several squads, the drag draws a line) is **N `Move` commands the client generates**: each
  squad gets a point along the line (spread by the client; every squad keeps its own formation) and the same
  final heading (the line's normal). The sim has no group order; the commands go in on the same tick.
  Pairing squads to points is the client's job (#911).
- Worked example: a wedge walking north to (100, 150) with `finalHeading = (1, 0)` arrives, swings round to
  face east at `turn_rate_deg_s`, halts, and takes cover with Q 100 m east of its centroid (unless a
  threat is seen, `formations.md` §11.3 rules 1-2).

## 6. Fall back (`FallBack`, no target) (built in the sim, #120 / PR #193: `World::orderFallBack`; threat rule 1 #121)
Run directly away from what is hurting the squad. One key, no aiming: the moment you need it is the
moment you have no time to click.

**Threat point**, the first that applies:
1. (built, #121) the `lastThreat` of the living member with the highest suppression value that has one
   (tie: lower index); while broken, the squad's `runFrom` (§6.2) comes first if it has one;
2. the position of the enemy ground soldier spotted by the squad's side that is nearest the centroid
   (squared distance; tie: lower soldier index);
3. none.

**Destination** = `centroid + normalise(centroid − threat) × fallback_m` (50 m); with no threat, or
if the threat is exactly at the centroid, `centroid − heading × fallback_m`. `fallback_m` is
`suppression.broken.fallback_m`, the one distance for both the order and a broken squad's run (no
separate key, so they cannot drift). Clamped into the map the same way as the broken fall-back
(`combat.md` §4.4). The squad moves there as a `Move` does, in its current formation, with
**pace fast** and `fallingBack = true`; the focus is cleared.

While `fallingBack`:
- members pick no targets (§4.1 rule 2);
- members **ignore `speed_mult`** of their suppression state, so a pinned squad runs at 2.4 m/s;
- it ends (`fallingBack = false`) when the move ends, or on `Stop`, `Move`, `Face` or another `FallBack`
  (which recomputes the destination from the current centroid).

The fire mode is kept, so a squad on return fire fights again on arrival.

Edge rulings (#120, agreed with the lead):
- A squad with no living member: ignored silently (as `Move` and `Face`).
- A World with no combat rules loaded: `OrderDropped` (there is no `fallback_m` to run).

**Fun first:** pinned soldiers getting up and running is not what pinned means. But without it, a
squad caught in the open by a machine gun can only wait to die, and the player's best move would be to
do nothing. Fall back costs the position and all fire, and the squad keeps gaining suppression while it
runs (it is still being shot at). This is the order that saves a squad, as Company of Heroes' retreat is.

### 6.1 Worked example (fall back)
Squad centroid (100, 100); nearest spotted enemy at (100, 200) (no suppression yet). Destination =
(100, 100) + (0, −1) × 50 = **(100, 50)**. Leader runs 50 m at 2.4 m/s: about 21 s (417 ticks), not
shooting. With #85, a pinned member keeps 2.4 m/s; a pinned member given `Move` fast instead crawls at 0.48.

### 6.2 Broken squads and orders: the open taste call
Rule B is **built** (#121, PR #569: `World::brokenFilter()` in `world.cpp`, test T-ORD-10). The first
draft of `combat.md` §4.4 said: *while broken, the player's orders to the squad are dropped.* The PO has not
decided which rule is right; B stays the default until a playtest says otherwise. Options:

| | Rule while broken | For | Against |
| --- | --- | --- | --- |
| A | Drop every order (current text) | Most realistic; breaking really hurts | The squad ignores clicks; feels like a bug unless the UI shouts. The player may watch it run 50 m into open ground |
| **B (recommended)** | Accept only orders that keep it running away: `FallBack`, and a `Move` whose destination is **no closer** to the threat than the centroid is. `SetFireMode` is stored for after the rally. Drop `Stop`, `Engage`, `Face` and moves toward the threat (`OrderDropped`) | Keeps what breaking means (no fire, no advance, no holding ground) but the player chooses *where* to run: into the wood, not across the field | One more rule to learn; needs the refusal shown |
| C | Accept every order; broken only stops fire | Simplest, most control (Company of Heroes has no broken state) | Breaking stops meaning much; "push the broken squad back in" becomes a tactic |

**Recommended default: B**, until the PO decides after a playtest. Why: the frustration in A comes from
a unit ignoring the player with no visible reason; B keeps the consequence (the squad is out of the
fight until it rallies) and removes the helplessness. C makes suppression's top state toothless.
Changing to A or C later is a small change in one filter.

Rule B exactly (step 1 of the tick, for a broken squad Q):
- On breaking (`combat.md` §4.4) Q also stores `runFrom` = the `lastThreat` it fell back from
  (`hasRunFrom = false` if it had none), sets `fallingBack = true`, pace fast, and clears its focus. The
  automatic fall-back is the §6 run: a broken squad now runs at 2.4 m/s, not 1.6 (it already ignored
  `speed_mult`).
- `FallBack`: accepted (§6 recomputes from the current centroid; while broken it uses `runFrom` as the
  threat if set).
- `Move` to D: accepted if `!hasRunFrom` or `|D − runFrom|² ≥ |centroid − runFrom|²`. It becomes a run:
  `pace = fast` whatever the command said, `fallingBack = true`, formation as ordered. Otherwise dropped.
- `SetFireMode`: accepted and stored; it has no effect until the rally (broken squads never fire).
- `Stop`, `Engage`, `Face`, `Smoke` (`combat.md` §6.3): dropped.
- On rallying (built rule: stops where it is) `fallingBack = false`, `hasRunFrom = false`.

As built (#121), three consequences worth knowing:
- **The filter runs before the garrison and transport order tables** (step 1 of §7; `transport.md` §10
  step 1). So a broken squad that is `Boarding` or `Aboard` (`transport.md` §4.3), or a broken garrison
  (`Entering` or `Garrisoned`, `buildings.md` §6.4), given `Stop` gets `OrderDropped`, where an unbroken
  one gets "no effect, no event". A `Move` it lets through then goes to those tables as a run (pace fast).
- **A `Move` accepted while broken sets `Squad::pace = Fast`**, so the pace stays fast after the rally
  until the next `Move` sets it. The break's own run does not touch `Squad::pace`: a broken squad moves by
  the fast pace rule whatever `pace` says (`World::paceRule()`), and after a rally with no new order it is
  back on the pace it had.
- The orders that refuse a broken squad themselves (`Garrison`, `Mount`, `Breach`, `Smoke`, `FireMission`)
  are not in the filter; their own checks drop them with the same `OrderDropped`.

Unreal shows a broken squad with a clear marker and shows each `OrderDropped` at the squad (§9 U2).

## 7. Order of a tick (adds to `combat.md` §5)
1. **Commands.** Ownership check (built: other players' squads are ignored silently). Then the broken
   filter (§6.2, built, #121), then validity (Engage target, Face point, wheeled Face), each refusal emitting
   `OrderDropped`. A command with an out-of-range enum value (pace, fire mode, type) is ignored silently,
   like an unknown unit type. A `Move` point that cannot be used is refused before any other rule sees the
   order, and a `SpawnSquad` with a centre that is not finite is ignored: "Move and spawn points" below.
2. Spotting (uses `posture_mult`, §3 rule 2).
3. Cooldowns.
4. **Targets** with §4.1 and §4.3; then focus cleanup; then **halt on contact** (§3 rule 4).
5. Shots; record `lastShotSquad`.
6. Apply. 7. Decay, states, broken/rallied.
8. Movement with the pace speed (§3 rule 1) and fall-back's speed exemption.

New sim state, all in `World::stateHash()`: per squad `pace`, `fireMode`, `focusSquad`, `fallingBack`,
and (with §6.2) `runFrom` + `hasRunFrom`; per soldier `lastShotSquad`. Adding them to the hash changes
the reference hashes once, in the first sim PR; with no new commands sent, behaviour is unchanged
(defaults: normal, fire at will, no focus).

### Move and spawn points (built, #95 / PR #513)
Commands are the sim's boundary (player, AI, replay file, later the network), so the sim checks a `Move`
point itself; Unreal's own filter is not relied on. As built in `World::apply`, a `Move` is checked in this
order, before any other rule acts on it:
1. the squad index exists and the squad is the sender's: else ignored silently;
2. `pace` is in range: else ignored silently;
3. the point is **usable**: else the order is refused and the squad is left exactly as it was.

| `Move` point | Result |
| --- | --- |
| x or y not finite (NaN, ±inf) | refused |
| finite, but its squared distance from the squad's leader is not finite (`Scalar` is a 32-bit float, so a point more than about 1.8 × 10¹⁹ m away, e.g. x = 3e30) | refused |
| finite and off the map, on a grid | accepted: clamped into the edge cell centres, each coordinate into [1 m, map size − 1 m] (`formations.md` §10.1 rule 1) |
| any other finite point; any finite point without a grid | accepted unchanged |

- **Refused** = `OrderDropped` (`order = Move`) when the squad has a living member; silent when it has none
  (no one to show it at, as §5). Either way nothing changes: pace, formation, destination and
  `fallingBack` are kept, a fire mission goes on, no breach is cancelled (`engineers.md` §4.1), no dismount
  (`transport.md` §4.3) or building exit (`buildings.md` §6.4) starts, and a mount or garrison approach
  goes on. The check runs before those rules so that none of them sees the bad order.
- **The leader** in row 2 is the squad's leader while he lives, else its first living member in member
  order (the man `Move` would make leader). A squad with no living member has no leader: only row 1 applies.
- **Why row 2:** a move turns the formation toward the point *before* the point is clamped; at that
  distance the length is infinite and the direction would be (0, 0), which would become the squad's
  heading. `Face` refuses on the same test (§5).
- **Why the clamp stays** (lead ruling on #95): a group move spreads its squads' points round the click,
  so a click near an edge gives some squads a point off the map; the AI's goals and the fall-back point
  rely on it too. Refusing would drop part of a group move at the map edge.
- Examples on a 512 m map. A squad walking careful in line to (100, 130) gets `Move (NaN, 50)`, fast, in
  column: `OrderDropped`, and it goes on to (100, 130), careful, in line. A squad at (101, 101):
  `Move (−50, 100)` → destination (1, 100); `Move (100, −0.5)` → (100, 1); `Move (600, 700)` → (511, 511);
  `Move (100, 512)` → (100, 511); `Move (−1e9, 100)` → (1, 100); none of these five is dropped.
- **`SpawnSquad`:** a centre with x or y not finite is ignored silently (no squad, no event; a later spawn
  in the same tick gets the squad index it would have had without it). A finite centre off the map is not
  checked: only scenario and map loaders send spawns today.

### Command layout (sim)
```
enum class MovePace : std::uint8_t { Normal = 0, Fast = 1, Careful = 2 };            // append only
enum class FireMode : std::uint8_t { FireAtWill = 0, ReturnFire = 1, HoldFire = 2 }; // append only
enum class CommandType : std::uint8_t {
    SpawnSquad = 0, Move = 1, Stop = 2,          // built
    SetFireMode = 3, Engage = 4,                  // built (#119)
    Face = 5, FallBack = 6,                       // built (#120)
    FireMission = 7,                              // indirect-fire.md §3.1 (#180)
    Smoke = 8,                                    // combat.md §6.3 (#181)
    Garrison = 9,                                 // buildings.md §4 (#201)
    Mount = 10, Dismount = 11,                    // transport.md §4 (#324); Mount uses targetSquad + pace
    Breach = 12,                                  // engineers.md §4 (#326); uses target + pace
};
enum class Shell : std::uint8_t { HE = 0, Smoke = 1 };                         // append only (#181)
// new Command fields (defaults keep old replays identical):
MovePace pace = MovePace::Normal;      // Move only
FireMode fireMode = FireMode::FireAtWill; // SetFireMode only
std::uint32_t targetSquad = UINT32_MAX;   // Engage only (kNoSquad)
Shell shell = Shell::HE;                  // FireMission only (combat.md §6.5)
Vec2 finalHeading{};                      // Move only (§5.1, #910): (0, 0) = none; appended, snapshot v27
// Face and Smoke use the existing `target`; FallBack uses no fields.
```

## 8. Not in M1
- **Queued orders (Shift + right click): no.** It needs a per-squad order list in sim state, rules for
  what each queued order does on arrival, and UI to draw and edit the queue. Squads are few and maps
  small in the grey-box; queueing is a later issue once playtests ask for it. Shift + right click is a
  plain move until then.
- Fatigue (fast would tire); stance chosen by the player (prone/crouch); facing arcs (since designed:
  `arcs.md`, #912; armour facing built, `vehicles.md` §8.2);
  class-based target priority; attack-move; grenades (smoke: `combat.md` §6, #181); vehicle crew orders; area fire
  at a point with direct-fire weapons (suppressive fire rules). Indirect fire at a point is `FireMission`
  (`indirect-fire.md`, #180).

## 9. Build order
Sim (each with its T-ORD tests, all `role:sim`):
1. **#118 S1: paces** (built, PR #169). `MovePace` on `Command` and `Squad`, `orders` block loaded from `combat_rules.json`
   (`speed_mult`, `posture_mult`, `fire_on_move`, `halt_on_contact`), §3 rules 1–4. Tests T-ORD-1 to 4.
   Needs #83 (built). Hashes change.
2. **#119 S2: fire control** (built, PR #176). `SetFireMode`, `Engage`, `lastShotSquad`, `OrderDropped` event, §4. Tests
   T-ORD-5 to 7. After S1 (same files).
3. **#120 S3: face and fall back** (built, PR #193). `Face`, `FallBack`, `fallingBack`, §5 and §6 (threat rules 2 and 3; rule 1
   came with #121, S4). Tests T-ORD-8, 9. After S2.
4. **#121 S4: broken and orders** (built, PR #569), §6.2 rule B, fall-back threat rule 1. Test T-ORD-10.

Unreal (`role:unreal`); how each of these looks on screen (card, order bar, cursor, lines, flashes) is
specified in `hud.md` §5–7 (#135):
- **#122 U1** (after S1 + S2): pace inputs, Engage on right click at an enemy, fire mode keys, settings and
  `Validate()`; HUD: per selected squad a short tag (`FAST`, `CAREFUL`, `HOLD`, `RETURN`), a red line from
  the squad to its focus squad.
- **#123 U2** (after S3 and S4, both built): Face (V) and Fall back (R); a broken marker; an `OrderDropped`
  red flash at the squad's leader.

No validator change: the schema covers `orders` (required keys, ranges, booleans), and
`validate.py` already checks `combat_rules.json` against it.

## 10. Tests the sim must pass (T-ORD)
Open 256 × 256 grid (512 m) unless stated; "soldier" = a rifle (`rifle_556`, range 400 m, 60 rpm)
infantry soldier with 1,000 hp, so hits do not matter. Ticks allow ± 1 for float accumulation.

- **T-ORD-1 (pace speed):** a one-soldier squad at (10, 50) m ordered to (110, 50) m. The move ends
  (`moving` false) after **1,247** movement ticks at normal, **832** at fast, **2,494** at careful. A
  tracked MBT ordered 300 m: its speed never exceeds `maxSpeed × 0.5` at careful, and never exceeds
  `maxSpeed` at fast (same top speed as normal).
- **T-ORD-2 (being seen):** observer soldier O (unarmed) at (0, 0) m; enemy soldier T (unarmed) walks north
  from (300, 0) to (300, 100) m. Careful: T is never spotted in 200 ticks (R = 240 < 300). Normal: spotted
  at tick 5. Fast from (450, 0) to (450, 100): spotted at tick 5 (R = 480); normal on that path: never
  (R = 400 < 450).
- **T-ORD-3 (fast holds fire):** soldier A at (0, 0) m; enemy unarmed soldier B stationary at (0, 100) m
  (spotted by A's side throughout: R = 240 ≥ 224). A moves fast to (200, 0): no `Shot` by A while
  moving; A's first `Shot` is on the tick after the move ends. Same at normal pace: A shoots during the move.
- **T-ORD-4 (careful halts):** soldier A at (0, 0) m ordered careful to (200, 0) m toward stationary enemy
  unarmed soldier B at (300, 0). A halts (`moving` false, position then constant for 100 ticks) at a distance
  from B between **239.75 and 240.01 m** (B is spotted at R = 240 on a multiple-of-5 tick; A moves 0.2 m
  between spotting ticks; the 0.01 allows the float tie at exactly 240 m). With A on hold fire: same halt, no `Shot`. At normal pace: A does not halt and
  reaches (200, 0).
- **T-ORD-5 (hold fire):** squads A and B, 4 soldiers each, 150 m apart, enemies. A on hold fire from
  tick 0: no `Shot` from A in 400 ticks; B fires.
- **T-ORD-6 (return fire):** as T-ORD-5, A on return fire, B on hold fire: no `Shot` in 200 ticks. At
  tick 200 B → fire at will: A's first `Shot` is after B's first, and every A `Shot` targets a B soldier
  whose `lastShotSquad` is A and whose last shot was ≤ 100 ticks before. At tick 400 B → hold fire: no
  A `Shot` after tick 520 (100 + one 20-tick cooldown). Add squad C on A's side 20 m from A; B engages C
  only: A never fires (return fire is per squad).
- **T-ORD-7 (engage):** soldier A at (0, 0) m; enemy one-soldier squads B at (100, 0) and C at (0, 200),
  both stationary and spotted. A shoots B (nearest). `Engage C` at tick 100: from A's next ready tick every
  A `Shot` targets C. Give C 1 hp: after C dies A shoots B again and its focus is none. `Engage` on A's own
  squad, on index 99, and on the dead C: `OrderDropped` each, state unchanged. `Engage` sets fire mode:
  A on hold fire, then `Engage B`, fires.
- **T-ORD-7b (a halt keeps the focus, §4.3 ruling; built in #119 as `orders: a contact halt keeps the focus`):** T-ORD-4's setup (A careful from (0, 0) to (200, 0),
  enemy B stationary at (300, 0)) plus an enemy one-soldier squad C stationary at (0, 500). `Engage C` at
  tick 0, then the careful `Move`. A halts on contact with B as in T-ORD-4; after the halt `focusSquad` is
  still C, and A shoots B (C, about 503 m away, is out of range). Then `Stop`: `focusSquad` is none.
- **T-ORD-8 (face):** 5-soldier line squad halted, leader at (100, 100) m, heading north. `Face (200, 100)`:
  heading becomes exactly (1, 0); the leader does not move (± 1e-4 m); within **250** ticks followers stand at
  (100, 95), (100, 105), (100, 90), (100, 110) (± 0.25 m) and `moving` is false. Why 250 (#192): the
  line's slots turn from (105, 100), (95, 100), (110, 100), (90, 100) to the four above, in slot order.
  Slot 3's man walks (110, 100) → (100, 90), 14.14 m; along the new heading (east) he is 10 m *ahead* of
  his slot the whole way, so he eases (`formations.md` §4.3: 0.75 × 1.6 m/s = 0.06 m a tick) and stops
  once within `arriveRadius` (0.25 m): `ceil((14.142 − 0.25) / 0.06)` = **232** ticks. Slot 4's man (10 m
  behind) hurries and is there first. 250 leaves margin; #105's proportional pace only shortens it. `Face` at a point 0.1 m from
  the leader: `OrderDropped`. A halted tracked MBT faced 90° to its right turns to within 1e-3 rad of the
  bearing in `ceil(90 / turn_rate_degs × 20)` ticks (+ 1) and moves less than 0.05 m. A wheeled vehicle:
  `OrderDropped`, heading unchanged (once `arcs.md` is built: only a wheeled vehicle not listed in
  `arcs.turrets`; a listed one is `arcs.md` T-ARC-2).
- **T-ORD-9 (fall back):** 4-soldier squad A, centroid (100, 100) m, heading north, fire at will; enemy unarmed
  soldier spotted at (100, 200). `FallBack`: destination (100, 50), pace fast, no A `Shot` while falling
  back, `fallingBack` false on arrival and A shoots again the tick after. With no enemy spotted: same
  destination (−heading). Then `FallBack` again mid-run recomputes from the current centroid. `Stop` mid-run:
  halts and `fallingBack` false.
- **T-ORD-10 (broken, rule B; with #85):** T-SUP-3's squad (4 soldiers, values 85, `lastThreat` 100 m
  east, broken on the first tick). `Move` to 100 m west: accepted, pace fast, still no `Shot`. `Move` to
  30 m east of the centroid: `OrderDropped`, destination unchanged. `Stop`, `Engage`, `Face`: `OrderDropped`
  each. `SetFireMode HoldFire`: accepted; after the rally the squad fires no `Shot` with a target in range.
  Every member is pinned, yet the leader moves 0.12 m a tick (2.4 m/s) while the squad runs.
- **T-ORD-11 (ownership, replay):** every new command for another player's squad does nothing and emits
  no `OrderDropped`; a command with `pace = 7` or `fireMode = 9` is ignored. A replay using every command
  type gives the same hash run twice and on Linux and Windows (CI cross-platform check).
- **T-ORD-12 (Move and spawn points, §7; built in PR #513, `simcore/tests/test_orders.cpp`):** a 4-soldier
  squad walking careful in line from (100, 100) to (100, 130), with and without a grid, gets `Move` (fast, column) to (NaN, 50), (50, NaN),
  (+inf, 50), (50, −inf), (NaN, NaN): one `OrderDropped` each, pace, formation and destination kept, state
  hash equal to a twin that got no second order, then and once both have arrived. For (3e30, 50) and (50, −3e30):
  one `OrderDropped`, the heading still has length 1, state hash equal to the twin's after the step. The five clamp examples of §7: no `OrderDropped`, no
  `MoveFailed`, destination as listed. (NaN, 50) to a squad with no living member, to another player's
  squad, or with `pace = 7`: no event. `SpawnSquad` at (NaN, 50) or (50, +inf), with and without a unit
  type: no squad; a good spawn after it becomes squad 0.
