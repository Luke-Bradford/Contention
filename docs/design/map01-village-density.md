# Map 01 village density: outbuildings, uneven plots, tree groups, yard clutter (#696)

*Revises the village plots of `map01-plots.md` (#682) so a block reads lived-in from 40 m and 150 m: more
small roofs per plot, boundaries that are neither straight nor parallel nor one material, smaller and mixed
vegetable beds, trees in groups with evergreens among them, cars on drives, worked yards, and counted yard
clutter. Two small buildings are added (a cottage and a barn). Background and sources:
`docs/research/40-village-density.md`. The data is applied by a follow-up `role:sim` issue (§8), as for
#682: it moves map 01 numbers that tests hard-code.*

Design aim: **a plot is full of small things, and the things a man could hide behind are things the sim
knows.** **Realistic:** the inventory per plot, the sizes (research 40 §2), the materials and the tree
groups. **Fun first:** which boundaries block sight (§3.1), which plot gets the new buildings (§3.6), and the
rule that a dense evergreen only stands where the sim already blocks sight (§3.4). The slice and the demo stay
inside their bars (§6).

Everything below is in map metres (x east, y north) and 2 m cells, as in `maps.md`.

## 1. What changed, and why it reads better
![Village before and after, top-down](img/map01-village-density.svg)

The blind judge on #693 ranked layout and density first, trees second (research 40 §1). Per plot, before →
after:

| Before (#682) | After (this spec) |
| --- | --- |
| one straight boundary per side, square to the road, one material | east side boundaries 5° off square to the street; the east back fence kinks; west boundaries mix hedge, hedge gap and open side yard; a hedge, a gap and a fence on one east boundary; a low wall on one street front |
| one vegetable rectangle per plot, 65-300 cells, 999 cells in the village | 1-2 beds per plot, 12-49 cells each, 287 cells in the village, each bed a different crop (§3.2) |
| 0-2 outbuildings, all the same garden shed | 0-4 per plot: shed, garage, privy, hen house, lean-to, woodpile, a barn, a cottage (§3.3) |
| 1-3 bare fruit trees scattered per plot | orchard blocks of 3-7, one big yard tree by two houses, four Scots pines, a pine windbreak on the field hedge (§3.4) |
| a car standing on a lawn behind a fence (`village_car_drive`) | every car on a drive, a verge or a yard (§3.5) |
| grass everywhere else | worked yards, drives, small front lawns, rough orchard grass, counted clutter (§3.7, §7) |

## 2. Every object and what it means in the sim
Nothing here is a new rule: each object uses a map entry type the sim already has. "Destruction" is the
`combat_rules.json` → `destruction.classes` key that damages it (`destruction.md` §2-§10, #610).

| Object | Map entry | Cover / sight (from the existing tables) | Movement | Garrison | Destruction |
| --- | --- | --- | --- | --- | --- |
| garage (asset `garage`) | `shed` prop, 6 cells | light, concealment 0.5, **blocks sight**, no peek | no entry on foot or wheels, ×3.0 tracked | no | `shed` (holed, flattened by a tank) |
| privy, hen house, lean-to (assets `privy`, `hen_house`, `lean_to`) | `shed` prop, 1-2 cells | as garage | as garage | no | `shed` |
| garden shed, woodpile (existing) | `shed`, `pile` | as `props.json` | as `props.json` | no | `shed`, `pile` |
| farm trailer in the shop yard (asset `trailer`) | `vehicle` prop, 2 cells | heavy, half opacity, peek | ×2.0 on foot, no wheels | no | `vehicle` |
| cottage (`village_cottage`, kind `house`) | building, 9 × 7 m, 12 cells, 6 m | building rules (`buildings.md`) | building | yes: 12 × 4 × 1 / 24 = **2 soldiers**, one floor | `building` |
| small barn (`village_barn`, kind `barn`) | building, 12 × 8 m, 24 cells, 7 m | building rules | building | yes: 24 × 4 × 2 / 24 = **8 soldiers** (a squad), two floors | `building` |
| garden hedge piece, with gaps | `hedge` line | light, concealment 0.6, **blocks sight** | ×4.0 on foot, no wheels | no | `hedge` |
| low garden wall (`wall_plot_w3_front`) | `wall` line | heavy, sight passes (1.2 m) | as `features.csv` wall | no | `wall` |
| garden fence (angled) | `fence` prop line | none, concealment 0.1, sight passes | ×2.0 on foot, no wheels | no | `fence` |
| vegetable bed | `field` terrain polygon | no cover, concealment 0.25 | ×1.4 on foot | no | `ground` |
| fruit tree, yard tree, Scots pine | `trees` entry | none while standing; felled trunk heavy cover, stops wheels | none while standing | no | `tree` |
| windbreak pines on `hedge_w_east` | dressing only (`hedges` area) | the hedge's own (blocks sight) | the hedge's | no | the hedge's (cosmetic trees, like `hedge_standard`) |
| yard surfaces, drives, lawns, crops | dressing only (`yards` area) | the cell's terrain: urban (light) or field | the cell's terrain | no | none |
| water butt, bin, compost bin, log stack, wheelbarrow | dressing `small` | none (under the caps of `map01-dressing.md` §2) | none | no | none (cosmetic, `destruction.md` §11) |
| plank bench, washing line | dressing `soft` / `small` (thin posts) | none | none | no | none |

Capacity and floors follow `buildings.md` §1: floors = floor(height / 3.5 m) (6 m → 1, 7 m → 2), capacity =
floor(cells × 4 m² × floors / 24 m²). The cottage's look is `house_rendered`,
the barn's `barn_farm`; their `parts` and entrances are in `dressing.json` → `buildings`.

## 3. The plots, entry by entry
New entries are named; "removed" ids leave the map. Boxes are `[x0, y0, x1, y1]`, lines and polygons as in
`map.json`. The sim needs nothing new: every rule of `props.md` §4 (2-cell clear ring, 40 m from spawns),
`destruction.md` §10 (a tree on a feature-free cell) and `maps.md` (track clearance) holds; the validator
passes on the data (§8).

### 3.1 Boundaries
| Plot | Change | Entries |
| --- | --- | --- |
| W1 south edge | the hedge gets a 4 m (2-cell) gap onto the verge | `hedge_plot_w1_s` now `[[442,450],[452,450]]` (10 m, 6 cells); new `hedge_plot_w1_s_b` `[[458,450],[468,450]]` (10 m, 6 cells) |
| W1 / W2 | the hedge runs 7° off square to the street, stops 6 m short of house 2; the side yard between the houses is open | `hedge_plot_w1_w2` now `[[442,480],[474,484]]` (32 m, 19 cells; was 60 m straight on y 481) |
| W1 street front | open forecourt and drive (garage and car), no fence | removed `fence_plot_w1_front` |
| W3 north edge | a 4 m (2-cell) gap | `hedge_plot_w3_n` now `[[442,590],[454,590]]` (12 m, 7 cells); new `hedge_plot_w3_n_b` `[[460,590],[468,590]]` (8 m, 5 cells) |
| W3 street front (north part) | low brick wall with railings instead of a fence | removed `fence_plot_w3_front_n`; new `wall_plot_w3_front` `[[507,564],[507,587]]` (23 m, 12 cells; asset `wall_brick_garden`) |
| W3 vegetable plot | the two fences round the old big plot go | removed `village_fence_w2`, `village_fence_w3` |
| E1 / E2 | 5° off square to the street | `fence_plot_e1_e2` now `[[528,487],[572,483]]` (44 m, 27 cells) |
| E2 / E3 | 5° off square the other way, so E2 widens toward the back | `fence_plot_e2_e3` now `[[528,515],[572,519]]` (44 m, 27 cells) |
| E3 / E4 | a thuja hedge by the houses, a 4 m (2-cell) gap, then a fence | new `hedge_plot_e3_e4` `[[530,551],[548,549]]` (18 m, 12 cells); `fence_plot_e3_e4` now `[[554,549],[572,547]]` (18 m, 12 cells) |
| east back | kinked: in 2 m at y 520 | `fence_plot_east_back` now `[[578,466],[576,520],[579,587]]` (121 m, 65 cells) |

Side fences stop at x 572 so the kinked back fence keeps its 2-cell ring from them.

**Why only one new sight-blocking piece on the east row** (fun first). The east row's hedges tilted the
demo hard to ADC in #682 (`map01-plots.md` §4 and §6.2). The one hedge piece added here, 18 m by the houses
on the E3 / E4 line, is short: with it the demo is 60.1 % ADC against main's 58.2 % (§6.2); the long east
lines stay fences.

### 3.2 Vegetable beds (`field` terrain)
| Plot | Bed (polygon) | Cells | Crop (dressing) |
| --- | --- | --- | --- |
| W1 | `garden_w1` `[[444,454],[458,453],[459,466],[444,467]]` | 42 | winter brassicas (`veg_brassica`) |
| W1 | new `garden_w1_b` `[[462,454],[470,455],[470,460],[462,460]]` | 12 | strawberries under straw (`straw_mulch`) |
| W2 | `garden_w2` `[[446,487],[462,486],[463,498],[446,499]]` | 48 | leeks and root tops (`veg_leeks`) |
| W3 | `garden_w3` `[[446,548],[470,549],[469,557],[446,557]]` | 48 | dug soil (`garden_plot`) |
| W3 | new `garden_w3_b` `[[452,578],[462,577],[462,586],[452,586]]` | 20 | raspberry and currant canes (`cane_fruit`) |
| E1 | `garden_e1` `[[560,453],[574,452],[575,466],[560,467]]` | 49 | dug soil |
| E2 | `garden_e2` `[[566,490],[574,489],[574,505],[567,506]]` | 32 | winter brassicas |
| E3 | `garden_e3` `[[562,520],[574,521],[574,532],[562,531]]` | 36 | leeks and root tops |
| FA | `garden_farm` | 90 | unchanged |

The village's `field` cells in the plots fall from 999 to 287; the farm's kitchen garden keeps its 90. The
ground the beds give back is `urban` inside the `village` polygon (x ≥ 450) and `open` west of it (x 442-450,
the strip by the field hedge): 578 cells become `urban` and 134 `open`.

### 3.3 Outbuildings (props and buildings)
| Plot | Outbuildings after (new in bold) | Count |
| --- | --- | --- |
| W1 | woodpile, garden shed, **`privy_w1`** `rect(464,472,466,474)` (1 cell), **`garage_w1`** `rect(488,474,494,478)` (6 cells, door to the drive) | 4 |
| W2 | garden shed | 1 |
| CH | none | 0 |
| W3 | woodpile, garden shed, **`hen_house_w3`** `rect(474,584,476,586)` (1 cell), **`village_cottage`** `rect(444,566,453,573)` | 4 |
| E1 | garden shed, **`garage_e1`** `rect(530,456,536,460)` (6 cells, door south to the drive) | 2 |
| E2 | woodpile, **`trailer_e2`** `rect(552,496,556,498)` (vehicle, asset `trailer`, 2 cells) | 1 + trailer |
| E3 | garden shed, **`privy_e3`** `rect(548,544,550,546)` (1 cell), **`village_barn`** `rect(556,536,568,544)` | 3 |
| E4 | **`lean_to_e4`** `rect(570,580,574,582)` (2 cells) | 1 + the yard car |

`rect(x0,y0,x1,y1)` is the polygon `[[x0,y0],[x1,y0],[x1,y1],[x0,y1]]`. The props draw the new bulky assets
`garage`, `privy`, `hen_house` and `lean_to` (all `prop: shed`) and the existing `trailer`.

### 3.4 Trees
| Group | Trees (`at`, height m, asset) |
| --- | --- |
| W1 orchard corner (with `tree_plot_w1_1`, `_2`) | `tree_plot_w1_3` (446.5, 472.5) 4.4; `tree_plot_w1_4` (458.5, 474.5) 5.0; `tree_fruit` |
| W3 orchard block, 6 m grid between the cottage and house 3 (with `tree_fruit_001`, `_012`) | `tree_plot_w3_1` (462.5, 566.5) 4.8; `_2` (468.5, 566.5) 5.3; `_3` (462.5, 572.5) 4.1; `_4` (468.5, 572.5) 5.6; `_5` (465.5, 578.5) 4.5; `tree_fruit` |
| E1 orchard north of the bed (with `tree_fruit_011`, `_002`) | `tree_plot_e1_1` (562.5, 474.5) 4.9; `_2` (568.5, 476.5) 4.2; `_3` (572.5, 471.5) 5.4; `tree_fruit` |
| yard trees | `tree_yard_w2` (472.5, 494.5) 11.0; `tree_yard_e3` (552.5, 527.5) 12.5; `tree_yard` |
| Scots pines (evergreen) | `tree_pine_w1` (448.5, 462.5) 13.0; `tree_pine_w3` (448.5, 580.5) 14.5; `tree_pine_e2` (560.5, 510.5) 12.0; `tree_pine_e4` (560.5, 584.5) 15.5; new asset `tree_pine_yard` |
| moved | `tree_plot_e3_1` (567.5, 543.5) → (572.5, 537.5): its cell is now barn |
| windbreak | dressing only: Scots pines every 12 m in `hedge_w_east`'s cells from y 440 to y 600 (`hedges` area) |

Map 01's trees go from 123 to 139: `tree_fruit` 24 → 34, `tree_yard` 2 → 4, `tree_pine_yard` 0 → 4.

**The evergreen rule.** A standing lone tree has no effect on sight (`destruction.md` §9). A garden spruce or
yew is dense to the ground and would hide a man the sim sees, so the lone evergreens are Scots pines, whose
crown starts 4-6 m up (research 40 §2). Dense evergreens stand only where the sim blocks sight already: thuja in
`hedge_plot_w1_w2` and `hedge_plot_e3_e4`, pines in the field hedge. Winter therefore keeps green in the
picture without a single cell where the picture hides more than the rules.

### 3.5 Vehicles
Every car stands on a drive, a verge pull-in or a yard, never on a lawn:
- `village_car_drive` (W1) stays where it is, now on the drive between the open forecourt and `garage_w1`
  (§7 `yards`: gravel drive `[[486,472],[507,472],[507,480],[486,480]]`).
- `village_car_street` and `village_car_burnt` stand on the east verge, in the front-fence gaps (as before).
- `village_car_yard` stands in the workshop's yard (E4), `trailer_e2` in the shop's gravel yard, the farm's
  car, tractor and trailer in the farmyard (unchanged).

### 3.6 The two small buildings
- **`village_cottage`** (W3, back west corner, `rect(444,566,453,573)`, height 6 m, kind `house`): the old
  owners' cottage on a farm plot (research 40 §2), one storey and a loft, gable roof, eaves 3.5 m, ridge 7 m.
  Entrances: E door (226, 284), N window (223, 286), W window (221, 284), S window (223, 282).
- **`village_barn`** (E3, behind house 5, `rect(556,536,568,544)`, height 7 m, kind `barn`): a small hay and
  cart barn, eaves 4 m, ridge 7 m, big door west onto the yard. Entrances: W big door (277, 269), N door
  (280, 272), E window (284, 269), S window (280, 267).

Both stand outside the village point's 30 m circle (the cottage's centre about 80 m, the barn's about 54 m
from (512, 520)), so they give no one a new firing post on the objective itself. They add depth behind it: a
squad can hold the barn to cover the east gardens (it holds a squad), or put two men in the cottage to
watch the field hedge.

### 3.7 Yard clutter (dressing, counted per plot)
| Plot | water butt | bin | compost bin | log stack | wheelbarrow | bench | washing line | other |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| W1 | 2 | 2 | 1 | 1 | 1 | 1 | 1 | |
| W2 | 1 | 2 | 1 | | | 1 | 1 | |
| CH | 1 | 1 | | | | 2 | | |
| W3 | 2 | 2 | 1 | 2 | 1 | 1 | 1 | |
| E1 | 1 | 2 | 1 | | | 1 | | |
| E2 | | 3 | | | | 1 | | gas bottle 2, crate 4 |
| E3 | 2 | 2 | 1 | 1 | 1 | | 1 | |
| E4 | | 2 | | | | | | barrel 3, tyre 4, wheel rim 2 |

Assets: new `small` `water_butt`, `log_stack`, `compost_bin`, `wheelbarrow`, `washing_line`; new `soft`
`bench` (a backless plank bench, 0.45 m: stepped over, so no cap applies); existing `bin`, `gas_bottle`,
`crate`, `barrel`, `tyre`, `wheel_rim`. All keep `map01-dressing.md` §2.6 (keep-clear) and stand on urban
cells of their plot (the polygon in `dressing.json` → `yards`). They are added to the village area's existing
clutter, which stays as it is.

## 4. What the change does to each objective
Cells inside each capture point's 30 m circle, buildings left out (same count as `map01-plots.md` §4):

| Point | heavy cover | light cover | none | blocks sight |
| --- | --- | --- | --- | --- |
| Farm (206, 385) | 11 → 11 | 537 → 537 | 39 → 39 | 0 → 0 |
| Village (512, 520) | 28 → 28 | 434 → 432 | 172 → 174 | 0 → 0 |
| Ridge (690, 720) | 0 → 0 | 0 → 0 | 716 → 716 | 0 → 0 |

The fight on the points is untouched: the two cells in the village circle that lose light cover are
cells (269, 258) and (270, 258), where the angled `fence_plot_e2_e3` now runs. The change is around the point. Across the village box (x 440-580,
y 450-590, 4,900 cells), sight-blocking cells go from 516 (10.5 %) to 567 (11.6 %) (new buildings, sheds and
hedge pieces, less the W1 / W2 hedge that got shorter), light-cover cells from 2,796 to 3,348 (the beds given
back to `urban`, the new sheds) and heavy-cover cells from 498 to 548 (the two buildings' 36 cells,
`wall_plot_w3_front`'s 12, the trailer's 2). §6 is what that does to the battle.

## 5. Paths, entrances and vehicles (checked on the new map)
- **Entrances.** All 52 dressing entrances (13 buildings × 4 sides) are reachable on foot from road cell
  (255, 200), and every one is a door cell (validator).
- **Vehicles.** Wheeled and tracked vehicles still reach the road's north end (262, 511) and the farm yard
  (106, 196) from (250, 0). No new prop is within 2 cells of a road or track cell (validator ring), and the
  new wall takes exactly the cells of the fence it replaces (both stop wheels), so the tight-cell rule
  (`vehicles.md` §9.3) adds no cost on the street.
- **Paths.** The nine `path_*` tracks of #682 are unchanged; with the W1 front fence gone, `path_house_1`
  crosses an open forecourt instead of a gate.

## 6. Balance (measured)
Scratch build of main `ef8073b` (`simcore/`), stock `simcli`, AI v AI, 36,000 ticks. "Main" is main's data;
"density" is main's data with this change's `map.json` and `dressing.json`. A share is of decided matches.

### 6.1 Slice (`--scenario slice`, seeds 1-1,800 in three sets of 600)
| Data | ADC / EDP / draw | ADC share of decided | per 600-seed set | length mean / median (min) |
| --- | --- | --- | --- | --- |
| main | 817 / 982 / 1 | **45.4 %** | 48.6 / 41.8 / 45.8 | 18.2 / 17.8 |
| density | 920 / 880 / 0 | **51.1 %** | 53.3 / 50.0 / 50.0 | 18.4 / 17.8 |

- Inside the slice's 40/60 bar (`slice.md`) and the lead's 44-52 % band for a new lever (`slice.md` §9.10),
  and closer to even than main. It moved the same way in every set (+4.7, +8.2, +4.2 points); 626 of the
  1,800 seeds change winner.
- Length is unchanged.
- Seed 1 (CI's `simcli-slice` line): main EDP on tickets at tick 21,200, hash `f2dd03f2cf79321b`; density EDP
  on tickets at tick 21,200, hash `898127dab43453a0`.

### 6.2 Demo (`--scenario demo`, seeds 1-200)
| Data | ADC / EDP / draw | ADC share of decided |
| --- | --- | --- |
| main | 114 / 82 / 4 | 58.2 % |
| density | 113 / 75 / 12 | 60.1 % |

### 6.3 Ablations (slice seeds 1-600; each row leaves one group of §3 out of the density data)
| Variant | ADC / EDP / draw | ADC share |
| --- | --- | --- |
| main | 291 / 308 / 1 | 48.6 % |
| density | 320 / 280 / 0 | 53.3 % |
| without the boundary changes (§3.1) | 290 / 309 / 1 | 48.4 % |
| without the new beds (§3.2; the old gardens kept) | 327 / 273 / 0 | 54.5 % |
| without the new outbuilding props (§3.3) | 312 / 288 / 0 | 52.0 % |
| without the two buildings (§3.6) | 316 / 284 / 0 | 52.7 % |
| without the new trees (§3.4) | 320 / 280 / 0 | 53.3 % |

The boundaries carry the shift toward ADC: without them the slice is back on main. Every other group moves
it by under 2 points on 600 seeds (noise at that size is about ±2), so the new buildings, sheds and trees
are free in balance terms. Not traced further, as both bars hold; the likely reason is the same as in #682
(`map01-plots.md` §6.2): the west row's long hedges helped EDP, and the W1 / W2 hedge is now half as long
with an open side yard.

`T-AI-12` (demo seeds 1-40, each side ≥ 35 % of decided) on stock `simcli`: main 17 / 22 / 1, density
19 / 19 / 2. The sim lane re-runs the test itself (§8).

## 7. Dressing (`dressing.json`, presentation only)
- **Schema:** an item may carry an optional `polygon` (map metres): the item is placed only inside it, still
  only on its area's cells, and its density is of the polygon. Unreal's reader ignores unknown keys today, so
  nothing breaks before #686 reads it. The schema is draft 2020-12 (`$schema`), which `tools/data/validate.py`
  checks with `Draft202012Validator`: a point is exactly two integers ≥ 0 (`prefixItems` + `items: false`), at
  least 3 points. Checked on the item sub-schema: a valid triangle and an item without `polygon` pass; 2 points,
  a negative or non-integer coordinate and a 3-number point fail. Tests for it in `tools/data` are #700's.
- **New assets:** `bulky` `garage`, `privy`, `hen_house`, `lean_to` (all `prop: shed`); `small`
  `water_butt`, `log_stack`, `compost_bin`, `wheelbarrow`, `washing_line`, `tree_pine_yard` (crown 3 m);
  `soft` `bench`, `lawn_mown`, `veg_brassica`, `veg_leeks`, `straw_mulch`, `cane_fruit` (canes cut back to
  1.2 m, leafless, walked through: the bed is `field`, concealment 0.25).
- **New area `yards`** (after `plots`): per plot a worked yard (`mud_yard` or `gravel`), the drives (W1 gravel,
  E1 slabs), the only lawns (front gardens of W2, W3, E1, E3: `lawn_mown`), a crop per bed (§3.2) and the
  clutter counts of §3.7, each with its polygon.
- **`village` area:** `grass_rough` becomes orchard grass, long and tussocky with leaf litter, on the urban
  plot cells the yards leave; `wall_brick_garden` also on `wall_plot_w3_front`; counts follow the map
  (`fence_garden` 18 → 14, `tree_fruit` 21 → 31, plus `garage` 2, `privy` 2, `hen_house` 1, `lean_to` 1,
  `trailer` 1, `tree_yard` 2, `tree_pine_yard` 4); the two new buildings join its `where`.
- **`plots` area:** the new beds and hedge pieces join its `where`; `hedge_garden` is thuja on
  `hedge_plot_w1_w2` and `hedge_plot_e3_e4`, ends rounded at every gap.
- **`hedges` area:** `tree_pine` every 12 m on `hedge_w_east` (y 440-600), the windbreak.

## 8. Applying it (follow-ups)
The data (`map.json`, `dressing.json`) and the design-doc numbers it moves (`maps.md` T-MAP-6, `buildings.md`
§3 table, `props.md` §5 and T-PROP-6, `destruction.md` §10 and §16, `map01-dressing.md` §5) are on branch
**`feature/696-village-density-data`** (one commit on top of this spec). The sim issue #698 lands them
with the test literals they move; the `tools/data/` tests need the lead. Measured on a scratch build of main
`ef8073b` with that data:

- **`simcore/tests`, 5 cases fail, all on literals** (full `ctest`):
  - `T-MAP-6 / T-VPATH-4` (test_map.cpp): the T-MAP-6 table (open 191,214, field 37,746, urban 5,874,
    building 561, hedge 1,123, wall 367; the rest unchanged);
  - `T-PROP-6` (test_props.cpp): 45 prop entries; prop cells vehicle 19, shed 24, fence 213 (pile 14, bales 6
    unchanged); its probes (226, 240), (236, 240), (237, 240) are no longer hedge: the new probes are in
    `props.md` T-PROP-6;
  - `T-BLD-1` (test_building.cpp) and "buildings: the static table changes no behaviour" (its
    `buildingCount() == 11`): 13 buildings, the two new rows of `buildings.md` §3;
  - `T-TREE-12` (test_destruction_trees.cpp): 139 trees; per prefix `tree_plot_` 22 (was 12), `tree_yard_` 4
    (was 2), new `tree_pine_` 4. Its generator `simcore/tools/gen_map01_trees.py` must learn the new trees and
    the moved `tree_plot_e3_1`, or the file and the generator disagree.
- **Behaviour checks that pass with the data:** T-AI-2 (village taken in all 10 seeds), T-AI-12 (ADC 21,
  EDP 18, 1 draw; village captured in 38 of 40), T-COV-12 (seeds 1-10: ADC dead 105 with cover / 132 without,
  cover hits 85 / 31), T-SLICE-2 and -3, the map-01 pathmove bound, `scenario advance`, the slice snapshot test.
- **`tools/data/test_validate.py`, 10 of 316 cases fail:**
  - `Garrison.test_map_01_matches_the_buildings_md_table` and `test_window_slots_must_cover_capacity`: the
    two new buildings (`buildings.md` §3 rows 11 and 12);
  - 8 in `Props`, whose fixture (`add_map01_props`) adds back `props.md` §5's first placement that the map
    lacks, so `village_fence_w2` and `village_fence_w3` return (`fence_garden` drawn 18 times against the
    dressing's 16), and whose shape test lists the map's polygon sheds by name (now also `privy_w1`,
    `garage_w1`, `hen_house_w3`, `garage_e1`, `privy_e3`, `lean_to_e4`). Suggested fix: leave the removed ids
    out of `PROPS_MAP01`, list the new sheds, take T-PROP-6's numbers from `props.md`. The lead updates them
    (`tools/data/` is the lead's).
- **Reference hashes** (the `simcore.yml` lines, seed 1, measured on the scratch build; main's data → the
  data branch). The 9 runs on map 01 move; the rules are not touched, so the other 4 and `pathbench` keep
  theirs. The lead re-runs them.

  | run | main | density | |
  | --- | --- | --- | --- |
  | `simcli` (no data) | `b24a0d3b8a47a760` | `b24a0d3b8a47a760` | same |
  | `simcli-armed` | `6bd185dfacae334a` | `6bd185dfacae334a` | same |
  | `simcli-demo` | `cc5221c141bd80a7` | `cc5221c141bd80a7` | same |
  | `simcli-duel` | `29240ac58bb6398b` | `29240ac58bb6398b` | same |
  | `simcli-map` | `3a62a9e9ee46088c` | `d34557ea0577943f` | moves |
  | `simcli-advance` | `242d14789d086059` | `c45c48b05dc22bbe` | moves |
  | `simcli-hold-wall` | `582fd3d203eb75e1` | `a45c554c4539158d` | moves |
  | `simcli-smoke` | `46a01b2894511612` | `88be013de6d68ce0` | moves |
  | `simcli-ai` | `379354c50fe5ada6` | `1377dbc6f45307f1` | moves |
  | `simcli-slice` | `f2dd03f2cf79321b` | `898127dab43453a0` | moves |
  | `simcli-delegate` | `69e02a5b105d3a9a` | `e40d2503f359f56d` | moves |
  | `simcli-village` | `5ebb60c7e3392a4a` | `974515e9e8a1b339` | moves |
  | `simcli-breach` | `ae4b8cd8f34ef9b3` | `f886b78c125e3284` | moves |
- **Unreal:** draws the new props, trees and buildings' footprints from the sim already (#651, #641, #624);
  the new models and the `yards` dressing are #699 (Post-slice).

## 9. Tests the data must pass
- **T-DENS-1 (cells and entries):** map 01 loads with terrain open 191,214, field 37,746, urban 5,874, track
  537 (forest, marsh, road, water unchanged), building 561, hedge 1,123, wall 367, prop cells vehicle 19,
  pile 14, shed 24, fence 213, bales 6, 45 prop entries, 139 trees.
- **T-DENS-2 (buildings):** 13 buildings, as `buildings.md` §3; `village_cottage` 12 cells, 6 m, capacity 2, one floor;
  `village_barn` 24 cells, 7 m, capacity 8, two floors; every dressing entrance is a door cell on its side.
- **T-DENS-3 (reach):** every dressing entrance cell is reachable on foot from road cell (255, 200); a
  wheeled vehicle reaches (262, 511) and the farm yard (106, 196) from (250, 0).
- **T-DENS-4 (balance):** T-AI-12 as written passes; the slice soak stays inside `slice.md`'s 40/60 bar.
- **T-PLOT-1 and T-PLOT-2** (`map01-plots.md` §9) are replaced by T-DENS-1 for counts; T-PLOT-2's gate rules
  still hold (no path changes).

## 10. Validator checks wanted (lead, `tools/data/`)
None blocks this data: the validator passes on it as it stands. Wanted, Post-slice (#700):
1. A dressing item's `polygon` lies inside the map and covers at least one cell of its area.
2. `count` items with a `polygon`: the polygon holds at least `count` cells that 2.6 allows (else the
   presentation cannot place them).

## 11. Art and Unreal
- **Models** (Codex / Blender, ADR-0012, own work): `garage`, `privy`, `hen_house`, `lean_to`, the cottage and
  the small barn (from the run-20 building generator), `tree_pine_yard` and the windbreak pine (conifer
  generator), the clutter set: #699 (Post-slice).
- **Unreal** (#699, with #686 which dresses the plots; both Post-slice): reads the `yards` polygons; draws thuja on the two named
  hedges; the windbreak.
