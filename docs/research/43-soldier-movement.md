# 43. Moving like soldiers: spacing, cover under fire, pace (#810)

Research and prototype behind `docs/design/formations.md` §13. Question from the PO's playtest of
2026-12-13: "soldiers formations look silly, large v's, no using cover, slow to move". Each complaint was
turned into a number with an instrumented simcli, then each candidate rule was prototyped and soaked on the
slice. Confidence: **high** = our own measurement or arithmetic, **medium** = doctrine read from a secondary
copy, **low** = judgement.

## 1. Method
- **Scratch prototype.** Main `c122cc9` (after #809) copied to a scratch folder outside the repo
  (not committed). `setup.py` copies `simcore/` and patches simcli with the metrics of §2 (read-only: seed 1
  of the slice gives the stock hash `020edf5ce0ed6806`); `patch_proto.py` adds environment switches for each
  rule (`WALK` speed, `WCAP` = `wide_ranks`, `JIT` = `jitter_m`, `UF_R` / `UF_GAP` / `UF_MODE` / `UF_FREE` for
  the under-fire rule); `patch_meas2.py` adds two scratch reads (a cell's rank against any point, and the best
  rank within r cells by the §11.4 candidate rules); `mkdata.py` writes `formations.csv` variants; `soak.py`
  runs the slice AI vs AI (36,000 ticks, 22 at a time) and pools the metrics. With every switch off the
  prototype gives the stock hash.
- **Slice**, `--scenario slice --ai 0,1`, map 01. Seeds 1–100 for metric comparisons (the metrics are pooled
  over about 40,000 halted-under-fire samples and 900,000 moving soldier-ticks a run, so they are stable at
  100 seeds); seeds 1–600 for the win split (one standard deviation 12 wins, `slice.md` §9.10).

## 2. The metrics (definitions for simcli `--move-stats`, S-SHAPE)
Sampled after each step; "seeker" = a living soldier whose class has `uses_cover` (§11.1), in a squad whose
garrison and mount states are `None`.
- **Footprint** (every 20th tick): each squad that is `moving`, not waiting for a path, not broken, with ≥ 4
  seekers. In the squad's heading frame (x = right of `heading`, y = along it), width = max x − min x and depth
  = max y − min y over its seekers; nearest-neighbour = the mean over its seekers of the distance to the
  nearest other seeker of the squad. Reported: means over samples (and the 90th percentile of width and depth).
- **Halt spread** (every 20th tick): halted squads (not `moving`): mean distance of each seeker to the
  squad's seeker centroid.
- **Cover at a halt** (every 20th tick, halted squads): share of seekers with `soldierCoverRank` ≥ 1 and = 2
  (against the squad's `coverThreat`).
- **Under fire** (same samples): the seekers whose `lastSuppressedTick` is within the last 100 ticks and who
  have a `lastThreat`. Their rank is taken against **their own `lastThreat`** (the shooter), not the squad's
  Q: Q is often the halt's guess, and ranking against it hides men who are being shot from the side (first
  attempt: 47.9 % in the open against Q, 62.0 % against the shooter, same runs). Reported: share at rank 0 and
  at rank 2; and, of those at rank 0, the share with a cell of rank ≥ 1 within 3 and within 8 cells that §11.4
  step 3 would accept (passable on foot, no feature, a clear straight walk visiting no feature cell; reservations
  ignored).
- **Pace** (every tick): seekers of a `moving` squad not waiting for a path: mean of distance moved this tick
  × 20; share of those soldier-ticks in the suppressed and pinned states; share of moving squad-ticks spent
  waiting for a path.

## 3. Spacing (formations.md §13.2)
**Real (medium).** US fire-team doctrine gives about 10 m between men in a wedge in open country, closing up
in close terrain and poor visibility (FM 3-21.8; see `11-formations.md` for the copies read). A squad moves as
two fire-team wedges, one behind the other or side by side, not as one 9-man V (FM 3-21.8, squad formations).
British infantry use the same idea (a section "arrowhead" or "file").

**On screen (high, own arithmetic).** 5 m per rank makes a 9-man wedge 40 m wide and 20 m deep: at the 40–150 m
camera it reads as four ranks of a parade V, wider than any house. The candidates, slice seeds 1–100:

| Variant (line / wedge side × back / column) | Width × depth (m) | Nearest mate (m) | ADC share (100 seeds) |
| --- | --- | --- | --- |
| today 5 / 5 × 5 / 4 | 29.6 × 20.7 | 7.26 | 54 % |
| 4 / 4 × 3 / 3 | 24.1 × 13.3 | 5.16 | 48 % |
| 3 / 3 × 3 / 3 | 18.1 × 11.9 | 4.30 | 45 % |
| 2.5 / 2.5 × 2.5 / 2.5 | 15.2 × 9.8 | 3.55 | 42 % |
| 3 / 3 × 3 / 3, `wide_ranks` 2 | 11.5 × 11.3 | 3.67 | 63 % |
| same, plus jitter 0.75 m | 11.7 × 11.2 | 3.50 | 45 % |
| **chosen: 3 / 3 × 2.5 / 3, `wide_ranks` 2, jitter 0.75, with §13.3–13.4** (seeds 1–600) | **11.7 × 9.5** | **3.07** | **51.2 %** |

The win column at 100 seeds swings by ±10 points between variants that differ only in where each man
stands (63 % and 45 % for the same shape with and without jitter): it is noise at that sample size, which is
why the chosen set was soaked on 600 seeds. Halted cover shares did not move with spacing (rank ≥ 1 between
62.9 % and 66.9 % in every row): cover at a halt is a property of where the squad stops, not of its shape.
The shape alone (`wide_ranks` 2) removes the V; the spacing alone only shrinks it. The prototype's jitter
hashed the soldier index more simply (`(i + 1) × 0x9E3779B1`, then bits 4–13 and 16–25), and its x jitter
turned out to rise steadily with the index; §13.2 adds a mixing step so neighbouring men differ. The sim PR
measures the specified one.

## 4. Pace (formations.md §13.3)
- **Real (medium).** US Army drill: quick time is 120 steps a minute of 30 in (76 cm), 1.52 m/s; double time
  180 steps of 36 in (91 cm), 2.74 m/s (FM 3-21.5, *Drill and Ceremonies*). A soldier's chosen walking speed
  under a fighting load is about 1.3–1.5 m/s (load-carriage studies, e.g. Knapik, Harman and Reynolds, *Load
  carriage using packs*, Applied Ergonomics 1996). An individual rush under fire is 3–5 s at a sprint, a few
  metres a second, then down.
- **Today (high).** Infantry walk at `WorldConfig::soldierSpeed` 1.6 m/s, a hard-coded value (golden rule 4
  says stats live in data). Measured moving speed 1.56 m/s; men in a moving squad are suppressed 0.7 % and
  pinned 0.3 % of the time, and squads wait for a path 0.0 % of the time: the walk itself is the slowness.
  The unit rows' `speed_offroad_kmh` (5 km/h for a rifle squad) is read only for vehicles.
- **Choice (low, fun first).** 2.2 m/s: 300 m of open field in 2 min 16 s instead of 3 min 8 s, the speed of
  a squad hurrying across ground, between quick and double time. Slice seeds 1–100 with only the walk changed:
  52 % ADC (54 % today), median match 15.7 min (17.1), moving speed 2.13 m/s. `fast` keeps its 1.5× (3.3 m/s).
- **Presentation (high, code read).** `ContentionUnitArt.h` plays the run above `RunMps` = 1.9 m/s and plays
  the walk clip (native 2.98 m/s) at its 0.6× floor below 1.79 m/s; at 1.6 m/s men walk in slow motion
  (1.6 / 2.98 = 0.54 would be the true rate), which can only have added to "slow to move". 2.2 m/s gives a
  0.74× walk; `RunMps` must move above 2.75 m/s (a follower catching up) or every normal move would run.

## 5. Cover under fire (formations.md §13.4)
**Where the men in the open are (high).** Slice seeds 1–100, stock rules: of halted men under fire, 62.0 % are
at rank 0 against their shooter and 17.3 % at rank 2. Of the rank-0 men, 21.4 % have a cover cell within 3
cells (6 m) and 46.4 % within 8 cells (16 m). So a rule can fix at most about a fifth of the problem within a
few metres and half within 16 m; the other half needs cover on the map (#811).

**The rule's variants** (today's formations and walk, seeds 1–100; trigger: a member of a halted, unbroken,
ungarrisoned, unmounted squad gains suppression this step; at most once per 100 ticks per squad; Q by §11.3):

| Variant | In the open | Rank 2 | Dead a match | ADC (100 seeds) |
| --- | --- | --- | --- | --- |
| off (today) | 62.0 % | 17.3 % | 107.1 | 54 % |
| 3 cells, rank-0 men only, walk at the suppressed speed | 54.2 % | 20.8 % | 107.2 | 50 % |
| 3 cells, rank-0 men only, scramble (suppression `speed_mult` ignored) | 53.2 % | 21.5 % | 107.7 | 52 % |
| 4 cells, rank-0 men only, scramble | 51.8 % | 22.0 % | 107.5 | 49 % |
| **3 cells, any man below rank 2, scramble (chosen)** | **52.3 %** | **24.9 %** | **106.9** | 51 % |

Every variant moves men out of the open and none costs lives on the slice (deaths within ±0.6 of 107.1),
unlike the #159 prototype (`17-taking-cover.md` §3), which searched 16 m: a long walk under fire. The chosen
one adds the most men at rank 2 for the same exposure. 4 cells moves a few more men but each over a longer
run; 6 m keeps the issue's "a few metres".

**Together** (§13.6): with the tight shape and the faster walk as well, 47.5 % of the halted men under fire
are in the open and 34.3 % at rank 2 (seeds 1–600). Tighter squads stop closer together, so more of the
squad shares the wall the first man found.

**Realism (medium).** Doctrine's reaction to contact is to return fire and get into the nearest cover at
once, individually, then report (FM 3-21.8, battle drill "react to contact"). That is §13.4 for a halted
squad and #820's drill for a moving one.

## 6. The whole change, 600 seeds
Slice seeds 1–600, the chosen shape (§3), walk (§4) and under-fire rule (§5) together, against the same
prototype with every switch off (stock hash):

| | main `c122cc9` | #810 prototype |
| --- | --- | --- |
| ADC – EDP – draw | 309 – 291 – 0 (**51.5 %**) | 306 – 292 – 2 (**51.2 %**) |
| Median match | 17.8 min | 16.6 min |
| Dead a match | 107.5 | 107.9 |
| Width × depth, nearest mate | 29.5 × 20.6 m, 7.25 m | 11.7 × 9.5 m, 3.07 m |
| Halt spread (mean distance to centroid) | 6.5 m | 3.7 m |
| Under fire: in the open / rank 2 | 59.3 % / 18.5 % | 47.5 % / 34.3 % |
| … of those in the open, cover within 6 m / 16 m | 23.6 % / 49.9 % | 18.8 % / 47.2 % |
| Moving speed; suppressed / pinned while moving | 1.57 m/s; 0.7 % / 0.3 % | 2.14 m/s; 1.2 % / 0.8 % |

The split is unchanged (3 wins in 600; one standard deviation is 12). Ablation on seeds 1–100 (in the open /
rank 2): stock 62.0 % / 17.3 %; shape and walk without the under-fire rule 56.5 % / 24.7 % (ADC 55 – 44 – 1);
all three 48.5 % / 35.1 % (50 – 49 – 1).

## 7. Not done here
- **Cover on the map** (#811): half the men under fire have none within 16 m.
- **Stance in the sim** (prone, kneeling as a sim posture): today posture is moving / still / firing / pinned
  (`combat.md` §2.1) and Unreal draws kneeling and prone from those. #820 may add a dive.
- **Per-unit foot speed** (mortar teams slower, `units.csv` `speed_offroad_kmh`): one number for all infantry
  until a playtest asks.
- **Shape by terrain** (column on roads, `formations.md` §7): unchanged.

## Sources
- FM 3-21.8, *The Infantry Rifle Platoon and Squad* (2007): fire-team and squad formations, react to
  contact. Marines.mil copy, linked in `11-formations.md`.
- FM 3-21.5, *Drill and Ceremonies* (2003): quick time and double time cadence and step length.
- J. J. Knapik, E. Harman, K. Reynolds, "Load carriage using packs: a review of physiological, biomechanical
  and medical aspects", *Applied Ergonomics* 27(3), 1996.
- Our measurements: scratch prototype on main `c122cc9`, method in §1.
