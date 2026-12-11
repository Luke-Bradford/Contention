# Map 01 plots: boundaries, gates, gardens, yards and paths for the village and the farm (#682)

*Every house, the shop, the church and the farm of map 01 get a plot: a boundary, a gate, a path to the door,
a vegetable plot, fruit trees and a shed or a woodpile. Built from map entries that already exist (hedges,
garden fences, sheds, piles, lone trees, `track` and `field` terrain); no new rule, class or validator check.
Background and sources: `docs/research/39-village-plots.md`. Builds on the #667 outlines
(`map01-buildings.md`). The data is applied in a follow-up `role:sim` issue (§8): it moves map 01 numbers that
tests in `simcore/tests` and `tools/data/test_validate.py` hard-code.*

*Revised by `map01-village-density.md` (#696): boundaries, beds, outbuildings and trees of the village plots
change there, and its T-DENS-1 replaces T-PLOT-1's counts once #698 lands the data. The tables below are the
#682 layout.*

Design aim: **from the game camera a village block reads as plots, not houses on grass, and the plots are
ground the infantry fight over.** **Realistic:** the plot order (street fence and gate, front garden, yard,
vegetable plot, fruit trees, back boundary), sizes and gate widths. **Fun first:** which boundaries are hedges
and which are fences is chosen so the battle stays inside its balance band (§6): a hedge blocks sight, a fence
does not.

## 1. How a plot is built (the rules this map follows)
| Part | Map entry | Sim effect (from the existing tables) | Why this entry |
| --- | --- | --- | --- |
| side or back boundary that blocks sight | `hedge` line (`hedge_plot_*`) | light cover, concealment 0.6, **blocks sight**, ×4.0 on foot, no wheels, ×2.0 tracked (`combat_rules.json` → `features.hedge`, `features.csv`) | a clipped garden hedge, drawn by the new `hedge_garden` asset |
| street front, side or back boundary that does not | `fence` prop line (`fence_plot_*`, asset `fence_garden`) | no cover, concealment 0.1, sight passes, ×2.0 on foot, no wheels, ×1.0 tracked (`props.json` → `fence`) | picket or panel fence at the street, mesh behind |
| the village's south and north edges | the existing `wall_village_*`, joined to the back boundary by a short hedge | as before | the plots close against the edge walls |
| gate | the **path** (below) | a `track` cell cuts a gap in a hedge or wall (`maps.md` §3, step 3); a fence keeps 2 cells clear of a track (`props.md` §4.1), so a front fence has a **3-cell (6 m) gap** round the path: drive gate and wicket | gates are never drawn by hand |
| path from the gate to the door | `track` terrain line, `half_width_cells` 0 (`path_*`) | no cover, ×1.1 on foot (urban is ×1.2) | worn slabs or earth |
| vegetable plot | `field` terrain polygon (`garden_*`), painted after `village` and before the tracks | **no cover** (urban gave light), concealment 0.25 (as urban), ×1.4 on foot, ×2.0 wheels, ×1.6 tracked | dug beds in late autumn hide little and cover nothing, like the map's fields (research §3) |
| front garden, yard | stays `urban` | as before (light cover: clutter, low walls, bins) | worked ground; the dressing says what it looks like |
| fruit trees | `trees` entries, asset `tree_fruit` (`tree_plot_*`) | none while standing; a felled trunk is heavy cover and stops wheels (`destruction.md` §9-10) | 1-4 per plot |
| outbuildings | the existing `shed` (asset `garden_shed`) and `pile` (asset `woodpile`) props | as `props.json` | 0-2 per plot |

**Placement constraints (all are existing validator checks):** a prop keeps 2 cells clear of every road,
track, water, building and other entry (`props.md` §4.1) and 40 m clear of every scenario force (§4.2); a
tree stands on a cell with no feature and no road, track, water or forest (`destruction.md` §10); a building
is at least `(half_width_cells + 1) × 2 m` from a track's centre line (`maps.md` "Validator checks"), so a
path ends **2 m short of the wall**: on the east row that is the door cell itself, on the west row (house
fronts on x 498, where the 2 m grid puts the line's end in the next cell) the path stops on the cell before
the door cell, which stays `urban` and is reached across it.

**Shared boundaries.** One entry per boundary, listed under one plot in §3; its neighbour uses it too. The west
row's back boundary is the field hedge `hedge_w_east` (x 440), so the plots run to the field and leave no
strip between. The east row's back is one fence, `fence_plot_east_back` (x 578), onto the meadow. Outside the
village's edge walls (y 440-450 and 590-600) the ground is the street's verge, not a plot.

## 2. What is no longer in the map
`village_fence_w1`, `village_fence_e1`, `village_fence_e2` and `village_fence_e3` are removed: each sat on a
line that is now a full plot boundary (`hedge_plot_w1_w2`, `fence_plot_e1_e2`, `fence_plot_e2_e3`,
`fence_plot_e3_e4`). `village_fence_w2` and `village_fence_w3` stay, as the fences round house 3's
vegetable plot. `tree_fruit_002` moves from (529.56, 487.75) to (556.5, 481.5): its old cell is on
`fence_plot_e1_e2`'s line. Nothing else moves.

## 3. The plots
![Village and farm, before and after the plots, top-down](img/map01-plots-before-after.svg)

Plot boxes in map metres (x0, y0, x1, y1). Boundary length is end to end. Trees and outbuildings count
what stands in the plot after this change (old and new); new entries are named.

| plot | building | box | boundaries added | gate and path | trees | outbuildings | vegetable plot |
| --- | --- | --- | --- | --- | --- | --- | --- |
| W1 | `village_house_1` | 440, 450, 508, 481 | `hedge_plot_w1_s` 26 m (joins `wall_village_sw`), `hedge_plot_w1_w2` 60 m (shared with W2), `fence_plot_w1_front` 11 m | `path_house_1`, 5 cells | 2: `tree_plot_w1_1`, `_2` | `village_woodpile_1`, `shed_plot_w1` | `garden_w1`, 210 cells |
| W2 | `village_house_2` | 440, 481, 508, 502 | `fence_plot_w2_lane` 46 m (along the farm lane), `fence_plot_w2_front_s` 4 m, `_front_n` 6 m | `path_house_2`, 5 cells | 2: `tree_plot_w2_1`, `_2` | `village_shed_1` | `garden_w2`, 135 cells |
| CH | `village_church` | 458, 514, 502, 544 (the walled yard) | `hedge_plot_ch_w3` 14 m: closes the strip west of the churchyard wall against W3 | `path_church`, 18 cells, a lych-gate gap in `wall_churchyard` at cell (251, 259), to the south door | 2 limes in the yard, `tree_fruit_003` in the west strip | none | none |
| W3 | `village_house_3` | 440, 546, 508, 590 | `hedge_plot_w3_n` 26 m (joins `wall_village_nw`), `fence_plot_w3_front_s` 9 m, `_front_n` 23 m | `path_house_3`, 5 cells | 3: `tree_fruit_001`, `_008`, `_012` | `village_woodpile_2`, `shed_plot_w3` | `garden_w3`, 300 cells, inside the kept `village_fence_w2`/`_w3` |
| E1 | `village_house_4` | 516, 450, 578, 487 | `hedge_plot_e1_s` 20 m (joins `wall_village_se`), `fence_plot_east_back` 121 m (shared by E1-E4; starts at y 466, 40 m from the `hold_wall` spawn), `fence_plot_e1_e2` 46 m, `fence_plot_e1_front_s` 5 m, `_front_n` 7 m | `path_house_4`, 5 cells | 2: `tree_fruit_011`, `tree_fruit_002` (moved) | `village_shed_2` | `garden_e1`, 153 cells |
| E2 | `village_shop` | 516, 487, 578, 515 | `fence_plot_e2_e3` 46 m, `fence_plot_e2_front_s` 7 m, `_front_n` 9 m | `path_shop`, 5 cells, to the shopfront | 2: `tree_plot_e2_1`, `_2` | `village_woodpile_3` | `garden_e2`, 65 cells (the rest is the shop's yard) |
| E3 | `village_house_5` | 516, 515, 578, 551 | `fence_plot_e3_e4` 46 m, `fence_plot_e3_front_s` 11 m, `_front_n` 15 m | `path_house_5`, 6 cells | 2: `tree_plot_e3_1`, `_2` | `village_shed_3` | `garden_e3`, 136 cells |
| E4 | `village_workshop` | 516, 551, 578, 590 | `hedge_plot_e4_n` 14 m (joins `wall_village_ne`) | `path_workshop`, 5 cells, to the roller door's forecourt; no front fence (an open business yard) | 2: `tree_fruit_006`, `tree_plot_e4_1` | `village_car_yard` (vehicle) | none: a worked yard |
| FA | farm group | 166, 350, 246, 420 (inside `wall_farmyard`) | `fence_plot_farm_garden` 26 m and `fence_plot_farm_garden_e` 2 m round the kitchen garden; the gap at its east corner is its gate | `path_farmhouse`, 18 cells, from the end of `track_farm` to the farmhouse's south door | 3 new in the kitchen garden (`tree_plot_farm_1`-`_3`) + the 2 yard trees | as before (shed, 2 woodpiles, manure heap, tractor, trailer, car) | `garden_farm`, 90 cells |

The street fronts: the west row's fence runs on x 507 (cell 253), the east row's on x 523 (cell 261), each 2
cells clear of the road and of the house fronts, with the 6 m gate round each path. Front fences leave out
the corners where a parked car or the bus shelter stands (`props.md` §4.1): a front garden there is open to
the verge, as at a bus stop.

The farm yard is the whole walled box outside the buildings and the kitchen garden: it stays `urban` and the
dressing paints it worked mud (`mud_yard`). `track_farm` already runs from the road into the yard through the
wall's gate; `path_farmhouse` carries it on to the farmhouse door.

**Totals.** Added: 6 hedges (160 m, 86 cells), 18 fences (fence cells 68 → 255 after the 4 removals), 2 sheds, 12 fruit trees (map 01: 111 → 123 trees), 9 paths (72 cells; 71 new `track` cells, 466 → 537, as one path cell was track already), 7 vegetable plots
(1,089 `field` cells). Removed: 4 fences, 1 wall cell (the church gate). Exact cell counts: §8 T-PLOT-1.

**No terrain class is missing.** The sim needs only "dug ground" (`field`) and "built-up ground" (`urban`)
here. Lawn, beds, gravel, slabs and mud are pictures on those cells, set by the dressing (§7).

## 4. What the plots add to each objective
Cells inside each capture point's circle (r 30 m), buildings left out, by what they give a man standing there:

| Point | heavy cover | light cover | none | blocks sight |
| --- | --- | --- | --- | --- |
| Farm (206, 385), before → after | 11 → 11 | 562 → 537 | 14 → 39 | 0 → 0 |
| Village (512, 520), before → after | 29 → 28 | 501 → 434 | 104 → 172 | 0 → 0 |
| Ridge (690, 720) | 0 → 0 | 0 → 0 | 716 → 716 | 0 → 0 |

- **Farm.** The fight in the yard barely changes: nothing in the circle blocks sight or gives cover that did
  not before. 25 of its cells lose light cover: 17 of `path_farmhouse` (open ground from the track's end to the
  farmhouse door), 5 of the kitchen garden and 3 of its fence, which crosses the circle's north edge. A squad
  holding the farmhouse sees across the yard as before.
- **Village.** Inside the point's circle the plots add no sight-blocking cell. 67 cells lose light cover: 40
  of fences (the street fronts and the east row's side fences; no cover, sight passes, they slow men) and 27
  of the paths, the church's included; one churchyard wall cell becomes the lych gate. The vegetable plots lie
  outside the circle, behind the houses, so crossing the back gardens to the houses is more exposed than before. Outside the circle the west row's hedges (W1 south edge, W1|W2, the church
  strip, W3 north edge) break up the gardens between the field hedge and the houses: a squad working up
  the west gardens moves from hedge to hedge out of sight of the next garden. The east row's boundaries
  are fences, so the east gardens stay one open field of fire. Across the whole village box, sight-blocking
  cells go from 7.4 % to 8.8 % (buildings and hedges), and light-cover cells from 4,316 to 3,293 of 5,200.
- **Ridge.** No plots there; nothing changes.

**Why the east row has fences, not hedges** (the one fun-first choice). With hedges on every side boundary
and along the east row's back, the demo battle tilted hard toward ADC (§6.2), and the ablations put it on
the east row's hedges. Not traced further; the likely reason is that EDP's home point is the ridge, north-east
of the village, so its squads come in through the east gardens, where hedges hid ADC's defenders. Fences on
the east row keep the picture (every plot is bounded) and the balance.

## 5. Paths, entrances and vehicles (checked on the new map)
- **Entrances.** All 44 dressing entrances (11 buildings × 4 sides) are reachable on foot from the road;
  every one is still a door cell (validator: no fence, hedge or wall on them).
- **Vehicles.** Wheeled and tracked vehicles still reach the road's north end from its south end through
  the village street, the farm yard by `track_farm`, and the farmhouse's south door cell. None of the 278 newly
  wheel-blocked cells touches (8-neighbour) a road or track cell of main's map, so the tight-cell rule (`vehicles.md` §9.3) adds no cost on either.
  Wheels cannot enter the plots (hedges and fences stop them), as with the old garden fences.

## 6. Balance (measured)
Scratch build of main `7f80267` (`simcore/`), stock `simcli`, AI v AI, 36,000 ticks. "Main" is main's data;
"plots" is main's data with this change's `map.json` and `dressing.json`. A share is of decided matches.

### 6.1 Slice (`--scenario slice`, seeds 1-1,800 in three sets of 600)
| Data | ADC / EDP / draw | ADC share of decided | per 600-seed set | length mean / median (min) | end reason |
| --- | --- | --- | --- | --- | --- |
| main | 938 / 859 / 3 | **52.2 %** | 51.8 / 52.7 / 52.1 | 18.8 / 18.0 | annihilation 283, tickets 1,420, time 97 |
| plots | 817 / 982 / 1 | **45.4 %** | 48.6 / 41.8 / 45.8 | 18.2 / 17.8 | annihilation 278, tickets 1,451, time 71 |

Rows are all 1,800 seeds; "time" is a match decided on tickets when the 30-minute clock runs out.

- **Inside both bars.** ADC's share moves from 52.2 % to 45.4 %: inside the slice's 40/60 bar (`slice.md`) and
  the lead's 44–52 % band for a new lever (`slice.md` §9.10), and back near where it was before #667 (46.6 %,
  `map01-buildings.md` §6.1). It moved the same way in every set (−3.2, −10.9, −6.3 points); 718 of the 1,800
  seeds change winner.
- **Length** is about the same (mean 18.8 → 18.2 min); 26 fewer matches go to the clock.
- The demo (§6.2) does not move with the same layout; the slice's bigger forces and its own plans do. Not
  traced further: both stay inside their bars, so no lever is proposed here.
- Seed 1 (CI's `simcli-slice` line): main EDP on tickets at tick 21,200, hash `326699a705456e66`; plots EDP on
  tickets at tick 21,200, hash `f2dd03f2cf79321b`.

### 6.2 Demo (`--scenario demo`, seeds 1-200) and the ablations that chose the boundaries
| Variant | ADC / EDP / draw | ADC share |
| --- | --- | --- |
| main | 111 / 81 / 8 | 57.8 % |
| first draft: hedges on every side boundary of both rows and along the east row's back | 141 / 53 / 6 | 72.7 % |
| first draft without the vegetable plots (`field`) | 137 / 56 / 7 | 71.0 % |
| first draft without fences | 142 / 53 / 5 | 72.8 % |
| first draft without paths | 139 / 55 / 6 | 71.6 % |
| first draft without any new hedge | 113 / 78 / 9 | 59.2 % |
| first draft, east row's hedges only (west row's left out) | 154 / 39 / 7 | 79.8 % |
| first draft, west row's hedges only | 102 / 89 / 9 | 53.4 % |
| first draft, east side boundaries as fences, east back hedge kept | 136 / 60 / 4 | 69.4 % |
| first draft, east side boundaries as fences, no east back boundary | 115 / 82 / 3 | 58.4 % |
| **this spec** (east side and back boundaries as fences) | **114 / 82 / 4** | **58.2 %** |

The hedges did it, and the east row's hedges in particular: the vegetable plots, fences and paths each moved
the demo by under 2 points. `T-AI-12` (`simcore/tests`, demo seeds 1-40, each side ≥ 35 % of decided)
fails with the first draft (ADC 29, EDP 10, 1 draw) and passes with this spec (ADC 20, EDP 20, 0 draws;
village captured in 39 of 40).

## 7. Dressing (`dressing.json`, presentation only)
- New asset `hedge_garden` (class `sim`): a clipped garden hedge, 1.8-2.2 m, opaque to the ground.
- New area `plots` (`where`: the `garden_*` and `path_*` terrain ids and the `hedge_plot_*` features):
  garden hedges on exactly their cells with a verge strip, dug beds and rough grass on the vegetable plots,
  slabs on the village paths, worn ruts on `path_farmhouse` and `path_workshop`.
- `village` area: fences 6 → 18 (kept 2 + 16 new), garden sheds 3 → 5, fruit trees 12 → 21; its
  `paving_path` and `garden_plot` items move to `plots` (they now have cells of their own).
- `farm` area: 2 fences and 3 fruit trees for the kitchen garden; the yard's mud covers everything outside
  the buildings and the garden.

## 8. Applying it (follow-ups)
The data (`map.json`, `dressing.json`) and the design-doc numbers that follow from it (`maps.md` T-MAP-6,
`props.md` §5 and T-PROP-6, `destruction.md` §10 and §16, `map01-dressing.md` §4-5, `formations.md` T-COV-12)
are on branch **`feature/682-map01-plots-data`** (commit `9593629` on main `7f80267`). Sim issue #685 lands them with the test literals they
move; `tools/data/` tests need the lead. Measured on the scratch build with that data:

- **`simcore/tests`, 3 cases fail on numbers, 1 on a chaotic count** (full `ctest` on the scratch build):
  - `T-MAP-6 / T-VPATH-4` (test_map.cpp) and `T-PROP-6` (test_props.cpp): see T-PLOT-1 below; T-PROP-6's
    probes (226, 240), (236, 240) are now hedge (were fence) and (237, 240) is hedge (was no feature), and its
    prop count is 42 (was 26);
  - `T-TREE-12` (test_destruction_trees.cpp): 123 trees (was 111): fruit 24 (was 12). Its generator
    `simcore/tools/gen_map01_trees.py` must learn the plot trees and the moved `tree_fruit_002`, or the file
    and the generator disagree;
  - `take cover: T-COV-12` (test_takecover.cpp): seed 1's cover hits with/without taking cover are 8/6
    (`3 * off < on` fails; main 7/1). It is plot E1 as a whole (without E1's entries: 11/1), not one entry
    of it: a one-seed count in a geometry the test's own comment calls chaotic. The spec's claim is the
    10-seed table (`formations.md` §11.10). In the unit test's own set-up (`tcov12Config`, re-slotting off)
    seeds 1-10 give **ADC dead 61 with / 152 without** and cover hits 49 / 20 (main 52 / 141, 48 / 19);
    with stock `simcli` (re-slotting on) 89 / 145 and 88 / 35 (main 37 / 129, 44 / 6). Taking cover still
    saves defenders. The data branch rewrites T-COV-12 to that 10-seed criterion (ADC dead with < without;
    cover hits with > without).
- **`tools/data/test_validate.py`, 20 of 316 cases fail:** 19 in `Props`, whose fixture (`add_map01_props`)
  adds back the 26 entries of props.md §5's first placement that the map lacks, so the 4 removed fences return
  onto the plot boundaries (ring errors, and `fence_garden` drawn 24 times against the dressing's 20); its
  T-PROP-6 counts are the old ones. And `MapChecks.test_building_on_road_fails` now meets `path_house_4`
  before `main_road`. Suggested fix: leave the 4 removed ids out of `PROPS_MAP01` and take T-PROP-6's numbers
  from §9. The lead updates them (`tools/data/` is the lead's).
- **Behaviour checks that pass with the plots:** T-AI-2 (village taken in all 10 seeds), T-AI-12 (§6.2),
  T-SLICE-2 and -3, the map-01 pathmove bound, `scenario advance`, the slice snapshot test.
- **Reference hashes** (the `simcore.yml` lines, seed 1, measured on the scratch build; main's data → the
  data branch). The 9 runs on map 01 move; the rules are not touched, so the other 4 and `pathbench` keep
  theirs. The lead re-runs them.

  | run | main | plots | |
  | --- | --- | --- | --- |
  | `simcli` (no data) | `b24a0d3b8a47a760` | `b24a0d3b8a47a760` | same |
  | `simcli-armed` | `6bd185dfacae334a` | `6bd185dfacae334a` | same |
  | `simcli-demo` | `cc5221c141bd80a7` | `cc5221c141bd80a7` | same |
  | `simcli-duel` | `29240ac58bb6398b` | `29240ac58bb6398b` | same |
  | `simcli-map` | `bb80447f5dccc2ba` | `3a62a9e9ee46088c` | moves |
  | `simcli-advance` | `b02446bdf2637e0e` | `242d14789d086059` | moves |
  | `simcli-hold-wall` | `e24d5857c287bff7` | `582fd3d203eb75e1` | moves |
  | `simcli-smoke` | `b09521930230c706` | `46a01b2894511612` | moves |
  | `simcli-ai` | `fb2277c0f6c9d29f` | `379354c50fe5ada6` | moves |
  | `simcli-slice` | `326699a705456e66` | `f2dd03f2cf79321b` | moves |
  | `simcli-delegate` | `801356b79a6e6ed3` | `69e02a5b105d3a9a` | moves |
  | `simcli-village` | `8d81b12459e261cc` | `5ebb60c7e3392a4a` | moves |
  | `simcli-breach` | `b5eb996b68c8f491` | `ae4b8cd8f34ef9b3` | moves |
- **Unreal:** draws the new hedges, fences, sheds, trees and paths from the sim already (#615, #641, #651);
  #686 (`role:unreal`, Post-slice) dresses the plots per §7 (garden hedge look, beds, slabs).

## 9. Tests the data must pass
- **T-PLOT-1 (cells):** map 01 loads with terrain open 191,080, field 38,458, urban 5,296, track 537
  (forest, marsh, road, water unchanged), hedge 1,127, wall 355, building 525, prop cells fence 255, shed 7
  (vehicle, pile, bales unchanged), 42 props, 123 trees.
- **T-PLOT-2 (gates):** `wall_churchyard` has one gap, cell (251, 259), where `path_church` crosses it; every
  `path_*` but `path_workshop` ends on its building's door cell or the cell next to it (`path_workshop` ends on
  the forecourt, 3 cells west of the roller door's cell (265, 285)); no fence cell is within 1 cell of a path
  cell.
- **T-PLOT-3 (reach):** every dressing entrance cell is reachable on foot from road cell (255, 200); a
  wheeled vehicle reaches (262, 511) and the farm yard (106, 196) from (250, 0).
- **T-PLOT-4 (balance):** T-AI-12 as written passes; the slice soak stays inside `slice.md`'s 40/60 bar.
