# Maps (v1: format and grey-box map 01, #73)

*Designed here, not built yet. The sim issue "load map 01 into World" and the Unreal issue "draw map 01
as grey-box blocks" build it; both read the same files, so the rules below are the single truth for
which cell is what. Combat rules that use the result (LOS, cover, concealment): `docs/design/combat.md`.*

A map is **data, not art** (CLAUDE.md rule 3): a handful of vector shapes in JSON that the sim
rasterises onto its 2 m gameplay grid. Unreal draws the same shapes as blocks; it never decides
anything. Later, real-terrain maps from the terrain pipeline (M2) arrive as a CGRD grid instead of
shapes, and carry the same feature layer.

## Files
| File | What | Schema |
| --- | --- | --- |
| `data/maps/<id>/map.json` | size, terrain areas and routes, relief, features, optional georeference | `data/schema/map.schema.json` |
| `data/maps/<id>/scenario_<name>.json` | sides, start zones, forces placed at tick 0 | `data/schema/scenario.schema.json` |
| `data/features.csv` | movement multiplier and drawn height per feature type | `data/schema/features.schema.json` |
| `data/combat_rules.json` → `features` | sight and cover per feature type (#72) | `combat_rules.schema.json` |

Feature types are exactly the keys of `combat_rules.json` → `features`: `hedge`, `wall`, `building`,
`hulk`. Maps place `hedge`, `wall` and `building`; hulks are placed by the sim when a vehicle dies or is
immobilised (`wrecks.md`, #1319, designed), never by a map.

**Map props (#248, designed in `props.md`, not built):** maps may also place small features of five prop
types, `vehicle`, `shed`, `pile`, `bales` (polygons) and `fence` (a line), with their numbers in
`data/props.json`. They rasterise as buildings (polygons) or hedges (fence, gaps cut by roads), and the
full precedence is building > shed > vehicle > pile > bales > wall > hedge > fence (`props.md` §2.1).

## Coordinates
- Whole metres, **x east, y north**, origin at the south-west corner: the same frame as sim world
  positions (`Vec2`), so map point (x, y) is world position (x, y).
- `size_m` is the square edge: a multiple of 64 (whole 32-cell chunks), at most 4096. The grid is
  `size_m / 2` cells a side. Every point must satisfy `0 ≤ x, y < size_m`.
- Cell (cx, cy) covers metres `[2cx, 2cx + 2) × [2cy, 2cy + 2)`; its **centre** is `(2cx + 1, 2cy + 1)`:
  whole metres, so every test below is exact integer maths (64-bit), identical on every platform.
- A **line point** (x, y) is in cell `(x div 2, y div 2)` (integer floor division).

## Georeference (optional, #266)
Where a map lies on Earth: the optional `geo` block of `map.json`. Hedge H2 of the global-warfare
reconciliation (#260, ADR-0011): a later campaign or theatre map can pin each battle map (one map per
region, `campaign-battles.md` §3.2), the sky can take the sun's position from latitude and date, a HUD
compass can point at true north, and the terrain pipeline (M2) records where it cut a real map before it
throws the projection away. Cheap now, painful to recover later.

**No rule reads it.** It is presentation and tools data only. simcore ignores `geo`: its map loader reads
known keys by name. Adding the block to map 01 leaves the `map 01` reference hash at `ed72a6089989f051`
(same simcli binary, before and after). If a rule ever uses it (for example sun angle in spotting), the
sim must load it then and put it into `World::stateHash()`.

| Field | Type | Meaning |
| --- | --- | --- |
| `nominal` | bool, required | `true`: fictional ground placed at a chosen point. `false`: cut from real data |
| `origin_lat`, `origin_lon` | degrees, required | WGS84 (EPSG:4326) latitude and longitude of map point (0, 0), the south-west corner. At most 7 decimals (about 1 cm). Latitude −80 to 84 (UTM's range; formula G2 degrades toward the poles) |
| `north_deg` | degrees, required | **true bearing of the map's +y axis at the map centre**, clockwise from true north, in (−180, 180]. Positive: map "up" points east of true north. At most 4 decimals |
| `elevation_m` | metres, optional (0) | height above mean sea level of map height 0 (the pipeline subtracts it from the DEM so the lowest cell is near 0) |
| `crs` | `EPSG:<code>`, real maps only | the projected CRS the map was cut from: metres, east and north axes. National grid where there is one (EPSG:2180 Poland, EPSG:27700 Great Britain), else the UTM zone of the map centre |
| `origin_en` | [int, int], real maps only | **[easting, northing]** of map point (0, 0) in `crs` metres, in that order whatever axis order the CRS declares (EPSG:2180 declares north first; use pyproj `always_xy=True`). Authoritative: `origin_lat/lon` and `north_deg` are derived from it |
| `source` | text; required for real maps | datasets and dates the map was cut from (and their licences); for a nominal map, why it sits there |

The schema enforces: real maps have `crs`, `origin_en` and `source`; nominal maps have neither `crs` nor
`origin_en` (there is no real grid to cite). A map without `geo` is unplaced: no pin, default sun.

### Frames
- **Real map:** an axis-aligned square of the CRS grid, cut on whole metres. Map point (x, y) is grid
  point (E₀ + x, N₀ + y) with (E₀, N₀) = `origin_en`. No rotation, no scale: one map metre is one grid metre.
  Grid and ground metres differ by the projection's scale factor (EPSG:2180 near 52° N 20° E: 0.99936, so
  8,192 grid m are 8,197 m on the ground). v1 ignores this: 0.06 %, the same for every unit and weapon.
- **Grid north vs true north:** a CRS's grid north is off true north by the meridian convergence γ, which
  changes across a zone. `north_deg` stores γ at the map centre (size_m / 2, size_m / 2). Sign: it is the
  true bearing of grid north, which is what pyproj's `get_factors(lon, lat).meridian_convergence` returns
  (checked: research note 27, table 1). Examples: EPSG:2180 at 52° N 20° E (east of its 19° E central
  meridian): **+0.788**; the same point in UTM 34N (central meridian 21° E): **−0.788**.
- **Nominal map:** `north_deg` 0 (map up is true north) unless the map is rotated on purpose.

### Map point to latitude and longitude
**G1, exact (real maps, tools):** PROJ inverse of (E₀ + x, N₀ + y) from `crs` to EPSG:4326 (pyproj
`Transformer.from_crs(crs, "EPSG:4326", always_xy=True)`).

**G2, local (nominal maps always; real maps where PROJ is not available, such as Unreal):** with θ =
`north_deg`, φ₀ = `origin_lat`, λ₀ = `origin_lon`, WGS84 a = 6,378,137 m, f = 1/298.257223563, e² = f(2 − f):
```
e = x·cos θ + y·sin θ          # metres east of the origin
n = −x·sin θ + y·cos θ         # metres north of the origin
W = 1 − e²·sin² φ₀
M = a(1 − e²) / W^1.5          # meridian radius of curvature at φ₀
N = a / √W                     # prime-vertical radius at φ₀
lat = φ₀ + degrees(n / M)
lon = λ₀ + degrees(e / (N·cos φ₀))
```
Doubles are fine: no sim state comes from it. Accuracy, measured against G1 on an 8,192 m map cut from
EPSG:2180 at 52° N 20° E: 5.1 m at the centre, **13.0 m at the far corner**. With θ = 0 instead of the
convergence the far corner is 174 m off, which is why `north_deg` is stored. Good enough to pin a map on a
globe, aim the sun or turn a compass; not for surveying.

### Worked examples
1. **Map 01, nominal** (`origin` 52.0° N 20.0° E, θ 0). At φ₀ = 52°: M = 6,375,149.74 m, N = 6,391,435.27 m,
   N·cos φ₀ = 3,934,960.47 m. Village post (512, 520): lat = 52 + degrees(520 / 6,375,149.74) =
   **52.0046734**, lon = 20 + degrees(512 / 3,934,960.47) = **20.0074551**. North-east corner (1024, 1024):
   **52.0092031, 20.0149102**.
2. **Rotated nominal map**, same origin, θ = 30: point (1000, 0) gives e = 866.025, n = −500, so
   **51.9955063, 20.0126099**.
3. **Real map** (hypothetical 8,192 m cut, EPSG:2180; the schema caps `size_m` at 4,096 until the 8 km maps arrive): `origin_en` [568629, 459781]. G1 gives
   `origin_lat` **51.9999985**, `origin_lon` **19.9999985**; the centre (572725, 463877) has convergence
   **0.8362** = `north_deg`. Centre by G1: 52.0363083, 20.0605416; by G2: 52.0362696, 20.0605031 (5.1 m).

### Who writes it
- **Terrain pipeline (M2), real maps:** pick the CRS, cut the square on whole metres, write `origin_en`;
  compute `origin_lat/lon` by G1 rounded to 7 decimals, `north_deg` by pyproj at the centre rounded to 4,
  `elevation_m` = the height it subtracted, `source` = datasets, dates, licences.
- **Nominal maps:** a round-number point in the theatre the map stands for, `north_deg` 0, and a `source`
  saying so. **Map 01:** 52.0° N 20.0° E, 110 m: central Polish lowland, the area of the terrain pipeline
  shortlist (`tools/terrain/README.md`). Its name and ground stay fictional (ADR-0008); the point is a
  placement, not a depiction, and moves when the campaign theatre is chosen.

Validator checks the schema cannot make (decimals; for real maps, `origin_lat/lon` and `north_deg` agree with
`crs` + `origin_en` through pyproj): #303 (lead). Background: `docs/research/27-georeference.md`.

## Loading a map: rasterisation (sim)
Steps run in this order. Every number on a cell comes from them, so the sim and any tool that
draws the grid get the same cells.

### 1. Terrain classes
1. Every cell gets `default_terrain`.
2. Each `terrain` entry, **in file order**, paints its class over its cells (later entries win):
   - **polygon** entry: every cell whose centre is inside the polygon (rule P below);
   - **line** entry (roads, tracks): the cells the walk of combat.md 1.1 visits from each point's cell
     to the next, both end cells included, then every cell within Chebyshev distance
     `half_width_cells` of one of them (clipped to the map). `half_width_cells` 0 = 1 cell (2 m),
     1 = 3 cells (6 m).

Map files list fields and woods first, then built-up ground, then marsh and water, then tracks, then
roads, so a road always runs through what it crosses.

**Rule P (cell centre inside a polygon).** Even-odd crossing test with a half-open rule, for centre
(px, py) and polygon vertices v0..vn−1 (closed: vn−1 joins v0):
```
inside = false
for each edge (xi, yi) → (xj, yj):
    if (yi > py) != (yj > py):                      # edge spans the centre's row (half-open)
        lhs = (px − xi) × (yj − yi)
        rhs = (py − yi) × (xj − xi)
        crosses = lhs < rhs if yj > yi else lhs > rhs    # px is left of the edge at height py
        if crosses: inside = !inside
```
No division, so no rounding. A centre exactly on an edge is in on the west/south edges and out on
the east/north edges of a rectangle; on a sloping edge it is decided by the same test, the same way
everywhere. Polygons must not self-intersect (winding does not matter).

### 2. Height (relief)
Every cell starts at 0 m. Each ridge raises cells near its `crest` polyline with a parabolic profile:
```
h(cell) = height_m × (1 − d² / w²)   if d < w, else 0      (w = half_width_m, d = distance from the
cell height = max(0, h over every ridge and every crest segment)                centre to the crest)
```
Exact form per crest segment A→B, centre P (all integers; D = B − A, V = P − A):
```
L2 = D·D, t = V·D
if L2 == 0 or t ≤ 0:  num = V·V,          den = 1          # nearest point is A
elif t ≥ L2:          num = |P − B|²,     den = 1          # nearest point is B
else:                 num = (V·V)·L2 − t², den = L2        # = d² × L2, exact
if num < w²·den:  h = height_m × double(w²·den − num) / double(w²·den)   else h = 0
```
Every product fits in a signed 64-bit integer for maps up to 4096 m; the two conversions to double are
exact (< 2⁵³); one IEEE division and one multiply, then store as `Scalar`. No `sqrt`.

**Why a parabola:** it is smooth at the crest (a rounded ridge, not a roof), it needs no square
root, and its steepest grade is at the foot: `2 × height_m / half_width_m` (map 01: 2 × 8 / 160 = 10%),
easy to check against `data/mobility.csv`.

### 3. Features
1. Each `features` entry marks cells:
   - **hedge / wall** (`line`): the walked cells of each segment, both end cells included (as roads,
     with no widening);
   - **building** (`polygon`): rule P.
2. **One feature per cell**: if two mark the same cell, building > wall > hedge (combat.md "Map
   features"; with map props, the longer order of `props.md` §2.1). The result does not depend on file order.
3. **Roads and tracks cut gaps:** a hedge or wall cell whose terrain (after step 1) is `road` or
   `track` is left empty. Gates and gaps therefore never need drawing by hand, and a vehicle on a road
   is never blocked by a hedge drawn across it. Buildings are never placed on road, track or water
   (validator check, below).
4. A building's `height_m` and `kind` are kept per building for drawing; `height_m` also gives its floors and capacity for garrisons (`buildings.md` §3, #201). `kind` stays presentation only.

### 4. Movement cost
For each cell and mobility class m:
```
mult = terrain.csv[class].mult_m × (features.csv[feature].mult_m if the cell has a feature else 1)
mult = 0 (impassable) if either factor is 0; else min(mult, 15.9)
```
then the grid's existing slope rule (`rebuildCosts`: grade to any 4-neighbour above
`mobility.csv` → impassable) and quantisation (× 16, rounded) apply unchanged.

| Feature | foot | wheeled | tracked | height (drawn) | Why |
| --- | --- | --- | --- | --- | --- |
| hedge | 4.0 | 0 | 2.0 | 2.0 m | a man forces a thick hedge in ~7 s (2 m at walking pace × 1.2 open × 4.0); a wheeled vehicle cannot; a tank shoulders through |
| wall | 3.0 | 0 | 2.5 | 1.2 m | climbing a 1.2 m wall in kit, ~5 s; a tank breaks a dry-stone wall; wheels cannot |
| building | 0 | 0 | 0 | 7.0 m | impassable to every mobility class; infantry enter only by garrisoning (`buildings.md`, #201); maps give each building its own height |
| hulk | 2.0 | 0 | 0 | 2.5 m | climb over or round a wreck; vehicles go round |

**Realism vs fun:** real hedgerows vary from a step-over to Normandy bocage that stopped tanks; one
middle value keeps the rule readable. Blocking wheels at every hedge and wall is the point: wheeled
vehicles keep to roads, tracks and gaps, tracked ones can cut across at a price.

### 5. Worked examples (rasterisation)
- Square `[[0,0],[4,0],[4,4],[0,4]]` → cells (0,0), (1,0), (0,1), (1,1).
- Square `[[1,1],[5,1],[5,5],[1,5]]` (edges pass through centres) → the same four cells: centre (1, 1)
  is on the west and south edges (in), centres with x = 5 or y = 5 are on the east/north edges (out).
- Triangle `[[0,0],[8,0],[0,8]]` → (0,0), (1,0), (2,0), (0,1), (1,1), (0,2): the centres (7,1), (5,3),
  (3,5), (1,7) lie on the hypotenuse and are out. Listing the vertices the other way round gives the same.
- Line `[[1,1],[9,1]]`, `half_width_cells` 1, on a 64-cell map → walked cells (0,0)..(4,0), widened
  to x 0..5, y 0..1 (x −1 and y −1 are clipped): 12 cells.
- Ridge crest `[[11,51],[91,51]]`, height 8, half width 10: cell (25,25) (centre (51,51), on the crest)
  → 8.0; cell (25,28) (centre (51,57), d = 6) → 8 × (1 − 36/100) = 5.12; cell (3,25) (centre (7,51),
  4 m before A) → 6.72; cell (25,30) (centre (51,61), d = 10) → 0.

## Scenarios
- `sides`: each `player` (the `PlayerId` that owns its squads) plays a `faction` and has a
  `start_zone` polygon. Zones are for deployment UI and later rules (reinforcements). One rule reads
  them: a halting squad with no known threat guesses it toward the nearest enemy zone cell
  (`formations.md` §11.3 rule 3, #219).
- `forces`: in file order, one `SpawnSquad` command on tick 0 each: `player`, `unitType` = the index
  of `unit` in `data/units.csv`, `target` = `at`. So squad index = position in the list (as
  `submitDemoSkirmish` does today). No orders are given; the player or a test gives them.
- `victory` (optional, #116): capture points and how the match ends. Rules: `docs/design/scenarios.md`.

## Grey-box map 01: Brodek crossroads
1024 × 1024 m (512 × 512 cells). Player 0 (ADC) starts along the south edge (y < 120), player 1 (EDP)
along the north edge (y > 904). A road runs north–south through the village in the middle.

```
 N  EDP start zone (y 904–1023)                       MBT on the road
    ┌──────────┐            ┌───────────────┐
    │          │ hedged     │ field_ne,     │  ← ridge_ne (8 m) under it,
    │ wood_nw  │ field_n    │ hedge on south│     crest y ≈ 720–760, x 620–900
    │ (200 m   │            └───────────────┘
    │  deep)   │      road  ╲ track_ridge
    └──────────┘   ┌─village─┐   marsh_e
     field_w  hedge│ church  │
       hedged  ←track walls  │ ── wall_east_field (y 440)
   farm (walled) ╱ └─────────┘
      pond       hedge line y 300 ── gap at road ── hedge line
          field_sw         field_se         wood_se
 S  ADC start zone (y 0–120)                          MBT on the road
```

### Why each feature is there
| Feature | Where | Tactical choice it creates |
| --- | --- | --- |
| **Village** (8 buildings, urban ground, garden walls) | centre, x 450–580, y 440–600 | The obvious objective, equal distance from both starts (~310 m). Buildings block sight completely, so whoever holds it sees little *through* it; walls on its south and north edges are hard cover facing each attacker. The one street is the 6 m main road between the two rows of houses: a vehicle in it is within 15 m of infantry with rockets. |
| **Churchyard wall** around the church (14 m nave, tower drawn to 26 m) | west side of the village | A ready-made strongpoint: heavy cover on all four sides, with 3–5 clear cells (6–10 m) between wall and church (west 3 to the tower, east 4 to the chancel, south and north 5 to the nave; `map01-buildings.md` §5), so a squad can line it. Later the tallest building is the natural observation post (height LOS). |
| **Main road** | north–south, 6 m | Fast for wheels (×1.0) and the only way for them past the hedges and walls. Predictable: the MG that covers the road covers every truck. |
| **Hedge line at y 300** (two halves, gap at the road) | ADC side, 180 m from its start | ADC's first firing line: soldiers right behind it see out (peek) but cannot be seen while still (concealment 0.6, combat.md 2.4). It also blocks EDP's view of anything moving behind it. The 30 m gap at the road is the only wheeled crossing. |
| **Fields** (crops) | between hedges | Concealment 0.25 and slower going (×1.4 on foot): a field slows an advance and hides it a little, unlike the open meadow, which is fast and naked. |
| **Walled farm** (farmhouse, barn, shed, pond) | west, 160 m short of the village on ADC's side | ADC's forward bastion: walls all round, one gap where the farm track comes in. Taking it gives a covered start for the attack on the village's west side. The pond is a small water obstacle that stops vehicles hugging the west wall. |
| **Farm track** | farm ↔ village through field_w | A 2 m covered route for foot and a slow route for vehicles; it cuts gaps in the field_w hedges, so the gaps are where an MG should be aimed. |
| **Hedged field west** (field_w) | between farm and village | A box of hedges: a squad inside is hidden from the open ground on both sides, and its east hedge looks into the village 30 m away. Whoever owns it owns the west approach. |
| **wood_nw** (~200 m deep) | north-west, EDP's flank | EDP's covered approach: through 50 m of wood nothing sees through, so infantry can reach the wood's south edge (y 600) unseen, 180 m from the farm. Vehicles can't enter on wheels and crawl on tracks (×3.0). |
| **wood_se** | south-east, ADC's flank | ADC's mirror of wood_nw: a covered approach up the east side to 200 m south-east of the village. |
| **Marsh** | east of the village | Wheels can't cross it, tracks crawl (×4.0), infantry slow (×3.0). It splits the east side and funnels vehicles onto the road or the ridge track. |
| **wall_east_field** (140 m, y 440) | east of the village | A contested line in no-man's land: heavy cover from the south *or* the north, so whoever reaches it first holds it against the other. |
| **Ridge** (8 m, crest y ≈ 720–760) | north-east, EDP's side | Not yet a rule (LOS is 2D; height in sight is designed in `height-sight.md`, #1317, not built). Drawn now so the Unreal map has shape; once height LOS lands, its convex flanks hide their own foot and its reverse slope (`height-sight.md` §8.2, §9.2). Overwatch of the village from the crest needs sight over hedges and woods from high ground too (`height-sight.md` §15). It balances ADC's farm. |
| **Ridge track** | village ↔ ridge | The second wheeled route, leading north-east around the marsh. |
| **field_n and field_ne hedges** | EDP side: hedges at y 840 and y 800, 64–104 m from its start zone | EDP's own firing lines, the mirror of ADC's y 300 hedge line. field_n's west hedge also screens the gap between it and wood_nw. |

**Gateways (#155 designed, #161 built; `vehicles.md` §9.9).**
The 2 m farm track cuts 1–3 cell gaps where it crosses the farm wall and the field_w hedges: foot gaps,
too narrow for a truck. Three short `track` entries with `half_width_cells` 1, listed right after
`track_farm`, widen them into gateways: `gate_farm` `[[260,420],[236,406]]` (farm wall, 5 cells),
`gate_field_w_east` `[[446,506],[434,505]]` (4 cells), `gate_field_w_south` `[[296,444],[284,436]]`
(7 cells; the track crosses at a slant). **Map rule:** a gap meant for vehicles is at least 3 cells
(6 m) wide, so its middle cell is not next to a wall (`vehicles.md` §9.3); narrower gaps are for feet.

**Balance:** the layout is mirrored in kind, not in shape: each side has a hedge line, a wood on one
flank and a strong point (ADC the walled farm, EDP the ridge). Both reach the village in about the same
time on foot. This is a test map for the combat rules; a playtest will move things.

### Demo scenario (`scenario_demo.json`)
Per side, the `submitDemoSkirmish` mix: four rifle squads spread across the start zone, an MG team and
an AT team behind them, and the MBT on the road. ADC is player 0 (south), EDP player 1 (north). Every
spawn point is on open ground or road, at least 100 m (Chebyshev) from any feature cell, so spawned
squads never land in a hedge.

### Slice scenario (`scenario_slice.json`, #322)
The M5 vertical-slice battle: ten unit types a side, three neutral points. Forces, objectives and why:
`docs/design/slice.md`.

### Crossing scenario (`scenario_crossing.json`, #1248)
A small test, not a battle: a cut-off ADC platoon in the north copses must get its Bulwark and four wounded into
the village past one EDP tank at (880, 616) that watches about 105 m of the main road. No `victory` block (no AI
commander); its own `crossing` block instead. Rules, routes and measurements: `docs/design/crossing.md`.

## Map 02: Brodek Vale (`brodek_vale`, #914)
A second 1024 × 1024 m layout of the same village kit: a curving north–south road village with a
churchyard and shop at the bend, an orchard farm, a mill and a dairy on a west lane, a pond and water
meadow to the east, ten ridges of relief and five woods. 45 buildings (the 44 map 01 building surveys
moved by whole cells, plus the church), 60 hedges, one churchyard wall, 24 props, 361 trees outside the
woods. The geo block is map 01's nominal one.

**Generated, not hand-edited.** `tools/art/court/vale_plan.py` (the visual lane's, see
`tools/art/court/VALE.md`) builds the three files from map 01's surveys and writes them to
`Saved/Court/Field/BrodekVale/maps/brodek_vale/`; #914 copied that output into
`data/maps/brodek_vale/` unchanged except for line ends (the generator writes CRLF on Windows, git
stores LF). To change the map, change the generator, run it and its tests (`python -m unittest
discover -s tools/art/court -p test_vale.py`), and copy the three files again. A hand edit here is
lost at the next copy.

**`scenario_valley.json`:** the slice rosters (13 ADC, 15 EDP units, the forces of
`scenario_slice.json` in order) in rows across the south (ADC, y 47–85) and north (EDP, y 918–976)
pastures; same start zones as the slice. No `victory` block: no points, tickets or automatic end. Two
consequences: the opponent AI has nothing to take and stays put (`--ai 0,1`, seed 1, 12,000 ticks:
0 shots), and a fight needs orders from a player or a test (`--advance-to`).

**Reference run (#914, main 80bf993):** `simcli --seed 1 --data data --map-file
data/maps/brodek_vale/map.json --scenario valley --ticks 1200` gives grid hash `7cac378a420a0357`,
final hash `1e6f4087888fe95a` (no orders, so no shots).

**Does it play (#914, main 80bf993, seeds 1–100, all seeds decided):** with both sides ordered to the
village centre (`--advance-to 510,512`), ADC wins 90 of 100 (winner: the side with fewer dead at tick
12,000, simcli's "dead by player"; seeds 1–50: 45, seeds 51–100: 45). Dead counts include crews that
bailed out of vehicles, so they can pass the 62 and 58 men placed; the closest seed was an EDP win, 59 ADC
dead to 43 EDP. Every battle is over by tick 6,000:
the last death falls in the 600-tick window ending at tick 5,130 on mean (earliest 3,600, latest 6,000;
20 Hz, so about 4 minutes). Mean dead: ADC 11.7, EDP 54.4. The same order on map 01 with the slice
forces and its `victory` block removed (seeds 1–50, centre 512,520) gives ADC 43 of 50: the lopsided
result belongs to the rosters meeting head-on in one place, not to this map. The slice's own balance
(about 50 %) comes from its points and the opponent AI, which this scenario does not have.

## Tests the sim must pass (maps)
- **T-MAP-1 (rule P):** the three polygon examples of section 5 give exactly those cells.
- **T-MAP-2 (lines):** the line example gives exactly those 12 cells; a 1-cell line from (1,1) to
  (9,9) metres gives the walk of combat.md 1.1 from (0,0) to (4,4) (13 cells: the 5 diagonal cells and
  both side cells at each of the 4 corners).
- **T-MAP-3 (relief):** the ridge example gives 8.0, 5.12, 6.72 and 0 (± 1e-4).
- **T-MAP-4 (gaps and precedence):** 64 × 64-cell map, a track line from (0,21) to (127,21) metres
  (row 10), a hedge from (21,0) to (21,127) (column 10) and a wall over the same cells as the hedge from
  y 41 to 61: cell (10,10) has no feature (track gap); cells (10, 20..30) are wall; the rest of
  column 10 is hedge. Add a building `[[18,30],[24,30],[24,34],[18,34]]` (cells (9..11, 15..16)): those
  cells are building whatever the file order.
- **T-MAP-5 (movement):** an open cell with a hedge costs `round(1.2 × 4.0 × 16)` = 77 on foot, is
  impassable on wheels, and costs `round(1.4 × 2.0 × 16)` = 45 tracked before the tight-cell rule
  (`vehicles.md` §9.3, #161); the test's hedge cell (0, 5) is in column 0, at the map edge, so it is tight
  for tracks and reads `min(45 × 8, 254)` = **254**; a forest cell with a wall
  (1.8 × 3.0 = 5.4 foot) costs 86 on foot; a marsh cell with a wall tracked (4.0 × 2.5 = 10) costs 160.
- **T-MAP-6 (map 01 oracle; with the gateways also T-VPATH-4, `vehicles.md` §9.10):** loading
  `data/maps/greybox_01/map.json` gives a 512 × 512 grid with exactly these cell counts (from an
  independent Python rasteriser of these rules; the map as it is since #161, with the three gateways, and
  since #682 with the village and farm plots, `map01-plots.md`, since #696 with the denser village,
  `map01-village-density.md`, and since #811 with the cover on the approaches, `map01-cover.md`):

  | terrain | cells | | feature | cells |
  | --- | --- | --- | --- | --- |
  | open | 183,241 | | building | 609 |
  | field | 36,977 | | hedge | 1,945 |
  | forest | 31,628 | | wall | 443 |
  | urban | 5,874 | | | |
  | marsh | 2,210 | | | |
  | road | 1,573 | | | |
  | track | 561 | | | |
  | water | 80 | | | |

  and these probes (cell → terrain, feature, height ± 1e-3 m):
  (0,0) open, –, 0 · (255,256) road, –, 0 · (250,150) open, hedge · (240,230) urban, building ·
  (115,175) urban, wall · (100,380) forest · (420,150) forest · (70,154) water · (322,300) marsh, –,
  0.6016 · (320,360) open, –, 7.6031 · (380,370) track, –, 7.9996 · (450,370) open, –, 7.8631.
  Gateways (gaps cut by `track_farm`, widened by the three `gate_*` entries): hedge_w_south at
  (142..148, 220), hedge_w_east at (220, 251..254), wall_farmyard at (123, 204..208): no feature there,
  and the cell past each end still holds its hedge or wall ((141, 220) and (149, 220); (220, 250) and
  (220, 255); (123, 203) and (123, 209)). Wheeled cost: 20 in the middle of a gateway ((145, 220) and
  (123, 206): a track cell, `round(1.25 × 16)`, not tight), 160 at its end cell (123, 204) (tight,
  20 × 8). Since #811 a fourth gateway, `gate_field_w_mid`, cuts `hedge_w_mid` at (175, 238..242): no feature
  there, hedge at (175, 237) and (175, 243). Highest cell 8.0 m; steepest grade 9.875% (all mobility classes pass).

  **Before the gateways (to #161):** open 191,300 · field 37,391 · urban 6,300 · track 380 ·
  hedge 1,048 · wall 360 (everything else the same). Gaps: hedge_w_south at (144..146, 220),
  hedge_w_east at (220, 253), wall_farmyard at (123, 206).
- **T-MAP-7 (scenario):** loading `scenario_demo.json` queues 14 `SpawnSquad` commands on tick 0 in
  file order; after one step there are 14 squads, squads 0–6 owned by player 0 with unit types
  `adc_rifle_squad` ×4, `adc_mg_team`, `adc_at_team`, `adc_mbt`, squads 7–13 by player 1, mirrored.
  An unknown unit id fails the load (no squads spawned), as `submitDemoSkirmish` does.

## Drawing it (Unreal, grey box)
Presentation only; nothing here feeds back into rules. Beyond the grey box (real objects, clutter, looks):
`map01-dressing.md` and `data/maps/greybox_01/dressing.json` (#244).
- Ground: one tile per cell (or merged runs) coloured by terrain class, at the cell's height.
  Suggested colours: open light green, field yellow, forest dark green, urban grey, road dark grey,
  track brown, marsh grey-green, water blue.
- Features from the **rasterised cells**, not from the polylines, so what you see is exactly what the
  sim uses (gaps included): hedge cells as 2 m × 2 m × 2.0 m dark-green blocks, wall cells as 1.2 m
  light-grey blocks.
- Buildings from their **polygon** extruded to `height_m` (a clean block reads better than its cells),
  coloured by `kind`; their cells are what the sim blocks.
- Start zones as outlined areas in the side's faction colour (`factions.json` → `colour`).

## Validator checks wanted (#82)
Schemas cover shapes and enums. Cross-checks the schemas can't express, listed on #82:
1. Schema-validate `features.csv`, every `data/maps/*/map.json` and every `scenario_*.json`.
2. `features.csv` ids equal the keys of `combat_rules.json` → `features`.
3. Map: `id` equals its folder name; every point `< size_m`; ids unique within the map; no polygon
   with zero area; polygons do not self-intersect.
4. Map: no building cell (rule P) on a road, track or water cell (after terrain painting). This needs
   the rasteriser in the validator; if that is too much, check that no building polygon overlaps a
   road/track line's bounding box widened by its half width.
5. Scenario: `map` matches a map in the same folder; `player`s unique in `sides`; each `faction` exists;
   each force's `player` is in `sides`, its `unit` exists in `units.csv` with that side's faction, and
   its `at` is inside its side's `start_zone` (rule P with the point in place of a cell centre).

## Not yet
Height LOS from the ridge (designed: `height-sight.md`, #1317) and building heights (garrisons: `buildings.md`, #201); bridges, rivers and fords;
destructible features (a tank through a wall leaves a gap); hulks placed by the sim; props the sim moves or
destroys (`props.md` §9); reinforcement
entry points (designed for campaign battles: `campaign-battles.md` §6, #270; objectives and victory:
`scenarios.md`, #116); maps from the terrain pipeline (CGRD + feature layer).
