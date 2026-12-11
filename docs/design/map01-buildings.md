# Map 01 buildings: outlines and massing that read as houses, barns and a church (#667)

*New footprints, heights and roof parts for map 01's 11 buildings, plus two rule numbers that keep the garrison
and damage game as it was. Background, proportions and sources: `docs/research/38-village-building-massing.md`.
The data is applied in follow-up #676 (it moves hard-coded map 01 numbers in `simcore/tests` and
`tools/data/test_validate.py`, which other lanes own); this page is the spec it implements.*

Design aim: **at the game camera a house reads as a house before any texture loads.** Massing is read first
(PO on run 19, 2026-12-11: "a 4 year old's drawing"). Real proportions are used where they cost the game
nothing. Where they would cost something (fewer men per house, weaker houses), a rule number moves so the
battle plays as before. **Realistic:** plan sizes, heights, roof forms. **Fun first:** capacity per house and
structure points per house are kept on purpose (§4).

## 1. What the footprints are for (measured on main before this change)
| Use | Where | What depends on the outline |
| --- | --- | --- |
| Garrison capacity | `buildings.md` §1, §3 | `capacity = min(24, cells × 4 × floors / m2_per_soldier)`; slots = facade cells × floors; door cells |
| Structure points | `buildings.md` §19 | `SP = cells × floors × points_per_cell_floor` |
| Sight and movement | `maps.md` §4, `combat.md` §1.2 | building cells are opaque and impassable |
| Capture points | `scenarios.md` §3 | a garrison holds a point when the point's circle covers its slots |
| Scenarios naming buildings | `battle_assault_example.json` | `village_house_1` holds 8 + 3 men and `farmhouse` 8 at tick 0 (capacity ≥ 11 and ≥ 8) |
| Dressing | `dressing.json` → `buildings` | one entrance per side, on a door cell of that side (`map01-dressing.md` §2.5) |
| Props, walls, hedges, fences, trees | `map.json` | must not share a cell with a building (all checked, §5) |

`scenario_slice.json`, `scenario_demo.json` and `scenario_hold_wall.json` do not name buildings. Their points
(farm (206, 385), village (512, 520), ridge (690, 720), all r 30 m) and their spawns do not move.

## 2. Massing parts (`dressing.json` → `buildings[].parts`)
A building is drawn from 1–6 **parts**: rectangular blocks (a near-rectangle when the building is turned),
each with its own eaves, ridge and roof form. Presentation only: the sim still reads the map polygon and
`height_m`.

| Key | Meaning |
| --- | --- |
| `name` | unique within the building: `house`, `wing`, `nave`, `tower`, ... |
| `polygon` | map metres, integer corners on the 2 m grid |
| `eaves_m` | wall top above the ground (a tower: top of the belfry) |
| `ridge_m` | highest point of the part (a tower: spire tip); at least `eaves_m` |
| `roof` | `gable` and `hip`: ridge on the part's long axis. `mono`: one slope, falling away from `parts[0]` (on `parts[0]` itself, toward the back). `flat`: behind a parapet at `ridge_m`. `spire`: a square tower with a pyramid spire |

Rules the data keeps (the schema checks the shapes; validator issue #675 adds 1 and 2):
1. the parts' cells (rule P, `maps.md` §1) **tile** the building's cells: every building cell is in exactly
   one part;
2. `parts[0]` is the **main range**, and its `ridge_m` equals the building's `height_m`, so floors and
   capacity follow the part the player reads as "the house";
3. each side's entrance (`map01-dressing.md` §2.5) is the middle door cell of that side **of `parts[0]`**,
   or of the whole building when `parts[0]` has no door cell on that side. The front door is on the house,
   not on the woodshed. On map 01 every side of every main part has door cells.

## 3. The buildings (before → after)
Plan: the outline's bounding size, or the parts. Cells, floors, capacity, facade cells, slots and door cells
are from the validator's own rasteriser (`tools/data/map_checks.py` `building_table`, the same rules the sim
uses; the scratch build's `T-BLD-1` reproduces them). Capacity uses the new `m2_per_soldier` 24 (§4).

| b | id | before: plan, height | after: parts (plan m, eaves / ridge m, roof) | height_m | cells | floors | capacity | facade | slots | doors |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 0 | farmhouse | 20 × 14, 8 | house 16 × 8 (6 / 9 gable, E-W) + wing 8 × 6 to the south (3.5 / 6.5 gable): an L round the yard | 8 → 9 | 70 → 44 | 2 | 14 → 14 | 30 → 25 | 60 → 50 | 34 → 29 |
| 1 | farm_barn | 30 × 20, 9 | barn 26 × 12 (5 / 10 gable, E-W) | 9 → 10 | 150 → 78 | 2 | 24 → 24 | 46 → 34 | 92 → 68 | 50 → 38 |
| 2 | farm_shed | 16 × 12, 4 | implement shed 12 × 8 (3 / 4.5 mono) | 4 → 4.5 | 48 → 24 | 1 | 4 → 4 | 24 → 16 | 24 → 16 | 28 → 20 |
| 3 | village_house_1 | 22 × 12, 7 | house 12 × 8, gable to the street (6 / 9) + wing 8 × 6 behind (3 / 6) | 7 → 9 | 66 → 36 | 2 | 13 → 12 | 30 → 23 | 60 → 46 | 34 → 27 |
| 4 | village_house_2 | 18 × 14, 7 | house 8 × 12, eaves to the street (6 / 9, ridge N-S) + wing 10 × 6 behind (3 / 6) | 7 → 9 | 63 → 39 | 2 | 12 → 13 | 28 → 25 | 56 → 50 | 32 → 29 |
| 5 | village_church | 32 × 16, 12 | nave 18 × 10 (9 / 14 gable) + west tower 6 × 6 (18 / 26 spire) + chancel 6 × 6 (6 / 10 gable) | 12 → 14 | 128 → 63 | 3 | 24 → 24 | 44 → 32 | 132 → 96 | 48 → 36 |
| 6 | village_house_3 | 20 × 14, 7 | house 10 × 12, eaves to the street (6 / 9) + wing 10 × 6 behind (3 / 6) | 7 → 9 | 70 → 45 | 2 | 14 → 15 | 30 → 27 | 60 → 54 | 34 → 31 |
| 7 | village_house_4 | 20 × 14, 7 | house 12 × 8, gable to the street (6 / 9) + wing 8 × 6 behind (3 / 6) | 7 → 9 | 70 → 36 | 2 | 14 → 12 | 30 → 23 | 60 → 46 | 34 → 27 |
| 8 | village_shop | 24 × 14, 8 | shop 10 × 14 on the street (7.5 / 8 flat, 2 storeys) + store 8 × 8 behind (3.5 / 4.5 mono) | 8 | 84 → 51 | 2 | 16 → 17 | 34 → 27 | 68 → 54 | 38 → 31 |
| 9 | village_house_5 | 20 × 15 turned, 7 | house ≈ 12 × 7.6 turned like before (6 / 9 hip) + wing ≈ 8.9 × 5.4 behind (3 / 6) | 7 → 9 | 75 → 37 | 2 | 15 → 12 | 28 → 24 | 56 → 48 | 32 → 28 |
| 10 | village_workshop | 30 × 18, 6 | hall 20 × 12 (4 / 6 gable) + office 6 × 8 at the street (5.5 / 6 flat) | 6 | 135 → 72 | 1 | 13 → 12 | 44 → 33 | 44 → 33 | 48 → 37 |

Parts never overlap (§2 rule 1), so cells add up: `village_house_1` is 12 × 8 m (24 cells) + 8 × 6 m (12) =
36. Totals: building cells **959 → 525**; capacity **163 → 159**. Every house holds a 9-man rifle squad and a
3-man gun team (12 or more), as `buildings.md` §3 promises. The church and the barn still hold 24. Every
building still has facade cells ≥ capacity (validator, `buildings.md` §19.15).

**Polygons (map metres, as written to `map.json`).**

| id | polygon |
| --- | --- |
| farmhouse | `[[176,394],[184,394],[184,400],[192,400],[192,408],[176,408]]` |
| farm_barn | `[[208,364],[234,364],[234,376],[208,376]]` |
| farm_shed | `[[178,362],[190,362],[190,370],[178,370]]` |
| village_house_1 | `[[478,462],[498,462],[498,470],[486,470],[486,468],[478,468]]` |
| village_house_2 | `[[480,486],[498,486],[498,498],[490,498],[490,492],[480,492]]` |
| village_church | `[[464,526],[470,526],[470,524],[488,524],[488,526],[494,526],[494,532],[488,532],[488,534],[470,534],[470,532],[464,532]]` |
| village_house_3 | `[[488,556],[498,556],[498,568],[478,568],[478,562],[488,562]]` |
| village_house_4 | `[[526,468],[538,468],[538,470],[546,470],[546,476],[526,476]]` |
| village_shop | `[[526,494],[536,494],[536,500],[544,500],[544,508],[526,508]]` |
| village_house_5 | `[[528,531],[539,526],[547,522],[549,527],[541,531],[542,533],[531,538]]` |
| village_workshop | `[[526,562],[552,562],[552,574],[532,574],[532,570],[526,570]]` |

The parts' polygons, eaves and ridges are in `dressing.json` (§2). The four entrances of each building move
onto the new outline by rule 3 of §2; the cells are in the data.

**Why these shapes.**
- **Street line kept.** The west row's fronts stay at x 498 and the east row's at x 526, so the street, its
  verges and the cars on it do not move. Each house keeps its street front and gives up ground at the sides
  and back (§5).
- **Mixed roofs.** Two houses turn their gable to the street (1, 4), two their eaves (2, 3), and house 5
  keeps its turn and gets a hip roof. A row of identical blocks is what made run 19 read as a scheme.
- **The church becomes a church.** A west tower (the landmark, seen over the roofs from both start lines)
  with the door in its west face, a nave and a lower chancel. The nave's eaves are 9 m so the church look's
  upper window tier (7.2–8.6 m, `map01-dressing.md` §6) fits under them; its ridge, and so `height_m`, is
  14 m. The tower is drawn to 26 m, but the sim does not see it: `height_m` gives floors, and `max_floors`
  caps the church at 3 either way (14 / 3.5 = 4). Making the tower a higher observation post is the
  "height LOS" item of `maps.md`, not this issue.
- **The farm is a yard.** The farmhouse's wing and the barn face each other across the yard. The shed is an
  open-fronted implement shed. The farm track still ends at the yard between them.

## 4. Two rule numbers (`combat_rules.json`)
| Key | Before | After | Why |
| --- | --- | --- | --- |
| `garrison.m2_per_soldier` | 40 | **24** | keeps "a squad and a gun team per house" (research §4). With 40, a 12 × 8 m house with a wing holds `36 × 4 × 2 / 40` = **7** |
| `building_damage.points_per_cell_floor` | 1 | **2** | keeps the rounds and charges it takes to bring a building down (research §5). With 1, `village_house_1` would have SP 72 and fall to 4 tank rounds instead of 7 |

Worked example, `village_house_1` after: 36 cells, 2 floors. Capacity `min(24, 36 × 4 × 2 / 24)` = **12**.
SP `36 × 2 × 2` = **144**. States at `100 × D ≥ min_pct × 144`: D = 22 / 58 / 101 / 144 for states 1–4
(was 20 / 53 / 93 / 132). Tank HE (20 a round in the footprint): `light` after round 2, `structural` after 3,
`partial_collapse` after 6, ruined after 8 (was 1 / 3 / 5 / 7). Breaching charges (60): `structural` after 1,
`partial_collapse` after 2, ruined after 3 (unchanged).

SP before → after: farmhouse 140 → 176, barn 300 → 312, shed 48 → 48, house_1 132 → 144,
house_2 126 → 156, church 384 → 378, house_3 140 → 180, house_4 140 → 144, shop 168 → 204,
house_5 150 → 148, workshop 135 → 144.

**Test fixtures.** B0 and the other test buildings of `buildings.md` §15 and §19.13 keep their written
numbers by running with the old values, `m2_per_soldier` 40 and `points_per_cell_floor` 1, set in the test.
B0 is a rules fixture, not a map building, and its numbers are not re-derived.

## 5. Plots: walls, hedges, fences, props, trees
Checked with the oracle (no building cell shares a cell with any other feature, road, track, water or tree;
nothing else touches a building):
- **No prop, wall, fence or hedge moves.** Every one of them was placed outside the old, larger outlines, so
  they are all still outside. The wings reach back to about the old back walls (west row x 478–480, house_4
  x 546), so the garden fences (west x 453–473, east x 553/557–577) and woodpiles still mark back plots of the
  same depth. The ground the houses gave up is side yards between neighbours (0–4 m more on a side) and, for
  the shop and the workshop, 8 m more yard behind. `village_car_drive` (500–504, 476–478) stands on the verge
  between house_1 and the road, as before.
- **Churchyard.** Clear ground between wall and church (wall at x 458 / 502, y 514 / 544): west 6 m (3
  cells) to the tower, east 8 m (4) to the chancel, south 10 m (5) and north 10 m (5) to the nave (was west
  and south 2 cells, east 3, north 4). A squad lining the wall has room behind it, and the two churchyard
  limes (y 538–540) stand in the north strip.
- **Farmyard.** The east-west gap from the farmhouse to the barn is 16 m (was 10). The tractor, trailer, car,
  woodpiles and the manure heap keep their places; the yard trees (187, 388) and (194, 355) stay clear of
  every building.

## 6. What it changes in the battle
![Village and farm, before and after, top-down](img/map01-buildings-before-after.svg)

**Screening.** Building cells as a share of the village box (x 450–580, y 440–600): 13.3 % → **7.3 %**.
East-west 2 m rows that cross a building: 44 → 35 of 80. North-south columns: 34 → 30 of 65. Farm (wall
box): 19.1 % → 10.4 %. The village is more open between houses. The houses still screen the street, and the
points' circles cover the same buildings as before:

| Point (r 30 m) | Facade cells inside the circle, before | after |
| --- | --- | --- |
| farm (206, 385) | farmhouse 18/30, barn 32/46, shed 12/24 | farmhouse 14/25, barn 28/34, shed 9/16 |
| village (512, 520) | house_2 6/28, church 18/44, shop 11/34, house_5 13/28 | house_2 4/25, church 12/32, shop 13/27, house_5 15/24 |

**Slice, AI v AI** (`simcli --scenario slice --ai 0,1 --ticks 36000`, seeds 1–1,800 in three disjoint sets of
600; main `398ccee` sim and data, against the same build with this change's map, dressing and rules). Results
are in §6.1.

### 6.1 Slice results
| Data | ADC / EDP / draw | ADC share of decided | per 600-seed set | length mean / median (min) | end reason |
| --- | --- | --- | --- | --- | --- |
| main (before) | 839 / 961 / 0 | **46.6 %** | 48.0 / 46.0 / 45.8 | 17.8 / 17.7 | annihilation 315, tickets 1,447, time 38 |
| this change (map, dressing, both rule numbers) | 938 / 859 / 3 | **52.2 %** | 51.8 / 52.7 / 52.1 | 18.8 / 18.0 | annihilation 283, tickets 1,420, time 97 |

Rows are all 1,800 seeds. A share is of decided matches (draws left out). "time" is a match decided on
tickets when the 30-minute clock runs out.

- **Balance moves toward even**, from 46.6 % to 52.2 % ADC, well inside the slice's 40/60 bar (`slice.md`). It
  moved the same way in every set: +3.8, +6.7 and +6.3 points. 749 of the 1,800 seeds change winner.
- **Matches run about a minute longer** (mean 17.8 → 18.8 min), and 59 more go to the clock. With more open
  ground between houses, a village fight takes longer to settle.
- **Ablation: the outlines do it, not the damage number.** The same map with `points_per_cell_floor` left at 1
  (and the church at 12 m) gives the same totals. 1,796 of the 1,800 seeds have the same winner and end tick.
  The 4 seeds that differ are the only ones where the damage number changed the result. The church's
  height does not change its floors (3 either way).
- Seed 1 (CI's `simcli-slice` command): main ADC on tickets at tick 28,320, hash `9b00f37994144fdd`; this
  change EDP on tickets at tick 21,200, hash `326699a705456e66`. To reproduce, check out branch
  `feature/667-map01-data` at `cbc8eb3` (main `398ccee` + the data) and run the `simcli-slice` line of
  `.github/workflows/simcore.yml`.

**Sim tests on the scratch build (main `398ccee` + the data of `feature/667-map01-data`).** The behaviour
checks pass with the new map and rules: T-AI-2 (village taken in all 10 seeds), T-AI-12 (seeds 1–40: ADC 21,
EDP 17, 2 draws; village captured in 33 of 40; no squad over 2/3 of the kills more than twice), T-SLICE-2
(seed 1 decided by tickets at tick 21,200 with a village capture), the map-01 pathmove bound (largest
follower-goal gap 30 m of 60), and the `scenario advance` fire check. What fails is hard-coded numbers only (§7).

## 7. Applying it (follow-ups)
- **#676 (`role:sim`):** the data commits on branch `feature/667-map01-data` (`map.json`,
  `dressing.json` with `parts`, `combat_rules.json`, the dressing schema, and the design-doc numbers that
  depend on them) plus the test literals they move. In `simcore/tests`, 25 test cases fail on the scratch
  build (main `398ccee` + the branch's data at `cbc8eb3`), in three groups:
  - **4 map literals:** T-BLD-1 (the §3 table), T-MAP-6 and T-PROP-6 (959 → 525 building cells), and the
    map-loader LOS test (its cell (240, 230) is now open ground; (245, 232) is in house_1);
  - **2 rule-load literals:** the garrison and building-damage load tests (`m2PerSoldier` 24,
    `pointsPerCellFloor` 2);
  - **19 fixture tests** on B0 and other test buildings: T-BLD-2, T-BLD-7 (2 cases), T-BLD-13 to -20 (8),
    T-DESTR-12 (2 cases), T-DESTR-13 to -15 (3), T-ENG-1, T-ENG-10 and the max-clamp test. They run with the
    old values, §4. (Measured with `points_per_cell_floor` left at 1, the count is 12: the damage number
    adds 13 damage-fixture cases.)

  In `tools/data/test_validate.py`, 5 tests fail (the map-01 table, facades, entrances and window slots); they
  need the lead's OK, since `tools/data/` is the lead's.
- **#675 (`role:lead`, Post-slice):** validator checks 1 and 2 of §2 (parts tile the footprint;
  `parts[0].ridge_m` = `height_m`).
- **Art run:** rebuild the 11 models from `parts` (eaves, ridge, roof form) on the new outlines. Upper-floor
  windows fit under 6 m eaves (research §3). `Source/` does not change here.
- **Reference hashes that move** when the data lands: every run that reads `data/`. The two rule numbers
  are part of the hashed rules, so even runs without map 01 move. Measured on the scratch build: `simcli-armed`
  `dc3cea21d73b3ec7` → `6bd185dfacae334a`, `simcli-demo` `c385e4c7bca87fbc` → `cc5221c141bd80a7`,
  `simcli-duel` `193912efe09a96b2` → `29240ac58bb6398b`, `simcli-slice` `9b00f37994144fdd` →
  `326699a705456e66` (§6.1). The other map-01 runs move too: `simcli-map`,
  `simcli-advance`, `simcli-hold-wall`, `simcli-smoke`, `simcli-ai`, `simcli-delegate`,
  `simcli-village` and `simcli-breach`. Unchanged: `simcli` without `--data` (`5c1ed59a9d5f88db`) and
  `pathbench`. Every design-doc hash quoted for a map-01 or data run (`slice.md`, `opponent-ai.md`,
  `vehicles.md`, `maps.md`) is history: each names the build it came from. The lead re-runs them.

## 8. Tests the data must pass
- **T-M01B-1 (table):** loading map 01 with the shipped rules gives §3's after-columns exactly (cells,
  floors, capacity, facade, slots, doors), 525 building cells in total.
- **T-M01B-2 (parts):** for every building, the parts' rule-P cells are disjoint and their union is the
  building's cells; `parts[0].ridge_m` equals `height_m` (both in the validator once #675 lands).
- **T-M01B-3 (entrances):** every entrance cell is a door cell next to a cell of `parts[0]` on its side
  (§2 rule 3).
- **T-M01B-4 (scenarios):** `battle_assault_example.json` loads: `village_house_1` (capacity 12) takes 8 + 3
  and `farmhouse` (14) takes 8.
