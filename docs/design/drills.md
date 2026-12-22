# Squad drills: react to contact, bounding, smoke on the move, casualties (v1: #820 designed; rulings after the build #873, §14)

*What a squad does under fire without the player telling it: the men under fire get down in the nearest cover and
fire back, the squad marks where the fire came from, half the squad covers while the other half rushes forward, a
squad can screen its own crossing of open ground with smoke, and the wounded crawl to cover while a comrade drags
them out of the line of fire when it is safe. Built on `formations.md` §13.4 (#810: halted squads re-take cover
under fire within 6 m); this page never defines a second cover search. Research, doctrine, prototype and every
measured number: `docs/research/45-soldier-drills.md`. Numbers live in `data/combat_rules.json` → `drills`
(§2). Designed here, not built; the issues that build it are in §12.*

Feel reference (PO, 2026-12-13): the RTS Defilade, for feel only (no assets, names or look). Its troops read the
ground for cover, dive under fire, call out contacts, smoke their own advance, give covering fire and drag the
wounded to safety. Its reviewers missed one thing this page must not: which squad a man belongs to and what the
squad is doing must be clear on screen (§10).

Design aim: **the player gives the order; the squad carries it out like soldiers.** No drill cancels or changes
a player's order: a squad that reacts to contact still goes where it was sent, it just gets there the way
infantry does under fire. The player keeps two ways to override every drill: `Move fast` (a rush: no reaction,
no bounding) and `Stop` (hold here). **Realism vs fun** is stated per rule.

## 1. Terms
| Term | Meaning |
| --- | --- |
| tick | 1/20 s; "N s" in data means `round(N × 20)` ticks |
| seeker | a living member whose class has `uses_cover` (`formations.md` §11.1) |
| shot at | squad S is shot at on a tick when a shot of that tick **targeted** a suppressible member of S (infantry or engineer; any result, even one that killed him) or gave a member near-miss points (`combat.md` §4.1 items 1–2). Casualty points (item 3) do not count. The **contact shooter** is the shooter of the first such shot in the tick's shot order (shooter index order) |
| `lastShotAt` | per squad: the last tick on which a member was shot at (sim state, starts never) |
| contact | a squad shot at on a tick when its previous `lastShotAt` is more than `react.fresh_s` ago (or never): a **new** contact, not more of the same fight |
| eligible | a squad that is `moving`, not broken, not `fallingBack`, garrison state `None`, mount state `None`, whose leader is infantry (not a vehicle), with no `breachPlacer`, and whose path is not pending (`squadPathPending` false) |
| team A, team B | the bounding halves of a squad: A = the leader and every living follower with formation side 0 (right, `formations.md` §3.3, #106); B = every living follower with side 1 (left). A 9-man wedge is 5 and 4 |
| rusher | a man of the team that is moving in a bound (§4) |
| wounded | a casualty that is out of the fight but not dead (§6). For every rule except §6 a wounded man is dead: hp 0, `soldierAlive` false |
| Q | the squad's threat point, `formations.md` §11.3, exactly as built |

## 2. Data: `combat_rules.json` → `drills`
| Key | Value | Meaning |
| --- | --- | --- |
| `react.fresh_s` | 10 | quiet time that makes the next shot a new contact (§3) |
| `react.pause_s` | 3 | how long a squad on the move goes to ground on a new contact; **0 turns §3 off** |
| `bound.length_m` | 15 | how far team A rushes in one bound (straight line, leader); **0 turns §4 off** |
| `bound.threat_s` | 10 | a squad shot at within this long is under threat and bounds |
| `bound.max_s` | 8 | longest team B's bound may take before it goes to ground anyway |
| `bound.min_men` | 4 | fewest living seekers a squad needs to bound |
| `screen.ahead_m` | 12 | the first point along the route the screen protects (§5) |
| `screen.far_m` | 24 | the second point: the stretch from `ahead_m` to `far_m` must be open to throw |
| `screen.offset_m` | 10 | how far toward Q from the first point the grenade lands |
| `casualty.wounded_share` | 0.75 | share of infantry casualties who are wounded, not killed; **0 turns §6 off** |
| `casualty.crawl_mps` | 0.3 | a wounded man's crawl |
| `casualty.crawl_radius_cells` | 3 | how far he looks for cover (Chebyshev cells, 6 m) |
| `casualty.drag_quiet_s` | 5 | the squad must not have been shot at for this long before anyone drags |
| `casualty.drag_reach_m` | 25 | the farthest a comrade goes to fetch a casualty |
| `casualty.drag_radius_cells` | 8 | how far from the casualty the safe cell may be (16 m) |
| `casualty.drag_mps` | 1.0 | the dragger's speed while dragging |
| `casualty.min_fighters` | 2 | a squad never sends a dragger if fewer than this many other living seekers would be left |

Schema (`data/schema/combat_rules.schema.json`): the block is optional (the sim treats a missing block as every
drill off); when present every key above is required; `fresh_s`, `threat_s`, `max_s`, `drag_quiet_s` > 0 and ≤ 60;
`pause_s` 0–10; `length_m` 0–50; `min_men` integer 2–12; `ahead_m` > 0, `far_m` > `ahead_m`, both
≤ 30 (inside the grenade's `throw_range_m`, §5); `offset_m` 0–20; `wounded_share` 0–1; `crawl_mps` and `drag_mps`
> 0 and ≤ 2; `crawl_radius_cells` 0–4, `drag_radius_cells` 0–8 (integers); `drag_reach_m` 0–50; `min_fighters`
integer 1–8. Schema cannot compare `far_m` with `ahead_m`; the loader refuses `far_m ≤ ahead_m` (a config error,
like other cross-key checks), and a `role:lead` validator check may follow (§12). Until #836 lands nothing
checks it: `validate.py` would accept a bad pair (the shipped 12 < 24 is fine), and the sim does not read the block.

`crawl_radius_cells` (§6, the wounded man's own search) and `take_cover.under_fire_radius_cells` (§3's dive, #823)
are independent: neither reads the other.

The block ships with this page and is **inert** until the sim issues of §12 read it: the combat-rules loader ignores
unknown top-level keys and the data hash is built from the parsed tables, so no reference hash moves with this
data change (#809's `man_target` precedent).

## 3. React to contact (sim follow-up S-REACT)
**When.** In the drills step (§7, step 7b), for each squad S in index order, when all hold:
1. the World has a grid and combat rules, `react.pause_s` > 0, and `take_cover.under_fire_radius_cells` > 0 (#823);
2. S is eligible (§1) and its pace is `normal` or `careful` (a `fast` move is a rush the player chose: no
   reaction);
3. S was shot at this tick, and this is a **contact** (§1): `tick − lastShotAt > fresh_s × 20` before this tick's
   update, or `lastShotAt` is never;
4. S is not reacting already and not bounding (§4).

**Then.**
- `reactUntil = tick + round(pause_s × 20)` (60 ticks);
- every living member's goal becomes his current position (he stops where he is), then the squad takes cover
  (from #1365 by the group dash of `formations.md` §14.3 when it finds a block of cover, which also sets a longer
  `reactUntil`; otherwise)
  exactly as the under-fire rule of `formations.md` §13.4 does: `formations.md` §11.3's Q (normally rule 1: a member was just
  shot at, so Q is the shooter; if the only man shot at fell, Q falls through to rules 2–4 as §13.4 says), the `under_fire_radius_cells` (3) candidate list, every other part of `formations.md` §11.4,
  and the scramble (a man walking to his cover cell ignores his suppression `speed_mult`). #823 builds the
  scramble for halted squads only; S-REACT extends it to any man for whom `soldierWalkingToCover` is true, so a
  moving squad's reaction and bound dives (§4) scramble too (the prototype did exactly this). `coverThreat` = Q;
- the squad's **contact mark** is set: `contactPoint` = the contact shooter's position when he fired (§1; the same
  point a surviving target records as `lastThreat`), `contactTick` = tick;
- event `ContactReact` (`squad` = S, `at` = `contactPoint`).

**While reacting** (`tick < reactUntil`): S stays `moving` with its order, destination, path and pace unchanged,
but the formation step gives nobody a new goal: men walk only to the cover cells the reaction gave them, or stand.
They fire by the squad's fire mode as usual (a normal pace fires on the move; they are not moving now anyway).
`squadTakingCover` stays false (the squad is moving); the HUD uses the reaction instead (§10).

**After.** At `tick = reactUntil` the move goes on: cover cells are released (`formations.md` §11.5) and the
formation step gives goals again. If S is under threat (§4) it goes on as a bound, else at its pace.

**Nothing else ends a reaction early except:** any new order to S (`Move`, `Stop`, `Face`, `FallBack`, a break:
each already rewrites the goals and releases cover); S stops being eligible (it is cleared, `reactUntil = 0`); the
move ending (arrival during the pause is possible when the leader was already on his last leg and at his goal).

**Realism vs fun.** Realistic in shape: battle drill "react to contact" is return fire, get down in the nearest
cover, locate the enemy, then the leader decides (research §2). The leader's decision here is the player's order,
which stands, so the pause is short: 3 s is one 3–5 s rush's worth of time, long enough to read on screen (the
men drop, the squad's icon flashes, a contact mark appears) and short enough not to strand an assault. **Fun
first:** the squad never halts for good on its own; halting is the player's `Stop`, or the careful pace's
halt on contact (`orders.md` §3 rule 4), which already exists.

### 3.1 Edge cases
| Case | Rule |
| --- | --- |
| A careful squad shot at before it spots anyone | Reacts (careful is eligible); if it then gains contact by sight, the careful halt (step 4 of the tick) stops it as built, which comes first in the tick, so the next tick it is halted and `formations.md` §13.4 applies |
| Shot at while halted | Not eligible (not moving): `formations.md` §13.4 is the halted case |
| The only men shot at are vehicles of the squad | A vehicle is not suppressible, so it is never "shot at" (§1): no reaction (and a vehicle-led squad is not eligible anyway) |
| Contact while a man walks to a cover cell from an earlier halt | Impossible: a move released his cover cell (`formations.md` §11.5) |
| Shot at again during the pause | Not a contact (`lastShotAt` is fresh): nothing new; the pause does not extend |
| Shot at during the pause by a second shooter from the other side | Same: the drill reacts to the first contact; Q of a later bound dive (§4) is that tick's `formations.md` §11.3 Q |
| A `Move` order arrives on the contact tick | Orders are step 1, the drill is step 7b: the new move is what reacts |
| `under_fire_radius_cells` 0 | §3 is off (rule 1): the dive is the reaction; a pause with no dive would look like a freeze |

### 3.2 Contact mark (sim state, read by the HUD)
Per squad `contactPoint` (`Vec2`), `contactTick` (Tick), `hasContact`. Set only by §3; never cleared (the HUD
shows it for 10 s, §10 H-3, and a later contact overwrites it). The point is where the shooter fired from,
which the sim already gives the man shot at as `lastThreat`; the HUD decides how much of it the player may see (§10 H-3: an exact mark only
when an enemy is spotted there, a bearing otherwise, as `hud.md` §8.3 does for unseen fire).

## 4. Bounding: half covers, half rushes (sim follow-up S-BOUND)
A squad on the move that is under fire moves in **successive bounds**: team A (with the leader) rushes
`length_m`, goes to ground; team B rushes up to its places beside A, goes to ground; and again, until the fire
stops or the squad is nearly there. The team on the ground fires; the rushing team does not.

**Under threat.** S is eligible, pace `normal`, has at least `min_men` living seekers and at least one living man
in each team, is not reacting, and `tick − lastShotAt ≤ threat_s × 20` (200 ticks).

**State.** Per squad `boundPhase` ∈ {None, A, B}, `boundTick` (Tick), `boundFrom` (`Vec2`). All hashed.

**Each tick, in the drills step (§7, step 7b), after §3, for each squad S in index order:**
1. If `boundPhase ≠ None` and S is no longer under threat, or (phase A and the leader is within `length_m` of
   `destination`): `boundPhase = None`, release cover cells (`formations.md` §11.5). The formation step gives everyone goals
   again, so the men who were down get up and catch up at the formation's hurry factor (`formations.md` §4.3).
2. If `boundPhase = None` and S is under threat and the leader is more than `length_m` from `destination`:
   `boundPhase = A`, `boundTick = tick`, `boundFrom` = leader position. Team A's cover cells are released; every
   living team B man who is not walking to a cover cell gets his current position as his goal (he holds).
3. Phase A: when `|leader − boundFrom| ≥ length_m`: **dive** (below), then `boundPhase = B`, `boundTick = tick`,
   `boundFrom` = leader position, and team B's cover cells are released.
4. Phase B: when every living team B man is at his goal (`atGoal`) or was blocked this tick (`formations.md` §10.1 rule 7), or
   `tick − boundTick ≥ max_s × 20`: dive, then `boundPhase = A`, `boundTick = tick`, `boundFrom` = leader
   position, and team A's cover cells are released.

**Dive** = every living member who is not walking to a cover cell gets his current position as his goal, then the
squad takes cover as §3's reaction does (the `formations.md` §13.4 search, Q from its §11.3, the scramble). Men already in good cover
stay (`formations.md` §11.4 step 2); the team that just rushed finds the nearest cover within 6 m of where it stopped.

**The formation step during a bound** (`formations.md` §4.1–4.2, built), for a squad with `boundPhase ≠ None`:
- phase A: the leader walks the path as built; team A followers get their slot goals around `predicted` as built;
  **team B men get no new goal** (they hold or walk to their cover cells);
- phase B: the leader gets no new goal and the heading does not turn; team A gets no new goal; each team B man's
  goal is `followerGoal(leader position + toWorld(slot offset, heading))`: his slot around where the leader
  **is**, not where he will be (no look-ahead: the leader is down).

**Rushers.** A rusher (team A in phase A, team B in phase B) moves at `walk × pace.fast.speed_mult` (3.3 m/s at
the designed 2.2 m/s walk; `orders.md` §3 rule 1 with the fast pace's `speed_mult` and the follower factor as
built) and **ignores his suppression state's `speed_mult`**, as a man scrambling to cover does (`formations.md`
§13.4): a rush is getting up under fire for 4–5 s, not a crawl. He **picks no target** (the fast pace's `fire_on_move` false, `orders.md` §3
rule 3; he drops his target and his cooldown counts down). His spotting posture is unchanged (the squad's pace).
A man of the team on the ground fires by the squad's fire mode as built.

**Arrival.** A move cannot end while `boundPhase ≠ None` (the arrival check of `formations.md` §4.4 skips the
squad). Rule 1 ends bounding once the leader is within `length_m` of the destination, so the last stretch is
walked together and arrival is as built.

**Realism vs fun.** Realistic: successive bounding is the doctrinal movement when contact is expected, and the
individual 3–5 s rush is how men cross ground under fire (research §2); 15 m at 3.3 m/s is a 4.5 s rush. Doctrine
bounds 50–100 m between fire teams; at the RTS camera a 15 m bound reads as fire and movement within one screen,
and the whole squad stays one icon. **Fun first:** the drill trades speed for safety by itself; the player who
wants speed orders `Move fast` and takes the fire.

### 4.1 Edge cases
| Case | Rule |
| --- | --- |
| A team empties during a bound (deaths) | Not under threat any more (a team needs a living man): rule 1 ends bounding |
| Fewer than `min_men` | Never bounds; walks at its pace (MG and AT teams of 3) |
| The leader dies during a bound | `refreshLeader` picks the next (built); the new leader is team A by definition (A = leader + side 0), so team membership can change for one man; the phase goes on. A path re-order from the new leader (`formations.md` §10.1 rule 5) releases cover and re-plans as built; the phase is kept |
| Team B cannot reach its slot (wall) | `formations.md` §10.1 rule 7's block counts as there; `max_s` ends the phase anyway |
| A pinned rusher | Rushes at full rush speed (he ignores `speed_mult`, above); he stays pinned for spotting (posture `pinned`) and accuracy (`acc_mult` 0.3) when he is down again. Measured: with the pinned crawl kept, the slice split fell to 44.7 % (research §4.2) |
| A broken squad | Not eligible (§1): it runs as built (`orders.md` §6.2) |
| Path waypoint corners | Phase A follows the path as built; `|leader − boundFrom|` is a straight line, so a bound round a corner is a little longer along the path |
| `Move` to a new destination mid-bound | Orders rewrite goals and release cover (built); `boundPhase` is kept and step 1 or 3 continues from the new leader position. A `Stop`, `Face`, `FallBack` or break makes S not eligible (not moving, or falling back): `boundPhase = None` |

## 5. Smoke on the move (sim follow-up S-SCREEN)
An **option per squad**, off by default: `screenMoves`. With it on, a squad that carries grenades throws one to
screen the open ground it is about to cross, between that ground and a known enemy.

**Command.** `SetScreen` (squad, `on`: bool). Valid for any own squad; it is stored even for a squad without smoke
(the HUD shows the option only where it can work, §10). Accepted while broken (like `SetFireMode`, `orders.md` §6.2
rule B: stored). Sim state per squad, hashed.

**When**, in the drills step after §3 and §4, for each squad S in index order, all of:
1. `screenMoves` on; S is eligible (§1), pace any (normal, careful or fast);
2. S's smoke source is `grenade` (`combat.md` §6.1), `smokeCharges` > 0, `tick ≥ smokeReadyTick`;
3. a **known** threat: Q from `formations.md` §11.3 rule 1 or 2 only (the most suppressed man's `lastThreat`, else the nearest
   enemy ground soldier spotted by S's side). No grenade is spent on a guess (rules 3–4);
4. along the leader's route (`alongRoute`, the same walk the formation's look-ahead uses: path waypoints, never past
   `destination`), the point A at `screen.ahead_m` (12 m) and the point B at `screen.far_m` (24 m) both exist (the
   remaining route is at least `far_m` long) and both are **open**: for X in {A, B}, `coverRank(cell(X), cell(Q)) = 0`
   and the sight opacity from `cell(Q)` to `cell(X)` **with smoke** (`combat.md` §6.6, the spotting walk) is < 1;
5. the crossing is starting or under fire: the leader's own cell ranks ≥ 1 against Q (he is still in cover or
   hidden, and the open ground is just ahead), **or** S has been shot at within `bound.threat_s` (it is crossing
   under fire now). A squad already out in a field that nobody is shooting at keeps its grenades.

**Then** the squad throws exactly as an accepted `Smoke` order with source `grenade` (`combat.md` §6.3: thrower =
the living member nearest P, ties lower index; `smokeCharges −= 1`; `smokeReadyTick = tick + cooldown`; one cloud
at cell(P), `startTick = tick + delay`) at

`P = A + (Q − A) × (screen.offset_m / length(Q − A))`, with `length` = `simcore::length` (`types.h`: `std::sqrt`
of the squared length, correctly rounded under IEEE 754, no trig or other libm call), clamped into the map like an impact point. If `|Q − A|` < 0.5 m
(the enemy stands on the route ahead) nothing is thrown: no direction to screen, and no division by zero.

The event is `SmokeLaunched` with a new field `drill = true` (false for an ordered `Smoke` and the vehicle reflex).
If no member is within `throw_range_m` (30 m) of P nothing is thrown (it cannot happen with the shipped numbers:
the leader is ≤ 12 + 10 = 22 m from P, but the rule holds for any data).

Because the opacity test reads smoke, a crossing already screened (by this drill, an ordered grenade or a mortar
screen) gets no second grenade; the next one goes only when the cooldown is over and the route ahead is open again.
Two grenades a battle (`combat.md` §6.1) is two screened crossings.

**The AI does not set `screenMoves` in M5** (the slice AI keeps its own smoke rules, `opponent-ai.md` §6.2, §7), so
AI-vs-AI balance does not move with §5. A Post-slice issue lets the commander use it on assault legs (§12).

**Realism vs fun.** Realistic: infantry screen a crossing of open ground with hand smoke thrown between the
crossing and the enemy (research §2). Fun: one toggle instead of a click per grenade, but the grenades are still
the two the squad carries, so a player who wants smoke for the assault keeps the option off until then. The
grenade lands exactly at P, as an ordered one does (`combat.md` §6.3, fun first: no scatter).

### 5.1 Worked example
Open grid; squad leader at (61, 113) moving east to (181, 113) along a straight path, `screenMoves` on, two
grenades; an enemy rifleman at (101, 213) has just fired at the squad, so it is shot at (rule 5) and Q =
(101, 213) (rule 1, the most suppressed man's `lastThreat`). A = (73, 113), B = (85, 113): open ground, no
smoke. `Q − A = (28, 100)`, length 103.85, so `P = (73 + 2.70, 113 + 9.63) = (75.70, 122.63)`, cell (37, 61). The
nearest member throws; the cloud starts 20 ticks later and reaches its 8 m radius 4 s after that. The squad
spends the first 3 s of that reacting (§3), so the leader has walked only about 4 m (2 s at 2.2 m/s) when the
screen is full: the disc (cells within 4 of (37, 61), x ≈ 66–84 m, y ≈ 114–132 m) stands
between Q and the stretch x ≈ 70–85 m of the route. The next grenade can go 10 s after the first, if A and B are
open again then and the squad is still being shot at. On the same tick the squad also reacts (§3: the shot was a
new contact): the men go to ground and the smoke is already on its way, the "contact, smoke" of the drill.

## 6. Casualties: wounded, crawl, drag (sim follow-up S-CASUALTY)
**Wounded or killed.** In the apply step (`combat.md` §5 step 6), for each soldier who died this tick (`deaths_`,
ascending) whose class is `suppressible` (infantry, engineers), who is not aboard a carrier and not inside a
building: one draw `u = rng_.unit()` (the World's `simcore::Rng`, the stream every other sim draw uses; deaths in
ascending soldier index, the stable order of ADR-0003); **wounded** if `u < wounded_share`, else killed. Nobody else draws (so the
stream depends only on which suppressible men fell). The draw comes after the hp step and before casualty points.
A wounded man is dead for every rule outside this section: hp 0, `soldierAlive` false, `Kill` as built, no cover
cell, not a target, not spotted, not counted by squads, victory or the AI; his casualty points go out as built.
The event `Wounded` (`target`) follows his `Kill`. Killed men, crews and men who fall inside buildings or aboard
are as built.

**Realism:** about three wounded for every man killed (`docs/research/25-campaign-battles.md` §3; the campaign
already uses 1:3). In the battle a casualty is "out of the fight" either way (research 25), so the share changes
nothing but what the player sees and the drill below. **Fun:** the battlefield shows men crawling and being
pulled to safety instead of only bodies.

**The crawl.** On the tick he is wounded: Qw = his `lastThreat` if he has one, else his squad's Q (`formations.md` §11.3, any rule).
He looks for the nearest cell of rank 2 against Qw within `crawl_radius_cells`, by `formations.md` §11.4 steps 3–4 (in the grid,
passable on foot, no feature, a clear straight walk visiting no feature cell) **without reservations** (the
wounded lie where they fall; a fighter's cover cell stays his). If his own cell already ranks 2, or none is found,
he stays. Else his goal is that cell's centre and he moves toward it at `crawl_mps` (no pace, no formation factor,
no suppression `speed_mult`; blocked steps as `formations.md` §10.1 rule 7). Nothing else moves a wounded man except a drag.
A wounded man has state `wounded` (bool, hashed), his goal (already state) and `exposed` (below).

**Exposed.** A wounded man is **exposed** while his cell ranks below 2 against his squad's current Q (`formations.md` §11.3, any
rule; the squad's `coverThreat` if it has one, else rules 1–4 at the check) and he is not being dragged and not
crawling (more than `arriveRadius` from a goal).

**The drag.** Once a second (`tick % 20 == 0`), for each squad S in index order and each exposed wounded member W
in member order, all of:
1. S is not `moving`, not broken, garrison and mount `None` (a squad on the move does not stop to drag; it leaves
   the wounded for later);
2. S has not been shot at for `drag_quiet_s` (`tick − lastShotAt ≥ drag_quiet_s × 20`, or never): "if it is safe
   enough";
3. a **safe cell** D exists: the nearest cell of rank 2 against Q within `drag_radius_cells` of W's cell, by `formations.md` §11.4
   steps 3–4 from W's cell, without reservations;
4. a **dragger** exists: the living seeker of S nearest W (squared distance; ties lower index) that is not the
   leader, not pinned, not already dragging, not walking to a cover cell, within `drag_reach_m` of W, such that at
   least `min_fighters` other living seekers of S are not dragging.

Then the dragger is assigned (`dragging` = W, `draggedBy[W]` = dragger, event `DragStarted` (`shooter` = dragger,
`target` = W)): his cover cell is released and his goal is W's position. He walks there at the walk speed (`walk ×
his suppression speed_mult`; the squad is halted, so no pace). Once within `arriveRadius` of W, both move toward
D's centre: the dragger at `drag_mps` (no suppression `speed_mult`: he does not crawl with a man in tow), and W's
position is set to the dragger's each tick after the dragger moves. At D (dragger within `arriveRadius` of its
centre): `DragEnded` (`shooter`, `target`), the link clears, W stays at D (no longer exposed), and the dragger's
cover cell is D (he reserves it as any cover cell): he ends in cover beside the casualty.

A dragger **picks no target** and keeps no target from assignment to `DragEnded`. The drag is **dropped** (link
cleared, `DragEnded` with `target` = W, W stays where he is) when: the dragger dies or becomes pinned; S gets any
order that moves it, breaks, or garrisons or mounts. Reservations never drop it: D is chosen without them, and
two men may share a cover cell as built (`formations.md` §11.4, a man who stays on a cell someone else holds).
Being shot at during the drag does **not** drop it: the pair
is committed, and finishing gets both into cover (research §2: "never move into a zeroed-in position" is rule 2's
job at the start).

A wounded man stays on the map, where he ended, for the rest of the battle. When his squad moves away he stays
behind (casualty evacuation is not in M5). Nothing in the battle depends on whether a wounded man was dragged:
the drill costs the dragger's fire for a few seconds of quiet and shows the player his squad looking after its
own. (The campaign could later count dragged wounded as recovered, `campaign-battles.md` §9.2; Post-slice, §12.)

### 6.1 Edge cases
| Case | Rule |
| --- | --- |
| A wounded man's squad has no living member | He crawls as above; nobody drags |
| Two wounded, one possible dragger | Member order: the first exposed W gets him; the next waits for a later check |
| D is another fighter's cover cell | Allowed (no reservations in the search); the dragger then shares it, as two men may today |
| The wounded man is inside a building or aboard when he falls | Not drawn: killed as built (no crawl through walls or out of a carrier) |
| A wounded man under an HE impact or a collapse later | Not a target of anything (he is a casualty already) |
| A squad with only `min_fighters` seekers left | Nobody drags |
| Snapshot between assignment and arrival | Link, goals and `wounded` are saved; the drag resumes |

## 7. Order of a tick (adds to `combat.md` §5)
- Step 6 (apply): the wounded draw (§6), after the hp step, before casualty points; `lastShotAt` candidates: a
  squad whose member's suppression gain this tick came from a shot (the pending threat flag) is marked shot at.
- **Step 7b (new, "drills")**, after suppression decay, states and broken/rallied (step 7) and before movement
  (step 8): for each squad in index order, §3, then §4, then §5; then (once a second) §6's drag assignment; then
  `lastShotAt = tick` for every squad marked shot at this tick (so §3's freshness test reads the value from
  before this tick).
- Step 8 (movement): rushers' speed (§4), the formation step's holds (§3, §4), the wounded crawl and the drag
  (§6), in soldier index order like every walk; a dragged man's position is copied from his dragger after the
  dragger has moved (draggers and the dragged are processed in index order; W's copy is done after the loop).
- The `formations.md` §11.2 take-cover step at the end of the tick is unchanged.

## 8. New state, events, reads
- **Per squad:** `lastShotAt` (Tick, never), `reactUntil` (Tick), `contactPoint` (`Vec2`), `contactTick` (Tick),
  `hasContact`, `boundPhase` (uint8: 0 None, 1 A, 2 B), `boundTick` (Tick), `boundFrom` (`Vec2`), `screenMoves`
  (bool). **Per soldier:** `wounded` (bool), `dragging` (soldier index or none; the wounded man's `draggedBy` is
  not stored: it is rebuilt from `dragging` on load, so it is neither hashed nor saved). All stored fields are in
  `World::stateHash()` and the snapshot round trip; `Vec2` fields hash as their `x` then `y` `Scalar`s, the way
  soldier positions already do, `Tick` fields as integers.
- **Events** (output only, not hashed, never read by the sim): `ContactReact` (`squad`, `at`), `Wounded`
  (`target`), `DragStarted` / `DragEnded` (`shooter` = dragger, `target` = wounded), and `SmokeLaunched` gains
  `drill` (bool).
- **Command:** `SetScreen` (`squad`, `on`).
- **Reads for Unreal** (pure, `world.h`): `squadReacting(s)` (`tick < reactUntil`), `squadContact(s)`
  (`std::optional<{Vec2 point, Tick tick}>`), `squadBoundPhase(s)`, `soldierBoundTeam(i)` (A or B, from the leader
  and side), `soldierRushing(i)`, `squadScreenMoves(s)`, `soldierWounded(i)`, `soldierDragging(i)` and
  `soldierDraggedBy(i)` (index or none).
- **RNG:** one draw per suppressible casualty outside buildings and carriers (§6). No other drill draws.
- **Hashes:** every reference run that loads data and has infantry casualties or moving squads under fire changes
  (`docs/determinism-runs.md`); gridless runs without combat rules do not (every drill needs the rules, and §3–§5
  need a grid).

## 9. simcli fixtures (`--drill <name>`, each sim issue adds its own)
Each fixture: `--data data`, an open 512 × 512 cell grid (1,024 m; a multiple of the chunk size, #809's lesson),
every cell open terrain unless stated, one scripted set-up, 2,400 ticks (2 min), and it prints one `drill <name>:`
line of numbers (read-only; the final hash is printed as usual). The sim PR records each line in its body. The
"must" items are what the PR has to show; the other numbers are recorded, not asserted (§11 pins exact cases).
- **`--drill react`**: an `adc_rifle_squad` (9) with its leader at (500, 100), wedge, ordered `Move` to (500, 900)
  at normal pace on tick 0; an `edp_mg_team` (3) at (500, 800) on fire at will, never ordered; a wall segment on
  cells (252..258, 205) (x 504–518 m, y 410–412 m), beside the route. Prints: the first tick the squad is shot at,
  `ContactReact` count, men who walked to a cover cell during the pause, the leader's distance moved during the
  pause, the tick the move resumed. **Must:** the first `ContactReact` on the first shot-at tick, `reactUntil`
  60 ticks later, the leader moved at most 10 m during the pause (the farthest cell centre of the 3-cell search from
  any point of his own cell, (3 × 2 + 1) × √2 ≈ 9.9 m: a dive, not an advance; from #1365 this holds with
  `cover_use.dash.radius_cells` 0, because a group dash runs up to 16 m); with `react.pause_s` 0, no `ContactReact`.
- **`--drill bound`**: the same set-up, `bound` on. Prints: bound phases started, mean phase length in ticks for
  A and for B, mean leader advance per A phase, `Shot` events fired by rushers, the tick the leader passes
  y = 600 with bounding on and with `bound.length_m` 0. **Must:** no rusher fires; A phases advance ≥ 15 m;
  reaching y = 600 takes longer with bounding (the rule's arithmetic: 15 m per two 4.5 s rushes, about
  1.7 m/s against the 2.2 m/s walk).
- **`--drill screen`**: an `adc_rifle_squad` with its leader at (300, 300), `SetScreen on`, fire mode hold fire,
  ordered `Move` east to (700, 300) on tick 0; an `edp_mg_team` at (500, 420), fire at will; a hedge line on cells
  (140..170, 155) (x 280–341 m, y 310–312 m) just north of the start, so the squad starts hidden. Prints: the ticks
  and P of `SmokeLaunched` with `drill` true, charges left, ADC casualties, and the share of the squad's
  soldier-ticks within 250 m of the MG at which the MG's line to them is blocked (opacity ≥ 1, with smoke).
  **Must:** at least one drill throw, its P at `offset_m` from that tick's A toward Q (within 0.01 m); and against the
  same run with the option off, a higher blocked share.
- **`--drill casualty`**: an `adc_rifle_squad` halted with its leader at (500, 300), a wall on cells (240..260, 154)
  (y 308–310 m) just north of it, an `edp_mg_team` at (500, 450) on fire at will until tick 600, then hold fire;
  `casualty.wounded_share` 1. Prints: wounded, crawls that ended at rank 2, drags started and finished, the tick of
  the first `DragStarted`, `Shot` events by draggers. **Must:** the first drag starts at least `drag_quiet_s` after
  the last tick the squad was shot at; draggers fire nothing; every finished drag leaves its wounded man at rank 2.

## 10. Readability: what the player must be able to tell (Unreal follow-up U-DRILLS; adds to `hud.md`)
Defilade's reviewers liked the drills but could not always tell whose men were whose or what a squad was doing.
Each requirement below has an id, what it shows, the sim read it uses, and how it is checked (T-HUD style: a pure
function with an Unreal automation test, or a named capture in the shot list of `tools/unreal/run_*_shots.ps1`).

| Id | Requirement | Reads | Check |
| --- | --- | --- | --- |
| H-1 | **Whose man is this.** Hovering any own soldier, or selecting a squad, draws a 1 px ring on the ground under every living member of that squad (hover white, selected selection green, `hud.md` §1), and its icon takes the hover or selected outline. A member more than 25 m from his leader also gets a 1 px line from his ring to the squad icon's anchor while hovered or selected | `squads()[q].members`, positions | pure: `MembersToRing(squad, hovered, selected)` returns the member list; capture: a bound with both teams 15 m apart, squad selected |
| H-2 | **What is the squad doing now**: the order label (`hud.md` §5.3) gains, after rule 2 (`Falling back`): `Contact!` while `squadReacting` (small card `Contact`); `Bounding` while `squadBoundPhase ≠ None` (small card `Bound`), with the moving team named on the big card: `Bounding: team A up` / `team B up`; `Dragging wounded` while a member is dragging and the squad is halted (small card `Drag`). `Moving` etc. follow as before | `squadReacting`, `squadBoundPhase`, `soldierDragging` | pure: the label function over hand-built states, every rule order case |
| H-3 | **Where the contact is.** On `ContactReact`, for `ContactShowS` = 10 s (a `ContentionHudSettings` value, real time): if any enemy soldier spotted by the local side is within 6 m of `contactPoint`, a red ring 12 px on that enemy's icon (or on the soldier if it has none) and a 1.5 px red line from the squad's icon to it; otherwise a red **bearing wedge**: a 24 px chevron on the screen-space circle 48 px around the squad's icon, pointing along `contactPoint − leader`, with `?`. Never the unseen point itself (`hud.md` §8.1: no leak). A toast `Rifle Squad 2: contact` (yellow, jump to squad) replaces the `under fire` toast when both would fire on the same step | `ContactReact`, `squadContact`, `spottedBy` | pure: the spotted/bearing choice over hand-built positions; capture: an unseen MG |
| H-4 | **Which half is moving.** While bounding, each rusher draws a small white chevron (6 px) on the ground ahead of his feet, along his move direction; each man of the team on the ground draws a short (8 px) line from his position toward `squadCoverThreat` (his arc of fire). The squad icon shows a two-arrow glyph (`⇅`, 10 px) right of the frame | `soldierRushing`, `soldierBoundTeam`, `squadCoverThreat` | capture at 40 m and 90 m |
| H-5 | **Wounded, not dead.** Strength pips (`hud.md` §5.1, §7.1) show wounded men as a hollow pip with a red cross (dead stay empty); the big card's line 2 adds `· 2 wounded`. Each wounded man has a 4 px red cross marker over him at the close and tactical bands, own and spotted enemy | `soldierWounded`, `soldierAlive` | pure: the pip list; capture at 40 m |
| H-6 | **The drag.** A dragger and his wounded man share one 1 px white line on the ground between them while `soldierDragging` | `soldierDragging` | capture |
| H-7 | **Smoke option.** The order bar row 2 gets `SCREEN` (toggle, lit when every selected squad has `screenMoves`; shown only when a selected squad carries grenades). Free key chosen by the Unreal lane, checked by `Validate()` against every key in `hud.md` §6.2 and `orders.md` §2. A squad with the option on shows a small cloud glyph left of its icon frame; a drill throw flashes it for 1.5 s | `squadScreenMoves`, `SmokeLaunched.drill` | pure: the button state over mixed selections |
| H-8 | **Icons do not hide the drills.** At the close and tactical bands the squad icon stays above the leader (§7.1 built); every marker above (rings, chevrons, crosses, line) is drawn on the ground under the men so the icon never covers them | — | capture at 40 m: no marker inside an icon's box |

**Animation cues** (sim state only, golden rule 3; the clip set is #818's, PR #827):
- `ContactReact`: every member not walking to a cover cell plays the dive (drop) to prone or kneel at once; men
  walking to cover play the run (scramble, #824) and drop on arrival.
- Rushers play the run; the team on the ground kneels or lies (by suppression state, as built) and fires.
- Wounded: no ragdoll (#827 plays one only for `soldierAlive` false **and** not wounded); a prone wounded pose and
  the crawl clip while moving. Draggers: crouched, walking backwards, the wounded man's body following on the
  ground. The pair clip is a gap (#826, the captured set the PO fetches); until it lands a crouch-walk backwards
  with the wounded man's prone pose sliding behind is the stand-in, and the PR says so.
- Voice callouts ("Contact!", "Moving!", "Cover!", "Man down!") are not in M5: no voice assets (#353's audio
  sources are effects). Post-slice issue (§12).

## 11. Tests the sim must pass (T-DRL)
Unless stated: 128 × 128 grid (256 m), open terrain, wall cells (x, 60) for x = 40..60 (the `formations.md` §11.10
map); combat rules as shipped plus the `take_cover` keys of #823 as designed; walk 2.2 m/s (#822: 0.11 m a tick;
the cells named below assume it); soldiers hp 1,000 where a hit must not kill (T-SUP-1's device). A **shooter** is
one player-1 soldier with `rifle_556` (suppression 1 a shot, 60 rounds a minute), spawned on hold fire and switched
to fire at will by a `SetFireMode` command on the stated tick, so the first shot tick is known (he is spotted-able
and in range in every set-up: 100–150 m, against R = 400 m for a mover). Float noise may move a transition by one
tick; tests allow ± 1 tick.
- **T-DRL-1 (react):** a one-man player-0 squad spawned at (61, 113) m (cell (30, 56)), ordered `Move` to
  (181, 113) on tick 0 (a straight path along row 56). Shooter at (101, 213), fire at will on tick 200. On tick 200
  `ContactReact` (squad 0, `at` = (101, 213)), `reactUntil` = 260. He is then at x ≈ 83 (cell (41, 56): 22 m walked,
  less the ticks his path took; any x in 82–84 gives the same cells). His dive goes to cell (41, 58), centre
  (83, 117): rank 2 (its walk toward Qc = (50, 106) meets the wall at (41, 60) within 2 cells); distance² 4, and
  every nearer candidate, (40..42, 57), only reaches row 59 (rank 0). The squad stays `moving`; on tick 260 his
  cover cell is released and he walks on east. Isolation: `pause_s` 0 → no event, and his y stays 113 ± 0.25.
- **T-DRL-2 (fresh):** T-DRL-1, the shooter back on hold fire on tick 300 (his last shot ≤ tick 299) and on fire at
  will again on tick 450: no second `ContactReact` (≤ 151 ticks since the last shot at him, not more than 200).
  With fire at will again on tick 520 instead (≥ 221 ticks): a second `ContactReact`.
- **T-DRL-3 (who not):** T-DRL-1 with (a) pace fast; (b) the squad broken (value 85, as T-SUP-3) and falling back;
  (c) the squad halted at (83, 113) beforehand (`formations.md` §13.4 runs, not §3: no event); (d) `under_fire_radius_cells` 0;
  (e) an `adc_mbt` squad instead of the man: no `ContactReact` in any.
- **T-DRL-4 (bound phases):** a 4-man generic squad in wedge spawned on its slots with its leader at (21, 180) facing
  east, ordered `Move` to (241, 180) on tick 0 (row 90: no wall on the route). Shooter at (131, 280), fire at will
  from tick 100 and never stopped. Teams: the leader and the followers in slots 1 and 3 (side 0) are A; the slot 2
  follower (side 1) is B. Ticks 100–159: the reaction. Tick 160: `boundPhase` A. While A: B's position does not
  change (open ground: no cover cell to walk to); A's men move 0.165 m a tick (0.11 × 1.5) while unsuppressed (one
  rifle gives 1 point a second, so nobody reaches 25 points before tick 500; the test reads each man's state
  and expects the matching speed). A ends on the first tick the leader is ≥ 15 m (straight line) from where it
  started, about 91 ticks after it began (15 / 0.165). While B: the leader and A do not move; B walks to its slot
  around the leader's position (no look-ahead) at 0.165 m a tick; B ends when it is at its slot (`atGoal`) or after
  160 ticks; then A again.
- **T-DRL-5 (rushers hold fire):** T-DRL-4 with every player-0 member armed (`rifle_556`, fire at will) and the
  shooter in their range and spotted: no `Shot` by a man while he is a rusher; men of the team on the ground do fire.
- **T-DRL-6 (bounding ends):** T-DRL-4 with the shooter back on hold fire on tick 600: on the tick `lastShotAt` +
  201, `boundPhase` = None, cover cells released, everyone walking at 0.11 m a tick (a follower behind his slot at
  the hurry factor, `formations.md` §4.3). A 3-man squad in the T-DRL-4 set-up never bounds (`min_men` 4). With
  `length_m` 0 nobody ever bounds.
- **T-DRL-7 (arrival):** T-DRL-4 with the destination (101, 180): bounding ends on the first tick the leader is
  within 15 m of (101, 180) in phase A, or as soon as phase B ends after that; the move then ends with every
  living member at his slot (no man left at a held position) and `moving` false.
- **T-DRL-8 (screen):** the open grid without walls; a 9-man `adc_rifle_squad` (hp 1,000, hold fire), its leader at
  (61, 113), `SetScreen on`, ordered `Move` to (181, 113) on tick 0; shooter at (101, 213), fire at will on tick 200.
  On tick 200 the squad throws (and reacts): `SmokeLaunched` with `drill` true; with A = the leader's position on
  that tick + (12, 0) (the path runs straight east), `at` = `A + normalise((101, 213) − A) × 10` within 0.01 m;
  charges 1; `smokeReadyTick` = 400. Isolation: option off → no throw; a squad that is not shot at and whose
  leader stands in the open (rule 5) → no throw although the shooter is spotted; destination (100, 113) → no throw
  (the leader, at x ≈ 83 on tick 200, has less than 24 m of route left: no point B).
- **T-DRL-9 (no screen where smoke stands):** T-DRL-8, plus a hand-made grenade cloud (the `Smoke` order of a
  second squad) centred on the line from the shooter to the leader's A at tick 400, built by then: no second
  drill throw while it stands at density 1; one on the first tick after A and B are open again (if still shot at).
- **T-DRL-10 (wounded draw):** `wounded_share` 1: every suppressible casualty outside buildings and carriers is
  wounded, a `Wounded` event follows its `Kill`, `soldierAlive` is false. `wounded_share` 0: nobody is. Both make
  one draw per such casualty and a wounded man changes nothing in the fight unless someone drags him, so in a
  set-up with no drag (T-DRL-4's squad, every member at hp 1, shot down on the move by the shooter) the two runs
  give the same sequence of `Shot`, `Hit` and `Kill` events to the end. A man who falls inside a building is killed
  and draws nothing.
- **T-DRL-11 (crawl):** a one-man squad at (101, 113) with `lastThreat` (101, 213), wounded on tick 0: goal (101, 117)
  (cell (50, 58), rank 2, 2 cells away); he arrives within 0.25 m in 250 ticks (± 1) (3.75 m at 0.015 m a tick) and
  stays. Isolation: `crawl_radius_cells` 1 → he stays at (101, 113).
- **T-DRL-12 (drag):** a halted 4-man generic squad, members (index order) at (101, 141) (leader), (105, 141),
  (97, 141) and W at (101, 133) (cell (50, 66)); an enemy soldier spotted at (101, 11), so Q = (101, 11) (`formations.md` §11.3 rule
  2: due south). W is wounded on tick 0 by a shot from there (the test may force the hit), so the squad is shot at
  on tick 0. W's cell ranks 0 against Q; no rank-2 cell within 3 cells (rows 63–69: their walks south reach no wall
  within 2 cells), so he does not crawl. D = cell (50, 62), centre (101, 125): rank 2 (the wall at (50, 60) is 2 cells
  south), 4 cells from W, nearest. No drag before tick 100 (`drag_quiet_s`); on tick 100 the dragger is the member at
  (105, 141) (distance² 80 ties with (97, 141); lower index), `DragStarted`; leaving the leader and (97, 141), 2 ≥
  `min_fighters`. He walks to W (8.94 m), then both move toward (101, 125) at 0.05 m a tick (7.75 m to within the arrive radius: 155 ticks),
  `DragEnded`;
  W ends within 0.25 m of (101, 125) and the dragger's cover cell is (50, 62). He fires no `Shot` between the two
  events (armed variant). Isolation: `min_fighters` 3 → no drag; a second shot at the squad during the drag → the
  drag goes on; a `Move` order during the drag → `DragEnded`, W stays where he was dropped.
- **T-DRL-13 (determinism):** T-DRL-1, T-DRL-4, T-DRL-12 and a slice run, twice each: the same hash; `fromReplay`
  matches; a snapshot taken mid-reaction, mid-bound and mid-drag loads back to the same hash.
- **T-SLICE (balance, recorded not asserted):** each sim PR soaks slice seeds 1–600 with stock simcli and records
  the ADC share of decided games, the median match length and the mean casualties; outside the lead's 44–52 % band
  (`slice.md` §9.10) goes to the lead before merging.

## 12. Build order (issues filed by the #820 PR)
1. **#836 S-REACT** (role:sim, after #823): §3, §7 (`lastShotAt`, step 7b), §8's react state and reads, the loader
   for the whole `drills` block (keys unused until 2–4 land are still validated and hashed), `--drill react`,
   T-DRL-1..3, T-DRL-13 (react part), T-SLICE.
2. **#837 S-BOUND** (role:sim, after #836): §4, `--drill bound`, T-DRL-4..7, T-DRL-13 (bound part), T-SLICE.
3. **#838 S-SCREEN** (role:sim, after #836 for step 7b): §5, the `SetScreen` command, `SmokeLaunched.drill`,
   `--drill screen`, T-DRL-8, T-DRL-9.
4. **#839 S-CASUALTY** (role:sim, after #836 for step 7b and `lastShotAt`): §6, `--drill casualty`, T-DRL-10..12,
   T-DRL-13 (drag part), T-SLICE.
5. **#840 U-DRILLS** (role:unreal, after the sim issue each part reads): §10 H-1..H-8 and the animation cues; H-1
   needs no sim change and can go first.
6. **Post-slice, not ai-ready:** #841 the commander sets `screenMoves` on assault legs (measure with the AI soak);
   #842 voice callouts; #843 the campaign counts the battle's wounded and dragged casualties. A `role:lead`
   validator check for `far_m > ahead_m` only if the loader's check turns out not to be enough (not filed).

## 13. Measured (prototype on #810's rules; detail in `docs/research/45-soldier-drills.md` §4)
Slice, AI vs AI, ADC share of decided games; base = main with #810's designed rules switched on (#821–#823 are not
built yet), which reproduces `formations.md` §13.6 exactly on seeds 1–600 (306–292, 2 draws).

| Seeds 1–600 | ADC % | Mean dead | Reactions, bounds / match |
| --- | --- | --- | --- |
| base (no drills) | 51.2 | 107.9 | 0, 0 |
| react only (§3) | 52.4 | 108.4 | 43.6, 0 |
| bound only (§4) | 49.0 | 108.2 | 0, 29.0 |
| react + bound, rushers keep the pinned crawl | 44.7 | 109.1 | 44.5, 26.8 |
| **react + bound as designed** (rushers scramble) | **49.9** | 108.4 | 44.1, 26.7 |

Seeds 601–1200 (disjoint, same builds): base 52.2 % (313–287, mean dead 108.4), react + bound as designed 47.0 %
(282–318, 108.5; 43.5 reactions and 27.1 bounds a match). Over all 1,200 seeds: base 51.7 % (619 of 1,198 decided),
drills 48.5 % (581 of 1,199): the drills lean the slice about 3 points toward EDP (−1.3 on the first set, −5.2 on the
second; one set's standard error is about 2 points), and both sets stay inside the 44–52 % band. The moving men
under fire who stand in the open (rank 0) fall from 52.1 % to 49.1 % on seeds 601–1200.

§5 (smoke on the move) is the player's option and the AI does not use it, so the soak cannot see it; §6 (wounded,
crawl, drag) changes no rule but the drag, which needs a quiet moment (about a third of casualties get one within
30 s, research §4.3). Each sim issue soaks the slice again (T-SLICE) on the rules as built.

## 14. Rulings after the build (#873)
Two points the sim lane raised while building #836 and #837. Both were measured with a scratch prototype of main
`03f2de2` (switches off reproduce main's 40 seeds exactly), slice AI vs AI, seeds 1–1,200, `stage_m` 200 (before
`slice.md` §9.11 moved it). Main on those seeds: ADC 534 / EDP 666 (44.5 % of decided).

### 14.1 Blasts and "shot at" (#836)
**As built:** only a small-arms or MG shot (`fire()`) marks a squad shot at (§1). A direct HE round (a tank or IFV
firing HE at men, `World::fireHe`), an indirect round (mortar) and a demolition charge all go through `blast()`,
which suppresses but marks nobody: a squad on the move under tank HE does not react or bound.

**Ruling:**
- **Direct HE should mark, as a rifle shot does:** the targeted man's squad, and every squad with a man the burst
  suppresses (`> 0` points; the near-miss case), contact shooter = the firer. It is direct fire from a vehicle the
  men can see; "react to contact" is the drill, and the contact mark points at the vehicle.
- **Indirect rounds and charges never mark.** The drill for indirect fire is to keep moving out of the beaten
  zone, not to go to ground for 3 s where the rounds land, and the "shooter" is a mortar out of sight, so a
  contact mark would show the player where it is (`hud.md` §8.3).
- **Not for the slice.** Measured, direct-HE marking moves the slice 44.5 % → 43.4 % (521 / 679; 183 of 1,200
  winners change), about one point toward EDP and inside one set's noise. The slice is tuned on the rule as built;
  the change is filed as **#896** (`role:sim`, Post-slice, not ready to start) with its tests (T-DRL-14), and
  the slice is soaked again when it lands. **Realism vs fun:** realistic; a tank's HE is the fire a squad
  most needs to see its men react to, which is the case for building it after the playtest.

### 14.2 Rushers and suppression (#837)
**As built (§4 "Rushers"):** a rusher ignores his suppression state's `speed_mult`, so under *sustained* fire a
bounding squad can reach a far point sooner than a walking squad whose men are suppressed (0.75) or pinned (0.2).
§9's `--drill bound` arithmetic ("about 1.7 m/s against the 2.2 m/s walk") left suppression out: it holds only
for unsuppressed men.

**Ruling: keep it as built.** That a bounding squad beats a suppressed walker under fire is the point of the
drill, not a bug: fire and movement exists because men who walk upright under fire are pinned or shot, while
short rushes covered by the other team's fire get across. Measured, the alternative (a pinned rusher keeps the
pinned crawl, 0.2) moves the slice 44.5 % → 41.8 % (502 / 698; 314 winners change; per 600 seeds 40.5 / 43.2 %),
the same direction #820's prototype found (§13: 44.7 %), and a pinned rusher would cross his 15 m at
3.3 × 0.2 = 0.66 m/s, about 23 s upright in the open instead of 4.5 s. **Realism vs fun:** fun first; a pinned
man in reality stays down until the fire slackens, and the bound's other team firing is what earns him the
rush. He still fights as pinned once down (posture `pinned`, `acc_mult` 0.3, §4.1). The `--drill bound` "must"
(slower to y = 600 than without bounding) holds for an unsuppressed squad; under sustained fire the bound is
the faster way across, by design.
