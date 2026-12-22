# Crossing test: get the wounded and a vehicle across a covered lane (v1: #1248; tank re-sited: #1326)

*A small playable test, not a new game mode for the campaign. The PO said the targeting-and-damage loop "doesn't
sound like fun" (Codex's brief, 20 Dec 2026, "Give the player a reason to disable a vehicle" and "A quarter-second
smoke decision in the slice"). This page turns Codex's proposal into rules, a scenario and build issues: one platoon
must get its wounded and a carrier across a lane that one enemy tank watches. Kills score nothing. Scenario:
`data/maps/greybox_01/scenario_crossing.json`. Numbers: the scenario's `crossing` block and `combat_rules.json` →
`casevac`. Research and every measured number: `docs/research/51-crossing-test.md`. The build issues are in §9.*

**Design aim:** a decision you make before you commit, that you can explain afterwards. Where is the tank looking?
Which way round? Where does the smoke go? Do the wounded ride or walk? Nothing depends on a reflex click and nothing
is scripted (no forced hit, no forced bail-out). The second attempt should go differently because the player saw
why the first one went wrong. **Fun first** on the clock and the wounded (§4.4). **Realistic** on what the tank can
see and hit: the sim's existing line of sight, spotting and fire, unchanged.

## 1. Terms
| Term | Meaning |
| --- | --- |
| tick | 1/20 s; "N s" in data means `N × 20` ticks (all times here are whole seconds) |
| side S | the crossing side: `crossing.side` (player 0, ADC, in the test). The other side has no objective |
| exit zone | `crossing.exit_zone`, a polygon in map metres. A point is **in** it when the centre of its 2 m cell is inside the polygon (rule P, `maps.md`) |
| listed vehicle | a force whose index is in `crossing.vehicles`; its squad's one soldier is the vehicle |
| listed wounded | W₁ … Wₙ: for each force of side S in file order that has `wounded` k, the squad's last k members in member order. `n` = the length of `crossing.deadlines_s`; Wᵢ's deadline is `deadlines_s[i − 1]` |
| treated | a listed wounded man who has been in the exit zone (on foot or aboard a carrier that is) on any tick. Final |
| lost | a listed wounded man who died of wounds (§4.2) or died aboard a destroyed carrier (§5.5). Final |
| across | a listed vehicle that is alive and in the exit zone on this tick |
| bearer | a soldier carrying, lifting or fetching a wounded man (§5) |
| lane | the stretch of the main road on which the tank sees the Bulwark: y ≈ 588–693 at x ≈ 513 (§2) |

## 2. Where: map 01, the north road (and why not the Vale)
**Map 01 (greybox_01), not Brodek Vale.** On map 01 what the player sees is what the sim does: woods, hedges and
buildings hide, the ridge hides (its drawn ground is the sim's, `height-sight.md` §3), and open fields do not. The
Vale's drawn ground still differs from the sim's (#944), so a Vale version waits for that (`height-sight.md` §12). Map
01 is also the slice map, so the ground is known, and Codex's samples were taken on it.

**The lane.** One EDP tank stands at (880, 616), on open ground on the south slope of the ridge, about 70 m south of
the ridge copse, facing west (its ground is 4.6 m up, its sights 7.0 m). From there, with relief (`height-sight.md`
§2), it sees the Bulwark on the main road at y 588–693, one unbroken stretch of about 105 m, 367–375 m away, and for 4
m more at y 580–583. The hedge at y 652 (x 730–880) ends the lane to the north and the village's edge to the south;
the ground itself hides none of it from the Bulwark's height. The site was chosen from a sweep of every 4 m of open
ground (research 51 §6.1): of the sites 350–400 m from the lane that hide the start zone, the exit zone and the way
round, it is among those that watch the most road, and moving it 2 m any way keeps all three hidden (a squad
spawns up to 1 m off its point). From 4 m north, (880, 620), it sees a corner of the exit zone.

**The lane has two halves.** The road climbs onto the ridge's west end as it goes north. At y 640–693 the ground
hides the Bulwark's hull and not its sights: it is **hull-down** there (`height-sight.md` §6) and a shot hits at half
the chance. At y 588–639 the whole vehicle shows. Men are harder to see than the carrier: one walking the road at the
normal pace is spotted only at y 590–637, and one crouched (halted, or at the careful pace) nowhere on the road.

*Before #1326* the tank stood at (900, 680), placed by the 2D line of sight; once relief blocked sight (#1323) it saw
the Bulwark only at y 620–637 and in four short gaps (`height-sight.md` §8.3).

| Place | Seen by the tank? |
| --- | --- |
| ADC start zone (x 440–600, y 850–980, the road copses) | no |
| The lane, road y 588–693 | the Bulwark yes, 367–375 m; a man on foot only at y 590–637, walking |
| The field between the hedge rows (y 640–740, x 300–506) | the Bulwark yes, in its south part (up to y ≈ 700 at the west hedge, y ≈ 660 near x 450); a man on foot only beside the west hedge and in the south-east corner |
| The way round (west of the hedge at x 300, the wood's edge, then the walled field into the village) | no, except a carrier within 4 m of the hedge at x 300 at y 658–702 (hedges stop hiding what is within 2 cells of them, `combat_rules.json` `los.peek_cells`) |
| The exit zone (the village, x 440–580, y 440–570) | no |

## 3. Forces and the start (`scenario_crossing.json`)
| # | Side | Unit | At | Notes |
| --- | --- | --- | --- | --- |
| 0 | ADC | `adc_rifle_squad` | (500, 900) | **casualty squad**: `wounded` 4, so members 5–8 start wounded beside the copse and the squad starts with carry on (§5); its 5 fit men are the leader and four bearers |
| 1 | ADC | `adc_rifle_squad` | (560, 930) | 9 men, 2 smoke grenades |
| 2 | ADC | `adc_at_team` | (470, 940) | LT-2 fire-and-forget missile, 2 smoke grenades |
| 3 | ADC | `adc_apc` | (521, 925) | **Bulwark**, the listed vehicle: 9 seats, 2 discharger salvos, wheeled (hedges and woods stop it) |
| 4 | EDP | `edp_mbt` | (880, 616) | **Kordan** tank facing (513, 640); fire at will |

**No AI commander.** The scenario has no `victory` block, so neither simcli (without `--ai`) nor Unreal
(`ContentionAi::ChoosePlayers`, "no victory block: nobody") starts one: the tank holds where it is and fires at what
it sees, which is the job of a tank on overwatch. A crossing scenario must keep it that way when S-CROSS lands: the
crossing block is not a `victory` block, and nothing starts a commander for it.

**The tank's three states** are the sim's, unchanged (`vehicles.md` §8.5). Knocked out or brewed up: the lane is free.
**Immobilised** (tracks): it never moves or turns its hull again, but its gun still traverses and fires, so the lane
is still covered. **Disarmed** (gun): it never fires again; it can still move and spot, and is no threat to the
crossing. The player can win with the tank alive in any of its states; killing it scores nothing.

## 4. The objective (sim follow-up S-CROSS)
### 4.1 Data: the scenario's `crossing` block
| Key | Test | Meaning |
| --- | --- | --- |
| `side` | 0 | the crossing side's player |
| `exit_zone` | (440, 440) (580, 440) (580, 570) (440, 570) | the friendly lines: the village |
| `vehicles` | [3] | the Bulwark must be across |
| `deadlines_s` | [120, 360, 360, 900] | W₁ urgent, W₂ and W₃ priority, W₄ routine (§4.4) |
| `wounded_needed` | 3 | fewest treated for a win |
| `time_limit_s` | 900 | the position is overrun at 15:00 |

A force of side S may carry `wounded` (1–11, below the unit's size, infantry or engineers). A scenario has `crossing`
or `victory`, never both (the schema's `allOf`). The block is inert until S-CROSS: the scenario loader skips unknown
top-level keys and unknown force keys today, so the file already runs as a sandbox (`simcli --data data --map-file
data/maps/greybox_01/map.json --scenario crossing`).

**Load checks (S-CROSS).** The sim's scenario loader does not read the schema, so it repeats these and refuses the
scenario (load error, nothing spawned) when one fails: `crossing` and `victory` both present; `wounded` on a force
while the scenario has no `crossing`; any of the validator checks 1–6 of §10.

### 4.2 Each step (in `updateVictory`'s place, after `++tick_`)
The crossing step runs where `World::step` calls `updateVictory` today: after combat, movement, the drills and the
transport steps, and **after the tick increments**, so `tick()` below is the new tick (as `scenarios.md` §6, whose
time limit is read the same way). A crossing world has no victory config, so the two never both run.
1. **Treated:** for i = 1 … n, if Wᵢ is neither treated nor lost and his position is in the exit zone (aboard: his
   carrier's position), he is treated; event `WoundedTreated` (target = Wᵢ).
2. **Deadlines:** for i = 1 … n with `deadlines_s[i − 1]` > 0, if `tick()` = `deadlines_s[i − 1] × 20` and Wᵢ is
   neither treated nor lost, he is lost: he died of wounds. First any carry or drag of Wᵢ is dropped (`CarryEnded`
   or `DragEnded`, the bearer or dragger is free, both links clear). Then he stops being wounded (a plain casualty:
   no crawl, no carry, no drag), leaves his seat if aboard (he stays at the carrier's position), and the event
   `WoundedLost` (target = Wᵢ, carrier = none) is sent. Step 1 runs first, so a man carried into the zone on his
   deadline tick lives.
3. **End check**, while the outcome is running (B is the other side):
   1. a listed vehicle is dead, or immobilised while not in the exit zone: B `won`, reason `vehicle_lost`;
   2. else, if n − (lost count) < `wounded_needed`: B `won`, reason `wounded_lost`;
   3. else, if every listed vehicle is across and every Wᵢ is treated or lost: S `won`, reason `crossed`;
   4. else, if `tick()` = `time_limit_s × 20`: S `won`, reason `crossed`, if every listed vehicle is across and at
      least `wounded_needed` are treated; else B `won`, reason `time`.

   Event `MatchEnded`, as `scenarios.md` §5. After it, nothing in this section changes (treated, lost, outcome),
   and everything else keeps stepping, as `scenarios.md` §5 says.

New `MatchEndReason` values: `crossed`, `vehicle_lost`, `wounded_lost` (`time` exists). **Kills never count**: no
tickets, no points, nothing for the tank. A side with no living soldiers is not a rule here (the crossing side can
lose only by the four reasons above; the tank's side never wins by killing everyone, only by the crossing failing).

**State, all in `World::stateHash()`:** per listed wounded man treated and lost; the outcome. The config (side,
zone, listed vehicles and wounded, deadlines, needed, limit) is fixed at load and hashed once, like the victory
config. A world without a `crossing` block hashes as before.

### 4.3 Worked examples (the test's numbers)
Loading takes about 35 s (§5's worked example): bearers assigned on tick 0, about 3 s to walk the few metres to
their men, a 2 s lift, then 33 m to the ramp at 1.2 m/s = 28 s, so 3 + 2 + 28 = 33 s, plus boarding. The examples
round it to 0:40. (As played since S-CARRY, with the dash ordered at 1:00 once every seed is loaded, the Bulwark is in the
village at 1:28 by the lane and at 3:16 by the way round, §8. The outcomes below are the same.)
- **Lane, all aboard.** The casualty squad loads its four wounded into the Bulwark by 0:40; the Bulwark drives the
  road (29 s measured from the start zone to the village) and is in the zone at 1:10. On that step W₁–W₄ are treated
  (step 1), the vehicle is across and every Wᵢ is resolved: **ADC wins, crossed**, 4 of 4, at 1:10. If the tank
  hits it in the lane: the Bulwark dies, W₁–W₄ are lost with it (§5.5), **EDP wins, vehicle_lost** on that step.
- **Way round, all aboard.** Loaded by 0:40, then 2:17 of driving west round the hedges: in the zone at 2:57. W₁ died
  of wounds at 2:00 (step 2 on tick 2,400). W₂–W₄ are treated at 2:57 and every Wᵢ is resolved: **ADC wins,
  crossed**, 3 of 4.
- **Way round on foot.** The casualty squad carries its wounded west: 656 m of route legs (research §4.3, the
  unencumbered squad's route) at 1.2 m/s = 546 s, plus about 3 s of fetching and the 2 s lift, = 551 s, about 9:10.
  The Bulwark goes round empty by 2:30. W₁ is lost at 2:00, W₂ and W₃ at 6:00: n − lost = 1 < 3 on tick 7,200: **EDP
  wins, wounded_lost**, at 6:00.
- **Lane, late.** Loaded by 0:40, the Bulwark waits for the rifle squads' smoke and dashes at 1:40: in the zone at
  about 2:10. W₁ died of wounds on tick 2,400 (2:00), before it arrived. At 2:10 W₂–W₄ are treated: **ADC wins,
  crossed**, 3 of 4: the result of the way round, at the lane's risk. The lane is worth its risk only inside 2:00.
  Had the Bulwark stopped short, out of sight, until 15:00: 0 treated < 3, **EDP wins, time**.

### 4.4 Why these numbers (fun first)
The deadlines turn "a covered route costs time" into a cost the player can count. Real evacuation precedence is in
hours (urgent within 2 h, priority 4 h, routine 24 h; research §2); a 15-minute test compresses it to minutes,
**fun first**. The four deadlines are set against the measured routes (§6) so that each way of crossing saves a
different number of men:

| Plan | Arrives | Saved | Risk |
| --- | --- | --- | --- |
| Lane, all aboard, no screen | ~1:28 | 4 | the Bulwark dies in 85 of 200 seeds (§8): everything lost |
| Way round, all aboard | ~3:16 | 3 (W₁ lost at 2:00) | none measured (200 of 200) |
| Way round, hugging the hedge at x 300 | — | — | 30 of 40 lost: within 4 m of the hedge it is seen, hull and all (§8) |
| Everyone round on foot | ~9:10 | 1 | a loss: W₂, W₃ at 6:00 |

So the safe plan wins with 3, and the urgent man is the stake: save him only by crossing the lane in the first two
minutes, with a plan that makes the lane safer (the missile, or making the tank shoot at something else first)
or with a gamble. A first-time player probably gambles or goes round; a second-time player knows where the tank
looks, keeps off the hedge, and decides. `wounded_needed` 3 means the safe plan wins: the test is about the man you
could also have saved, not about a trap.

## 5. Wounded: spawn, carry, load (sim follow-up S-CARRY)
The wounded are `drills.md` §6's wounded (hp 0, not alive, not a target, crawl to cover, can be dragged). Today a
squad that moves leaves its wounded behind (`drills.md` §6: "casualty evacuation is not in M5"). The test needs them
moved, so this section adds a carry, only for squads with **carry on**. Numbers: `combat_rules.json` → `casevac`.

| Key | Value | Meaning |
| --- | --- | --- |
| `carry_mps` | 1.2 | a bearer's speed with a man on his back |
| `pickup_s` | 2 | standing still to lift him |
| `reach_m` | 25 | farthest a bearer goes to fetch a man of his squad (= `drills.casualty.drag_reach_m`) |

**Realism vs fun.** A fireman's carry or a two-man drag moves at a slow walk and tires men out in a few hundred
metres; 1.2 m/s without rests over 656 m is generous (fun first: no fatigue model). One bearer per man is realistic
for a carry; a stretcher needs two to four, and the test does not model stretchers.

### 5.1 Spawn
A force with `wounded` k spawns as usual; then its last k members (highest soldier indices) become wounded exactly
as `drills.md` §6 makes a man wounded, at their spawn positions, with goal = position (no crawl on tick 0), no `Kill`,
no `Wounded` event, no casualty points. This happens at load, before the first step (S-CROSS), so the first bearer
assignment (§5.3) runs in the first step, on tick 0. The squad starts with carry on. The members are the squad's
last, so the leader (lowest index) is always fit. **Without** a `casevac` block in `combat_rules.json`, nobody
carries: `SetCarry` is still accepted and stored, but no bearer is ever assigned (the wounded lie where they are,
and §6's drag skips a squad with carry on as usual).

### 5.2 Carry on, carry off
Command `SetCarry` (squad, `on`), like `SetScreen` (`drills.md` §5): valid for any own squad, stored even while
broken, sim state per squad (hashed). Off is the default. **The AI never sets it in M5**, so no AI-vs-AI battle and
no slice reference hash moves. Turning it off drops every carry of the squad (§5.4). A squad with carry on never
drags (`drills.md` §6's drag skips it): its bearers do that job.

### 5.3 Bearers (once a second, in `updateDrills` after the drag assignment, on the same `tick % 20 == 0` test)
For each squad S in index order with carry on, not broken, garrison state `None`, mount state `None`, and each
wounded member W of S in member order that is not aboard, not lost, not treated and has no bearer: the bearer is
the living seeker of S nearest W (squared distance; ties lower index) that is **not the leader**, not pinned, not
already a bearer, not dragging, and within `reach_m` of W. If there is none, W waits for a later second. There is
no `min_fighters` rule: carry on is the player's order to give the men to the wounded. (The casualty squad: leader
plus four bearers for four wounded.)

Assigned: the bearer's cover cell is released and his goal is W's position; he walks there at the walk speed × his
suppression `speed_mult`. **Fetching** lasts until he ends a step within `arriveRadius` of W (step t). **Lifting**:
he stands still for the next `pickup_s × 20` steps (40); in step t + 40 he becomes **carrying** and the event
`CarryStarted` (shooter = bearer, target = W) is sent; he first moves as a carrier in step t + 41. W stops crawling at
assignment.

**Nothing else moves a fetching or lifting bearer.** The formation step, a move order's goals, the mount approach
and the first-boarding goal (`transport.md` §4.1, §5.2) all skip him: his goal stays W's position (fetching) or his
own position (lifting). The ramp step does not board him (§5.5). A carrying bearer takes those goals as built.

### 5.4 Carrying
- A carrying bearer moves to the goals the formation step gives him as built, at `min(his speed as built,
  carry_mps)`; after he moves each tick, W's position is set to his.
- While any bearer of S is fetching, lifting or carrying, S's leader moves at most at `carry_mps`, so the squad
  keeps together (followers catch up as built).
- A bearer picks no target and keeps none (as a dragger, `drills.md` §6).
- **Dropped** (W stays where he is, the bearer is free, event `CarryEnded`): the bearer dies or is pinned; carry is
  turned off; S breaks; S is ordered to garrison. A dropped man is picked up again by the next assignment that finds
  a bearer.

### 5.5 Loading into a carrier
- **Seats count the wounded.** In every seat test of `transport.md` (§4.1 rule 3, §5.2's first-boarding check and
  the ramp step's room check), a squad's n is its living members **plus** its wounded members that are not aboard,
  not lost, not treated and have a bearer (fetching, lifting or carrying); `|aboard(c)|` counts every soldier aboard
  c, wounded included; `waiting(c)` counts, for each other squad `Boarding` c, its living members not aboard plus its
  wounded not aboard that have a bearer. Wounded without a bearer stay behind and need no seat. No new bearer is
  assigned while the squad's mount state is not `None` (§5.3).
- A carrying bearer boards through the ramp as a rider (`transport.md` §5); in the step he boards, W boards too:
  aboard the same carrier, his position the carrier's. The carry then ends (`CarryEnded`, the bearer is free, the
  link clears). The ramp step never boards a fetching or lifting bearer; he boards once he carries (he then walks to
  R(c) as any rider).
- **Aboard**, wounded stay aboard: a `Dismount` of their squad leaves them in their seats (they ride as casualties
  until the end; unloading is not in v1). A carrier in the exit zone treats them (§4.2).
- **Carrier killed** (`transport.md` §8): in step 1, before the passengers draw, every wounded man aboard is lost:
  he leaves his seat at R(c), stops being wounded, and `WoundedLost` (target, carrier = c) is sent. No RNG draw
  (a wounded man cannot bail out), so a carrier with no wounded aboard draws exactly as built. A lost wounded man
  is not a new death for casualty points (`transport.md` §8 item 3): he was already a casualty when he fell.
- Immobilised, disarmed or shaken carriers keep their wounded, as they keep riders.

**Worked example (the test).** The casualty squad (members 0–8; 5–8 wounded at spawn) has carry on. On tick 0 the
four bearers are assigned (members 1–4, each the nearest free fit man to one wounded man in member order). Each
walks a few metres, lifts for 2 s and carries. The player orders Mount on the Bulwark, whose centre is 33 m from the
squad's ((500, 900) to (521, 925)): seats needed 5 + 4 = 9 of 9. Each bearer carries his man to the ramp at 1.2 m/s
(about 28 s) and boards with him. The Bulwark then holds 9: the squad and its four wounded. The AT team's Mount
(3 men) passes the command step (3 ≤ 9) but is refused at the first-boarding check: 9 aboard + 3 > 9.

## 6. Routes and time costs (measured, §8)
| Route | Who | Time from the start zone to the village | Seen by the tank |
| --- | --- | --- | --- |
| Lane (main road) | Bulwark, fast | 28 s | about 105 m at 370 m: the tank gets one shot |
| Way round west | Bulwark, fast or normal | 2:17 | not if it keeps 10 m off the hedge at x 300; within 4 m of it, yes |
| Way round west | rifle squad on foot, normal | 6:09 | never spotted |
| Way round west | casualty squad carrying | about 9:10 (656 m at 1.2 m/s + lifting; research §4.3) | never, if it stays west of the hedge |
| Lane on foot | anyone | 105 m in the open at 370 m | walking, at y 590–637: machine gun and HE; north of y 640, no |

## 7. What the player sees before committing
The map, his own units, the tank only once one of his units spots it. Spotting it is a choice: men who walk down
the road reach y ≈ 640 unseen, and from there south to y ≈ 588 they see the tank and it sees them; if they go
on at the careful pace, or halt, west of x ≈ 520, they stay unseen (stationary infantry are spotted at 360 m) until
they fire. The first attempt may discover the tank by losing the carrier; that is allowed. The Unreal follow-up (§9)
adds:
- **the exit zone and the wounded:** the zone outlined on the ground; each listed wounded man's marker with his
  deadline counting down; the listed vehicle marked "must cross"; the result banner with the count treated;
- **the approach cue:** while the player previews a move for a vehicle, the stretch of its path that a **known**
  enemy (spotted now, or a contact mark) could see is drawn red (the same LOS and spot range the sim uses, from the
  player's knowledge only: never an unspotted enemy). This is how the second attempt is planned, not guessed;
- **the tank's state at 40 m:** a stopped tank (track off on the side that was hit, hull still) whose turret still
  turns and fires must look different from a disarmed one (gun still, no fire) without a health bar, then at 150 m.

**The planned vehicle screen** (Codex's ask) is a sim follow-up: a vehicle `Move` may carry a screen point A on its
route and an aim point T; the first time its leader comes within 3 cells of A on that move, it fires its dischargers
toward T as an accepted `Smoke` order (`combat.md` §6.4). One salvo per order, set before the move, no reflex. §8
shows why it is not enough on its own: see §11.

## 8. Measured (`main` 0e6a4f58 with the tank at (880, 616); details: research 51 §6)
200 seeds each (1–200) unless a row says 40, scripted orders, no AI. "Across" = the Bulwark alive in the village. All
the lane rows without smoke share their dice (one tank shot per run), so they are one measurement, not six.

| Plan | Across | Notes |
| --- | --- | --- |
| Lane, fast or normal pace, holding fire or not | 115/200 | the tank fires once, 4 ticks after first sight, at y ≈ 687 where the Bulwark is hull-down; from there the Bulwark is out of the lane in 8 s (105 m of the 28 s drive) and the gun needs 8.6 s, so there is no second shot |
| Lane, two own discharger salvos while driving (ticks 340 and 450) | 115/200 | no gain: the shot comes first |
| The same, the four wounded aboard (leaving at 1:00) | 115/200 | in the village at 1:28, 4 of 4 saved |
| Rifle squad and AT team go down the road unseen and smoke the lane's north half, wounded aboard | 118–121/200 (five placements), 165–171/200 (one placement, three timings) | not a dependable plan, see below |
| `simcore/tests/plans/smoke_the_lane.json` | 115/200 | the same with its smoke orders removed |
| Way round, fast or normal, firing at will or holding fire | 200/200 | 2:17 to the village; never spotted |
| Way round, hugging the hedge (x 296, y 858 to 660) | 10/40 | spotted at y ≈ 678 and hit in full view |
| `simcore/tests/plans/the_way_round.json` | 200/200 | 3 of 4 saved, at 3:16 |
| Rifle squad on foot round the west | never spotted (seeds 1–40) | 6:09 |
| AT team from behind the orchard (462, 626) to its edge (494, 630), careful pace | tank knocked out 155/200, immobilised 10, disarmed 7 | it halts when it sees the tank, usually unseen itself, and fires first; men lost in 37 |
| The same at the normal pace | tank knocked out 21/200 | the tank sees it first; men lost in all 200 |
| AT team already at the orchard edge, fire at will, the Bulwark dashing | tank knocked out 35/200, across 135/200 | at the edge it is within the tank's spotting range from the start, and is shot at first |

The AT rows start the team near the orchard (a scratch layout). From the shipped start the team does the same walk,
and it arrives long after W₁'s two minutes: it makes the lane safer for a later crossing, which the way round already
is.

Three lessons the second attempt can use, all from the sim as built. **Do not hug the hedge** on the way round.
**The missile works from a careful approach, not from a run.** And **a partial screen is not a plan**: the tank fires
on the first tick it sees the target, so smoke only moves the place of the one shot. The placements that did well put
that shot through the thinning edge of a cloud; shifting the grenades a few metres lost all of it. A screen that hides
only the north half can move the shot to the south half, where the whole hull shows.

**What changed with the re-site.** By the 2D rule the dash crossed on 10 of 40 seeds. It now crosses on 57.5 %,
because the first shot meets a hull-down target. That is a better question than before: all four men at 57.5 %, or
three for certain. If the playtest finds the dash too kind, the levers are #1260's lay time (§11) and a longer lane,
not a hidden bonus for the tank.

## 9. Build order (issues filed by #1248, none `ai-ready`: the lead starts them)
In `M5 Slice` (what the test needs to be played): #1254, #1255, #1256, #1257, #1258. In `Post-slice` (the test plays
without them; they wait for its playtest): #1259 and the lay-time question #1260 (§11).
- **S-CROSS, #1255 (`role:sim`)**: §4: load the `crossing` block and force `wounded` counts (spawn of §5.1), the steps
  of §4.2, events, hash, the outcome reasons; simcli prints a `crossing` line (outcome, reason, each Wᵢ treated / lost
  / pending with the tick, each listed vehicle across or lost); tests T-CROSS (§12).
- **S-CARRY, #1256 (`role:sim`)**: §5.2–5.5: `SetCarry`, bearers, carry, loading, the carrier killed; reads `casevac`;
  tests T-CARRY (§12). After S-CROSS (it spawns the wounded) or with it.
- **S-SCREENV, #1259 (`role:sim`)**: the planned vehicle screen of §7.
- **U-CROSS, #1257 (`role:unreal`)**: the HUD of §7 (zone, deadlines, must-cross marker, result), the carry toggle
  beside the screen toggle, the planned-screen order, the approach cue. After S-CROSS and S-CARRY.
- **U-TANKSTATE, #1258 (`role:unreal`)**: the track stop and a still-live gun at 40 m (§7, Codex's brief): track off
  on the side the hit came from (presentation picks the side from the penetrating shot's bearing to the hull,
  cosmetic), turret traverse and fire kept after mobility loss, disarmed gun still. Engine part only; the look is
  Codex's.
- **Validator, #1254 (`role:lead`)**: the checks of §10, merged before S-CROSS reads the data.

## 10. Validator checks wanted (`role:lead`, `tools/data/`)
When a scenario has `crossing` (the schema covers shapes, ranges and crossing-or-victory):
1. `side` is the `player` of one of the `sides`;
2. every `vehicles` entry is an index into `forces`, of a force of player `side` whose unit's mobility is wheeled or
   tracked;
3. the sum of `wounded` over the forces of player `side` equals the length of `deadlines_s`; no force of another
   player has `wounded`;
4. `wounded_needed` ≤ the length of `deadlines_s`;
5. every `exit_zone` point is inside the map, and no listed vehicle's `at` is in the exit zone;
6. every force with `wounded` k: its unit's class is infantry or engineer and k < the unit's `size`.

## 11. Open questions (not in this test)
- **First-shot lay time.** §8's second lesson is a rule gap, not a map one: the tank fires the tick it first sees a
  target (the "quarter-second" of Codex's seed 3), so no screen with a gap, and no dash shorter than a reload, is a
  plan. A real gunner needs seconds to lay, range and fire on a new target. A rule "a direct-fire gun's first shot at
  a target needs `lay_s` of continuous sight" (the number by soak, a few seconds for a tank) would make a screen with
  short gaps, a smoke cloud in the middle of the lane, and the timing of a dash all plannable. It touches every
  battle, so it needs its own design issue (#1260) and a slice soak; it is the first lever to try if the playtest says
  the lane is luck.
- **Part-aimed fire** ("disable movement" intent, Codex's brief): test the crossing first, as Codex suggests. If the
  playtest shows players want to stop the tank rather than blind or avoid it, design the intent then (aim region,
  time to aim, dispersion, the hit in hull coordinates).
- **A disarmed tank withdrawing**: today it stays (no commander). An AI rule "a disarmed vehicle reverses out of
  sight" belongs with the opponent AI, Post-slice.
- **The campaign**: wounded evacuated in a battle could count as recovered (`campaign-battles.md` §9.2).
- **A Vale version** of the test with a real dead-ground route, once #944 is resolved (`height-sight.md` §12).

## 12. Tests the sim must pass
Open 256 × 256 grid (512 m) unless stated; data `data/`; `casevac` as shipped. "After N steps" = `tick()` = N. A
crossing config built in the test unless the scenario file is named.

**T-CROSS (S-CROSS)**
- **T-CROSS-1 (load):** `scenario_crossing.json` loads: side 0, zone of 4 points, vehicles [3], listed wounded W₁–W₄
  = squad 0's members 5, 6, 7, 8 in that order with deadlines 120, 360, 360, 900 s, needed 3, limit 900 s.
  After 1 step members 5–8 are wounded (hp 0, `soldierAlive` false, `soldierWounded` true) and 0–4 alive; no `Kill`.
  The same file with a `victory` block added, with `vehicles` [0] (a rifle squad), or with `deadlines_s` of length 3,
  fails the load (nothing spawned).
- **T-CROSS-2 (deadline):** one listed wounded man, deadline 120, far outside the zone, never moved: not lost after
  2,399 steps; lost after 2,400, with one `WoundedLost` (carrier none) in that step. Deadline 0: never lost.
- **T-CROSS-3 (treated first):** the same man inside the zone from tick 0: `WoundedTreated` in step 1's events, and
  not lost at 2,400. A man who enters the zone on his deadline step is treated, not lost (step 1 before step 2).
- **T-CROSS-4 (vehicle lost):** a listed vehicle killed outside the zone: B `won`, `vehicle_lost`, on that step.
  Immobilised outside the zone: same. Immobilised inside the zone: the match goes on.
- **T-CROSS-5 (crossed):** vehicle in the zone and all listed wounded treated on step t: S `won`, `crossed`, on step t
  and not before; one `MatchEnded`.
- **T-CROSS-6 (wounded lost):** n 4, needed 3, two deadlines at 100 s: B `won`, `wounded_lost`, after 2,000 steps.
- **T-CROSS-7 (time):** limit 60 s; vehicle in the zone, 3 of 4 treated, the fourth outside: S `won`, `crossed`, after
  1,200 steps. Only 2 treated: B `won`, `time`. Nothing ends at 1,199.
- **T-CROSS-8 (frozen, hash, replay):** after an end, 200 more steps change no treated, lost or outcome and send no
  crossing events. `stateHash()` differs when only one man's treated flag differs. The same commands give the same
  hash twice and on Linux and Windows. A world with no crossing block hashes as before (every reference hash holds).

**T-CARRY (S-CARRY)**
- **T-CARRY-1 (spawn and bearers):** an `adc_rifle_squad` at (100, 100) given 4 wounded by §5.1's spawn (called by
  the test, no crossing block needed): carry on; after 40 steps (at least one assignment second has passed) four
  distinct bearers, none of them member 0, each within 25 m of his man; no `min_fighters` limit applies.
- **T-CARRY-2 (lift and speed):** a bearer that ends step t within `arriveRadius` of his man sends `CarryStarted`
  in step t + 40, not before, and has not moved in steps t + 1 … t + 40; a `Move` order to his squad during the lift
  does not move him. Then `Move` 200 m east: over the next 100 s the leader's x advances 120 m ± 2 (1.2 m/s),
  and every carried man's position equals his bearer's after every step.
- **T-CARRY-3 (seats):** the squad of T-CARRY-1, all carried, `Mount` on an `adc_apc` (9 seats): after boarding, 5
  riders and 4 wounded aboard, and four `CarryEnded`. An `adc_at_team` (3 men) then mounts: accepted at the command
  step, refused at the first-boarding check (9 + 3 > 9). The reverse: the AT team aboard first, the casualty squad's
  Mount is refused at the first-boarding check (3 + 9 > 9). With carry off: the 5 fit men board, the 4 wounded stay
  on the ground, and the AT team's Mount then boards (5 + 3 ≤ 9). No fetching or lifting bearer is ever aboard.
- **T-CARRY-4 (carrier killed):** the loaded APC of T-CARRY-3 dies: 4 `WoundedLost` (carrier = the APC) before the
  passenger draws, then exactly 5 passenger draws (the RNG stream equals a run with 5 riders and no wounded);
  survivors gain casualty points only for the riders who failed their draw and for the carrier's death.
- **T-CARRY-5 (drop and pick up):** a carrying bearer is killed: his man stays at the bearer's last position, one
  `CarryEnded`; at the next assignment another free fit man (not the leader) picks him up.
- **T-CARRY-6 (off):** `SetCarry` off while carrying: every carry ends on that step, the leader's speed is no longer
  capped, and the squad drags again under `drills.md` §6's rules.
- **T-CARRY-7 (AI and slice):** no commander sends `SetCarry`; `simcli` slice runs keep their reference hashes.
