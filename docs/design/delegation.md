# Player-side delegation: the AI runs some of your squads (v1: #268 designed)

*Designed here, not built. Hedge H5 of the global-warfare reconciliation (#260,
`docs/architecture/proposals/2026-12-08-global-warfare-reconciliation.md` §5): the supplement's "the player
should be able to delegate lower-level decisions" reuses the opponent commander (`opponent-ai.md`). This page
says **how the player hands a group of their own squads to that commander with an objective, how they take
them back, what the HUD shows, and which orders stay theirs**. No new numbers: it runs on `combat_rules.json`
→ `ai` as it is. Background and sources: `docs/research/28-delegation.md`. Build issues: §12. Taste calls: §14.*

Design aim: **"Rifle Squads 2 and 3, the MG team and the tank: take the village"**, and the player turns to
the other flank. The group stages, waits for its stragglers, assaults, then holds what it took, with the
same rules, the same fog and the same 1–3 s reaction as the opponent. Any order the player gives one of
its squads takes that squad back at once. **Fun first:** a hands-off group is a sparring-partner-grade
subordinate, never better than the player, and never in the way: the player is always one click from
control. **Realistic in shape:** mission orders (tell the subordinate *what*, not *how*: "seize", "retain"),
not a cleverer AI.

## 1. Terms
Terms of `opponent-ai.md` §1 (tick, think, line squad, team, mortar, fighting vehicle, spent, centroid,
arrived, contact) apply unchanged. New:

| Term | Meaning |
| --- | --- |
| P | the local (human) player |
| group | a set of P's squads handed to one **group commander**, with one task. Numbered 1–9 |
| group commander | an `opponent-ai.md` `Commander` whose **scope** is the group's squads and whose strategy (§5 there) is replaced by the task (§4 here) |
| delegated | a squad that is in a group. Every other squad of P is **under player control** |
| task | `Take(Q)` or `Hold(Q)`, Q a point (scenario point or campaign post) |
| hand over | the player's act of making a group (§2) |
| take back | removing a squad from its group (§5) |
| held command | a command a group commander has decided but not yet given to the `World` (§3.3) |

## 2. Handing over
The player selects squads, presses **H** (or the order bar's `HAND OVER`) and left-clicks a point (inside
its ring, or its chip in the top bar). The host builds the request: the selected squads, in index order,
and Q.

**Who may be in a group:** every squad of P with a living member, except kind `Idle` (`opponent-ai.md`
§5.1: artillery, AA, drones, unarmed trucks, crews), which stay with the player and are left out of the
request without comment. Broken and falling-back squads may be handed over (R1 waits for them).

**The task** is decided at hand-over, from Q's owner at that moment:
- Q owned by P → `Hold(Q)`;
- otherwise (neutral, enemy-owned, or being neutralised) → `Take(Q)`.

**Refused** (no group made, the cursor flashes `NO RIFLE SQUAD` at Q for 1 s, nothing else changes):
`Take(Q)` when the request has no line squad that is not spent (nobody could capture); `NO SQUADS` when the
request is empty after the `Idle` filter; `NO FREE GROUP` for a 10th group while 9 exist and the request
would empty none of them (step 2 below).

**Making the group:**
1. Each requested squad already in another group leaves it first (§5 rule 3 applies to that old group).
2. The group gets the **lowest free number** g in 1..9. A group that step 1 empties (every one of its squads
   is in the request) counts as free here: its number is freed before the lowest is picked, so a request
   that moves a whole group's squads is accepted even while 9 groups exist, and may get that group's number
   (#344, as built in #317).
3. Its commander is built with the level `ai.default_level` (`normal`), P, the group's squads as scope, the
   task, and the seed of §3.2. It thinks first at P's next think tick (§3.1).

There is no confirmation and no toast: the player has just done it (`hud.md` §9.2's rule).

## 3. How it runs (determinism)
### 3.1 Where it lives, host order
Same rules as `opponent-ai.md` §2: outside `World`, reads `const World&`, acts only through `World::submit`,
own `Rng`, `Scalar` maths, index order. A new host-side object owns a player's groups:
`simcore::Delegation` (`simcore/include/simcore/delegation.h`, `simcore/src/delegation.cpp`), one per human
player, built with `(PlayerId P, const AiLevel&, std::uint64_t matchSeed)`.

Host order per tick (adds to `opponent-ai.md` §2):
1. the human's input. **A human order to a delegated squad first calls `Delegation::release(squad)`**
   (§5), then submits the command;
2. opponent commanders in ascending player id (`commander.update(world)`), **then each `Delegation` in
   ascending player id**, whose `update(world)` runs its group commanders in ascending g;
3. `world.step()`.

A player may have a `Delegation` or an opponent commander, never both (an opponent commander already
orders every squad of P). In Unreal: `-ContentionAI` naming the local player's side disables hand-over.

**Cadence:** every group of P thinks on P's think ticks (`opponent-ai.md` §4.1: player 0 on 0, 40, 80 …;
player 1 on 20, 60 …), reaction `reaction_ticks` (20) as there. Groups of one player share the tick and
run in ascending g; their scopes are disjoint, so no squad gets two commanders' commands.

**Earliest hand-over: tick 1** (#344). A hand-over names squads, and a scenario's squads are made by tick-0
`SpawnSquad` commands, so they exist only after tick 0's step: no hand-over can name them before the first
`update`. The earliest is therefore between tick 0's step and tick 1's update. Player 0's first group think
is then at tick 40 and its held commands first run at tick 60 (a hand-over during a match is the same: the
group thinks first at P's next think tick). simcli `--delegate ...@0` hands over at tick 1.

### 3.2 Seed
Group commander of P, number g, made at tick t0:
```
seed = matchSeed ^ (0x9E3779B97F4A7C15 × (P + 1)) ^ (0xD1B54A32D192ED03 × (t0 × 16 + g))   (uint64 wrap)
```
so a group made again with the same number later draws a different flank. One draw per new attack plan, as
there (§4.1: a `Take` makes one plan; nothing else draws).

### 3.3 Held commands (the outbox)
The opponent commander submits a think's commands at once with a future tick (think + 20). A group
commander instead **keeps them in an outbox** and submits each one in host step 2 **of the tick it runs
on**, in the order it decided them. So nothing the AI has decided is in the `World` before its tick, and a
take-back can still cancel it (§5 rule 2). Without this, a command decided at think t for t + 20 would run
after a player order given at t + 5 for t + 7 and silently undo it.

The commands, their ticks and their order within a tick are exactly what the opponent rules would give; only
the moment of `World::submit` moves. The opponent commander keeps submitting at the think (unchanged, so no
reference hash moves).

### 3.4 State and replays
- `Commander::stateHash()` of a group commander also covers its scope (squad indices in order), task,
  point, g, t0 and the outbox. `Delegation::stateHash()` = the group commanders' hashes in ascending g.
- **The `World` never knows** which squads are delegated: its hash, replays and `OrderDropped` are as
  if the player had given every command. `World::fromReplay` reproduces a match with delegation
  **without running any commander** (as `opponent-ai.md` §2).
- Hand-overs and take-backs are not `Command`s. A save game (snapshot, #265) must carry each `Delegation`
  (its groups and their commander state) to resume with the AI still running.

## 4. The tasks
A group commander runs `opponent-ai.md` §3 (knowledge: the side's spotting, no cheating), §4 (cadence,
no churn), §6 (tactics R1–R5: pinned squads fall back, AT fire control, Face on arrival) and §7 (smoke,
dischargers, mortar HE, as built) **on its scope only**. It never orders, and its rules never count, a
squad outside its scope: "the group" (`G`, `groupMen`, slots) means its own line squads. **One exception**
(#344): a group's mortar keeps the danger-close check of `opponent-ai.md` §7 against **all** of P's living
soldiers, not only its scope's: it never fires HE at a contact with any of P's men within `spread_first_m +
outer_m` of it. Friendly-fire safety beats "never counts a squad outside its scope": the player's own squads
next to the target must not be shelled by the player's own delegated mortar. Its **jobs and
goals** (`opponent-ai.md` §5) are replaced by the task:

### 4.1 `Take(Q)`
- **Jobs:** line squads `Attack` (not spent) or `Spent`; teams `Support`; vehicles `Vehicle`; mortars
  `Mortar`. No `Guard`, `Hold` of other points, or `Reinforce`: those are the player's business.
- **Target:** Q, fixed. No target choice (§5.2 there): no candidates, no hysteresis, no
  `min_squads_enemy_point` (the player chose it).
- **Plan:** `opponent-ai.md` §5.3 exactly (flank draw, stage point S at `stage_m`, `frontage_m`, regroup,
  odds test or `max_wait_s`, assault to slots `slot_spacing_m` apart). Supports go to S; vehicles wait for
  the infantry and keep the stand-off (§5.5 there). Spent squads: §5.1 there (nearest point owned by P;
  none → where they stand).
- **Done:** at the first think where Q's owner is P (whoever captured it), the task becomes **`Hold(Q)`**
  with `u_h = u'` (the plan's direction, §4.2), and the plan ends. Toast (§7.4).
- **Failed:** at a think where the group has **no living line squad that is not spent**, the task becomes
  `Hold(R)`, R = the point owned by P nearest the mean centroid of the group's living squads (squared
  distance, ties file order). No such point: the group is **dissolved** (every squad goes back to the
  player, §5) where it stands. Toast either way (§7.4). **Realism:** a company that has lost its rifle
  platoons falls back on the nearest held position and reports; it does not keep attacking with the MG and
  the tank alone.

### 4.2 `Hold(Q)`
`C` = Q's centre. The **hold direction** `u_h` (unit vector, toward where the enemy is expected) is fixed
once per `Hold`: for a hand-over `Hold`, at the group's **first think** (not at the hand-over instant: rule 2
needs the side's contacts, which the commander reads at its think; #344, as built); after a `Take` is done,
taken from the plan (§4.1) at that think; after a failed `Take`, worked out by the rules below at that think.
The rules:
1. toward the centre of the nearest point (to C) whose owner is not P (ties: file order);
2. else toward the `pos` of the remembered contact nearest C (ties: lower squad index);
3. else `normalise(C − G0)`, G0 = the mean centroid of the group's living squads at hand-over (keep going
   the way they came);
4. else (C = G0) `(0, 1)`.

`v_h = (−u_h.y, u_h.x)`.

| Who | Job | Goal |
| --- | --- | --- |
| line squads, not spent | `Hold(Q)` | slot k (below) |
| spent line squads and spent teams | `Spent` | as `opponent-ai.md` §5.1 (the nearest owned point: normally C) |
| teams (MG, AT), not spent | `Support` | C |
| vehicles | `Vehicle` | `C − u_h × vehicle_standoff_m` (150 m behind the point, away from the enemy), clamped into the map |
| mortars | `Mortar` | none (stays, fires §7) |
| a squad with a member inside a building (`World::hasInside`: Entering, Garrisoned, Exiting) | `Hold(Q)` | **none**: stays in its building and fights from it; pinned, it counts as holding (no fall-back), wherever the building is |

**Slots:** the n line-squad holders, sorted by `dot(centroid − C, v_h)` ascending (ties: lower squad
index): the k-th gets `C + (k − (n − 1)/2) × slot_spacing_m × v_h` (10 m apart, as the assault's slots).
Sorting by where they stand means no two squads cross each other to reach their slots. Recomputed every
think (the sort and n can change); §4.3's `reissue_m` (10 m) of the opponent rules keeps that from sending
Moves for small shifts.

- Pinned holders inside Q's circle stay (R2 "on its point", `opponent-ai.md` §6.2); outside it they fall
  back, then walk back to their slot after the rest. **A squad with a member inside a building is treated as
  holding whatever its distance from Q** (#344): pinned, it stays in the building, never falls back (a fall-
  back would order it out of the building the player put it in).
- **A lost point stays held:** if Q's owner stops being P, the task is still `Hold(Q)` and the goals do not
  change; the holders walking back to their slots are the counter-attack. No new plan, no stage line.
- `Face` on arrival (§6.4 there) for `Hold`, `Spent` and `Support` squads: toward the nearest fresh contact,
  else the nearest enemy home point.
- A garrisoned holder is **not** moved out: a player who put a squad in the church and hands the village
  over keeps it in the church. A group never orders `Garrison` (AI garrisoning is later work, §11).
- **Realism:** "retain": keep the point free of the enemy, from where the squads stand, tank in reserve
  behind it. **Fun:** the tank does not park in the village street (`opponent-ai.md` §5.5's reason).

### 4.3 What the group commander never sends
`Stop`, `SetFireMode ReturnFire`, `Garrison`, `Breach`, `SpawnSquad`, campaign `Withdraw` and
`SupportMission` (`campaign-battles.md` §5.4, §7): §6 lists them as the player's. `Mount` and `Dismount`
too: as built (#401), only the opponent commander runs the ride step of `transport.md` §12.

## 5. Taking back
A squad goes back under player control, at once, when:
1. **the player gives it any order** (every `Command` the HUD sends: Move at any pace, Stop, Engage, the
   fire modes, Face, Fall back, Smoke, Fire mission, Garrison, and in campaign battles Withdraw and
   Withdraw all). The host releases it, then submits the order. Squads in the same selection that were not
   delegated are just ordered;
2. **the player presses U** (`TAKE BACK`) with it selected. No order is sent: it carries on with whatever
   it is doing (its last Move runs on, its fire mode stays) until the player orders it;
3. **it dies** (no living member).

On release the group commander forgets the squad (its memo; its outbox entries are discarded **unsent**)
and recomputes the group's goals at its next think (a smaller group: new stage goals and slots, sent only if
they moved more than `reissue_m`). A group with no squad left is **dissolved**; its number is free again.

**Why any order takes the squad back (fun first):** one rule, no exceptions to learn, and the AI can never
undo what the player just did. A "nudge" (the AI resumes after the squad has been idle a few seconds, as
some community mods do) was considered and left out of v1: the player could not tell when the AI would take
over again. Listed as a taste call (§14).

## 6. Orders that stay the player's
| Decision | Why it stays with the player |
| --- | --- |
| which squads, which point, when to hand over or take back | the player's plan; the AI never picks its own objective for a group |
| `Withdraw`, "Withdraw all" (`campaign-battles.md` §5.4) | leaving a battle changes the campaign: survivors, the region |
| off-map support `SupportMission` (`campaign-battles.md` §7) | scarce campaign shells, counted in write-back |
| `Garrison` (entering buildings) | not in the AI (`opponent-ai.md` §10) |
| `Breach` (engineers' charges) | three charges a squad for the whole battle; where they go is the player's plan. The opponent AI breaches held houses in an assault (R4b), a delegated `Take` group does not: ruling #482, `engineers.md` §11 "As built" 3 |
| `Return fire` ambushes, `Stop` | the AI has no ambush job (`opponent-ai.md` §6.5) |
| squads of kind `Idle` (artillery, AA, unarmed trucks, crews) | the AI has no job for them |
| mortars **not** in a group | a mortar in a group fires on the group's commander's contacts (§7 there); one left out is the player's |

## 7. HUD (Unreal)
### 7.1 Keys and order bar
| Key | Does |
| --- | --- |
| H | arm hand-over: the next left click on a point (inside its ring, or on its top-bar chip) hands the selection over (§2). Esc or right click cancels; the click disarms it |
| U | take back the selected delegated squads (§5 rule 2) |

Both in `[/Script/Contention.ContentionOrderSettings]` (`HandOverKeys`, `TakeBackKeys`), checked by the same
`Validate()` against the camera keys (Q, E and F are camera keys, so H and U). Order bar row 3 (`hud.md` §6.1):
`HAND OVER` (H) and `TAKE BACK` (U); `TAKE BACK` shows only when the selection holds a delegated squad.

**Cursor while H is armed:** over a point's ring: `TAKE Village` or `HOLD Ridge` (by §2's rule) beside the
cursor, 12 px as `hud.md` §6.3; over anything else: the crossed-out arrow (the click does nothing and
disarms).

### 7.2 Showing who is delegated
- **Icon badge:** a delegated squad's icon (`hud.md` §7.1) carries `A` + g (`A2`) in a 12 px dark tab on its
  top-right corner. Same tab on its card (big and small, `hud.md` §5.1).
- **Order label** (`hud.md` §5.3) on the big card: `AI 2: Take Village`, `AI 2: Take Village (staging)`,
  `AI 2: Take Village (assault)`, `AI 2: Hold Ridge`. Small card's one word: `AI`.
- **Group lines** when a delegated squad is selected, or Alt is held (`hud.md` §6.2): for each group shown,
  a dashed ring on Q in white, and a thin dashed line from each squad's leader to its goal (from
  `Delegation` intent, §8), plus a small flag at S while the plan is staging. Own squads and public points
  only: nothing here leaks enemy information.
- **Groups list:** under the top bar, left, one 13 px line per group: `A2  Take Village  3 squads`. Click: selects
  the group's squads; double click: also centres the camera on Q.

### 7.3 Map-table band
`campaign-battles.md` §11's unit symbols get the same `A` + g tab; the group line is drawn as an arrow from
the group's centroid to Q (Take) or a bracket round Q (Hold).

### 7.4 Toasts (`hud.md` §9.2)
| Event | Text | Colour | Jump to |
| --- | --- | --- | --- |
| a `Take` becomes `Hold` (§4.1 done) | `AI 2 took Village: holding` | own | Q |
| a `Take` failed, falling back | `AI 2 attack on Village failed: falling back to Farm` | yellow | R |
| a `Take` failed, dissolved | `AI 2 attack on Village failed: squads returned to you` | yellow | mean centroid |
| the last squad of a group dies | `AI 2 destroyed` | red | where it died |

Hand-over and take-back make no toast (the player just did it).

## 8. What the sim exposes
`simcore::Delegation`:
- `std::uint32_t handOver(const World&, std::span<const std::uint32_t> squads, std::uint32_t point)` → g, or
  0 refused (§2), with the refusal reason readable for the cursor flash;
- `void release(std::uint32_t squad)`; `std::uint32_t groupOf(std::uint32_t squad)` (0 = player's);
- `void update(World&)`; `std::uint64_t stateHash() const`;
- `groups()` → per group: g, task (`Take`/`Hold`), point, `u_h`, squads, and its commander's `intent()`
  (`opponent-ai.md` §9: jobs, goals, plan with S and phase);
- events since the last `update` for the toasts of §7.4: `TakeDone(g, Q)`, `TakeFailed(g, Q, R or none)`,
  `GroupDestroyed(g)`.

simcli: `--delegate P:squads:point[@tick]` (e.g. `--delegate 0:1,2,4,6:village@0`; several allowed), so
soaks can run a half-delegated side.

## 9. Campaign battles and the operational scale
- A campaign battle (`campaign-battles.md`) is fought the same way: posts are points, so `Take(post)` and
  `Hold(post)` work unchanged. A player can hand every squad to groups and watch, which plays like AI vs AI.
- The opponent-AI work queued for campaign battles (a defender's hold-and-counter-attack mode,
  `campaign-battles.md` §14 "Design") is written so that `Hold(Q)` is its per-post building block.
- **Operational scale** (the reconciliation's reason for H5): a "company" is a group. Later work, each one
  more task or one more level: tasks `Screen`, `Delay`, `Attack by fire`; groups of groups (a battalion
  commander that hands tasks to company groups); a group's own AI level (a veteran or green commander).
  None of these needs anything below the `Delegation` interface to change.

## 10. Worked example: map 01 demo, ADC hands four squads the village
ADC (player 0) at tick 1 (the first tick its squads exist, §3.1) selects Rifle Squad 2 (index 1, leader (400, 60)), Rifle Squad 3 (2, (620, 60)),
the Weapons Team (4, MG, (440, 40)) and the Ardent (6, MBT, (502, 30)), presses H and clicks the village
(512, 520), neutral → `Take(village)`, group **A1**. Squads 0, 3 and 5 stay with the player.
- **Think at tick 40** (player 0's cadence). The group: line squads 1, 2; G ≈ mean of their centroids ≈ (510,
  60) (worked from the leaders; the build measures centroids, `opponent-ai.md` §13 "Spawn point ≠ G").
  `u` = normalise((512, 520) − (510, 60)) = (0.0043, 1.0000). Straight draw shown (the seed of §3.2 decides):
  S = (512, 520) − 200u = (511.1, 320.0); `v` = (−1.0000, 0.0043); stage goals for k = 0, 1 at ∓20 m along
  `v`: squad 1 → (531.1, 319.9), squad 2 → (491.1, 320.1). MG → S. The Ardent: no goal until the first
  squad is on the stage line (§5.5 there). All three Moves are held (§3.3) and submitted at tick 60.
- Squads 0, 3 and 5 get nothing from A1: the player is moving squad 0 on the farm and keeping 3 on the
  east.
- **Tick ≈ 1,500 (illustrative):** squad 2 is pinned 60 m short of its stage goal. Not on a point: it
  falls back (R2; smoke first where #208's grenades are built), then rests 15 s and walks on. The player sees `AI 1: Take Village (staging)` on its
  card and leaves it.
- **Tick 3,000:** the player right-clicks squad 2 forward to a hedge (Move for tick 3,002). The host
  releases squad 2 first: its held commands are dropped, A1 now has one line squad. At the think at 3,000
  (after the release in host step 1) squad 1's stage goal becomes S itself (n = 1): 20 m from its old goal,
  more than `reissue_m`, so a new Move for tick 3,020. Squad 2 follows only the player from now on.
- **Assault, capture:** squad 1's slot is the village centre (n = 1). When the village becomes ADC's, the
  task turns to `Hold(village)` with `u_h = u'` ≈ (0, 1), north, toward EDP's side; squad 1's hold slot is
  (512, 520), its assault slot already, so no new Move; the MG's goal becomes C (512, 520); the Ardent's
  `C − 150 u_h` = (511.4, 370.0), 150 m south of the village and out of its streets. Toast `AI 1 took
  Village: holding`.

## 11. Not in v1
AI garrisoning; tasks other than Take and Hold (screen, delay, attack by fire, area or line objectives that
are not points); several groups co-ordinating (two groups given the same Q each run their own plan); a
whole-side "AI, play for me" toggle mid-match (today: `-ContentionAI` at start); the nudge (§5); per-group
AI levels; command delay or radio range for orders to groups (all groups hear instantly).

## 12. Build order
- **Sim #317 (`role:sim`):** `simcore::Delegation` and the group mode of `Commander` (scope, task, outbox, §2–5,
  §8), simcli `--delegate`. Tests T-DEL-1 to 7. After #311 (the vehicle waits) so §4.1 inherits it. No
  `World` change, no reference hash moves (no reference run delegates).
- **Unreal #318 (`role:unreal`):** keys, order bar row 3, cursor, badge, labels, group lines, groups list,
  toasts (§7), the host order of §3.1 with release-before-submit in the player controller. After the sim
  issue and #209 (commanders in the sim subsystem).
- **Snapshot (#265):** carry `Delegation` state (§3.4); noted on that issue.

## 13. Tests the sim must pass (T-DEL)
Open grid, point rules, rifle squad as `opponent-ai.md` §13, but the **delegating player is player 0**
(thinks on ticks 40k, its commands run on 40k + 20), level `normal`, seed 1, unless stated. "Spawn point ≠ G"
(there) applies to every stage point and slot below that is not exact. Squads are spawned by tick-0
`SpawnSquad` commands and exist after tick 0's step, so every hand-over below is made at **tick 1** (§3.1):
player 0's first group think is at tick 40 and its first held commands run at tick 60 (#344; v1 of this
section said tick 0, 0 and 20).

- **T-DEL-1 (Take, then Hold, no churn):** point N (100, 400) r 20 owner none. Squads: 0 rifle (player 0)
  at (100, 100); 1 rifle (player 0) at (300, 100), never delegated, never ordered; 2 a generic 1-soldier
  squad (player 1) at (480, 480), stationary. Hand over {0} → N at tick 1: g = 1, task `Take`. Over 6,000
  ticks: exactly **two** commands for squad 0, both `Move`: tick 60 to its stage point (as T-AI-6, from the
  measured G and the group seed's draw), then after arrival to exactly (100, 400); every command tick ≡ 20
  (mod 40); **no command for squad 1**. N's owner is player 0 by tick 6,000, the task is then `Hold(N)` with
  `u_h` = the plan's `u'`, and no third command follows (the hold slot is the assault slot). (Squad 2 is at
  least ≈ 357 m from every player-0 position, the closest being on the right-flank leg from (214.7, 236.2)
  to N; beyond a rifleman's 240 m with room for formation offsets: no contact.)
- **T-DEL-2 (take back cancels held commands):** T-DEL-1's setup. (a) At tick 50 (after the think at 40,
  before the held Move runs at 60) the host calls `release(0)`: the replay has **no** command for squad 0,
  its leader is within 1 m of (100, 100) at tick 2,000, and `groups()` is empty from tick 50. (b) Instead at
  tick 50 the host gives squad 0 a player `Move` to (300, 300) for tick 52 through the release-then-submit
  path: squad 0's only command in the replay is that Move. Isolation: without either, the tick-60 `Move` is in
  the replay.
- **T-DEL-3 (Hold slots, sorted):** points H (100, 100) r 20 owner player 0, E (100, 400) r 20 owner player 1.
  Squads: 0, 1, 2 rifle (player 0) at (60, 60), (100, 60), (140, 60); 3 a generic 1-soldier squad (player 1)
  at (480, 480), stationary. Hand over {0, 1, 2} → H at tick 1: task `Hold`, `u_h` = (0, 1) (toward E), `v_h`
  = (−1, 0). At tick 60 exactly three `Move`s, in squad order: squad 0 → (90, 100), squad 1 → (100, 100),
  squad 2 → (110, 100) (sorted by `dot(centroid − H, v_h)`: squad 2 ≈ −40, 1 ≈ 0, 0 ≈ +40; so nobody
  crosses). Each then gets at most one `Face` and nothing else in 4,000 ticks.
- **T-DEL-4 (vehicle and garrison in Hold):** (a) T-DEL-3 with an `adc_mbt` (player 0) squad 4 at (100, 20)
  added to the group: its `Move` at tick 60 goes to (100, 100) − 150 × (0, 1) = (100, −50), clamped into
  the map as `opponent-ai.md` §5.3 does (edge cell centres): exactly (100, 1) on the 2 m grid.
  (b) Map 01 with the demo scenario's points, EDP passive (`--passive 1`); an ADC rifle squad spawned at
  (186, 385) is sent `Garrison` on the farmhouse at tick 0 (a player order). At the first tick its
  `garrisonState` is `Garrisoned`, the host hands it over → farm (owned by player 0): task `Hold(farm)`; the
  group sends it **no command** in the next 2,000 ticks. Isolation: the same squad not garrisoned, standing at
  (186, 385), gets a `Move` to (206, 385) (one holder: offset 0).
- **T-DEL-5 (Take fails):** points H (100, 100) r 20 owner player 0, N (100, 400) r 20 owner none; squad 0
  rifle (player 0) at (100, 140); squad 1 generic (player 1) at (480, 480), stationary. Hand over {0} → N
  at tick 1. Before the `update` of tick 200 the test sets 6 of squad 0's 8 members dead (hp 0, through the
  same hook T-AI-7 uses for suppression): 2 / 8 = 0.25 ≤ `spent_frac` 0.34, spent. The think at 200 makes
  the task `Hold(H)`, emits `TakeFailed(1, N, H)`, and sends at tick 220 a `Move` to exactly (100, 100).
  Second case: no point owned by player 0 (H owner none): the group is dissolved at tick 200 and squad 0
  gets no command after 200.
- **T-DEL-6 (refusals, membership):** `handOver` returns 0 for: {an MG team} → N (Take with no line squad);
  {} ; a 10th group. A squad handed to group 2 while in group 1 leaves group 1 (group 1 dissolved if it is
  empty). An `Idle`-kind squad in a request is left out of the group.
- **T-DEL-7 (determinism, no cheating):** (a) map 01 demo, `--delegate 0:1,2,4,6:village@0` (made at tick 1), EDP opponent
  commander on (player 1), 6,000 ticks, run twice: identical replays, `World::stateHash()`,
  `Delegation::stateHash()` and `Commander::stateHash()`; `World::fromReplay(replay, 6000)` (no commanders)
  gives the same `World::stateHash()`; Linux = Windows (CI compare, lead). (b) T-AI-5's knowledge firewall
  with player and roles swapped (the hidden squads are player 1's, the group is player 0's squads 1, 2 →
  N): identical group command logs and `Delegation::stateHash()` in worlds X, Y, Z.

## 14. Taste calls for the PO
1. **Any order takes a squad back** (§5), rather than a nudge that hands it back to the AI after a few
   idle seconds.
2. **Two tasks only, picked by the point's owner** (§2): click a point you do not hold → Take; one you hold
   → Hold. No line or area objectives in v1.
3. **A failed attack falls back to the nearest held point** and stays delegated (§4.1), rather than
   returning the squads to the player where they are.
4. **Delegated groups react as fast as the opponent** (2 s think, 1 s delay) and hear orders instantly: no
   radio delay or command range in v1.
5. **Up to 9 groups**, shown as `A1`–`A9` badges and a groups list (§7).
6. **A delegated group never uses the engineers' charges** (§6, #482): the opponent AI blows a charge on a
   house the enemy holds, your own delegated engineers do not, they attack as riflemen. The other answer,
   if delegated attacks stall on held houses: a per-group "may use charges" switch (`Post-slice`).
