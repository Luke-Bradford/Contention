# 45. Soldier drills: react to contact, bounding, smoke on the move, casualties (#820)

Research and prototype behind `docs/design/drills.md`. The PO's feel reference (2026-12-13) is the RTS Defilade:
soldiers who dive under fire, call out contacts, smoke their own advance, give covering fire and drag the wounded
to safety, with more realism than Defilade and clearer squads. Confidence: **high** = our own measurement or
arithmetic, **medium** = doctrine read from a secondary copy, **low** = judgement.

## 1. Question
Which automatic squad drills make the battle look like soldiers fighting, in sim terms (deterministic, data-driven),
without taking the player's orders away and without moving the slice's balance out of the lead's band
(`slice.md` §9.10: ADC 44–52 % of decided games)?

## 2. Doctrine (what real infantry do)
- **React to contact** (US Army battle drill; FM 3-21.8 *The Infantry Rifle Platoon and Squad*, 2007, now ATP
  3-21.8): the men under fire return fire, take the nearest covered position, locate the enemy and tell the rest
  where he is; then the leader decides to assault, bound past, or break contact. **Medium** (read from training
  copies of the manual, e.g. the Marine Corps-hosted FM 3-21.8 parts and ROTC handouts).
- **Movement techniques**: traveling, traveling overwatch and **bounding overwatch**, the last when contact is
  expected: one element covers from a firing position while the other moves; successive bounds (the rear element
  comes up level) are slower and safer than alternate (leapfrog) bounds. **Medium** (FM 3-21.8 ch. 3).
- **Individual movement under fire**: high crawl, low crawl and the **3–5 second rush**, the fastest and least
  protected way to cross ground; a man rushes, drops, and fires while the next man rushes. **Medium** (TC 3-21.75;
  Army ROTC MS1 handout "rush offers the fastest movement with the least protection").
- **Smoke**: hand smoke thrown between the crossing and the enemy to screen movement across open ground; the
  grenade's cloud lasts about a minute (`docs/research/19-smoke.md`). **Medium.**
- **Casualties** (Tactical Combat Casualty Care, "care under fire"): return fire and take cover first; direct the
  casualty to move to cover and give self-aid if he can; move or drag him to cover **only when tactically
  feasible**; never put two men at risk if it can be avoided, never move into a zeroed-in position. **Medium**
  (TCCC guidelines, Marine Corps student materials, 2012 instructor guide).
- **Wounded to killed**: about three wounded for every man killed in modern war; the campaign already uses 1:3
  (`docs/research/25-campaign-battles.md` §3). **Medium.**

What each doctrine item became: §3 (react), §4 (successive bounds of 15 m, a 4.5 s rush at 3.3 m/s), §5 (smoke at
the start of a crossing or under fire), §6 (crawl first, drag only after 5 s without fire, never the last two
fighters). Where the game departs from doctrine (the 3 s pause, the short bounds) the design page says why.

## 3. Method (prototype)
- **Scratch prototype**, not committed: main `f3c40c2` (no sim change since, up to `8ae0a50`) with **#810's
  designed rules switched on** (`formations.md` §13: shape and jitter, 2.2 m/s walk, the under-fire re-cover over
  3 cells with the scramble; the #810 scratch switches `WCAP=2 JIT=0.75 WALK=2.2 UF_R=3 UF_MODE=2 UF_FREE=1` and
  `formations.csv` with 3 / 2.5 / 3 m spacing), because #821–#823 are not built yet and the drills build on
  them. Seeds 1–600 of the base reproduce §13.6's #810 figure exactly (ADC 306–292, 2 draws, 51.2 %).
- **Drill switches** (environment, read once): `REACT_T` (pause in ticks), `FRESH` (200), `BOUND_M`, `BOUND_T`
  (threat window, ticks), `BOUND_MAXT` (160), `BOUND_MIN` (4), `RUSH` (1.5), `RUSH_FREE` (rushers ignore their
  suppression `speed_mult`), `MOVE_ACC` (a hit multiplier for a shooter that moved last tick). The prototype
  implements §3 and §4 as written except: "shot at" was marked from suppression gains on **surviving** men (the
  design also counts a shot that killed its target, §1 of the design); the contact mark was not stored (it
  changes nothing in the sim). §5 and §6 were not prototyped as behaviour (reasons in §6 below).
- **Metrics** (simcli, read-only): §13's footprint, cover and pace metrics (research 43 §2) plus: **moving under
  fire** (every 20th tick, men of a moving squad suppressed in the last 100 ticks, their rank against their own
  `lastThreat`); drill counters per match (reactions, bounds started, phase switches, squad-ticks bounding);
  **casualty sites** (every infantry `Kill`: was his squad halted; his cell's rank against his `lastThreat`; is a
  rank-2 cell within 3 and within 8 cells, by the §11.4 candidate rules; and did his squad stand halted with no
  member suppressed for 100 ticks within 600 ticks after: a drag chance).
- **Slice** AI vs AI (`--scenario slice --ai 0,1`, 36,000 ticks). 100 seeds for metric comparisons and to screen
  variants; 600 seeds for the win split (one standard deviation about 12 wins).

## 4. Results
### 4.1 Screening, seeds 1–100 (all on the #810 base; ADC % of decided games; one sd ≈ 5 points)
| Run | Switches | ADC % | Dead / match | Moving under fire: rank 0 / rank 2 | Reacts, bounds, switches / match |
| --- | --- | --- | --- | --- | --- |
| base | none | 50.5 | 109.0 | 52.5 / 35.6 % | 0, 0, 0 |
| react | `REACT_T=60` | 48.0 | 108.3 | 49.7 / 38.0 % | 44.6, 0, 0 |
| bound | `BOUND_M=15` (threat 120) | 46.0 | 108.0 | 50.8 / 35.9 % | 0, 29.4, 20.5 |
| react + bound | 60, 15, threat 120 | 49.0 | 107.0 | 50.9 / 36.9 % | 43.0, 26.5, 11.1 |
| react + bound | threat 200 | 40.0 | 109.0 | 50.7 / 36.6 % | 44.7, 25.6, 23.1 |
| react + bound, rushers ignore suppression | threat 200, `RUSH_FREE=1` | 53.0 | 108.4 | 49.8 / 37.3 % | 44.2, 25.8, 24.4 |
| react + bound, 10 m bounds | threat 200 | 45.0 | 108.8 | 50.4 / 37.2 % | 45.1, 26.8, 41.4 |
| react + bound, 20 m bounds | threat 200 | 49.0 | 108.8 | 51.1 / 36.2 % | 45.7, 26.5, 17.8 |
| shooters on the move × 0.5 | `MOVE_ACC=0.5` | 60.0 | 107.7 | 52.7 / 34.8 % | 0, 0, 0 |
| react + bound + `MOVE_ACC=0.5` | threat 120 | 41.0 | 108.6 | 50.3 / 37.1 % | 45.2, 29.7, 13.7 |

Read: every drill variant sits inside 100-seed noise for the split (40–53 %); the drills are visible (about 45
reactions and 26 bounds a match), cut the share of moving men under fire who stand in the open by 1–3 points, and do not change the deaths a match. A hit penalty for firing on the move swings
the split by 10 points in one 100-seed set (60 against 50.5): a faction lever, not a drill, so it is **not** in
this design (§5).

### 4.2 The split, seeds 1–600 and 601–1200
Slice AI vs AI, 36,000-tick cap, `--data` with the #810 formation numbers, #810 switches on (walk 2.2, jitter 0.75,
under-fire radius 3 with scramble). ADC % is of decided games. Base commit f3c40c2 (no `simcore/` change to
8ae0a50, the branch base).

| Seeds 1–600 | ADC–EDP (draws) | ADC % | Mean dead | Moving under fire, rank 0 | Reacts, bounds / match |
| --- | --- | --- | --- | --- | --- |
| base | 306–292 (2) | 51.2 | 107.9 | 51.9 % | 0, 0 |
| react only | 314–285 (1) | 52.4 | 108.4 | 49.9 % | 43.6, 0 |
| bound only | 294–306 (0) | 49.0 | 108.2 | 53.0 % | 0, 29.0 |
| react + bound, pinned rushers crawl | 268–332 (0) | 44.7 | 109.1 | 50.4 % | 44.5, 26.8 |
| react + bound, rushers ignore suppression (designed) | 299–300 (1) | 49.9 | 108.4 | 49.8 % | 44.1, 26.7 |

| Seeds 601–1200 | ADC–EDP (draws) | ADC % | Mean dead | Moving under fire, rank 0 | Reacts, bounds / match |
| --- | --- | --- | --- | --- | --- |
| base | 313–287 (0) | 52.2 | 108.4 | 52.1 % | 0, 0 |
| designed | 282–318 (0) | 47.0 | 108.5 | 49.1 % | 43.5, 27.1 |

"Moving under fire, rank 0": of sampled soldier-ticks of men in a moving squad who gained suppression within the
last 5 s (100 ticks) and have a `lastThreat`, the share on a cell of rank 0 against that shooter.

Read: the designed drills move the split by −1.3 points on the first set and −5.2 on the second, −3.2 over all
1,200 seeds (51.7 → 48.5 %); one 600-seed set's standard error is about 2 points, so the lean toward EDP is real
but small, and every designed run is inside the lead's 44–52 % band. The pinned-crawl variant is the only one at
the edge (44.7 %), which is why rushers ignore suppression's speed (§5). Deaths a match do not move (107.9–109.1). Bounding alone leaves more moving men in the open (53.0 %: team B
stands while A rushes); with the react dive it falls below base on both sets.

### 4.3 Casualty sites (seeds 1–600, base)
| Of infantry casualties (103.4 a match) | Share |
| --- | --- |
| his squad was halted when he fell | 18.0 % |
| his cell at rank 0 against his own shooter (of those with a known shooter) | 49.5 % |
| a rank-2 cell (his own included) within 3 cells (6 m): a crawl ends in cover | 66.8 % |
| … within 8 cells (16 m): a drag has somewhere to go | 75.9 % |
| his squad stood halted and unsuppressed for 5 s within 30 s after: a drag chance | 34.9 % |

So with `wounded_share` 0.75 a match shows about 78 wounded, most of whom reach cover by crawling, and about a
third of all casualties fall in a squad that gets a quiet moment for a drag soon after: the drill is common enough
to be seen every few minutes and rare enough to stay special.

## 5. Decisions
- **React: 3 s pause, fresh after 10 s.** The visible part (men drop, the icon flashes, a contact mark) needs
  about 2–3 s on screen; longer pauses strand assaults the player ordered (**low**: judgement). 10 s of quiet
  separates one fight from the next (**low**: judgement, not swept).
- **Bounds: 15 m, threat window 10 s, team B capped at 8 s, at least 4 men.** 10 m bounds switch phase almost
  twice as often (41 switches a match against 23), which we judge reads as jitter (**low**); 20 m bounds finish
  fewer phases before the fire stops (18 switches). The 10 s window (200 ticks) keeps a squad bounding through a firefight instead of dropping in and out
  (switches per match 11 → 23 at the same number of bounds).
- **Rushers ignore their suppression speed** (`RUSH_FREE`), as men scrambling to cover already do (`formations.md`
  §13.4). Kept, the pinned crawl turns a suppressed squad's bounds into a slow crawl forward with half its rifles
  silent, and the split fell to 44.7 % on seeds 1–600, at the band's edge; with the rush it is 49.9 % (§4.2). The
  drill counts barely change (bounds 26.8 → 26.7, switches 24.2 → 25.6 a match). Realism: a 3–5 s rush is exactly
  getting up under fire; the man is still pinned for spotting and accuracy when he is down again.
- **No hit penalty for firing on the move.** Realistic, but it is a faction lever (10 points in 100 seeds) that
  belongs to a combat-balance issue with its own soak, not to the drills.
- **Smoke on the move is the player's option.** The slice AI keeps its own smoke rules (`opponent-ai.md` §6.2, §7),
  so AI-vs-AI balance does not depend on it; the condition "leaving cover or under fire" stops a squad from spending
  both grenades in the first 20 m of a field nobody is shooting at.
- **Wounded change no rule but the drill.** A casualty is out of the fight either way (research 25), so 3 in 4
  casualties lying wounded instead of dead moves nothing in the fight; the drag costs a fighter's fire only after
  5 s of quiet. The one RNG draw per casualty moves every combat hash once.

## 6. Not prototyped, and why
- **§5 smoke on the move**: off by default and unused by the AI, so the AI soak cannot see it. Its fixture
  (`drills.md` §9) and T-DRL-8/9 are the checks.
- **§6 crawl and drag**: the crawl moves men who no rule reads; the drag's only cost is one man's fire in a quiet
  moment, measured above as a chance in about a third of casualties. The sim PR's 600-seed soak (T-SLICE) is the
  balance check.

## 7. Sources
- FM 3-21.8, *The Infantry Rifle Platoon and Squad* (2007), parts hosted by the US Marine Corps:
  https://www.marines.mil/Portals/1/Publications/FM%203-21.8%20%20The%20Infantry%20Rifle%20Platoon%20and%20Squad_3.pdf
- ATP 3-21.8 (2016, revised 2024), training copy: https://tamucc.edu/education/departments/rotc/files/atp_3-21.8.pdf
- TC 3-21.75, *The Warrior Ethos and Soldier Combat Skills*: https://irp.fas.org/doddir/army/tc3-21-75.pdf
- Army ROTC MS1 handout, individual movement techniques: https://www.uakron.edu/armyrotc/MS1/9.pdf
- Bounding overwatch (overview): https://citizendium.org/wiki/Bounding_overwatch
- Tactical Combat Casualty Care guidelines: https://health.mil/Reference-Center/Publications/2015/04/29/Tactical-Combat-Casualty-Care-Guidelines
- TCCC care-under-fire instructor guide (2012):
  https://webarchive.library.unt.edu/web/20130216060615/http://mhs.osd.mil/Libraries/120917_TCCC_Course_Materials/020402-Care-Under-Fire-IG-120917.pdf
- Marine Corps TCCC student guidelines: https://www.tecom.marines.mil/Portals/120/Docs/Student%20Materials/TCCC%20Guidelines.pdf
