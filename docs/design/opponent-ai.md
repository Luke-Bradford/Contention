# Opponent commander AI for skirmish, control mode (v1: #200 designed)

*Core (§2–6, §8) built in #207 (PR #229); the sim's readings of ambiguous wording are now written into
§4.3, §5.5, §6.3, §6.4 and T-AI-3, 5, 6 (#230). Smoke and mortars (§7, #208) and the Unreal side (#209)
are still to build (§12); vehicle dischargers fire on a close AT threat only, not on being hit (§7.1,
#291). A `Vehicle` holds at its start until the first attacking squad is on the stage line (§5.5,
§14.4, #305; build #311). Numbers:
`data/combat_rules.json` → `ai` (schema `data/schema/combat_rules.schema.json`). Background and sources:
`docs/research/20-skirmish-ai.md`. Rules it drives: `scenarios.md` (points, tickets), `orders.md` (the
order set), `combat.md` §2 (spotting), §4 (suppression), §6 (smoke), `indirect-fire.md` (mortars),
`formations.md` §10–11 (paths, taking cover). AI vs AI balance on map 01, measured: §14 (#231).
The player hands groups of their own squads to this commander with a Take or Hold task: `delegation.md` (#268).
A rifle squad holding a point garrisons the building on it and leaves when it is untenable: §5.7, measured §14.9
(#1051; research `docs/research/50-ai-garrison.md`).
A commander behind or ahead on points sends a second wave (§5.6, #337; build #347); from 10:00, at 1–1 with a
point still neutral, both do (stalemate, §5.6, #348; build #361).*

Design aim: **a sparring partner for the grey-box, not a genius.** On map 01 it takes the village, keeps a
squad on its home point, masses its squads before it assaults, pulls pinned squads back, keeps its tank out
of the village streets and its anti-tank team quiet until a tank shows up. It plays by the player's rules:
it knows only what its side has spotted, and everything it does is an ordinary `Command`. **Fun first**: a
predictable-enough opponent you can read and beat, with a little randomness in its approach so it is not
the same every time. Realism comes from the order set and the combat rules it uses, not from cleverness.

## 1. Terms
| Term | Meaning |
| --- | --- |
| tick | 1/20 s; "N s" in data means `round(N × 20)` ticks |
| commander | one AI controller for one player (`PlayerId` P). A match may have 0, 1 or 2 |
| think | one decision pass of a commander (§4.1). Commands are only made in a think |
| me / enemy | the commander's player P / every other player that owns squads |
| living squad | a squad of P with at least one living member |
| line squad | a living squad of P whose unit `role` is `rifle`, `recon` or `engineer`, or a generic (no unit type) squad: the squads that capture. Engineers also breach held houses in an assault (R4b, `engineers.md` §11, #326; built in #449, opponent commander only: a delegated group never breaches) |
| team | a living squad of P with role `mg` (support) or `at` (anti-tank) |
| mortar | a living indirect squad of P (`indirect-fire.md` §1) |
| fighting vehicle | a living squad of P whose class is `mbt`, `ifv`, `apc`, or `truck` with a weapon |
| spent | a line squad or team with `living / size ≤ spent_frac` (`size` = the unit's size; generic squads: their spawn count) |
| home point | a point whose `owner` at tick 0 (scenario) is P. **Enemy home**: owner at tick 0 is another player |
| centroid | mean position of a squad's living members |
| contact | the commander's memory of one enemy squad (§3.2) |
| mean suppression | mean `soldierSuppression` over a squad's living suppressible members (`combat.md` §4.4; none → 0) |
| standing | **behind**, **ahead** or **even** on points, from the point owners at the think (§5.6) |
| arrived | a squad is `moving == false`, has no path pending, and the tick of its last command from this commander is `< tick()` (the order has run). A careful halt on contact and a `MoveFailed` count as arrived |

## 2. Where it lives (determinism)
- `simcore::Commander` (new `simcore/include/simcore/commander.h`, `simcore/src/commander.cpp`): plain C++,
  no engine headers. Built from `(PlayerId P, const AiLevel&, std::uint64_t seed)`.
- It is **outside `World`**. Each tick the host (simcli, the Unreal subsystem, a test) does, in this order:
  1. submit the human player's commands for this tick;
  2. for each commander in ascending `P`: `commander.update(world)` (reads `const World&`, submits commands
     with `world.submit`);
  3. `world.step()`.
- **Output is only `Command`s**, through `World::submit`, so they land in `World::replay()` like a
  player's. `World::fromReplay` reproduces an AI match **without running the commander**. The world cannot
  tell an AI command from a player's: the same ownership check, validity rules and `OrderDropped`.
- **Commander state is not in `World::stateHash()`** (the world does not own it). `Commander::stateHash()`
  covers all of it (jobs, plan, contacts, last orders, RNG state, level numbers) for tests.
- Randomness only from the commander's own `simcore::Rng`, seeded
  `seed ^ (0x9E3779B97F4A7C15 × (P + 1))` (uint64 wrap-around), where `seed` is the match seed
  (`WorldConfig::seed`). It never touches the world's RNG, so a commander that thinks but draws nothing
  leaves combat rolls unchanged. One draw per new attack plan (§5.3), nothing else.
- Maths in `Scalar`; squads, points and soldiers in index order; ties go to the lower index; no
  unordered containers, no wall clock. Angles are never computed with trig: flanking uses a vector blend
  (§5.3).
- Cost: a think is O(soldiers + squads × points), every 40 ticks; negligible next to spotting.

## 3. What it knows (no cheating)
### 3.1 Reads allowed
| Read | Why it is fair |
| --- | --- |
| everything about P's own squads and soldiers (positions, hp, suppression, state, `lastThreat`, pace, fire mode, focus, broken, falling back, path pending, smoke charges, mission state) | the player sees and knows all of its own units |
| enemy soldier i **only while `spottedBy(P, i)`**: position, alive, squad index, unit type (so its role and class), `soldierIsVehicle` | the player's fog shows exactly these (`hud.md` §8.1: body, icon, type) |
| point list (centre, radius, starting owner, name), each point's `owner` and meter `m`, tickets, ticks left, outcome | public: both bars and the point rings are always on the HUD (`hud.md` §8.4, §9) |
| **contested** flag of a point: `presentA > 0 and presentB > 0` | the HUD's deliberate leak (`hud.md` §8.4). Only this boolean, never the counts |
| the map's size; `units.csv`, `weapons.csv` and `combat_rules.json` numbers | public rules |
| the map's buildings (`buildingInfo`: cells, facade, doors, halves, floors) and each one's `buildingState`, `buildingCapacity`, `buildingFloors`, `buildingFallenHalf`, `buildingFireStage`; for its own squads `garrisonState` / `garrisonBuilding` (R4b, §5.7) | the player sees every building on the map, and a house burn or fall in; not who is inside an enemy one |

### 3.2 Contacts (its own memory, like the HUD's ghosts)
At each think, for each enemy squad E with at least one living member spotted by P (in squad order):
`pos` = mean position of those spotted members, `men` = how many, `vehicle` = any of them is a vehicle,
`seen` = now. A contact not updated for more than `contact_memory_s` (120 s, the HUD ghost's life) is
forgotten. A contact is **fresh** while `now − seen ≤ fresh_s` (10 s).

`known(Q, r)` = Σ `men` over remembered contacts with `|pos − Q| ≤ r`. `knownFresh(Q, r)` is the same over
fresh contacts only.

### 3.3 Forbidden
Unspotted enemy soldiers (position, existence, hp), enemy squad counts and compositions it has not seen,
enemy suppression, orders, fire modes and destinations, `presentA`/`presentB` counts, `spottedUntil` of
other players, `World` events, the world RNG, and anything of the grid beyond the map size (no terrain
analysis in M1: the pathfinder picks routes, §10).

### 3.4 Deliberately granted (said here so nobody calls it a bug)
- **`lastThreat` of its own soldiers** is the exact position of the shooter, while the player only gets a
  bearing (the tracer's last 40 m, `hud.md` §8.3). The sim already uses it for the player's own squads
  (fall-back direction, cover). The commander uses it **only as a direction** (fall back, smoke toward it,
  §6.2); never as an Engage target, a mortar point or a contact.
- **The contested flag** (above), and **the enemy home points** (starting owners are in the scenario file
  and shown on the HUD from tick 0).

## 4. Cadence and reaction
### 4.1 When it thinks
`think_ticks` = `round(think_s × 20)` (2 s → 40). Commander P thinks on ticks where
`tick() % think_ticks == (P % 2) × floor(think_ticks / 2)`: player 0 on 0, 40, 80 …; player 1 on 20, 60,
100 … (two commanders never think on the same tick). Nothing happens on other ticks. Once the match
outcome is not `running`, it never issues a command again.

### 4.2 Reaction delay
Every command a think makes gets `tick = thinkTick + reaction_ticks` (`round(reaction_s × 20)`, 1 s → 20,
at least 1). So a commander sees the world as it was at the start of the think tick and its order runs
1 s later: its reaction to a new event is 1–3 s (cadence plus delay), about a human's. Commands are
submitted in squad index order, at most **two per squad per think** (§6 lists the pairs).

### 4.3 No churn
Per squad the commander remembers `lastGoal`, `lastPace` and the tick of its last command. A `Move` is
sent only when the goal differs from `lastGoal` by more than `reissue_m` (10 m) or the pace differs, or
the squad has left that Move since: at any think where it is broken or falling back (R1, which covers the
commander's own `FallBack`, §6.2) the remembered Move is forgotten. A Move re-plans the path
and restarts set-up and cover, so sending it every think would freeze squads.

**A `Face` does not count as leaving the Move.** The arrival `Face` (§6.4) and the R3 commands (`Engage`,
`SetFireMode`) leave `lastGoal` and `lastPace` as they were. Otherwise the next think would re-send the
same Move, the squad would arrive again, face again, and loop forever (T-AI-8: one Move, one Face, then
nothing for 4,000 ticks).

## 5. Strategy: jobs and the attack plan
Each think, after contacts (§3.2), the commander updates jobs, in this order. **Jobs are sticky**: a squad
keeps its job until a rule below changes it; new jobs only fill gaps.

### 5.1 Jobs
| Job | Who | Goal |
| --- | --- | --- |
| `Guard(H)` | `home_guard_squads` (1) line squads per home point H, not spent | centre of H |
| `Hold(Q)` | `holders_per_point` (1) line squads per non-home point Q owned by P (behind, ahead or at stalemate: only while a fresh contact is near Q, §5.6) | centre of Q |
| `Reinforce(H)` | up to `reinforce_squads` (1) line squads while home point H is threatened (§5.4) | centre of H |
| `Spent` | spent line squads and teams (ahead or at stalemate, a rested spent line squad with `press_spent_min_men` (2) or more living men rejoins the group instead, §5.6) | centre of the point owned by P nearest the centroid (ties: file order); none → where it stands |
| `Attack` | every other line squad: **the group** | the plan's stage or slot (§5.3) |
| `Support` | teams (MG, AT) not spent | §5.5 |
| `Vehicle` | fighting vehicles | §5.5; a carrier with a rider takes its goal from the ride step instead (`transport.md` §12, #324) |
| `Mortar` | mortars | stays where it is; fires (§7, S2) |
| `Idle` | everything else (artillery, AA, drones, unarmed trucks, crews) | none: never ordered in M1 |

Filling, each think, in this order:
1. A squad that died, became spent, or has a job whose point no longer qualifies (a `Hold` point lost)
   loses that job; spent squads get `Spent`. Behind, ahead or at stalemate, §5.6 changes this rule for
   unthreatened `Hold` squads, and (not behind) for spent line squads.
2. `Guard`: for each home point in file order, while it has fewer guards than `home_guard_squads`, take
   the line squad (not spent; job `Attack` or none) whose centroid is nearest the point centre.
3. `Hold`: for each owned non-home point in file order, while short, take first `Attack` squads whose
   centroid is inside its circle, nearest first, then any `Attack` squad, nearest first. Behind, ahead
   or at stalemate, a point with no fresh contact near it gets no holder (§5.6).
4. `Reinforce` (§5.4).
5. Remaining line squads without a job: `Attack`. Teams: `Support`; vehicles: `Vehicle`; mortars: `Mortar`.

"Nearest" is squared distance; ties go to the lower squad index. A scenario without `victory` has no
points: line squads get `Attack` with no target (they hold where they stand), and only §6 applies.

### 5.2 Target choice
Only if the group (`Attack` squads) is not empty. Candidates: every point not owned by P, except an
enemy-owned point when the group has fewer than `min_squads_enemy_point` (2) squads (behind, ahead or
at stalemate: fewer than `second_wave_min_squads` (1), §5.6). With `G` = the
group's centroid (mean of its squads' centroids) and `a` = `aggression`:
```
threat_cost_m = lerp(aggression_curve.threat_cost_m[0], [1], a)      # normal: lerp(80, 0, 0.5) = 40
cost(Q) = |G − Q| + threat_cost_m × known(Q, threat_radius_m)
        − (retake_bonus_m if Q is a home point of P, else 0)         # lost home: 300 m closer
```
The lowest cost wins (ties: file order). **Hysteresis:** the current target is kept unless it is no
longer a candidate (captured, or the group got too small) or another candidate costs less than
`cost(current) − switch_margin_m` (100 m). A new target starts a new plan (§5.3).

### 5.3 The attack plan: stage, then assault
On a new target Q:
- `u` = `normalise(Q − G)`, `v` = `(−u.y, u.x)`. **Flank draw** (the only RNG use): `x = rng.unit()`;
  `f = −flank` if `x < 1/3`, `0` if `x < 2/3`, else `+flank` (`flank` 0.7, about 35°). `u' = normalise(u +
  f·v)`, `v' = (−u'.y, u'.x)`.
- **Stage point** `S = Q − u' × stage_m` (150 m since #873, §14.8; 200 m before), clamped into the map (edge cell centres, like a Move).
- Phase = `Stage`. With the group's squads in index order, `k` = 0..n−1:
  - squad k's stage goal = `S + (k − (n−1)/2) × frontage_m × v'` (40 m apart), clamped;
  - squad k's slot = `Q + (k − (n−1)/2) × slot_spacing_m × v'` (10 m apart, so up to 5 squads stay
    within a 30 m point circle).
  When the group changes size, goals are recomputed with the new `n` (§4.3 decides if a Move is sent).
- **Pace in `Stage`:** `careful` if `knownFresh(stage goal, careful_within_m)` > 0 (300 m), else `normal`.
  A careful move halts on contact (`orders.md` §3 rule 4) and that counts as arrived: the squad fights
  from where it found the enemy, in cover (`formations.md` §11.2 reason 5).
- **Stage → Assault** at the first think where both hold:
  1. every group squad has arrived at its stage goal, or `regroup_s` (30 s) have passed since the first
     one arrived;
  2. `groupMen ≥ assault_ratio × known(Q, threat_radius_m)` (living members of the group;
     `assault_ratio = lerp(aggression_curve.assault_ratio[0], [1], a)`, normal 1.5), **or** `max_wait_s`
     (45 s) have passed since the first arrival.
  Rule 2's time-out is **fun first**: an AI that waits forever for odds it never gets is boring, and the
  bleed (`scenarios.md` §4) punishes the side holding fewer points anyway.
- **In `Assault`:** each squad's goal is its slot, pace `normal` (shoots on the move). The plan ends when
  Q's owner becomes P: §5.1 rule 3 turns the nearest squads into holders, the rest choose the next target.

### 5.4 Home under threat
A home point H is **threatened** at a think if any of: it is contested (§3.1); its owner is not P; its
owner is P and `m` moved toward the enemy since the last think (side A: `m` fell; side B: `m` rose);
`knownFresh(H, threat_radius_m)` > 0. While threatened, up to `reinforce_squads` line squads with job
`Attack` (nearest to H first) get `Reinforce(H)`; pace `fast` if the squad's centroid is more than
`threat_radius_m` from H, else `normal`. A reinforcement returns to `Attack` after H has been not
threatened for `regroup_s` (30 s). A home point lost while the group exists is pulled into target choice
by `retake_bonus_m`.

### 5.5 Supports and vehicles
- **`Support` (MG and AT teams):** goal = the plan's stage point `S` while a plan exists; else the centre
  of the point owned by P nearest the group's centroid (no group: nearest the squad's own centroid); else
  where it stands. They do not assault: the MG
  shoots from the stage line while the group goes in.
- **`Vehicle`:** goal as `Support`, then **stand-off**: if the goal is within `vehicle_standoff_m` (150 m)
  of the centre C of any point not owned by P, the goal becomes `C + normalise(goal − C) × vehicle_standoff_m`
  (first such point in file order; goal = C exactly → `C − u' × vehicle_standoff_m`). **Realism and fun:**
  a tank in the village street dies to the first rocket (`maps.md`: within 15 m of infantry); one 150 m back
  supports with its gun and is the player's problem to flank.
- **`Vehicle` waits for the infantry (#305):** while a plan exists, is in phase `Stage`, and its
  `firstArrival` is unset at the start of the think (no group squad has yet arrived at its stage goal,
  §5.3), a `Vehicle` has **no goal**: R5 sends it nothing, so it stays where it is (a Move it is already
  carrying out runs on). From the first think that starts with `firstArrival` set, its goal is as above
  (S, then stand-off). `firstArrival` is set inside a think after the goals are computed (§5.3 runs last),
  so the vehicle's first Move goes out one think later than the arrival that set it. R3 (`Engage`) and the
  dischargers (§7) are unchanged: a holding tank still fights what it sees. Applies to every `Vehicle`, both
  sides; a plan that restarts (new target) clears `firstArrival` and the vehicle holds again. With no plan,
  as before. **Realism:** in an infantry attack the tanks join the support-by-fire element as the assault
  element closes; a tank alone at the stage point, minutes ahead of its riflemen, is anti-tank bait.
  **Fun:** without it the Ardent sat alone at ADC's stage point from tick ≈ 900, 2–3 minutes before ADC's
  infantry, and shelled EDP squads walking in the open 415–700 m away; in one seed of 20 it made 33 of the
  match's 39 kills (§14.4).
- **Recon teams (#325) stay line squads** (§1) and go with the group: their longer eye (`combat.md` §2.6,
  600 m) spots for the whole side and makes points observed for the mortar (§7). No observation-post job:
  taking recon out of the group was measured and costs ADC 15 slice wins in 100 (research
  `34-recon-optics.md` §4), and choosing a hidden spot with a view needs terrain analysis this commander
  does not have (§3.3). Their low stationary posture is for the player.

### 5.6 Second wave: behind or ahead on points, or a late stalemate (#337, #348)
**Standing**, worked out at each think before §5.1's rule 1: `mine` = points whose `owner` is P, `theirs`
= points whose `owner` is another player (neutral points count for nobody; owners are public, §3.1).
- **behind:** `mine < theirs`;
- **ahead:** `mine > theirs` and `theirs ≥ 1`;
- **stalemate** (#348): neither of those, the scenario has `victory`, at least one point has no owner
  (neutral), `stalemate_after_s` > 0, and `now ≥ stalemate_ticks` with `stalemate_ticks` =
  round(`stalemate_after_s` × 20) (600 s: tick 12,000). `now` is the `World` tick, so match time. Player 1
  thinks on 20 + 40k, so its first stalemate think is at 12,020; player 0's is at 12,000;
- **even:** anything else, including a scenario without `victory`, and level with no neutral point left.
  Nothing below applies.

The standing reads no tickets: the point count is what makes tickets bleed (`scenarios.md` §4), so it is what
the commander answers. It reads the clock for stalemate only (the time left is public, §3.1). Stalemate is
worked out from `now` and the owners at each think, so it adds no commander state.

**While behind, ahead or at stalemate:**
1. **Unthreatened holders join the group.** In rule 1 (§5.1), a `Hold(Q)` squad goes back to `Attack`
   (point none) when `knownFresh(centre of Q, threat_radius_m)` = 0: no fresh contact within 150 m of Q. In
   rule 3, a point Q with `knownFresh(centre of Q, threat_radius_m)` = 0 gets no holder. A point with a fresh
   contact near it keeps its holder, or gets one, exactly as before. `Guard` (home points) and `Reinforce`
   do not change.
2. **One squad may go for an enemy point:** in target choice (§5.2), `second_wave_min_squads` (1) replaces
   `min_squads_enemy_point` (2).

**While ahead or at stalemate:**
3. **Spent squads press.** In rule 1, a spent **line** squad with `living ≥ press_spent_min_men` (2) and
   `now ≥ restUntil` (§6, R1/R4) gets `Attack` (point none) instead of `Spent`. Spent teams stay `Spent`.
   Checked every think, so the squad is `Spent` again at the first think where P is neither ahead nor at
   stalemate.
   `press_spent_min_men` = 0 turns this off.

**Rule 1 with §5.6, per squad in index order, the first that applies:** no living member → no job; spent →
`Attack` under 3, else `Spent`; `Hold(Q)` and Q's owner is not P → `Attack`; `Hold(Q)` released under 1 →
`Attack`. Rules 2–5 then run as before (rule 3 with 1's exception). Released squads are in the group at once,
so the same think's target choice (§5.2) and plan (§5.3) count them; a new target is a new plan with its one
flank draw (§2).

**What it does.** *Behind*, the commander counter-attacks: the squads it kept on quiet points walk to the
enemy point that costs least (§5.2: distance, plus 40 m per known enemy man near it), alone if need be, and the
supports and vehicles follow the plan as always (§5.5). *Ahead*, it presses: the same, plus its rested
remnants of two or more men, toward the enemy's last points; 3 points to 0 bleeds the loser three times as
fast (`scenarios.md` §4). *At stalemate* (1–1 or 0–0 with a point still neutral, from 10:00), both
commanders act as if ahead: unthreatened holders and rested remnants form a group and go for the point that
costs least, usually the neutral one (§5.2). Whoever takes it is then ahead and presses; the other is behind
and counter-attacks. *Even* (before 10:00 with a point neutral, or level with none neutral), nothing
changes.

**Why.** **Fun first:** `slice.md` §7 promises minutes 15–30 a comeback window, and a side that has lost the
village fight must try something; and a player who is ahead must not watch eight minutes of an AI that has
given up (#337: no kill in the last 5 minutes of 96 slice matches in 100, both commanders sitting still). The
press gives a player who is behind fights to win at their own point, then an enemy whose squads have left
theirs. **Realism:** economy of force: a point with no enemy seen near it for 10 s needs no garrison while
the reserve is needed elsewhere. **The risk is the player's opening:** an unguarded point can be raided by
squads the AI has not seen; the meter needs 30 s to neutralise it (`scenarios.md` §3), and the AI names a
holder again once it sees enemies within 150 m of the point (rule 3, a fresh contact). Spent squads of the
side *behind* do not rejoin: 2–3 man remnants walking into the guns die for nothing (ALLIN, §14.3) and the
balance moves (§14.6).

**Why stalemate (#348). Fun first:** with only behind and ahead, 13 slice matches in 100 sat at 1–1 with the
village neutral for their last 15–22 minutes and ended on the time limit, often with one side down to its
mortar while the other's 8-man holder watched an empty village; the demo's 12 draws in 100 are the same
(§14.7). Counting 1–1 as behind or ahead from the start strips both sides' points during the opening race
(§14.6); a clock leaves the opening alone (in the slice the first village capture comes at 8:20–9:04,
ticks 9,994–10,885, in the 4 time-limit matches of §14.7 where it was taken at all). 10:00 is the earliest that measures clean: 8:00 tilts the split and brings quiet endings back, 12:00
measures the same as 10:00 and only waits longer (§14.7). **Realism** is thin here and said so: a real
commander does not watch a clock, but one who has held his ground unchallenged while the objective lies
open uses the lull to take it (seize the initiative, research `22-ai-vs-ai-balance.md` §8); 10:00 is the
game's way of saying the lull has lasted.

**Not for delegation** (`delegation.md`): a group commander's task is the player's order; §5.6 is the
opponent commander's only.

**Worked example (slice, seed 1; scratch build of main `f1a4942`, `slice.md` §9.3).** EDP takes the
ridge (tick 5,357), ADC the farm (5,901); ADC's squad 1 (9 men) holds the farm. EDP takes the village at
10,164: ADC is behind (1 point against 2). No EDP soldier has been seen near the farm, so at the next think
squad 1 leaves its `Hold` and joins ADC's group, which goes for the village. EDP is now ahead and presses
toward the farm with what it has left (squad 16, 6–8 men), while its vehicles hold back (§5.5). EDP's
press dies on the way; ADC neutralises the village at 15,895 and captures it at 16,495. Now ADC is ahead
(2 against 1): its rested remnants of 2–3 men (squads 0, 3, 4) rejoin and go for the ridge. ADC wins on
tickets at 28,480, 143 to 0. On main (no §5.6) both commanders sit still after the village fight from
about tick 12,000 and EDP wins on tickets at 21,600, with fewer men alive than ADC.

**Worked example, stalemate (slice, seed 86; main `e7922b7`, after vehicle damage #366, the ATGM balance
#389 and spawn facing #407; #397).** Squad numbers are `slice.md` §4's. ADC takes the farm (tick 5,429),
EDP the ridge (6,673); ADC held one point to none in between, so EDP is on 269 tickets to ADC's 300. **What
makes the stalemate:** the village race (ticks 9,061–10,629) shoots both assault groups to pieces at the
village's edges (ADC's guided mortar and EDP's Drovna and Kordan do most of the killing), and nobody
stands in the village long enough to take it; both plans end (ADC 10,080, EDP 10,540). At 10,640:
- **ADC:** rifle squad 0 (9 men) `Hold`s the farm; rifle squad 1 (2 men) and the recon team (5, 1 man)
  `Spent`; MG team (3) and AT team (2) on `Support`; the guided mortar; the Warden (11), its only vehicle.
- **EDP:** rifle squad 16 (3 men) `Hold`s the ridge; remnants 14 (2 men), 13, 17, 18 and an MG and an AT
  teams (1 man each) `Spent`; the mortar section (4 men); no vehicles.

1–1 with the village neutral is even (§5.6), so nobody moves for 1,360 ticks (68 s). Then:

| Tick | What happens |
| --- | --- |
| 12,000 | ADC's think: **stalemate** (1–1, village neutral, `now` ≥ 12,000). No EDP soldier is fresh near the farm, so squad 0 leaves its `Hold` (rule 1); squad 1 has 2 men and is rested, so it presses (rule 3); the recon team (1 man) stays `Spent`. Target: the village (§5.2, nearest), plan stage; the Warden waits for the infantry (§5.5). |
| 12,020 | EDP's think: stalemate too. Squad 16 (3 men) leaves the ridge, squad 14 (2) presses; target the village. |
| 13,838–13,874 | ADC's Warden kills all 5 of EDP's group east of the village (about (715, 595)); EDP's plan ends at 13,860, and from 13,900 EDP has five 1-man remnants and its mortar. |
| 13,840 | ADC's group goes from stage to assault (§5.3). |
| 14,544–14,784 | EDP's mortar lands on ADC's group on its way in, about (395, 365): 3 of squad 0 (9 → 6), the MG and AT teams, then the Warden. |
| 16,752 | ADC captures the village. Next thinks: ADC (16,760) **ahead**, target the ridge; EDP (16,780) **behind**, with nothing that can go. |
| 17,081–17,460 | EDP's MG gunner and a sapper kill 2 of squad 0 in the village; ADC's mortar and squad 1 kill EDP's 5 remnants at the ridge. From 17,460 EDP has only its mortar. |
| 22,672 | ADC neutralises the ridge: 2 points to 0 with one neutral, so ADC's standing is **stalemate** again (not ahead: EDP holds nothing), which changes nothing (rules 1–3 apply as when ahead). |
| 23,272 | ADC captures the ridge: 3 to 0, nothing neutral, so **even**; the plan ends. |
| 24,480 | ADC wins on tickets, 300 to 0 (20:24). EDP's 269 bleed at 1 per 2 s (40 ticks) at 2 to 1 from 16,752, 2 per 2 s from 22,672, 3 per 2 s from 23,272. |

Hash `c47d718d3a94d1c2`. **Without the stalemate rule** (a data copy with `stalemate_after_s` = 0, the
ablation of T-AI-16) nothing happens after 10,640: ADC wins on time at 30:00, 300 to 269 (`2408645edb15deba`).
Across slice seeds 1–100 on the same build: 10 matches reach 30:00 without the rule, all 1–1 with one point
neutral (in 5 the village was never taken; in 3 it was taken and neutralised again; in 2 EDP holds the
village and ADC has neutralised the ridge); with it, 1 does (seed 66: both groups go at 10:00 and are shot
down, leaving 1-man remnants that no rule moves). The old example (seed 58, pinned to #347's branch) no
longer stalls after #366: it ends on tickets at 22,760 with or without the rule (PR #394).

**This example is illustrative.** Its ticks, seed and hashes are those of main `e7922b7` and move with any
later sim change that touches movement or combat (path smoothing, #411, is next). What it shows is the
rule's behaviour, which does not depend on the seed: 1–1 with a point neutral is even until 10:00, then both
commanders release unthreatened holders and press with rested remnants toward the cheapest point. T-AI-16
(§13) is the proof of the rule; a later refresh only needs a seed that sits 1–1 with a point neutral at
tick 12,000.

### 5.7 Garrisons: a holder uses the building on its point (#1051)
*Designed, not built (sim issue in §12). Research, measurements and sources: `docs/research/50-ai-garrison.md`;
the reach test's oracle: `docs/research/50-ai-garrison-oracle.py`.*

The squad a commander leaves on a point (`Guard` or `Hold`) goes into a building on that point when one is in
reach and looks toward the enemy, and comes out when the building can no longer be held or the job changes.
Everything it does is the player's `Garrison` order and the existing door, slot and exit rules (`buildings.md`
§4–10, `building-fire.md` §7); nothing here changes the `World`. **Realism:** a squad holding a village or a
farm in the open beside empty houses does not look like real troops; doctrine puts a squad in a building with
fields of fire over the ground it holds (research 21 §1, 50 §1). **Fun first:** one squad per point, a building
on the point and facing the enemy, so the player can see where the garrison is and has a reason to bring HE, a
tank, engineers or fire; no clearing, no moving between buildings, no choice of floors.

**Holder.** A squad of P with job `Guard(H)` or `Hold(Q)` whose unit `role` is in `garrison_roles` (`["rifle"]`).
Not engineers or recon teams (§14.9: engineers holding the farm in a house moved the slice 7 points; recon is the
group's eye, §5.5), not teams (MG and AT teams are `Support`, never holders under §5.1), not vehicles or mortars.
Its point is P' (H or Q), with centre C and radius r. A generic squad (no unit type) is never a holder here.
Opponent commander only (`number_` 0, as R4b and the ride step): a group commander (`delegation.md`) never sends
`Garrison`; a squad the player put in a building and handed over stays there as before (`delegation.md` §4.2).

**The threat point T** for P' at a think, the first that exists: the `pos` of the fresh contact nearest C; the
`pos` of the remembered contact nearest C; the centre of the point owned by another player nearest C; the
centre of the neutral point other than P' nearest C (squared distance; ties: lower squad index, then file
order). None of these → no building qualifies. Only reads of §3.1.

**A building b qualifies** for holder s at P' when all hold (b in index order; reads: the static building table,
`buildingCapacity`, `buildingFloors`, `buildingState`, `buildingFireStage`, all public: the player sees a house
burn or fall in):
1. b has a door cell and `buildingCapacity(b)` (its current state's) ≥ n, the living members of s;
2. `buildingState(b)` < `garrison_leave_state` (3: not partly collapsed or ruined);
3. `buildingFireStage(b)` is 0 or 4 (not on fire; the World refuses a burning building anyway,
   `building-fire.md` §7);
4. no other squad of P has b as its recorded garrison building (`garrisonBuilding`, set the moment R4c sends
   the `Garrison`, so two squads in one think never pick the same b, though the first `Garrison` has not run)
   or as its `World` garrison building (`squads()[j].garrisonBuilding` with state not `None`, a squad the
   player put there and handed over): one squad per building;
5. no living enemy soldier spotted by P now stands on a cell of b (a man on a building cell is inside it);
6. **reach and facing:** Tc = the cell of T. Sort b's slots (facade cell × floor, floors 0 to
   `buildingFloors(b)` − 1, its current state's; without the facade cells in the half that fell,
   `buildingFallenHalf(b)` against `BuildingInfo::facadeHalf`, and all of them if that leaves none: the slots
   `World::buildSlotOrder` builds) by the slot order of `buildings.md` §6.2 against Tc (squared cell distance to Tc,
   upper floor first, then y, then x) and take the first n. k = how many of them have their cell centre within
   r of C (`(x − Cx)² + (y − Cy)² ≤ r²` in `Scalar`, as `scenarios.md` §3.1 rule 5). b qualifies when
   `k ≥ max(1, ceil(n × garrison_in_circle_pct / 100))` (50: 4 of 8, 5 of 9).

Rule 6 is the World's own window choice (`buildings.md` §6.2) predicted for a garrison facing T: the men will
sit at the windows toward the enemy, and those windows must be on the point, or the garrison would not count
there (`scenarios.md` §3.1) and the point would be lost with a full house beside it. It picks the buildings
**behind** the point or beside it, whose fronts look across the point at the enemy, and refuses the ones
between the point and the enemy (research 50 §2). **The choice:** of the qualifying buildings, the one with the
most facade cells whose centre is within r of C (ties: lower index). Rule 6 says the garrison faces the enemy
from the point now; the choice takes the house that stays on the point when the fire comes from somewhere else
and the World re-seats the men toward it (`buildings.md` §6.3): choosing by k instead left EDP's garrison with
no man in the circle for 24.5 % of its time inside, this choice for 10.0 % (research 50 §4).

**R4c, the garrison step** (§6: after R4, before R4b and R5; opponent commander only). Per squad, first that
applies:
0. **Before the squad loop**, each think: a squad with no living member loses its record (R1–R5 skip it).
1. **Bookkeeping.** The squad has a garrison of ours on record (`garrisonBuilding` set) and our last command to
   it has not run yet (`lastCmdTick ≥ now`): nothing more; R5 sends nothing. If its state is `Entering`,
   `Garrisoned` or `Exiting`, set `garrisonEntered`. If its state is `None`: if it was never entered and the
   squad is still a holder of `garrisonPoint`, the `Garrison` was refused (at the command step or the door,
   `buildings.md` §4, §5.2) or the World dropped the approach (a fall-back; b caught fire or fell in):
   `noGarrisonUntil = now + regroup_s` (30 s), so a refused squad is not re-sent every think (b itself is
   then usually refused by rules 2–5 anyway). A squad our own leave `Move` took off the approach is no longer
   a holder of that point and gets no wait. Either way the record is cleared and the step goes on.
2. **Inside or on the way** (state `Approaching`, `Entering`, `Garrisoned` or `Exiting`, with a record):
   - `Exiting`: nothing; R5 sends nothing (the exit runs; its stored order is the World's).
   - **Leave** when the squad is no longer a holder of the recorded point (a `Hold` whose point was lost, §5.1 rule 1;
     released by §5.6; spent; any other job), or `buildingState(b)` ≥ `garrison_leave_state`: R4c sends nothing,
     clears `hasLastMove` (§4.3), and R5 sends its `Move` to the job's goal this think. The World turns that Move into
     the exit, by the door nearest the goal (`buildings.md` §10.1), with the Move stored. A squad whose job has no
     goal (an `Attack` with no plan, a `Spent` with no point of ours) stays in until it gets one. A `Guard` keeps
     `Guard(H)` whoever owns H (§5.1), so a garrison on a home point stays in while the enemy takes the ground around
     it: its men still count there (`scenarios.md` §3.1) and contest the point.
   - Else **stay**: R5 sends nothing (no Move, which would empty the house). **Once per entry**, at the first
     think the squad is `Entering` or `Garrisoned` and `garrisonFaced` is false: `Face` at `garrisonT` (the
     threat point of the think that chose b), and set `garrisonFaced`. (A flag of its own: §6.4's `faced`
     keeps its meaning and is not touched.) The World sets the garrison's Q to T and
     seats the men at the windows rule 6 counted (`buildings.md` §6.3, §6.4); after that it re-seats them toward
     whoever shoots, as for any garrison. Without the `Face` the World guesses Q from the enemy's start zone or
     the approach heading (`formations.md` §11.3 rules 3–4), which in the slice left the garrison with no man in
     the circle for 6.1 % (ADC) and 10.0 % (EDP) of its time inside; with it 2.1 % and 5.3 % (research 50 §4).
3. **Not inside, no record:** a holder, not `now < noGarrisonUntil`, with at least one qualifying building: `Garrison`
   at the centre of the chosen building's first cell (row order, `BuildingInfo::cells[0]`), pace `normal`; record
   `garrisonBuilding` = b, `garrisonPoint` = P', `garrisonT` = T, `garrisonEntered` and `garrisonFaced` false; clear
   `hasLastMove`. R5 sends nothing this think. Else R5 as before (the Move to C).

**What it does not do (fire, breaking, the enemy).** Fire: at stage 1 the garrison stays (blind in the smoke,
safe from aimed fire, `building-fire.md` §7); at stage 2 the World drives it out by the back door with a stored
`Stop` (no command), and at the next think R4c's bookkeeping clears the record; b is no longer a candidate
while it burns, so the squad takes the next qualifying building or R5 walks it to C. A garrison that breaks runs
out with the fall-back (`buildings.md` §9; R1), and after R1's rest R4c may send it in again. **One side per
building** (`buildings.md` §5.2), so an enemy is never inside with it. Ammunition is not modelled. While any
member is inside, R2 counts the squad as holding its point (it stays; §6.2) and the commander sends it no
`Smoke` (the World refuses smoke inside, `buildings.md` §6.4; not sending it keeps the command stream clean).

**Attackers.** The group never garrisons in its assault (its squads are not holders); the squad that captures a
point and becomes its holder (§5.1 rule 3) may then go into a building there, like any holder. Against a
garrison the attacker already has its tools: engineers breach a held house in the assault (R4b, `engineers.md`
§11), every rifleman throws grenades into windows (`destruction-v2.md` §7.2), mortars and tank guns fire HE at
what they see, and HE lights timber (`building-fire.md` §5). With both sides garrisoning, AI vs AI now uses all
of them.

**The read API** (§9): `intent().squads[i]` gains `building` (the recorded garrison building, `kNoBuilding`
none); the debug label adds `IN <building id>` after the job while the squad has a member inside.

## 6. Tactics: per squad, each think
In squad index order; the first rule that applies decides, except that R3 may add one command to R5's.

| # | When | Does |
| --- | --- | --- |
| R1 | the squad is broken or falling back | nothing (the sim runs it; `orders.md` §6.2). When it stops being either, `restUntil = now + rest_s` (15 s) |
| R2 | mean suppression ≥ `suppression.states.pinned.enter` (60), not broken | §6.2 |
| R3 | `Support` AT team, or `Vehicle` | §6.3 (Engage / hold fire), then R5 |
| R4 | `now < restUntil` | nothing: it holds and takes cover where it stopped |
| R4c | a holder, or a squad with a garrison of ours on record (opponent commander only, #1051) | §5.7: `Garrison`, stay inside (R5 sends nothing), or leave (R5's `Move`) |
| R5 | the squad has a goal | `Move` per §4.3, then once per arrival `Face` (§6.4) |

### 6.1 Commands per think
At most two per squad: `Engage` or `SetFireMode` (R3) plus `Move` or `Face` (R5); or `Smoke` plus nothing
(§6.2); or one `Garrison` or one `Face` from R4c (§5.7), with R5 sending nothing. In the order listed.

### 6.2 Pinned squads (R2)
`T` = the threat point, first that applies: the `lastThreat` of the living member with the highest
suppression that has one (ties: lower index); the `pos` of the nearest fresh contact to the centroid;
none.
- **On its point:** a `Guard`, `Hold`, `Reinforce` or `Spent` squad whose centroid is inside its point's
  circle **stays** (pinned men still hold the point, `scenarios.md` §3.1). So does a squad of the opponent
  commander with a member inside a building (`Entering`, `Garrisoned`, `Exiting`; §5.7, #1051): a pinned
  garrison keeps its windows, and the commander sends it no `Smoke` (refused inside, `buildings.md` §6.4).
  Otherwise, with smoke (S2, after #195):
  `Smoke` at `centroid + normalise(T − centroid) × smoke_throw_m` (20 m) if T exists, it has charges and
  `tick ≥ smokeReadyTick`.
- **Everyone else:** with smoke available as above (S2), `Smoke` first; at the next think, if still
  pinned, `FallBack`. Without smoke (S1, or none left): `FallBack` at once. After the run, R1's rest.

**Realism:** a pinned attack squad that stays is shot to pieces (`combat.md` §4.5); this is what the
player is taught to do with R and B. The commander uses the same keys.

### 6.3 Anti-tank fire control and engaging vehicles (R3)
- `E` = the enemy squads with a living member spotted by P **now** that are vehicles (`soldierIsVehicle`),
  whose nearest spotted member is within the squad's longest weapon `range_m` of its leader.
- **AT team:** if E is not empty: `Engage` the one whose nearest spotted member is nearest the leader
  (squared distance; ties: lower squad index), unless it is already the focus **and** the fire mode is
  not `HoldFire`. (`SetFireMode HoldFire` keeps the focus, `orders.md` §4.3: a team that held fire after
  losing sight of a tank still has that tank as its focus, so when the tank shows again the commander
  re-sends `Engage` to open fire.) If E is empty and the
  fire mode is not `HoldFire`: `SetFireMode HoldFire`. So an AT team never wastes missiles on riflemen nor
  gives itself away; it opens up when armour is in range.
- **Vehicle:** the same `Engage` rule against E (tank against tank first); never hold fire.
- **Never Engage the unseen:** the target always has a member spotted by P at the think tick. (The sim
  accepts an Engage on an unseen squad, `orders.md` §4.3; the commander never sends one.)

### 6.4 Face on arrival (R5)
Only at a think where R5 sends no `Move`. Once after each arrival (a per-squad `faced` flag, cleared each
time the commander sends that squad a `Move`; a `Face` re-slot is not a new arrival) of a squad with job `Guard`, `Hold`, `Reinforce`, `Spent`, `Support`, or `Attack`
in phase `Stage` (infantry only; vehicles keep their hull pointed by the drive; `arcs.md` §8, designed #912,
adds listed vehicles and a re-face rule for directed teams): the facing point `F` =
the `pos` of the nearest fresh contact to the centroid; else the nearest enemy home point's centre; else
none. If F exists and `dot(heading, normalise(F − leader)) < face_min_cos` (0.7071, 45°), send
`Face(F)`. A `Face` re-slots the squad and its men re-pick cover facing F (`orders.md` §5).

**The check is spent even when no `Face` goes out.** At the first think after an arrival where the squad
qualifies (job as above, infantry), `faced` is set whether or not a `Face` is sent (no F, or already
within 45° of it). A contact that appears later does not turn the squad until its next arrival: a guard
in cover stays as it is (T-AI-3: squad 0 gets no command from tick 41 to 1,100). Its men still shoot at
a contact in range whatever the squad's heading (targets are picked per man, `orders.md` §4.1), and if
the fire pins it, R2 takes over. **Fun first:** a guard that re-faces every time a contact flickers in
and out of sight would leave its cover over and over (a `Face` gives cover up, `formations.md` §11.5);
one look per arrival is predictable and readable.

### 6.5 Fire modes, paces, orders used
| Order | When the commander uses it |
| --- | --- |
| Move normal | most legs; the assault (fires on the move) |
| Move careful | a stage leg toward fresh contacts (§5.3) |
| Move fast | a reinforcement from more than 150 m (§5.4) |
| Stop | never (arrival and careful halts already take cover) |
| Engage | AT teams and vehicles against spotted vehicles (§6.3) |
| Fire at will | default; nothing to send |
| Hold fire | AT teams without an armour target (§6.3) |
| Return fire | not in M1: the AI has no ambush or scouting job yet |
| Face | once per arrival (§6.4) |
| Fall back | pinned squads not holding a point (§6.2) |
| Garrison | a holder with a building on its point that faces the enemy (§5.7, #1051) |
| Smoke | pinned squads, S2 (§6.2); vehicle dischargers, S2 (§7) |
| Fire mission | mortars, S2 (§7) |

## 7. Smoke and mortars (S2: after #186, #195, #196)
Rules that need commands not built yet. The S1 commander leaves them out; nothing else changes.
- **Grenades:** §6.2.
- **Vehicle dischargers (#291: anti-tank threat only):** a `Vehicle` with charges and
  `tick ≥ smokeReadyTick` fires them when a living enemy soldier whose unit role is `at` is spotted by P
  (`spottedBy(P)`) and at most `discharger_at_m` (400 m) from the vehicle's leader (exactly 400 m counts).
  Being hit is **not** a trigger (§7.1). The threat point T is the nearest such soldier's position (ties:
  lower soldier index). Commands, at that think: `Smoke(T)`, then a `Move` to `leader − normalise(T −
  leader) × discharger_back_m` (100 m straight away from T, behind the screen, pace normal; if T is the
  leader's own position, `normalise` falls back to the heading, so it backs off along −heading), clamped
  to the map; then `restUntil = now + rest_s`, so R5 does not send it forward again for 15 s. A `Vehicle`
  honours `restUntil` in R5 like any squad (only the dischargers set it: vehicles are not suppressible).
  This is the one think where a squad gets `Smoke` and `Move` together. The rule is checked again at
  every think: while an AT soldier is still spotted within 400 m, the vehicle smokes and backs off again as
  soon as the discharger cooldown is over, until its charges are gone (2 per battle, `combat.md` §6).
- **Mortar HE:** a `Mortar` with no mission active (and not broken) picks the remembered contact with the
  most `men` whose `pos` is within its weapon's `[min_range_m, range_m]` of the tube and was seen within
  `fresh_s` (ties: nearest the tube, then lower squad index). **Danger close:** skip a contact with any
  living soldier of P within `spread_first_m + outer_m` of its `pos` (`he.weapons`; `mortar_120`: 60 + 28 =
  88 m). Send `FireMission(pos, HE)`. Only spotted-then-remembered contacts: never a `lastThreat`. A `pos`
  inside a house is observed when one of P's men sees that house (`indirect-fire.md` §1.1, #1208); the
  pick itself does not look at observation.
- **Mortar smoke:** at the think a plan goes `Stage → Assault`, a mortar with a smoke shell (`smoke.shells`)
  fires `FireMission(pos, Smoke)` at the contact with the most `men` within `threat_radius_m` of the target
  (no danger-close rule: smoke hurts no one). That think it sends no HE. **"Smoke the enemy's eyes"**
  (`combat.md` §6.5).

### 7.1 Why being hit does not pop smoke (#291, lead ruling during #208)
v1 of this section also fired the dischargers when (a) the vehicle's hp fell since the last think, with T
the nearest fresh contact, else 50 m ahead. Built that way (PR #294), T-AI-12 failed its kill-share bound
in seeds 9 and 14 (`docs/research/22-ai-vs-ai-balance.md` §5):
- only ADC's tank ever smoked, in 13 of 20 matches at tick ≈ 80, right after the Kordan's first hit in the
  opening ≈ 950 m tank duel. With no fresh contact, T was 50 m ahead: **its own screen blinded its own duel
  shot** (seed 14: the Kordan survived and took 35 of 45 kills), or it backed off from the fight it was
  winning (seed 9: 32 of 44);
- no `stage_m` from 150 to 250 m passed every bound with (a) in.

**Realism:** real crews pop smoke against a missile launch or an ambush at short range, to break the
gunner's sight; in a long-range gun duel the first hit decides it and a screen in front of your own gun
only helps the enemy. **Fun:** a tank that hides behind smoke the moment it is scratched makes tank duels
a coin toss and lets the other tank run up the kills. So for M1 the only trigger is a spotted AT soldier
within 400 m: the case the player can see coming and plan around (a tank backing off from an AT team in a
treeline is readable). Results with the AT trigger only: ADC 8, EDP 9, 3 draws, village 11, top share
0.57, all bounds pass.

**Candidate, not in M1 (PO taste call):** add back (a′): "its hp fell since the last think **and** the hit
came from a weapon of kind `atgm` (fired by any unit), or from a shooter within `discharger_at_m`". T = the
shooter's position. Needs one piece of `World` state the commander does not have today: per vehicle, the
tick, shooter position and weapon kind of the last hit taken (the crew knows the direction and roughly
the range of what hit it; not the shooter's identity unless it is spotted). Design note to write before
building: a 950 m duel round from a tank gun (`kind` not `atgm`, beyond 400 m) still never triggers it,
which is the point. Measure it with T-AI-12 before merging.

## 8. Data: `combat_rules.json` → `ai`
```json
"ai": {
  "default_level": "normal",
  "aggression_curve": {"assault_ratio": [2.0, 1.0], "threat_cost_m": [80.0, 0.0]},
  "levels": {"normal": { ...the keys below... }}
}
```
`aggression_curve.*` = `[value at aggression 0, value at aggression 1]`, linear between.

| Key (`levels.normal`) | Value | Meaning, and why this number |
| --- | --- | --- |
| `think_s` | 2.0 | decision cadence (`03` research: commander 0.1–1 Hz; 0.5 Hz is responsive enough for squads that take 5–10 s to do anything) |
| `reaction_s` | 1.0 | command delay (§4.2): with the cadence, 1–3 s from event to order, a human's reaction |
| `aggression` | 0.5 | 0 cautious … 1 reckless: drives `assault_ratio` (1.5) and `threat_cost_m` (40 m per known enemy). On map 01 the odds test never binds (§14.2), so this changes nothing there yet |
| `home_guard_squads` | 1 | one squad per home point: enough to contest (any enemy present freezes the meter) |
| `holders_per_point` | 1 | same reason for captured points |
| `reinforce_squads` | 1 | one extra squad answers a threat to home; more would strip the attack |
| `min_squads_enemy_point` | 2 | never attack an enemy-owned point with one squad (needs neutralise + capture, 60 s, under fire) |
| `contact_memory_s` | 120.0 | as the HUD's ghost life (`hud.md` §8.2): the AI forgets no faster or slower than the player's screen |
| `fresh_s` | 10.0 | "just seen": what reacts (careful pace, home threat, facing) |
| `threat_radius_m` | 150.0 | contacts counted at a point: rifle squads within 150 m of it fight for it |
| `retake_bonus_m` | 300.0 | a lost home point is worth 300 m of walking more than another point |
| `switch_margin_m` | 100.0 | hysteresis: no flip-flopping between targets |
| `stage_m` | 150.0 | stage line distance (200 m until #873, §14.8). At 200 m it was half the rifle range (400 m) and rifles hit at 0.22 against 0.35 close in (`weapons.csv`), so the group gathered where the defenders' fire was weaker. Fire at men (#816, `combat.md` §3.6) cut a rifle's chance at a walking man to 0.215 / (1 + (200/150)²) ≈ 0.077 at 200 m and 0.249 / 2 ≈ 0.124 at 150 m, so 150 m still gathers where fire is thin and shortens the walk into the objective by 50 m (≈ 23 s at 2.2 m/s). Not out of sight: a still or careful man is seen at 240 m in the open. **The balance lever on map 01** (§14.2, §14.8): on the slice 150 m gives ADC 51.5 % of 1,800 seeds against 44.9 % at 200 m |
| `flank` | 0.7 | flank blend: about 35° off the direct line |
| `frontage_m` | 40.0 | stage spacing between squads: two squads 40 m apart are not caught by one MG burst (near-miss radius 6 m) yet support each other |
| `slot_spacing_m` | 10.0 | assault slots, 5 squads fit in a 30 m circle |
| `regroup_s` | 30.0 | wait for stragglers at the stage line; also how long a threat must be gone before a reinforcement returns |
| `max_wait_s` | 45.0 | assault anyway after this (§5.3, fun first). Never reached on map 01 (§14.2) |
| `careful_within_m` | 300.0 | slow down when fresh contacts are within 300 m of where you are going (inside rifle range 400 m) |
| `vehicle_standoff_m` | 150.0 | vehicles stay 150 m from the centre of points they do not own (see the note below) |
| `spent_frac` | 0.34 | a rifle squad of 8 is spent at 2 men; a 3-man team at 1 |
| `rest_s` | 15.0 | after a fall-back or a rally, let suppression drain before the next order (`combat.md` §4.2: decay starts after 2 s, doubles after 8 s) |
| `smoke_throw_m` | 20.0 | grenade point toward the threat (inside the 30 m throw range) |
| `discharger_at_m` | 400.0 | a spotted AT soldier this close makes a vehicle smoke (§7): beyond the unguided `at_rocket` (`weapons.csv` `range_m` 300) with a margin for the soldier closing in, and as far as a rifle reaches (`rifle_556` and the other assault rifles: `range_m` 400). Inclusive: exactly 400 m triggers. Not the ATGM's 2,500 m: a tank that smoked at every launcher it saw across the map would blind its own gun all match |
| `discharger_back_m` | 100.0 | back-off distance behind the screen (§7): the salvo's screen sits 26–30 m in front of the vehicle on the line to T (`combat.md` §6.4), so 100 m puts the tank about 130 m behind it, and a rocket team that was more than 200 m away is then out of its 300 m range |
| `face_min_cos` | 0.7071 | Face only when more than 45° off |
| `reissue_m` | 10.0 | no-churn (§4.3): a new goal within 10 m of the last one is not re-sent; well inside a formation's own spread (5 m spacing), so the squad would stand in the same place anyway |
| `second_wave_min_squads` | 1 | behind, ahead or at stalemate (§5.6), the smallest group that may go for an enemy-owned point. 1: the side behind often has one fresh squad left, and a raid by it is the counter-attack (§14.6: with 2, quiet endings rise from 28 to 42 in 100) |
| `press_spent_min_men` | 2 | ahead or at stalemate (§5.6), a rested spent line squad with at least this many men rejoins the group; 0 = never. 2, a pair, not a lone man: 1 and 2 measure the same (§14.6) |
| `stalemate_after_s` | 600.0 | from this match time on, even standing with a point still neutral is stalemate (§5.6); 0 = never. 600 s (10:00): the slice's opening race is over, and 480 s tilts the split and brings quiet endings back while 720 s measures the same as 600 (§14.7) |
| `garrison_roles` | `["rifle"]` | §5.7: unit roles whose holders garrison; each one a line role (`rifle`, `recon`, `engineer`); `[]` = never. Rifle only: with engineers too (they hold the slice farm in 30 of 34 cases on 30 seeds, ADC's combat engineers in the farmhouse) the slice moved from 49.2 to 56.6 % ADC; rifle only measures 49.6 % with the first choice rule and 48.3 % as designed (§14.9). Engineers keep their charges for the assault; recon is the group's eye (§5.5) |
| `garrison_in_circle_pct` | 50 | §5.7 rule 6: at least this share of the n windows the garrison would take toward the threat must be on the point (and at least one). 50: 4 of an 8-man squad, so half the squad stands on the point however the fire moves it. On map 01 (§14.9): 0 changes 28 slice winners of 1,800 (48.5 % ADC); 100 changes 127 (47.9 %), sends ADC's farm holder to the farmhouse instead of the barn (fire drive-outs 100 → 23) but leaves EDP's village garrison with no man on the point for 8.5 % of its time inside instead of 5.3 % |
| `garrison_leave_state` | 3 | §5.7: a garrison leaves, and a building is not chosen, from this damage state (`buildings.md` §19.1: 3 `partial_collapse`, half the capacity; its men took a 0.2 collapse kill roll on reaching it and would take 0.5 at the ruin); 4 = only a ruin, which evicts by itself. Inert on the slice (§14.9: no held or chosen building reached state 3 in 1,800 games); 3 is a realism call: half the house is down, half the men fit, and staying risks the 0.5 roll at the ruin |

**Note on `vehicle_standoff_m`:** 150 m is inside the unguided `at_rocket` range (300 m) but outside the
village's buildings and streets, where an AT team can reach a tank unseen. It keeps the tank from driving
into the point and keeps it close enough to support. A playtest may move it to 300 m; it is data.

Only one level, `normal`, in M1. Easier/harder levels are more entries in `levels` (slower `think_s` and
`reaction_s`, lower `aggression`); the host picks one by name, else `default_level`. **The AI never gets
extra units, vision or resources at any level** (no cheating, research §3).

The `ai` block does **not** join `DataTables::contentHash()`: the world never reads it, and replays carry
the AI's commands, not its settings. `Commander::stateHash()` includes the level's numbers.

## 9. What the player sees
- **Nothing special.** Enemy squads move, fight and take points by the same rules and the same fog as the
  player's. No AI-only markers in a normal match.
- **Debug overlay** (Unreal, for us): `Contention.Debug AI 1` draws, for every commander, ignoring fog:
  a line from each squad's leader to its goal; a label with its job and phase (`GUARD Ridge`,
  `ATTACK Village STAGE`, `ASSAULT`, `REINFORCE`, `SPENT`, `SUPPORT`, `VEHICLE`, `REST`); the plan's stage
  point S and target ring; each contact as a small cross at `pos` with `men`, faded by age. Read API:
  `Commander::intent()` → per squad {job, point index or none, phase, goal, has goal}, plan {target,
  phase, S, `u'`, first-arrival tick}, contacts {squad, pos, men, vehicle, seen}, and `standing` (even,
  behind, ahead, stalemate; §5.6). The label adds `BEHIND`, `AHEAD` or `STALEMATE` after the plan's phase
  while not even. With §5.7 (#1051) each squad also carries `building` (its garrison building of record, or
  none) and the label adds `IN <building id>` (`HOLD Village IN village_church`) while a member is inside.
- **Who is AI:** in `-ContentionBattle` with a scenario that has `victory`, every side other than the
  local player's is AI by default; `-ContentionNoAI` turns it off (sandbox); `-ContentionAI=0,1` makes
  both sides AI (spectate an AI-vs-AI match). `-ContentionAILevel=NAME` picks a level.

## 10. Not in M1
Terrain analysis and influence maps (safest approach, choosing hedges and walls to stand behind: cover at
halts already does the last few metres); more than one attack group; recon and scout jobs; return-fire
ambushes; buildings beyond §5.7's one garrison per held point (clearing room by room, moving between
buildings, choosing floors by threat, garrisons by group commanders or teams); reinforcements and resources;
using tickets and the clock (the AI reads the point count, §5.6, but not the ticket bars or the time left: at
1–1 with fewer tickets it does not attack);
difficulty levels other than `normal`; personalities. Each is data or one more job later.

## 11. Worked example: map 01, AI as EDP (player 1), passive ADC
Demo forces (`scenario_demo.json`): EDP squads 7–10 rifle at (180, 964), (400, 964), (640, 964),
(860, 964); 11 MG (440, 985); 12 AT (600, 985); 13 MBT (522, 990). Home point ridge (690, 720); enemy home
farm; village neutral.
- **Think at tick 20.** Guard of the ridge = the rifle squad nearest it: squad 9 (|(640, 964) − (690, 720)| =
  249 m; squad 10 297 m, 8 380 m). Group = 7, 8, 10, centroid G ≈ (480, 964). Costs (no contacts):
  village |G − (512, 520)| = 445 m; farm is enemy-owned and the group has 3 ≥ 2 squads, cost
  |G − (206, 385)| = 641 m. **Target: village.**
- `u` = (32, −444)/445 = (0.072, −0.997). Straight draw: S = (512, 520) − 200u = (497.6, 719.5); stage
  goals 40 m apart along `v` = (0.997, 0.072): squad 7 at (457.7, 716.6), 8 at (497.6, 719.5), 10 at
  (537.5, 722.4). MG and AT go to S; the MBT holds at its start (§5.5, waits for the infantry) until the
  first rifle squad is on the stage line, then goes to S too (200 m from the village, ≥ 150).
  AT: no vehicle in range → `SetFireMode HoldFire`. All orders run at tick 40.
- Legs (straight line, 1.6 m/s): squad 8, 263 m, arrives first at ≈ 165 s; squad 7, 372 m; squad 10,
  403 m (≈ 250 s). Paths round the hedges at y 800–840 and slower fields add to that. The assault starts
  at most 30 s after the first arrival (≈ 195 s, before squad 10 is in: it goes straight on to its slot);
  slots (502.0, 519.3), (512, 520), (522.0, 520.7); the 200 m from the stage line take ≈ 125 s; the
  capture takes 30 s from the first man in the circle. So the village is EDP's at ≈ 6–8 min
  (≈ 7,000–9,600 ticks) with detours. T-AI-2 allows 12,000.
- The ADC MBT at (502, 30) is seen by EDP infantry in the village (400 × 2.5 × 0.6 = 600 m ≥ 490 m): a
  contact far from every point, so it changes no cost. EDP's AT team at S has it in `atgm_command` range
  (2,000 m; `atgm_light` 2,500 m before #367) only if it spots it, which it does not from S (690 m > 600 m).

## 12. Build order
- **#207 S1 `role:sim`: commander core.** §2–6 and §8 without §7. Needs (all built): map loader, victory (#128),
  orders incl. Face/FallBack (#120). Adds a `World` read accessor `soldierSquad(i)` (the private
  `squadOf_`). Loads `ai` from `combat_rules.json`. simcli: `--ai P[,P]`, `--ai-level NAME`,
  `--passive P` (sends `SetFireMode HoldFire` to all of P's squads at tick 0; used by T-AI-1, 2). Tests
  T-AI-1 to 8. No reference hash changes (no reference run uses `--ai`).
- **#208 S2 `role:sim`: smoke and mortars** (§7). After #186 (fire missions), #195 (smoke), #196 (mortar smoke).
  Tests T-AI-9, 10. PR #294 builds grenades, dischargers (AT trigger only, §7.1) and mortar HE, with
  400 m and 100 m as constants; reading them from `discharger_at_m` / `discharger_back_m` (#291) is a
  follow-up sim issue (same numbers, so no match result changes). Mortar smoke waits for #196.
- **#311 `role:sim`: the vehicle waits for its infantry** (§5.5, #305). After #274 (map props). Test
  T-AI-13; T-AI-12 with bound 4's new wording. Moves the AI vs AI reference hash (commands change), no
  World change. `stage_m` stays 200 m; re-centring to 190 m was a design follow-up after it merged (§14.4), closed by
  #327: 200 m stays (§14.5).
- **#347 `role:sim`: second wave** (§5.6, #337). Reads `second_wave_min_squads` and
  `press_spent_min_men` (both in `Commander::stateHash()` with the other level numbers), adds
  `intent().standing`. Tests T-AI-14, T-AI-15; T-AI-12 must stay green (measured on the scratch build: it
  does, §14.6). Moves the AI vs AI reference hash (commands change); no `World` change, no other reference
  hash moves.
- **#361 `role:sim`: stalemate** (§5.6, #348). After #347. Reads `stalemate_after_s` (in
  `Commander::stateHash()` with the other level numbers; loader range 0..3600 s, as the other seconds), adds
  `AiStanding::Stalemate` (appended, value 3) to `intent().standing`. Test T-AI-16; T-AI-12 must stay green
  (measured on the scratch build: it does, §14.7). Reference hashes: the slice run moves (seed 1 is at
  stalemate between the village's neutralisation at 15,895 and its capture at 16,495; same outcome); the AI vs
  AI run does not (demo seed 1 ends at 9,270, before 10:00); no `World` change, no other run uses `--ai`.
- **Sim `role:sim` (#1051's build issue, filed with the design PR): garrisons** (§5.7). Reads `garrison_roles`,
  `garrison_in_circle_pct` and `garrison_leave_state` (in `Commander::stateHash()` with the other level numbers;
  loader: roles must be line roles, pct 0..100, leave state 1..4); the R4c step; per squad `garrisonBuilding`,
  `garrisonPoint`, `garrisonT`, `garrisonEntered`, `garrisonFaced` and `noGarrisonUntil` in the commander's memo, hash
  and save (new fields; §6.4's `faced` is unchanged); no `Smoke` for a squad with a member inside (§6.2);
  `intent().squads[i].building`. Tests T-AI-17 to T-AI-22 and T-AI-ENG-3 v2; T-AI-12 is unchanged (its world has no
  buildings). Moves the AI vs AI and slice reference hashes (`docs/determinism-runs.md`; in the demo ADC's farm guard
  enters the farmhouse at tick 3,240); delegate and the 9,000-tick passive demo run stay (measured on the prototype,
  research 50 §4); no `World` change, so no other reference hash moves. The debug label (§9) is a one-line Unreal
  follow-up, Post-slice.
- **#209 U1 `role:unreal`:** run commanders in the sim subsystem (§2 order), the switches and the debug overlay
  of §9. After S1.
- **#206 lead `role:lead`:** validator cross-check `ai.default_level` names an entry of `ai.levels` (the schema
  checks the rest); add an AI-vs-AI run to the CI cross-platform hash comparison (T-AI-11). The validator
  check merges before S1 reads the data.

## 13. Tests the sim must pass (T-AI)
"Open grid" = 256 × 256 cells (512 m), no features. Points use the scenario rules with `C` = 600, tickets
300, time limit 36,000, `bleed_ticks` 40 (`scenarios.md` §11). The commander is player 1 (thinks on ticks
20 + 40k, its commands run on 40 + 40k), level `normal`, seed 1, unless stated. "Rifle squad" =
`edp_rifle_squad` (8 men, rifles and a GPMG). Squad indices follow spawn order as listed.

**Spawn point ≠ G.** A squad "at (x, y)" has its leader there; its men spawn in formation around it, so
its centroid (§1) and the group centroid `G` (§5.2) are a few metres off the listed point (a full wedge's
mean sits behind the leader). Stage points and slots are always computed from the measured centroids at
the think tick, never from the spawn point. Stage points written below with `≈` are worked from the spawn
point as a guide; the test recomputes `S = Q − stage_m × u'` from the measured `G` for each of the three
flank draws and compares to 1 cm. Exact goals (a point's centre, a slot with offset 0) are exact.

- **T-AI-1 (determinism, replay):** map 01 demo scenario, commander on player 1, `--passive 0`, 6,000
  ticks. Run twice: identical command logs (every field) and identical `World::stateHash()` and
  `Commander::stateHash()` at the end. `World::fromReplay(world.replay(), 6000)` (no commander) gives the
  same `World::stateHash()`. Same with commanders on both players and no passive side (AI vs AI), 6,000
  ticks. Seed 2 instead of 1 may differ (the flank draw).
- **T-AI-2 (takes the village, keeps home):** map 01 demo, commander on player 1, `--passive 0`. For
  seeds 1–10: the village's owner is player 1 by tick **12,000** (§11: ≈ 9,000 expected); the ridge's owner
  is player 1 at every tick; at tick 12,000 one player-1 line squad has job `Guard` with its centroid
  inside the ridge circle; the EDP MBT's leader is never within 150 m − 1 m of the village centre while
  the village is not owned by player 1. The PR reports the capture tick for each seed.
- **T-AI-3 (answers a threat to home):** open grid, points H (100, 100) r 20 owner player 1 and N (400,
  400) r 20 owner none. Squads: 0 rifle (player 1) at (100, 60); 1 rifle (player 1) at (140, 60); 2 a
  generic 1-soldier squad (player 0) at (10, 500), stationary, never ordered. Expect at tick 40: a `Move`
  for squad 0 to exactly (100, 100) (guard: 40 m from H against 56.6 m for squad 1), and a `Move` for
  squad 1 to its stage point (from the measured G, see above). At tick 1,000 the test spawns a generic
  1-soldier squad 3 of player 0 at
  (100, 100) with 1,000 hp: H is contested from step 1,000. The think at tick 1,020 sends a `Move` for
  squad 1 to exactly (100, 100) at tick 1,040, pace `normal` (its leader is at most 56.6 + 76.8 = 133.4 m
  from H: 960 ticks × 0.08 m from its start; its centroid, a wedge of 8 behind the leader, is within a few
  metres of that and under 150 m). Squad 0 gets no command between ticks 41 and
  1,100. Isolation: without the spawn at tick 1,000, squad 1 gets no `Move` to H before tick 2,000.
  (Squad 2 at (10, 500) is never within 240 m, a stationary infantryman's spot range, of any player-1
  position on these legs: from the three possible stage points ≈ (278.5, 241.1), (391.6, 200.2),
  (209.4, 339.6) it is ≈ 373, 486 and 256 m away, so no contact disturbs the test; a few metres of
  centroid offset still leave about 16 m to spare at worst.)
- **T-AI-4 (AT fire control, never Engage the unseen):** open grid, no `victory`. Squad 0: `adc_mbt`
  (player 0) at (100, 400); the test sends it `SetFireMode HoldFire` at tick 0. Squad 1: `edp_at_team`
  (player 1) at (100, 100). A row of building cells across the map at y = 125 (metres 250–252).
  (a) With the row: the commander's only command in 2,000 ticks is `SetFireMode HoldFire` for squad 1
  at tick 40; no `Engage` (the building blocks LOS, so the MBT is never spotted). (b) Without the row: the
  MBT is spotted from tick 0 (R = 400 × 2.5 × 0.6 = 600 m ≥ 300 m), so at tick 40 `Engage(0)` for squad 1
  and no `SetFireMode`. (c) In every T-AI run, each `Engage` the commander sends targets a squad with a
  living member spotted by player 1 at the think tick.
- **T-AI-5 (knowledge firewall):** open grid with a forest block on cells x 0–59, y 196–255 (metres x
  0–120, y 392–512). Points H (100, 100) r 20 owner player 1, N (400, 400) r 20 none. Squads: 0 a generic
  1-soldier squad (player 0) at (20, 500) (in the forest: keeps player 0 alive); 1 rifle (player 1) at
  (100, 60); 2 rifle (player 1) at (140, 60); 3 a generic 4-soldier squad of player 0, in world X at
  (40, 470), in world Y at (60, 450), absent in world Z. Squads 0 and 3 never move or fire. Over 6,000
  ticks the commander's command logs are identical in X, Y and Z, and so is `Commander::stateHash()` at
  every think. (Every hidden position has ≥ 58 m of forest toward the forest's east and south edges:
  opacity ≥ 58 × 0.02 = 1.16 ≥ 1, never spotted from outside; no player-1 goal is inside the forest.)
  Isolation: world W puts squad 3 at (300, 300) in the open, ≈ 63 m from the straight stage point
  ≈ (278.5, 241.1) and 141 m from N, as **4 unarmed test soldiers with 1,000 hp each** (4 generic 1-hp
  soldiers there are spotted and shot dead between two thinks, so they never become a contact: the
  commander makes contacts only from living spotted soldiers, §3.2): `Commander::stateHash()` differs
  from X's at some think (a contact).
- **T-AI-6 (cadence, no churn):** open grid, one point N (100, 400) r 20 owner none. Squads: 0 a generic
  1-soldier squad (player 0) at (480, 20), stationary; 1 rifle (player 1) at (100, 100). Over 6,000 ticks
  the commander sends **exactly two** commands, both `Move` for squad 1: the first at tick 40 to its stage
  point (≈ `(100, 200)`, `(214.7, 236.2)` or the clamped `(1, 236.2)`, by the flank draw; recomputed from
  the measured G as above), the second, after
  it arrives, to exactly (100, 400) (one squad: slot offset 0). Every command tick is a multiple of 40.
  N's owner is player 1 by tick 6,000: the longest route is the right flank, 178.1 m to the stage point
  plus 200 m to N = 378 m, 4,725 ticks at 0.08 m a tick, from tick 40 plus at most 60 ticks of think and
  reaction at the stage line; the meter starts when the first man is within 20 m of N, and runs 600 ticks:
  ≈ 5,200–5,450 in all. (Squad 0 is ≥ 342 m from every player-1 position: no contact, no Face.)
- **T-AI-7 (pinned: fall back, except on a point):** open grid, point N (400, 100) r 20 owner none, a
  generic player-0 squad at (480, 480) stationary. Squad 1 rifle (player 1) at (100, 100). Before tick 0
  the test sets each member's suppression to 70, state pinned, `lastSuppressedTick` 0, `lastThreat`
  (200, 100). Mean 70 ≥ 60, < 80 (not broken); decay starts only at tick 40, so at the tick-20 think it is
  70. Expect at tick 40 a `FallBack` for squad 1 and no other command; its next `Move` is no earlier than
  the end of its run + 300 ticks (`rest_s`). Second case: N owned by player 1 (home) and squad 1 spawned at
  (400, 100) with the same values: no `FallBack` in 400 ticks (a guard on its point stays).
- **T-AI-8 (Face on arrival):** open grid, points H (100, 100) r 20 owner player 1 and E (400, 100) r 20
  owner player 0. Squads: 0 a generic player-0 squad at (480, 480) stationary; 1 rifle (player 1) at
  (100, 140). Tick 40: `Move` squad 1 to (100, 100) (guard; it walks south, heading (0, −1)). At the first
  think after it has arrived: `Face(400, 100)` (enemy home; dot((0, −1), (1, 0)) = 0 < 0.7071). No further
  command in 4,000 ticks. Isolation: with E owned by none (no enemy home), no `Face`.
- **T-AI-9 (S2, mortar):** open grid, no `victory`. Squad 0 rifle (player 0) at (100, 400), on
  `HoldFire`, stationary; squad 1 `edp_mortar_team` (player 1) at (100, 100); squad 2 `edp_rifle_squad`
  (player 1) at (100, 200) (the observer: 200 m from squad 0, spot R = 240 ≥ 200). At tick 40:
  `FireMission(HE)` for squad 1 at squad 0's mean spotted position (≈ 300 m from the tube: beyond
  `mortar_120`'s 200 m minimum, inside its 7,000 m range; squad 2 is 200 m from it, more than 88 m). Move squad 2 to (100, 360) (40 m from the contact, < 88 m):
  no `FireMission` while it is there. Without squad 2 (nobody sees squad 0): no `FireMission`.
- **T-AI-10 (S2, smoke):** T-AI-7's first case with the squad carrying 2 grenades: tick 40 `Smoke` at
  (120, 100) (20 m toward `lastThreat`); tick 80 `FallBack` (still pinned). With 0 charges: `FallBack` at
  tick 40. (The `Smoke` point is 20 m from the squad's **measured** centroid toward `lastThreat`; (120, 100)
  is worked from the spawn point, the built test measures ≈ (122.6, 92.1): "Spawn point ≠ G" above.)
  Dischargers (§7): an `edp_mbt` commander squad that spots an enemy AT team 200 m away (inside
  `discharger_at_m`): `Smoke` at the nearest living spotted AT soldier and a `Move` 100 m
  (`discharger_back_m`) straight away from it, at the same think. Isolation: the same MBT whose hp drops
  between two thinks with no AT soldier spotted within 400 m sends **no** `Smoke` (§7.1); with an enemy
  rifle squad in the AT team's place (spotted, 200 m, role `rifle`), no `Smoke`.
- **T-AI-11 (soak, reported):** map 01 demo, AI vs AI, seeds 1–10, 36,000 ticks: every match ends with an
  outcome (no hang, no crash); the PR tables winner, reason and end tick per seed and the village's owner
  changes. Seed 1's final hash joins the CI cross-platform comparison (lead).
- **T-AI-12 (soak, asserted; #231, built by #242; v2 #327, to build: #338):** map 01 demo, AI vs AI
  (`--ai 0,1`), level `normal`, seeds **1–40** (v1: 1–20, §14.5 says why), 36,000 ticks each. Count over
  the 40 matches, and per match the `Kill` events by the killer's squad (`soldierSquad(shooter)`). Let
  `decided` = ADC wins + EDP wins (draws left out). Pass when all hold:
  1. every match ends with an outcome (won or draw) by tick 36,000;
  2. **each side wins at least 35% of the decided matches**: integer form `20 × wins ≥ 7 × decided` for
     each side (a run with no decided match passes bound 2). Measured on main `fea7ce9`: ADC 14, EDP 22,
     4 draws; decided 36, 7 × 36 = 252 ≤ 20 × 14 = 280 (ADC 39%). History, seeds 1–20 under v1's "at least
     7 of 20": e2a2d87 ADC 10, EDP 9, 1 draw; PR #294 ADC 8, EDP 9, 3; #305 / `fea7ce9` ADC 7, EDP 12, 1.
  3. **the village is captured** (a `PointCaptured` for it, by either side) **in at least 16** of the 40
     (measured on `fea7ce9`: 27);
  4. **in at most 2 of the 40 matches does a single squad have more than 2/3 of that match's kills**
     (v1: 1 of 20, lead ruling in #274; before that "in every match"). A match's share = the most kills by
     one squad ÷ all `Kill` events of that match (a match with no kills has share 0). Measured on e2a2d87
     (seeds 1–20): highest 25 of 44 = 0.57, seed 6, none over. With map 01's props (#274): seed 13 only,
     33 of 39 = 0.85; with the vehicle waiting for its infantry (§5.5, #305) none over, highest 0.47
     (§14.4). On `fea7ce9`, seeds 1–40 and 1–100: none over, highest 32 of 63 = 0.51 (seed 2).
  Bounds 2–4 are v1's ratios over twice the seeds. Bound 4's allowance stays one match in 20: one
  squad's share can hang on a few ticks (seed 13 with props was a 4-tick race between an MG burst and an
  AT team's shot, #274), so one match in 20 is noise; more is a pattern. Runtime about 26 s in Release
  (measured by #338, PR #342).
  If a change in another lane (#233 take-cover, #208 smoke and mortars) moves a result past a bound, the
  design lane re-measures on 100 seeds first (§14.5): a real shift is re-tuned (`stage_m` first, §14.2);
  the bound is not loosened to fit.
- **T-AI-13 (the vehicle waits for its infantry, §5.5, #305):** T-AI-6's open grid and point N (100, 400)
  r 20 owner none. Squads: 0 a generic 1-soldier squad (player 0) at (500, 500), stationary; 1 rifle
  (player 1) at (100, 100); 2 `edp_mbt` (player 1) at (100, 60). Over 6,000 ticks:
  (a) at tick 40 a `Move` for squad 1 to its stage point (as T-AI-6) and **no command for squad 2**;
  (b) let k be the first think at which `intent().plan.firstArrival` is set (squad 1 has arrived at its
  stage goal; with one squad and no contacts the plan also goes to `Assault` at k). Squad 2 gets **no
  command at any think before k + 40**, and at think k + 40 a `Move` (pace normal) to exactly
  `intent().plan.stage` as it was at k (S is 200 m from N, more than `vehicle_standoff_m`, so no
  stand-off), running at tick k + 60; (c) squad 2's only other command before tick 6,000, if any, is a
  `Move` to exactly (100, 400) at a think after N's owner became player 1 (no plan left, so the goal is
  the nearest owned point, §5.5; N is captured by ≈ 5,450 as in T-AI-6). (Squad 0 is unarmed, like every
  generic soldier, and never spotted: the nearest any player-1 position comes to it is ≈ 385 m, on squad
  1's leg from the right-flank stage point ≈ (214.7, 236.2) to N (that point itself is 389 m away),
  beyond the MBT's 600 × 1.0 × 0.6 = 360 m for a still man and the riflemen's 240 m, with ≥ 15 m to spare
  for formation offsets; so no contact, no Engage and no annihilation.) Isolation: the same run with
  squad 1 removed (no group, no plan, no owned point) sends squad 2 nothing, so (b)'s Move comes from the
  arrival, not from the clock.
- **T-AI-14 (behind: the holder of a quiet point counter-attacks, §5.6):** T-AI-6's open grid, squads and
  point N (100, 400) r 20 owner none, plus two points owned by player 0 at tick 0: **E1** (450, 450) r 20
  and **E2** (40, 480) r 20. Squad 0 (generic, player 0, (480, 20), stationary) and squad 1 (rifle, player
  1, (100, 100)) as T-AI-6.
  (a) Tick 20: `intent().standing` = behind (0 points against 2). Candidates are N, E2 and E1 (one squad is
  enough, `second_wave_min_squads` 1); costs from G ≈ (100, 100): N 300 m, E2 √(60² + 380²) = 384.7 m, E1
  495.0 m, so the target is N and the tick-40 `Move` is T-AI-6's (same seed, same one flank draw).
  (b) N's owner becomes player 1 as in T-AI-6 (by tick 6,000). Let k be the first think at which N's owner
  is player 1. Standing at k: behind (1 against 2); no contact within 150 m of N (none anywhere: squad 0 is
  never within 240 m of a player-1 soldier, T-AI-6), so rule 3 names no holder and squad 1 keeps job
  `Attack`. The plan's target becomes E2 (from G ≈ N's centre: E2 √(60² + 80²) = 100 m, E1 √(350² + 50²) =
  353.6 m) and at think k a `Move` for squad 1 to the new stage point, pace `normal`, running at k + 20. From
  the spawn-point guide G = (100, 400), u = (−0.6, 0.8): straight S = (160, 320); flank +0.7 S ≈ (230.1,
  417.7); flank −0.7 S ≈ (46.6, 280.1) (all inside the map; the test recomputes S from the measured G, as
  "Spawn point ≠ G" above).
  Isolation 1 (even): the same run **without E1**. Tick 20 is behind (0 against 1) and goes to N as in (a);
  at k it is even (1 against 1), squad 1 gets `Hold(N)`, and between k and tick 8,000 it gets **no `Move`**
  (its last Move was to N's centre, slot offset 0; a `Face` is allowed).
  Isolation 2 (a threat keeps the holder): the run with E1 and E2 plus squad 2, a generic 1-soldier squad of
  player 0 at **(100, 505)**, stationary, with 1,000,000 hp (never killed in the test), spawned at tick 0
  after squad 1. It is ≈ 105 m from N (inside `threat_radius_m` 150), 65 m from E2's centre (outside its
  20 m circle), and ≥ 286 m from all three stage points of N (≈ (100, 200), (214.7, 236.2), (1, 236.2)), so
  it is first seen on the assault walk, where the pace is `normal` and does not halt: N is still captured by
  tick 6,000. From k to tick 8,000 squad 1 has job `Hold(N)` at every think and gets no `Move`.
- **T-AI-15 (ahead: a spent squad presses, §5.6):** open grid; points **H1** (100, 100) and **H2** (100, 400)
  r 20 owner player 1, **E** (400, 400) r 20 owner player 0. Squads: 0 a generic 1-soldier squad (player 0)
  at (480, 20), stationary; 1 rifle (player 1) at (100, 100); 2 rifle (player 1) at (100, 400); 3 rifle
  (player 1) at **(100, 230)**, of which the test kills 6 of 8 members (indices 2–7 of the squad; hp 0,
  through `WorldTestAccess`, adding a setter if there is none) before tick 0: 2 living ≤ 0.34 × 8 = 2.72,
  spent; 2 ≥ `press_spent_min_men` 2; never broken or falling back, so `restUntil` is 0.
  Expect at the tick-20 think: `standing` = ahead (2 points against 1); guards squad 1 (H1) and squad 2 (H2);
  squad 3 has job `Attack`, the plan's target is E (a group of one may go for it) and at tick 40 a `Move`
  for squad 3 to E's stage point, pace `normal`. Guide values from G = (100, 230), u = (0.870, 0.493):
  straight S ≈ (226.0, 301.4); flank +0.7 S ≈ (314.0, 219.4); flank −0.7 S ≈ (200.9, 419.0) (recomputed from
  the measured G). Only tick 40 is checked: squad 0 is ≥ 259 m from all three, more than the 240 m a
  rifleman sees a still man.
  Isolation (each run 1,000 ticks; in each, squad 3 gets a `Move` to exactly H1's centre (100, 100) at
  tick 40, its `Spent` goal: H1 is 130 m from it, H2 170 m, and no other `Move` before tick 1,000. 1,000
  ticks is too short for any point to change hands: a capture or neutralisation needs 600 ticks with
  someone on the point, and squad 2 leaves H2 for a stage point 200 m away in run 3):
  1. the test kills 7 of 8 instead (1 living < 2);
  2. **without H2** (1 point against 1: even; squad 2 is then an `Attack` group of one with no candidate,
     E being enemy-owned and the group under `min_squads_enemy_point`);
  3. **H2 owned by player 0** (1 against 2: behind; spent squads of a side behind do not rejoin).
- **T-AI-16 (stalemate: from 10:00 at 1–1 with a neutral point, holders and remnants go, §5.6):** open grid.
  **(a, b) Holder.** Points **N** (100, 400) r 20 owner none, **M** (400, 350) r 20 owner none, **E** (450,
  50) r 20 owner player 0. Squads: 0 a generic 1-soldier squad (player 0) at (480, 20), stationary; 1 rifle
  (player 1) at (100, 100). Run to tick 14,000.
  (a) Tick 20: behind (0 points against 1). Costs from G ≈ (100, 100): N 300 m, E √(350² + 50²) = 353.6 m, M
  √(300² + 250²) = 390.5 m: the target is N and the tick-40 `Move` is T-AI-6's (same seed, same one flank
  draw). E is player 0's from tick 0 (its starting owner) and stays so throughout: no soldier of player 1 ever
  enters its 20 m circle (the nearest any player-1 position comes is ≥ 290 m: the legs to N and to M's stage
  points), so its meter never moves (`scenarios.md` §3); squad 0 need not stand on it. N's owner becomes
  player 1 by tick 6,000 (as T-AI-6; with the same first leg). Let k be the first
  think at which it is. At every think from k to 11,980: `standing` = even (1 against 1, M neutral, before
  12,000), squad 1 has `Hold(N)`, and squad 1 gets **no `Move`** (a `Face` is allowed).
  (b) At the think at **12,020** (player 1's first at or after 12,000): `standing` = stalemate; no contact
  near N (none anywhere: squad 0 is ≥ 332 m from every position below, more than a rifleman's 240 m), so
  squad 1 gets `Attack` and the plan's target is M (costs from G ≈ N's centre: M √(300² + 50²) = 304.1 m, E
  √(350² + 350²) = 495.0 m), and a `Move` for squad 1 to M's stage point, pace `normal`, running at
  **12,040**. Guide values from G = (100, 400), u = (0.986, −0.164): straight S ≈ (202.7, 382.9); flank +0.7
  S ≈ (219.5, 263.8); flank −0.7 S ≈ (257.2, 490.1) (recomputed from the measured G; each is ≥ 104 m from N's
  centre, so §4.3's `reissue_m` does not swallow it).
  Isolation (each to tick 14,000; (a) as above in each, then squad 1 keeps `Hold(N)` and gets no `Move` from
  k to 14,000):
  1. **without M** (1 against 1 with no neutral point: even, never stalemate);
  2. the level with **`stalemate_after_s` = 0** (never);
  3. **a threat keeps the holder:** with squad 2, a generic 1-soldier squad of player 0 at **(100, 505)**,
     stationary, 1,000,000 hp, spawned at tick 0 after squad 1 (as T-AI-14 isolation 2: 105 m from N, inside
     `threat_radius_m`; seen on the assault walk, so N is still captured by 6,000). At stalemate the holder
     stays because the contact is fresh (rule 1).
  **(c) Remnant.** Points **H1** (100, 100) r 20 owner player 1, **H2** (100, 400) r 20 owner none, **E**
  (400, 400) r 20 owner player 0. Squads: 0 generic (player 0) at (480, 20), stationary; 1 rifle (player 1)
  at (100, 100); 2 rifle (player 1) at (100, 230), of which the test kills 6 of 8 before tick 0 as T-AI-15's
  squad 3 (2 living: spent, rested, 2 ≥ `press_spent_min_men`). Tick 20: even (1 against 1, H2 neutral);
  squad 1 `Guard(H1)`; squad 2 `Spent` and a `Move` to exactly (100, 100) at tick 40 (the only owned point).
  No other `Move` for squad 2 until the think at **12,020**: stalemate; squad 2 gets `Attack`, the target is
  H2 (from G ≈ (100, 100): H2 300 m, E √(300² + 300²) = 424.3 m), and a `Move` to H2's stage point, pace
  `normal`, runs at **12,040**: T-AI-14's guide values, straight S = (100, 200), flank +0.7 S ≈ (214.7,
  236.2), flank −0.7 S ≈ (1, 236.2) (clamped). Isolation: `stalemate_after_s` = 0: squad 2's only `Move`
  before tick 14,000 is the one at tick 40.

**Garrisons (§5.7, #1051).** "B at (x0, y0)–(x1, y1)" is one map building, `kind` `house`, `height_m` 7, polygon
the axis-aligned rectangle with those corners, its cells set to `Feature::Building` and the grid's costs rebuilt
(T-AI-ENG-1's rig), with combat rules and constructions as shipped. Every such B has 60 cells (x 50..59 and 6
rows), 28 facade cells, 2 floors, capacity 20 (`buildings.md` §1). Slot positions and the k of rule 6 come from
`docs/research/50-ai-garrison-oracle.py`.
- **T-AI-17 (a holder garrisons a building behind its point, not one in front or out of reach):** open grid; points
  **H** (110, 120) r 20 owner player 1, **E** (110, 400) r 20 owner player 0. Squads: 0 a generic 1-soldier squad
  (player 0) at (480, 20), stationary (368 m or more from H and every cell of B: never seen); 1 an `edp_rifle_squad`
  (player 1; 8 men, role `rifle`) at (150, 120). No contact all run, so T = E's centre (the nearest point owned by
  another player), Tc = (55, 200).
  (a) **B at (100, 92)–(120, 104)**, behind H. The first 8 slots against Tc are on B's facade row facing E (cell row
  51, cells x 53..57, centres (107..115, 103), 17.0–17.7 m from H): k = 8 ≥ 4. Tick 20: squad 1 is `Guard(H)` and gets
  `Garrison` with target exactly (101, 93) (B's first cell (50, 46)), pace normal, running at tick 40; no `Move`.
  `GarrisonEntered` (squad 1, B) by tick 1,200 (the door nearest its centroid is on B's east side, about 35 m away:
  about 16 s at 2.2 m/s, then 8 men at 0.5 s). At the first think at which squad 1 is `Entering` or `Garrisoned`, a
  `Face` at exactly (110, 400) (the recorded T). At tick 1,200 its 8 men hold exactly the oracle's first 8 slots:
  cells (55, 51), (54, 51), (56, 51) on floors 1 and 0, and (53, 51), (57, 51) on floor 1, all within 20 m of H. From
  tick 40 to 4,000 squad 1 gets no command besides the `Garrison` and the `Face`, and `intent()` shows job `Guard`,
  `building` 0.
  (b) **B at (100, 136)–(120, 148)**, between H and E: the first 8 slots are on its row facing E (cell row 73, centres
  y 147), 27.0–27.5 m from H, k = 0. Squad 1 gets a `Move` to exactly (110, 120) at tick 40 and no `Garrison` before
  tick 4,000.
  (c) **B at (100, 200)–(120, 212)**, out of reach (91 m): as (b).
  (d) (a) with squad 1 an `edp_engineers` squad (role `engineer`, not in `garrison_roles`): as (b).
  (e) (a) with `garrison_roles` `[]`: as (b).
- **T-AI-18 (driven out by fire at stage 2, back into the burnt shell when the fire is out):** T-AI-17 (a). At tick
  2,000 (the squad is `Garrisoned`) the test adds 60 fire points to B (`WorldTestAccess::addFirePoints`, between
  steps): class `shell` (as T-FIRE-5's `house`), t_i = 2,000, stage 2 at 2,600, stage 4 at 11,600. Expect: squad 1
  gets no command from tick 2,000 until it is out; on tick 2,600 the World starts its exit (stored `Stop`,
  `building-fire.md` §7) and `GarrisonExited` (squad 1, B) follows by tick 2,700; at the first think after that, a
  `Move` to exactly (110, 120) (no building qualifies: B is on fire), and no `Garrison` from then until think 11,620.
  B's stage 4 comes on tick 11,600: the burnt shell is state 2 (class `shell`'s `burnt_state`), one floor,
  `buildingCapacity(0)` 60 × 4 × 1 / 24 = 10 with the shipped `m2_per_soldier` (T-FIRE-5 uses its own fixture's 40),
  rule 2 passes (2 < 3), and rule 6 on one floor takes row 51's cells x 51..58 (all within 18.4 m of H, k = 8). So at
  think 11,620 squad 1 gets `Garrison` with target exactly (101, 93) again (no wait: it had entered). **Realism:** a
  burnt-out stone shell is still a strongpoint. Isolation: without the fire points, squad 1 gets no command after
  T-AI-17 (a)'s `Garrison` and `Face` up to tick 12,000.
- **T-AI-19 (leaves when its point no longer needs it):** T-AI-14 isolation 2 (points N, E1, E2; squads 0, 1, 2; squad
  2 the 1,000,000 hp threat at (100, 505)) plus **B at (90, 370)–(110, 382)**, south of N. k as in T-AI-14 (b) is the
  first think with N owned by player 1: squad 1 becomes `Hold(N)` (squad 2 is a fresh contact 105 m from N), T = squad
  2's contact position, and the first 8 slots against its cell are B's north facade (y 381; 19.0–19.7 m from N): rule
  6's count is 8 of 8. Squad 1 gets `Garrison` at think k with target exactly (91, 371) (cell (45, 185)) and is
  `Garrisoned` by k + 1,200, and gets no `Move` while squad 2 lives. At tick k + 2,000 the test kills squad 2's
  soldier. Let t be the first think with `t − seen > 200` (`fresh_s`), `seen` the contact's last update: standing
  behind (1 against 2) and no fresh contact near N, so §5.6 rule 1 releases squad 1 (`Attack`); at t a `Move` to the
  plan's stage point for E2, computed as in T-AI-14 (b) from G = squad 1's centroid at t (its men's slot cells; the
  test recomputes S from the measured G), pace normal, and `GarrisonExited` (squad 1, B) by t + 200. No `Garrison`
  from k + 2,000 to tick 12,000 (squad 1 is no longer a holder). Without the leave rule the squad, still on record,
  would take R4c's stay branch and get nothing. Isolation: without the kill, squad 1 gets no command after its
  `Garrison` and its `Face` (at the contact's position recorded at k) up to tick 12,000.
- **T-AI-20 (leaves a partly collapsed building):** T-AI-17 (a). At tick 2,000 the test adds `ceil(0.7 ×
  buildingStructure(0))` = 168 damage points to B (`WorldTestAccess::addBuildingDamage(w, 0, 168, firer,
  weapon("mortar_81"))`, hook P, `firer` = squad 0's soldier, no face; which half falls changes nothing below): state
  3 on tick 2,000. Its collapse roll (0.2 a man, the rig's seed) may kill some of squad 1; the expectations below hold
  for any survivors (the PR states how many with its seed). Expect at think 2,020 a `Move` for squad 1 to exactly
  (110, 120), its exit (`GarrisonExited` by tick 2,200) and no `Garrison` before tick 4,000 (B fails rule 2; no other
  building). Isolation: with `garrison_leave_state` 4, squad 1 gets no command after T-AI-17 (a)'s `Garrison` and
  `Face` up to tick 4,000.
  (b) **Rule 2 when choosing:** T-AI-17 (a), but the test adds 96 points (40 % of 240: state 2 `structural`, one
  floor, capacity 10, no collapse kill) the same way before the first step. With `garrison_leave_state` 2:
  squad 1 gets a `Move` to exactly (110, 120) at think 20 and no `Garrison` up to tick 4,000. Isolation: with
  the shipped 3, a `Garrison` with target exactly (101, 93) at think 20 (one floor: k = 8, as T-AI-18).
- **T-AI-21 (the choice: the building with most windows on the point, not the lowest index):** T-AI-17 (a) plus
  a second building **B2 at (100, 124)–(120, 136)** (index 1; first cell (50, 62)), 4 m past H's centre toward E.
  Both qualify (rule 6: k = 8 for each, B2's first slots on its row 67 within 15.8 m of H). Facade cells within
  20 m of H: B 10 (its row 51 only), B2 all 28. Expect at think 20 a `Garrison` with target exactly (101, 125)
  (B2), then the same entry, `Face` and stay as T-AI-17 (a), with `building` 1. Isolation: without B2, T-AI-17 (a).
- **T-AI-22 (one squad per building, also within one think):** open grid; points **H1** (95, 120) and **H2**
  (125, 120), r 25, both owner player 1 (H1 first in the file); **E** (110, 400) r 20 owner player 0; B as in
  T-AI-17 (a) and no other building. Squads: 0 as T-AI-17; 1 and 2 `edp_rifle_squad` (player 1) at (95, 150) and
  (125, 150), so squad 1 is `Guard(H1)` and squad 2 `Guard(H2)` (§5.1 rule 2: nearest, 30 m against 42.4 m).
  T = E's centre for both; rule 6 gives k = 7 at H1 (cell x 57's centre is 26.2 m from H1) and 8 at H2, so B
  qualifies for both. Expect at think 20 a `Garrison` to exactly (101, 93) for squad 1 and a `Move` to exactly
  (125, 120) for squad 2 (rule 4 by squad 1's record: its `Garrison` runs only at tick 40), and no `Garrison`
  for squad 2 up to tick 4,000 (rule 4 by the World's state once squad 1 is on its way). Isolation: without
  squad 1, squad 2 is the only line squad and becomes `Guard(H1)` (H1 first in the file); B qualifies there
  (k = 7), so squad 2 gets the `Garrison` to (101, 93) at think 20.
- **Not unit-tested on purpose:** rule 5 (a spotted enemy inside b) and the refusal wait (`noGarrisonUntil`)
  need an enemy garrison the holder can or cannot see; T-AI-ENG-3 v2 checks them as invariants on the slice.
- **T-AI-ENG-3 v2 (AI vs AI on the slice, seeds 1–20; replaces v1's "no Breach", whose premise is gone):** `--scenario
  slice --ai 0,1`. At every think of each commander: every `Garrison` it sends is for a squad of role `rifle` whose
  job at that think is `Guard` or `Hold`, to a building with no living enemy soldier spotted by it on a cell of b
  (rule 5); no two of its squads have the same `building` other than `kNoBuilding` in `intent()`; two `Garrison`s to
  one squad after a refusal (the squad never entered) are at least 600 ticks apart (`regroup_s`). Over the 20 seeds,
  at least 3 have a `GarrisonEntered` for a commander squad (prototype: 13 seeds; ADC in 4, 12, 13, 20; EDP in 2, 8,
  9, 11, 15–19). The PR reports the seeds and each side's entries.

## 14. Balance on map 01 (#231)
Measured with seeds 1–20 (data and ablation: `docs/research/22-ai-vs-ai-balance.md`).

### 14.1 What the AI vs AI match looks like
Wins are even (ADC 10, EDP 9, one draw), but each match is **one exchange**: the two attack groups meet,
the loser's line squads go `Spent` and never attack again, and the winner either kills everything (ADC,
9 matches, all annihilations) or takes the village and bleeds the loser out (EDP, 9 matches, all on
tickets; ADC once). The village changes hands at most once. Which side wins the exchange depends on two
faction traits in the data and on the flank draw:
- **Tanks:** the Ardent kills the Kordan with one hit and wins the tank duel in 20 of 20 matches, 3.5 or
  11 s in, at 910–960 m, down the north–south road (designed, `vehicles.md` §8).
- **Squads:** EDP's rifle squad carries a GPMG (900 m), ADC's an LMG (600 m); across the ≈ 400 m between
  the two stage lines, EDP wins.

### 14.2 Decisions
1. **A tank at the stage point shooting the enemy's infantry is intended** (the issue's question 1).
   The stage point with the MG team and the tank on it is the attack's support-by-fire position (research
   §4): 200 m back from the objective, overlooking it. Killing infantry that crosses open ground in front
   of it is realistic, and it is the player's problem to solve: approach through wood_nw, smoke it (S2,
   #208), or bring the AT team (EDP's AT team kills the Ardent in 8 of 20 matches, at 430–550 m). It is not camping
   either: the tank is there because the plan put it there, and it leaves with the plan.
   **Changed by #305 (§14.4):** the tank no longer drives to `S` alone, minutes ahead of the infantry; it
   holds at its start until the first group squad is on the stage line (§5.5). Dragging it along with
   the group (VLEASH, §14.3) is still rejected.
2. **Why ADC rarely takes the village** (question 2): it wins by annihilating EDP before its own assault
   lands (in 4 of its 9 annihilation wins an ADC man was already in the village circle when the match
   ended), and when it
   loses the exchange it has no fresh squads to attack with. It did take the village twice (seeds 10, 14).
   It is **not** the assault ratio, `min_squads_enemy_point` or `vehicle_standoff_m`: on map 01 the odds
   test (§5.3 rule 2) is met at the first think after arrival, because defenders inside the village are
   rarely spotted (`known` ≈ 0), so `regroup_s` alone sets when the assault goes. `aggression` and
   `max_wait_s` change none of the totals.
3. **No change to the `ai` numbers.** No variant tried (eight data knobs, two scenario changes, four
   rules) produced matches in which both sides take a point, and every one that changed the results made
   the wins less even or let one squad run up the kills. The issue's suggested target, "both sides take a
   point in most seeds", needs fresh men after the first exchange: reinforcements or retreat-and-refit
   (`scenarios.md` §12, §10 here), not M1. **Fun first:** an even win split and a match decided in 5–18
   minutes is acceptable for the grey-box; a second act is a scenario feature, designed with
   reinforcements.
4. **The soak becomes an acceptance test** (question 3): T-AI-12. Its kill-share bound (no squad over 2/3
   of a match's kills; since #274, in at most 1 match of 20) is the "nobody wins only by camping" rule:
   the highest on e2a2d87 was 0.57; the two scenario changes of §14.3 that let one tank or MG run up
   0.74–0.82 were judged against the old every-match wording (each was measured as a top share, not as
   a count of matches over 2/3).
5. **`stage_m` is the balance lever** for later tuning on this map: it moves the meeting point between
   EDP's long-range squads and ADC's short-range strength (150 m → ADC 16 of 20, 250 m → EDP 14 of 20).
   A map or faction change that tilts T-AI-12 is re-balanced there first.

### 14.3 Rejected (measured, seeds 1–20; research §3)
| Variant | Result (ADC / EDP wins) | Why not |
| --- | --- | --- |
| `stage_m` 150 / 250 | 16 / 3; 6 / 14 | tilts the balance |
| `careful_within_m` 600, `spent_frac` 0.2, `regroup_s` 60, `vehicle_standoff_m` 300 | within two matches of main | no gain; `spent_frac` 0.2 raises the top kill share to 0.67 |
| EDP gets `edp_heavy_mbt` (cost parity) | 9 / 9, top share 0.74 | the Bronya still loses the duel |
| both MBTs spawn at x 540, out of the road's sight line | 11 / 8, top share 0.82 | the tanks meet within 20 s anyway, once they drive |
| VLEASH: the tank follows the group until the first squad reaches the stage line | 17 / 3 (with props, #305: 13 / 5) | ADC's combined arms get stronger; the balance goes. Holding the tank where it is instead is §14.4's rule |
| ALLIN: spent squads attack again when P holds fewer points and has no fresh squad | 11 / 8; one match with a recapture | 2–3 man remnants walk into the guns: more dead, no real second act |
| ARRIVE: a careful halt more than 60 m short of the stage line does not start the regroup clock | same totals as main | too rare to matter |
| LOSSGO: a staging squad that loses a man stops creeping and walks | same totals as main | it saved one massacre before direct HE (#239), none after |

### 14.4 A lone MBT on HE overwatch (#305)
With map 01's props (#274), seed 13 broke T-AI-12 bound 4: the Ardent won the opening duel (tick 71),
drove alone to ADC's stage point (659, 384) by tick ≈ 900, and shelled EDP squads walking in the open
415–700 m north of it, 1–3 dead a round, every 7.5 s; it made 33 of the match's 39 kills. Not a one-off:
at `stage_m` 175 and 225 three seeds of 20 go over 2/3 the same way. EDP's only answer is its AT team,
which kills the tank from its own stage point when it gets there alive (7 of 20) and dies crossing the
open field when it does not. Data and per-variant results: `docs/research/22-ai-vs-ai-balance.md` §6.

**Decision: the vehicle waits for its infantry (§5.5).** Measured, seeds 1–20 / 1–40:

| Build | 1–20: ADC / EDP / draw, village, top share | 1–40: ADC / EDP / draw, top share |
| --- | --- | --- |
| main + props, `stage_m` 200 | 9 / 11 / 0, 12, 0.85 (seed 13) | 22 / 16 / 2, 0.85 (seed 13 only) |
| + vehicle waits, `stage_m` 200 | 7 / 12 / 1, 14, 0.47 | 14 / 22 / 4, 0.47 |
| + vehicle waits, `stage_m` 190 | 8 / 9 / 3, 9, 0.44 | 16 / 18 / 6, 0.44 |

The kill share falls to ≤ 0.48 at every `stage_m` from 165 to 200 m. Waiting moves about 8 of 40 matches
from ADC to EDP (the Ardent no longer kills EDP's AT team and riflemen on their walk); 190 m re-centres
the 40-seed split. **`stage_m` stays 200 m in this change:** the rule passes every T-AI-12 bound there
(ADC's 7 wins sit exactly on bound 2), and the data moves to 190 m only in a follow-up after the sim PR
(measured on 100 seeds in #327: not needed, §14.5),
re-measured on what it merged (the 20-seed split swings by up to 5 wins between neighbouring values,
research §6.2, so one run decides nothing).

Options from the issue, measured or ruled out:
- **Stage outside the tank's HE reach, or in dead ground:** `cannon_120` reaches 3,000 m, three times map
  01's width, and dead ground needs terrain analysis (§10). Not possible in M1.
- **AT team prioritised against a spotted MBT** (careful, fast, or halt-and-engage once a tank contact is
  fresh): every form made EDP win less (12 / 8) and left the top share at 0.82–0.94. The AT team already
  engages any spotted vehicle in range (§6.3); what kills it is the open walk, and the 7 matches where it
  wins come from finishing that walk.
- **Smoke when an enemy MBT has LOS:** grenades (8 m cloud, 20 m out) thrown by squads shot at from a
  tank's direction: 11 / 9, top share 0.85–0.90. A squad that keeps walking leaves its screen. Mortar
  smoke on the tank would work, but the demo forces have no mortars; §7's mortar smoke is that answer in
  scenarios that have them.
- **The MBT not alone on overwatch:** chosen, as "hold until the infantry is on the stage line". The two
  other forms measured: the tank escorting the group (VLEASH) 13 / 5; the tank 100 m ahead of the group
  9 / 10 / 1 with a top share of 0.66, just under the bound.

### 14.5 Twenty seeds are too few (#327)
Measured on main `fea7ce9` (scratch soak, the `simcli` of the AI vs AI reference run, `--scenario demo`):

| Seeds | ADC / EDP / draw | village captured |
| --- | --- | --- |
| 1–20 | 7 / 12 / 1 | 14 |
| 21–40 | 7 / 10 / 3 | 13 |
| **1–100** | **46 / 42 / 12** | 54 |

The demo is even; its seeds 1–20 happen to lean EDP. With a true split of 46 / 42 / 12, v1's bound 2 ("each
side at least 7 of 20") fails **31%** of the time on a fresh draw of outcomes, and AI vs AI outcomes are
chaotic: any change that moves a hash re-draws them (the demo's 40-seed ADC wins move by 1 to 8 between
`stage_m` values 10 m apart, 160–220 m, while every 100-seed split measured, 180–210 m, stays at 46–54 ADC
wins). Probability that bound 2 fails, from the
multinomial over the seeds (exact sum; scratch `falsefail.py`):

| True split ADC / EDP / draw | v1: each ≥ 7 of 20 | each ≥ 35% of decided, 20 seeds | **40 seeds (v2)** | 60 seeds |
| --- | --- | --- | --- | --- |
| 46 / 42 / 12 (the demo today) | 0.31 | 0.20 | **0.08** | 0.04 |
| 44 / 44 / 12 (even) | 0.30 | 0.19 | **0.07** | 0.03 |
| 30 / 58 / 12 (a real lean) | 0.62 | 0.52 | **0.54** | 0.56 |
| 25 / 63 / 12 (a strong lean) | 0.79 | 0.72 | **0.80** | 0.85 |

**Decision (v2):** T-AI-12 runs seeds 1–40 with bound 2 as a share of decided matches (35%, the bound
#327 set for the slice); bounds 3 and 4 keep v1's ratios. A false alarm drops from about 1 change in 3 to 1
in 12, and a strong lean is still caught as often as before. 60 seeds would halve the false alarms again
for another 25 s of CI; 40 is the trade. Neither size sees a mild lean reliably: balance itself is judged
on 100 seeds (slice.md §9), and T-AI-12 is the tripwire, not the measurement.

**`stage_m` stays 200 m** (closes §14.4's "190 m in a follow-up"). On 100 seeds the demo is even at every
value tried: 180 m 53 / 42 / 5, 190 m 51 / 39 / 10, **200 m 46 / 42 / 12**, 210 m 54 / 34 / 12. 200 m is
the most even, so no reference hash moves.

### 14.6 The second wave (#337)
Measured on a scratch build of main `f1a4942` with §5.6 as switches in a copy of the commander (`simcli --ai 0,1`, 36,000 ticks,
seeds 1–100; research `22-ai-vs-ai-balance.md` §7). Two tails per match: **no-kill tail** = end − last
`Kill` (the issue's measure); **quiet tail** = end − the latest of the last `Kill`, the last capture or
neutralisation, and the last tick either commander had a plan. A quiet tail of 5 minutes or more means both
commanders sat still with nothing happening for the last 5 minutes.

**Slice** (`slice.md` §9.3):

| Build | ADC / EDP / draw | no kill ≥ 5 min | quiet ≥ 5 min (median) | village retaken | end median |
| --- | --- | --- | --- | --- | --- |
| main | 45 / 55 / 0 | 96 | 92 (8:30) | 8 | 18:18 |
| **§5.6 (chosen)** | **53 / 47 / 0** | **52** | **28 (3:26)** | **14** | **17:58** |
| without 1 (holders stay) | 47 / 53 / 0 | 79 | 67 (6:21) | 8 | 18:12 |
| without 2 (`second_wave_min_squads` = 2) | 45 / 55 / 0 | 58 | 42 (4:47) | 10 | 18:04 |
| without 3 (`press_spent_min_men` 0) | 49 / 51 / 0 | 54 | 37 (4:28) | 13 | 18:18 |
| 3 with 1 man (`press_spent_min_men` 1) | 51 / 49 / 0 | 49 | 27 (2:04) | 12 | 17:16 |
| behind only (no press) | 49 / 51 / 0 | 91 | 86 (7:17) | 16 | 18:32 |
| ahead only (no counter-attack) | 44 / 56 / 0 | 41 | 23 (3:43) | 5 | 17:28 |
| + spent squads of the side behind (≥ 2 men) rejoin | 51 / 49 / 0 | 52 | 32 (2:58) | 12 | 17:44 |
| + MG teams join the assault | 52 / 48 / 0 | 53 | 32 (3:04) | 14 | 18:06 |
| + even (1–1) counts as ahead for both | 58 / 42 / 0 | 78 | 58 (6:15) | 8 | 17:28 |

"Village retaken" = matches where the village was captured twice or more. No squad has more than 2/3 of a
match's kills in any row (highest 0.48, "without 1"; the chosen rule 0.42). The chosen rule's split on
seeds 1–20 / 21–40 is 13 / 7 and 11 / 9. "Main" is a run of `f1a4942` itself: seed 1 there is EDP on
tickets at 21,600, the same as on `fea7ce9` (`slice.md` §9.1).

**Reading.** Each half does one job. The counter-attack (behind) makes the village change hands again (8 →
16) but alone barely shortens the quiet tail (92 → 86): the side behind attacks once with its holders and
then has nothing left. The press (ahead) ends the quiet tails (92 → 23) without moving the wins (44 / 56,
main 45 / 55): the side ahead finishes a match it was winning anyway. Together: comebacks and no empty
endings. Removing either part of the counter-attack (1 or 2) brings the tails back; 1 man or 2 for the press
measure the same, so 2 (a pair, not a lone man). The split moves from 45 / 55 to 53 / 47: in a match that is
not over after the village fight, the side with more men alive gets a second chance, and that is usually ADC
(9-man squads; #327 found EDP wins the village race). Both are inside #327's bound (each side ≥ 35% of
decided matches) and no number is re-tuned for it.

**What is left** (the 28 quiet tails of the chosen rule, each looked at; 15 + 13 = 28):
- **15 end on tickets.** At the start of the tail, in 11 of them neither side has a line squad of 2 or more
  men, only 1-man remnants, mortars and vehicles, which cannot take a point (`scenarios.md` §3.1); in the
  other 4 one side has one or two such squads. That is the end of the fight, not an AI that gave up.
- **13 run to the 30-minute limit** (all 13 of the chosen rule's time-limit matches), each quiet for its
  last 15–22 minutes. A side behind on points bleeds 300 tickets in at most 10 minutes (`scenarios.md` §4),
  so a match that stays unchanged that long and still reaches 30:00 is at **even** standing: 1–1, both sides
  holding their near point, the village never taken or neutral again (seed 58: farm ADC, ridge EDP, village
  neutral from 5:00 to 30:00, ADC wins on time 300 to 296).

**Even standing was left alone** by #337; two forms were measured and not adopted: "even with a
neutral point left" releases holders too (39 / 61, quiet tails 52: both sides strip their near points
during the opening race), and the same only while the attack group is empty (51 / 49, quiet tails 22,
time-limit matches 11: inside the noise for a third case in the rule). The stalemates went to a follow-up
(#348), with the demo's 12 draws, which are the same 1–1 case: §14.7 (a clock).

**Rejected:** the side behind sending its spent squads (ALLIN of §14.3 again: no better, more draws at 30
minutes, 17); MG teams in the assault (no gain); counting 1–1 as ahead (tilts to ADC, 58 / 42, and the tails
come back: both sides strip their points in the opening); `Guard`s leaving home points (no effect on the
slice, which has none; on the demo it tilts the split to 57 / 31 / 12 on 100 seeds and ends matches at
10:43 median, a different demo).

**Demo and T-AI-12.** The demo has home points with `Guard`s, which §5.6 leaves in place, so it changes
little there: seeds 1–40 ADC 14 / EDP 22 / 4 draws (main: the same), village 27 (27), top share 0.51
(0.51): T-AI-12 v2 passes (20 × 14 = 280 ≥ 7 × 36 = 252). Seeds 1–100: 46 / 42 / 12 (the same), quiet
tails 56 → 52. Demo matches still end quiet when the side ahead has only its home `Guard` left; the 12 draws
are 1–1 stalemates (even, §5.6 does nothing), as before.

### 14.7 The stalemate (#348)
Measured on a scratch build of #347's branch (`d073991`, the second wave as built) with the stalemate rule as
switches in a copy of the commander; same runs and tails as §14.6 (`simcli --ai 0,1`, 36,000 ticks, seeds
1–100). The base row is #347 itself and gives §14.6's chosen row exactly (slice 53 / 47, quiet tails 28,
13 at the time limit; demo 46 / 42 / 12). "Clock" = the stalemate's time condition; "+ press" = rule 3
applies at stalemate too (the chosen rule has both).

**What the stalemates are** (per-think job trace at tick 19,300, the base's 13 slice time-limit matches):
1–1, the village neutral (never taken, or taken and neutralised again). In 7 both sides have a holder (4–9
men) on their near point; in 5 only one side has one (seed 58: EDP is down to its mortar section from about
tick 9,000, while ADC's 8-man holder sits on the farm); in 1 (seed 54) one side has two 2-man remnants and
the other nothing that can take a point. On the demo the 12 draws have no point change at all (300 to 300):
the side with men left has its home `Guard` and spent remnants, which §5.6 does not move while even.

**Slice:**

| Build | ADC / EDP / draw | no kill ≥ 5 min | quiet ≥ 5 min (median) | reach 30:00 | village retaken | end median |
| --- | --- | --- | --- | --- | --- | --- |
| #347 (base) | 53 / 47 / 0 | 52 | 28 (3:26) | 13 | 14 | 17:58 |
| **clock 10:00 + press (chosen)** | **52 / 48 / 0** | **45** | **23 (1:44)** | **0** | **19** | **18:00** |
| clock 10:00, no press | 51 / 49 / 0 | 48 | 23 (1:48) | 2 | 16 | 17:38 |
| clock 8:00 + press | 55 / 45 / 0 | 55 | 37 (1:48) | 0 | 21 | 17:54 |
| clock 12:00 + press | 52 / 48 / 0 | 47 | 23 (1:44) | 0 | 19 | 17:58 |
| clock 15:00 + press | 54 / 46 / 0 | 51 | 26 (3:17) | 3 | 20 | 17:58 |
| clock 10:00 + press, only the side with fewer or equal tickets | 49 / 51 / 0 | 49 | 23 (2:10) | 1 | 17 | 17:46 |
| quiet clock (5:00 since the last owner change) + press | 53 / 47 / 0 | 48 | 22 (2:32) | 1 | 19 | 17:58 |
| quiet clock 3:00 + press | 53 / 47 / 0 | 55 | 31 (2:37) | 4 | 17 | 18:00 |
| quiet clock 5:00, no press | 51 / 49 / 0 | 48 | 23 (2:18) | 3 | 15 | 17:58 |

**Demo:**

| Build | ADC / EDP / draw (all draws reach 30:00) | quiet ≥ 5 min | village captured |
| --- | --- | --- | --- |
| #347 (base) | 46 / 42 / 12 | 52 | 54 |
| **clock 10:00 + press (chosen)** | **51 / 46 / 3** | **51** | **63** |
| clock 10:00, no press | 46 / 42 / 12 | 52 | 54 |
| clock 8:00 + press | 48 / 46 / 6 | 53 | 60 |
| clock 12:00 or 15:00 + press | 50 / 47 / 3 | 51 | 63 |
| clock 10:00 + press, fewer or equal tickets only | 51 / 46 / 3 | 51 | 63 |
| quiet clock 5:00 + press | 50 / 42 / 8 | 51 | 64 |
| quiet clock 3:00 + press | 49 / 46 / 5 | 48 | 62 |

No squad has more than 2/3 of a match's kills in any row (slice highest 0.42, demo 0.51). Chosen rule, seeds
1–40: slice 21 / 19 (base 24 / 16); **demo 15 / 24 / 1, village 30, top share 0.51 (base 14 / 22 / 4, 27,
0.51): T-AI-12 v2 passes** (20 × 15 = 300 ≥ 7 × 39 = 273).

**Reading.**
- **The clock does the slice, the press does the demo.** On the slice the holders are what is left, and
  releasing them at 10:00 ends every time-limit match (13 → 0; 2 left without the press). On the demo the
  side with men left has a home `Guard` (which §5.6 never moves, §14.6) and spent remnants, so only the press
  moves anything (12 draws → 3; without it, 12).
- **8:00 is too early:** some slice matches are still in the village race then, both sides strip their near
  points (as with "even counts as ahead", §14.6), and quiet endings go back up (37). 10:00 is the earliest
  clean value; 12:00 measures the same and only makes the player wait longer; 15:00 leaves 3 at 30:00.
- **Who goes: both.** Letting only the side with fewer or equal tickets go measures the same (slice 49 / 51,
  1 at 30:00; demo identical) and adds a ticket read and a rule to explain; a 1–1 stalemate is usually 300 to
  296, so tickets say little about who should move.
- **A quiet clock** (time since the last owner change) measures as well on the slice at 5:00 (22 quiet, 1 at
  30:00) but worse on the demo (8 draws against 3), needs new commander state (the last change's tick, hashed
  and in the snapshot), and is harder to explain than "10:00". 3:00 is worse on the slice. Rejected.
- **The split stays put:** slice 52 / 48 against 53 / 47; demo 51 / 46 against 46 / 42 (net +5 ADC, +4 EDP
  from the 9 fewer draws). The village changes hands more on the slice (retaken twice or more 14 → 19).

**What is left.** Slice: 23 quiet tails of 5 minutes or more, none at 30:00: all end on tickets or by
annihilation. Demo: 3 draws (seeds 33, 53, 89); at tick 12,100 each side has only its home `Guard`, 1-man
remnants and teams or vehicles (seed 53: also one 2–3 man `Attack` squad each, which never take the
village): nothing more §5.6 may move. The demo's other quiet tails (51 in all) are matches where the side ahead has only its home `Guard`
left, unchanged by this rule (§14.6).

### 14.8 `stage_m` 150 for the slice, and what T-AI-12 measures (#873, #845, #859)
**`stage_m` 200 → 150 m.** After the M5 combat batch (fire at men #816, tight formations #821, walk 2.2 m/s and the
under-fire scramble #822/#823, react, bound, screen and casualties #836–#839, destruction v2 #848–#851) the slice
fell to ADC 44.9 % of 1,800 seeds on main `03f2de2`, under the 45–55 % band of #873. `stage_m` 150 brings it to
51.5 % (each 600-seed set 49.5 / 50.2 / 54.8 %); table and the levers that did not move it in `slice.md` §9.11. This
is §14.2 item 5's lever, which did not move the slice before #816 (`slice.md` §9.1: 160–240 m on 40 seeds) and
does now: fire at men made range matter (rifles at a walking man 0.077 at 200 m, 0.124 at 150 m: the `stage_m` row of §8), so
where the group gathers decides who out-shoots whom. **Realism vs fun:** realistic; an assault position 150 m from
the objective is still beyond grenade and close-range fire, and the last walk in is 23 s shorter.

**T-AI-12 (rules for #845 and #859).** The two pins in T-AI-12 (`preFireAtMenTables()`, the rules before #816,
and `testFormations()`, the shapes before #821) **stay, as the test's ruled set-up**; their comments stop saying
"until the design lane fixes the lean". Why:
- The demo skirmish is not a balanced battle and is not tuned to be one: four line squads a side, ADC's of 9 men
  with an LMG against EDP's 8 with a GPMG, and the Ardent that wins the tank duel (§14.1). On the shipped rules it
  is ADC 329 / EDP 69 / 2 draws of seeds 1–400 (82.7 % of decided) at `stage_m` 200 and 315 / 82 / 3 (79.3 %)
  at 150. Roster changes do not bring it near the 35 % floor: EDP +1 rifle squad 286 / 110 / 4 (72.2 %),
  +2 rifle squads 248 / 150 / 2 (62.3 %), +1 MG team 297 / 100 / 3 (74.8 %) (all at 150, seeds 1–400).
  Re-tuning it would mean a new demo roster, for a scenario nobody balances against.
- T-AI-12 is a **tripwire for the commander's behaviour** (§14.5: "the tripwire, not the measurement"): every
  match ends, the village is taken, both sides can win, nobody wins by one squad camping. On the frozen rules
  it still sees any change to the commander; with the pins on `stage_m` 150 it reads ADC 20 / EDP 18 / 2 draws,
  village taken in 38 of 40 (local ctest on this branch), inside every bound.
- Moving T-AI-12 to the slice on the shipped rules would make the two agree on one scenario, and a 40-seed
  slice soak false-fails bound 2 only about 4 % of the time at a 51.5 % split (exact binomial; 2 of the 45
  forty-seed blocks of seeds 1–1,800 fail it at `stage_m` 150, 4 at 200). It is not done because of cost:
  one slice match took 5.3 s against the demo's 2.4 s (seed 1, `simcli`, home server, idle), so 40 slice
  matches in place of 40 demo matches add about 2 minutes (212 s against 96 s) to every CI build on both
  operating systems, for a bound that 40 seeds cannot judge anyway (§14.5). If the slice's commander
  behaviour ever needs its own tripwire, that is a new Post-slice test, not this one.
- **So the bounds agree like this:** balance is judged on the slice only, with the shipped rules: the design
  bar is 40–60 % of decided matches (`slice.md`), and a re-tune aims for 45–55 % on at least 1,200 seeds in
  600-seed sets (#873). The demo's 35 % floor is a behaviour bound on its frozen rules, not a balance bound. A
  change that moves T-AI-12 is a commander change and goes to the design lane as before; a change that moves the
  shipped balance shows on the slice (T-SLICE soaks in each sim PR).

### 14.9 Garrisons on the slice (#1051)
Measured on a prototype of §5.7 (scratch copy of main `65fe546`, the commander patched, the World untouched),
`--scenario slice --ai 0,1`, seeds 1–1,800 each; full table, method and the worked example in research 50 §3–4.
- **Balance:** main 49.2 % ADC of decided games; with §5.7 **48.3 %** (395 winners changed: 189 to ADC, 206 to
  EDP), inside the 44–52 % band of `slice.md` §9.10. Median end 15.8 → 15.9 min.
- **Garrisons:** ADC in 355 games (625 entries, mostly the farm barn and the farmhouse, village_house_5 and the
  church), EDP in 755 (1,171 entries, mostly village_house_5, the shop and the church); median 38 s inside, mean
  71 s (ADC) and 137 s (EDP). They end by breaking (521), the second-wave release (638), spending (231), fire
  (**100 drive-outs**, 97 of them ADC's farm barn) or the match's end (297); none left because its point was
  lost. The garrison has no man in the point's circle for 2.1 % (ADC) and 5.3 % (EDP) of its time inside.
- **Wins:** a side wins 75–77 % of the games in which it garrisons (main on the same seeds 70–72 %): holders exist
  when a side holds points, and the house adds about 4–5 points to that.
- **What moved it and what did not:** engineers as holders moved the slice to 56.6 % (ADC's combat engineers hold the
  farm in most games and would take a house there), so `garrison_roles` is rifle only. The choice by facade cells in
  the circle and the `Face` toward T move the balance by less than 1.5 points (49.6 → 48.3 %) but cut EDP's time with
  no man on the point from a quarter to 5 %. `garrison_in_circle_pct` 0: 48.5 % (28 winners differ from the design);
  100: 47.9 % (127 differ; ADC's farm holder takes the farmhouse instead of the barn, fire drive-outs 100 → 23, but
  EDP's no-man time rises to 8.5 %), so 50 stays. `garrison_leave_state` 4: the same 1,800 games, move for move (equal
  final hashes): no held or chosen building reached state 3, so 3 stays on realism grounds.
- **Fun first:** the farm barn burns from one tank round, so ADC's farm garrisons are often driven out by fire
  (100 drive-outs): the player sees what a fire does to a held house. A taste call for the PO if it reads as too
  much: the barn is the farm's best house on the point (28 of 34 facade cells), and a higher `ignite_points` for
  class `upper` would change every barn, not only the AI's.
- **The prototype is not the build:** the sim PR re-measures on 1,800 seeds and reports against the same band.
