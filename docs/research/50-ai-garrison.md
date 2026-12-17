# 50. The opponent AI in buildings: which squad, which house, when to leave (#1051)

Background for `docs/design/opponent-ai.md` §5.7. What is measured is marked with the build and seeds; what is our
judgement is marked **judgement**. The reach test's oracle: `docs/research/50-ai-garrison-oracle.py`.

## 1. What real troops do, and what the game needs
- **A building is a strongpoint for a small unit.** Urban-operations doctrine gives a fire team or squad a small
  building and a platoon a large one, fighting from inside rooms, with upper floors for observation and fire over
  obstacles (research 21 §1: FM 90-10-1, FM 3-06.11). FM 3-06.11 ch. 5 weighs defending inside a village against
  defending from outside it: buildings give cover and concealment but limit observation and fields of fire, and
  for a small village in open country the better fields of fire can lie outside it
  ([FM 3-06.11 ch. 5](https://www.theblackvault.com/documents/fm/fm30611/ch5.pdf)).
- **Fields of fire over the ground you hold.** A defender in a house is there to cover the ground in front of
  it; a house whose windows look away from the objective holds nothing. **Judgement:** the rule asks for the
  windows toward the enemy to be on the point, which in practice picks the houses on the far side of the point
  or beside it, firing across it, and refuses the house on the near edge facing the enemy alone.
- **What the game needs (fun first).** The slice soak of #1036 (PR #1048) found no AI squad in a building in
  1,800 games, so a player never met a held house and fire's drive-out (`building-fire.md` §7) never happened in
  play. The PO's direction of 12-16, relayed on #1051: a realistic firefight in which troops use the cover near
  them. One garrison per held point is enough to make houses matter and stays readable; clearing room by room,
  moving between houses and choosing floors stay out (#1051 scope).

## 2. The reach test: why the windows toward the threat must be on the point
A garrison counts on a point only through the men whose slot cells lie in its circle (`buildings.md` §6.1,
`scenarios.md` §3.1). The World seats men at the windows nearest its threat point Q (`buildings.md` §6.2) and
re-seats them toward whoever shoots every 5 s (§6.3). A house on the point's edge whose threat-facing wall is
outside the circle would hold eight men and not one of them on the point. So the commander predicts the World's
window choice for its own threat point T, counts how many of the first n slots are in the circle (design §5.7
rule 6), and then sets the World's Q to T with one `Face`.

**Map 01** (oracle; facade cells in the circle, and rule 6's count k against a threat due north for ADC's 9-man
holder and due south for EDP's 8-man holder; the need at 50 % is 5 and 4). The facade totals match `buildings.md`
§3's table, an independent check of the oracle's rasteriser.

| Point | Building | facade in circle | ADC holder k | EDP holder k |
| --- | --- | --- | --- | --- |
| farm | b0 farmhouse | 14 / 25 | 6 | 6 |
| farm | b1 farm_barn | 28 / 34 | 9 | 8 |
| farm | b2 farm_shed (capacity 4: never chosen) | 9 / 16 | 7 | 3 |
| village | b4 village_house_2 | 4 / 25 | 7 | 0 |
| village | b5 village_church | 12 / 32 | 6 | 8 |
| village | b8 village_shop | 13 / 27 | 9 | 2 |
| village | b9 village_house_5 | 15 / 24 | 9 | 2 |

The ridge has no building in reach (the nearest, field_barn_n, is 154 m away). In play T is the nearest contact,
not due north or south, so the soak's choices spread wider (§4).

## 3. Method
Prototype in a scratch copy of main `65fe546` (building fire #1036 merged): the commander patched with the rule
of design §5.7 behind environment switches, the World untouched; logging of sends, entries, exits by cause and
time with no man of the garrison in the circle. `simcli --scenario slice --ai 0,1`, seeds 1–1,800 for every
variant, on main's data. Main's binary on the same seeds: ADC 886, EDP 914, no draws, **49.2 %** of decided;
the prototype with the rule off gives main's hash (seeds 1–3 checked).

## 4. Results (slice, seeds 1–1,800, ADC share of decided games; band 44–52 %, `slice.md` §9.10)
"No man in circle" is the share of a garrison's time inside with none of its men in the point's circle (ADC /
EDP). Winners changed are against main's binary on the same seeds.

| Variant | ADC % | winners changed | garrisons (games ADC / EDP) | no man in circle | out by fire |
| --- | --- | --- | --- | --- | --- |
| main (no AI garrison) | 49.2 | — | 0 / 0 | — | — |
| any line squad, choice by k | **56.6** | 744 (438 to ADC) | 1,800 / 871 | 2.0 / 17.2 % | 16 |
| rifle only, choice by k | 49.6 | 417 | 318 / 712 | 4.1 / 24.5 % | 3 |
| rifle, choice by facade cells in circle, no threat test | 48.1 | 381 | 365 / 738 | 8.5 / 8.9 % | 111 |
| rifle, threat test, choice by facade cells in circle | 48.2 | 392 | 357 / 750 | 6.1 / 10.0 % | 111 |
| **the design: as above plus the `Face` toward T** | **48.3** | 395 (189 to ADC, 206 to EDP) | 355 / 755 | **2.1 / 5.3 %** | 100 |
| the design, in-circle 0 % (any one window) | 48.5 | 397 (28 against the design) | 357 / 752 | 3.3 / 4.9 % | 99 |
| the design, in-circle 100 % (all n windows) | 47.9 | 376 (127 against the design) | 352 / 776 | 2.8 / 8.5 % | 23 |
| the design, leave state 4 (only a ruin evicts) | 48.3 | 395 (0 against the design: identical games) | 355 / 755 | 2.1 / 5.3 % | 100 |
| choice by k, only while the standing is even | 49.1 | 67 | 161 / 42 | 2.2 / 0.0 % | 3 |
| choice by k, a spent squad stays inside | 50.2 | 396 | 347 / 749 | 10.4 / 31.5 % | 10 |

**The design's games (seeds 1–1,800):**
- **Garrisons:** ADC in 355 games (625 entries: 215 village_house_5, 206 farm barn, 113 farmhouse, 67 church, 16
  shop, 8 village_house_2), EDP in 755 (1,171 entries: 930 village_house_5, 120 shop, 78 church, 27 farmhouse, 16
  farm barn); 1,013 of the 1,800 games have one. ADC's farm is usually held by its engineers (not a holder role
  here); the ridge has no building in reach.
- **Time inside:** median 38 s for both; mean ADC 71 s, EDP 137 s (EDP's village garrisons often hold to the end:
  259 entries last until the match ends).
- **How garrisons end:** broken and run out ADC 164, EDP 357; released by the second wave (design §5.6) ADC 264,
  EDP 374; spent ADC 61, EDP 170; **driven out by fire 100** (97 ADC, all from the farm barn, which catches
  from one tank round, `building-fire.md` §4; 3 EDP); the point lost while inside: 0.
- **Wins:** ADC wins 76.6 % of the games in which it garrisons (main on the same seeds: 72.4 %), EDP 75.0 %
  (main 70.1 %): garrisons come with holding points, so these games lean to the garrisoning side anyway, and the
  house adds about 4–5 points. The 100 games with a drive-out by fire: ADC 57 wins (main 51). Overall 48.3 %, 0.9
  points from main, inside the band; median end 15.9 min (main 15.8).
- **Approaches abandoned:** 1,872, nearly all holders released by the second wave on their way in (the fresh
  contact that made the point worth holding went stale), a few refused at the door. Harmless: the squad walks on
  to its new goal.

**Worked example (seed 33, prototype on `65fe546`; illustrative, its ticks move with any later sim change).**
ADC captures the farm at 4,258; its holder, rifle squad 1 (9 men), gets `Garrison` on the farm barn at 4,280
(the barn has the most windows on the point, 28 of 34) and is in at 4,480. EDP's guns light the barn at 5,480;
stage 2 comes 10 s later (class `upper`) and on tick 5,680 the World drives the squad out by the back door. By
player 0's think on that tick the squad is out (state `None`), so R4c's bookkeeping clears the record and the
same think sends what is left of it (4 men) to the farmhouse, in at 6,040. ADC takes the village at
8,864; now ahead with no enemy seen near the farm, it releases the holder (§5.6), which leaves the farmhouse at
8,880 for the group. At 12,080 it is the village's holder with 3 men and is sent to village_house_5, but EDP
neutralises the village at 12,248 and the squad, no longer a holder, gives up the approach. EDP wins at
26,920 (on main, ADC won at 17,360).

## 5. Rejected
- **Engineers and recon as holders** (56.6 %): ADC's combat engineers are its farm holder in 30 of the 34
  (seed, squad) farm-holder pairs of seeds 1–30; with them, ADC garrisons the farm in all 1,800 games and the
  slice moves 7 points. Engineers
  keep their charges for breaching (`engineers.md` §11); recon teams are the group's eye (design §5.5).
- **Choosing by k** (the most windows toward the threat on the point): balance in band, but EDP's village
  garrison had no man on the point for a quarter of its time inside: its choice faced the threat of the moment,
  and the World re-seats the men toward whoever shoots next. The design keeps k as a filter (rule 6) and chooses
  the house most of whose facade is on the point.
- **No threat test** (rule 6 replaced by "half the facade in the circle"): measures like the design but would
  put a garrison in the near-edge house facing the enemy alone; the issue asks for a building that faces the
  threat, and the test costs nothing in balance.
- **No `Face`:** the World's own guess (`formations.md` §11.3 rules 3–4: the enemy start zone, else the approach
  heading) seats the men elsewhere until the first shot; the `Face` halves the time off the point.
- **Garrison only at an even standing:** removes most garrisons (EDP's village holders appear when the standing
  is already behind or ahead), so the feature would vanish from the slice.
- **A spent squad stays inside:** two men in a house rarely stand in the circle (31.5 % of EDP's time inside) and
  six points were lost with the garrison inside; the remnant walks to its point as before.
- **Leave at fire stage 1** (not measured): the commander's exit would use the door nearest its goal, which is
  toward the point and the enemy; the World's stage-2 drive-out uses the back door, 10–30 s later, while the
  smoke already hides the garrison (`building-fire.md` §7). **Judgement.**

## Sources
- FM 3-06.11, *Combined Arms Operations in Urban Terrain*, ch. 5 (defence):
  <https://www.theblackvault.com/documents/fm/fm30611/ch5.pdf>
- Research 21 (garrisoning) §1 and its sources (FM 90-10-1, FM 3-06.11, ATTP 3-06.11).
