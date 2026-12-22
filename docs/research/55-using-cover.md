# 55. Using the cover around you: how often squads under fire lie in the open, and what helps (#1346)

Background for `docs/design/formations.md` §14. Question: in the first film (#1321) a squad seemed to lie prone in the
street beside an unused wall. How often does that happen, why, and which rule makes it rarer without moving the slice's
balance? Confidence: **high** = our own measurement or arithmetic, **medium** = doctrine quoted from an earlier page of
this folder, **low** = judgement.

## 1. The short answer
- **Under fire, 39 % of the men's time is spent in the open**, and 44 % of the infantry deaths happen there (§3).
- **Seven tenths of that time belongs to squads on the move**, and nearly half of it to men suppressed by a mortar burst
  while walking or halted. Searching harder for cover after a shot cannot help most of them; walking a better way can.
- **The film's case was something else** (§4): the men in the street were casualties of three shells, not a squad
  ignoring a wall.
- **What helps:** routes that keep to cover (the open share drops by about a sixth), plus a short group dash that is
  worth 1.4 men of 9 when a wall is 8 m away. What does not: moving a bound's end onto cover, longer dashes (§5, §6).

## 2. Doctrine
- Under fire, take the nearest covered position; a rush lasts 3–5 s: `45-soldier-drills.md` §2 (**medium**, quoted there).
- Choosing covered and concealed routes when time allows, and leaving the impact area of indirect fire instead of lying
  down in it, are standard infantry teaching. **Low**: the current manuals could not be opened for this page (the public
  copies failed to load), so nothing is quoted and no number here rests on them.
- A rush is "a few metres a second" for 3–5 s (`43-soldier-movement.md` §4, **medium**); the sim's fast pace is 3.3 m/s,
  so 16 m takes 5 s.

## 3. What the slice shows today
**Method.** A read-only counter in a scratch copy of `simcore` (`main` 20be304e; with every switch off it returns
`main`'s hashes: slice seed 1 = `55f9c2af49ba13be`). Once a second it takes every living man on foot, outside buildings
and carriers, who gained suppression in the last 5 s, and records his cover rank (`formations.md` §11.1) against his own
`lastThreat`, why he is there, and the straight distance to the nearest cell he could use against that threat. Slice, AI
against AI, 36,000 ticks at most. Seeds 1–40 gave 40.5 % in the open; the tables use seeds 1–600.

| 2,398 man-seconds under fire a match | Share |
| --- | --- |
| in the open (rank 0) | **39.3 %** |
| light cover (rank 1) | 17.6 % |
| heavy cover or hidden (rank 2) | 43.1 % (hidden 33.7 %) |

Where the cover comes from, as shares of the same time: hidden from the threat 33.7 %, woods and built-up ground 16.5 %,
walls 5.0 %, buildings 3.0 %, hedges 1.3 %, everything else about 1 %.

**Why he is where he is.** "Slot" = a formation slot on the move. "Mortar" is inferred: his squad has not been "shot at"
for 10 s and his own threat point is under 51 m away (a mortar's is the impact, a gun's is the gun).

| Why | Share of the time | In the open | Of all open time |
| --- | --- | --- | --- |
| Halted, shot at (§13.4's case) | 15.4 % | 28.5 % | 11 % |
| Halted, mortar | 10.7 % | 48.3 % | 13 % |
| Halted, walking to his cover cell | 3.1 % | 52.9 % | 4 % |
| Moving, slot, mortar (squads of 4 or more) | 14.0 % | 59.2 % | 21 % |
| Moving, slot, mortar (teams of 2 or 3) | 6.8 % | 59.7 % | 10 % |
| Moving, slot, shot at | 12.7 % | 30 % | 10 % |
| Broken or falling back, moving | 8.8 % | 49.5 % | 11 % |
| Bounding, the half that rushes | 9.9 % | 31.7 % | 8 % |
| Bounding, the half that covers | 7.9 % | 23.1 % | 5 % |
| Reacting to contact (the get-down) | 6.5 % | 19.8 % | 3 % |
| The rest (direct HE, broken and halted, no free cell) | 4.0 % | 30 % | 3 % |
| **All moving / all halted** | **69.0 / 31.0 %** | **39.9 / 38.0 %** | **70 / 30 %** |

The drills do their job where they run: 20–32 % in the open. The mortar rows do not get a drill at all, by an earlier
ruling (`drills.md` §14.1: a squad must not stop in the beaten zone).

**How far the cover was.** Of the men in the open, a usable cell lay within 6 m for 40.5 %, 12 m for 54.4 %, 16 m for
62.4 % and 24 m for 84.5 %; 15.5 % had none in 24 m. Halted men hit by mortars have almost none within 6 m (0.9 %):
the re-take has already used what there was.

**Deaths** with a known shooter or impact: 86.7 a match, 44.2 % of them in the open.

**Shape.** A squad under fire is 11.8 m wide by 12.7 m deep on the move, against 11.8 by 9.8 m when nobody shoots.

## 4. The film's moment (5:50–5:56, the street south-west of the church)
The film was made on 58e228bf; that build replays it exactly (hash `2108609082ecfe94` at tick 7,200). At tick 7,100, in the
box x 500–550 m, y 515–560 m, there are **2 living men and 15 EDP casualties (3 dead, 12 wounded)**. Three EDP squads came
up the open street close together and were hit by a tank HE round at 5:39.6, a guided mortar round at 5:45.8 and a second
tank HE round at 5:52.2. One of the two living men is beside the wall; the other is in the street.

So the picture is two problems: squads took the open middle of the street (§14.2 answers it), and a casualty looks like
a prone soldier at the game camera (#1363).

## 5. What was tried on the slice
Prototype behind switches, seeds 1–120, same seeds each row. The balance column moves by several points on 120 seeds
(± 9), so it only filters; §7 is the balance test.

| Variant | In the open | Deaths in the open | ADC share |
| --- | --- | --- | --- |
| today | 39.7 % | 43.9 % | 49.2 % |
| **covered routes, +50 %** | 33.1 % | 35.2 % | 53.3 % |
| **covered routes + dash + run** (first dash numbers) | 32.4 % | 35.2 % | 54.2 % |
| the same, bursts also count as "shot at" (#896) | ≈ 32 % | 35.3 % | – |

A first series used a narrower "covered ground" (features only, no woods or built-up terrain). It ranks the levers, but
its rows are not comparable with the ones above:

| Variant (first series) | In the open | Deaths in the open | ADC share |
| --- | --- | --- | --- |
| routes +25 % | 36.4 % | 39.8 % | 47.5 % |
| routes +50 % | 35.5 % | 37.9 % | 56.7 % |
| routes +100 % | 33.6 % | 36.5 % | 50.8 % |
| routes +200 % | 33.4 % | 38.1 % | 51.7 % |
| +50 %, covered = within 1 cell / 3 cells | 34.7 / 37.7 % | 37.7 / 40.1 % | 60.8 / 52.5 % |
| dash + run, no routes | 37.5 % | 43.9 % | 42.5 % |
| routes + dash, block of cover up to 24 m away | 33.3 % | 36.0 % | 48.3 % |
| routes + dash + bounds that end on cover | 32.8 % | 35.5 % | 52.5 % |

- **Routes do most of the work.** Above +50 % the gain is small and the detours grow (a way up to 2 or 3 times as long is
  accepted), so +50 %.
- **Bounds that end on cover** gain half a point for a second search in every bound: not taken.
- **A 24 m dash** gains nothing over 16 m: not taken.
- **Bursts as "shot at"** (#896) stays parked: the direct HE it would add is about 3 % of the time under fire.

## 6. What the dash is worth: a duel
A 9-man ADC rifle squad halted in the open; an EDP rifle squad 100 m and an EDP MG team 150 m away, all at will. 200
seeds, one minute; living men at the end.

| Wall | Today: own / enemy alive | With the dash |
| --- | --- | --- |
| 8 m ahead | 4.40 of 9 / 1.89 | **5.83** / 0.76 |
| 12 m ahead | 4.80 / 1.36 | 4.80 / 1.36 (mostly over `forward_m`) |
| 16 m ahead, `forward_m` 12 | 4.80 / 1.41 | 4.80 / 1.41 (none) |
| 16 m ahead, `forward_m` 20 and a radius of 10 cells | 4.80 / 1.41 | **4.02** (worse) |
| end of a wall 6 m to the side, 4 m ahead | 4.96 / 1.36 | **5.88** / 0.88 |
| 10 m to the side | 5.00 / 1.25 | **5.47** / 0.82 |
| 14 m to the side | 4.83 / 1.39 | 4.79 / 1.38 |
| 18 m to the side | 4.86 / 1.38 | 4.86 / 1.38 (none) |

"m ahead" is the wall itself; the cells behind it are 2 m nearer, and the squad's own depth adds to the run. Running
instead of walking to the same cells is worth 0.8 men at 6 m to the side (5.80) and 0.3 at 10 m (5.31); the dash adds the
squad's being together behind the wall. Past about 12 m the run costs what the wall gives. Hence 16 m as the outer limit,
10 m of run per covered man and 12 m toward the enemy.

In a slice match the dash is rare: 8–15 of them, 41–71 men, about 6 m each (seeds 1–6, first dash numbers).

## 7. Balance: 1,800 seeds
Stock against the final values of `cover_use`, same seeds, no draws; 95 % intervals are ± 1.96·√(p(1−p)/n).

| Seeds | ADC wins today | With §14 | Δ |
| --- | --- | --- | --- |
| 1–600 | 46.7 % | 49.0 % | +2.3 |
| 601–1,200 | 46.5 % | 50.8 % | +4.3 |
| 1,201–1,800 | 45.5 % | 48.7 % | +3.2 |
| **1–1,800** | **46.2 %** (± 2.3) | **49.5 %** (± 2.3) | **+3.3** (paired ± 3.1) |

**Prediction and result.** The 600-seed run with the first dash numbers (48.7 % against 46.7 %) predicted about +2 points
for ADC, inside the band. Measured on 1,800 seeds with the final numbers: 446 seeds flip to ADC and 387 to EDP, a net +3.3 points, only just clear of chance. It stays inside the
lead's 44–52 %, nearer to even. Every seed's battle changes.

| Seeds 1–1,800 | Today | With §14 |
| --- | --- | --- |
| Man-seconds under fire a match | 2,380 | 2,627 |
| … in the open | 39.4 % | **32.5 %** |
| … moving / halted, in the open | 40.2 / 37.8 % | 32.4 / 32.8 % |
| … squads of 4 or more walking under mortar fire, in the open | 60.6 % | 45.5 % |
| Deaths in the open | 44.5 % | **34.8 %** |
| Deaths a match with a known rank | 86.4 | 87.4 |
| All deaths, ADC / EDP | 53.7 / 51.3 | 54.1 / 50.4 |
| Median end | 15.7 min | 15.9 min |
| Moving squad's footprint, quiet | 11.8 × 9.8 m | 11.8 × 10.2 m |

**What it does not do.** As many men die as before. Squads are under fire about 10 % longer
(why was not measured), so the time in the open falls by 9 % while its share falls by 17 %. And a third of the time
under fire is still spent in the open: 13 % of those men have no cover within 24 m, which is the map's job.

## 8. Checks and limits
- `55-cover-use-examples.py` computes the page's worked examples from the data with its own A* and dash. The prototype
  gives the same two route costs, and the same anchor and goals in 89 of 89 dashes taken from slice matches.
- **Tick time:** 1.05 ms a tick in the slice today, 1.05–1.13 ms with everything on (other jobs were running): at most a
  few percent.
- **Rank is the sim's own**, so a man a wall does not cover against a *second* shooter counts as covered.
- The threat of a man under mortar fire is the impact point. A halted squad may therefore dash to a wall that covers it
  against the last burst; the next one can land on the other side. Kept: it is the rule §13.4 already uses.
- Measured AI against AI only. The player's own *Move* orders get the same routes; how that feels needs a playtest.
- The look (running men, bunching at a wall) was not checked in the engine: nothing reads the data yet.
- Not in the prototype: hulks as cover from #1335. When they land, a wreck is a cover feature like any other and both rules
  use it with no change.
