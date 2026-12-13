# Map 01: cover to fight through, not an open field (#811)

*PO playtest 2026-12-13: "Map is too open, wont play well." This spec adds field boundaries, copses, orchards,
paddock walls, two field barns, wrecks and bale stacks to map 01 so every approach to every control point has
cover a squad can bound between, with two covered flank routes onto the village for each side, and no vehicle
route blocked. It sets the measure (§2) and its targets, lists every new entry (§3), and gives the before and
after numbers (§4-§6). Background, sources and the choice of numbers: `docs/research/44-map-cover.md`. The
data is applied by a follow-up `role:sim` issue (§8), as for #682 and #696: it moves map 01 numbers that tests
hard-code.*

Design aim: **wherever a squad is on its way to a point, the next place to stop is one bound away.**
**Realistic:** every element is ordinary Central European farmland (research 44 §3): boundary rows across the
long fields, copses, orchards at the farm and village edges, a paddock wall, a field barn, a wreck on the verge.
**Fun first:** where they stand. They sit on the routes squads actually walk (the cheapest foot paths, §2.3), at
most 60 m apart, and each side gets the same kind of help on each approach. The slice stays inside its bar (§6).

Everything below is in map metres (x east, y north) and 2 m cells, as in `maps.md`.

![Map 01 before and after, top-down](img/map01-cover.svg)

## 1. What the playtest showed
Map 01 was laid out in #73 to test the combat rules: two woods, five hedged fields, a farm, a village, a marsh,
and open meadow between them. On main `f1330de` the cheapest foot path from each side's start zone to each
point runs through long stretches with nothing to stop behind (§2 measure):

| Approach | Within 15 m of cover | Longest open crossing |
| --- | --- | --- |
| ADC west → farm | 17.8 % | 194 m |
| ADC centre-west → village | 36.2 % | 157 m |
| ADC centre-east → village | 35.7 % | 162 m |
| ADC east → ridge | 25.5 % | 391 m |
| EDP west → farm | 65.1 % | 126 m |
| EDP centre-west → village | 18.1 % | 315 m |
| EDP centre-east → village | 18.1 % | 316 m |
| EDP east → ridge | 39.0 % | 58 m |

#810 measured the same thing from the soldiers' side: about half the halted men under fire had no protecting
cell within 16 m (`formations.md` §13.1, research 43 §5). That half is this issue's.

## 2. The measure
A design yardstick, computed by a script on the map data (`docs/research/44-map-cover-oracle.py`, §9); nothing in the
sim reads it. Each rule mirrors the sim's own cover rank (`formations.md` §11.1) so "cover" here means what a
soldier there would get.

### 2.1 Cover cell
A cell c is a **cover cell against a point P** when a man can stand on it (terrain × feature `mult_foot` > 0)
and any of these holds:
1. its terrain gives cover (`combat_rules.json` → `terrain`: forest, urban), or a feature or prop on c does
   (`features` / `props.json` `cover` light or heavy);
2. a cell within `los.cover_reach_cells` (2) steps of c along the line to P holds a feature or prop with cover;
3. the line to P is screened within 30 m: summing, over the first 15 steps, each cell's feature or prop
   `opacity` plus its terrain `opacity_per_m` × 2 m reaches 1 (a hedge, a building, a shed, 25 m of wood).

"Along the line": step k = 1, 2, … moves one cell on the longer axis toward P, the other axis rounded
(`round(c + k × (P − c) / max(|Δx|, |Δy|))`). Rule 3 is the sim's "hidden" (rank 2) cut to 30 m: a screen
farther off hides a man from P but is no place to stop.

A cell is **covered** when a cover cell's centre lies within 15 m (Euclidean, centre to centre) of its centre.

### 2.2 Approaches and flank routes
Each **approach** runs from a force's spawn to a control point; P is that point:

| Approach | From (spawn, `scenario_slice.json`) | To (point) |
| --- | --- | --- |
| ADC west | (200, 60) | farm (206, 385) |
| ADC centre-west | (400, 60) | village (512, 520) |
| ADC centre-east | (620, 60) | village |
| ADC east | (820, 60) | ridge (690, 720) |
| EDP west | (300, 964) | farm |
| EDP centre-west | (420, 940) | village |
| EDP centre-east | (640, 964) | village |
| EDP east | (740, 930) | ridge |

Each **flank route** reaches the village from the side instead of along the road; P is the village point:
ADC west (farm (206, 385) → (436, 520), the village's west edge), ADC east ((820, 60) → (588, 520), its east
edge), EDP west ((300, 964) → (436, 520)), EDP east (ridge (690, 720) → (588, 520)).

### 2.3 Path and numbers
- **Path:** the cheapest 8-neighbour foot path between the two points: a step costs the entered cell's
  `mult_foot` (terrain × feature or prop) × 2 m, × √2 on a diagonal; a diagonal may not cut the corner of an
  impassable cell. This is the route the AI's squads walk today, near enough (they path on the same costs).
- **Measured part:** the path less its cells inside the walker's own start zone (`scenario_slice.json`
  `start_zone`: ADC y < 120, EDP y > 904) and, for approaches, less the cells within 30 m of the point (the
  capture circle: the fight there is the point's own cover, `map01-village-density.md` §4).
- **Share within 15 m:** covered cells ÷ measured cells.
- **Longest open crossing:** the longest run of consecutive uncovered cells, in metres along the path (2 m
  for the run's first cell, then 2 m per straight step and 2.83 m per diagonal).
- **Covered route (§11 only):** the same path search with every uncovered cell's step cost × 3: the route a
  squad that seeks cover would take. It is reported beside the cheapest path, not held to a target.

### 2.4 Targets
| Number | Target | Why (research 44 §4) |
| --- | --- | --- |
| Share of each approach within 15 m of cover | **≥ 70 %** | under fire almost anywhere, cover is ~7 s away at a walk; 15 m sits between #810's 6 m re-cover search and #159's 16 m |
| Longest open crossing on each approach | **≤ 60 m** | 27 s at #810's 2.2 m/s walk, 20 s at a run: a dash, not a walk in the open |
| Flank routes onto the village per side | **≥ 2**, each meeting both numbers above | bounding and flanking need a second way in that is not the road |
| Vehicle routes | every route still open; wheeled route length to each point **+≤ 10 %**, tracked unchanged | the issue: cover without blocking the vehicle routes |

## 3. The new ground (44 entries)
Every entry, by approach. "Group" is the ablation name of §6.3. Fields and woods first, then the rest, as
`maps.md` §1 orders `terrain`; the new `forest` polygons follow `wood_se` in the file, the gateway follows
`gate_field_w_south`, hedges follow `hedge_plot_e3_e4`, walls `wall_plot_w3_front`, barns `village_barn`, and
the props go at the end of `features`.

### 3.1 South: ADC's approaches
| Group | Id | Type | Geometry (m) | What it gives |
| --- | --- | --- | --- | --- |
| s_west | `copse_sw` | forest (copse) | `[[200, 126], [250, 124], [256, 190], [204, 200]]` | first cover out of the start zone on the farm approach; ADC's vehicles at x 264-332 pass east of it |
| s_west | `hedge_sw_mid_w` | hedge | `[[140, 236], [232, 236]]` | boundary row across the farm approach |
| s_west | `hedge_sw_mid_e` | hedge | `[[250, 236], [300, 236]]` | its east half; the 8-cell gap (x 234-249) is a wheeled gateway |
| s_west | `orchard_farm_s` | forest (orchard) | `[[186, 300], [246, 300], [246, 340], [186, 340]]` | the farm's south orchard: cover to the farm wall (y 350) |
| s_mid | `copse_s_road_w` | forest (copse) | `[[440, 124], [492, 122], [494, 168], [446, 172]]` | first cover out of the start zone west of the road |
| s_mid | `copse_s_road_e` | forest (copse) | `[[524, 122], [578, 126], [574, 170], [526, 168]]` | the same east of the road |
| s_mid | `hedge_sw_field_mid` | hedge | `[[300, 220], [496, 220]]` | splits `field_sw` into two strips; ends 3 cells (6 m) short of the road |
| s_mid | `hedge_se_field_mid` | hedge | `[[518, 210], [720, 210]]` | splits `field_se`; starts 4 cells (8 m) off the road |
| s_mid | `hulk_road_s2` | vehicle prop `car_burnt`, husk | `[[516, 250], [518, 250], [518, 254], [516, 254]]` | wreck on the east verge between the field rows |
| s_mid | `bales_sw_2` | bales prop `hay_bales` | `[[420, 262], [424, 262], [424, 264], [420, 264]]` | round bales left at the strip's edge |
| s_mid | `bales_se_2` | bales prop `hay_bales` | `[[600, 256], [604, 256], [604, 258], [600, 258]]` | the same east of the road |
| s_mid | `hulk_road_s` | vehicle prop `car_burnt`, husk | `[[490, 340], [492, 340], [492, 344], [490, 344]]` | wreck on the west verge past the y 300 hedge |
| s_mid | `bales_s_road` | bales prop `hay_bales` | `[[498, 378], [502, 378], [502, 380], [498, 380]]` | bales on the west verge, 70 m short of the village |
| s_mid | `hulk_road_s3` | vehicle prop `car_burnt`, husk | `[[520, 396], [522, 396], [522, 400], [520, 400]]` | wreck on the east verge, 50 m short of the village |
| s_mid | `wall_s_paddock` | wall | `[[532, 386], [600, 386], [600, 410]]` | fieldstone paddock wall east of the road, an L |
| s_east | `copse_se_s` | forest (copse) | `[[780, 124], [850, 122], [846, 172], [786, 170]]` | first cover out of the start zone toward `wood_se` |
| s_east | `hedge_e_1w` | hedge | `[[700, 470], [790, 470]]` | boundary row across the ridge approach |
| s_east | `hedge_e_1e` | hedge | `[[804, 470], [886, 470]]` | its east half; gap x 792-803 |
| s_east | `field_barn_e` | building, `barn`, 7 m | `[[800, 500], [812, 500], [812, 508], [800, 508]]` | field barn: heavy cover, garrisonable (§5.4) |
| s_east | `copse_e` | forest (copse) | `[[728, 548], [796, 540], [804, 600], [736, 610]]` | copse on the marsh's east side |
| s_east | `hedge_e_2w` | hedge | `[[730, 652], [800, 652]]` | boundary row below the ridge |
| s_east | `hedge_e_2e` | hedge | `[[814, 652], [880, 652]]` | its east half; gap x 802-813 |
| s_flank | `copse_se_n` | forest (copse) | `[[650, 336], [728, 324], [732, 384], [656, 392]]` | ADC's east flank: from `wood_se` toward `wall_east_field` |
| s_flank | `orchard_village_e` | forest (orchard) | `[[586, 480], [622, 480], [622, 530], [586, 530]]` | orchard behind the east row's plots; both sides' east flank, 40 m north of `wall_east_field` |
| w_flank | `hedge_w_mid` | hedge | `[[350, 440], [350, 600]]` | splits `field_w` north-south: a firing line across ADC's farm-to-village flank |
| w_flank | `gate_field_w_mid` | track, `half_width_cells` 1 | `[[356, 484], [344, 476]]` | gateway where `track_farm` crosses it (cells (175, 238..242), 5 cells) |

### 3.2 North: EDP's approaches
| Group | Id | Type | Geometry (m) | What it gives |
| --- | --- | --- | --- | --- |
| n_mid | `copse_n_road_w` | forest (copse) | `[[470, 852], [504, 850], [506, 902], [472, 900]]` | first cover out of the start zone west of the road |
| n_mid | `copse_n_road` | forest (copse) | `[[530, 852], [560, 848], [566, 900], [532, 902]]` | the same east of the road |
| n_mid | `hedge_n_stub` | hedge | `[[470, 800], [506, 800]]` | boundary from `field_n`'s corner to the road |
| n_mid | `field_barn_n` | building, `barn`, 7 m | `[[540, 770], [552, 770], [552, 778], [540, 778]]` | field barn east of the road |
| n_mid | `hedge_n_mid` | hedge | `[[300, 740], [506, 740]]` | splits `field_n`; ends 2 cells off the road |
| n_mid | `hedge_ne_mid_w` | hedge | `[[522, 740], [560, 740]]` | its continuation east of the road |
| n_mid | `hedge_ne_mid_e` | hedge | `[[574, 740], [612, 740]]` | east half; gap x 562-573 is EDP's wheeled way south |
| n_mid | `hulk_road_n` | vehicle prop `car_burnt`, husk | `[[526, 690], [528, 690], [528, 694], [526, 694]]` | wreck on the east verge |
| n_mid | `bales_n_2` | bales prop `hay_bales` | `[[400, 700], [404, 700], [404, 702], [400, 702]]` | bales in `field_n` |
| n_mid | `wall_n_paddock` | wall | `[[528, 628], [584, 628]]` | paddock wall north-east of the village, south of `track_ridge` |
| n_mid | `orchard_village_n` | forest (orchard) | `[[452, 606], [496, 606], [496, 646], [452, 646]]` | the village's north orchard (its south twin was dropped for balance, §6.3) |
| n_west | `orchard_farm_n` | forest (orchard) | `[[168, 432], [244, 432], [244, 476], [168, 476]]` | the farm's north orchard, mirror of the south one |
| n_west | `hedge_farm_nw_w` | hedge | `[[150, 530], [200, 530]]` | boundary row between `wood_nw` and the farm |
| n_west | `hedge_farm_nw_e` | hedge | `[[214, 530], [258, 530]]` | its east half; gap x 202-213 |
| n_east | `hedge_ne_north_w` | hedge | `[[640, 860], [700, 860]]` | splits `field_ne`; first cover on the ridge approach |
| n_east | `hedge_ne_north_e` | hedge | `[[714, 860], [820, 860]]` | its east half; gap x 702-713 for EDP's vehicle park |
| n_east | `copse_ridge` | forest (copse) | `[[834, 690], [876, 686], [878, 734], [838, 744]]` | copse on the crest east of the ridge point |
| n_flank | `hedge_marsh_n` | hedge | `[[636, 668], [680, 668]]` | along the marsh's north edge: EDP's east flank from the ridge to the village (east half only, for balance, §6.3) |

### 3.3 Totals and rules kept
- **Added:** 18 hedges, 2 walls, 9 copses and 4 orchards (`forest`, 8,718 cells: 22,910 → 31,628), 2
  buildings, 4 wrecks, 4 bale stacks, 1 gateway (24 new `track` cells). No lone tree moves or goes: every
  polygon and line is drawn clear of the 139 trees (a tree may not stand on forest or a feature, validator).
- **Gaps:** every gap meant for wheels is ≥ 3 cells (6 m) wide (`maps.md` "Gateways"); boundary rows stop 2 to
  4 cells short of the road, so the road's verge stays open on both sides and nothing new is tight for a
  vehicle on the road (`vehicles.md` §9.3).
- **Spawns:** every new feature cell is ≥ 100 m (Chebyshev, cell to cell) from every demo spawn, and every new
  prop ≥ 40 m from every scenario spawn (`maps.md` "Demo scenario", `props.md` §4 rule 2; validator). Copses and
  orchards are terrain, so they may come closer; none covers a spawn point.
- **Why forest for orchards:** the sim has no orchard class. `forest` gives light cover and blocks sight after
  50 m, which is near enough for a 40-50 m orchard block; it also stops wheels and slows tracks (×3.0), which an
  orchard of old standards does too in practice (§7).
- **Hold-wall** (`scenario_hold_wall.json`: ADC on `wall_east_field`, EDP from the north-west): the east
  orchard stands 40 m north of the wall, the south paddock wall's corner 30 m south-west of it; the scenario's
  hash moves (§8).

## 4. What it does to each approach (main `f1330de` data → this data)
| Approach | Path length | Within 15 m of cover | Longest open crossing |
| --- | --- | --- | --- |
| ADC west → farm | 235 → 246 m | 17.8 → **85.8 %** | 194 → **38 m** |
| ADC centre-west → village | 389 → 376 m | 36.2 → **92.4 %** | 157 → **24 m** |
| ADC centre-east → village | 390 → 377 m | 35.7 → **90.8 %** | 162 → **24 m** |
| ADC east → ridge | 622 → 610 m | 25.5 → **74.5 %** | 391 → **50 m** |
| EDP west → farm | 529 → 531 m | 65.1 → **79.4 %** | 126 → **40 m** |
| EDP centre-west → village | 377 → 388 m | 18.1 → **78.0 %** | 315 → **44 m** |
| EDP centre-east → village | 378 → 378 m | 18.1 → **76.3 %** | 316 → **38 m** |
| EDP east → ridge | 169 → 159 m | 39.0 → **76.6 %** | 58 → **43 m** |

**Flank routes onto the village** (two per side, both meet the targets):

| Flank route | Within 15 m of cover | Longest open crossing |
| --- | --- | --- |
| ADC west: farm → village west edge | 64.7 → **87.1 %** | 101 → **35 m** |
| ADC east: (820, 60) → village east edge | 46.8 → **91.6 %** | 143 → **30 m** |
| EDP west: (300, 964) → village west edge | 89.6 → **89.6 %** | 33 → **33 m** (already met; `wood_nw` and `field_w`) |
| EDP east: ridge → village east edge | 54.7 → **80.2 %** | 131 → **33 m** |

Over the whole map, the cells within 15 m of a cell with cover against straight north rise from 38.4 % to
57.4 % (against straight south: 38.3 % to 57.7 %): the open meadow is still there, between the routes, where a careless squad still pays.

## 5. Vehicles, paths and buildings (checked on the new map)
### 5.1 Vehicle routes
Cheapest route length from each vehicle park (ADC (264, 100), EDP (710, 920)) to each point, same costs as
§2.3 with `mult_wheeled` / `mult_tracked` (farm measured to its gate, (230, 430)):

| Route | Wheeled | Tracked |
| --- | --- | --- |
| ADC → farm | 350 → 350 m | 344 → 344 m |
| ADC → village | 626 → 645 m (+3 %) | 523 → 523 m |
| ADC → ridge | 955 → 973 m (+2 %) | 850 → 850 m |
| EDP → farm | 877 → 896 m (+2 %) | 800 → 800 m |
| EDP → village | 558 → 577 m (+3 %) | 482 → 482 m |
| EDP → ridge | 333 → 364 m (+9 %) | 208 → 208 m |

The road, `track_farm` (now with a fourth gateway) and `track_ridge` are untouched; wheels reach the road's north
end, the farm yard and the ridge point from the road's south end. EDP's wheels to the ridge go round the new
`field_ne` row by its x 702-713 gap: +31 m, the largest change, inside the 10 % target.

### 5.2 Foot
No new entry blocks foot movement except the two barns (impassable, as every building). Hedges cost ×4.0 and
walls ×3.0 to cross (`maps.md` §4), so the cheapest foot paths of §4 bend round row ends and through gaps where
that is cheaper; their lengths move by −13 to +11 m.

### 5.3 Spawn and scenario checks
The validator passes on the new data (spawn clearance, prop rings, door cells, trees, garrison slots). The
slice's, demo's, hold-wall's and the battle example's forces are where they were.

### 5.4 The two field barns
| b | id | height | cells | floors | capacity | facade cells | slots | door cells |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 13 | field_barn_e | 7 | 24 | 2 | 8 | 16 | 32 | 20 |
| 14 | field_barn_n | 7 | 24 | 2 | 8 | 16 | 32 | 20 |

The same 12 × 8 m small barn as `village_barn` (research 40 §2), so the same row as it in `buildings.md` §3.
Construction as `village_barn` (`brick_250` below 2.5 m, boards above, steel sheet roof). Dressing: look
`barn_farm`, front S, a big door S, a door N, entry windows E and W at the door cell nearest each side's middle.
A barn holds 8 men (most of a rifle squad, or a gun team); an AI or a player may garrison it as an outpost.

## 6. Balance (measured)
Scratch build of main `f1330de` (`simcore/`), stock `simcli`, AI v AI, 36,000 ticks. "Main" is main's data;
"cover" is main's data with this change's `map.json` and `dressing.json`. A share is of decided matches.

### 6.1 Slice (`--scenario slice`, seeds 1-1,800 in three sets of 600)
| Data | ADC / EDP / draw | ADC share of decided | per 600-seed set | length mean / median (min) | ends: tickets / annihilation / time |
| --- | --- | --- | --- | --- | --- |
| main | 875 / 923 / 2 | **48.7 %** | 51.5 / 44.8 / 49.7 | 18.3 / 17.8 | 1,475 / 264 / 61 |
| cover | 821 / 979 / 0 | **45.6 %** | 47.8 / 42.7 / 46.3 | 18.6 / 17.9 | 1,690 / 68 / 42 |

- Inside the slice's 40/60 bar (`slice.md`) and the 44-52 % band for a new lever (`slice.md` §9.10). It moved
  toward EDP in every set (−3.7, −2.1, −3.4 points); 713 of the 1,800 seeds change winner.
- **Fewer wipe-outs:** games ending in annihilation fall from 264 to 68; more go to the ticket count. With cover
  on the way in, squads that are caught survive to fall back: the fights last longer and kill less, which is
  what the PO asked of #809 and #810 too. Length is unchanged (+0.3 min mean).
- Where the points end (seeds 1-600, owner at the end, ADC / EDP): farm 590 / 6 → 563 / 28, village 288 / 288 →
  281 / 309, ridge 125 / 473 → 101 / 499. EDP's ridge holds better: its crest copse and the y 652 rows give the
  defender cover too.
- Seed 1 (CI's `simcli-slice` line): main ADC by annihilation at tick 16,407, hash `020edf5ce0ed6806`; cover
  EDP on tickets at tick 20,800, hash `b3acd4fa0fcc0b84`.

### 6.2 Demo (`--scenario demo`, seeds 1-200)
| Data | ADC / EDP / draw | ADC share of decided |
| --- | --- | --- |
| main | 113 / 75 / 12 | 60.1 % |
| cover | 102 / 87 / 11 | 54.0 % |

`T-AI-12` (`simcore/tests/test_commander.cpp`: demo, both sides AI level normal, seeds 1-40, each side ≥ 35 % of
decided) is not the same world as `simcli --scenario demo`: the test's World has the grid and the victory rules
but no buildings, trees or start zones. Measured in the test's own world (a scratch copy of the test with the
seed range and map file from the environment; its 1-40 figures equal the real test's):

| Data | T-AI-12 seeds 1-40: ADC / EDP / draw | seeds 1-200 | EDP share (1-200) | blocks of 40 under 35 % EDP |
| --- | --- | --- | --- | --- |
| main | 23 / 15 / 2 | 122 / 68 / 10 | 35.8 % | 2 of 5 |
| cover | 19 / 18 / 3 | 106 / 85 / 9 | 44.5 % | 1 of 5 |

Passes (the full `ctest` on the data branch, §8, gives the same 19 / 18 / 3). The demo has no balance bar beyond
T-AI-12 (`map01-plots.md` §6.2).

### 6.3 Ablations
The first draft of this spec (§3 plus a village south orchard `orchard_village_s`
`[[452, 396], [496, 396], [496, 436], [452, 436]]` and a paddock hedge `hedge_s_paddock` `[[330, 372], [502, 372]]`,
without `bales_s_road` and `hulk_road_s3`) met every cover target but took the slice to 34 % ADC (seeds 1-1,200:
400 / 800). Slice seeds 1-300, each row leaving one group of the draft out:

| Variant | ADC / EDP / draw | ADC share |
| --- | --- | --- |
| main | 146 / 154 / 0 | 48.7 % |
| first draft | 104 / 196 / 0 | 34.7 % |
| without s_west / s_east / s_flank / w_flank (one at a time) | 99-109 of 300 | 33.0-36.3 % |
| without n_west / n_east / n_flank (one at a time) | 86-107 of 300 | 28.7-35.7 % |
| without n_mid (EDP's centre cover) | 72 / 228 / 0 | 24.0 % |
| **without s_mid** (ADC's centre cover) | 160 / 140 / 0 | **53.3 %** |
| without one part of s_mid: the two start copses / the field-splitting hedges / the four props / the paddock hedge and wall / the orchard | 95 / 111 / 97 / 116 / 100 of 300 | 31.7 / 37.0 / 32.3 / 38.7 / 33.3 % |
| without the orchard and the paddock wall | 98 / 202 / 0 | 32.7 % |
| without the orchard, the paddock hedge and the paddock wall | 144 / 156 / 0 | 48.0 % |
| without the orchard and the paddock hedge, plus `bales_s_road` and `hulk_road_s3` (the first fix) | 145 / 155 / 0 | **48.3 %** |

So the shift came from two entries acting together: the orchard against the village's south wall and the
paddock hedge across the whole south approach 78 m out. Taking out the orchard alone, or the paddock hedge with
its wall, gives ADC back at most 4 points; the orchard and the hedge together give back 13. With them, EDP ended
holding the village in 388 of 600 games against 288 on main (seeds 1-600). Not traced further: the soldier rules are about to change (#816, #821-#823), and the replacement keeps every target (§4)
with two point covers, a bale stack and a wreck, on the road's verges where the paddock hedge's road end was.
The north's centre pieces stay: without n_mid ADC does worse still (24.0 %). **Fun first:** the village keeps an
orchard on its north side only; real villages are not symmetrical either.

**The second fix (T-AI-12).** With that, the slice was 45.7 % (1,800 seeds), but `ctest` on the data failed
T-AI-12: EDP won 11 of 40 in the test's world (§6.2). The same group ablations there (seeds 1-200, EDP share;
the full marsh hedge `[[584, 668], [680, 668]]` in place):

| Variant | EDP share |
| --- | --- |
| with the full marsh hedge | 30.9 % |
| without s_west / s_mid / s_east / s_flank / w_flank (one at a time) | 28.3-33.0 % |
| without n_west / n_east | 32.5 / 31.1 % |
| without n_mid | 41.8 % |
| without n_flank (`hedge_marsh_n`) | 52.6 % |
| marsh hedge west half `[[584, 668], [628, 668]]` | 38.6 % (slice seeds 1-600: 47.3 % ADC) |
| marsh hedge east half `[[636, 668], [680, 668]]` (**this spec**) | 44.5 % (slice seeds 1-600: 47.8 % ADC) |

Not traced; the hedge lay across EDP's way round the marsh to the village's east side. Its east half still gives
EDP's east flank its cover (§4) and costs the slice nothing.

## 7. What the sim cannot show yet (Post-slice)
The issue names ditches, sunken lanes and ground folds. The sim has none of them: its features are hedge, wall,
building and hulk (plus the five props), and line of sight is 2D, so relief is drawn but not ruled (`maps.md`
"Why each feature is there"). What this spec does instead, and what each would need:

| Real thing | Here | What the sim would need |
| --- | --- | --- |
| Drainage ditch | not placed | a `ditch` feature row: heavy cover to a man *in* it from every side, no sight block, ×2 foot, wheels 0, tracks ×2 (a feature type, `combat.md` "Map features", plus drawing) |
| Sunken lane | the boundary rows and paddock wall give the same bounds; no lane is sunk | a lane that is a `track` with a `ditch`-like floor and hedge-banks: the two above together |
| Ground fold, dead ground | not placed; the ridge stays drawn only | height in line of sight (a man below the line from eye to eye is hidden) |
| Orchard | `forest` polygons (§3.3) | an `orchard` terrain class: light cover, sight through ~100 m, wheels slowed, not stopped |

Filed as one design issue in `Post-slice` (§8): which of these is worth building, in what order, and the rules.

## 8. Applying it (follow-ups)
The data is ready on branch `feature/811-map01-cover-data` (one commit on top of this spec): the §3 entries in
`data/maps/greybox_01/map.json` and `dressing.json`, and the design-doc numbers they move (`maps.md` T-MAP-6,
`buildings.md` §3, `props.md` T-PROP-6, `construction.md` §9.1 and T-CON-6, `destruction.md` §16). The validator
passes on it. It does not travel with this spec because it moves literals that `simcore/tests` and
`tools/data/test_validate.py` hard-code, which the design lane does not own (same split as #685, #698).

- **#828 (`role:sim`, M5 Slice):** land the branch with its test literals. Six `ctest` cases fail on it, all on
  literals: T-MAP-6/T-VPATH-4 (the T-COVER-1 counts), T-PROP-6 (53 entries, vehicle 27, bales 14), T-BLD-1 and the
  static-table test (15 buildings, rows 13 and 14 as §5.4), T-CON-6 (the barns are `boards_on_frame` on a
  `brick_250` floor 0), T-DESTR-17 (the four new wrecks start in state husk, as `village_car_burnt`). Five
  `tools/data` cases fail on the same literals (two `Garrison`, three `Props`); those are the lead's. The issue
  carries the full list, the moved reference hashes and the engine test gate. T-AI-12 passes on the branch
  (19 / 18 / 3).
- **Hashes:** the ten map-01 reference runs move; `simcli`, `-armed`, `-demo`, `-duel` and `pathbench` do not
  read map 01. Seed 1 slice: `020edf5ce0ed6806` → `b3acd4fa0fcc0b84`.
- **Unreal:** nothing to build. The sim world already hands Unreal its buildings, props, trees and features, so
  the barns, wrecks and bales show in the grey box when #828 lands. Copses, orchards and barn models are the art
  owner's dressing (§10).
- **#829 (`role:design`, Post-slice):** ditches, sunken lanes, ground folds and orchards as sim ground (§7).

## 9. Tests the data must pass
- **T-COVER-1 (cells and entries):** map 01 loads with terrain open 183,241, field 36,977, forest 31,628,
  urban 5,874, marsh 2,210, road 1,573, track 561, water 80; features building 609, hedge 1,945, wall 443;
  53 prop entries with prop cells vehicle 27, bales 14 (pile 14, shed 24, fence 213 unchanged); 139 trees;
  15 buildings. The `maps.md` T-MAP-6 probes and gateway cells are unchanged, plus
  the new gateway: `hedge_w_mid` has no feature at (175, 238..242) and hedge at (175, 237) and (175, 243).
- **T-COVER-2 (buildings):** `field_barn_e` and `field_barn_n` as §5.4; every dressing entrance is a door cell
  on its side.
- **T-COVER-3 (reach):** a wheeled vehicle reaches the road's north end (262, 511), the farm yard (106, 196) and
  the ridge point's cell (345, 360) from (250, 0); every dressing entrance is reachable on foot from road cell
  (255, 200).
- **T-COVER-4 (balance):** T-AI-12 as written passes; the slice soak stays inside `slice.md`'s 40/60 bar.
- **T-COVER-5 (the measure, design-side):** `python3 docs/research/44-map-cover-oracle.py` (§2) on the landed data prints the §4
  and §5.1 tables.
  This is the design lane's check, not a sim test.

## 10. Art (Codex dresses what the data places)
Presentation only; nothing here feeds the sim. `dressing.json` gains:
- area **`copses`** (the nine copses): the woods' mix and densities, smaller;
- area **`orchards`** (the four orchards): `tree_fruit` 400 per ha in north-south rows 5 m apart, 10 % missing,
  a few `snag_dead`, `grass_rough` under;
- area **`field_cover`** (the two paddock walls and the two barns): `wall_fieldstone` on the wall cells, a
  muddy apron round the barn doors;
- **`hedges`**: the 18 new rows join its `where` (field hedges with standards, wire, verge);
- **`main_road`**: `car_burnt` ×4 on the verges; **`open_ground`**: `hay_bales` ×4;
- **`buildings`**: the two barns, look `barn_farm`.

What is left for the art owner: the copses and orchards as planted ground (the dressing plan places them), the
two field barns as models (the small barn of #696 fits), the four wrecks and four bale stacks from the existing
kit. No new asset type is needed.

## 11. How it fits the soldier drills (#820)
#820 specifies the automatic drills (react to contact, covering fire and bounding, smoke, casualty drag). Bounding
needs the next covered stop within reach; this map puts one within 60 m on every approach and within 15 m of
70 % or more of each path, so a bound rule with a reach of that order always finds a stop. Wrecks (§3) are the
kind of cover the Defilade reference shows soldiers using. The rule that would make the AI *choose* the covered
route over the cheapest one (a path cost for uncovered cells) is #820's or a later AI issue's, not this map's;
§2's "covered route" variant of the oracle (exposed cells cost ×3) already finds routes 77-100 % covered on every
approach of the new map (oracle output on the data branch: ADC west 85.8, centre-west 100, centre-east 100,
east 96.4; EDP west 96.7, centre-west 93.2, centre-east 93.3, east 76.6 %; the four flanks 86.2-100 %).
