# Crossing test: site, measurements and realism notes (#1248)

Backs `docs/design/crossing.md`. Everything measured here ran on `main` at 83369bb7, through a scratch harness
outside the repo (§3), except §6 (the tank re-sited for height in sight, #1326), which replaces the figures of
§4.1–4.6 for the shipped scenario. Nothing in this note is a playtest: these are sim runs with scripted orders.

## 1. Why the test
The PO, through Codex's brief (`docs/art/claude-brief.md`, 20 Dec 2026, #916), said the current targeting-and-damage
loop "doesn't sound like fun". Codex's samples on the slice (seeds 1–10, AI on both sides): 58 vehicle losses, 46
on the first penetrating hit, 6 mobility and 3 firepower kills; and on seed 3 one ordinary Smoke order saves an IFV
only if given in an 8-tick window (ticks 9151–9158). The loop is decided by reflexes and luck. The test asks for a
decision made before the move.

## 2. Realism notes
- **Evacuation precedence.** NATO and US Army medical evacuation use precedence categories with target times from
  wounding to treatment: *urgent* within 2 h (in current doctrine often 1 h, the "golden hour"), *priority* within
  4 h, *routine* within 24 h (US Army FM 4-02.2 / ATP 4-02.2, *Medical Evacuation*, 9-line request, line 3). The test
  keeps the three tiers and compresses hours to minutes (2:00, 6:00, 15:00): **fun first**.
- **Carrying a man.** A fireman's carry or a two-man drag moves at a slow walk, about 1 m/s, and exhausts the bearer
  in a few hundred metres; stretcher parties of four take turns. Our 1.2 m/s for 656 m with no rests and one bearer
  is generous: **fun first** (no fatigue model in the sim). Loading a casualty into a vehicle takes seconds when he
  is already carried, so the lift (`pickup_s` 2) is the only pause.
- **The tank's gun.** A modern 125 mm autoloader fires about 7–8 rounds a minute (our `cannon_125`: 7/min, 8.6 s
  between shots). A real crew needs a few seconds to lay on a new target (acquire, range, fire); ours fires the
  tick the target is first seen and the gun is on (§4.4). That gap is the S-LAY open question (`crossing.md` §11).
- **What stops a tank and what does not.** A tank with a track off still has a working turret and gun; one with the
  gun or fire control out can still drive. The sim has both (`vehicles.md` §8.5): `immobilised` and `disarmed`. The
  test needs the player to tell them apart at 40 m without a health bar (U-TANKSTATE).
- **Smoke.** A grenade cloud is radius 8 m, builds in 4 s and lasts 60 s; a discharger salvo puts three 8 m clouds
  26–30 m out in 2 s (`combat.md` §6). An APC carries two salvos.

## 3. Method
A scratch C++ program links the worktree's `simcore` and loads the shipped data, map 01 and a scenario file:
- `los`: per-cell opacity from one observer (`losOpacity`, peek included), written as an image;
- `sweep`: the stretches of a route a given observer can see, with the spotting range model
  (R = eye × signature × posture × (1 − concealment) × (1 − min(opacity, 1)));
- `run`: a scenario with scripted orders (Move, Route, Smoke, Fire hold/at will, Mount, Engage) at given ticks,
  printing kills, penetrations, vehicle damage, smoke, the tank's shots and arrivals.
40 seeds each (1–40). "Across" = the Bulwark alive in the village (x 440–580, y 440–570). No AI commander on
either side: the tank sits with fire at will, as in the shipped scenario.

## 4. Results
### 4.1 Where the tank sees
Candidate tank spots on the open ground east of the road, by the length of main road (x ≈ 513) each sees between the
start (y ≈ 850) and the village (y ≈ 570):

| Tank at | Road seen | Range | Start zone, exit zone, west route |
| --- | --- | --- | --- |
| (900, 680), shipped | y ≈ 618–742 (~110 m, three short hedge shadows) | 387–395 m | hidden; the west route shows only at the hedge corner (295–297, 716–738), 606 m |
| (930, 690) | y ≈ 612–682 (~60 m) | ~417 m | hidden; the field north of the orchard too |

The ridge, the hills and the valley floor change nothing: LOS is 2D (`maps.md`, map 01's Ridge row). This is why
the test is on map 01, where hedges, woods and buildings are the only things that hide.

### 4.2 The lane, tank at (900, 680) (shipped)
Bulwark ordered at tick 20 from its start (521, 925) down the main road to (512, 540); it is in the village at tick
600 (29 s) if it lives.

| Orders | Across | Notes |
| --- | --- | --- |
| Move fast | 10/40 | one shot per crossing, sometimes two; every penetration kills (side armour 4) |
| Move fast, hold fire | 10/40 | the Bulwark firing back makes no difference in the lane: it is already seen |
| Move normal | 13/40 | |
| Move fast + own discharger salvos toward the tank at ticks 340 and 450 | 9/40 | no gain |
| Move fast, an earlier scratch layout with the tank at (920, 680) | 16/40 | the tank 20 m further east sees the same lane |

### 4.3 The way round (tank at (900, 680))
Bulwark route (300, 858) → (289, 700) → (250, 590) → (270, 430) → (380, 500) → (500, 512), from tick 0.

| Orders | Across | Arrives |
| --- | --- | --- |
| Route fast | 40/40 | tick 2740 (137 s) every seed |
| Route normal, hold fire | 40/40 | tick 2740 |
| Route normal, fire at will | 10/40 | at the hedge corner the Bulwark spots the tank at 606 m and opens fire with its HMG (firing posture 2.0); the tank sees it and kills it |

A rifle squad on foot round the west, hugging the hedge, at normal pace (unencumbered), from (500, 900): route
(300, 858) → (289, 830) → (289, 650) → (292, 612) → (330, 580) → (400, 540) → (470, 520), 656 m of legs: 6546 ticks
(5:27, about 2.0 m/s), never spotted. The Bulwark's way round is 918 m of legs: from its start (521, 925) through
the six waypoints above, 231 + 158 + 117 + 161 + 130 + 121 m; 918 m / 137 s = 6.7 m/s.

### 4.4 Smoke screens (tank at (930, 690), 60 m lane)
A scratch variant: a rifle squad placed at the road (500, 684) and the AT team at the orchard edge (494, 630), both
with fire held, each throwing its two grenades in two waves (ticks 20 and 230) to cover y 624–686; the Bulwark
(fire held) dashes down the road at tick 300.

| Screen | Across |
| --- | --- |
| none | 31/40 |
| four grenades, gap near y 652 | 32/40 |
| four grenades, shifted to cover the north tip | 32/40 |
| four grenades + the Bulwark's own salvo at the lane entry | 33/40 |

No screen improved survival by more than 2 seeds. In the losing seeds the gaps left by 8 m clouds (a cell of
the road at y 652, or the north tip at y 685–687) were enough: the tank fires within a tick of first sight, so the
first uncovered tick is the shot. This is the finding behind the S-LAY open question.

### 4.5 The missile
- AT team walking from behind the orchard (462, 626) to its edge (494, 630) at normal pace: the tank sees it first;
  team members killed in 28/40; the tank is never hit.
- The same at careful pace: the team halts on contact short of a line of sight: no shot (one disarm in 40).
  An `Engage` order on the tank after it halted did not help.
- AT team spawned in place at the orchard edge (494, 630), fire at will, tank at (930, 690), the Bulwark stopping
  at the lane entry to fire a salvo toward the tank and then dashing: tank knocked out 24/40, immobilised 4,
  disarmed 4; Bulwark across 33/40.
- AT team spawned in view at (600, 705), about 300 m, tank at (900, 680): knocked out 10/40, disarmed 2.

Read: the light missile wins when the team is already in place unseen; walking up to a firing position in the
tank's sight loses. In the shipped scenario the AT team starts in the copses, so killing the tank is a slow,
careful option (find a spot the tank cannot see, set up, then fire), not the default plan.

### 4.6 The deadlines
From §4.2–4.3, loading the four wounded (about 28 s carrying them the 33 m to the ramp at 1.2 m/s + 2 s lift,
from S-CARRY's rules) and the routes:

| Plan | Arrival | W₁ (2:00) | W₂, W₃ (6:00) | W₄ (15:00) | Result (needed 3) |
| --- | --- | --- | --- | --- | --- |
| Lane, loaded | ~1:10 | saved | saved | saved | won 4/4 if the Bulwark lives (10–13 of 40 unscreened) |
| Way round, loaded, hold fire | ~2:57 | lost | saved | saved | won 3/4 |
| All on foot round the west | ~9:10 | lost | lost | saved | lost at 6:00 |

So the deadlines make each plan's cost visible and give the safe plan a win; the urgent man is the prize for a plan
that makes the lane safe.

## 5. Not measured
- The carry itself (S-CARRY is not built): the foot times are 656 m ÷ 1.2 m/s (546 s) plus
  the lift, not runs.
- Anything with an AI commander (the test has none by design).
- Unreal: nothing in the test was looked at in the engine; the scenario is not wired to a play path yet (U-CROSS).

## 6. The tank re-sited for height in sight (#1326)
Measured on `main` 0e6a4f58, where relief blocks sight (#1323) and hull-down halves the hit chance (#1324). Same method
as §3, with the scratch program built against that commit; the sight figures use the sim's `losOpacity` with
heights (tank 2.4 m, Bulwark 2.3 m, hull 1.9 m, standing 1.6 m, crouched 1.1 m) and the spotting range of §3.

### 6.1 The sweep
Every 4 m of x 781–1001, y 541–841 (4,008 cells of open ground), each scored on the metres of main road where it spots
a Bulwark driving fast, and on whether it sees any of: the start zone, the exit zone, the Bulwark's way round (§4.3's
waypoints), the foot route.

| Tank at | Bulwark seen on the road, y | of it with the hull showing | Distance to (513, 680) | Hidden: start, exit, way round |
| --- | --- | --- | --- | --- |
| (900, 680), before | 620–637 and four gaps in 670–697 (30 m) | 620–631 | 387 m | all |
| (836, 612) | 576–701 (122 m) | 84 m | 331 m | all; nearer than wanted |
| **(880, 616)**, shipped | 588–693 (106 m: the lane) and 580–583 (4 m) | 588–639 | 373 m | all |
| (880, 620) | 574–691 (114 m) | 66 m | 372 m | sees 8 cells of the exit zone |

Every such site looks at the north of the lane across the ridge's west end. In a second sweep (y up to 901, lanes of
60 m or more) all 171 sites that hide the four areas see the Bulwark hull-down for its first 24 m or more. A 2 m sweep
round (880, 616) keeps all three areas hidden at x 878–884, y 614–618.

A man on the road is spotted at y 590–637 at the normal pace, and nowhere when crouched (range 360 m); the ground
leaves a clear ray to a crouched man at y 588–629 and to a prone one at y 588–623. A rifle squad holding fire that goes
down the road to y 690 and on at the careful pace toward (505, 615) spots the tank, halts at y ≈ 632 and is never
spotted (seeds 1–40, 5,000 ticks).

### 6.2 Runs
Seeds 1–200 unless noted.

| Orders | Across | Tank | Notes |
| --- | --- | --- | --- |
| Lane from tick 20: fast; fast, hold fire; normal; fast with salvos at ticks 340 and 450 | 115 each | untouched | seeds 1–40: 24. In the village at tick 580 (§4.2 counted 600). First spotted at tick 431 (y 689), shot at tick 435, one shot in every run |
| Way round (§4.3), normal pace, fire at will or hold fire | 200 | untouched | tick 2740. Fast pace, fire at will: the same |
| The same with waypoints (296, 858), (296, 660) beside the hedge | 10 of seeds 1–40 | untouched | spotted at (297, 678) |
| Loaded, leaving at tick 1200 | 115 | untouched | in the village at tick 1755, 4 of 4 treated |
| `smoke_the_lane.json`; the same without its smoke | 115; 115 | untouched | tick 2155 on seed 1 |
| `the_way_round.json` | 200 | untouched | tick 3926 on seed 1, 3 of 4 |
| Rifle squad on foot (§4.3's route), hold fire | | untouched | never spotted (seeds 1–40); arrives at tick 7374 on seed 1 |
| AT team placed at (462, 626), to (494, 630), careful | | knocked out 155, immobilised 10, disarmed 7 | men lost in 37 runs |
| The same, normal | | knocked out 21, immobilised 3, disarmed 5 | men lost in 200 |
| AT team placed at (494, 630); the Bulwark halts at (514, 720), fires a salvo at tick 400, dashes at 460 | 135 | knocked out 35, immobilised 6, disarmed 11 | men lost in 198 |

**Smoke from the road.** Rifle squad and AT team run down the road to y ≈ 692, out of sight, and throw onto the
road ahead; the Bulwark dashes, loaded, about when the second wave is thrown. The y of each grenade on the road
(x 517–520):

| Grenades at y | Across |
| --- | --- |
| 682, 668, 665, 664 (three timings; one throw dropped on seed 1 in the best) | 165, 165, 171 |
| 686, 672, 670, 656 | 121 |
| 682, 668, 675, 668 | 118 |
| 688, 672, 680, 664 | 118 |
| 690, 678, 684, 670 | 121 |
| 684, 672, 672 | 118 |

The hit chance is multiplied by 1 − opacity, so the first group's gain is one shot fired through a cloud's thin edge.
Five other placements within a few metres do not have it, so no design claim rests on it. With grenades at y 682, 650,
666 and 634 the first shot falls at y ≈ 627, in the open half: 115.

Not measured: anything in the engine beyond the automation tests, and the AT walk from the shipped start as a full plan
(four scratch attempts by different routes knocked the tank out on 0–5 of 40 seeds: the team's path round the orchard
decides it).
