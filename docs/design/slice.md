# The M5 vertical-slice battle (v1: #322 designed)

*The one battle every lane builds toward for the M5 go/no-go playtest (`docs/00-master-plan.md` §8: "2
factions × ~10 units, played on one map against the AI"). Data: `data/maps/greybox_01/scenario_slice.json`.
Background and numbers: `docs/research/29-slice-battle.md`. Rules it uses are designed elsewhere and linked;
this file adds no new sim rule.*

**In one line:** ADC (player 0, south) and EDP (player 1, north) each bring the same ten unit types, about
2,600 cost points, onto map 01 (Brodek crossroads), and fight for three neutral points (farm, village,
ridge) under the control rules of `scenarios.md`. A match lasts 15–25 minutes, never more than 30.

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
| at | `adc_at_team` Anti-Armour Team, 3 (140) | `edp_at_team` Anti-Tank Team, 3 (125) | kill vehicles; the AI's tanks smoke and back off from it | built; armour by facing is #149 |
| recon | `adc_recon_team` Pathfinder Team, 4 (120) | `edp_recon_team` Scout Team, 4 (110) | see first: sit in a hedge, spot for the mortar | **gap:** spots like a rifleman (#325) |
| mortar | `adc_guided_mortar` Guided Mortar Section, 4 (190) | `edp_mortar_team` Heavy Mortar Section, 4 (160) | shell what the side sees; smoke a crossing | built: fire missions, ranging, guided rounds (`indirect-fire.md` §3.3 `n` = 0); mortar smoke #196 |
| engineer | `adc_combat_engineers` Combat Engineer Section, 8 (140) | `edp_engineers` Sapper Section, 7 (115) | open the way: breach a wall or hedge | **gap:** breaching charge never fires (#326) |
| ltv | `adc_ltv` Vigil (90) | `edp_ltv` Lisan (80) | fast HMG on the roads, flank guard | built: wheeled movement, HMG; vehicle paths #161/#162 |
| apc | `adc_apc` Bulwark (220) | `edp_apc` Sevrin (200) | carry a squad forward, HMG support | **gap:** carries nobody (#324) |
| ifv | `adc_ifv` Warden (440) | `edp_ifv` Drovna (380) | carry a squad, autocannon and ATGM overwatch | **gap:** carries nobody (#324) |
| mbt | `adc_mbt` Ardent (760) | `edp_mbt` TK-9 Kordan (620) | direct HE and anti-armour from stand-off | built: direct HE, dischargers; damage by facing #149, crew bail-out #150 |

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
| infantry ride in APCs and IFVs: mount, dismount, carrier killed with men aboard | #324 (design) → sim/unreal after | design | yes: minutes 0–5 (§7) assume infantry ride forward |
| recon optics: per-unit spot range and signature | #325 (design) → sim after | design | yes: recon has no job without it |
| engineers breach walls, hedges, buildings | #326 (design) → sim/unreal after | design | yes: engineers have no job without it |
| vehicle damage by facing, crew bail-out | #149, #150 | sim | yes: flanking a tank must pay |
| vehicles on paths (gateways, K-turns) | #161, #162 | sim | yes: wheeled vehicles get stuck at the farm gate |
| mortar smoke; AI smoke and mortars | #196, #208 | sim | no (HE works) |
| slice tests and reference run | #329 (sim), #328 (CI) | sim, lead | no |
| slice balance pass | #327 | design | no: after the gaps above |
| scenario sides into Unreal; AI in Unreal | #234, #209 | unreal | yes: the AI opponent must run in the game |
| strategic zoom with unit symbols (skirmish) | #330 | unreal | yes (master plan M5) |
| time of day and weather looks | #331 | unreal | yes (master plan M5), looks only |
| combat effects, audio | #223, #321 | unreal, design | yes |
| models: soldiers and the eight vehicles | #43 | unreal / PO (art) | yes |

## 4. Starting forces and deployment
Same start zones as the demo: ADC `y` 0–120 along the south edge, EDP `y` 904–1023 along the north edge.
Forces in file order (squad index = position):

| # | ADC unit | at | | # | EDP unit | at |
| --- | --- | --- | --- | --- | --- | --- |
| 0 | rifle squad | (200, 60) | | 13 | rifle squad | (120, 964) |
| 1 | rifle squad | (400, 60) | | 14 | rifle squad | (300, 964) |
| 2 | rifle squad | (620, 60) | | 15 | rifle squad | (420, 940) |
| 3 | rifle squad | (820, 60) | | 16 | rifle squad | (640, 964) |
| 4 | combat engineers | (300, 90) | | 17 | rifle squad | (860, 964) |
| 5 | recon team | (720, 90) | | 18 | sappers | (740, 930) |
| 6 | MG team | (440, 30) | | 19 | scout team | (220, 930) |
| 7 | AT team | (580, 30) | | 20 | MG team | (380, 990) |
| 8 | guided mortar | (300, 20) | | 21 | MG team | (760, 990) |
| 9 | Vigil (LTV) | (480, 100) | | 22 | AT team | (440, 1000) |
| 10 | Bulwark (APC) | (544, 100) | | 23 | AT team | (600, 1000) |
| 11 | Warden (IFV) | (480, 60) | | 24 | mortar | (700, 1010) |
| 12 | Ardent (MBT) | (544, 60) | | 25 | Lisan (LTV) | (544, 920) |
| | | | | 26 | Sevrin (APC) | (480, 920) |
| | | | | 27 | Drovna (IFV) | (544, 960) |
| | | | | 28 | TK-9 Kordan (MBT) | (480, 960) |

| | ADC | EDP |
| --- | --- | --- |
| squads | 13 | 16 |
| men on foot | 4×9 + 8 + 4 + 3 + 3 + 4 = **58** | 5×8 + 7 + 4 + 2×3 + 2×3 + 4 = **67** |
| vehicles | 4 | 4 |
| soldiers (sim) | **62** | **71** |
| cost | 4×105 + 140 + 120 + 90 + 140 + 190 + 90 + 220 + 440 + 760 = **2,610** | 5×90 + 115 + 110 + 2×80 + 2×125 + 160 + 80 + 200 + 380 + 620 = **2,525** |

**Rules for the list:** one of each of the ten types a side; the rest of a ~2,600-point budget (±5%) goes on
the faction's doctrine. ADC is "few, expensive, deadly": nothing extra (its types cost 10–20% more). EDP is
"mass": a fifth rifle squad, a second MG team and a second AT team. Both sides stay under the campaign's map 01
cap of 100 soldiers (`campaign_rules.json` → `side_cap`), so the campaign can write the same battle (§5).

**Placement:** rifle squads spread across the zone (they head for different points); support teams and the
mortar behind them; the four vehicles in a 64 m box astride the main road (x 480–544), the wheeled ones in front.
Every spawn is in its side's start zone and at least 40 m from every prop (validator); they are not held to
the demo's 100 m clearance from features, which only the demo scenario needs (`maps.md` "Demo scenario").

## 5. Objectives
Control mode exactly as `scenarios.md` (§2–§5): 300 tickets each, bleed every 2 s by the difference in points
held, 30 s to take a neutral point, 30-minute limit. Points as the demo (`scenarios.md` §9): **farm**
(206, 385), **village** (512, 520), **ridge** (690, 720), radius 30 m. **All three start neutral** (the demo
gives the farm to ADC and the ridge to EDP): the first minutes are a race, and a home point no AI or player
ever has to take back cannot end the match in a 30-minute draw (§9, research §4).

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
| near points taken | minutes 3–6 | ridge 3:13–5:34, farm 4:15–4:57 |
| village first taken | minutes 6–10 | 7:23–9:50 (39 of 40 matches) |
| match ends | minutes 15–25 | median 16:40 (seeds 1–20), 18:12 (21–40); earliest 11:12, latest 21:20 before the limit |
| hard limit | 30:00 | 2 of 40 matches reach it |

From the moment one side holds 2 of 3 points, the other loses 300 tickets in 10 minutes (`scenarios.md` §4),
so "village at minute 8, held" ends the match near minute 18. A side that never takes the village but keeps
its near point loses at about the same time; taking the enemy's near point as well (3–0) ends it 3× faster.
Research §2: the short end of the genre, chosen so a playtester gets two or three matches an hour.

## 7. What the player should experience
Written from ADC's chair against the AI; EDP's is the mirror. "Today" says what the build already does;
**gap** items need §3.

**Minutes 0–5: the race and the first contact.**
- Rifle squads ride forward in the Bulwark and the Warden (**gap** #324; today they walk, and the AI's first
  village capture comes at 7–10 minutes), dismount behind the hedge line at y 300, and one squad peels off to the farm (taken by about
  minute 4–5). The recon team runs ahead into the hedge line or the farm and watches the village (**gap**
  #325 makes it see further than the riflemen).
- The mortar sets up a little north of its start (15 s set-up, `indirect-fire.md` §2–§3.2): from (300, 150) the
  village centre (512, 520) is √(212² + 370²) ≈ 426 m away, well beyond the 120 mm tube's 200 m minimum range. The Ardent waits on the
  road short of the hedge gap: the AI's tank does the same until its infantry arrive (`opponent-ai.md` §5.5).
- EDP takes the ridge first (minute 3–6) and pushes riflemen through wood_nw toward the farm. First shots
  around minute 4–6 at the hedge lines or in field_w.
- **The player should feel:** a race with choices: how many squads to the farm, how many to the village, where
  to put the one MG.

**Minutes 5–15: the fight for the village.**
- Both sides close on the village from 200–300 m (the AI stages 200 m out, `opponent-ai.md` §5.3). The MG on the
  churchyard wall or wall_east_field pins EDP riflemen in the open; the mortar shells what the recon team sees
  (observed rounds walk onto the target, `indirect-fire.md` §3.3); smoke covers the last 100 m across the road.
- Squads garrison the church and the houses (`buildings.md`); engineers blow a gap in the churchyard wall
  (**gap** #326). The Kordan and the Drovna come down the road or the ridge track; the AT team waits for them in
  the village edge, where a tank is within rocket range (`maps.md`: the village street).
- The first point changes hands around minute 7–10, and the losing side starts to bleed a ticket every 2 s.
- **The player should feel:** suppression, cover and combined arms deciding the fight, not numbers.

**Minutes 15–30: the tickets decide.**
- The side behind on tickets must counter-attack: retake the village, or raid the enemy's near point to flip
  the count (a raid through wood_se onto the ridge, or wood_nw onto the farm). Losses from the village fight
  show: spent squads fall back to the nearest owned point (`opponent-ai.md` §5.1), vehicles have been knocked
  out or are hunting AT teams.
- Ends: tickets (most matches, 15–25 minutes), annihilation (a side that lost every squad; 6 of 40 AI vs AI
  matches) or the 30-minute limit (more tickets wins).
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
| recon team | **optics #325** | uses it as a line squad until #325 says otherwise | sight range ring when selected (with #325) | ghillie/scout kit variant (#43) |
| mortar (guided / heavy) | built (fire missions, guided `n` = 0); smoke #196 | HE built (#294); smoke #208 | fire mission order, markers, incoming warning #188 | mortar tube model and crew animations |
| engineers | **breaching #326** | line squad until #326 | breach order and the gap (with #326) | engineer kit, charge prop |
| LTV (Vigil / Lisan) | built; paths #161/#162; damage #149 | built (fighting vehicle) | vehicle damage draw #151 | 4×4 model per faction (#43) |
| APC (Bulwark / Sevrin) | **transport #324**; damage #149/#150 | vehicle; transport use with #324 | mount/dismount UI (with #324); #151 | 8×8 model per faction |
| IFV (Warden / Drovna) | **transport #324**; damage #149/#150 | vehicle; transport use with #324 | #151 | tracked IFV model per faction |
| MBT (Ardent / Kordan) | built (direct HE #239, dischargers); damage #149, crew #150 | built (vehicle waits for infantry #311) | #151; crew bail-out draw (#151) | MBT model per faction |

Battle-wide, not per unit: scenario sides into Unreal #234, the AI running in Unreal #209 (`-ContentionScenario=slice`
already loads the battle), victory HUD (built, #185), toasts #140, time of day and weather #331.

## 9. Measured: AI vs AI on the slice
`simcli --seed N --data data --map-file data/maps/greybox_01/map.json --scenario slice --ticks 36000 --ai 0,1`,
built from main at `a1e95c0` (the base of #322). Seed 1: EDP wins on tickets at tick 21,280, final hash
`cbe971eb6f622b29`.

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
causes the lean. **Accepted for now:** a human plays one side, and ADC's price premium buys things the sim
does not model yet (optics, transport, breaching); the balance pass is #327, after §3's gaps.

**Sim hash impact of #322:** none. `scenario_slice.json` is new and no reference run loads it; the props.json
`doc` change (#313) is free text the loader does not hash (armed `18e182cc38f985f6` and map 01
`5bb4282de978259c` unchanged on this branch).

## 10. Tests
Sim (#329): **T-SLICE-1** (load: 29 forces, 13 + 16, 62 + 71 soldiers, three neutral points), **T-SLICE-2**
(AI vs AI seed 1 reaches an outcome before 36,000 ticks and captures the village), **T-SLICE-3** (same hash twice).
CI reference run: #328.

## 11. Taste calls (for the PO, via the lead)
1. **Points start neutral**, not one home point each as in the demo: a race in minutes 0–5, no 30-minute
   draws (§9), and the same start as a campaign meeting engagement.
2. **Same ten roles both sides**, doctrine only in the numbers and in EDP's extra rifle, MG and AT; no signature
   units yet (sniper, TK-11, EW, air assault come after the core works).
3. **Size: 62 v 71 soldiers, four vehicles each**, well under a real company team (research §1), so one player
   can command every squad.
4. **Unlimited ammunition** in the slice (no logistics truck); ammunition counters come with the campaign (#284).
5. **Weather and time of day are looks only** in the slice (#331): no rain-cuts-sight rule yet.
6. **15–25 minute matches** from 300 tickets and a 30-minute limit, at the short end of the genre.
7. **AI vs AI leans EDP 30–10 over 40 seeds**, accepted until the balance pass (#327) after transport, optics
   and engineers land.

## 12. Not in the slice
Deployment phase before the battle (forces start where the file puts them), buying or calling in units,
reinforcements, off-map artillery and air, ammunition and fuel, weather rules, night, a second map, more than
two players. Each is campaign or M6+ work.
