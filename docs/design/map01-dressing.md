# Map 01 dressing plan (v1: #244, feeds the Unreal visual pass #222)

*What goes where on map 01 (Brodek crossroads), how dense it is, which objects must match the sim and
which are cosmetic, and which free asset each one comes from.* The data a placement script reads is
`data/maps/greybox_01/dressing.json` (schema `data/schema/dressing.schema.json`). This page gives the rules
and the reasons; the JSON gives the numbers. When they disagree, the JSON is a bug: fix one to match the other.

Read with: `maps.md` (map format, rasterisation, why each feature is there), `buildings.md` §1, §3 and §13
(door cells, floors, where garrisoned soldiers are drawn), `combat.md` §1 (what blocks sight),
`docs/art/look-bible.md` and `docs/art/visual-target.md` (the look).

**Realism vs fun, in one line:** the map should look like a real Polish-style village in November, but
nothing on screen may tell the player something the sim does not do. Where those clash (tall reeds,
parked cars, garden fences), the sim wins for now and section 4 says what it would take to have both.

---

## 1. How to use this (Unreal lane, #222)
1. Draw the **sim features** (hedges, walls, buildings) from the **rasterised cells** (`maps.md` §3), never
   from the polylines. Gaps cut by roads and tracks are therefore exact, and they follow the map when
   gateways (#161) or later maps change it.
2. Draw the ground per terrain cell (`maps.md` "Drawing it"), then layer each area's items from
   `dressing.json` → `areas`. An area's cells are the union of its `where` entries.
3. Scatter with the placement script's own seeded random (`dressing.json` → `seed`, 244), never the sim's
   `Rng`. Same seed, same layout.
4. Apply the class rules of section 2 to every object before placing it. Anything that fails a rule is
   moved (up to 2 m) or dropped, never squeezed in.
5. Draw each asset of class `bulky` only on the cells of a map prop entry that names it (`props.md` §5, §8),
   once the props loader lands; never scatter it. Until then, skip them.

Densities in an item: `per_ha` (objects per hectare of the area), `spacing_m` (along a line), `cover_pct`
(share of the area's ground, or of its `band_m`), `count` (in the whole area). `band_m` = `[from, to]`
metres from the area's edge, inward (`null` = no limit); for a line feature (hedge), outward from its cells.

## 2. The four classes
Every asset in `dressing.json` has a `class`. The class decides where it may go.

| Class | What | Examples | May go |
| --- | --- | --- | --- |
| `sim` | draws a sim feature | hedge mass, walls, wall piers, buildings | on **exactly** that feature's cells, nowhere else (2.1, 2.2, 2.4) |
| `soft` | ground cover; anything a man walks through; anything rigid ≤ 0.5 m high (stepped over) | grass, leaf litter, crops, reeds, shrubs in woods, puddles, kerbs, low rubble, fallen logs, decals | anywhere in its area; on road and track cells only flat decals (puddles, patches, leaves, manholes) |
| `small` | rigid, footprint ≤ 0.8 m and height ≤ 1.2 m; or thin (footprint ≤ 0.6 m) of any height; or an open frame (legs ≤ 0.2 m, nothing else below 2.5 m) | poles, posts, single tree trunks, bins, barrels, tyres, gravestones, signs, a high seat | off roads, tracks, water and feature cells, with the keep-clear rules of 2.6 |
| `bulky` | anything else rigid | parked cars, sheds, woodpiles, bales, tractors, garden fences | **only** on the cells of the map prop entry that draws it (section 4, `props.md`) |

**Why 1.2 m and 0.5 m.** The sim's own wall is 1.2 m and does not block sight (`combat.md` §1.2), so a
cosmetic object no taller and no wider than a man cannot hide anything the sim shows. A man steps over
0.5 m without the picture looking wrong, so a fallen log or a kerb is fine where nothing slows him. A
footprint over 0.8 m would make soldiers visibly walk through it.

### 2.1 Hedges (`hedge_mass`, sim)
- Fill every hedge cell: 2 m wide (bulge ±0.3 m), top 1.8–2.2 m, never below 1.8 m, matching
  `features.csv` height 2.0 m. Nothing hedge-like on any other cell.
- The sim says a hedge **blocks sight** (`opacity` 1.0). Late-autumn hedges are bare twigs, so the mass must
  still read opaque: dense twigs, ivy and privet through it. A see-through hedge is a defect.
- Corners: the line walk visits both side cells at a diagonal step, so a diagonal hedge has no holes. Draw
  it that way.
- Inside hedge cells only: a standard oak or ash every ~40 m (`hedge_standard`) and a post-and-wire
  fence along the field side for 60 % of each hedge's length (`fence_post_wire`).
- A 2 m strip of uncut verge grass on both sides outside the cells.

### 2.2 Walls (sim)
Walls are 1.2 m (±0.1 m), on exactly their cells, about 0.6 m thick, centred in the cell. Corners filled
(as hedges). Where a road or track cuts a wall, a **pier** stands in the wall cell on each side of the gap
(`wall_pier`, 1.3–1.5 m): the gap must read as a way through.

| Wall | Look | Asset |
| --- | --- | --- |
| `wall_farmyard` | dry fieldstone, lime-mortar cap | `wall_fieldstone` |
| `wall_churchyard` | whitewashed rendered brick, tiled coping. Continuous: the sim gives it **no gap**, so no gate is drawn (men climb it at ×3.0, like any wall) | `wall_churchyard` |
| `wall_village_sw/se/nw/ne` | brick plinth with a steel railing to 1.2 m, or rendered block | `wall_brick_garden` |
| `wall_east_field` | dry fieldstone, as the farm | `wall_fieldstone` |

Expected gaps on today's map (rasterised, check values for the script): `wall_farmyard` has one gap
cell, (123, 206), where `track_farm` enters; `hedge_w_south` has three, (144..146, 220); `hedge_w_east`
has one, (220, 253). No other hedge or wall has a gap. When #161's gateways land, these widen; the script
must take them from the cells, not from this list.

### 2.3 Woods: sight should thicken with depth
The sim's forest is `opacity_per_m` 0.02: 25 m of wood halves sight, 50 m blocks it (`combat.md` §1.2).
The picture should agree, so the woods are dressed in depth bands measured inward from the polygon edge:

| Band | Trees | Shrubs (`shrub_understorey`) |
| --- | --- | --- |
| 0–10 m | birch and oak; no pine within 6 m of the edge | 5 % cover, ≤ 1.0 m |
| 10–25 m | all species; hornbeam starts | 20 % cover, ≤ 1.5 m |
| > 25 m | all species | 35 % cover, up to 2.5 m |

Stems: pine 180, birch 110, hornbeam 80, oak 60, dead snags 10 per hectare (440 live stems/ha, a
managed mixed wood; spacing about 4.8 m). Sanity check: 440 stems/ha of about 0.35 m average diameter
leave a 50 m sight line clear about `e^(−0.044 × 0.35 × 50)` ≈ 46 % of the time on trunks alone; the
deeper shrub bands close the rest. So at close zoom you see into the first 10–20 m and not through.

### 2.4 Buildings (sim footprint, look by building)
- Walls stand on the polygon (the sim blocks its cells). Nothing outside it except: eaves and gutters up to
  0.5 m beyond the polygon **above 2.5 m**, and steps or sills up to 0.3 m beyond it at the ground.
- **Storeys are 3.5 m**, the sim's `garrison.floor_height_m`. Floor f's floor level is at `f × 3.5` m;
  window sills at `f × 3.5 + 0.9` m. Garrisoned soldiers are drawn crouched at `f × 3.5 + 0.5` m on
  their slot's wall face (`buildings.md` §13), so a window sill sits just above them.
- **Eaves at `height_m`**; the roof is extra, above it. `height_m` sets floors and capacity, so the walls
  carry exactly `floors(b)` storeys of windows (`buildings.md` §3 table).
- **Windows on every facade and every floor, about every 2 cells (4 m).** Every facade cell is a firing
  slot, so a garrisoned soldier can be on any wall. Presentation may snap his drawn position along the
  wall to the nearest window on his floor, at most 1 cell (2 m) away; shots still use his sim position.
  This is the Unreal lane's call (#222); say in the PR if it is not done.
- Looks: `dressing.json` → `looks` (roof, walls, windows, doors, extras, sources) and the table in section 6.
- `kind` stays presentation only (`maps.md` §3, item 4). Both barns have `kind` barn but different looks
  (`barn_farm`, `workshop`), so the look is chosen per building.

### 2.5 Entrances
In the sim **every door cell is a door** (`buildings.md` §1): a squad goes in at the door cell nearest
its centroid, so it can enter from any side that has passable ground. On map 01 every side of every
building has door cells. So:
- every side gets **one entrance**: a `door`, `big_door` or `shopfront` on the front and back, an
  `entry_window` (a ground-floor window with its sill at 0.9 m, glass out, shutters open) on the others;
- the entrance sits over the side's **middle door cell** of the building's main part (`parts[0]`, #667,
  `map01-buildings.md` §2; of the whole building if the main part has none on that side) (listed per building in `dressing.json` →
  `buildings` → `entrances` → `cell`; centre at `(2cx + 1, 2cy + 1)` m);
- a man entering disappears at his door cell (`buildings.md` §13). If a later pass animates it, he walks to
  the nearest entrance on that side.

Real houses have one or two doors, not four. The entry window is the honest compromise: soldiers do go
in through ground-floor windows, and it costs nothing in the sim.

### 2.6 Keep-clear rules for `small` objects
A `small` object is dropped or moved if its footprint touches:
1. a road or track cell (the driving surface stays clear; poles and avenue trees stand beside it);
2. a feature cell (except `hedge_standard` and `fence_post_wire`, which belong inside hedge cells);
3. a water cell;
4. an entrance: its cell and the 1 cell on each side of it along the facade;
5. a gap cell in a hedge or wall, or the 1 cell either side of the gap (gateways must look open);
6. another `small` object's cell (at most one per cell).
Trees in the open (`tree_birch`, `tree_lime_avenue`, `tree_yard`, `tree_fruit`) also stay 2 cells clear of buildings.

#### 2.6.1 Tree clearance under power lines (#371)
Real networks keep wires out of trees: a tree in the line is a fault, a fire or a dead lineman, so
distribution companies cut a clear space around every span (`docs/research/32-power-line-clearance.md`).
Numbers: `dressing.json` → `power_lines` and each tree asset's `crown_radius_m`.

**Terms.** A **span** is the straight line, seen from above, between two consecutive poles of a line, or a
**service drop** from a pole to the point where it meets a house or the shop (the middle of the facade
nearest the pole, at the eave). A **tree** is any asset with `crown_radius_m` (every `tree_*`,
`snag_dead`, `hedge_standard`; the schema enforces this). Distance `d` = the horizontal distance from the
trunk centre to the nearest point of the span segment.

**Rules** (applied with section 2.6, before a tree is placed; a tree that fails is moved up to 2 m to pass, or
dropped, never squeezed in):
1. **Crown clear of every span:** `d ≥ crown_radius_m + wire_clear_m` (2 m). This holds for every span,
   service drops included, so a yard or fruit tree next to a drop moves or goes.
2. **Avenue on the far side:** along `main_road` the avenue (`tree_lime_avenue`) is planted on the **east
   side only**; the pole line keeps the west side. Rule 1 would drop the west row anyway (below); saying it
   in the area rule keeps the placement script simple and the road reads as planned, not gap-toothed.
3. **Woods corridor:** where a span crosses forest cells, the strip `woods_corridor_m` (10 m) wide,
   centred on the span, has no tree and no shrub taller than 2 m; ground cover (`soft`) stays, so the cut
   reads as a grassy ride. Rule 1 still applies at the corridor's edge: a pine (crown 3 m) may stand at
   `d` = 5 m, the edge itself; an oak (crown 6 m) stands 8 m back, as real cut edges are ragged. Map 01 has no line through a
   wood (both woods are ≥ 200 m from `main_road` and `track_farm`), so this is for later maps.
4. Poles themselves keep section 2.6 (they are `small`), and hedge masses (2 m, `sim`) stay under the wires:
   only their standards (`hedge_standard`) must clear.

**Worked examples (map 01).** Road cells are ±3 m from the `main_road` centre line (`half_width_cells` 1),
the poles stand 8 m west of it, avenue trunks 4 m outside the road cells (7 m from the centre).
- West avenue tree: 7 m west of the centre, 1 m from the span → `d` = 1 < 4 + 2 = 6: **dropped** (it was the
  tree in the wires the PO saw). East avenue tree: 7 m east, 15 m from the span → kept.
- `hedge_standard` (crown 5 m) in a hedge whose cell is 3 m from the `track_farm` span: needs `d ≥ 7`;
  moved 2 m it reaches 5: **dropped**.
- `tree_fruit` (crown 2.5 m) in a garden 3 m from a service drop: needs 4.5 m; a 2 m move along the garden
  away from the drop passes (5 m), so it is **moved**.
- Lone `tree_birch` (crown 3 m) on pasture 12 m from any span: passes.

**Realism vs fun.** Real low-voltage minimums are 1 m or less from the crown; 2 m is generous so the wires
read as clearly clear at the camera's distance, with winter crowns swaying. **Taste call:** the line could
instead run behind the west avenue (field side); the east-only avenue was chosen because it keeps the
pole line where the dressing plan and the street lamps (village area) already put it.

### 2.7 The camera must still see the men
- Outside the woods, deciduous trees are bare (late autumn): seen from the side, their crowns hide little.
- Pines keep a dense crown, oaks keep dry leaves, and even bare broad crowns (yard trees, the avenue) thicken
  at a steep camera angle. Over a spotted unit **any** crown must not hide the
  unit or its icon at tactical zoom (crown fade or cut-out near units or under the cursor). Technique:
  Unreal lane.

## 3. Mood
`dressing.json` → `mood`: **overcast, late autumn**, the look bible's recommended slice mood. HDRI
`overcast_soil_puresky` (Poly Haven, already in the local library). Wet ground (wetness 0.7), puddles
about 12 % on wet surfaces (the bible's 10–15 %; more in yards and ruts, fewer on asphalt), light haze
that softens anything past ~300 m. Deciduous trees bare except oaks, which hold dry brown leaves.
Pines evergreen. Grass dull yellow-green, fields brown, no snow. Early spring uses the same assets with
the fields changed (winter wheat greener, fallow flattened) and a few buds.

The story it tells (Pillar 2, gritty): people left in a hurry. Fields went unharvested, shutters are half
down, washing is gone, and shells have landed in the street and gardens. Damage is light: buildings are
indestructible in M1, so only facades get scorch and chip decals and low rubble underneath. No breaches.

## 4. Bulky props (sim features, #248) and the compromises made
The issue asked for parked vehicles, sheds, woodpiles and haystacks. Each is bigger than a man. Placed as
cosmetic objects they would either hide units the sim can see or be walked through by soldiers. So each is
a **map prop** (`props.md`, #248): a small feature of type `vehicle`, `shed`, `pile`, `bales` or `fence`
with its own cover, sight and movement, placed cell-exact in `map.json`. Every `bulky` asset names its
type (`dressing.json` → `assets` → `prop`); the area counts below equal the map's prop entries
(`props.md` §5 lists them). They are drawn once the props loader lands (sim issue from #248); adding them
changes map 01's cells and hashes then. The hunter's high seat is an open frame (nothing solid below
2.5 m) and is now `small`, scattered like any other.

Other compromises, all **fun first**:
- **Reeds are capped at 1.2 m.** Real common reed stands 2–3 m and would hide a squad, but the sim's
  marsh has no opacity. If tall reeds are wanted, marsh needs an `opacity_per_m` first (proposed 0.025 in
  `docs/research/24-map-props.md` §7, deferred until the props' balance effect is measured).
- **Garden fences only where the map has them.** Twenty garden fences are `fence` props (they slow men and
  stop wheels, hide nothing): the plots' street fronts, the east row's side and back boundaries and the
  kitchen gardens (`map01-plots.md`, #682). Anywhere else a fence appears only inside hedge cells (post and wire) and
  as the railing on garden walls.
- **Fields carry dry stalks and stubble, not standing crops.** The sim gives fields concealment 0.25 (a
  little hiding). Unharvested fallow up to 0.8 m reads as "a little hiding" and fits the story; standing
  maize would hide everything.
- **Craters are decals with at most 0.3 m of relief.** The sim's ground is flat apart from the ridge.

## 5. Areas (summary; numbers in `dressing.json` → `areas`)
| Area | Cells | What the player should see | Main items |
| --- | --- | --- | --- |
| `woods` | `wood_nw` (5.3 ha), `wood_se` (3.9 ha) | mixed pine-birch-oak wood, untidy, darker and thicker deeper in | ~4,100 trees in total, shrub bands (2.3), dead bracken 40 %, leaf litter, fallen logs, stumps |
| `hedges` | all 11 hedge features | continuous dense field hedges with the odd big tree | hedge mass, standards every 40 m, post-and-wire, verge strips |
| `field_sw_se` | `field_sw`, `field_se` | ADC's fields left unharvested: dry weedy fallow | fallow 0.4–0.8 m, 4 craters; 2 bale stacks (props) |
| `field_w` | `field_w` | stubble in rows along the track | stubble, 3 craters; 1 bale stack (prop) |
| `field_n` | `field_n` | fresh ploughing, rows north-south | furrows, 2 craters |
| `field_ne` | `field_ne` | winter wheat on the ridge's south slope, rows east-west | sprouts, 2 craters |
| `farm` | `farmyard`, `farm_pond`, the wall and farm buildings | a working farm left mid-chore | fieldstone wall with piers at the gap, mud yard, 12 % puddles, 2 yard trees, barrels, tyres, churns, crates; pond with reed fringe and 2 willows; tractor, trailer, woodpiles, manure heap, car (props) |
| `village` | `village`, its walls and 10 buildings | Brodek: two rows of rendered houses on the road, gardens behind, the church in its walled yard | orchard grass, kerbs and pavements on the road, 31 fruit trees, 2 yard trees, 4 Scots pines, 40 gravestones, 2 churchyard limes, bins, meter boxes, street lamps every 30 m, name signs, scorch, craters, low rubble; cars, a burnt car, sheds, fences, bus shelter (props) |
| `plots` | the `garden_*` and `path_*` terrain and the `hedge_plot_*` hedges (#682, `map01-plots.md`) | every house, the shop, the church and the farm in its own plot | clipped garden hedges (`hedge_garden`), dug beds and grass on the vegetable plots, slabs on the paths (ruts to the farmhouse and the workshop) |
| `marsh` | `marsh_e` (0.9 ha) | wet meadow gone to reed | 30 % standing water, low reeds 40 %, tussocks, 6 drowned willows, 4 alders |
| `ridge` | within 160 m of `ridge_ne`'s crest, open cells | rough pasture on a low rise | grass, 5 low rocks, 3 lone birches, a wayside cross at the end of `track_ridge`; a hunter's high seat (`small`, open frame) |
| `open_ground` | every `open` cell | meadow between everything else | rough grass, molehills, 16 craters (more near the village), a lone birch every ~3 ha |
| `main_road` | `main_road` | patched rural asphalt with an avenue and a power line | asphalt with gravel shoulders outside the village, potholes, avenue trees every 15 m both sides (not in the village), marker posts every 50 m, poles every 40 m on the west side, wires and service drops to each house |
| `tracks` | `track_farm`, `track_ridge` | wet dirt ruts | double rut with grass median, puddles 15 % in the ruts, a pole line beside `track_farm` to the farmhouse |

Rough counts for the frame budget (#222 must hold 60 fps on the 2080 Ti): about 4,100 trees in the
woods, about 115 avenue trees, about 50 other trees, about 35 poles, about 2,100 hedge metres and
about 700 wall metres; grass, crops and reeds over the whole 105 ha as distance-culled ground cover.

## 6. Buildings
Floors and capacity from `buildings.md` §3. Entrance cells: `dressing.json` → `buildings` (from a
rasteriser of the `buildings.md` rules, run for this plan).

| Building | kind, height | Floors | Look | Front | Entrances (side: kind) |
| --- | --- | --- | --- | --- | --- |
| `farmhouse` | house 9 m | 2 | `house_rendered`, more weathered | S, to the yard | S: door, N: door, E and W: entry window |
| `farm_barn` | barn 10 m | 2 | `barn_farm`: brick base, boarded upper, rusted corrugated roof | N, to the yard | E, W (gable ends) and N: big door; S: entry window |
| `farm_shed` | shed 4.5 m | 1 | `shed`: tarred boards, felt mono-pitch | N | N: door; E, W, S: entry window |
| `village_house_1..3` | house 9 m | 2 | `house_rendered` | E, to the road | E: door (front), W: door (garden); N and S: entry window |
| `village_house_4`, `village_house_5` | house 9 m | 2 | `house_rendered` | W, to the road | W: door (front), E: door; N and S: entry window |
| `village_shop` | shop 8 m | 2 | `shop`: grey render, shutters half down, blank sign | W, to the road | W: shopfront, E: door; N and S: entry window |
| `village_church` | church 14 m | 3 | `church`: white render, west tower to 26 m with a pyramid spire | W (tower) | W: door, S: door; N and E: entry window |
| `village_workshop` | barn 6 m | 1 | `workshop`: concrete block, roller door, broken strip windows | W, to the road | W: big door (roller), E: door; N and S: entry window |

**The church has three floors in the sim** (14 m, capped at 3), so its windows must give an opening near each slot
height (0.5, 4.0 and 7.5 m): a tall lower tier of round-headed windows (sill 3.2 m, head 6.2 m), a round
upper tier (7.2–8.6 m), and small low windows in the tower. The tower and spire above 12 m are
cosmetic. When height LOS lands they may need a sim height of their own.

House colours, roof material and chimney count vary per house from the placement seed (half tile, half
corrugated fibre-cement); no two neighbours the same colour.

## 7. Sources
Free and self-made only (ADR-0010 addendum). **No Fab or Megascans** until #39's licence check is done.
- **Already local** (`local: true` in the JSON; `D:\Contention\tools\cc0`, `CONTENTION_CC0`): ambientCG textures for
  brick, plaster, roof tiles, rock, ground, gravel, asphalt, paving, concrete, metal and wood; Poly Haven
  models for power poles and wires, street lamps, gutters, roller shutters, barrels, tyres, wheel rims,
  crates, gas bottles, bins, utility boxes, an air-con unit, a security light, a manhole cover, a
  chain-link fence and a covered car; the HDRI.
- **Own pipeline** (`kind: own`): deciduous trees from `tools/art/vegetation/bare_tree.py` (birch, oak,
  hornbeam, alder, willow, lime, fruit-tree variants).
- **Still to make or find** (`kind: tbd`): a hedge-strip generator, a conifer (Scots pine) generator,
  grass, verge, weed, reed and sprout cards, a rural house / church generator next to
  `tools/art/buildings/panel_block.py`, crater and scorch decals, debris, gravestones, signs (fictional
  text only, ADR-0008) and small farm props. #222 decides the order; the woods, hedges and houses give the
  biggest change on screen.

## 8. Checks (screenshots for #222)
From the game camera (RTS, ~45–50° pitch, 120–150 m) with `Contention.Overlay` on:
1. Every hedge and wall block of the overlay has a hedge or wall under it, and nothing hedge- or wall-like
   stands where the overlay has none. Gaps line up.
2. Each building's walls stand on its footprint; each side has one entrance over its listed cell.
3. No `small` object on a road, track, gap or entrance cell; each `bulky` object stands on the overlay's
   prop cells (one per prop entry) and nowhere else.
4. A squad in the open next to clutter stays fully visible; a squad in a field shows above the crop.
5. At close zoom, you can see 10–20 m into a wood and not through it.
6. Along `main_road`, `track_farm` and every service drop, no crown touches or comes near a wire
   (§2.6.1): the avenue stands on the east side only.

**Validator checks wanted (lead, separate `role:lead` issue).** The schema checks shapes and enums.
Cross-checks it cannot express: (1) schema-validate every `data/maps/*/dressing.json`; (2) `map` equals the
folder name; (3) every `where` id exists in that map's `terrain`, `features` or `relief`; (4) every item's
`asset` is a key of `assets`, and every building's `look` a key of `looks`; (5) `buildings` lists every
building feature of the map exactly once, and nothing else; (6) each building's entrance sides are
unique and each `cell` is a door cell of that building (`buildings.md` §1; needs the rasteriser, like
`maps.md` "Validator checks wanted" item 4); (7) `band_m` `to` > `from` when not null.

## 9. Not yet
Damage states for buildings (breaches, ruins; M1 buildings are indestructible), props and wrecks the sim
moves or destroys (`props.md` §9), tall reeds with marsh opacity, night and rain variants, interiors seen through
windows, animated garrison entry, maps from the terrain pipeline.
