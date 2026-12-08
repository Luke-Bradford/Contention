# 34. Recon optics: how far recon sees, how hard it is to see (#325)

Feeds `docs/design/combat.md` §2.6–§2.8. Question: the slice's recon teams spot like riflemen (per-class
spot range, 400 m), so they have no job of their own. What should a recon team's eye and hiding be, and
what does that do to the slice?

## 1. What recon does
A recon (pathfinder, scout) team's task in a battle like the slice is to see the enemy before it is seen:
it moves first, takes up an observation post with a view of the objective, stays still and hidden, and
reports. It calls and adjusts indirect fire as a forward observer. It fights only to break contact. The
slice design says the same: "see first: sit in a hedge, spot for the mortar" (`slice.md` §2.1).

So the two levers are **range** (it sees further) and **hiding** (it is hard to see while still). Firing gives
it away like anyone else.

## 2. Range: optics against the naked eye
- How far a target can be made out is set by how many resolvable cycles the eye or the sensor puts across
  it: Johnson's criteria (1958, US Army night vision lab) give about 1 cycle across the target's smallest
  dimension to **detect**, 4 to **recognise**, 6.4 to **identify**, and are still the standard way range
  performance is predicted ([Johnson's criteria](https://en.wikipedia.org/wiki/Johnson%27s_criteria);
  [Sandia, OSTI 1222446](https://www.osti.gov/biblio/1222446), which also notes their limits).
- Magnification raises the angle the target subtends at the eye, so the same number of cycles lands on the
  target at a longer range (same sources). For a resolution-limited case the range grows about in
  proportion to the magnification; in the field contrast, haze, clutter and the observer's search pattern
  cap it well below that. **Our estimate, not a sourced figure:** 7–10× binoculars and spotting scopes put
  a man's detection range at 2–3 times the naked eye's in good light; a hand-held thermal finds a warm man
  against a cool background at a kilometre or more, through concealment that defeats the eye.
- The game's eye is already compressed: 400 m for infantry (`combat.md` §2.1) where a real soldier in the
  open can be seen much further. Map 01 is about 1 km across, and most lines of sight across its middle are
  cut by hedges, woods and buildings well inside 600 m.

**Read:** realism alone says 2–3× (800–1,200 m). On a 1 km map that is the whole map, and §4 shows it
tilts the slice. The design takes **1.5× (600 m)**, the same as an MBT's or IFV's sights: fun first,
said so.

## 3. Hiding: a still, camouflaged team
- Camouflage doctrine (US FM 5-20, 1968; FM 20-3, 1990/1999) puts movement first among the things that
  reveal a position, then shape, shine, shadow and colour; a soldier who is still and uses the ground
  breaks most of them ([FM 20-3 (archive)](https://archive.org/download/MManuals/Fm20-3CamouflageConcealmentAndDecoys.pdf);
  [FM 5-20 (archive)](https://archive.org/download/MManuals/Fm5-20Camouflage_text.pdf)).
- TNO measured how conspicuous people in army camouflage are to the naked eye standing still, walking and
  running against a forest background; motion raises conspicuity sharply
  ([Beintema 2011, TNO](https://publications.tno.nl/publication/104023/GnDGNR/beintema-2011-conspicuity.pdf)).
  We found no sourced table of distances for a still, camouflaged man; the numbers below are game numbers.
- The sim already models posture (`combat.md` §2.1: firing 2.0, moving 1.0, stationary 0.6, pinned 0.4).
  Recon's trained fieldcraft (camouflage, ghillie suits for snipers, choice of position) is a lower
  **stationary** posture: 0.35 for teams, 0.30 for a sniper pair. Firing and moving stay as for anyone.

## 4. Measured: the slice, AI vs AI
Scratch prototype of §2.6 (an environment switch that gives recon-role units another spot range in
spotting and in the mortar's observed check, and another stationary posture), `simcli --ai 0,1`, slice,
36,000 ticks, seeds 1–100. Results are ADC / EDP wins (no draws unless shown); "quiet" = matches with a
quiet tail of 5 minutes or more (`opponent-ai.md` §14.6).

**Main `e7922b7` (after #407, spawn facing):**

| Recon eye | Stationary posture | ADC / EDP | quiet | changed hashes vs today | winners flipped |
| --- | --- | --- | --- | --- | --- |
| 400 (today) | 0.6 (today) | 37 / 63 | 28 | – | – |
| 400 | 0.35 | 38 / 62 | 28 | 5 | – |
| 500 | 0.35 | 33 / 67 | 25 | – | – |
| **600** | **0.35** | **41 / 59** | **24** | **85** | **26** |
| 700 | 0.35 | 39 / 61 | 25 | – | – |
| 800 | 0.35 | 31 / 69 | 30 | – | – |

**Main `543987d` (before #407):**

| Variant | ADC / EDP (draw) | quiet |
| --- | --- | --- |
| today | 46 / 54 | 36 |
| stationary 0.35 only | 46 / 54 (every result equal) | 36 |
| eye 500 | 43 / 57 | 31 |
| eye 550 | 46 / 54 | 27 |
| **eye 600 (and 600 + 0.35)** | **46 / 53 / 1** | **23** |
| eye 650 | 46 / 53 / 1 | 26 |
| eye 700 | 32 / 68 | 25 |
| eye 750 | 40 / 60 | 25 |
| eye 800 (with 0.35) | 39 / 61 (39 / 61) | 27 (26) |
| eye 800, ADC's recon only | 47 / 53 | 30 |
| eye 800, EDP's recon only | 38 / 61 / 1 | 27 |
| eye 800, EDP's recon only, mortar observed check kept at 400 | 45 / 54 / 1 | 29 |
| eye 600 and 700, mortar observed check kept at 400 | 44 / 55 / 1; 36 / 64 | 25; 28 |
| recon taken out of the group (a `Support` team at the stage line), eye 400 | 31 / 69 | 32 |
| the same, eye 800 (+ 0.35) | 28 / 72 (27 / 73) | 29 (28) |
| the same, eye 600 + 0.35 | 35 / 65 | 30 |

**Reading.**
- **600 is the value.** On both builds it is the only eye that does not move the split toward EDP; it is
  not inert (85 hashes and 26 winners change on `e7922b7`), and quiet tails fall (28 → 24; 36 → 23):
  matches with sharper eyes have fewer lulls.
- **Above 600 EDP gains**, mostly through its adjusting heavy mortar: EDP's recon alone at 800 m is worth
  7 wins (54 → 61), and none of them is left (54) when the mortar's observed check keeps 400 m. ADC's
  recon alone at 800 m gains ADC 1 (46 → 47): its guided mortar's rounds are final only if the point is
  observed at launch, and its Pathfinders often die early (seed 1: all four dead by tick 2,400). The curve is not smooth (700 is worse than 800 on `543987d`): the slice turns on a few
  long sight lines, so values are compared on 100 seeds only (`opponent-ai.md` §14.5).
- **The stationary posture is a player tool.** The AI's recon team moves with the group, so 0.35 changes
  almost nothing AI vs AI. It matters when a player parks the team in a hedge.
- **Recon stays a line squad.** Taking it out of the attack group costs ADC 15 wins on `543987d` (46 →
  31): the line-squad count is the slice's lever (`slice.md` §9.1, #327), and a 4-man ADC team in the group
  matters more than EDP's. An observation-post job for the AI is a later design (it needs a rule for
  picking a hidden spot with a view, which M1's commander does not have: no terrain analysis,
  `opponent-ai.md` §3.3) and a rebalance (#412).
- The slice split itself moved with #407 (46 / 54 → 37 / 63); that is #412's job, not this one's.

## 5. Rejected
- **A `units.csv` column** (`spot_range_m`, blank = class): the cleanest home for a unit stat, but the CSV
  loader rejects unknown columns, so the sim and the data would have to land in one PR across two lanes.
  A `combat_rules.json` block lands data first (validator #421, then data, then sim), as `missiles` did
  (#382, #383).
- **A per-unit signature** (all postures): makes a moving or firing recon team harder to see too; a team
  that has given itself away should be as visible as anyone.
- **800 m or more** (realism): tilts the slice toward EDP (§4) and covers the whole map.
- **Better vehicle sights** (thermal MBT/IFV at 1 km+): the lone-tank overwatch already dominated kills
  (`opponent-ai.md` §14.4); not now.
