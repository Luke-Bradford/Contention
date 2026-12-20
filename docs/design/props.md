# Map props (v1: #248, small sim features for cars, sheds, woodpiles, bales and fences)

*Designed here, not built. Objects bigger than a man become small map features, so what is drawn and
what the sim does agree. Numbers: `data/props.json` (schema `data/schema/props.schema.json`); placement on
map 01: section 5 (to be copied into `data/maps/greybox_01/map.json` by the sim issue). Research:
`docs/research/24-map-props.md`.*

Read with: `maps.md` (map format, rasterisation, rule P), `combat.md` §1–§3 (LOS, opacity, peek,
cover), `map01-dressing.md` (classes; `bulky` assets are drawn on these props), `buildings.md` §1
(door cells).

**Realism vs fun, in one line:** each prop gets the cover class a soldier would really get from it
(an engine block or a woodpile stops rifle rounds, hay, boards and wire do not), but the types are few
and coarse so a player can read them at a glance: "car = cover, bales = hiding place, shed = wall you
can't see through, fence = slows you, hides nothing".

---

## 1. Prop types (`data/props.json`)
Five types. Each acts like a feature: one per cell, same LOS, cover and movement rules as hedge, wall and
building (`combat.md` §1.2, §3.1; `maps.md` §4), with its own row of numbers.

| Type | Shape | Stands for (dressing assets) | Cover | Conc. | Opacity | Peek | Foot | Wheeled | Tracked | Drawn |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `vehicle` | polygon | parked or burnt car, tractor, trailer | heavy | 0.3 | 0.5 | yes | ×2.0 | — | ×2.0 | 1.5 m |
| `shed` | polygon | garden shed, outhouse, bus shelter | light | 0.5 | 1.0 | no | — | — | ×3.0 | 2.4 m |
| `pile` | polygon | woodpile, manure heap | heavy | 0.4 | 0.5 | yes | ×2.5 | — | ×1.5 | 1.4 m |
| `bales` | polygon | round bales stacked two high | light | 0.6 | 1.0 | yes | ×3.0 | — | ×1.5 | 2.4 m |
| `fence` | line | picket or mesh garden fence | none | 0.1 | 0 | no | ×2.0 | — | ×1.0 | 1.2 m |

"—" = impassable (multiplier 0). Why each value: `docs/research/24-map-props.md` §2–§6. In short:
- **vehicle:** heavy because the man behind it uses the engine block and wheels; the HMG goes through,
  as through a car. Opacity 0.5: 1.5 m hides a crouching man, not a standing one; two cars in a row
  block sight. Men climb over a bonnet (×2.0, as a hulk); a tank crushes a car (×2.0); wheels go round.
- **shed:** boards and tin stop nothing (light) but you cannot see through or over them (1.0, no peek).
  Impassable on foot like a building, and **not garrisoned** (`buildings.md` does not apply: props are
  not buildings). A tank pushes through (×3.0).
- **pile:** a woodpile or manure heap stops rifle rounds as well as a wall does (heavy), and is as high
  as a car (0.5).
- **bales:** hide everything behind them (1.0, peek, like a hedge) and stop nothing (light).
- **fence:** the only line type: see-through, no cover, but a man must climb it and wheels can't cross it.

**Not a type:** the `hulk` feature (`combat_rules.json`, `features.csv`) stays for wrecks the sim makes
later; maps do not place it. A burnt-out car on a map is a `vehicle` prop.

**Hunter's high seat:** no type. It is an open frame (four legs, cabin at 3 m): nothing solid below
2.5 m, so it hides nothing at ground height and a man walks between its legs. `map01-dressing.md` now
counts open frames as `small`.

`max_cells` (8): the most cells one polygon prop may cover (32 m², a tractor and trailer together). Anything
bigger is a building.

## 2. Map format (`map.json` → `features`, schema already accepts it)
Two new entry shapes, next to hedge/wall (line) and building (polygon):
```json
{"id": "farm_tractor", "type": "vehicle", "asset": "tractor", "polygon": [[216,386],[220,386],[220,390],[216,390]]}
{"id": "village_fence_w1", "type": "fence", "asset": "fence_garden", "line": [[453,481],[473,481]]}
```
- `type`: a key of `props.json` → `props`; `polygon` for the polygon types, `line` for `fence`.
- `asset`: what is drawn there, a key of the map's `dressing.json` → `assets`; that asset is class
  `bulky` and its `prop` equals `type`. The sim stores it per entry for the presentation and never reads it.
- No `height_m`, no `kind`: height comes from the type (grey box) or the asset (dressed).

### 2.1 Rasterisation (adds to `maps.md` §3)
1. **Polygon props:** the cells whose centre is inside (rule P), exactly as buildings. Each must cover
   1 to `max_cells` cells, and none may be road, track or water (the loader fails the map otherwise, as
   for buildings).
2. **Fence:** the walked cells of each segment, both end cells included, and **roads and tracks cut
   gaps** in it, as in hedges and walls.
3. **One feature per cell, by precedence** (file order never matters):
   `building > shed > vehicle > pile > bales > wall > hedge > fence`. Map rules (section 4) keep props
   apart from everything else, so on a valid map no prop cell is contested; the order only makes any
   map load the same way everywhere.
4. Movement, LOS, cover and concealment then read the cell's feature as today, with the prop's numbers.
   One exception: a fire mission aimed into a prop is observed when its observer sees the prop, since the
   prop's own cells add no opacity to that one ray (`indirect-fire.md` §1.1, #1208).
   Nothing else changes: soldiers taking cover do not stand on prop cells and do not walk over them to
   reach cover (`formations.md` §11.4 and §11.11, #241: "feature" includes props); a squad can still walk through a
   passable prop cell at its multiplier.
5. **Elevated LOS** (`buildings.md` §7.2): when the ray is elevated (a soldier on an upper floor at
   either end), prop cells of every type add no opacity, as hedge and hulk cells: the tallest prop
   (2.4 m) is lower than a hedge's standards and far below a first floor (3.5 m).

### 2.2 Sim notes (for the loader issue)
- `Feature` gains `Vehicle = 5, Shed = 6, Pile = 7, Bales = 8, Fence = 9` (append only). Their sight
  (`cover`, `concealment`, `opacity`, `peek`), movement multipliers and drawn height come from
  `props.json`, read into the same per-feature tables as `combat_rules.json` → `features` and
  `features.csv`. `props.json` must have exactly these five keys and `max_cells`; it goes into the data
  content hash like every rules file.
- The map keeps each prop entry (`id`, `type`, `asset`, its cells) for drawing, like `MapBuilding`.
- `kMaxRasterWork` counts polygon props as buildings and fences as lines.

## 3. Worked examples
Open grid, observer O = (10, 50), target T = (110, 50): a straight row, L = 200 m, S = 100, ℓ = 2 m,
`los.peek_cells` 2.
- A `vehicle` cell at (60, 50): opacity **0.5**, clear; the shot's hit chance × (1 − 0.5).
- Vehicle cells at (60, 50) and (61, 50): **1.0**, blocked.
- A vehicle at (108, 50) (2 cells from T): peek, adds 0. A `shed` there: 1.0, blocked (no peek).
- A `fence` cell anywhere: 0.

Cover, rifleman T = (50, 50), prop cell at (51, 50), shooter Q = (100, 50): `vehicle` heavy (a rifle
hit strikes the car half the time and stops; `combat.md` §3.4 numbers for a wall apply unchanged),
`pile` heavy, `bales` light (×0.7, nothing stopped), `shed` light, `fence` none (concealment 0.1).
With Q = (0, 50) the prop is behind him: none.

Movement (`maps.md` §4 formula, × 16 and rounded): an open cell with a car costs
round(1.2 × 2.0 × 16) = **38** on foot, impassable on wheels, round(1.4 × 2.0 × 16) = **45** tracked; a
field cell with bales round(1.4 × 3.0 × 16) = **67** on foot; an urban cell with a fence 38 on foot,
round(1.5 × 1.0 × 16) = **24** tracked; an open cell with a shed is impassable on foot, round(1.4 × 3.0 × 16)
= **67** tracked. The wheeled and tracked figures hold away from cells blocked for that mobility: since
#161 a passable cell next to one, or on the map edge, is a tight cell and costs 8 times as much, capped
at 254 (`vehicles.md` §9.3; a car cell at the map edge costs min(45 × 8, 254) = **254** tracked).

## 4. Map rules (validator, lead issue)
A prop must not change anything the map already promises:
1. **Clear ring:** every prop cell is at Chebyshev distance ≥ 2 from every road, track and water cell,
   every building cell, every gap cell (a hedge, wall or fence cell cut by a road or track), and every
   cell of any other feature entry (props included). So a prop never touches a road (the vehicle
   clearance of `vehicles.md` §9 is unchanged), never takes a building's door cell or a dressing entrance
   cell (`buildings.md` §1, `dressing.json` → `buildings`), never narrows a gap, and two props never merge
   into one obstacle.
2. **Spawns:** every prop cell centre is at least **40 m** (Chebyshev) from every scenario force's `at`,
   and the demo rule stands: demo spawns are ≥ 100 m from every feature cell, props included.
3. **Assets:** `asset` exists in the map's `dressing.json`, is `bulky`, and its `prop` equals the entry's
   `type`; for each `bulky` asset, the sum of its `count`s in `dressing.json` → `areas` equals the number of
   map entries that draw it.
4. **Shape:** polygon types with `polygon`, `fence` with `line` (schema); 1 to `max_cells` cells
   (needs the rasteriser, as `maps.md` "Validator checks wanted" item 4).

## 5. Map 01 placement (26 entries, 110 cells)
Chosen so each area of `dressing.json` gets its bulky counts, every rule of section 4 holds, and the
props add tactics without moving the balance much: the cars and woodpiles give cover inside the village
and farm (places already fought over), a burnt car and the bus shelter mark the village's south
entrance on either side of the road, garden fences slow movement between back gardens, and one bale stack
per field gives a hiding place, not a fort, mid-field. Cells are inclusive ranges; polygons are cell
rectangles (`[[2x0, 2y0], [2x1+2, 2y0], [2x1+2, 2y1+2], [2x0, 2y1+2]]`), fences run along cell centres.

| id | type | asset | cells x | cells y | Where |
| --- | --- | --- | --- | --- | --- |
| `farm_tractor` | vehicle | tractor | 108–109 | 193–194 | farmyard, north of the barn |
| `farm_trailer` | vehicle | trailer | 112–114 | 193 | beside the tractor |
| `farm_car` | vehicle | car_parked | 100 | 200–201 | east of the farmhouse |
| `farm_woodpile_w` | pile | woodpile | 85 | 200–201 | west of the farmhouse |
| `farm_woodpile_e` | pile | woodpile | 85 | 190–191 | inside the west wall |
| `farm_manure` | pile | manure_heap | 99–100 | 177–178 | between the shed and the barn |
| `village_bus_shelter` | shed | bus_shelter | 253 | 227–228 | west of the road at the south entrance |
| `village_car_burnt` | vehicle | car_burnt | 260 | 228–229 | east of the road at the south entrance |
| `village_car_street` | vehicle | car_parked | 260 | 242–243 | parked along the street, house 4 to shop |
| `village_car_drive` | vehicle | car_parked | 250–251 | 238 | driveway between houses 1 and 2 |
| `village_car_yard` | vehicle | car_parked | 283 | 283–284 | yard behind the workshop |
| `village_woodpile_1` | pile | woodpile | 233–234 | 232 | garden behind house 1 |
| `village_woodpile_2` | pile | woodpile | 233–234 | 280 | garden behind house 3 |
| `village_woodpile_3` | pile | woodpile | 282–283 | 250 | garden behind the shop |
| `village_shed_1` | shed | garden_shed | 233 | 246 | garden behind house 2 |
| `village_shed_2` | shed | garden_shed | 277 | 236 | garden behind house 4 |
| `village_shed_3` | shed | garden_shed | 281 | 266 | garden behind house 5 |
| `village_fence_w1` | fence | fence_garden | 226–236 | 240 | west gardens, houses 1 / 2 |
| `village_fence_w2` | fence | fence_garden | 226–236 | 275 | west gardens, churchyard / house 3 |
| `village_fence_w3` | fence | fence_garden | 226–236 | 290 | west gardens, north of house 3 |
| `village_fence_e1` | fence | fence_garden | 276–288 | 243 | east gardens, house 4 / shop |
| `village_fence_e2` | fence | fence_garden | 278–288 | 257 | east gardens, shop / house 5 |
| `village_fence_e3` | fence | fence_garden | 278–288 | 275 | east gardens, house 5 / workshop |
| `field_sw_bales` | bales | hay_bales | 180–181 | 120 | middle of field_sw |
| `field_se_bales` | bales | hay_bales | 320–321 | 110 | middle of field_se |
| `field_w_bales` | bales | hay_bales | 160–161 | 282 | north part of field_w, west of the track |

**Since #682** the village and farm plots (`map01-plots.md` §2-3) remove `village_fence_w1`, `village_fence_e1`,
`village_fence_e2` and `village_fence_e3` (their lines are now full plot boundaries) and add 18 fences
(`fence_plot_*`) and 2 garden sheds (`shed_plot_w1`, `shed_plot_w3`): 42 prop entries on map 01. All are in
`map.json`; the table above is the first placement.

**Since #696** the denser village (`map01-village-density.md` §3) removes `fence_plot_w1_front`,
`fence_plot_w3_front_n` (now the wall `wall_plot_w3_front`), `village_fence_w2` and `village_fence_w3`, re-draws
`fence_plot_e1_e2`, `fence_plot_e2_e3`, `fence_plot_e3_e4` and `fence_plot_east_back`, and adds 2 garages, 2
privies, a hen house, a lean-to (all `shed`) and a trailer (`vehicle`): 45 prop entries on map 01. **Since #811**
the cover on the approaches (`map01-cover.md` §3) adds four burnt-out cars (`vehicle`, state husk) and four bale
stacks (`bales`): 53.

The entries for `map.json`, appended to `features` after the buildings (order does not matter):
```json
{"id": "farm_tractor", "type": "vehicle", "asset": "tractor", "polygon": [[216, 386], [220, 386], [220, 390], [216, 390]]},
{"id": "farm_trailer", "type": "vehicle", "asset": "trailer", "polygon": [[224, 386], [230, 386], [230, 388], [224, 388]]},
{"id": "farm_car", "type": "vehicle", "asset": "car_parked", "polygon": [[200, 400], [202, 400], [202, 404], [200, 404]]},
{"id": "farm_woodpile_w", "type": "pile", "asset": "woodpile", "polygon": [[170, 400], [172, 400], [172, 404], [170, 404]]},
{"id": "farm_woodpile_e", "type": "pile", "asset": "woodpile", "polygon": [[170, 380], [172, 380], [172, 384], [170, 384]]},
{"id": "farm_manure", "type": "pile", "asset": "manure_heap", "polygon": [[198, 354], [202, 354], [202, 358], [198, 358]]},
{"id": "village_bus_shelter", "type": "shed", "asset": "bus_shelter", "polygon": [[506, 454], [508, 454], [508, 458], [506, 458]]},
{"id": "village_car_burnt", "type": "vehicle", "asset": "car_burnt", "polygon": [[520, 456], [522, 456], [522, 460], [520, 460]]},
{"id": "village_car_street", "type": "vehicle", "asset": "car_parked", "polygon": [[520, 484], [522, 484], [522, 488], [520, 488]]},
{"id": "village_car_drive", "type": "vehicle", "asset": "car_parked", "polygon": [[500, 476], [504, 476], [504, 478], [500, 478]]},
{"id": "village_car_yard", "type": "vehicle", "asset": "car_parked", "polygon": [[566, 566], [568, 566], [568, 570], [566, 570]]},
{"id": "village_woodpile_1", "type": "pile", "asset": "woodpile", "polygon": [[466, 464], [470, 464], [470, 466], [466, 466]]},
{"id": "village_woodpile_2", "type": "pile", "asset": "woodpile", "polygon": [[466, 560], [470, 560], [470, 562], [466, 562]]},
{"id": "village_woodpile_3", "type": "pile", "asset": "woodpile", "polygon": [[564, 500], [568, 500], [568, 502], [564, 502]]},
{"id": "village_shed_1", "type": "shed", "asset": "garden_shed", "polygon": [[466, 492], [468, 492], [468, 494], [466, 494]]},
{"id": "village_shed_2", "type": "shed", "asset": "garden_shed", "polygon": [[554, 472], [556, 472], [556, 474], [554, 474]]},
{"id": "village_shed_3", "type": "shed", "asset": "garden_shed", "polygon": [[562, 532], [564, 532], [564, 534], [562, 534]]},
{"id": "village_fence_w1", "type": "fence", "asset": "fence_garden", "line": [[453, 481], [473, 481]]},
{"id": "village_fence_w2", "type": "fence", "asset": "fence_garden", "line": [[453, 551], [473, 551]]},
{"id": "village_fence_w3", "type": "fence", "asset": "fence_garden", "line": [[453, 581], [473, 581]]},
{"id": "village_fence_e1", "type": "fence", "asset": "fence_garden", "line": [[553, 487], [577, 487]]},
{"id": "village_fence_e2", "type": "fence", "asset": "fence_garden", "line": [[557, 515], [577, 515]]},
{"id": "village_fence_e3", "type": "fence", "asset": "fence_garden", "line": [[557, 551], [577, 551]]},
{"id": "field_sw_bales", "type": "bales", "asset": "hay_bales", "polygon": [[360, 240], [364, 240], [364, 242], [360, 242]]},
{"id": "field_se_bales", "type": "bales", "asset": "hay_bales", "polygon": [[640, 220], [644, 220], [644, 222], [640, 222]]},
{"id": "field_w_bales", "type": "bales", "asset": "hay_bales", "polygon": [[320, 564], [324, 564], [324, 566], [320, 566]]}
```

**Checked** (independent Python rasteriser of `maps.md` §3 plus §2.1 above, with and without the #161
gateways): no rule of section 4 is broken; no building loses a door cell; no fence is cut (none crosses
a road or track); nearest prop to a demo spawn 161 m (`field_se_bales` to the rifle squad at (620, 60));
nearest to a `hold_wall` spawn 48 m (`village_shed_2` to the rifle squad at (600, 425)).

## 6. Hash impact
- **Every run that loads `data/`** changes once the loader lands, because `props.json` joins the data
  content hash: armed, demo (also in Unreal), map 01, map 01 battle, hold_wall, mortar duel, smoke and AI
  vs AI. Movement and pathbench do not load data and stay.
- **Map 01's cells change** (110 new feature cells), so the five map 01 runs also play out differently,
  not only hash differently. The lead re-runs the reference table after the merge; the sim PR reports
  the AI vs AI winner and tick, and re-runs the #243 20-seed soak (`docs/research/22-ai-vs-ai-balance.md`)
  so a balance shift is seen, not discovered later.

## 7. Tests the sim must pass (T-PROP)
- **T-PROP-1 (rasterising and precedence):** the T-MAP-4 map (64 × 64 cells, track along row 10) with the
  hedge replaced by a **fence** from (21, 0) to (21, 127) (column 10), the same wall from y 41 to 61, the
  same building `[[18,30],[24,30],[24,34],[18,34]]` (cells (9..11, 15..16)), a **vehicle**
  `[[20,40],[24,40],[24,44],[20,44]]` (cells (10..11, 20..21)) and a **shed** `[[16,30],[20,30],[20,32],[16,32]]`
  (cells (8..9, 15)). Expected, in any file order: (10, 10) no feature (track gap in the fence);
  (10..11, 20..21) vehicle (vehicle > wall); (10, 22..30) wall (wall > fence); (9..11, 15..16) building;
  (8, 15) shed, (9, 15) building (building > shed); every other cell of column 10 fence.
- **T-PROP-2 (movement):** the costs of section 3: car on open 38 / impassable / 45; bales on field 67 foot;
  fence on urban 38 foot, impassable wheeled, 24 tracked; shed on open impassable foot and wheeled, 67 tracked.
- **T-PROP-3 (LOS):** section 3's grid: vehicle at (60, 50) → 0.5 (± 1e-4), clear; vehicles at (60, 50)
  and (61, 50) → 1.0, blocked; a pile at (60, 50) and a vehicle at (61, 50) → 1.0, blocked; vehicle at
  (108, 50) → 0; shed at (60, 50) → 1.0 and shed at (109, 50) → 1.0 (no peek); bales at (60, 50) → 1.0,
  at (109, 50) → 0 (peek); fence at (60, 50) → 0. Each symmetric (`los(O,T) = los(T,O)`). Once
  elevated LOS is built (`buildings.md` §7.2): the same rays with `elevated` true all give 0.
- **T-PROP-4 (cover):** T = (50, 50) rifleman, prop cell (51, 50), Q = (100, 50): vehicle heavy / 0.3,
  pile heavy / 0.4, bales light / 0.6, shed light / 0.5, fence none / 0.1 (class / concealment); Q =
  (0, 50): none / 0 for each. Same T as class `mbt` with the vehicle: cover none, concealment 0.3.
  Then T-COV-2 with the wall cell replaced by a **vehicle** cell gives the same rates (0.208 ± 0.01 hit
  or struck, struck share 0.5 ± 0.02), and with **bales** no `CoverHit` and `Hit` / shots =
  0.3473 × 0.7 = 0.243 (± 0.01).
- **T-PROP-5 (loader failures):** each fails the load, naming the entry: a vehicle polygon covering a
  road cell; a polygon prop covering no cell centre; a 3 × 3-cell pile `[[0,0],[6,0],[6,6],[0,6]]`
  (9 > `max_cells`); `"type": "hulk"`; a fence with a `polygon`; `props.json` without `fence` or with
  an extra key.
- **T-PROP-6 (map 01 oracle):** loading map 01 (since #811 with its 53 prop entries, `map01-cover.md`)
  gives prop cells vehicle 27, pile 14, shed 24, fence 213, bales 14 (292), and hedge, wall, building and every
  terrain count exactly as T-MAP-6. Probes: (108, 193) vehicle · (114, 193) vehicle ·
  (99, 177) pile · (253, 228) shed · (260, 229) vehicle · (222, 240) hedge · (236, 242) hedge (both on
  `hedge_plot_w1_w2`) · (226, 240) no feature (hedge before #696) · (244, 237) shed (`garage_w1`) · (232, 236) shed
  (`privy_w1`) · (276, 248) vehicle (`trailer_e2`) · (253, 282) wall (`wall_plot_w3_front`) · (181, 120) bales ·
  (182, 120) field, no feature. Every building keeps all
  its door cells (`buildings.md` §1).

## 8. Drawing (Unreal)
- Grey box: each prop cell a block of the type's `height_m` (vehicle dark red, shed brown, pile tan,
  bales straw yellow, fence a 0.1 m-thick panel along the walked cells).
- Dressed (#222): the entry's `asset`, centred on its cells' bounding box, long side along the box's long
  side, footprint within the box (fences: panels along the walked cells, posts at cell corners). The
  asset may overhang the cells by up to 0.3 m and must not reach a neighbouring road cell (section 4
  ring keeps one free cell). A shed's door faces the nearest house.

## 9. Not yet
Props that the sim damages, burns, flips or crushes are designed in `destruction.md` (#610; not built):
states per type, the damage matrix, and a map entry's starting `state`. Still not yet: props pushed aside,
sheds with garrisons, height LOS (props are 2D like every feature), marsh reeds with an
`opacity_per_m` (proposed 0.025, research §7; after props land and the balance is re-measured), props
from the terrain pipeline.
