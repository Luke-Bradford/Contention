# The M5 vertical-slice battle (v1: #322 designed; v2: #327 balance pass; re-measured #336, §9.6; vehicle start boxes off the road #492, §9.7; EDP's fourth rifle squad becomes a third MG team #506, §9.8; mortars against tanks #530, §9.9; the +flank farm plan and the Bulwark at the road gap #539, §9.10; 50.5 % after #560 and the flank-draw rule measured, §9.10; re-tuned after the M5 combat batch, `stage_m` 150, #873, §9.11; after crew-weapon arcs EDP's east MG team becomes a rifle squad, #1010, §9.12; the AI's support teams move careful and the MG team is back, #1015, §9.13; the battle opens in lifting weather fog, #1066, §9.14)

*The one battle every lane builds toward for the M5 go/no-go playtest (`docs/00-master-plan.md` §8: "2
factions × ~10 units, played on one map against the AI"). Data: `data/maps/greybox_01/scenario_slice.json`.
Background and numbers: `docs/research/29-slice-battle.md`. Rules it uses are designed elsewhere and linked;
this file adds no new sim rule.*

**In one line:** ADC (player 0, south) and EDP (player 1, north) each bring the same ten unit types (ADC
six line squads and 2,610 cost points, EDP five and 2,425; six and 2,435 between #1010 and #1015) onto map 01
(Brodek crossroads), and fight for three neutral
points (farm, village, ridge) under the control rules of `scenarios.md`. A match lasts 15–25 minutes, never more than 30.

**Fun first, then realism.** The forces are a reinforced platoon and a half a side, not the company team
1 km of ground really holds (research §1): one player must be able to command every squad. Realism lives in
what each unit is for (the MG pins, the AT team kills armour, the mortar shells what the recon team sees,
the tank stays out of rocket range) and in the ground (`maps.md`: hedges, walls, the village street).

## 1. Terms
| Term | Meaning |
| --- | --- |
| slice | this battle: `scenario_slice.json` on `greybox_01` |
| type | one row of `data/units.csv` |
| cost | `units.csv` → `cost`, points; a balance yardstick, not an economy (there is no buying in the slice) |
| soldier | a sim soldier: a man, or a vehicle (size 1) |
| line squad, team, mortar, fighting vehicle | as `opponent-ai.md` §1 |
| gap | something a slice unit needs that the sim, AI or Unreal does not do yet; each has an issue (§3) |

## 2. The roster: ten types a side
Both factions field the same ten roles, so a player who learns one side can read the other; the factions
differ in numbers (doctrine, `factions.md`). The ten are `factions.md`'s 14 core roles minus the four that need
a system the slice does not have (§2.2).

### 2.1 In the slice
| Role | ADC type (cost) | EDP type (cost) | Its job in the slice | Sim today |
| --- | --- | --- | --- | --- |
| rifle | `adc_rifle_squad` Rifle Squad, 9 men (105) | `edp_rifle_squad` Motor Rifle Squad, 8 (90) | take and hold points, garrison houses, throw smoke | built: fire, cover, suppression, broken, garrison, smoke grenades, capture |
| mg | `adc_mg_team` Weapons Team, 3 (90) | `edp_mg_team` Machine Gun Team, 3 (80) | pin a field or a street from a hedge or wall | built |
| at | `adc_at_team` Anti-Armour Team, 3 (140) | `edp_at_team` Anti-Tank Team, 3 (125) | kill vehicles; the AI's tanks smoke and back off from it | built; armour by facing built (#149) |
| recon | `adc_recon_team` Pathfinder Team, 4 (120) | `edp_recon_team` Scout Team, 4 (110) | see first: sit in a hedge, spot for the mortar | built (#423): 600 m eye, still posture 0.35 (`combat.md` §2.6) |
| mortar | `adc_guided_mortar` Guided Mortar Section, 4 (190) | `edp_mortar_team` Heavy Mortar Section, 4 (160) | shell what the side sees; smoke a crossing | built: fire missions, ranging, guided rounds (`indirect-fire.md` §3.3 `n` = 0); mortar smoke #196 |
| engineer | `adc_combat_engineers` Combat Engineer Section, 8 (140) | `edp_engineers` Sapper Section, 7 (115) | open the way: breach a wall or hedge | built in the sim (`engineers.md`): the `Breach` order (#448), the AI breaches a held house (#449). **Gap:** the player's order key, card and gap cut-out, Unreal #450 |
| ltv | `adc_ltv` Vigil (90) | `edp_ltv` Lisan (80) | fast HMG on the roads, flank guard | built: wheeled movement, HMG; vehicle paths #161/#162 |
| apc | `adc_apc` Bulwark (220) | `edp_apc` Sevrin (200) | carry a squad forward, HMG support | built (`transport.md`): carries a squad (#400), the AI rides to the stage line (#401). The carriers start off the main road so they live through the opening (#492, §9.7) |
| ifv | `adc_ifv` Warden (440) | `edp_ifv` Drovna (380) | carry a squad, autocannon and ATGM overwatch | built: as the APC (#400, #401, #492) |
| mbt | `adc_mbt` Ardent (760) | `edp_mbt` TK-9 Kordan (620) | direct HE and anti-armour from stand-off | built: direct HE, dischargers, damage by facing (#149), crew bail-out (#150, built in #500) |

### 2.2 Not in the slice, and why
| Types | Why not |
| --- | --- |
| artillery (`adc_artillery`, `edp_artillery`, `edp_rocket_launcher`) | map 01 is smaller than a howitzer's 1.5 km minimum range; off-map support is a campaign rule (`campaign-battles.md` §7, #284). The mortars carry indirect fire |
| air defence, UAV (`*_air_defence`, `*_uav`) | no aircraft or drones in the slice (master plan: air is M6+) |
| logistics (`*_logistics`) | no ammunition or fuel in the slice: everything has unlimited ammunition (taste call §11.4) |
| signature units: `adc_air_assault_squad`, `edp_sniper`, `edp_heavy_mbt`, `edp_ew_truck` | each needs a system first (helicopters, per-unit optics, jamming) or would be the tenth tank; the slice proves the core ten. The sniper and the TK-11 are the first to add once #325 and #149 land |

## 3. Gaps (issues)
The slice is playable today with every type on the map; these make each type do its own job.

| Gap | Issue | Lane | Slice-blocking? |
| --- | --- | --- | --- |
| infantry ride in APCs and IFVs: mount, dismount, carrier killed with men aboard | #324 (`transport.md`): sim #400, AI #401 and Unreal orders #402 **done** | design, sim, unreal | was: yes |
| **the opening is a vehicle shoot-out since the AI rides** (first kill at 49 s, carriers and the EDP tank dead inside two minutes, §9.6) | #492 **done** (§9.7: vehicle boxes off the road, data only); what is left of the road's sight line is #499 | design | was: yes |
| recon optics: per-unit spot range and stationary posture | #325 (`combat.md` §2.6): validator #421, data #422, sim #423 **done** | design, lead, sim | was: yes |
| engineers breach walls, hedges, buildings | #326 (`engineers.md`): validator #446, data #447, sim #448, AI #449 **done** → Unreal #450 | design, lead, sim, unreal | yes (#450): the player cannot give the order yet |
| vehicle damage by facing, crew bail-out | #149 and #150 **done** | sim | was: yes |
| vehicles on paths (gateways, K-turns) | #161, #162 | sim | yes: wheeled vehicles get stuck at the farm gate |
| mortar smoke; AI smoke and mortars | #196, #208 | sim | no (HE works) |
| slice tests and reference run | #329 (sim), #328 (CI) | sim, lead | no |
| slice balance pass | #327 (done: line-squad parity, §4, §9); re-measured after the gaps above, #336 (done: no change, §9.6); ADC at 36.6 % with the boxes off the road (§9.7, §9.8): #506 **done** (§9.8: EDP's fourth rifle squad becomes a third MG team, ADC 48.1 % on 1,800 seeds); after the M5 combat batch ADC 44.9 %: #873 **done** (§9.11: `ai.stage_m` 200 → 150, ADC 51.5 % on 1,800 seeds); after crew-weapon arcs (#928, #929) ADC 60.4 %: #1010 **done** (§9.12: force 20 back to a rifle squad, ADC 51.6 % on 1,800 seeds); the AI's support teams move careful (`arcs.md` §8 rule 5): #1015 **done** (§9.13: force 20 an MG team again, ADC 49.5 % on 1,800 seeds) | design | was: yes |
| the AI counter-attacks when behind on tickets | #337 | design → sim | no (a human player attacks), but the AI opponent should |
| T-AI-12 on 40 seeds | #338 | sim | no |
| scenario sides into Unreal; AI in Unreal | #234, #209 | unreal | yes: the AI opponent must run in the game |
| strategic zoom with unit symbols (skirmish) | #330 | unreal | yes (master plan M5) |
| time of day and weather looks | #331 | unreal | yes (master plan M5), looks only |
| weather as sim state: the battle opens in fog that lifts (`weather.md`) | #938, #939 **done**; schedule #1066 **done** (§9.14); drawn and on the HUD #940; the game passes the schedule to the sim #940; the slice tests pass it too #1102 (Post-slice) | sim, design, unreal | no: until #940 the game runs the slice without weather (its sim and its picture agree); `simcli` and the soaks play the schedule |
| combat effects, audio | #223, #321 | unreal, design | yes |
| models: soldiers and the eight vehicles | #43 | unreal / PO (art) | yes |

## 4. Starting forces and deployment
Same start zones as the demo: ADC `y` 0–120 along the south edge, EDP `y` 904–1023 along the north edge.
Forces in file order (squad index = position):

| # | ADC unit | at | | # | EDP unit | at |
| --- | --- | --- | --- | --- | --- | --- |
| 0 | rifle squad | (200, 60) | | 13 | MG team (a rifle squad before #506) | (120, 964) |
| 1 | rifle squad | (400, 60) | | 14 | rifle squad | (300, 964) |
| 2 | rifle squad | (620, 60) | | 15 | rifle squad | (420, 940) |
| 3 | rifle squad | (820, 60) | | 16 | rifle squad | (640, 964) |
| 4 | combat engineers | (300, 90) | | 17 | sappers | (740, 930) |
| 5 | recon team | (720, 90) | | 18 | scout team | (220, 930) |
| 6 | MG team | (440, 30) | | 19 | MG team | (380, 990) |
| 7 | AT team | (580, 30) | | 20 | MG team (a rifle squad from #1010 to #1015) | (760, 990) |
| 8 | guided mortar | (300, 20) | | 21 | AT team | (440, 1000) |
| 9 | Vigil (LTV) | (264, 100) | | 22 | AT team | (600, 1000) |
| 10 | Bulwark (APC) | (332, 100) | | 23 | mortar | (700, 1010) |
| 11 | Warden (IFV) | (264, 60) | | 24 | Lisan (LTV) | (710, 920) |
| 12 | Ardent (MBT) | (332, 60) | | 25 | Sevrin (APC) | (670, 920) |
| | | | | 26 | Drovna (IFV) | (710, 960) |
| | | | | 27 | TK-9 Kordan (MBT) | (670, 960) |

| | ADC | EDP |
| --- | --- | --- |
| squads | 13 | 15 |
| line squads (`opponent-ai.md` §1: rifle, engineers, recon) | 4 + 1 + 1 = **6** | 3 + 1 + 1 = **5** |
| men on foot | 4×9 + 8 + 4 + 3 + 3 + 4 = **58** | 3×8 + 7 + 4 + 3×3 + 2×3 + 4 = **54** |
| vehicles | 4 | 4 |
| soldiers (sim: men on foot + one per vehicle, `units.csv` `size` 1) | **62** | **58** |
| cost | 4×105 + 140 + 120 + 90 + 140 + 190 + 90 + 220 + 440 + 760 = **2,610** | 3×90 + 115 + 110 + 3×80 + 2×125 + 160 + 80 + 200 + 380 + 620 = **2,425** |

**Rules for the list (v5, #1015): v3 below again.** EDP's east MG team, force 20 at (760, 990), is an MG team
again, so EDP has **five line squads and three MG teams** (62 v 58 soldiers, 2,610 v 2,425 points). **Why:** the
AI now moves its MG and AT teams at the careful pace, so they halt on contact, set up and fire (`arcs.md` §8
rule 5); with that rule v4's swap leaves ADC at 44.0 % on 1,800 seeds (two of three sets below the band) and v3's
roster gives 49.5 % (§9.13, `arcs.md` §9.2).

**Rules for the list (v4, #1010; superseded by v5):** as v3 below, except that EDP's east MG team, force 20 at
(760, 990), is now a
rifle squad, so the line squads are **six a side** and EDP's support weapons are **two MG teams and two AT teams**
against ADC's one of each. **Why:** crew-weapon arcs (`arcs.md` §5, #929) stop a directed weapon firing while its
squad moves, and the AI walks its teams for most of the match; EDP, with three MG teams, lost the most (ADC
62.2 %). A rifle squad's PKM is not directed, so the swap gives that fire back: ADC 51.6 % on 1,800 seeds (§9.12,
`arcs.md` §9.1). v3 follows.

**Rules for the list (v3, #506; its counts are superseded by v4 above, the reasoning stands):** at least one of
each of the ten types a side. **ADC has six line squads**
(four rifle squads, the engineers, the recon team) **and EDP five** (three rifle squads, the sappers, the
scouts): EDP's rifle squad in the far west, force 13 at (120, 964), became a **third MG team** in the same
place. **Why:** with six line squads a side ADC won 36.6 % of AI vs AI matches on 1,800 seeds, under the
40 / 60 bound, and the line-squad count is the one lever that moves this battle (§9.8: taking away EDP's
second MG or AT team, moving ADC's squads forward, a fifth ADC rifle squad and a second ADC carrier all
leave it at 35–41 %). With the swap ADC wins 48.1 %. The faction's doctrine shows in the rest: ADC is "few,
expensive, deadly", nothing extra, and its infantry is the larger part of its force; EDP is "mass" in
support weapons, **three MG teams and two AT teams** against ADC's one of each, and still more squads (15
against 13). The paragraph below is v2's rule (#327, six line squads a side) and how it was measured; v3
keeps everything in it but the count. **Cost is not
matched while §3's gaps are open:** ADC's types cost 10–20% more for things the sim does not model yet (optics
#325, transport #324, breaching #326, guided-round lasing), so equal points meant EDP fielding a seventh line
squad (v1: five rifle squads, sappers, scouts against ADC's six) that reached the village first more often
and won 2 matches in 3 (§9.1). v1 matched points (±5% of ~2,600) and gave EDP that fifth rifle squad; it is
gone. **Re-measured with transport, optics, engineers and damage by facing built (#336, §9.6): it stays
gone.** ADC wins 43 % on 600 seeds with six line squads a side and 31 % with EDP's fifth rifle squad back, so
the rule for this battle was line squads matched, points not (ADC paid 7 % more for the same six; since #506 it is 2,610 against 2,425 for six against five). Both sides stay under the campaign's
map 01 cap of 100 soldiers (`campaign_rules.json` → `side_cap`), so the campaign can write the same battle (§5).

**Placement:** rifle squads spread across the zone (they head for different points); support teams and the
mortar behind them; the four vehicles in a box **off the main road, on the side of the point their side
takes first** (#492, §9.7). ADC's box is west of the road, toward the farm: x 264–332, 68 m wide, its
centre 214 m from the road's x 512 (its vehicles 180–248 m). EDP's is east, toward the ridge: x 670–710,
40 m wide, its centre 178 m from x 512 (its vehicles 158–198 m). In each box the LTV and the APC are in
the front row and the IFV and the MBT 40 m behind them, and every vehicle is at least 30 m from every
other spawn. v1 and v2 had both boxes astride the road (x 480–544), looking at each other down it.
Every spawn is in its side's start zone and at least 40 m from every prop (validator); they are not held to
the demo's 100 m clearance from features, which only the demo scenario needs (`maps.md` "Demo scenario").

## 5. Objectives
Control mode exactly as `scenarios.md` (§2–§5): 300 tickets each, bleed every 2 s by the difference in points
held, 30 s to take a neutral point, 30-minute limit. Points as the demo (`scenarios.md` §9): **farm**
(206, 385), **village** (512, 520), **ridge** (690, 720), radius 30 m. **All three start neutral** (the demo
gives the farm to ADC and the ridge to EDP): the first minutes are a race, and a home point no AI or player
ever has to take back cannot end the match in a 30-minute draw (§9.2, research §4).

**The same battle from the campaign.** A campaign *meeting engagement* on Brodek (`campaign-battles.md` §3.1:
two hostile armies move into the region on the same turn) produces this battle when ADC comes from Haldov
(south edge) and EDP from Vresk (north edge). The campaign writes `battle_<id>.json` (`campaign-battles.md`
§12.2) and every slice value has a field there:

| Slice (`scenario_slice.json`) | Battle file | Value |
| --- | --- | --- |
| control mode, tickets 300, 30-min limit | `type` `meeting` (tickets mode, §5.2), `time_limit_s` | `meeting`, 1,800 |
| — | `side_cap_soldiers` | 100 |
| `sides[]` player, faction, start zone | `sides[]` player, faction, `role` `meeting`, `prep` `none`, `entry`/`exit` `["s"]` (ADC) / `["n"]` (EDP), `zone` | zones = entry bands D = 120 (`campaign-battles.md` §4.1), the same rectangles |
| points farm, village, ridge, owner `null` | `posts[]` with `owner` `null` (a meeting starts all neutral) and `key` | farm not key, village and ridge key (the Brodek region's posts) |
| `forces[]` unit, at | `forces[]` `uid`, unit, `men` = the unit's size, at, `ammo` 1.0 | uids are the campaign's |

**Two differences, both campaign rules:** a campaign battle also ends on **rout** (a side below 25% of its
start strength loses, `campaign-battles.md` §5.1) and lets squads **withdraw** off their exit edge; the
skirmish slice has neither (annihilation only). Both are built with #283; the skirmish keeps the control mode
so the slice does not wait for the campaign.

## 6. Match length
| | Target | Measured, AI vs AI (§9) |
| --- | --- | --- |
| near points taken | minutes 3–6 | ridge 3:30–5:45, farm 4:11–4:57 |
| village first taken | minutes 6–10 | 7:23–13:03, median 8:28 (38 of 40 matches) |
| match ends | minutes 15–25 | median 18:08 (seeds 1–20), 18:10 (21–40); earliest 13:40, latest 22:10 before the limit |
| hard limit | 30:00 | 2 of 40 matches reach it |

(Seeds 1–40 of the v2 forces, #327; v1's numbers are in git history.)

From the moment one side holds 2 of 3 points, the other loses 300 tickets in 10 minutes (`scenarios.md` §4),
so "village at minute 8, held" ends the match near minute 18. A side that never takes the village but keeps
its near point loses at about the same time; taking the enemy's near point as well (3–0) ends it 3× faster.
Research §2: the short end of the genre, chosen so a playtester gets two or three matches an hour.

## 7. What the player should experience
Written from ADC's chair against the AI; EDP's is the mirror. "Today" says what the build already does;
**gap** items need §3.

**Minutes 0–5: the race and the first contact.**
- The battle opens in weather fog (sight 300 m) that thins to mist (1,000 m) by 2:00 and to haze (2,000 m)
  by 6:00 (`weather.md` §2.3, #1066). The race is run half blind: the long sight lines across the fields
  are closed, so the first shots come later and closer than on a clear day (AI vs AI median 4:28 at 316 m
  against 3:48 at 485 m, §9.14). Weather fog is not fog of war: an enemy not spotted is hidden in any weather.
- Rifle squads ride forward in the Bulwark and the Warden (built, #400; the AI rides too, #401), dismount
  behind the hedge line at y 300, and one squad peels off to the farm (taken by about
  minute 4–5). The recon team runs ahead into the hedge line or the farm and watches the village (built,
  #423: it sees 600 m, the riflemen 400 m). The carriers start west of the main road and drive to the farm
  side without crossing it (#492, §9.7): the road is one straight sight line from start zone to start
  zone, and a carrier on it is seen and shot from 850 m.
- The mortar sets up a little north of its start (15 s set-up, `indirect-fire.md` §2–§3.2): from (300, 150) the
  village centre (512, 520) is √(212² + 370²) ≈ 426 m away, well beyond the 120 mm tube's 200 m minimum
  range. The Ardent waits in its start box, off the road, until the first squad reaches the stage line,
  as the AI's tank does (`opponent-ai.md` §5.5): infantry first, the vehicles behind them in support.
- EDP takes the ridge first (minute 3–6) and pushes riflemen through wood_nw toward the farm. First shots
  around minute 4–6 at the hedge lines or in field_w. (Measured AI vs AI, §9.7: the first kill comes at
  2:00 and is usually still a long shot down the road at a team crossing it; #499.)
- **The player should feel:** a race with choices: how many squads to the farm, how many to the village, where
  to put the one MG.

**Minutes 5–15: the fight for the village.**
- Both sides close on the village from 200–300 m (the AI stages 200 m out, `opponent-ai.md` §5.3). The MG on the
  churchyard wall or wall_east_field pins EDP riflemen in the open; the mortar shells what the recon team sees
  (observed rounds walk onto the target, `indirect-fire.md` §3.3); smoke covers the last 100 m across the road.
- Squads garrison the church and the houses (`buildings.md`); engineers blow a gap in the churchyard wall
  (built in the sim, #448; the player's order needs Unreal #450), and the AI's engineers put a charge on a
  house the player holds (#449). The Kordan and the Drovna come down the road or the ridge track; the AT team waits for them in
  the village edge, where a tank is within rocket range (`maps.md`: the village street).
- The first point changes hands around minute 7–10, and the losing side starts to bleed a ticket every 2 s.
- **The player should feel:** suppression, cover and combined arms deciding the fight, not numbers.

**Minutes 15–30: the tickets decide.**
- The side behind on tickets must counter-attack: retake the village, or raid the enemy's near point to flip
  the count (a raid through wood_se onto the ridge, or wood_nw onto the farm). Losses from the village fight
  show: spent squads fall back to the nearest owned point (`opponent-ai.md` §5.1), vehicles have been knocked
  out or are hunting AT teams.
- Ends: tickets (most matches, 15–25 minutes), annihilation (a side that lost every squad; 1 of 40 AI vs AI
  matches) or the 30-minute limit (more tickets wins).
- **Today, AI vs AI:** nobody counter-attacks. After the village fight both commanders sit still (no kill in
  the last 5 minutes or more of 96 matches in 100, §9.3) and the tickets run out. **Designed (#337,
  `opponent-ai.md` §5.6; build #347):** a commander behind on points sends the squads it kept on quiet
  points at the enemy's cheapest point, alone if need be; one ahead presses with them and its rested
  remnants. Measured on a scratch build (§9.3): the matches where both sides sit still for the last 5
  minutes fall from 92 to 28 in 100, and the village changes hands a second time in 14 instead of 8.
- **The player should feel:** a clear comeback window, and a clear winner on the ticket bars.

## 8. What each unit needs before the slice is playable
"Built" = merged on main when #322 merged. Shared by every unit: soldier and vehicle models (#43), combat
effects (#223), audio (#321 design, then Unreal), strategic-zoom symbol (#330), HUD icon and card (built, #168),
fog of war (built, #232).

| Unit | Sim | Opponent AI | Unreal | Art |
| --- | --- | --- | --- | --- |
| rifle squad | built (combat, garrison #259/#276, smoke grenades #216); passengers #324 | built (line squad) | garrison order and men at windows #228; smoke order #197 | soldier model per faction, rifle and LMG/GPMG animations (#43) |
| MG team | built | built (support) | built | MG gunner animations (#43) |
| AT team | built; armour by facing #149 | built (support, AT fire control R3) | launch/impact effects #223 | launcher model, back-blast #223 |
| recon team | optics built (#423) | uses it as a line squad | sight range ring when selected (with #325: #425) | ghillie/scout kit variant (#43) |
| mortar (guided / heavy) | built (fire missions, guided `n` = 0); smoke #196 | HE built (#294); smoke #208 | fire mission order, markers, incoming warning #188 | mortar tube model and crew animations |
| engineers | breaching built (#448) | line squad; breaches a held house in an assault (#449) | breach order and the gap (#450) | engineer kit, charge prop |
| LTV (Vigil / Lisan) | built; paths #161/#162; damage #149 | built (fighting vehicle) | vehicle damage draw #151 | 4×4 model per faction (#43) |
| APC (Bulwark / Sevrin) | transport built (`transport.md`, #400); damage #149 built, crew #150 | vehicle; rides a squad to the stage line (#401); starts off the road (#492) | mount/dismount orders built (#402); #151 | 8×8 model per faction |
| IFV (Warden / Drovna) | transport built (`transport.md`, #400); damage #149 built, crew #150 | vehicle; rides a squad (#401); starts off the road (#492) | #151 | tracked IFV model per faction |
| MBT (Ardent / Kordan) | built (direct HE #239, dischargers); damage #149, crew #150 | built (vehicle waits for infantry #311) | #151; crew bail-out draw (#151) | MBT model per faction |

Battle-wide, not per unit: scenario sides into Unreal #234, the AI running in Unreal #209 (`-ContentionScenario=slice`
already loads the battle), victory HUD (built, #185), toasts #140, time of day and weather #331.

## 9. Measured: AI vs AI on the slice
`simcli --seed N --data data --map-file data/maps/greybox_01/map.json --scenario slice --ticks 36000 --ai 0,1`.

### 9.1 v2 forces (#327), main `fea7ce9`
Seed 1: EDP wins on tickets at tick 21,600, final hash `8a3abffa9863e27f` (v1 forces on the same build: EDP
on tickets at 21,280, `522fbc244b5dff26`; #196's mortar smoke moved that hash from §9.2's `cbe971eb6f622b29`,
not the outcome). The second wave (#337) is measured in §9.3. "Village" counts matches with a capture or neutralisation of it.

| Forces (seeds) | ADC / EDP / draw | Village | End (median) |
| --- | --- | --- | --- |
| v1 (EDP five rifle squads), 1–20 / 21–40 | 5 / 15 / 0; 5 / 15 / 0 | 20; 19 | 16:40; 18:12 |
| v1, **1–100** | **32 / 68 / 0** | 94 | 17:52 |
| **v2 (EDP four), 1–20 / 21–40** | **11 / 9 / 0; 9 / 11 / 0** | 19; 19 | 18:12; 18:12 |
| **v2, 1–100** | **46 / 54 / 0** | 91 | 18:18 |

v2 meets #327's bounds on 100 seeds: each side wins at least 35% of decided matches (ADC 46%), the village
is taken in most (91), no squad has more than 2/3 of a match's kills (none; highest 44 of 94, seed 43).

**What decides a match: the village race.** "First" = the first 30 s sample (600 ticks) with 10 or more of a
side's men within 120 m of the village centre (512, 520), seeds 1–100:

| Forces | ADC first (ADC wins) | EDP first (EDP wins) | same sample (ADC wins) | mean arrival tick ADC / EDP |
| --- | --- | --- | --- | --- |
| v1 | 39 (25) | 47 (45) | 14 (5) | 8,976 / 8,676 |
| v2 | 49 (35) | 37 (31) | 11 (3) | 9,114 / 8,880 |

(97 of v2's 100 matches have a first side; in 3 neither side ever has 10 men there.) Inside the village the
two sides trade evenly (v1, 100 seeds, victims within 200 m: ADC kills 2,143, EDP 2,120); mortars make 43%
of all kills (v1, seeds 1–40: 1,630 of 3,734). So the side with more line squads, the squads that capture
(`opponent-ai.md` §1), arrives in strength first and keeps the village; then the match runs out on tickets
with nobody attacking (#337).

**Levers tried (scenario data first, as #327 asked; ADC / EDP / draw).** Seeds 1–100 unless marked (40):

| Change | Result | Reading |
| --- | --- | --- |
| **EDP without the rifle squad at (860, 964): v2** | **46 / 54 / 0** | chosen: line squads 6 v 6, the most even of the three single-squad drops; the sappers (740, 930) still start in the east, the scouts (220, 930) in the west |
| EDP without the rifle squad at (120, 964) / at (420, 940) | 43 / 57 / 0; 39 / 61 / 0 | which squad goes matters by ± 4 |
| EDP without two rifle squads, (860, 964) and (120, 964) | 47 / 52 / 1 | parity is enough |
| EDP without its second AT team | 37 / 63 / 0 | not the teams |
| ADC with a fifth rifle squad at (520, 100) (end of file / after ADC's forces) / at (100, 60) | 32 / 68 / 0; 32 / 68 / 0; 31 / 69 / 0 | one more squad does nothing… |
| ADC with two more rifle squads | 46 / 54 / 0 | …two do; costs 210 points and breaks "few, expensive" |
| ADC without the rifle squad at (820, 60) | 11 / 89 / 0 | line-squad count is the lever |
| ADC with a second MG team | 34 / 66 / 0 | |
| ADC squads with two LMGs (`rifle_556;lmg_556;lmg_556`) / with a GPMG | 32 / 68 / 0; 33 / 67 / 0 | the infantry weapons are not it (#322's guess) |
| (40) same squad both sides (8 men, `rifle_545;gpmg_762`); EDP squads with an LMG; LMG range 800 m | 12 / 28; 13 / 27; 13 / 27 | |
| (40) rosters swapped between the edges (EDP's forces in the south) | south 26 / north 14 | the roster, not the map; the north edge is worth about 2 wins in 40 |
| (40) both mortars removed / ADC's / EDP's | 16 / 24; 10 / 30; 21 / 19 | mortars kill most but do not cause the lean |
| (40) `ai.stage_m` 160 / 170 / 180 / 190 / 210 / 220 / 240 | 9 / 31; 7 / 33; 9 / 31; 11 / 29; 12 / 28; 8 / 32; 7 / 33 | no lever on the slice (the demo's lever, `opponent-ai.md` §14.2) |

No unit or weapon stat changes: none of them moved the slice, so `units.csv` and `weapons.csv` stay as they
are and **no reference hash changes** (armed, demo, map 01, hold_wall and AI vs AI reruns are identical on
this branch and on main `fea7ce9`; `scenario_slice.json` is loaded by no reference run).

**The demo (T-AI-12).** Same build, seeds 1–20: ADC 7 / EDP 12 / 1, on T-AI-12's bound; seeds 1–100: **46 /
42 / 12**, even. The 20-seed reading is noise, not a lean, and the demo's data stays as it is;
`opponent-ai.md` §14.5 moves T-AI-12 to 40 seeds (#338). Stat variants on the demo, 1–100: ADC squads with
two LMGs 63 / 29 / 8, with a GPMG 62 / 33 / 5, EDP squads with an LMG 52 / 36 / 12, LMG range 800 m 46 / 42 /
12 (unchanged): each tilts an even demo towards ADC.

### 9.2 v1 forces (#322), main `a1e95c0`
Seed 1: EDP wins on tickets at tick 21,280, final hash `cbe971eb6f622b29`.

| Run (seeds) | ADC / EDP / draw | Village taken | End (median) | Notes |
| --- | --- | --- | --- | --- |
| **slice as committed, 1–20** | **5 / 15 / 0** | 20 of 20 | 16:40 | 3 annihilations, 17 tickets |
| **slice as committed, 21–40** | **5 / 15 / 0** | 19 of 20 | 18:12 | 3 annihilations, 15 tickets, 2 time |
| home points owned at start (farm ADC, ridge EDP), 1–20 | 1 / 14 / 5 | 15 of 20 | 16:30 | the 5 draws: nobody ever took the village |
| demo scenario, same build, 1–20 | 7 / 12 / 1 | 14 of 20 | 16:48 | baseline: the AI already leans EDP |

Ablations of the home-points version (seeds 1–20, ADC / EDP / draw): without both MBTs 1 / 16 / 3; IFVs 3 / 16 / 1;
APCs 2 / 12 / 6; LTVs 2 / 14 / 4; recon and engineers 0 / 15 / 5; EDP without its extra MG and AT 1 / 11 / 8;
without its fifth rifle squad 3 / 13 / 4; without all three 4 / 12 / 4; `ai.stage_m` 190 (the lever of
`opponent-ai.md` §14) 1 / 15 / 4, and 5 / 15 / 0 on the neutral slice. No single type or setting
causes the lean. v1 accepted it until a balance pass; #327 (§9.1) found the cause in the neutral slice:
EDP's seventh line squad.

**Sim hash impact of #322:** none. `scenario_slice.json` is new and no reference run loads it; the props.json
`doc` change (#313) is free text the loader does not hash (armed `18e182cc38f985f6` and map 01
`5bb4282de978259c` unchanged on this branch).

### 9.3 The second wave (#337), main `f1a4942`
The match after the village fight, seeds 1–100, v2 forces. On main `f1a4942` (#332's mortar smoke and #295's
building damage after `fea7ce9`): ADC 45 / EDP 55, and **96** matches have no kill in their last 5 minutes
(median 8:30 from the last kill to the end); in **92** nothing at all happens in the last 5 minutes: no kill,
no point changes hands and neither commander has a plan. Seed 1: after tick ≈ 12,000 ADC has a 9-man squad
holding the farm, two MG teams and its mortar, and does nothing while it bleeds to 0.

The cause, confirmed with a per-think job trace: the attack group is only `Attack` line squads
(`opponent-ai.md` §5.1). After the village fight each side's fresh squads are holders (one per owned point)
and the rest are `Spent`, so the group is empty and no plan is made; and an enemy-owned point needs a group
of 2 (`min_squads_enemy_point`).

**Designed: `opponent-ai.md` §5.6.** Behind on points, holders of points with no enemy seen near them join
the group and one squad may go for an enemy point; ahead, the same plus rested remnants of 2 or more men.
Measured on a scratch build with the rule (full ablation: `opponent-ai.md` §14.6):

| | ADC / EDP / draw | no kill in the last 5 min | nothing in the last 5 min | village taken twice or more | end median | end by annihilation / tickets / time |
| --- | --- | --- | --- | --- | --- | --- |
| main `f1a4942` | 45 / 55 / 0 | 96 | 92 | 8 | 18:18 | 1 / 89 / 10 |
| **with §5.6** | **53 / 47 / 0** | **52** | **28** | **14** | **17:58** | **18 / 69 / 13** |

Seeds 1–20 / 21–40 with §5.6: 13 / 7 and 11 / 9. Each side still wins at least 35% of decided matches
(EDP 47%), no squad has more than 2/3 of a match's kills (highest 0.42 with §5.6; 0.48 is the highest of
any variant in `opponent-ai.md` §14.6). Seed 1 turns into a comeback: ADC retakes the village at 16,495
and wins on tickets at 28,480 (`opponent-ai.md` §5.6's worked example; on main, EDP wins on tickets at
21,600). §6's "match ends" row stays as measured on main until the sim change lands (#347); with it the
median is 17:58 and 13 of 100 matches reach 30:00, all at even standing (1–1 for their last 15–22 minutes,
`opponent-ai.md` §14.6). #348 adds the **stalemate** to §5.6: from 10:00, at 1–1 with the village neutral,
both commanders send unthreatened holders and rested remnants of 2 or more men. Measured on a scratch build of
#347's branch with it: ADC 52 / EDP 48, **none of 100 reaches 30:00**, quiet tails 28 → 23, end median 18:00
(`opponent-ai.md` §14.7; sim build #361). Seed 1 keeps its outcome.

### 9.4 Spawn heading (#386) and formation heading (#411), main `5028c1c` (#412)
#386 (PR #407) spawns every force facing the enemy start zone. Before it, EDP spawned facing north, away
from ADC, and the v2 balance partly relied on that: the sim lane measured 46 / 54 → 37 / 63 (100 seeds).
#411 (PR #419) makes a moving squad's heading follow its route and turn at a capped rate (no rubber-banding).
Both measured here with one tool on two builds (data `5028c1c`, seeds 1–100, the §9 command): main before
#419 (`ad3933b`, slice hash `072520df47db3f43`) and main with it (`5028c1c`, `206ca4babed903d4`).
"MBT dead ≤ 60 s" counts MBT deaths by tick 1,200; survival is per MBT (2 a match), death tick or match end.

| Build | ADC / EDP / draw | Seeds 1–50 / 51–100 (ADC wins) | End median | Annihilation / tickets / time | MBT survival median | MBTs dead (≤ 60 s) | MBT share of all kills | MBT killers: MBT / AT team / mortar (guided) / IFV |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `ad3933b` (#407, no #419) | 37 / 63 / 0 | 20 / 17 | 16:56 | 30 / 69 / 1 | 682 s | 113 (9) | 19 % | 53 / 29 / 13 (12) / 6 |
| **`5028c1c` (#407 + #419)** | **42 / 58 / 0** | 20 / 22 | 17:17 | 20 / 77 / 3 | 638 s | 111 (9) | 21 % | 50 / 29 / 13 (17) / 2 |

For reference, #389's 100-seed figures (`vehicles.md` §10.4, before #407): wins 47 / 53, MBT survival
median 592 s.

**Decision: no data change.** 42 / 58 is inside the 40/60 bar and EDP wins 58 % of decided matches, ADC 42 %
(both ≥ 35 %, §9.1). One binomial standard deviation at 100 seeds is about 5 wins, so 42 and 46 are not
told apart, and the move from 37 is the heading fix, not noise in one direction (the two halves agree). The
only lever known to move the slice is the line-squad count (§9.1: one squad ≈ 14 wins), far too coarse
for a 4–8 win nudge, and tuning weapons or timings for it would cost realism for a difference this
measurement cannot see (#412: don't chase 50/50). Seed 1 now goes to ADC by annihilation at tick 13,421
(EDP on tickets at 21,480 before #419). **Re-measure** when transport lands (#400/#401 move the slice;
#336 re-measures on 100 seeds); if ADC then falls below 40, the lever to try first is EDP's line-squad
count, as in #327.

### 9.5 Re-measure after the walk-back fixes (#336), main `6cc66b0`
After #419 and #436 (formation heading and nearest-man slots: walk-backs fixed) and #445 (transport built,
but the AI does not ride yet, #401), with the §9 command on **600 seeds** (100-seed splits swing ±5 wins;
the 300-seed variants below swing about ±3). The slice hash of seed 1 is the reference value
`85351d60901a33b4`; the same data on `19e1000` (before #445) gave the same totals (118 + 114 = 232).

| Measure | Value |
| --- | --- |
| wins ADC / EDP / draw (1–600) | **232 / 368 / 0** (38.7 %); seeds 1–300: 118 / 182, 301–600: 114 / 186 |
| village first taken by | EDP 412, ADC 181, never 7 |
| first village taker wins | ADC 159 / 181 (88 %), EDP 342 / 412 (83 %) |
| first point taken | seeds 1–100: ADC the farm in 100 (median 272 s), EDP the ridge in 100 (264 s) |
| kills by the side's mortar | ADC guided mortar 42 % of ADC's kills; EDP mortar 40 % |
| largest share of a match's kills by one unit type of one side | 0.47 at most (bound 3 needs ≤ 2/3 per squad: passes) |

**Why EDP wins: the village race.** Both sides take their near point at about 4.5 minutes; then EDP reaches
the village first in 69 % of matches, and whoever takes it first wins 85 % of the time. A roster swap
(rosters exchanged between the edges, y mirrored; 300 seeds) splits the 61 % into **EDP's roster ≈ +7.5**
and **the north edge ≈ +3**: EDP wins 61 % from the north and 54 % from the south.

**Variants** (seeds 1–300, `19e1000` data plus one change; ADC wins of 300, base 118):

| Change | ADC wins | Note |
| --- | --- | --- |
| ADC rifle squads carry two LMGs (one per fire team) | 130 | on seeds 301–600: 111 against base 114: noise |
| ADC rifle squads carry a GPMG instead of the LMG | 127 | |
| guided mortar mission 6 rounds (from 4) | 113 | |
| both of the first and third | 124 | |
| village point at (512, 512) | 120 | |
| ridge point at (660, 700) / (720, 750) | 128 / 101 | moving it does not shorten EDP's race in any steady way |
| ridge (720, 750) and farm (230, 400): equal distances to the village | 90 | |
| ADC line squads 20 m / 40 m further east | 114 / 96 | at +40 ADC goes for the village first, and 29 draws |
| EDP without its second MG team / AT team / both | 128 / 130 / 139 | against EDP's doctrine ("mass"); points even further apart |
| ADC + one rifle squad (7 line squads) | 138 | 46 %: breaks the six-line-squads rule (§4) |
| EDP − one rifle squad (5 line squads) | 151 | 50 %: breaks the same rule |

**Decision (lead ruling): no data change.** ADC wins 38.7 % of decided matches, above #336's 35 % bound, and
the village is taken in 593 of 600 matches. Weapons, mortar rounds, point positions and spawn shifts do not
move the race; only the line-squad count does, and both versions break the rule of §4 that keeps the slice
readable. The next change to the race is the AI riding to the stage line (#401: the carrier is the race,
`transport.md` §12), then recon optics (#423) and engineers (#448/#449). **Re-measure (#336 stays open)**
after #401 and #423, 600 seeds; if ADC is still below 40 %, the first lever is the line-squad count.
(Done: §9.6.)
Scratch recipe: `D:\Contention\tools\scratch\design-336\` (`race.py` wins and race, `order.py` first points,
`share.py` bound 3, `gen.py` / `sweep.py` variants, `swap.py` in `design-327`).

### 9.6 Re-measure with transport, optics, engineers and damage by facing built (#336), main `b1656bc`
What landed since §9.5 and what each did to the slice, as its own PR measured it (seeds 1–100, ADC / EDP;
each row's "before" is the row above):

| Change | PR | ADC / EDP |
| --- | --- | --- |
| before the AI rides (main `34682c9`) | #460 "before" | 40 / 60 |
| the AI rides line squads to the stage line (#401) | #460 | 47 / 53 |
| recon optics, 600 m eye (#423) | #468 | 49 / 51 |
| formation numbers from data (#104; one winner flips from rounding) | #471 | 50 / 50 |
| the charge carrier fires a rifle (#448, `engineers.md` §8) | #481 | 46 / 54 |
| the AI's engineers breach held houses (#449; nobody garrisons in AI vs AI) | #483 | 46 / 54 |

Damage by facing (#149) was already in §9.4's build; crew bail-out (#150) is not built yet.

**This PR's measurement:** the §9 command on main `b1656bc`, **600 seeds** (seed 1: `636be5499b30330b`, the
reference value; seeds 1–100 give the 46 / 54 above).

| Measure | Value | §9.5 (main `6cc66b0`) |
| --- | --- | --- |
| wins ADC / EDP / draw (1–600) | **260 / 340 / 0** (43.3 %); seeds 1–300: 133 / 167, 301–600: 127 / 173 | 232 / 368 / 0 (38.7 %) |
| village first taken by | EDP 420, ADC 174, never 6 | EDP 412, ADC 181, never 7 |
| first village taker wins | ADC 163 / 174 (94 %), EDP 328 / 420 (78 %) | 88 %, 83 % |
| first village capture, median | ADC 551 s, EDP 508 s | not measured |
| first point taken (seeds 1–100) | ADC the farm in 100 (median 279 s), EDP the ridge in 100 (264 s) | 272 s, 264 s |
| kills by the side's mortar | ADC guided mortar 43 % of ADC's kills; EDP mortar 43 % | 42 %, 40 % |
| largest share of a match's kills by one unit type of one side | 0.45 at most (bound 3: passes) | 0.47 |
| ends by tickets / annihilation / time | 455 / 132 / 13; median end 17:37 | not measured |
| rides (`Mount`s that boarded), ADC / EDP | 638 / 666; a ride in 404 / 423 of 600 matches | none (the AI did not ride) |

**Bounds (#336): all pass.** ADC wins 43.3 % of decided matches (bound: each side at least 35 %; the
40 / 60 bar of §9.4 too), the village is taken in 594 of 600, no squad has over 2/3 of a match's kills.

**The question #336 asked: does EDP get its fifth rifle squad back so the points match? No.** Two variants
on seeds 1–300 (base 133 ADC wins of 300):

| Change | ADC wins of 300 | Note |
| --- | --- | --- |
| EDP's fifth rifle squad back, at (860, 964) (appended to the force list) | 92 (31 %) | below the 35 % bound: the line-squad count is still the lever (§9.1) |
| riding off (`ai.levels.normal.ride_max_m` 0) | 116 (39 %) | riding is worth about 6 points of win rate to ADC (44 % against 39 %) |

**Decision: no data change.** Transport, optics and engineers were the things ADC's price premium was said
to pay for (§4), and with them built ADC goes from 38.7 % to 43.3 % with six line squads a side; a seventh
EDP line squad still takes it to 31 %. So §4's rule is settled for this battle: **line squads are matched,
points are not** (2,610 v 2,435). `units.csv`, `weapons.csv` and `scenario_slice.json` are unchanged and no
reference hash moves. #150 (crew bail-out) is the one gap of #336's list still open; its PR reports the
100-seed slice as every sim PR does, and only a result outside 40 / 60 reopens the roster.

**New finding: the opening is a vehicle shoot-out (#492).** Riding puts the carriers on the main road in
the first minute, and the two vehicle boxes (§4) look down that road at each other. Seeds 1–100, main
against the same build with riding off (which is the pre-#401 behaviour, PR #460's ablation):

| Measure | main `b1656bc` | riding off |
| --- | --- | --- |
| first kill of the match, median | 49 s | 96 s |
| men lost by 120 s, mean, ADC / EDP | 9.3 / 6.7 | 3.0 / 2.8 |
| vehicles lost by 120 s, mean of 4, ADC / EDP | 1.50 / 2.44 | 0.78 / 0.97 |
| EDP MBT dead by 120 s; its survival median | 63 of 100; 97 s | 14 of 100; 615 s |
| ADC MBT dead by 120 s; its survival median | 21 of 100; 763 s | 15 of 100; 700 s |
| IFV survival median, ADC / EDP | 70 s / 122 s | 596 s / 598 s |
| APC survival median, ADC / EDP | 63 s / 60 s | 115 s / 98 s |

(Survival: death tick, or the match end for a vehicle that lives. §9.4 measured an MBT survival median of
638 s for both tanks together before the AI rode.) This does not move who wins, but it is not §7's opening:
the first shots were meant for minutes 4–6, and a player who rides up the road as §7 says loses the squad
with the carrier. Of the levers tried on 100 seeds (#492 has the table), `stage_m`, `vehicle_standoff_m`
and holding the fighting vehicles through all of `Stage` leave the first kill at 48–50 s; moving both
vehicle boxes 160 m off the road axis, to opposite sides, leaves no MBT dead by 300 s in 100 matches and
0.31 / 0.38 vehicles lost by 120 s, at ADC 40 / EDP 60. That placement is not tuned or validated, so it is
**not applied here**: #492 (`M5 Slice`) decides it on 600 seeds. (Done: §9.7. On seeds 1–300 of the same
main that 160 m placement gave ADC only 31 %; the 40 was a lucky first hundred.)

Scratch recipe: `D:\Contention\tools\scratch\design-482\` (`tr.py` wins, rides, ends; `mbt.py` vehicle deaths by time;
`early.py` losses by 120 s; `gen.py` variants; `race.py`, `share.py`, `order.py` from `design-336`).

### 9.7 The vehicle boxes leave the road (#492), main `f1f1bcc`
**Decision:** both vehicle boxes start off the main road, each on the side of the point its side takes
first: ADC's at x 264–332 (west, the farm side), EDP's at x 670–710 (east, the ridge side); §4 has the
eight points. Data only (`scenario_slice.json`, eight `at` values); no rule, unit or weapon changes.
**Fun first** (the opening is a race again, and a carrier is worth boarding); it also matches general
practice as far as research `29-slice-battle.md` §5 could establish it (armour does not wait on a straight
road in view of the enemy). **The 40 / 60 win bound is not met with it: ADC wins 37.6 % on main `f1f1bcc` and 38.8 % on `7d8dda0`**
(below); the lead ruled to merge the opening fix and restore the bound separately (#506).

**Why the opening was a shoot-out.** Map 01's main road (x 500–524) is open ground from one start zone to
the other: its only openings in the hedges are the road gaps, and the village street runs between the
houses (west side x ≤ 502, east side x ≥ 526). The old boxes stood on it 820–902 m apart. Spot range is
`eye × signature × posture` (`combat.md` §2.1): a tank's eye (600 m) sees a standing tank (2.5 × 0.6) at
900 m and a moving or firing one at 1,500 m or more, and an AT team's eye (400 m) sees a moving APC (2.0)
at 800 m and a moving IFV (2.2) at 880 m. So the first vehicle that moved (#401: a carrier meeting its
riders) was seen, and every gun on the road reaches. Kill log, old placement, main `f1f1bcc`, seeds 1–600: the first
kill is vehicle on vehicle in 558 matches; 16.7 soldiers a match die **inside their own start zone**
in the first 120 s; direct-fire kills in the first 300 s are made at a median 777 m. #494 and #495
(missile flight, launch warning) do not change it: 367 of the EDP tank's 469 deaths are to the ADC tank's gun.

**Measured**, the §9 command, seeds 1–600, both columns on main `f1f1bcc` (after #494, #495 and #500). On
`7d8dda0` only the wins, the hashes and the opening rows marked † were re-measured; the † rows are the same
there:

| Measure | boxes astride the road (before) | **boxes off the road (this PR)** |
| --- | --- | --- |
| wins ADC / EDP / draw | 245 / 355 / 0 (40.8 %) | **225 / 374 / 1 (37.6 % of decided)** |
| ADC wins per hundred seeds (1–100 … 501–600) | 47, 48, 29, 34, 45, 42 | 41, 35, 38, 41, 38, 32 |
| seed 1 | EDP on tickets at tick 21,400, hash `2d34e7f733b4c48b` | ADC by annihilation at 18,925, hash `8169b95b97755729` |
| † first kill of the match, median | 48 s | **119 s** |
| † matches with a kill before 60 s | 492 | **0** |
| † first kill is vehicle on vehicle | 558 | 1 |
| † MBT dead by 120 s, ADC / EDP (matches of 600) | 86 / 333 | **0 / 0** |
| MBT survival median, ADC / EDP | 972 s / 98 s | 1,010 s / 672 s |
| IFV survival median, ADC / EDP | 683 s / 224 s | 968 s / 560 s |
| APC survival median, ADC / EDP | 61 s / 53 s | 585 s / 604 s |
| † vehicles lost by 120 s, mean of 4, ADC / EDP | 1.09 / 2.35 | 0.09 / 0.35 |
| † men lost by 120 s, mean, ADC / EDP | 8.4 / 8.6 | **1.0 / 2.0** |
| men lost by 300 s, mean, ADC / EDP | 14.6 / 19.2 | 8.7 / 13.9 |
| soldiers killed inside their own start zone by 120 s, mean a match | 16.7 | 0.7 |
| men killed aboard a carrier, mean a match, ADC / EDP | 2.38 / 2.10 | 0.06 / 0.77 |
| share of kills made by vehicles, first 120 s / first 300 s | 55 % / 41 % | 24 % / 24 % |
| direct-fire kills in the first 300 s: range, median | 777 m | 599 m |
| rides (`Mount`s that boarded), ADC / EDP | 667 / 702 | 1,005 / 864 |
| village captured or neutralised in | 596 | 591 |
| village first captured by | EDP 411, ADC 185, never 4 | EDP 467, ADC 124, never 9 |
| largest share of a match's kills by one unit type of one side | 0.49 | 0.47 |
| ends by tickets / annihilation / time; median end | 540 / 52 / 8; 17:59 | 504 / 88 / 8; 18:08 |

(Men = soldiers that are not vehicles; since #500 that includes bailed-out crews. Survival = death tick, or
the match end for a vehicle that lives. "Inside their own start zone" = the victim stands at y ≤ 120 (ADC)
or y ≥ 904 (EDP).)

**Bounds (#492).** **Wins inside 40 / 60: not met.** On main `f1f1bcc` ADC wins 225 of the 599 decided
matches (37.6 %); 40 % of 599 is 240, so it is 15 wins short. On `7d8dda0` it wins 233 of 600 (38.8 %), 7
short. The village is taken in 591 of 600 and no squad has over 2/3
of a match's kills (0.47 at most): both pass. **Opening targets (#492): all met.** No MBT dead by 120 s (target: none in at least 90
matches of 100); first kill median 119 s (target: after 60 s); 1.0 / 2.0 men lost by 120 s (target: under
5 a side).

**Why the bound is missed, and why no placement fixes it.** The same two placements on 600 seeds on the
three mains this work saw (#500 crew bail-out and #505 path snapping merged while it ran):

| Main | boxes astride the road | boxes off the road (chosen placement) | difference |
| --- | --- | --- | --- |
| `29c9660` (before #500) | 268 / 332 (44.7 %) | 247 / 353 (41.2 %) | 21 wins |
| `f1f1bcc` (#500 in) | 245 / 355 (40.8 %) | 225 / 374 / 1 (37.6 %) | 20 wins |
| `7d8dda0` (#505 in; the main this branch is merged with) | 280 / 320 (46.7 %) | **233 / 367 (38.8 %)** | 47 wins |
| mean of the three | 44.1 % | 39.2 % | 29 wins (4.9 points) |

- **Leaving the road costs ADC 3 to 8 points, about 5 on average.** That is the shoot-out itself: ADC's
  tank won the duel down the road by design (`cannon_120` against the Kordan's front, #416) and the
  EDP tank was dead inside two minutes in 56–57 matches of 100, before the village fight began (the on-road "MBT dead by
  120 s" count, EDP, of 600: 341 on `29c9660`, 333 on `f1f1bcc`, 333 on `7d8dda0`, a † row). No
  placement gives that back, and none should.
- **Off the road ADC wins 37.6–41.2 %, and the newest main reads 38.8 %: 7 wins short of 240.** The on-road
  figure moves more between mains (40.8–46.7 %) than the off-road one (37.6–41.2 %): with the duel gone,
  less rides on one early exchange.
- **A sim change moves the split by as much as the bound's margin.** #500 read as −23 on-road wins and
  #505 as +35, each on the same 600 seeds; neither was a balance change. So a single 600-seed reading near
  40 % does not say on which side of the bound the battle is, and #506 should judge its lever on more than
  one main or on more seeds.
- **The boxes are not a lever for it.** On each main the placements at 200–220 m west sit in one band under
  the on-road figure: on `29c9660` 250, 247, 246 and 225 wins of 600 (mean 242, 40.3 %); on `f1f1bcc` 237,
  227, 225 and 208 (mean 224, 37.4 %). The chosen placement is second of four on the first and third on the
  second. One binomial standard deviation at 600 seeds is 12 wins, and near-identical placements differ by
  up to 29: picking whichever reads 240 on these seeds would be fitting noise.
- (Done: §9.8, which also corrects the 38.8 % to 36.6 % on 1,800 seeds.) **Lead ruling** (given on the `f1f1bcc` figures): merge the opening fix with the bound stated as not met;
  **#506** (`M5 Slice`) restores 40 / 60 with its own lever (the line-squad count of §9.1 and §9.5 is the
  known one). 37.6–38.8 % is above the 35 % floor #327 and #336 used.

**Tuning.** Distance = the box centre's offset from the road's x 512; the boxes are 64 m wide unless
marked. Each row is one placement; rows on different mains are not compared with each other.

| Placement (ADC box / EDP box) | Main, seeds | ADC wins | First kill, median | Men lost by 120 s, ADC / EDP |
| --- | --- | --- | --- | --- |
| astride the road (before) | `b1656bc`, 1–300 | 133 (44 %) | 48 s | 9.0 / 6.8 |
| 80 m west / 80 m east | `b1656bc`, 1–300 | 104 (35 %) | 71 s | 5.1 / 2.7 |
| 120 m west / 120 m east | `b1656bc`, 1–300 | 87 (29 %) | 61 s | 5.4 / 3.1 |
| 160 m west / 160 m east (#492's first proposal) | `b1656bc`, 1–300 | 92 (31 %) | 63 s | 6.2 / 2.8 |
| 200 m west / 200 m east | `b1656bc`, 1–300 | 118 (39 %) | 120 s | 2.5 / 2.4 |
| 240 m west / 240 m east | `b1656bc`, 1–300 | 112 (37 %) | 108 s | 2.3 / 2.9 |
| mirror: 80 m east / 80 m west | `b1656bc`, 1–300 | 73 (24 %) | 51 s | 8.0 / 5.1 |
| mirror: 120 m east / 120 m west | `b1656bc`, 1–300 | 66 (22 %) | 44 s | 7.6 / 5.1 |
| mirror: 160 m east / 160 m west | `b1656bc`, 1–300 | 74 (25 %) | 49 s | 7.1 / 6.9 |
| 180 m west / 200 m east | `0a02434`, 1–300 | 106 (35 %) | 73 s | 5.0 / 2.5 |
| 200 m west / 200 m east | `0a02434`, 1–300 | 122 (41 %) | 120 s | 2.4 / 2.0 |
| 220 m west / 200 m east | `0a02434`, 1–300 | 122 (41 %) | 113 s | 2.3 / 2.3 |
| 240 m west / 240 m east | `0a02434`, 1–300 | 123 (41 %) | 113 s | 2.3 / 2.6 |
| 200 m west / 120 m east | `0a02434`, 1–300 | 119 (40 %) | 117 s | 2.4 / 3.0 |
| 200 m west / 160 m east | `0a02434`, 1–300 | 114 (38 %) | 119 s | 2.5 / 1.8 |
| 200 m west / 240 m east | `0a02434`, 1–300 | 101 (34 %) | 120 s | 2.2 / 2.2 |
| 240 m west / 200 m east | `0a02434`, 1–300 | 108 (36 %) | 112 s | 2.3 / 2.5 |
| 260 m west / 200 m east | `0a02434`, 1–300 | 116 (39 %) | 110 s | 2.3 / 2.4 |
| 200 m west, the box 16 m further forward (y 76 / 116) / 200 m east | `0a02434`, 1–300 | 120 (40 %) | 125 s | 2.4 / 1.9 |
| 200 m west, both carriers in the front row / 200 m east | `0a02434`, 1–300 | 120 (40 %) | 120 s | 2.4 / 2.0 |
| 200 m west, both carriers in the east column / 200 m east | `0a02434`, 1–300 | 112 (37 %) | 120 s | 2.4 / 2.0 |
| 200 m west, both carriers in the west column / 200 m east | `0a02434`, 1–300 | 117 (39 %) | 107 s | 2.4 / 2.6 |
| astride the road (before) | `29c9660`, 1–600 | 268 (44.7 %) | 48 s | 7.6 / 7.4 |
| 200 m west / 200 m east | `29c9660`, 1–600 | 246 (41.0 %) | 118 s | 2.4 / 2.0 |
| 220 m west / 200 m east | `29c9660`, 1–600 | 250 (41.7 %) | 107 s | 2.3 / 2.3 |
| 240 m west / 240 m east | `29c9660`, 1–600 | 222 (37.0 %) | 109 s | 2.3 / 2.5 |
| 214 m west (x 264–332) / 178 m east, 40 m wide (x 670–710) | `29c9660`, 1–600 | 247 (41.2 %) | 119 s | 1.0 / 1.9 |
| 214 m west (x 264–332) / 200 m east (x 680–744) | `29c9660`, 1–600 | 225 (37.5 %) | 119 s | 2.4 / 2.0 |
| astride the road (before) | `f1f1bcc`, 1–600 | 245 (40.8 %) | 48 s | 8.4 / 8.6 |
| 200 m west / 200 m east | `f1f1bcc`, 1–600 | 208 (34.7 %) | 118 s | 2.5 / 2.1 |
| 220 m west / 200 m east | `f1f1bcc`, 1–600 | 237 (39.5 %) | 107 s | 2.5 / 2.4 |
| **214 m west (x 264–332) / 178 m east, 40 m wide (x 670–710): chosen** | `f1f1bcc`, 1–600 | **225 (37.6 %)** | 119 s | 1.0 / 2.0 |
| 214 m west (x 264–332) / 200 m east (x 680–744) | `f1f1bcc`, 1–600 | 227 (37.8 %) | 119 s | 2.5 / 2.0 |

What the table says:
- **ADC's box must be at least 200 m west.** Up to 180 m its carriers' routes to the farm stage points
  still run onto the road, and ADC loses 5–6 men in the first two minutes; from 200 m they do not.
- **EDP's distance does not matter in any steady way** (34–41 % from 120 to 240 m), and nor does the
  arrangement inside ADC's box (37–40 %). Differences of 20 wins in 300, or 25 in 600, between near-identical
  placements are what this battle does when one early path changes; they are not a lever (220 / 200 reads
  41.7 % on `29c9660` and 39.5 % on `f1f1bcc`; 200 / 200 reads 41.0 % and 34.7 %).
- **The chosen placement** is the 220 / 200 row with every vehicle moved clear of the infantry spawns: at
  220 / 200 the Bulwark started 26 m from ADC's engineers and the Lisan 10 m from EDP's sappers. Now every
  vehicle is at least 30 m from every other spawn (nearest: the Lisan, 32 m from the sappers), which made
  EDP's box 40 m wide. It also has the lowest early losses of any row. It was chosen on `29c9660`, before
  #500 merged, and kept: on `f1f1bcc` it is in the middle of the band, and nothing in the band meets the bound.

**Why the mirror keeps the shoot-out** (ADC east, EDP west; the three mirror rows of the tuning table,
main `b1656bc`, seeds 1–300: first kill at 44–51 s, a kill before 60 s in 289–299 matches of 300, 1.7–2.0
ADC vehicles lost by 120 s). It is the points, not a sight line between the
boxes: no map feature hides one placement and shows the other. Each commander's first target is its near
point (`opponent-ai.md` §5.2: the cheapest from the line squads' centroid): the **farm (206, 385), west of
the road, for ADC** and the **ridge (690, 720), east of it, for EDP**. A box on the far side of the road
from its side's first point sends its carriers and vehicles **across the road** to get there, inside
their own start zone, in the first minute. Mirror at 160 m, main `b1656bc`, seeds 1–3: ADC's Warden is killed with its
riders on the road at (536, 61), (519, 183) and (517, 183) by an EDP AT team standing on the road 821–896 m
away. So the rule in §4 is "the box is on the side of the point its side takes first", and a map or
scenario that moves the near points moves the boxes with them.

**The opening against §7's intent (infantry in cover first, vehicles in support).** Every figure in this
list is the chosen placement on main `f1f1bcc`, seeds 1–600, with the on-road figure of the same main in
brackets.
- *Infantry lead, vehicles follow:* yes. At 120 s the nearest line squad on foot is a median 240 m (ADC)
  and 319 m (EDP) from the village centre, the nearest MBT or IFV 328 m and 395 m; at 300 s 258 / 231 m
  against 328 / 283 m. The tanks stay in their boxes until the first squad reaches the stage line
  (`opponent-ai.md` §5.5) and nothing can see them there.
- *Riding is worth it:* yes. Rides rise from 667 / 702 to 1,005 / 864 in 600 matches, because the carriers
  live to make them; ADC loses 0.06 men a match aboard a carrier (2.38 before). Which squads ride is in
  `transport.md` §14.3 (ADC's squad 0 in every match).
- *Vehicles in support, not the main killers:* better. Vehicles make 24 % of the kills in the first 120 s
  (55 % before) and 24 % in the first 300 s (41 %); the tanks meet around the village after minute 5
  (MBT survival medians 1,010 s and 672 s).
- *First shots at the hedge lines around minute 4–6:* **not yet.** The first kill comes at 2:00, not 4:00,
  and it is usually still a shot down the road: the first kill's range is a median 726 m (the 599 m in
  the table is every direct-fire kill of the first 300 s), and in 461 matches of 600 the
  victim is on or beside the road in or just north of ADC's start zone (ADC's AT team in 281 matches and
  its recon team in 138, crossing the road westward; the shooter is most often an EDP vehicle). EDP's
  Drovna is lost by
  120 s in 168 matches, 167 of them to ADC's AT team. The cause is on EDP's side of the plan: its stage point for the ridge
  (`opponent-ai.md` §5.3, from the centroid (407, 949)) is (534, 846) with no flank draw and (490, 734)
  with the +flank draw, both on the road. The vehicle boxes cannot fix that; **#499** (`Post-slice`) has
  the numbers and three candidate levers.

**Hashes.** Only the two reference runs that load `scenario_slice.json` move (the scenario is no part of
the data content hash; `docs/determinism-runs.md`, both at seed 1 on main `7d8dda0`): **slice**
`f468d0f7caa692a5` → `0ff5e2706e6d6d34` (on `f1f1bcc`: `2d34e7f733b4c48b` → `8169b95b97755729`), **breach**
`7913bc7d07341749` → `5a926b3976f15217` on both mains (it still
prints `breach dropped 0 placed 1 blasts 1 gaps 1 cells 3`). T-SLICE-1 … 3 and the rest of the sim's
tests pass unchanged on the new data (§10).

Scratch recipe: `D:\Contention\tools\scratch\design-492\` (`soak.py NAME SEEDS idx:x,y …` builds a placement, runs it
and prints `summ.py`'s table; `sweep1.py` … `sweep3.py` the rows above; `early.py` who kills whom and where
by 120 s; `trace.py` kills and vehicle positions per seed; `geom.py` first targets, stage points and ride
pairings of a scenario file; `old_29c9660\` and `old_f1f1bcc\` the earlier mains' runs; `build\simcli.exe` = main `7d8dda0` with the `VSTAT=1` kill and position log,
which prints nothing and changes nothing unless set).

### 9.8 The win bound restored: EDP's fourth rifle squad becomes an MG team (#506), main `7d8dda0`
**Decision (lead ruling on these numbers):** EDP's rifle squad at (120, 964), force 13, becomes a third
`edp_mg_team` in the same place and at the same position in the file. One value of
`scenario_slice.json`; no rule, unit or weapon changes; every squad keeps its index. ADC wins **48.1 %** of
decided AI vs AI matches on 1,800 seeds (36.6 % before), and #492's opening is unchanged. **Fun first:** it
is a balance fix, chosen because it is the smallest change that puts the battle inside the bound with
room to spare; it is not a claim about either army's real establishment.

Everything in this section is the §9 command on the sim of main `7d8dda0`, with #501's vehicle boxes.
(The branch is merged with main `dea34d0`, which adds #513 and #515 to the sim: seeds 1, 601 and 1,201
give the same final hashes there as on `7d8dda0`, with the base data and with this PR's.) Seeds come in three disjoint sets,
**A** 1–600, **B** 601–1,200, **C** 1,201–1,800; "1,200 seeds" means A and B. One binomial standard
deviation is 12 wins (2.0 points) on 600 seeds, 17 wins (1.4 points) on 1,200 and 21 wins (1.2 points) on
1,800.

**Where the slice stood: 36.6 %, not 38.8 %.** §9.7's 233 / 367 is set A. The same data on B and C:

| Seeds | ADC / EDP / draw | ADC of decided |
| --- | --- | --- |
| A, 1–600 | 233 / 367 / 0 | 38.8 % |
| B, 601–1,200 | 203 / 397 / 0 | 33.8 % |
| C, 1,201–1,800 | 223 / 377 / 0 | 37.2 % |
| all 1,800 | **659 / 1,141 / 0** | **36.6 %** |

So the battle was 61 wins in 1,800 short of 40 % (720 of 1,800), not 7 in 600: set A is the kindest of the three.

**Step 1, the ablation: crew bail-out (#500) is not what moved the split.** `vehicle_damage.crew_units`
set to `{}` in a data copy: the bail-out still makes its random draws (`vehicles.md` §8.6 step 1), so the
random stream is the same, but no crew squad is created. That is #500 switched off on one main:

| Seeds | crews as built | crews off | difference |
| --- | --- | --- | --- |
| A | 233 / 367 | 260 / 340 | +27 |
| B | 203 / 397 | 200 / 400 | −3 |
| A and B | 436 / 764 (36.3 %) | 460 / 740 (38.3 %) | +24 |

+24 wins in 1,200 is one standard deviation of the difference between two 1,200-seed readings (24 wins),
and the two sets disagree on its sign. **No crew effect is established**; if there is one it is under 2
points. #506's issue text read #500 as −4 points from a comparison between two mains on set A; §9.7 already
showed that such a comparison moves by more than that with no balance change at all. What the runs say
about crews (crews as built, 1,800 seeds): EDP loses more vehicles than ADC (3.01 against 2.30 a match), so
it gets more crew squads, and loses 4.64 crewmen a match against ADC's 3.08; crews are 8.2 % and 5.8 % of
the men each side loses. The commander never orders them (`opponent-ai.md` §5.1: job `Idle`). So what took ADC out of the bound is §9.7's finding and nothing
newer: the tank duel down the road is gone, and with it the matches ADC won by killing EDP's tank in the
first two minutes.

**Step 2, the levers.** Each row is the base data with one change, 1,200 seeds (A and B; "draw" where there
is one). Positions are spawn points; "force n" is the index in §4.

| Change | A: ADC wins of 600 | B | ADC / EDP / draw of 1,200 | ADC of decided | First kill, median; men lost by 120 s, ADC / EDP |
| --- | --- | --- | --- | --- | --- |
| none (base) | 233 | 203 | 436 / 764 / 0 | 36.3 % | 119 s; 0.9 / 1.9 |
| EDP without its second MG team (760, 990) | 211 | 223 | 434 / 766 / 0 | 36.2 % | 120 s; 1.1 / 2.0 |
| EDP without its second AT team (600, 1000) | 206 | 217 | 423 / 777 / 0 | 35.2 % | 120 s; 1.1 / 1.8 |
| EDP without both | 246 | 229 | 475 / 725 / 0 | 39.6 % | 119 s; 1.0 / 1.8 |
| ADC's four rifle squads start 50 m further forward (y 110) | 229 | 220 | 449 / 750 / 1 | 37.4 % | 118 s; 1.4 / 1.9 |
| ADC with a fifth rifle squad at (512, 60), after its MBT in the file | 247 | 242 | 489 / 711 / 0 | 40.8 % | 128 s; 1.0 / 1.5 |
| ADC with a second Bulwark at (298, 80), after its MBT in the file | 245 | 243 | 488 / 711 / 1 | 40.7 % | 120 s; 1.0 / 2.0 |
| EDP without the rifle squad at (120, 964), force 13 | 306 | 299 | 605 / 595 / 0 | 50.4 % | 119 s; 0.8 / 2.2 |
| EDP without the rifle squad at (420, 940), force 15 | 301 | 295 | 596 / 604 / 0 | 49.7 % | 121 s; 1.7 / 1.7 |
| EDP without the rifle squad at (640, 964), force 16 | 272 | 268 | 540 / 659 / 1 | 45.0 % | 84 s; 1.8 / 4.2 |
| **force 13 an MG team instead of a rifle squad: chosen** | **280** | **288** | **568 / 631 / 1** | **47.4 %** | 119 s; 0.9 / 2.3 |
| force 15 an MG team instead | 216 | 229 | 445 / 755 / 0 | 37.1 % | 121 s; 1.5 / 2.0 |
| force 16 an MG team instead | 270 | 259 | 529 / 670 / 1 | 44.1 % | 83 s; 1.8 / 4.8 |

(The rifle squad at (300, 964), force 14, was not tried. No row has a kill before 60 s in more than 1
match of 1,200 or an MBT dead by 120 s in more than 2.)

What the table says:
- **The rifle-squad count is still the lever, and nothing else tried is.** One EDP rifle squad fewer
  reads 45–50 % whichever of the three goes. EDP's extra teams are worth nothing singly (36.2 %, 35.2 %)
  and 3 points together; 50 m of head start is worth nothing (37.4 %).
- **Adding to ADC reaches 40 % with no margin.** A fifth rifle squad (40.8 %) and a second carrier
  (40.7 %) are each 9 or 8 wins in 1,200 above the bound, half a standard deviation: the next sim PR
  could put either back under it (§9.7: a sim change moves a 600-seed reading by 3 to 6 points). They
  also cost 105 or 220 points on the dearer side.
- **What replaces the squad matters by where it stands.** An MG team at (120, 964) or (640, 964) gives
  EDP back 1 to 3 points of the squad it replaces; at (420, 940), beside the road, it gives back all 12
  (37.1 % against 49.7 %). Not explained: an MG team that starts 92 m from the road is worth a rifle
  squad to EDP in this battle, and the far ones are not. It is a reason to keep the far-west position.
- **Force 16's rows change the opening** (first kill at 83–84 s, EDP losing 4.2–4.8 men by 120 s): that
  squad is the EDP rifle squad that rides most often (`transport.md` §14.3), and without it EDP's plan and stage
  points move. Inside #492's targets, but worse, so not chosen.
- **Why the swap and not the drop** (lead ruling): 47 % is enough; EDP keeps 15 squads against 13, so its
  "mass" still reads on the map; and the force list keeps its length and every index (the `breach` run,
  T-SLICE-1 and `transport.md` §14.3 name squads by index).

**The chosen data, measured** on all three sets, beside the base on the same seeds:

| Measure | base (six line squads a side) | **force 13 an MG team (this PR)** |
| --- | --- | --- |
| wins ADC / EDP / draw, A | 233 / 367 / 0 (38.8 %) | **280 / 319 / 1 (46.7 %)** |
| wins, B | 203 / 397 / 0 (33.8 %) | **288 / 312 / 0 (48.0 %)** |
| wins, C | 223 / 377 / 0 (37.2 %) | **296 / 303 / 1 (49.4 %)** |
| wins, all 1,800 | 659 / 1,141 / 0 (36.6 %) | **864 / 934 / 2 (48.1 % of decided)** |
| ADC wins per hundred seeds, lowest to highest | 27 to 45 | 40 to 57 |
| seed 1 | EDP on tickets at tick 21,320, hash `0ff5e2706e6d6d34` | ADC by annihilation at 19,126, hash `916c3a063d34960c` |
| first kill of the match, median | 119 s | 119 s |
| matches with a kill before 60 s | 0 | 0 |
| MBT dead by 120 s, ADC / EDP (matches of 1,800) | 0 / 0 | 0 / 0 |
| men lost by 120 s, mean, ADC / EDP | 1.0 / 1.9 | 0.9 / 2.2 |
| vehicles lost by 120 s, mean of 4, ADC / EDP | 0.09 / 0.34 | 0.09 / 0.27 |
| men lost by 300 s, mean, ADC / EDP | 8.6 / 13.2 | 7.8 / 14.0 |
| MBT survival median, ADC / EDP | 1,006 s / 657 s | 978 s / 628 s |
| share of kills made by vehicles, first 120 s / first 300 s | 24 % / 23 % | 23 % / 18 % |
| rides (`Mount`s that boarded), ADC / EDP | 2,971 / 2,553 | 2,663 / 2,136 |
| village captured or neutralised in | 1,780 | 1,787 |
| village first captured by | EDP 1,433, ADC 347, never 20 | EDP 1,157, ADC 630, never 13 |
| first village taker wins | ADC 333 / 347 (96 %), EDP 1,118 / 1,433 (78 %) | ADC 594 / 630 (94 %), EDP 893 / 1,157 (77 %) |
| first village capture, median | ADC 535 s, EDP 507 s | ADC 527 s, EDP 487 s |
| largest share of a match's kills by one unit type of one side | 0.50 | 0.54 |
| ends by tickets / annihilation / time; median end | 1,533 / 235 / 32; 18:08 | 1,569 / 205 / 26; 17:34 |

(Men, survival and "village first captured" as defined under §9.7's table.)

**Bounds (#506).**
- **Wins inside 40 / 60: met, with margin.** 864 of 1,798 decided (48.1 %); 40 % of 1,798 is 719.2, so the
  bound is 720 wins and ADC is 144 wins above it (48.1 % against 40 %: 8.1 points of decided matches), and EDP's 51.9 % is as far under 60 %. The lowest of the three 600-seed
  sets is 46.7 % (280 of 599 decided, 40 above 240, over three standard deviations of a 600-seed
  reading). A sim change that moves a 600-seed reading by 6 points (§9.7) leaves it inside.
- **Village taken in most matches:** 1,787 of 1,800. **No squad over 2/3 of a match's kills:** 0.54 at
  most, by unit type, which is at least any one squad's share.
- **#492's opening kept:** no MBT dead by 120 s in any of the 18 hundreds (target: none in at least 90
  matches of 100); first kill median 119 s (target: after 60 s; 116–131 s across the hundreds); 0.9 / 2.2
  men lost by 120 s (target: under 5 a side).

**Why it works: the village race again.** Whoever takes the village first wins about nine times in ten
for ADC and three in four for EDP, with either force list. With five EDP line squads ADC is first to
capture the village in 630 matches of 1,800 instead of 347, and that is the whole change: 283 more first
captures at 94 % against 77 % lost. EDP's own first capture comes no later (487 s against 507 s): it
arrives as fast, with eight fewer riflemen. Its MG team from (120, 964) is at a median (517, 837) by
300 s, on the road north of the ridge, as the squad it replaced was (511, 809).

**What the player meets.** EDP now has three MG teams (two from #1010, §9.12, three again since #1015, §9.13):
one more gun pinning the
fields north of the
village, eight fewer men to clear houses with. Against §7: the fight for the village (minutes 5–15) leans
a little more on suppression and a little less on numbers, which is what §7 asks the player to feel.
EDP's riflemen "through wood_nw toward the farm" (§7) were already rare: EDP captures the farm in 49
matches of 1,200 before and 34 after.

**Hashes.** `scenario_slice.json` is no part of the data content hash, so only the two reference runs that
load it move (`docs/determinism-runs.md`; both at seed 1, sim of main `7d8dda0`): **slice**
`0ff5e2706e6d6d34` → `916c3a063d34960c`; **breach** `5a926b3976f15217` → `2462fab691ccc82c` (it still
prints `breach dropped 0 placed 1 blasts 1 gaps 1 cells 3`). **Tests:** T-SLICE-1 names force 13's unit
and EDP's 63 soldiers as literals, so those two checks change with the data (58 soldiers,
`edp_mg_team`; a lead-approved edit in the sim lane's file, #519 derives them from the scenario); the
rest of `ctest` passes unchanged.

**Not done here.** The first kill is still a long shot down the road at 2:00 (#499, `Post-slice`). The
standing question from §9.5 stays open in a new form: the slice is balanced by how many rifle squads EDP
brings, not by anything ADC's dearer units do, so a change to the village race (the AI's staging, a
second map) needs this measured again on at least 1,200 seeds.

Scratch recipe: `D:\Contention\tools\scratch\design-506\` (`soak.py NAME SEEDS [edit …]` builds a data variant
(`j=` a JSON value, `drop=` / `add=` / `u=` a force, `n:x,y` a move), runs it and stores `runs_*.json`;
`sweep1.py` … `sweep3.py` the rows above; `open.py` the opening bounds per variant; `crew.py` crew
figures; `sq.py` where a squad goes and who takes which point; `riders.py` who rides; `summ.py` in
`design-492` the full table). The simcli is `design-492\build\simcli.exe` (main `7d8dda0` with the
`VSTAT=1` kill and position log, which prints nothing and changes nothing unless set).

### 9.9 Mortars against tanks (#530), main `a8c5b09`
On §9.8's data mortars were the second killer of tanks: 397 of 1,164 dead MBTs (34.1 %) on seeds 1–1,200
(main `bdc6a75`), and ADC's guided bomb killed the Kordan on every roof hit (260 of 260). #530 writes the
intended rule (`vehicles.md` §11: a mortar shakes and sometimes cripples a tank, and kills an APC or IFV)
and changes two things in data: every MBT's `armour_top` + 2 (the Ardent and Kordan 2 → 4), and
`mortar_120_guided` becomes the plain 120 mm bomb with a seeker (`he_pen` 6 → 4, `damage` 9 → 8).
`scenario_slice.json` is unchanged. Measured with the §9 command on main `a8c5b09` (the first with #97,
chassis from data), sets A (seeds 1–600) and B (601–1,200), before (main's data) and after on the same
binary; the full table, what mortars still do to tanks, and all 14 hashes are in `vehicles.md` §11.5, the
one-lever ablations in `docs/research/36-indirect-fire-against-armour.md` §4.

| Measure | before | **after** |
| --- | --- | --- |
| wins ADC / EDP / draw, A | 278 / 321 / 1 (46.4 %) | **276 / 323 / 1 (46.1 %)** |
| wins, B | 269 / 331 / 0 (44.8 %) | **264 / 335 / 1 (44.1 %)** |
| wins, A + B | 547 / 652 / 1 (45.6 % of decided) | **540 / 658 / 2 (45.1 % of decided)** |
| MBTs dead of 2,400 | 1,128 | 959 |
| of them by mortars | 401 (35.5 %) | 88 (9.2 %) |
| MBT survival, median | 878 s | 958 s |
| ends by tickets / annihilation / time; median end | 1,051 / 138 / 11; 17:36 | 1,054 / 135 / 11; 17:36 |
| seed 1 | EDP on tickets at 21,120, `1534bcb917bb80c9` | EDP on tickets at 21,120, `41541b8c5c849905` |

**Bounds.** Wins inside 40 / 60: ADC 540 of 1,198 decided, 60 above the 480 the bound needs; the 7 wins
fewer than before are inside one standard deviation of a 1,200-seed reading (17). The village race still
decides matches (§9.8); who kills the tanks does not. Sets A and B are §9.8's first two sets. **#97 moved
the base:** on `544c5bc` (before #97) the same sets gave 568 / 631 / 1 (47.4 %), §9.8's figures, and
553 / 646 / 1 (46.1 %) with this data; so #97 costs ADC about 2 points and #530 under 1. §9.8's opening
bounds (first 120 s) were not re-measured: the change touches only roof hits on vehicles, and the earliest
mortar kill of an MBT in the 1,200 matches is at 122 s before and 200 s after.

### 9.10 Where the split stands after #97, #98, #161 and #162, and the plan that loses (#539), mains `8e51610` and `abd91c0`
**Decision (lead ruling): no data change.** #539 asked for a lever to bring ADC back to 46–50 % after the
share fell to 42.3 % with #98. Before one was chosen, #161 (tight-cell path cost and the map 01 gateways,
`vehicles.md` §9.3 and §9.9) merged, and the slice reads **48.2 %** on 1,800 seeds. The lead's rule for
this issue: no new lever unless the split is outside 44–52 % once #547 and #162 (vehicles never enter a
blocked cell) have merged. **That measurement (main `abd91c0`, with #547 and #162): 50.5 %, inside the
band, so no lever** (lead ruling; "After #560" below). This section also records the lever study, because
it found where ADC loses: **one of the three opening plans**. The flank-draw rule the study suggested is
measured under "After #560" and filed as #571 (Post-slice).

Builds named in this section, all with the §9 command and `scenario_slice.json` as §9.8 left it. Seeds:
**A** 1–600, **B** 601–1,200, **C** 1,201–1,800. One standard deviation is 12 wins on 600 seeds, 17 on
1,200, 21 on 1,800.
- **`04e62e6`**: main with #97 and #530, before #98.
- **the #98 build**: PR #540's head `57c890c` (the cornering cap) with `04e62e6`'s data and that PR's
  `mobility.csv` column. The lead's figure for main `e85ea6c` (#98 merged) on sets A and B is the same
  42.3 %. On this build wheeled vehicles sometimes drive through hedge cells (#547: found here; no case on
  `04e62e6`, set A), so its rows are a study, not a reference.
- **`8e51610`**: main with #98 and #161.
- **`abd91c0`**: main with #547 and #162 (PR #560: vehicles never step into a cell they cannot pass,
  rules V2–V5 of `vehicles.md` §9.4–9.7, and no 7.4 / 6.6 m/s cap on a vehicle's final leg).

**Where it stands.**

| Build | A: ADC / EDP / draw | B | C | all | ADC of decided |
| --- | --- | --- | --- | --- | --- |
| `04e62e6` | 276 / 323 / 1 | 264 / 335 / 1 | – | 540 / 658 / 2 | 45.1 % (1,200 seeds) |
| the #98 build | 265 / 335 / 0 | 243 / 357 / 0 | – | 508 / 692 / 0 | 42.3 % (1,200 seeds) |
| `8e51610` | 301 / 299 / 0 | 278 / 322 / 0 | 289 / 311 / 0 | 868 / 932 / 0 | 48.2 % (1,800 seeds; sets 50.2, 46.3, 48.2 %) |
| **`abd91c0`** | **318 / 282 / 0** | **307 / 293 / 0** | **284 / 315 / 1** | **909 / 890 / 1** | **50.5 %** (1,800 seeds; sets 53.0, 51.2, 47.4 %) |

On `8e51610`, 1,800 seeds: wins inside 40 / 60 with 148 to spare (40 % of 1,800 is 720). #492's opening
holds: first kill at a median 137 s (122–140 s across the 18 hundreds; no match has a kill before 60 s),
no MBT dead by 120 s in any match, 0.8 / 1.5 men lost by 120 s (ADC / EDP). The village is captured or
neutralised in 1,788 matches; no unit type makes more than 0.51 of a match's kills. First to capture the
village: ADC 572 (it then wins 545, 95 %), EDP 1,216 (wins 903, 74 %), nobody 12. Ends: 1,584 on tickets,
189 by annihilation, 27 on time; median 17:34. Rides: 2,690 / 2,190.

**The finding: the +flank farm plan.** Each commander's first plan draws one of three stage lines
(`opponent-ai.md` §5.3: flank −0.7, 0 or +0.7, a third each). For ADC's first target, the farm, from the
line squads' centroid (510, 70), the stage points are (237, 187), (345, 241) and (402, 347). The draw
shows in who rides (`transport.md` §12: a squad rides only if its stage goal is 200 m or more away): with
**+flank** the Bulwark carries the engineers (squad 4), with **0** rifle squad 1, with **−flank** neither
(squad 0 rides in every match). Matches split by that mark:

| ADC's draw | `04e62e6`, A + B | the #98 build, A + B | **`8e51610`, A + B + C** |
| --- | --- | --- | --- |
| −flank, stage (237, 187) | 193 of 390 (49.5 %) | 182 of 390 (46.7 %) | **310 of 588 (52.7 %)** |
| 0, stage (345, 241) | 204 of 385 (53.0 %) | 212 of 387 (54.8 %) | **364 of 576 (63.2 %)** |
| **+flank, stage (402, 347)** | 143 of 423 (33.8 %) | 114 of 423 (27.0 %) | **194 of 636 (30.5 %)** |
| Bulwark dead by 300 s, +flank matches | 134 of 423, median 121 s | 200 of 423, median 137 s | **345 of 636, median 139 s** |
| Bulwark dead by 300 s, the other matches | 0 of 777 | 0 of 777 | 0 of 1,164 |

(ADC wins of decided matches. The draw is per seed, so the same seeds are in the same row on every build.)

- **ADC wins about 30 % of the matches that draw +flank and 53–63 % of the others**, on every build, and
  before #97 as well (§9.8's data on main `7d8dda0`, set A: 73 of 211 against 207 of 388). If the +flank
  matches went as the −flank ones do, ADC would win about 56 % of all matches on `8e51610`.
- **The same holds for EDP's own draw.** With its +flank the Sevrin and the Drovna carry squads 16 and 17
  to a stage point at (493, 755), about 20 m west of the main road. On `8e51610` ADC wins 391 of those 601 matches
  (65.1 %) and 477 of the other 1,199 (39.8 %). For both sides the +flank stage point is the one nearest
  the village and the road.
- **The Bulwark at the road gap is the visible part.** With +flank it sets the engineers down at a median
  (389, 290), 10 m south of the y 300 hedge, and its own goal is then the stage point 58 m away on the
  other side. A hedge is impassable on wheels (`features.csv`), and the 30 m gap at the main road is that
  hedge line's only wheeled crossing (`maps.md`), so it drives 110 m east and turns north through the gap.
  On `8e51610` it is dead by 300 s in 345 of the 636 +flank matches (median 139 s; 186 of them inside
  x 490–534, y 300–360; killed by the Kordan 158 times, an AT team 144, the Drovna 43) and in none of the
  other 1,164. #98 made it worse (134 → 200 of 423 on the same seeds): the turn through the gap is now
  taken slowly.

**The ablation: saving the Bulwark does not win those matches.** A gateway through `hedge_s_west` on the
#98 build, sets A and B, split by ADC's draw:

| Map | ADC / EDP / draw of 1,200 | ADC of decided | +flank | 0 | −flank | Bulwark dead by 300 s, +flank |
| --- | --- | --- | --- | --- | --- | --- |
| as shipped | 508 / 692 / 0 | 42.3 % | 114 of 423 (27.0 %) | 212 of 387 (54.8 %) | 182 of 390 (46.7 %) | 200 of 423 |
| hedge open at x 386–396 (beside the drop-off) | 461 / 738 / 1 | 38.4 % | 122 of 422 (28.9 %) | 184 of 387 (47.5 %) | 155 of 390 (39.7 %) | 0 |
| the same as a `track` gateway, (391, 294) to (391, 306), `half_width_cells` 1 | 463 / 736 / 1 | 38.6 % | 124 of 422 (29.4 %) | 177 of 387 (45.7 %) | 162 of 390 (41.5 %) | 0 |
| hedge open at x 336–346 | 514 / 686 / 0 | 42.8 % | 126 of 423 (29.8 %) | 216 of 387 (55.8 %) | 172 of 390 (44.1 %) | 0 |

With any of the three the Bulwark survives the opening in every match, and ADC still wins 29–30 % of the
+flank matches. A gateway beside the drop-off costs ADC 4 points overall, in the other two draws. So the
dead Bulwark is a symptom of the +flank plan and not its cause, which agrees with §9.8 (a second Bulwark
is worth at most 4 points). **No gateway is added.** Why the +flank plan loses is not established; what
is known is where it puts the group: six stage goals 40 m apart on a line through (402, 347), from
(384, 249) to (421, 445). Four of the six are north of the y 300 hedge, in front of ADC's firing line and
not behind it, and the last is about 57 m from the nearest village house.

**Levers tried and what they did.** One change each to `04e62e6`'s data, sets A and B unless marked;
base 540 / 658 / 2 (45.1 %); set A alone 276 / 323 / 1.

| Change | ADC / EDP / draw | ADC of decided | Note |
| --- | --- | --- | --- |
| AI riding off (`ride_max_m` 0), set A | 294 / 306 / 0 | 49.0 % | +18 wins, 1.5 standard deviations; on the #98 build 264 against 265 |
| `ride_min_m` 150 (more rides), set A | 274 / 326 / 0 | 45.7 % | no effect |
| engineers and rifle squad 1 swap places (squad 1 rides in two draws of three), set A | 275 / 325 / 0 | 45.8 % | no effect; on the #98 build 280 against 265 |
| `flank` 0.35 | 524 / 676 / 0 | 43.7 % | no effect |
| `flank` 0 (every plan straight) | 670 / 529 / 1 | 55.9 % | +11 points; first kill at 156 s |
| ADC squads 2, 3 and recon 5 start 140–260 m further west (480, 60), (560, 60), (460, 90) | 333 / 867 / 0 | 27.8 % | −17 points; ADC first to capture the village in 115 matches (383 in the base) |
| ADC squads 2 and 3 start further east (680, 60), (900, 60): the first target becomes the village | 463 / 514 / 223 | 47.4 % | 223 draws; first kill at 65 s |
| the same with recon 5 at (800, 90) | 445 / 541 / 214 | 45.1 % | 214 draws; first kill at 65 s |
| EDP's scouts (18) start in the east (820, 930) | 478 / 722 / 0 | 39.8 % | −5 points |
| EDP's rifle squad 14 starts at (560, 964) | 548 / 651 / 1 | 45.7 % | no effect (sets: 291, 257) |
| ADC with a second Bulwark at (298, 80), last in the file | 564 / 636 / 0 | 47.0 % | +2 points (§9.8: +4) |

- **Ride timing and who rides are not levers** (the three rows at the top), on either build. #539's first
  guess, that slower wheeled carriers cost ADC the opening race, is not what happened: riders leave their
  carriers within one 10 s sample of each other before and after #98 (ADC squad 0 at 100 s on both builds,
  EDP squad 16 at 80 s and 90 s; set A).
- **Where ADC's line squads start is a strong lever, and in one direction it breaks the battle.** Bunched
  toward the farm, ADC takes the farm as fast (290 s against 284 s, set A) and reaches the village late;
  spread a little further east, its first target is the village, the first kill comes at 65 s and nearly
  one match in five ends in a draw. The shipped spread sits between the two. Not a lever to tune by 3 points.
- **`flank` is a lever only at 0**, where the +flank plan never happens. It would take away the AI's one
  source of variety between matches (`opponent-ai.md` §5.3), so it is not proposed as data.
- If a lever is needed after #547 and #162, the candidates are the second Bulwark (+2 to +4 points, known
  size) or a rule for the flank draw (below), not ride timing, a gateway or a placement.

**After #560 (main `abd91c0`, seeds 1–1,800; ADC wins of decided matches).** Measured on the scratch
build of that main with the `VSTAT=1` log (seed 1 gives main's hash `db5456d39d31eb43`).
- **The split: ADC 909 / EDP 890 / draw 1, 50.5 %** (sets 53.0, 51.2, 47.4 %): inside 44–52 %. **Decision
  (lead ruling): no lever; #539 is closed.** Against `8e51610` (48.2 %) that is +41 wins on the same seeds,
  2 standard deviations. The sim lane's figure for seeds 1–1,200 (PR #560: 625 of 1,200, 52.1 %) is the
  same: sets A and B here are 318 and 307.
- **#492's opening targets still hold:** no MBT dead by 120 s in any match (target: none in at least 90 of
  100); first kill at a median 113 s (137 s on `8e51610`; target: after 60 s; no match has a kill before
  60 s); men lost by 120 s 0.9 / 2.2, ADC / EDP (target: under 5 a side). No unit type makes more than 0.50
  of a match's kills. The village is captured or neutralised in 1,785 matches; first to capture it: ADC
  662 (it then wins 634), EDP 1,123 (wins 858), nobody 15. Ends: 1,593 on tickets, 181 by annihilation,
  26 on time; median 17:39.
- **The +flank plan still loses, by less.** By each side's own first draw (code f; ADC's +0.7 is the
  (402, 347) stage of the table above, EDP's +0.7 the (493, 755) one), own wins of decided matches:

  | Draw | ADC, `8e51610` | **ADC, `abd91c0`** | EDP, `8e51610` | **EDP, `abd91c0`** |
  | --- | --- | --- | --- | --- |
  | −0.7 | 310 of 588 (52.7 %) | **284 of 588 (48.3 %)** | – | **353 of 595 (59.3 %)** |
  | 0 | 364 of 576 (63.2 %) | **371 of 575 (64.5 %)** | – | **337 of 603 (55.9 %)** |
  | +0.7 | 194 of 636 (30.5 %) | **254 of 636 (39.9 %)** | 210 of 601 (34.9 %) | **200 of 601 (33.3 %)** |
  | spread, best − worst | 32.7 points | **24.6 points** | – | **26.0 points** |

  (EDP's −0.7 and 0 were one "other" row on `8e51610`: EDP 722 of 1,199. The draw is read from the rng
  value of the first plan, which is the same on every build; for ADC it matches the rider mark above in
  all 1,800 matches.) The Bulwark still dies by 300 s in 337 of the 636 ADC +flank matches (median 115 s,
  292 of them at the main-road gap; killed by an AT team 256 times, the Kordan 79, the Drovna 2) and in
  none of the others.
- **The flank-draw rule, measured (a scratch prototype, not built).** Rule: of the two flanks only the one
  whose stage point is farther from the nearest other point not owned by the commander's side is drawn;
  x < 0.5 goes straight, else that flank (still one rng draw). On map 01 it keeps ADC's (237, 187) and
  EDP's (655, 917) for the first plans. Same seeds:

  | | without the rule | with the rule |
  | --- | --- | --- |
  | ADC / EDP / draw, seeds 1–1,800 | 909 / 890 / 1 (50.5 %) | 816 / 984 / 0 (45.3 %) |
  | sets 1–600 / 601–1,200 / 1,201–1,800 | 53.0 / 51.2 / 47.4 % | 46.3 / 43.8 / 45.8 % |
  | ADC own wins by draw | −0.7: 48.3 %, 0: 64.5 %, +0.7: 39.9 % | −0.7: 351 of 914 (38.4 %), 0: 465 of 886 (52.5 %) |
  | EDP own wins by draw | −0.7: 59.3 %, 0: 55.9 %, +0.7: 33.3 % | −0.7: 550 of 919 (59.8 %), 0: 434 of 881 (49.3 %) |
  | own-draw spread, ADC / EDP | 24.6 / 26.0 points | 14.1 / 10.5 points |

  It takes away each side's worst plan and roughly halves the spread, but **it does not fix ADC's flank:
  the one it keeps, (237, 187), still wins about 39 %**. The matches are the old draw pairs reweighted
  (ADC −0.7 against EDP −0.7: 38.5 % without the rule, 40.0 % with it). ADC loses 5 points pooled because
  EDP also loses its worst plan, which was ADC's best matchup (ADC 0 against EDP +0.7: 156 of 188, 83 %).
  No data lever does the same (`flank` 0 takes away the AI's only variety; `flank` 0.35 did nothing, above).
  **Decision (lead ruling): filed as #571, `role:sim`, Post-slice, not ready to start**; the PO's playtest
  decides whether it is worth building. If it is built, the slice will need a re-centre (45.3 % is
  inside the band, near its bottom).

**For the sim, if the +flank plan still loses after #547 and #162 (written before the measurement above;
now #571).**
The rule would go in `opponent-ai.md` §5.3: of the two flank directions, only the one whose stage point is
farther from the nearest other point not owned by the commander's side is drawn (half the plans flank that
way, half go straight). On map 01 that keeps ADC's (237, 187) and EDP's (655, 917) and drops (402, 347)
and (493, 755). It changes the draw for every plan in every battle, so it needs its own measurement on at
least 1,200 seeds; the lead files it.

Scratch recipe: `D:\Contention\tools\scratch\design-539\` (`soak.py NAME a-b [edit …]` with `TAG` = `main`
(`04e62e6`), `p540` (the #98 build), `m161` (`8e51610`), `abd` (`abd91c0`) or `abdF` (`abd91c0` with the flank-draw rule;
`FLANKRULE=0` turns it off, `FLANKLOG=1` prints each draw): §9.8's edits plus `g=` a hedge opening and
`t=` a track gateway; 16 processes at below-normal priority; `figs.py` every table above; `xtab.py` and
`bycase.py` wins by who rode; `vdeath.py` where vehicles die; `ride.py` ride timing; `figs2.py`, `byplan.py`, `draws.py` and `pairs.py` the "After #560" tables). Each `build_TAG`
is that sim with the `VSTAT=1` kill and position log, which prints nothing and changes nothing unless set.

### 9.11 The re-tune after the M5 combat batch (#873), main `03f2de2`
The M5 combat changes each moved the split and were each judged alone: fire at men (#816, `combat.md` §3.6),
tight formations (#821), walk 2.2 m/s and the under-fire scramble (#822, #823), map 01 cover (#828), react,
bound, screen and casualties (#836–#839, `drills.md`) and destruction v2 (#848–#851). This is the first measure
of all of them together. Stock `simcli` of main `03f2de2` (`--scenario slice --ai 0,1 --ticks 36000`, the
slice reference run's command), 28 processes; ADC share of decided matches; "dead" is men dead or wounded at the
end, both sides; end tick is when the match was decided (36,000 if never).

**Main, as asked (#873 item 1):**

| Seeds | ADC / EDP / draw | ADC share | Median end tick | Mean dead (ADC + EDP) |
| --- | --- | --- | --- | --- |
| 1–1,200 | 534 / 666 / 0 | **44.5 %** | 19,720 (16:26) | 107.5 (55.2 + 52.3) |
| 1–600 / 601–1,200 / 1,201–1,800 | 278 / 322; 256 / 344; 275 / 325 | 46.3 / 42.7 / 45.8 % | | |
| 1–1,800 | 809 / 991 / 0 | 44.9 % | 19,720 | 107.7 |

Under #873's 45–55 % band (and the lead's 44–52 % band of §9.10 only by its edge), so a data lever was needed.

**Levers measured (data copies of main, same binary; seeds 1–600 unless marked, main 46.3 % on those seeds).**

| Variant | ADC share | Notes |
| --- | --- | --- |
| **`ai.stage_m` 150** (from 200) | **49.5 %; 1–1,200: 49.8 %; 1–1,800: 51.5 %** | the lever, below |
| `stage_m` 125 / 140 / 160 / 175 / 250 | 53.5 / 55.8 / 50.7 / 42.0 / 43.7 %; 175 on 1–1,200: 42.6 % | closer favours ADC; 150–160 is the even ground; 175 is no better than 200 |
| `man_target.half_m.mg` 150 (from 200; EDP is MG-heavy) | 44.5 %; 1–1,200: 44.8 % | #809's lever no longer moves it (+2.1 then) |
| `man_target.half_m.small_arms` 120 / 200 (from 150) | 46.5 / 45.8 % | nothing |
| `man_target.posture.stationary` 0.7 (from 0.6) | 44.8 % | nothing |
| `drills.react.pause_s` 0 (react off) | 45.7 % | nothing |
| `drills.bound.length_m` 0 (bounding off) | 50.3 % | bounding is where the lean came from… |
| `bound.length_m` 10 / 25, `threat_s` 5, `max_s` 5, `min_men` 6 | 46.2 / 45.2 / 46.0 / 45.7 / 44.0 % | …but none of its numbers move it; off is not a tune |

**Decision: `ai.levels.normal.stage_m` 200 → 150 m** (`combat_rules.json`; `opponent-ai.md` §8 and §14.8).

| `stage_m` 150 | ADC / EDP / draw | ADC share | Median end tick | Mean dead (ADC + EDP) |
| --- | --- | --- | --- | --- |
| 1–600 / 601–1,200 / 1,201–1,800 | 297 / 303; 301 / 299; 329 / 271 | 49.5 / 50.2 / 54.8 % | | |
| 1–1,200 | 598 / 602 / 0 | 49.8 % | 19,120 (15:56) | 109.1 (55.6 + 53.6) |
| **1–1,800** | **927 / 873 / 0** | **51.5 %** | 19,120 | 109.2 (55.5 + 53.7) |

874 of the 1,800 winners change against main, so the sets are fresh draws; each set is inside 45–55 % (the
third near its top, 54.8 %). Matches end about 30 s sooner and cost about 1.5 more men. Re-checked on main
`5f48994` (after #850's hand grenades): seeds 1–1,200 give the same winner, end tick
and dead in every match. Reference runs on `5f48994`: only the three with an AI commander move (`ai` is outside
the data hash): AI vs AI `f27adb9f8bdf406a` → `849d5939ceb4f21e`, slice `930672118f306e0f` →
`ff807d5814733c28`, delegate `aca5a49349b2d5f2` → `c17cf2808e7e2384`; the other ten hold.

**Why this lever.** It is the one `opponent-ai.md` §14.2 names for map 01, and the one that answers what
changed: fire at men (#816) made a rifle's chance against a walking man fall steeply with range (0.077 at
200 m, 0.124 at 150 m), so where the attack group gathers now decides the firefight. One reading, not isolated: at
200 m ADC's groups waited where EDP's GPMGs (900 m) still reached them and their rifles hit little; at 150 m they
are close enough to trade. It touches both sides alike (the same `ai` level), adds no unit, and keeps T-SLICE-1's literals.
Before #816 it did not move the slice (§9.1: 160–240 m on 40 seeds), which is why #506 used the roster. **Realism
vs fun:** realistic; 150 m is still outside hand-grenade and close-quarters range, and the final walk is 23 s
shorter. Bounding was where the lean came from (off: 50.3 %), but its numbers do not move it and turning it
off removes the drill itself (`drills.md` §4), so it stays as built.

**The two rulings asked (#873 item 3), measured on the same seeds 1–1,200 at `stage_m` 200 with a scratch
prototype (both switches off reproduce main on 40 of 40 seeds):** a direct HE round marking a squad shot at,
44.5 → 43.4 %; a pinned rusher keeping the pinned crawl, 44.5 → 41.8 %. Rulings in `drills.md` §14: direct HE
should mark (Post-slice, #896), indirect rounds and charges should not; rushers keep ignoring suppression.

**The demo and T-AI-12 (#873 item 4, #845, #859):** the demo is ADC 82.7 % on the shipped rules (seeds 1–400)
and 79.3 % with `stage_m` 150, and no small roster change brings it near 35 %. T-AI-12 keeps its two pins as its
ruled set-up (it passes on this branch: ADC 20 / EDP 18 / 2); balance is judged on the slice only
(`opponent-ai.md` §14.8).

**Not measured:** the opening targets of §9.10 (first kill, men lost by 120 s, MBT losses) and per-plan splits:
the stock `simcli` prints only the outcome line; the scratch `VSTAT=1` build was not ported to this main. The
Unreal automation tests are run under the engine test gate in the PR, not here.

### 9.12 After crew-weapon arcs: EDP's east MG team becomes a rifle squad (#1010), main `4ac8f75`
Vehicle gun traverse (#928) and the crew-weapon rules (#929: arcs, set-up, packing up, re-aim, mortar lay, the AI's
re-face) took the slice from 49.5 % to **62.2 %** on seeds 1–600, **60.4 %** on 1–1,800 (the cause, the attribution
table and the per-team time budget are in `arcs.md` §9.1; nothing else moved it since #898). The rule that costs
EDP is "a directed weapon does not fire while its squad moves" (`arcs.md` §5.2): the AI walks its MG and AT teams
for 55–63 % of their lives, and EDP has three MG teams to ADC's one (their kills a match 4.34 → 0.81 against ADC's
1.47 → 0.50). Arc width, set-up time and EDP's turret traverse, the levers `arcs.md` §9 named, are worth a point or
nothing.

**Decision: force 20, EDP's MG team at (760, 990), becomes an `edp_rifle_squad` in place** (data only, index
stable; §4 v4). Stock `simcli` of main `4ac8f75` (`--scenario slice --ai 0,1 --ticks 36000`), ADC / EDP / draw and
ADC share of decided matches:

| Data | Seeds 1–600 | 601–1,200 | 1,201–1,800 | 1–1,800 | Median end tick | Mean dead ADC / EDP |
| --- | --- | --- | --- | --- | --- | --- |
| main | 373 / 227 / 0, 62.2 % | 366 / 234 / 0, 61.0 % | 349 / 251 / 0, 58.2 % | 1,088 / 712 / 0, 60.4 % | 19,000 | 54.0 / 55.8 |
| **force 20 a rifle squad** | **303 / 297 / 0, 50.5 %** | 315 / 285 / 0, 52.5 % | 311 / 289 / 0, 51.8 % | **929 / 871 / 0, 51.6 %** | 18,640 | 55.3 / 60.4 |

825 of the 1,800 winners change. Inside 44–52 % pooled (51.6 %) and on seeds 1–600 and 1,201–1,800;
seeds 601–1,200 are outside, at 52.5 %. Also
measured (`arcs.md` §9.1): force 19 (the middle MG team) a rifle squad, 53.1 % on 1–1,800 although 50.1 % on 1–600;
forces 13 and 19 both, 42.9 %; force 13 alone, 53.5 % on 1–600; lever 1 of `arcs.md` §9 (EDP traverse to ADC's),
61.2 % on 1–600. **Realism vs fun:** the force is the v2 count of line squads (six a side) with EDP still the side
of support weapons (two MG and two AT teams to one each); the better fix is the AI moving its support teams careful
so they halt and shoot on contact (`arcs.md` §8 rule 5, S-ARC-3 #1015), filed as a sim follow-up; with both, a swap
and the rule, ADC falls to 43.0 % (seeds 1–600, measured with force 19), so its PR undoes this swap and re-measures.

Reference runs that load this scenario move: slice `c7e782f265089755` → `c39ce19196f9b6e5`, breach
`69c1384553e6c2f5` → `9716aa733db690d0`; the other eleven `simcli` runs hold, and pathbench reads no data
(`docs/determinism-runs.md`).

### 9.13 The AI's support teams move careful; force 20 an MG team again (#1015), main `6dad95c`
S-ARC-3 built `arcs.md` §8 rule 5: every `Move` the commander sends a `Support` team (its MG and AT teams) is
careful, so a team halts on contact by sight, faces, sets up and fires instead of walking past the enemy with its
machine gun silent. The PR's code on main `6dad95c` (the binary of `arcs.md` §9.2), `--scenario slice --ai 0,1
--ticks 36000`, ADC / EDP / draw and ADC share of decided matches:

| Data | Seeds 1–600 | 601–1,200 | 1,201–1,800 | 1–1,800 | Median end tick | Mean dead ADC / EDP |
| --- | --- | --- | --- | --- | --- | --- |
| main's (v4: force 20 a rifle squad) | 254 / 346 / 0, 42.3 % | 256 / 344 / 0, 42.7 % | 282 / 318 / 0, 47.0 % | 792 / 1,008 / 0, 44.0 % | 18,720 | 54.7 / 57.2 |
| **v5: force 20 an MG team (shipped)** | **305 / 295 / 0, 50.8 %** | 291 / 309 / 0, 48.5 % | 295 / 305 / 0, 49.2 % | **891 / 909 / 0, 49.5 %** | 19,120 | 54.1 / 51.4 |

**Decision: force 20 is an `edp_mg_team` again** (data only, index stable; §4 v5). Inside 44–52 % on every set
and nearest 48 %; v4 with the rule is 44.0 % pooled, below the band on two sets. EDP's three MG teams make 3.48
kills a match (0.81 with arcs at the normal pace, 4.34 before arcs; `arcs.md` §9.2). **What the player meets:**
EDP's machine guns stop where they first see the player's men and fire from there, at half speed on the way, so
a team that halted short of its stage line is a target the player can find and flank.

Reference runs that load this scenario: slice `c39ce19196f9b6e5` → `69785d63eb43dac9` and breach
`9716aa733db690d0` → `69c1384553e6c2f5` (its value before #1010: breach sends no AI order, so only the roster
moves it); AI vs AI and delegate move with the rule (`docs/determinism-runs.md`).

### 9.14 The battle opens in lifting weather fog (#1066), main `a9baa41`
The PO's direction of 2026-12-15 (`weather.md` §9.3): weather is gentle and dynamic, one preset step at a
time over minutes, and the slice opens in fog that lifts. Four schedules on 1,800 seeds each, `--scenario
slice --ai 0,1 --ticks 36000`, against no weather (main, with blast dust); every match decided. Full tables,
contact times and the kills before 4:00 in `weather.md` §9.4.

| Schedule | ADC % of decided (sets of 600) | winners changed | median end tick | first shot tick / range, medians |
| --- | --- | --- | --- | --- |
| none (main) | 48.1 (45.7 / 49.0 / 49.5) | – | 19,120 | 4,570 / 485 m |
| fog; mist 2:00-5:00; haze 5:00-8:00 | 43.1 (44.7 / 43.7 / 41.0) | 807 | 18,880 | 5,614 / 293 m |
| fog; mist 0:00-3:00; haze 3:00-6:00 | 43.8 (45.2 / 40.7 / 45.7) | 798 | 18,920 | 5,370 / 320 m |
| mist; haze 2:00-6:00 | 46.4 (46.0 / 45.7 / 47.7) | 767 | 18,920 | 5,365 / 316 m |
| **fog; mist 0:00-2:00; haze 2:00-6:00 (shipped)** | **46.4 (46.0 / 45.7 / 47.7)** | 767 | 18,920 | 5,365 / 316 m |

**Decision: the shipped schedule** (data only, `scenario_slice.json` → `weather`). In clear weather ADC wins
the long-range opening exchange (3.26 kills to 1.88 before 4:00, seeds 1-600) and takes the village first
in 448 matches of 1,800; mist or fog removes that exchange. Fog still thinning after 2:00, when the first
contacts begin, leaves ADC under the band (43.1, 43.8); mist by 2:00 keeps it at
46.4 %, inside the band on every set. The shipped fog is mist by 2:00, before anyone fires, so in AI vs AI it
plays exactly as the mist start (every printed number of all 1,800 matches equal; only the hash
differs). **What the player meets:** a battle that opens in thick fog, with the first fields crossed unseen,
the fog thinning to mist over the first two minutes, first contact around 4:30 at about 300 m instead of
long shots at 500 m, and a hazy, open field by six minutes.

Reference runs that load this scenario: slice `7eec3d62e9432752` → `10cc8d939d4da23d` and breach
`6cc9cbc32857826e` → `49c1e5a57e2b9c17`; the other eleven hold.

### 9.15 Seeing the house the mortar aims at (#1208), main `d1b912d`
`indirect-fire.md` §1.1: a fire mission aimed into a building or prop is observed when an observer sees
that building or prop (its own cells add no opacity to the observed ray). Measured on a design prototype
(the rule behind a switch), seeds 1-1,800, `--scenario slice --ai 0,1 --ticks 36000`; every match decided.

| Observed check | ADC % of decided (sets of 600) | ADC / EDP wins | hashes changed | winners changed |
| --- | --- | --- | --- | --- |
| today (main) | 46.4 (46.0 / 45.7 / 47.7) | 836 / 964 | – | – |
| §1.1 | 46.6 (46.2 / 45.8 / 47.7) | 838 / 962 | 15 | 2 (both EDP → ADC) |

**Which §9 numbers may move: none beyond noise.** The AI aims at the mean of a contact's spotted men
(`opponent-ai.md` §3.2, §7), which is rarely inside a house: 1,453 of 141,947 launches (1.0 %), and only 39
of them changed from blind to observed. The slice and breach reference runs hold (both re-run on the
prototype: slice `10cc8d939d4da23d`, breach `49c1e5a57e2b9c17`). The rule matters to the **player**, who clicks on houses: a watched house now takes
lased or adjusted rounds where he clicked. The village garrison reference run moves (`indirect-fire.md`
§1.1 "Measured").

## 10. Tests
Sim (#329): **T-SLICE-1** (load: 28 forces, 13 + 15, soldiers per side derived from the file since #519, now
62 + 58; force 13 an `edp_mg_team`; three neutral points. History of the soldier counts: v1 29 forces, 13 + 16, 62 + 71;
v2 62 + 63; v3 (#506) 62 + 58; v4 (#1010) 62 + 63; v5 (#1015) 62 + 58), **T-SLICE-2**
(AI vs AI seed 1 reaches an outcome before 36,000 ticks and captures the village), **T-SLICE-3** (same hash twice).
CI reference run: #328. The tests assert no hash and no winner, so a change to the scenario's spawn points (#492) needs no test change (a change to the force list does: T-SLICE-1's literals, #506; #519 derives them from the file); it moves the two reference hashes that load this file (`slice` and `breach` in `docs/determinism-runs.md`).

## 11. Taste calls (for the PO, via the lead)
1. **Points start neutral**, not one home point each as in the demo: a race in minutes 0–5, no 30-minute
   draws (§9.2), and the same start as a campaign meeting engagement.
2. **Same ten roles both sides**, doctrine only in the numbers and in EDP's extra MG and AT (v1 also an extra
   rifle squad, see 7; since #506 two extra MG teams and one rifle squad fewer, see 11); no signature units yet (sniper, TK-11, EW, air assault come after the core works).
3. **Size: 62 v 58 soldiers (v4: 62 v 63, v3: 62 v 58, v2: 62 v 63, v1: 62 v 71), four vehicles each**, well
   under a real
   company team (research §1), so one player
   can command every squad.
4. **Unlimited ammunition** in the slice (no logistics truck); ammunition counters come with the campaign (#284).
5. **The slice opens in weather fog that lifts** (PO, 2026-12-15: weather gentle and dynamic, one step at a
   time over minutes; #1066, §9.14): fog to mist over 0:00–2:00, mist to haze over 2:00–6:00. Weather is sim
   state (`weather.md`, #938, #939); time of day stays a look (#331). Fog still thinning after 2:00, when the
   first contacts begin, costs ADC 4–5 points and leaves the band, so it is mist by then.
6. **15–25 minute matches** from 300 tickets and a 30-minute limit, at the short end of the genre.
7. **Line squads matched, not points (v2, #327):** EDP loses its fifth rifle squad (six line squads a side,
   62 v 63 soldiers, ADC 2,610 v EDP 2,435 points); AI vs AI goes from ADC 32 / EDP 68 to 46 / 54 over 100
   seeds. EDP's "mass" is now only its second MG and AT team until ADC's premium means something in the sim
   (#336 re-measures). The other fix that measured as well, ADC +2 rifle squads, was rejected as unlike
   ADC's doctrine. **Re-measured (#336, §9.6):** with riding, optics and breaching built ADC wins 43 % on
   600 seeds and 31 % if EDP's fifth rifle squad comes back, so it stays out. **Changed by #506 (item 11):**
   six against five.
8. **AI vs AI matches end in an 8-minute standstill** (§7, §9.1): accepted for the slice's first build, where a
   human plays one side; #337 designs the counter-attack.
9. **The first two minutes are a vehicle shoot-out** since the AI rides (§9.6): first kill at 49 s, the EDP
   tank dead inside two minutes in 63 matches of 100. Not accepted: #492 moves the vehicle start boxes off
   the main road's sight line (or finds a better lever) before the playtest. **Done (§9.7):** the boxes start
   off the road, first kill at 2:00, no tank lost in the first two minutes in 600 matches. It costs ADC
   about 5 points of win rate: the shoot-out was where its tank earned its price.
10. **ADC wins 38–39 % of AI vs AI matches, under the 40 / 60 bound** (§9.7: 225 / 374 and 233 / 367 on
   600 seeds of the last two mains). Leaving the road costs ADC about 5 points. Accepted by the lead for
   the opening fix; #506 restores the bound before the playtest (done: item 11).
11. **EDP fields five line squads against ADC's six, and three MG teams (v3, #506, §9.8; six and two under #1010,
   item 15; v3 again since #1015):** its rifle squad
   in the far west became a third MG team (62 v 58 soldiers, 2,610 v 2,425 points). AI vs AI goes from ADC
   36.6 % to 48.1 % on 1,800 seeds, and the opening of item 9 is unchanged. EDP's "mass" is now its support
   weapons (three MG teams, two AT teams) and its squad count (15 v 13), not its riflemen. The other
   levers that reached 40 % (a fifth ADC rifle squad, a second Bulwark: 41 % each) leave no margin.
12. **Mortars shake tanks, they do not hunt them (#530, §9.9, `vehicles.md` §11):** ADC's guided mortar
   was the slice's best tank killer (every roof hit on the Kordan a kill). It is now precision HE: the
   plain 120 mm bomb, on target with the first round. Mortars go from 35 % of tank losses to 9 %; the win
   split does not move (45.6 % → 45.1 % on 1,200 seeds). If ADC should have an indirect anti-armour
   weapon, that is a new top-attack bomb, a later choice.
13. **One opening plan in three loses for whoever draws it (#539, §9.10):** the AI's first plan flanks
   left, right or not at all, and the flank that stages nearest the village wins ADC 30 % of its matches
   against 53–63 % for the other two (EDP's mirror: 35 % against 60 %, its own wins). The battle is still
   48.2 % overall on 1,800 seeds (main `8e51610`), so nothing was changed. After #547 and #162 (main
   `abd91c0`) it is 50.5 %, and the losing flank wins ADC 39.9 % (EDP 33.3 %). A rule that stops drawing
   it halves the gap between plans but leaves ADC's other flank at about 39 % and moves the split to
   45.3 %: filed as #571 (Post-slice). **For the PO:** is a losing opening plan one match in three
   acceptable AI variety, or should #571 be built?
14. **The AI attacks from 150 m, not 200 m (#873, §9.11):** after the M5 combat batch EDP won 55 % of AI vs AI
   matches (ADC 44.9 % on 1,800 seeds). Moving both commanders' stage line 50 m closer to the objective
   brings it to 51.5 %; matches end about 30 s sooner. No unit changed. Bounding was where the lean came
   from, but none of its numbers move it, so the drill stays as built.
15. **EDP's east MG team is a rifle squad again (v4, #1010, §9.12, `arcs.md` §9.1):** crew-weapon arcs stop a
   machine gun firing while its team walks, and the AI walks its teams for most of the match, so EDP's three MG
   teams fell from 4.3 kills a match to 0.8 and ADC won 60.4 % on 1,800 seeds. With force 20 a rifle squad (six
   line squads a side, 62 v 63 soldiers, 2,610 v 2,435 points) it is 51.6 %. The better fix is the AI's: support
   teams that move at the careful pace and set up on contact (#1015, Post-slice), which brings the shipped roster
   to 50.8 % on 600 seeds and would give EDP its third MG team back. **Settled by #1015 (§9.13):** the AI fix
   ships in the slice and EDP has its third MG team again: ADC 49.5 % on 1,800 seeds.

## 12. Not in the slice
Deployment phase before the battle (forces start where the file puts them), buying or calling in units,
reinforcements, off-map artillery and air, ammunition and fuel, rain, night, a second map, more than
two players. Each is campaign or M6+ work.
