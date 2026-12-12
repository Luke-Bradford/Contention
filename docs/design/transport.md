# Infantry transport: mount, ride, dismount (v1: #324 designed, not built)

*APCs and IFVs carry infantry. A squad walks to its carrier and boards (`Mount`), rides hidden and
unhurt while the carrier lives, and gets out at the ramp (`Dismount`, or any move order). A carrier
killed with men aboard kills some of them; the rest bail out. The opponent AI rides its line squads to
the stage line. Background and sources: `docs/research/33-infantry-transport.md`. Builds on the garrison
rules (`buildings.md` §4–§12): the same shape of order, step, stored order and refusals, with a carrier
in place of a building. Numbers: `data/combat_rules.json` → `transport` and `ai.levels.*` (§2; in the
data since #399, read by the sim from #400/#401, §18).*

Design aim: **the carrier is the race and the risk.** Riding gets a squad to the stage line in a third of
the time and keeps it safe from small arms on the way; a carrier that drives into a rocket team's range
can cost the whole squad. **Fun first:** one squad per carrier, whole; the player chooses where to get out
(real mechanised infantry get out 200–400 m short of the objective, research §2; the AI does). Realism
lives in the ramp (men only get in and out of a stopped carrier, one at a time) and in the cost of a hit.

## 1. Terms
| Term | Meaning |
| --- | --- |
| tick | 1/20 s; "N s" in data means `round(N × 20)` ticks |
| carrier | a living one-soldier squad whose unit has `seats > 0` (§3). "Carrier c" means both the squad and its one soldier |
| seats(c) | `transport.seats[unit id of c]`; 0 for every unit not listed |
| passenger | a soldier with `aboard ≠ none`: he is inside carrier `aboard` |
| aboard(c) | the living passengers of c |
| rider | a squad whose every living member is infantry or engineer class (`unit_classes` with `uses_cover: true` and `air: false`), or a generic squad. Only riders may mount |
| mount state | per squad: `None`, `Approaching` (order accepted, nobody aboard yet), `Boarding` (some aboard, some outside), `Aboard` (every living member aboard), `Dismounting` (some aboard, leaving) |
| h(c) | the carrier's hull heading (unit vector, built, `vehicles.md` §1) |
| ramp point R(c) | `pos(c) − h(c) × ramp_offset_m` if that point is inside the grid and its cell is passable on foot, not a building cell and has no feature; else `pos(c)` (open plain, no grid: always the first). Recomputed whenever used, from this tick's position and heading |
| stopped | `abs(speed(c)) ≤ ramp_max_speed_mps`: by the size of the speed, which is negative while a vehicle reverses (`vehicles.md` §9.6, #162), so a carrier backing up at 2 m/s is not stopped. An immobilised carrier is always stopped |
| leader | as built (`formations.md`): member 0 if alive, else the lowest living member index |

## 2. Data: `combat_rules.json` → `transport` (added by #399)
| Key | Value | Meaning |
| --- | --- | --- |
| `seats` | object, unit id → integer (§3) | passengers each carrier type takes; unit ids not listed have 0 |
| `ramp_offset_m` | 4.0 | the ramp point is this far behind the hull centre (an 8x8 or a tracked IFV is 7–8 m long) |
| `board_radius_m` | 3.0 | a man this close to the ramp point can get in |
| `ramp_max_speed_mps` | 0.5 | nobody gets in or out above this speed |
| `ramp_s` | 1.0 | after a dismount starts, the first man is out no earlier than this (the ramp drops): 20 ticks |
| `interval_s` | 0.5 | one man through the ramp per this many seconds, per carrier, in or out (10 ticks), as the garrison door |

And three keys in every level of `ai.levels` (§12):

| Key | `normal` | Meaning |
| --- | --- | --- |
| `ride_max_m` | 150.0 | the AI pairs a line squad with a carrier only if its centroid is within this of the carrier. **0 turns AI riding off** |
| `ride_min_m` | 200.0 | …and only if the squad's stage goal is at least this far from its centroid (a short walk is not worth the ride: walking to the carrier, boarding and the ramp cost about 60 s, §14.3) |
| `ride_wait_s` | 90.0 | a paired squad that has not started boarding this long after pairing is released. 90, not 30 (#455): the walk to the carrier at `ride_max_m` (150 m at the fast 2.4 m/s ≈ 63 s) plus formation start-up, turning and the path request (on map 01 squads covered only 30–70 m in the first 30 s); at 30 no ADC squad ever boarded |

The block joins `DataTables::contentHash()` when the sim reads it (§11).

## 3. Seats
One rider squad of the carrier's own faction fits whole: `seats = max(real passengers, the faction's
largest rider squad)` (§1; today that is the rifle squad in every faction). Where that is more than the
real vehicle, the row says so (**fun first**: a squad split over two carriers would need half-squad
orders the game does not have; research §1).

| Unit | Name | Real class (passengers) | seats | Bent? |
| --- | --- | --- | --- | --- |
| `adc_apc` | Bulwark | 8x8 infantry carrier (9) | **9** | no |
| `adc_ifv` | Warden | tracked IFV (6–7) | **9** | +2: ADC's rifle squad is 9 |
| `edp_apc` | Sevrin | 8x8 APC (7) | **8** | +1: EDP's squad is 8 |
| `edp_ifv` | Drovna | tracked IFV (7) | **8** | +1 |
| `psa_apc` | Type 33 | 8x8 APC (8–9) | **9** | to 9 (PSA squad 9) |
| `psa_ifv` | Type 34 | 8x8 IFV (7–8) | **9** | +1–2 |
| `scu_apc` | Jatoba | 6x6 APC (8) | **8** | no |
| `scu_ifv` | Aroeira | 8x8 IFV (8) | **8** | no |
| `dsa_apc` | Hamada | 8x8 APC (8) | **8** | no |
| `dsa_ifv` | Barchan | tracked IFV (7) | **7** | no (DSA section 7) |
| `iof_apc` | Mannar | 8x8 APC (8) | **8** | no |
| `iof_ifv` | Nicobar | tracked IFV (7) | **8** | +1 |

Not carriers in v1 (0 seats): LTVs, trucks (logistics, EW), the IOF command post `iof_company_hq` (class
`apc`, but a command post), MBTs, assault guns, tank destroyers, artillery, AA. Several squads may share a
carrier while their living men fit (an MG team and an AT team, 6 of 9).

## 4. The orders
### 4.1 `Mount` (rider squad s, carrier c)
- **Command:** `CommandType::Mount = 10` (append only). Uses the existing `targetSquad` (= c) and `pace`
  (as `Move`, `orders.md` §3; default normal).
- **Refused at the command step** (`OrderDropped` (s, Mount)), in this order:
  1. c is not a squad, has no living member, is owned by another player, or `seats(c) = 0`;
  2. s is not a rider (a vehicle squad, or a mixed one; mixed squads do not exist);
  3. s's living members > `seats(c)` (it could never fit; this is the player's own knowledge);
  4. s is broken;
  5. s is already `Approaching`, `Boarding` or `Aboard` c.
  Room taken by other squads is **not** checked here; it is checked at the ramp (§5.2), as the garrison
  door does.
- **Accepted:**
  - s in state `None` (or `Approaching` another carrier), and no member inside a building: a garrison
    `Approaching` is cancelled first, as a `Move` cancels it (built); s's cover cells are cleared
    (`formations.md` §11.5) and it gets a normal move to R(c) with the command's pace, through the
    pathfinder. State `Approaching`, carrier c. If that path fails (`MoveFailed`), the mount is cancelled:
    `OrderDropped` (s, Mount), state `None`, it halts as a `Stop`; the same for §5.3's re-walk.
  - s with a member inside a building (garrison state `Entering`, `Garrisoned` or `Exiting`): it exits
    (`buildings.md` §10) with the Mount as its stored order; the approach starts on the tick the last man
    is out (as a stored `Garrison`, `buildings.md` §10.2), from the centroid then.
  - s `Boarding`, `Aboard` or `Dismounting` another carrier: it dismounts (§7) with the Mount as its
    stored order; the approach starts on the tick the last man is out.

### 4.2 `Dismount` (squad s)
- **Command:** `CommandType::Dismount = 11` (append only). No fields.
- **s is a carrier:** every squad whose mount carrier is s, in squad index order: `Approaching` → mount
  cancelled (state `None`, carrier none), it halts (take cover, `formations.md` §11.2 rule 2, as a
  `Stop`); `Boarding` or `Aboard` → it dismounts (§7) with stored order `Stop`; `Dismounting` → its
  stored order becomes `Stop`. If there was no such squad: `OrderDropped` (s, Dismount).
- **s is a rider:** `Approaching` → mount cancelled, it halts; `Boarding` or `Aboard` → it dismounts
  with stored order `Stop`; `Dismounting` → stored order `Stop`; `None` → `OrderDropped` (s, Dismount).
- **Every dismount that starts (§7.1) also halts the carrier** (§7.1 rule 1): "let us out" stops the
  driver.

### 4.3 Other orders to a squad with a mount state (`orders.md` §2)
| Order | `Approaching` | `Boarding` / `Aboard` | `Dismounting` |
| --- | --- | --- | --- |
| `Move`, `FallBack` | mount cancelled (state `None`); the order runs as built | dismount (§7) with it as the stored order | stored order replaced |
| `Garrison` | mount cancelled; the order runs as built | dismount with it stored; the approach to the building starts when the last man is out | stored order replaced |
| `Mount` (other carrier) | §4.1 | §4.1 (dismount, Mount stored) | stored order replaced |
| `Stop` | mount cancelled; halts | no effect, no event (broken: `OrderDropped`, below) | stored order `Stop` (broken: `OrderDropped`) |
| `SetFireMode` | as built | accepted and stored (passengers never fire) | as built |
| `Engage`, `Face`, `Smoke`, `FireMission` | as built (`Face` turns the walking formation) | `OrderDropped` | `OrderDropped` |

A **broken** squad's orders meet the broken filter (`orders.md` §6.2, built in #121) before this table
(§10 step 1): `Stop`, `Engage`, `Face` and a `Move` toward the threat get `OrderDropped`; a `Move` it lets
through arrives here as a run (pace fast); `FallBack`, `SetFireMode` and `Dismount` pass unchanged.

Orders to the **carrier** are unchanged: it moves, faces, fires, smokes as built with men aboard. A `Move`
to a carrier while a squad is `Dismounting` from it simply drives off: men still aboard ride along and
the dismount continues when it is next stopped (§7.2). `Mount` sent to a vehicle squad is refused (§4.1
rule 2); `Garrison` from a vehicle squad stays refused (`buildings.md` §4 rule 3).

## 5. Getting in
### 5.1 The ramp step for boarding (each tick, step 8c, §10)
For each squad s in squad index order with state `Approaching` or `Boarding` (carrier c), for each living
member m **not aboard**, in member order:
- if c has no living member: s's mount is cancelled (`OrderDropped` (s, Mount), state `None`, it halts as a
  `Stop`); stop with this squad. (A carrier killed this tick with men aboard was already handled, §8.)
- if `distance(m, R(c)) ≤ board_radius_m`, c is stopped, and `tick ≥ c.nextRampTick`:
  - if the state is `Approaching`, first run the **first-boarding check** (§5.2); if it fails, stop here;
  - m **boards**: `aboard = c`, his position and goal = `pos(c)`, his cover cell is cleared, target
    cleared; `c.nextRampTick = tick + round(interval_s × 20)` (10).
- After the loop: if every living member is aboard, state `Aboard` and emit `Mounted` (s, c).

At most one man boards per carrier per tick, one every 10 ticks, whatever the number of squads.

### 5.2 First-boarding check
Refuse (`OrderDropped` (s, Mount), state `None`, s **halts** as a `Stop`) if
`|aboard(c)| + waiting(c) + n > seats(c)`, where n = s's living members and waiting(c) = the living
members **not aboard** of the *other* squads that are `Boarding` c (they have claimed seats;
`Approaching` squads have not).

Otherwise: state `Boarding`; s's move ends (`moving` = false, **not a halt**: nobody takes cover); every
living member still outside walks to R(c) as a cover seeker walks (`formations.md` §11.4), and stragglers
use the garrison's breadcrumb rule with R(c) in place of the door (`buildings.md` §5.2, #257). Their goal is
R(c) **of this tick**: if the carrier drives off they follow it, and board when it stops again.

### 5.3 A carrier that moved
While s is `Approaching` and has finished its move (`moving` false, no path pending) with no living
member within `board_radius_m` of R(c), it gets a new normal move to R(c) (path request, same pace) at
that tick's ramp step. So a squad walking to a carrier the player then drove away walks on to where the
carrier stopped; at most one re-walk per arrival, so no churn while the carrier drives.

## 6. Aboard
A passenger:
- **Position** = `pos(c)`, set when he boards and again at the end of movement every tick (step 8b,
  after the carrier has moved). His goal = his position. The movement and formation steps skip him;
  centroid, capture and range use this position (and every rule below makes those moot).
- **Is never spotted and never spots** (`combat.md` §2): spotting skips him as observer and as target, so
  `spottedBy(P, i)` is false for every P. The carrier spots for itself, as built.
- **Never fires and is never a target:** cooldowns, target picks and shots skip him (`combat.md` §5 steps
  3–5); `Engage` on his squad from an enemy is a valid order (the squad is not dead) that finds no target
  while everyone is aboard.
- **Is never hit or suppressed by anything:** blasts (`indirect-fire.md` §5, direct HE), near misses,
  fired-at suppression and casualty points skip him. His suppression decays as built (`quiet_s`, decay,
  rally), so a squad that boards shaken gets off rested.
- **Is not present on a point** (`scenarios.md` §3.1 rule 6, added). He is alive: a side with men aboard
  is not annihilated (`scenarios.md` §5).
- Is not a cover seeker and holds no slot (a squad is never in a building and a carrier at once).

**The carrier with passengers** moves, turns, fires and is shot at exactly as built: no speed or turn
penalty, no extra target value (**fun first**; real weight changes are small). The enemy cannot tell a full
carrier from an empty one (fog of war: passengers are never spotted; the HUD shows the seats count only for
your own carriers, §13).

**Hits that do not kill the carrier do not hurt the passengers** (research §4; **fun first:** a hit carrier
is the warning, a dead one is the cost). Shaken, immobilised or disarmed changes nothing for them;
immobilised still lets them out (always stopped).

## 7. Getting out
### 7.1 Starting a dismount
When a dismount starts (`Dismount`, or an order of §4.3) for squad s on carrier c:
1. c is halted with the built halt that halt-on-contact uses (`stopSquad`: the move ends and the mover
   brakes), not the player's `Stop`: its focus (`Engage`), fire mode and target are kept. An immobilised
   carrier is already stopped.
2. State `Dismounting`; **stored order** = the order (Move with its pace, target and formation, FallBack,
   Garrison with its target and pace, Mount with its carrier and pace, or Stop).
3. `c.nextRampTick = max(c.nextRampTick, tick + round(ramp_s × 20))`: the ramp drops (20 ticks).
4. Members outside (a `Boarding` squad's stragglers) stop walking to R(c) and hold where they are.

### 7.2 The ramp step for dismounting (each tick, step 8c, before boarding, §10)
For each `Dismounting` squad s in squad index order, if c is alive, stopped, `tick ≥ c.nextRampTick` and
a living member of s is aboard: the next man out is the **leader** if he is aboard, else the lowest member
index aboard. `aboard = none`, he is placed at R(c) (his goal too), `c.nextRampTick = tick + 10`. He walks
from the next tick. One man per carrier per tick: with two squads dismounting, the lower index empties first.

**The stored order starts** on the first tick the leader is outside (at once if he already was), given to
the squad as if just commanded (the broken filter does not run again). Men still aboard are skipped by
movement and formation until they are out; each then follows as a normal formation member. **A stored
`Garrison` or `Mount` waits** for the last man (one mount state, one garrison state per squad): the approach
starts on the tick the last man is out, after `Dismounted`; until then the men already out hold at R(c).

**Replacing the stored order** (an order of §4.3, or a break, §9) while `Dismounting`: if the leader is
already out, the new order starts at once (as the garrison's exit does, `buildings.md` §10.1–10.2; a new
`Garrison` or `Mount` still waits for the last man); otherwise it waits for the leader as above.

When no living member is aboard: state `None`, carrier none, emit `Dismounted` (s, c). If the stored order
was `Stop`, s halts now (take cover, `formations.md` §11.2 rule 2; Q by the built threat guess, §11.3).

A carrier that drives again during a dismount (a new `Move` to it): men aboard stay aboard and ride; the
step resumes when it is stopped again (no new ramp delay).

### 7.3 Under fire
Men still aboard are untouchable (§6); men already out are ordinary soldiers in the open. A 9-man squad
needs 1 s for the ramp plus 4 s: getting out under an MG is costly, so get out behind cover.

## 8. The carrier killed with men aboard
In the apply step (`vehicles.md` §8.5, `combat.md` §5 step 6), in the branch where armoured target c
**dies** (fate `knocked_out` or `brewed_up`), right after its `Kill` and `VehicleDamaged` events and before
casualty points are given out:
1. `p = vehicle_damage.bail_survive[fate]` (knocked_out **0.75**, brewed_up **0.25**; the crew's numbers,
   `vehicles.md` §8.6). For each passenger of c **in soldier index order**: draw `rng.chance(p)`.
   - Fail: hp = 0, `aboard = none`, emit `Kill` (killer = c's `lastHitBy`, read before it is reset;
     weapon = that shooter's weapon, as built), and he joins this tick's deaths.
   - Success: `aboard = none`, placed at R(c) (c's position and heading at the start of the apply step,
     which movement has not changed yet). If c has a killer, his `lastThreat` = the killer's position (so
     a break in step 7 runs away from the killer, not from a threat remembered from before he boarded).
   One draw per living passenger, so the stream depends only on how many rode. A carrier with nobody
   aboard draws nothing (runs without passengers keep their RNG stream).
2. For each squad s with mount carrier c, in squad index order: emit `PassengersHit` (c, s, killed,
   survived) if it had men aboard; then state `None`, carrier none. If s has living members:
   - it had men aboard: it receives a `FallBack` exactly as `orders.md` §6, with threat point = the
     killer's position now (no killer: §6's own threat rules), like the crew (`vehicles.md` §8.6). Members
     who were walking to the ramp fall back with them;
   - nobody aboard (`Approaching`, or `Boarding` with every boarded man dead): `OrderDropped` (s,
     Mount), it halts as a `Stop`.
3. Casualty points then go out as built (`combat.md` §4.1 item 3): every passenger death and the carrier's
   own death are deaths at `pos(c)`, so each survivor (now not aboard, suppressible, within 15 m) gains 10
   per death. A knocked-out Bulwark with 9 aboard: about 2 dead, survivors at ≈ 30 (suppressed). Brewed up:
   about 7 dead, survivors at ≈ 80 (`broken.enter_mean` 80: the squad usually breaks). **That is the
   lesson:** don't drive a full carrier into rocket range.
4. Crew bail-out (`vehicles.md` §8.6, #150, after the apply loop) is unchanged and independent; its draws
   come after the passengers' (the passengers draw inside the loop).

**Not hit, not killed:** a carrier with men aboard that becomes immobilised, disarmed or shaken keeps them
(§6).

## 9. Broken squads and garrisons
- **Mount while broken:** refused (§4.1 rule 4). `Dismount` to a broken squad is always accepted.
- **Breaking while `Approaching`:** the mount is cancelled first (state `None`, carrier none), then the
  break runs as built: a run away from `lastThreat` if it has one, else it goes to ground where it is.
- **Breaking while `Boarding`:** the built fall-back run is **not started** (`runFrom` / `hasRunFrom` are
  stored as built, `fallingBack` stays false); the boarding continues (the ramp step does not look at
  broken; stragglers keep walking to the ramp) and the squad rallies aboard (§6: no suppression gained, decay
  as built). Why: the carrier, a few metres away, is better shelter than open ground 50 m back; a garrison
  differs because its door men must run back out through the fire.
- **Breaking while `Aboard`:** cannot happen (no suppression aboard). A squad that boarded broken (it broke
  while `Boarding`) stays broken until it rallies aboard; a `Dismount`, `FallBack` or `Move` then works by
  §4, a `Move` only if the broken filter lets it through (§4.3, below the table).
- **Rallying while `Boarding` or `Aboard`:** only the broken state ends (`fallingBack` false, `hasRunFrom`
  false, as built); the built rally halt (`stopSquad`, take cover) is **skipped**, so stragglers keep
  walking to the ramp and passengers stay aboard.
- **Rallying while `Dismounting`** (`buildings.md` §9 "Rallying during the exit", with the carrier for the
  building): the exit finishes, the stored fall-back becomes `Stop`; if the leader is already out and
  running, the squad halts as a rally does.
- **Breaking while `Dismounting`** (men outside were hit): the stored order becomes the fall-back computed
  as built at the break (centroid of all living members, passengers at `pos(c)`); the men aboard keep coming
  out, as a breaking garrison does (`buildings.md` §9).
- **Garrisons:** a squad is in a building or in a carrier, never both. Mount from a building: exit first
  (§4.1); Garrison from a carrier: dismount first (§4.3). Vehicles never garrison (built).

## 10. Order of a tick (adds to `buildings.md` §11)
1. Commands: broken filter, then validity, including `Mount`, `Dismount` and §4.3's table; dismounts start
   (§7.1), carriers halted.
2. Spotting (passengers skipped). 3. Cooldowns (passengers skipped).
4. Targets (passengers neither shooters nor targets). 5. Shots, impacts (passengers never hit), launches.
6. Apply: deaths, **passengers of a dying carrier (§8)**, casualty points, then crew bail-out.
7. Decay, states, broken/rallied (passengers decay only).
8. Movement (passengers skipped), then:
   a. garrison exits, entries, reslots (`buildings.md` §11 8a–c, unchanged);
   b. **passenger positions** = their carrier's position;
   c. **ramp step**: dismounts (§7.2), then boardings (§5.1), then §5.3's re-walks, squads in index order.

## 11. New state, events, read API, hash
- **Per soldier:** `aboard` (carrier squad index, or none).
- **Per squad:** `mountState`, `mountCarrier`, stored order (type, target, pace, formation, carrier squad),
  and for carriers `nextRampTick`. The approach path of `Boarding` stragglers reuses the garrison's kept
  path field (a squad is never `Entering` and `Boarding` at once).
- All in `World::stateHash()` and in snapshots (`saveSnapshot`/load, version **4**). The `transport` block
  joins `DataTables::contentHash()`.
- **Events** (output only, never read by the sim, not hashed): `Mounted` (squad, carrier), `Dismounted`
  (squad, carrier), `PassengersHit` (carrier, squad, killed, survived); refusals reuse `OrderDropped`
  (squad, Mount / Dismount).
- **RNG:** only §8's passenger draws. Boarding, riding and dismounting draw nothing.
- **Read API for Unreal** (const): `carrierSeats(s)`, `carrierPassengers(s)` (count aboard),
  `squadMount(s)` ({state, carrier}), `soldierAboard(i)` (optional carrier squad).
- **Hashes:** this design PR changes none (docs only). The sim PR moves every `--data` hash (new hash
  inputs: content hash, new state) and must show with an ablation that runs without `Mount` commands change
  only through those inputs: a build with the new fields left out of `stateHash()` and the block left out
  of the content hash gives every reference run's `main` hash (pathbench never moves; it has no World).
  The AI PR (§12) moves only the slice run: no other reference scenario has a carrier.

## 12. The opponent AI (adds to `opponent-ai.md` §5)
**What it does:** at the first think of an attack plan, each carrier picks up the nearest line squad that
has a long walk to its stage goal, drives it to the stage line (with the vehicle stand-off of §5.5), lets it
out, and from then on fights as an ordinary `Vehicle`. **One ride per carrier per match** (v1, fun first and
simple: the opening race is where riding matters; re-mounting for a second wave is §17).

Commander state per carrier squad (in `Commander::stateHash()`): `rider` (squad index or none),
`pairedAt` (tick), `rideDone` (bool).

**The ride step**, each think after §5.3's phase update and before tactics (§6), carriers in squad index
order:
1. **Release** (rider none, `rideDone` = true) when any holds: the carrier or the rider has no living
   member; the rider is spent or its job is not `Attack`; the rider's mount state is `None` and
   `now > pairedAt + reaction_ticks` (its Mount was refused or cancelled, or it has dismounted: the ride is
   over); the rider is still `Approaching` and `now − pairedAt ≥ round(ride_wait_s × 20)`.
2. **Pair** a carrier with no rider and not `rideDone` (job `Vehicle`, `seats > 0`, not immobilised, nobody
   aboard) while a plan exists in phase `Stage` and `ride_max_m > 0`. Candidates: riders (§1: so not a
   line squad that is a vehicle, such as `scu_raid_group`) that are line squads with job
   `Attack`, not spent, not broken, mean suppression below `suppression.states.pinned.enter` (60), mount
   state `None`, not another carrier's rider, `living ≤ seats`,
   `|centroid − pos(carrier)| ≤ ride_max_m`, and `|stage goal − centroid| ≥ ride_min_m`. The nearest wins
   (squared distance; ties lower index). `rider`, `pairedAt = now`; send `Mount` (rider → carrier, pace
   `fast`). If the carrier is moving (speed above `transport.ramp_max_speed_mps`), also send it `Stop`
   (#455): "no goal" only means no new order, and a carrier still driving its last `Move` would leave the
   squad chasing a ramp it cannot use.
3. **Ride:** for a carrier with a rider:
   - rider `Approaching` or `Boarding`: the carrier has **no goal** (it waits where it is);
   - rider `Aboard`: send `Dismount` to the carrier at the first think where any holds: (a) the carrier
     has arrived (`opponent-ai.md` §1) at its ride goal; (b) it is immobilised; (c)
     `knownFresh(pos(carrier), careful_within_m) > 0` (an enemy seen within 300 m: get out now); (d) there
     is no plan, or the phase is not `Stage`. Otherwise its **ride goal** = the rider's stage goal (§5.3),
     with the stand-off of §5.5 applied, sent as a `Move` per §4.3 (pace normal);
   - rider `Dismounting`: nothing.

**On release**, if the rider is `Boarding` or `Aboard`, send it `Dismount` (stored `Stop`), and forget its
`lastGoal` (§4.3) so R5's Move goes out once it is out. If it is still `Approaching`, send it `Stop` (which
cancels the mount, §4.3) and forget its `lastGoal` (#455): otherwise a released squad with no goal (spent,
no owned point) keeps its `Mount`, boards anyway, and the carrier sits with men aboard it no longer
expects.

**Changes to the other rules:**
- A carrier with a rider takes its goal from the ride step only: §5.5's `Vehicle` goal and its wait for the
  infantry do not apply to it. R3 (Engage, hold fire) and the dischargers (§7) still do: it fights on the way.
- A squad that is some carrier's `rider` (from the pairing think until its release) gets nothing from R4 or
  R5: its goal is the carrier, then the ride (otherwise R5's Move on the pairing think would run on the same
  tick as the Mount and cancel it, §4.3). R1 and R2 apply to it only while its mount state is `None` or
  `Approaching` (a squad pinned on the walk falls back; that cancels the Mount, §4.3, and step 1 releases
  it). A squad with mount state not `None` is not **arrived** (§1).
- After `Dismounted`, the squad is an ordinary `Attack` squad: R5 sends its Move to its stage goal or slot.

**Expected effect (reasoned, not measured: the mechanics are not built).** In the slice each carrier has
two or three line squads within 150 m at the start (§14.3). Whether it rides depends on the first plan: a stage goal
200 m short of the near point (farm or ridge) is often only 150–330 m from the start, so some of the four
pairs walk; a plan on the village rides. A rider reaches a stage goal 300 m away in about 80 s instead of
about 190 s (§14.3). Riders reaching the stage first set `firstArrival` earlier, so the walkers' regroup and
the vehicles' wait start sooner: the first assault comes earlier and with fewer squads on the line. This is
the race `slice.md` §7 asks for; #336 re-measures the slice with the built AI (100 seeds) and tunes
`ride_min_m` / `ride_max_m` if the split leaves 35–65%. `ride_max_m` 0 is the ablation switch.

## 13. What the player sees (adds to `hud.md`; Unreal)
- **Mount:** right click on an own carrier with riders selected = `Mount` (normal pace); double right click
  = fast; Ctrl + right click = careful (as moves). The cursor over an own carrier shows `3/9` (aboard /
  seats) and turns red with `FULL` when the selected squads' living men exceed the free seats (a hint; the
  sim decides at the ramp).
- **Dismount:** key `U` (free today; add to `ContentionOrderSettings`, checked by `Validate()`) for the
  selected carriers or passenger squads. Any move, fall-back or garrison order to a passenger squad also
  gets it out (§4.3).
- **Passengers are not drawn.** The carrier shows a seats badge `9/9` in the owner's colour (own carriers
  only: the enemy sees an armoured vehicle, never its load). Each man appears at the ramp when he gets out
  (his position jumps from the hull centre to R(c): play a short ramp-exit animation from the hull to R).
- **Cards:** a passenger squad's card stays in the squad bar, greyed, labelled `Aboard Bulwark` (small:
  `Abrd`); `Approaching` / `Boarding` → `Mounting 3/9` (aboard / living; small `Mount`); `Dismounting` →
  `Dismounting 5 aboard` (small `Dism`). Clicking it selects the squad (so the player can order it out).
- **Events:** `PassengersHit` → a toast `Bulwark lost: 7 of 9 aboard killed` (toasts, #140).

## 14. Worked examples
Open plain unless said; carrier heading (0, 1) (north), so R = pos − (0, 4).

### 14.1 Boarding
Bulwark at (100, 100), stopped; ADC rifle squad (9) at (100, 60), `Mount` at tick 0 (pace normal). R =
(100, 96). The squad walks 36 m at 1.6 m/s (`soldierSpeed`) in formation; the first man within 3 m of R
boards at tick t₁ (≈ 33 m / 1.6 m/s ≈ 410 ticks after the order runs). The others are still in their wedge
slots, up to about 28 m behind (`formations.md` §3.2); from t₁ they walk to R at 1.6 m/s and board as they
arrive, at least 10 ticks apart: the last at about t₁ + 350 (28 m / 1.6 m/s ≈ 17.5 s), `Mounted` that tick.
The garrison door behaves the same (`buildings.md` §14.1).

### 14.2 Seats
The Bulwark (9) holds that squad: 9/9. An ADC MG team (3) sent `Mount` to it: accepted at the command step
(3 ≤ 9), refused at the ramp by §5.2 (9 + 0 + 3 > 9): `OrderDropped` (Mount), it halts. An MG team (3) and
an AT team (3) into an empty Bulwark: 6/9, both `Aboard`. A 9-man squad to a Bulwark given 8 seats in test data: refused at the
command step (rule 3).

### 14.3 Slice opening (map 01, AI, §12)
**Candidates** (vehicle boxes as moved off the road by #492, `slice.md` §4 and §9.7). ADC carriers:
Bulwark (332, 100) is squad 10, Warden (264, 60) squad 11. Line squads with job `Attack` at the first
think (centroids ≈ spawn points): 0 (200, 60), 1 (400, 60), 2 (620, 60), 3 (820, 60), engineers 4
(300, 90), recon 5 (720, 90). Distances to the Bulwark: 0 → 138, 1 → 79, 2 → 291, 3 → 490, 4 → 34, 5 →
388: squads 4, 1 and 0 are within 150 m. To the Warden: 0 → 64, 1 → 136, 2 → 356, 3 → 556, 4 → 47, 5 →
457: squads 4, 0 and 1. EDP: Sevrin (670, 920) is squad 25, Drovna (710, 960) squad 26. To the Sevrin: 13
(120, 964) → 552, 14 (300, 964) → 373, 15 (420, 940) → 251, 16 (640, 964) → 53, sappers 17 (740, 930) →
71, scouts 18 (220, 930) → 450: squads 16 and 17. To the Drovna: 16 → 70, 17 → 42, the rest 291 or more:
squads 17 and 16.

**Who rides (measured, `slice.md` §9.7: main `f1f1bcc`, seeds 1–600, squads seen aboard a carrier in the
first 300 s).** ADC:
squad 0 in 600 matches, the engineers (4) in 211, squad 1 in 196. EDP: squad 16 in 211, the sappers (17)
in 211, the scouts (18) in 147, squads 13, 14 and 15 in 68, 60 and 26. A candidate's stage goal must also
be 200 m or more (`ride_min_m`) from it (§12 step 2), and the stage line turns with the flank draw
(`opponent-ai.md` §5.3), so the pairs differ from match to match; and a carrier that found nobody at the
first think pairs at a later one, with whichever line squad is then within 150 m of it, which is how
squads that start 250 m or more from both carriers (13, 14, 15, 18) come to ride. Before #492 the boxes
stood astride the road at x 480–544 and the nearest squads were 2 and 1 (ADC), 15 and 16 (EDP).

**Since #506** (`slice.md` §9.8) force 13 is an MG team, which is not a line squad, so the AI never pairs it with a carrier (§12),
so EDP's candidates are 14 to 18. Measured the same way on main `7d8dda0`, seeds 1–1,200: ADC squad 0 in
1,200 matches, the engineers (4) in 423, squad 1 in 387; EDP squad 16 in 403, the sappers (17) in 403, the
scouts (18) in 293, squad 15 in 4 and squad 14 in none. (With force 13 still a rifle squad, same main and
seeds: ADC the same three figures; EDP 403, 403, 279, and squads 13, 14 and 15 in 116, 142 and 69.)

**Timing of one ride.** Squad 1 to the Bulwark's ramp R ≈ (332, 96) (heading (0, 1); #386's spawn heading
turns the hull toward the enemy zone's centre, about 12° here, moving R by under 1 m): ≈ 77 m at fast pace
(1.6 × 1.5 = 2.4 m/s) ≈ 32 s;
boarding until the last straggler is in ≈ 18 s (§14.1); a 300 m drive at 60 km/h (16.7 m/s) with the built
wheeled 1.8 m/s² start (9.3 s, 77 m; `mobility.csv`'s 1.5 once #97 lands adds about 1 s) and 5 m/s² brake
(3.3 s, 28 m) ≈ 9.3 + 195 / 16.7 + 3.3 ≈ 24 s; the ramp 5 s: at a stage goal 300 m away ≈ 80 s after the
first think, against 300 / 1.6 ≈ 190 s on foot at the AI's normal stage pace.

**The wait (#455).** The 35 s walk above is the best case: measured on the #401 build, squads cover only
30–70 m in the first 30 s after the `Mount` (formation start-up, turning, the path request). With the first
value, `ride_wait_s` 30, every ADC pairing on seed 1 was released before anyone boarded. Slice, 100 seeds,
data copies differing only in `ride_wait_s` (measured by the sim lane on the #401 build, issue #455):

| `ride_wait_s` | wins ADC / EDP | `Mounted` ADC / EDP |
| --- | --- | --- |
| no riding (`ride_max_m` 0) | 40 / 60 | 0 / 0 |
| 30 (first value) | 37 / 63 | 0 / 49 |
| 60 | 44 / 56 | 86 / 97 |
| **90 (chosen)** | **46 / 54** | 103 / 103 |

**A fixed wait, not one from distance:** the overhead that broke 30 s is start-up, not metres, and 90 s
covers the longest pairing `ride_max_m` allows (150 m at 2.4 m/s ≈ 63 s, plus about 25 s of start-up). One
number stays readable; if `ride_max_m` grows, raise this with it (`ride_wait_s ≥ ride_max_m / 2.4 + 25`).
#336 re-measures the slice on 600 seeds once #401 is in.

### 14.4 Dismounting
Bulwark with 9 aboard, stopped at (100, 150); `Dismount` at tick t. R = (100, 146). The first man (the
leader) is out at t + 20 (the ramp), then t + 30 … t + 100 for the ninth; `Dismounted` at t + 100; the squad
halts and takes cover around R. Same order while the Bulwark drives north at 16.7 m/s (60 km/h): it brakes
at 5 m/s² (wheeled `decel_ms2`, 0.25 m/s a tick, the first on tick t) to 0.5 m/s after ⌈(16.7 − 0.5) /
0.25⌉ = 65 ticks of braking, i.e. on tick t + 64; the first man is out at the first ramp step with speed ≤ 0.5
and tick ≥ t + 20, i.e. ≈ t + 64.

A `Move` to (100, 300) sent to the passenger squad instead: the same dismount (the Bulwark is halted); the
leader starts walking to (100, 300) at t + 21; the others follow as they come out.

### 14.5 Knocked out with 9 aboard
An RPG penetrates the Bulwark's side and rolls `knocked_out`. Nine draws at 0.75: expected 6.75 survivors
(all nine 7.5%, none 0.0004%). Say 7 live: they stand at R, 2 `Kill` events plus the carrier's; casualty
points 3 × 10 = 30 each (suppressed); the squad falls back 50 m directly away from the RPG team. Brewed up:
nine draws at 0.25, expected 2.25 survivors (none 7.5%); with 2 alive, 8 deaths × 10 = 80: mean 80, broken.

## 15. Tests the sim must pass (T-TRN)
Open plain, no grid, unless said; test data gives seats where a test needs them. "Carrier" = `adc_apc`
(9 seats, hp 1,000,000 where it must survive), heading (0, 1), stopped unless said.
- **T-TRN-1 (boarding):** §14.1: nine boardings, consecutive ones at least 10 ticks apart, `Mounted` on the
  tick of the ninth, before t₁ + 600; each boarded man's position equals the carrier's on every later tick.
  With the squad's men placed exactly at R before the order (test setup): boardings at t₁, t₁ + 10 … t₁ +
  80 (the ramp interval alone).
- **T-TRN-2 (seats):** §14.2's four cases, with their events (`OrderDropped` at the command step for the
  9-into-8 case; at the first boarding for the MG team; none for the 3 + 3 case).
- **T-TRN-3 (moving carrier):** as T-TRN-1, but the carrier gets a `Move` 200 m north on the tick of the
  third boarding: no boarding while its speed > 0.5; the men outside follow R; boarding resumes on the tick
  it is stopped (and `nextRampTick` allows); `Mounted` at the end. An `Approaching` squad whose carrier
  drove 100 m before it arrived re-walks once (§5.3) and boards.
- **T-TRN-4 (aboard is out of the fight):** squad aboard, carrier driving 200 m north past (a) an enemy
  `edp_mg_team` 100 m off its path, fire at will; (b) a victory point whose circle covers the path; (c) a
  mortar fire mission on the carrier's path (HE, 10 rounds). Over the whole run: no `Shot` targets a
  passenger; `spottedBy(enemy, passenger)` false on every tick and no passenger spots anything; the point's
  meter never moves; every passenger's hp and suppression unchanged except decay; passengers fire no
  `Shot`. Isolation: the same squad walking the path is shot at, spotted and counted.
- **T-TRN-5 (dismount timing):** §14.4: first man out at t + 20 at R (100, 146), then every 10 ticks,
  `Dismounted` at t + 100, halted; the moving case: first man out on the first tick ≥ t + 20 with speed ≤
  0.5; the carrier's speed falls by the wheeled brake from t.
- **T-TRN-6 (stored orders):** `Move` to a passenger squad: the leader moves on the tick after he is out;
  the squad reaches the Move's point. `Garrison` to a passenger squad: no approach until `Dismounted`, then
  the approach and the garrison as built. `Mount` (other carrier) to a passenger squad: dismount, then
  approach after `Dismounted`, then `Mounted` on the other carrier.
- **T-TRN-7 (carrier killed):** test data: `bail_survive.knocked_out` 1.0; carrier hp 1, an `at_rocket`
  shooter at its side, outcomes `knocked_out` 100: `Kill` (carrier), 0 passenger `Kill`, `PassengersHit`
  (killed 0, survived 9), 9 men at R on the tick, the squad falling back 50 m away from the shooter. With
  0.0: 9 passenger `Kill` events with killer = the shooter, the squad dead. With `brewed_up` 0.25 over 4,000
  passenger draws: survival share 0.25 ± 0.02. RNG: after the kill tick, the world `Rng` state equals that
  of the same run with the passengers removed advanced by exactly 9 `chance` draws; with nobody aboard, it
  equals the run without this feature (no draw).
- **T-TRN-8 (carrier dies as men board):** the carrier is killed on the tick the fourth man would board (no
  bail-out survivors: 0.0): the three aboard die (§8), the fourth does not board, the squad gets
  `PassengersHit` then falls back with 6 men. A carrier killed while a squad is only `Approaching`:
  `OrderDropped` (Mount), the squad halts.
- **T-TRN-9 (broken):** `Mount` to a broken squad: `OrderDropped`. A squad that breaks while `Approaching`
  (test data: suppression set above `broken.enter_mean`) falls back and its mount state is `None`; one that
  breaks while `Boarding` keeps boarding and ends `Aboard`.
- **T-TRN-10 (garrison interplay, map 01 grid):** a squad garrisoned in village_house_1 sent `Mount` to a
  carrier 60 m away: exits as built, `GarrisonExited`, then approaches and boards. `Garrison` to a passenger
  squad: dismounts, then enters. A vehicle squad sent `Mount`: `OrderDropped`.
- **T-TRN-11 (immobilised):** test outcomes `mobility` 100: the carrier is immobilised with men aboard;
  `Dismount` works (no brake wait); a `Move` to the carrier is dropped as built (`vehicles.md` §8.5).
- **T-TRN-12 (state):** the hash differs between a squad aboard and the same squad standing at the
  carrier's position; snapshots taken mid-boarding, mid-ride and mid-dismount round-trip to the same final
  hash; `World::fromReplay` reproduces a run with every order of this page.
- **T-TRN-13 (ramp point):** on map 01's grid, a carrier with its rear against a building cell: men get out
  at `pos(c)`, not inside the building.

AI (T-AI-TRN; open plain, one point Q, AI player 1):
- **T-AI-TRN-1 (ride):** carrier at (500, 0), rifle squad at (500, −40), Q at (500, 700). First think:
  `Mount` (squad → carrier, fast); the carrier gets no `Move` until `Mounted`; then a `Move` to the squad's
  stage goal (the commander's plan S ± frontage); `Dismount` at the first think after it arrives;
  after `Dismounted` the squad gets a `Move` (its stage goal or slot). The carrier is then an ordinary
  `Vehicle` and is never paired again.
- **T-AI-TRN-2 (short walk):** as 1 with Q at (500, 250): |Q − centroid| = 290 m, so the stage goal is
  90–171 m from the squad whatever the flank draw (< 200): no `Mount`. With `ride_max_m` 0: no `Mount` in
  T-AI-TRN-1 either (isolation).
- **T-AI-TRN-3 (contact):** as 1, with an enemy squad that becomes spotted 250 m from the carrier during
  the ride: `Dismount` at the first think after the contact is made.
- **T-AI-TRN-4 (release):** as 1, with every member's suppression set to 70 (test data) on the tick after
  the `Mount` runs: at the next think R2 falls the squad back, the mount is cancelled, and the think after
  releases the pair; the carrier then follows §5.5 and is never paired again. A squad already pinned at the
  first think is not paired at all.
- **T-SLICE (unchanged bounds):** T-SLICE-1 … 3 stay green (`slice.md` §10); the PR reports seed 1's moved
  hash and each side's `Mounted` count. T-AI-12 is unchanged (the demo has no carrier).

## 16. Edge cases
- **Carrier full:** refused at the ramp (§5.2), not at the order; two squads arriving together: the first to
  put a man at the ramp claims the seats (squad index order on the same tick).
- **Carrier moving:** nobody gets in or out above 0.5 m/s; walkers follow R(c).
- **A carrier dying the tick men board:** the kill (step 6) comes before the ramp step (8c): §8 resolves
  who was aboard and clears every squad's mount state for that carrier (§8 step 2), so the ramp step never
  sees it. §5.1's first rule is a guard only (no other way for a carrier to die exists). Nobody boards a
  dead carrier.
- **The carrier changes owner:** cannot happen (no capture of vehicles).
- **A passenger squad with no living member** (all killed in §8): it is dead, as any squad.
- **Engage on a passenger squad by its enemy:** valid (fog of war: the enemy cannot see it anyway, so in
  practice only a stale target); finds no target while everyone is aboard.
- **Generic squads** (no unit type) may mount; generic soldiers are never carriers (`seats` is per unit).
- **Crews** (`vehicles.md` §8.6, role `crew`) are riders: a bailed-out tank crew may ride home in an APC.
- **Two carriers' ramps at one point:** each carrier has its own `nextRampTick`; men from both may stand on
  the same spot (no collision between soldiers, as built).
- **Squad bigger than any carrier:** cannot ride; the AI never pairs it (`living ≤ seats`).
- **Smoke:** a dismount inside a smoke cloud is the intended tactic; nothing special.

## 17. Not yet
Firing ports (passengers firing from inside); passengers hurt by penetrations that do not kill; splitting
a squad across carriers; LTVs and trucks carrying teams; helicopters (`adc_air_assault_squad`); the AI
re-mounting for the second wave (`opponent-ai.md` §5.6) or to retreat; carriers towing mortars; mounting a
moving carrier ("hop on"); loading time per man that depends on kit; the enemy guessing a carrier's load.

## 18. Build order and validator checks
1. **`role:lead`, #398:** checks below for `transport` and the three `ai` keys. Merges first.
2. **`role:design`, #399, after 1:** the `transport` block (§2, §3) and the `ai` keys in
   `data/combat_rules.json`, with `data/schema/combat_rules.schema.json`. No hash change (unread).
3. **`role:sim`, #400, after 2:** load `transport` (and `vehicle_damage.bail_survive` if #150 has not);
   §4–§11; T-TRN-1 … 13. Moves every `--data` hash (§11, with the ablation).
4. **`role:sim`, #401, after 3:** §12; T-AI-TRN-1 … 4, T-SLICE. Moves the slice hash only.
5. **`role:unreal`, #402, after 3:** §13: Mount/Dismount input, seats badge, passenger cards,
   ramp-exit animation, `PassengersHit` toast.
6. **`role:design`, #336, after 4:** re-measure the slice (100 seeds).

Validator checks (JSON Schema covers types, ranges and unknown keys: `seats` values 1–12; `ramp_offset_m`
0–10; `board_radius_m` 0.5–10; `ramp_max_speed_mps` 0–5; `ramp_s` 0–10; `interval_s` 0.05–5; `ride_max_m`
0–2000; `ride_min_m` 0–5000; `ride_wait_s` > 0 and ≤ 600; all six `transport` keys and the three `ai` keys
required, so a dropped key fails; `seats` needs at least one entry):
1. Every `seats` key is a `units.csv` id whose class is `apc` or `ifv`. (The IOF command post
   `iof_company_hq` is class `apc` and so would pass: leaving it out of `seats` is a data choice, §3.)
2. `seats[u]` ≥ the `size` of every rider unit of u's faction (infantry or engineer class, which §1
   defines as a `unit_classes` entry with `uses_cover: true` and `air: false`, the test the validator
   runs; one squad fits whole, §3). Today every faction's largest rider is its rifle squad.
3. `board_radius_m` < `ramp_offset_m` (a man at the ramp is behind the hull, not on it).
