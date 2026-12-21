# Showcase fight: an assault on the village's south houses (v1: #1320 designed)

*One fight on map 01 where everything the PO asked for (ADR-0013, #1315) happens in a few minutes: walls holed and
storeys brought down, a vehicle knocked out and left as a wreck, fire both ways, squads crossing open ground into
cover, smoke. The lead films it after every change; the PO plays it as the attacker. Scenario:
`data/maps/greybox_01/scenario_showcase.json`. Realism notes, the variants tried and every number measured:
`docs/research/54-showcase-fight.md`. No new rule: it uses the sim and the commander AI as they are. Gaps found, filed
as issues: §6.*

**Design aim:** a short, loud, readable fight with a winner. The attacker has every tool (tank, mortar, smoke,
engineers, three rifle squads) and the defender enough guns and positions that no single roll decides it (the
lead's note on #1320 from the crossing plans: the objective is through the defended ground, several weapons a side).
**Fun first** on the odds, the clock and the defender's early counter-attack (§3). **Realistic** in everything the
sim already models: sight, fire, cover, HE against houses and vehicles.

## 1. What it is for and how to run it
| Use | How |
| --- | --- |
| Measure (AI vs AI) | `simcli --data data --map-file data/maps/greybox_01/map.json --scenario showcase --ai 0,1 --seed N --ticks 12000` |
| Film (AI vs AI) | `tools/unreal/run_film.ps1 -Out <folder> -Scenario showcase -AI both -Seed N -From 0 -To 420` (#1321) |
| Play (PO attacks, AI defends) | `tools/playtest/play.ps1 -Scenario showcase`: the game's default AI plays side 1, EDP |

Seeds worth filming (research §4): **31** (the Sevrin knocked out on the north road at 0:55, the Ardent by a rocket
in the south field at 1:08, two storeys down, ADC wins at 5:48), **7** (the Sevrin knocked out inside the village at
1:20 with 20 men passing its wreck), **15** (the Ardent knocked out at 1:46 in the field the squads cross; 34 men
pass it).

## 2. The ground
The south half of map 01's village and the fields south of it (`map01-buildings.md`, `map01-cover.md`):
- **The houses.** Two points of 22 m: **West houses** at (496, 478) between `village_house_1` and `village_house_2`,
  **East houses** at (540, 486) between `village_house_4` and `village_shop`. Brick houses with timber floors, so HE
  holes them and brings upper storeys down (`destruction-v2.md`); the shop has a concrete slab. The village walls at
  y 450 face south.
- **The approach.** About 300 m of fields from ADC's start to the village edge, crossed by the field hedges at y 210
  and 220, the hedge line at y 300 (gap at the main road), the paddock walls, bales and the old hulks on the road
  (`maps.md`): cover to bound between, open ground between the covers.
- **No one starts in the village.** A scenario force must start 40 m from every prop (`props.md` §4.2), and the
  village is full of them. EDP starts on its flanks and to the north and walks in (§3). That walk is part of the
  show: both sides move in the first minute.
- **ADC's start line** behind the field hedges is out of sight of the village; the first shots come at 0:31–0:34,
  about 300 m, as ADC's squads come up to the field hedges and EDP's guards are already in their houses.

## 3. Forces, points and clock (`scenario_showcase.json`)
Force order is squad order; the commander breaks ties by squad index, so reordering forces changes the measured
fight.

| # | Side | Unit | At | Job the commander gives it (`opponent-ai.md`) |
| --- | --- | --- | --- | --- |
| 0 | ADC | Pathfinder team (4) | (600, 190) | `Guard` of the start line |
| 1–3 | ADC | Rifle squad (9) ×3 | (420, 140), (570, 135), (640, 140) | `Attack`: the group |
| 4 | ADC | Combat engineer section (8) | (460, 120) | `Attack` (breaches a held house in the assault, R4b) |
| 5 | ADC | Ardent tank | (430, 110) | `Vehicle`: waits for the group, then the stage point at 150 m stand-off |
| 6 | ADC | Guided mortar section (4) | (420, 40) | `Mortar`: HE on seen enemies, 200 m minimum range |
| 7 | EDP | Motor rifle squad (8) | (408, 478) | `Guard` of West houses: walks in, garrisons a house (§5.7) |
| 8 | EDP | Motor rifle squad (8) | (625, 486) | `Guard` of East houses: the same |
| 9 | EDP | Motor rifle squad (8) | (480, 660) | `Attack`: the reserve, rides the Sevrin towards ADC's start line (below) |
| 10 | EDP | MG team (3) | (408, 505) | `Support`: the reserve's stage point |
| 11 | EDP | AT team (3) | (625, 460) | `Support`: the same; holds fire until armour is in range (R3) |
| 12 | EDP | Sevrin APC | (590, 665), facing (515, 300) | `Vehicle`: first carries the reserve (`transport.md` §12) |
| 13 | EDP | MG team (3) | (625, 512) | `Support`: the reserve's stage point |

**Points and clock.** Start line (600, 190), radius 20, owned by ADC; West and East houses owned by EDP. Tickets
200, one every 2 s per point of difference (`scenarios.md` §4), capture 30 s, time limit 10:00. So:
- ADC holds 1 point to EDP's 2 and bleeds from tick 0: **it must take a house point by 6:40** (200 tickets at
  0.5 a second) or lose. One house makes it 2–1 and EDP bleeds instead. **Fun first:** an attack clock the player can
  read on the HUD; 6:40 is the fight's length the issue asks for (3–6 minutes of play) plus the walk.
- ADC's own point is there for two reasons: it gives EDP's garrisons a threat point from tick 0, so they choose houses
  facing south (`opponent-ai.md` §5.7: before any contact the threat point is an enemy or neutral point), and it
  halves ADC's bleed. Its guard is the Pathfinder team, the line squad nearest the point at tick 0; it stays there all
  fight.
- EDP is **ahead** (2 points to 1), so its unthreatened reserve takes the cheapest enemy point as target: ADC's start
  line (`opponent-ai.md` §5.6). That plan sends EDP's MG and AT teams (`Support`: the plan's stage point) south, and
  the reserve, 110 m from the Sevrin with a long walk ahead, rides (`transport.md` §12): it boards by 0:38 in all 40
  measured matches and the Sevrin drives it at normal pace towards the stage line, letting it out when an enemy is
  seen within 300 m, it arrives, or the plan leaves its stage phase. That happens by the Sevrin's start in 20 matches,
  on the north road in 9, in the village in 11; from then on the Sevrin is an ordinary `Vehicle`. Either way it comes
  into the tank's sight and most vehicle kills are it (research §4). **Fun first** (research §2: doctrine would hold
  the reserve longer).
- No weather block: clear. Fog would cut the tank's 300–500 m shots.

The second MG team and ADC's rifle squads starting 70–85 m south of the field hedges (50 m further back than the first
try) are the two scenario choices that made each of the five items happen in most seeds (31 to 40 of 40; all five in
one match: 24 of 40) with a defender that still wins 3 matches in 10 (research §5, variants A–G).

## 4. What must happen, measured
Each item is a counter over one match, read from `World` events and reads and nothing else, counted from tick 0 up
to the step whose events hold `MatchEnded` (that step included). simcli gets these counters in #1353; until then
the scratch harness of research §3 computes them.

| Item (#1320) | Counter: the item happened at the first tick where |
| --- | --- |
| 1 a wall holed and a storey or building brought down | there has been a `SectionDamaged` with `sectionState` ≥ 1, **and** a `FloorLost` or a `BuildingDamaged` with `buildingState` ≥ 2 (state 2, `structural`, takes the upper storey off without a `FloorLost`: `building_damage.states[2].floors_lost` 1) |
| 2 a vehicle knocked out by a targeted hit, left as a wreck men use for cover | a `VehicleDamaged` with outcome `KnockedOut` or `BrewedUp`. Wreck use (2′, a whole-match check; its time is the knock-out's): 5 or more foot soldiers, either side, were within 20 m of a wreck's position at some 1 s sample (hulks are no cover yet, §6) |
| 3 sustained fire both ways | both sides fired (`Shot`) in the same 10 s window (window k = ticks 200k to 200k + 199). A whole-match check on top: over the match both sides fired in 6 or more windows; the time is still the first shared window |
| 4 squads moving in formation across open ground into cover | the second of the attacker's rifle, engineer or recon squads has, at a 1 s sample: moved its leader 100 m or more in total, stopped (`moving` false), with half or more of its living men at `soldierCoverRank` ≥ 1 |
| 5 smoke used at least once | a `SmokeLaunched` (any source) or an `Impact` with `shell` Smoke |

Item 4 is a proxy: the sim moves squads in formation and stops them in cover (`formations.md` §11); the counter
checks that it happened after a real advance. Item 3's 6 windows is one minute of two-way fire.

**Measured** (research §4; seeds 1–40, `main` at eb4529c1; times are match time):

| Item | Seeds 1–20 | Seeds 21–40 | Median time |
| --- | --- | --- | --- |
| 1 hole and storey | 16 | 19 | 0:49 |
| 2 vehicle knocked out | 18 | 19 | 1:19 |
| 2′ … 5+ men near its wreck | 11 | 13 | 1:05 |
| 3 fire both ways | 20 | 20 | 0:33 (both-side windows: median 18, fewest 11) |
| 4 two squads into cover | 18 | 13 | 3:28 (one squad: 37 of 40) |
| 5 smoke | 20 | 19 | 1:07 |
| **all five** (item 2 without 2′) | **13** | **11** | 3:35 |

**The fight, typically:** first shots at 0:32 as ADC's squads come up to the field hedges; the tank's first HE rounds
hole the east house at 0:40 and drop its upper storey at 0:48; the Sevrin carries EDP's reserve south and dies to the
tank's gun at about 1:05–1:20 (the AT team kills the Ardent in 4 matches in 40, in 3 of them instead of the Sevrin);
smoke at about 1:07 from the tank's dischargers or a pinned squad; ADC's squads reach cover after their advance, two
of them by 3:28 (median), and the fight is over by about 4:05 (last shot, median). ADC wins 28 of 40 (12–8 in seeds
1–20), mostly by killing every EDP soldier; EDP wins 12, mostly on ADC's tickets at 6:40.

## 5. Re-measure when
- **S-HULK (#1335) merges:** wrecks become cover; re-run 40 seeds and replace row 2′ with men taking cover behind a
  wreck (the counter then reads the hulk cells; a new line in #1353 or its successor).
- **Anything changes the commander, combat, vehicles, destruction or map 01:** re-run and compare with research §4.
  The fight is not pinned by a test (it is AI vs AI and moves with every sim change); the five rates are the check.
  If an item drops below half the seeds, tune the scenario first (starts, forces, points), as research §5 did.

## 6. What the AI is given, and what it lacks
Both sides are the control-mode commander (`opponent-ai.md`), told only the points: ADC attacks the houses (its
target choice, §5.2–5.3), EDP guards them (§5.1) and, ahead on points, counter-attacks (§5.6). Nothing scripted. What
it lacks for this fight, measured over 40 seeds (research §4):

| Gap | What happens today | Issue |
| --- | --- | --- |
| Wrecks are not cover | knocked-out vehicles are no obstacle and no cover; men pass them | #1335 (S-HULK, M5) |
| No demolition by charge | a breach charge opens a doorway; no rule brings a storey or a building down by charges | #1351 (design, Post-slice) |
| The attacker hardly uses ram, charges or grenades on a held house | 0 rams, breach charges in 3 matches, a grenade in a window in 1: walls and storeys fall to the tank (40) and mortar (17) | #1352 (design, Post-slice) |
| No defend positions | EDP's MG and AT teams leave their starts for the reserve's stage point (or, with no plan, the point centres) and the APC drives the reserve forward: no fire positions of their own | #287 (defender stance, Post-slice): evidence added there |
| ADC's mortar cannot smoke | the guided mortar has no smoke shell (`smoke.shells`), so the commander's assault smoke (§7) never fires | none: smoke comes from the tank and pinned squads in 39 of 40; a data change would move the slice |
| The five counters live in a scratch harness | the lead cannot re-measure with the stock simcli | #1353 (sim tool, M5, not `ai-ready`) |

The player has none of these limits: the Ram order, breach charges, grenades and the mortar are all theirs to use.
