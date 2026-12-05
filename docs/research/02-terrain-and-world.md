# Spike 02: Terrain and World

Status: research spike, December 2026. Engines: Unreal Engine 5.7/5.8 (primary), Unity 6.x (alternative).
Confidence markers: **[V]** = checked against a current source during this spike; **[K]** = widely known or background knowledge, not re-checked; **[?]** = uncertain, verify before relying on it.

---

## 1. Summary and recommendation

**Recommendation in one line:** build **individual 8–16 km battle maps from real-world GIS data, with a continuous zoom from soldier level to a "map table" strategic view of that battle map**. Treat "continent-to-soldier" as a *separate campaign layer* (a 2D/2.5D operational map) and not as one continuous 3D world.

Key points:

1. **Scale.** Every shipped game in this genre uses bounded battle maps of roughly 5–20 km per side, not one seamless continent. Supreme Commander, Arma, Broken Arrow and Total War all do it this way. UE5's Large World Coordinates (LWC) remove the old ~21 km precision ceiling. The real limits on a solo project are content cost, simulation cost and streaming, not precision. So: **design for 8 km first, architect for 16–32 km, and keep the campaign map as a separate scene.**
2. **Terrain pipeline.** This is where the owner's data engineering skills pay off most. Pull DEM data (UK EA LiDAR 1 m, or Copernicus GLO-30 elsewhere), land cover (ESA WorldCover 10 m) and vectors (OSM roads, buildings, field boundaries, hedgerows, woods). Process them in Python with GDAL, rasterio, geopandas and pyproj. Export 16-bit heightmaps and splat/mask PNGs plus GeoJSON/CSV point sets. Ingest these into UE Landscape and the **PCG framework, which became production-ready in UE 5.7** [V]. Gaea is optional, for erosion detailing only.
3. **Settlements.** Don't build towns procedurally from scratch. Instead: (a) take OSM building footprints for placement, (b) match each footprint to the nearest of ~20–40 **modular, hand-authored, garrisonable building prefabs**, and (c) use **state-swapped damage models** (intact, damaged, ruined) as the gameplay truth. Chaos fracture is cosmetic only, on hero buildings, at most.
4. **Gameplay data.** Keep a **separate, engine-agnostic gameplay grid**, built offline from the same GIS sources. It holds height, terrain class, movement cost, concealment, cover and LOS-blocker height, at about 2–4 m resolution with derived coarse levels. Run LOS, pathing (flow fields and hierarchical A* on that grid) and AI off this data, not off render meshes. This also makes deterministic simulation and replays feasible.
5. **Strategic zoom.** Use a camera-height-driven presentation switch. Close up you see full 3D. Further out you see impostors and aggregated squads. At the top you see a stylised map with **NATO APP-6/MIL-STD-2525 symbols** drawn as screen-space icons, using a GPU-instanced icon layer or Slate/UMG.
6. **Engine:** UE5 is the stronger fit here, thanks to LWC, World Partition, PCG, Nanite, landscape tooling and Cesium for Unreal. Unity 6 can do it, but large worlds need your own floating origin, and you build more pipeline yourself. That point is weak for this spike but relevant to the engine-choice spike.

---

## 2. Map scale strategy

### 2.1 Options

| Option | Description | Pros | Cons | Verdict |
|---|---|---|---|---|
| A. Battle maps only | 5–16 km bounded maps, like CoH (smaller), WARNO, Broken Arrow, Arma | Proven; content is tractable; good performance | No operational layer | **Start here** |
| B. Campaign layer plus battle maps | A 2D/3D operational map (Total War style), with battles resolved on battle maps | Gives strategic depth; content scales; each layer is simple | Two game modes to build | **Target design** (later milestone) |
| C. Large seamless theatre | 32–100 km single world with World Partition | "Wow" factor; Supreme Commander feel | Content volume grows with area squared; streaming plus sim of all units everywhere; long iteration | Only for a later "big map" mode once the pipeline is automated |
| D. True continent-to-soldier zoom | One continuous world from orbit to a rifleman | Impressive tech demo | Huge problems with LOD, sim and data; nobody ships it for RTS; Cesium/Flight Sim-style tech | **Avoid.** Fake it with a cross-fade transition from campaign map to battle map |

**Why the area-squared point matters:** an 8 × 8 km map is 64 km². A 32 × 32 km map is 1,024 km², 16 times the hedgerows, buildings and nav data. A procedural pipeline makes the bigger map *possible*. It still costs build time, disk, streaming bandwidth, and above all QA of weird spots.

### 2.2 What shipped games did

- **Supreme Commander (2007):** famous for continuous zoom from unit level to a full-map strategic view, where units collapse into icons. Contemporary coverage described battlefields of "thousands of square kilometres" [V, GameSpot Q&A]. The commonly cited largest map is 81 × 81 km [K]. Lesson: strategic zoom is mostly a *presentation* trick of icons, a simple terrain shader and no detail meshes. The sim itself is unit-count-bound, not area-bound.
- **Broken Arrow (2025, Steel Balalaika/Slitherine):** maps are based on real Baltic locations such as Kaliningrad, Kaunas-area dam, Kazlų Rūda, Riga airport and Klaipėda harbour, with the scale "kept intact" [V]. Road networks, forests and building placement follow reality to block level, but not individual houses [V]. Matches are 5v5 [V]. Unit roster is ~350 types [V]. Exact map dimensions are not published in sources found [?]. The engine is widely reported as Unity [K/?]. **Lesson: "real place, generalised" is the proven approach. Use real DEM, roads and woods, then approximate buildings with kits.**
- **WARNO / Wargame (Eugen, IRISZOOM engine):** large maps up to 10v10. Uses real-world-inspired terrain and the signature zoom-out to an icon view. Map dimensions are not published in sources found [?]. Community estimates put them at roughly 10–20 km per side [?].
- **Arma 3 / Reforger (Bohemia):** Altis is 270 km² [V]. Reforger's Everon is 12.8 × 12.8 km and Arland is about 5.9 × 5.9 km [V]. These are first-person games at full soldier detail, which shows that **~13 km at 1:1 soldier detail is a sensible ceiling for a hand-dressed map** from a mid-sized studio.
- **Total War:** a campaign map plus separate tactical battle maps, typically a few km across [K]. This is the model for Option B.

### 2.3 Precision: Large World Coordinates (UE5)

- In UE5, LWC uses double precision throughout the engine. Default `WORLD_MAX` is about 88 million km. The old UE4 limit was ~21 km [V].
- Caveats from Epic's docs [V]:
  - Niagara still uses floats and handles large worlds through cell-plus-offset positions.
  - Blueprint/UFUNCTION float parameters can silently lose precision, so audit them.
  - Custom shaders must use the LWC HLSL types.
  - Epic's docs still advise caution when shipping with LWC.
- **Practical rule:** at 8–32 km you are comfortably inside LWC's safe range. Store *gameplay* positions in your own fixed-point or double struct (for example, int32 centimetres, or double). Then the sim is deterministic and independent of render precision.
- **Unity 6:** there is no built-in large-world or double-precision transform system. Community answers on Unity forums in 2026 still point to floating-origin rebasing, chunked local spaces or world scaling [V]. Float32 jitter typically shows at ~8–65 km from origin depending on use [V, community]. For 8–16 km maps centred on the origin, plain Unity is fine. For more, you need a floating origin. Unity's Cesium plugin handles georeferencing with its own origin shifting [K].

### 2.4 Streaming (World Partition)

- World Partition (UE5) splits the map into a grid of cells that stream in by distance. Actors are stored one file per actor, which suits git and AI-authored changes. HLODs provide cheap distant proxies [K].
- **RTS wrinkle:** an RTS camera can jump anywhere instantly via the minimap, and the sim must run *everywhere* at once. So:
  - The **gameplay sim must not depend on streamed actors.** Units are data (Mass Entity, or a custom ECS), and the terrain data grid is always resident (see §5).
  - **Visual streaming** follows the camera. Set a large loading range, and make HLODs good enough that a map jump shows HLODs for ~0.5 s rather than holes.
  - For maps of 8 km or less, consider **not streaming at all**. Keep everything resident and rely on Nanite plus HLOD/culling. This is simpler and has fewer bugs. Turn on World Partition streaming only when memory demands it.
- Landscape: Epic's recommended sizes go up to about 8 km at 1 m vertex spacing per landscape actor (8129 × 8129 vertices) [K]. Larger maps use multiple landscape proxies or 2 m spacing. Note that UE 5.8 adds **experimental "Mesh Terrain"**, which builds full 3D meshes for large open-world terrain [V]. Track it, but don't depend on it yet.

### 2.5 Recommendation

1. **M1 (vertical slice):** one 8 × 8 km real-world battle map, fully resident, at 1 m landscape resolution.
2. **M2:** pipeline automation, so a new map can be generated from a bounding box in under a day of human work. Add 16 × 16 km maps with World Partition streaming.
3. **M3:** campaign layer. A separate level showing a stylised 2.5D theatre map (for example 300 × 300 km at 30 m DEM) with operational counters. Selecting an engagement loads or generates the battle map for that sub-area. Fake the "continuous zoom" between them with a camera move plus cross-fade.

---

## 3. Terrain pipeline

### 3.1 Data sources

| Data | Source | Resolution | Licence | Notes |
|---|---|---|---|---|
| Elevation (global) | **Copernicus DEM GLO-30** | 30 m | Free, attribution required [V/K] | The best free global DSM. Available on AWS Open Data and Google Earth Engine [V]. It is a *surface* model, so forests and buildings are included. Usable for campaign maps and as a fallback |
| Elevation (global) | SRTM (NASA) | 30 m | Public domain | Older, noisier. Use Copernicus instead |
| Elevation (EU) | Copernicus EEA-10 | 10 m | Restricted to eligible users [K] | Usually not available to games |
| Elevation (England) | **Environment Agency LIDAR Composite DTM/DSM** | 1 m (also 2 m and 10 m composites) [V for 10 m listing; 1 m K] | Open Government Licence [K] | Excellent. The DTM is bare earth, so subtracting DTM from DSM gives tree and building heights, i.e. a free canopy and building-height raster |
| Elevation (UK) | OS Terrain 50 / Terrain 5 | 50 m / 5 m | OS OpenData / commercial | Terrain 50 is open |
| Elevation (other) | National LiDAR: USGS 3DEP (US), Germany state DGM1 (several states open), Netherlands AHN, Denmark, Poland, etc. | 0.5–2 m | Mostly open | Check each one |
| Land cover | **ESA WorldCover** (2020/2021) | 10 m, 11 classes | CC-BY 4.0 [K] | Tree cover, shrub, grass, crop, built-up, water, wetland, etc. Drives biome masks |
| Land cover (UK) | UKCEH Land Cover Map | 10–25 m | Licence varies [?] | More detailed classes |
| Vectors | **OpenStreetMap** | Vector | ODbL | Roads (with class), rail, rivers, buildings (footprints, sometimes levels/height), landuse (farmland, forest, residential), `barrier=hedge`, walls, fences, power lines, bridges |
| Vectors (UK) | OS Open Roads, OS OpenMap Local, OS Open Rivers | Vector | OS OpenData (OGL) | Cleaner than OSM for roads and buildings in GB |
| Imagery | Sentinel-2 (10 m, free); national orthophoto | 10 m / 25 cm | Varies | Use for colour reference and validation only, not as textures |
| Photogrammetry | Google Photorealistic 3D Tiles via Cesium | — | **Google ToS: not for baking into a shipped game** [K] | Reference only |

**OSM licence (ODbL):** a rendered game map counts as a **Produced Work**. It needs attribution, for example in the credits, but the game itself does not become share-alike [V, OSMF Legal FAQ]. If you ship a modified extract (a "Derivative Database", such as cleaned OSM vectors), recipients can request that data or the means to recreate it [V]. **Keep the pipeline scripts and source extract IDs versioned; that satisfies this cheaply.** Copernicus and EA data also need attribution lines in the credits.

### 3.2 Pipeline (data-engineering-shaped)

```
bbox + CRS config (YAML)
  ├─ fetch:   EA LiDAR tiles / Copernicus tiles (HTTP/S3), WorldCover tiles, OSM extract (Overpass or Geofabrik .pbf via osmium/pyrosm)
  ├─ stage:   reproject to local metric CRS (EPSG:27700 for GB; UTM elsewhere) — gdalwarp
  ├─ clean:   fill voids, mosaic, clip, resample to target spacing (1 m/2 m); smooth LiDAR noise; flatten under roads (burn road corridors into DEM with cross-slope); carve rivers
  ├─ derive:  slope, aspect, curvature, flow accumulation (wetness), canopy height (DSM-DTM), building heights
  ├─ classify: per-cell terrain class = f(WorldCover, OSM landuse, slope, wetness) → movement/cover classes
  ├─ vectors: roads/rails/rivers as splines (simplified, densified), hedgerow/wall polylines, field polygons, building footprints (+ height estimate from DSM)
  ├─ export (visual):   16-bit PNG/RAW heightmap (UE Landscape import), 8-bit weight masks per layer, PCG point sets (CSV/JSON/GeoJSON → Data Asset), spline JSON
  ├─ export (gameplay): binary grid layers (see §5) + manifest
  └─ validate: stats, histograms, visual diff in QGIS; unit tests on invariants (no road slope > X, all buildings on flat pads)
```

- **Tools:** Python 3.12, GDAL/OGR, rasterio, numpy, geopandas, shapely 2, pyproj, osmium/pyrosm, scikit-image (morphology), richdem or whitebox (hydrology), QGIS for inspection, DuckDB with the spatial extension for ad-hoc vector queries. These are standard tools for the owner. Orchestrate with a Makefile, or Dagster/Prefect if they want.
- **Heightmap gotchas:** UE Landscape import expects a 16-bit grayscale PNG/RAW at a recommended size (for example 8129² or 4033²). The Z scale needs setting: with default scale 100, the range is about ±256 m. Set the Z scale from (max-min)/512 × 100. **Write a helper that emits the exact import settings** with each export. Unity Terrain takes 16-bit RAW at power-of-two+1 sizes (for example 4097), with height scale set on the TerrainData.
- **Real data is too flat or too noisy for games.** Expect to: (a) exaggerate vertical scale slightly (1.0–1.3×, a design knob), (b) smooth 1 m LiDAR artefacts, (c) remove DSM leftovers such as hedges imprinted as ridges in the DTM, and (d) apply a gentle erosion or detail pass for close-up visual interest.

### 3.3 Terrain authoring tools

| Tool | Status (Dec 2026) | Role here |
|---|---|---|
| **Gaea** (QuadSpinner) | 2.2 is current. 2.2 added selective erosion and snow/frost nodes [V]. **Gaea 3.0 was on pre-order and scheduled for "mid-2026"**: it adds road/river vector tools, a meandering river model, a sand solver, an SDK, and USD in Pro [V]. Verify whether 3.0 has shipped. Pricing: Community (free, non-commercial, 1K), Indie $99 (8K, under $100k revenue), Pro $199 [V]. Gaea2Unreal plugin is open source [V] | Optional. Take the real DEM in, apply erosion and detail, take it out again. Indie licence is enough |
| World Machine | Mature, Windows | Alternative to Gaea |
| World Creator | Real-time GPU, has real-world data import [K] | Alternative; friendlier UI |
| Houdini (Indie) | Heightfields, OSM import, Houdini Engine for UE/Unity | The most powerful choice, but its learning curve is high for a non-artist. Python covers most of it |
| **UE PCG framework** | **Production-ready in UE 5.7**, with a dedicated PCG Editor Mode and GPU compute optimisations [V]. Epic still recommends profiling runtime use [V] | **Core.** Scatter forests, crops, hedgerows, fences and buildings from masks, splines and points. Graphs are data assets, which Claude can help author through Python or C++ |
| UE Procedural Vegetation Editor | Experimental (5.7/5.8) [V] | Ignore for now |
| UE Nanite Foliage | Experimental in 5.7; physics, collision and wind incomplete [V] | Evaluate in 5.8+. Dense Nanite forests are the main visual win for "photoreal" at RTS heights |
| UE 5.8 Mesh Terrain | Experimental [V] | Watch only |
| UE 5.8 MCP plugin | Experimental, lets an LLM connect to the engine and project [V] | **Highly relevant to the "Claude writes code, human runs editor" workflow.** Evaluate in the tooling spike |
| **Cesium for Unreal / Unity** | Active monthly releases: Unreal v2.31.0, Unity v1.26.1 as of Nov 2026 [V] | Georeferencing; streaming terrain and imagery for a *campaign/strategic globe view*; prototyping real locations. Don't use for battle-map terrain, because you need editable, deterministic, owned heightfields |
| Unity equivalents | Unity Terrain plus Terrain Tools; no first-party PCG equal. Third party: MicroVerse, Gaia, Vegetation Studio Pro (status varies [?]). Houdini Engine for Unity | More DIY. Python export still applies |

### 3.4 Procedural biomes: forests, farmland, hedgerows

Recipe in PCG (UE). Unity would need custom scatter code or a tool such as MicroVerse.

- **Forests:** WorldCover "tree cover" ∩ OSM `landuse=forest`/`natural=wood` → density mask. Canopy height (DSM-DTM) selects species and age mix. Use Poisson-disc scatter with a separate understorey layer. Edge feathering adds a shrub band along forest edges, which is also tactically important (treelines).
- **Farmland:** each OSM `landuse=farmland` polygon (or field polygons derived from hedgerow networks) gets a random crop type, with row direction aligned to the polygon's long axis. Use material masks for ploughed, stubble, wheat, rapeseed and grass. Seasonal and weather variation (mud, snow) works through material parameters.
- **Hedgerows and walls:** OSM `barrier=hedge|wall|fence` polylines become spline meshes or PCG spline sampling. Where OSM is sparse, derive hedgerows from linear DSM-DTM features 1.5–4 m high along field edges. This is a nice raster-to-vector job for GDAL/skimage skeletonisation. **Hedgerows are gameplay-critical** (bocage-style LOS blocking and cover), so they must also be written to the gameplay grid (§5).
- **Roads:** OSM class determines width and material. Flatten the terrain along road corridors (do this in the DEM in Python; it is more robust than in-engine landscape splines). Use decals for verges and ditches.
- **Water:** OSM rivers and lakes plus a carved DEM. UE Water plugin or simple planar water.
- **Determinism:** all scatters must be seeded by map ID plus cell, so that the visual and gameplay layers agree, for example that a tree that blocks LOS also exists visually.

---

## 4. Settlements and buildings

### 4.1 Procedural vs handmade

| Approach | Fit |
|---|---|
| Fully handmade towns | Not feasible for a solo dev at 8 km+. Use only for 1–3 "hero" locations per map (a church, a factory, a bridge) |
| Fully procedural (CityEngine/Houdini-style grammars) | High tooling cost. Results look generic, and interiors and garrison points are hard |
| **OSM placement + modular prefabs (recommended)** | Real street layout and footprints, with buildings from a kit of 20–40 archetypes chosen by footprint size, shape, OSM `building=*` tag and region. Broken Arrow describes doing this to "city block" fidelity [V] |

**Footprint-to-prefab matching** is a classic data job. For each footprint, compute area, aspect ratio, orientation (minimum rotated rectangle), the number of levels (from OSM, or DSM-DTM height divided by 3 m) and its tags. Then nearest-neighbour match against the prefab catalogue, rotate and scale within ±10%, and snap to a flattened pad. Unusual footprints (L-shapes, large industrial) map to special kits or composite prefabs. Export as a points file, which PCG spawns in-engine.

### 4.2 Modular building kits

- Sources: Fab (Epic's marketplace) has many European and modern modular kits. Megascans/Quixel content is on Fab [K]. Check licences for shipping.
- Standardise a **grid** (for example 3 m storey, 1 m or 3 m wall modules) and a **socket convention** for garrison points (windows and doors as named sockets or data). That lets the gameplay layer compute garrison capacity and firing arcs automatically from the prefab.
- Each prefab gets a **BuildingDef data asset** containing: footprint polygon, floors, capacity per floor, firing ports with arcs, armour and HP per section, cover value, damage states, and entry points.

### 4.3 Garrisonable and destructible buildings

| Technique | Cost | Use |
|---|---|---|
| **State-swapped models** (intact → damaged → ruined meshes, plus a rubble decal and particle burst) | Low, and deterministic | **Default for all buildings.** CoH-style. A ruin becomes a new cover object with new garrison stats |
| Section-based damage (building split into 2–6 sections, each swapping independently) | Medium | Bigger buildings and hero buildings |
| Pre-fractured Chaos Geometry Collections | High (CPU/GPU, memory, non-deterministic, networking) | Cosmetic collapse moments only. Spawn the GC at the moment of destruction, play it, then swap to the ruined static mesh and delete the GC. Chaos destruction does support LWC doubles [V] |
| Runtime voxel/CSG destruction | Very high | Out of scope |

**Rule:** the *gameplay* result of destruction is a state change in the BuildingDef instance (HP, state enum, cover and LOS values). Visual physics never feeds back into the sim. This keeps multiplayer lockstep or replays possible and keeps the CPU budget sane with hundreds of buildings.

---

## 5. Gameplay terrain data

### 5.1 Principle: separate gameplay representation

Build a **GameplayMap** asset offline, in the same Python pipeline that feeds visuals. Load it into the sim in a form that does not depend on engine actors. Layers (row-major arrays at 2 m base resolution for 8 km gives 4000² cells, i.e. 16M cells per byte-layer, about 16 MB each):

| Layer | Type | Use |
|---|---|---|
| `height` | int16 (dm) or float16 | Height queries, LOS, ballistics, hull-down |
| `obstacle_height` | uint8 (dm above ground) | LOS blockers: trees, hedges, buildings, walls |
| `terrain_class` | uint8 enum | Road, track, field, forest, urban, water, marsh, steep... |
| `move_cost[k]` | uint8 per mobility class (foot, wheeled, tracked) | Pathing and speed |
| `concealment` | uint8 | Detection modifiers |
| `cover` | uint8 / bitmask | Small-arms protection |
| `building_id` | uint16/uint32 | Link to BuildingDef instances |
| derived | coarse mips (8 m, 32 m, 128 m) | Fast LOS pre-checks, hierarchical pathing, AI influence maps |

Store it as a binary blob plus JSON manifest. Parquet or Zarr is fine for tooling. Bake it to a flat binary for runtime. Dynamic changes (craters, destroyed buildings, felled trees) are applied as **sparse overlays** to the base layers, which keeps them deterministic and serialisable.

### 5.2 Line of sight and height queries

- Use a ray march (DDA/Bresenham) over `height + obstacle_height`, with eye height per unit. Do a coarse-mip early-out first, then fine. Forests reduce visibility gradually per metre travelled, not as hard blocks, which is how wargames model treelines.
- Budget for thousands of queries per tick. Time-slice them, cache them by (cell pair, epoch), and parallelise (UE Tasks / Mass processors; Unity Jobs+Burst). A GPU compute version is possible later.
- **Do not use physics raycasts against render geometry** for gameplay LOS. They are slow, non-deterministic and depend on streaming.

### 5.3 Cover maps

- **Static cover points:** precomputed along hedges, walls, building edges and treelines. Each point stores a direction or direction set and a cover value. Squads pick cover positions by scoring candidate points against threat direction. This is the classic CoH-style approach.
- **Directional cover** comes from the obstacle layer at runtime: sample whether there is an obstacle cell between the unit and the threat within N metres.

### 5.4 Pathfinding: navmesh vs flow fields

| Approach | Good for | Weak for |
|---|---|---|
| Recast navmesh (UE built-in; Unity AI Navigation) | Infantry in towns and building interiors | Huge maps (build time, memory, streaming); many units with the same goal; per-terrain cost classes are awkward |
| **Grid + hierarchical A* (HPA*)** | Individual vehicles and squads across open terrain with per-class costs | Fine interior detail |
| **Flow fields** (per destination, per mobility class) | Many units moving to the same goal (Supreme Commander 2 popularised this [K]) | Many unique destinations, since each needs its own field |

**Recommendation:** run the pathing on the gameplay grid itself. Use HPA* for route planning, flow fields for large groups, and local steering/avoidance (RVO/ORCA) for formations. Use UE navmesh (or detailed grid sub-areas) only *inside settlements* if needed. Movement speed = base speed × `move_cost` for the class, adjusted for weather (mud raises cost on fields and tracks; a frozen surface lowers it).

### 5.5 Engine notes

- **UE:** **Mass Entity** handles unit simulation, with processors reading the GameplayMap. Data assets hold the grid. Units are not one Actor each; actors are created only for nearby visual representation. UE 5.7/5.8 docs cover Mass; its maturity is covered in the separate sim spike.
- **Unity:** DOTS/Entities + Burst is a strong fit for this grid-based sim and arguably more mature for mass sim than UE Mass [K]. That is a point in Unity's favour for the sim layer.

---

## 6. Strategic zoom rendering

### 6.1 Zoom bands (driven by camera height)

| Band | Camera height | Terrain | Units | Overlays |
|---|---|---|---|---|
| Close | 5–150 m | Full Nanite/landscape, foliage, decals | Full skeletal meshes, cover animations | Minimal UI |
| Tactical | 150–1,500 m | Landscape plus HLOD; grass culled; trees as Nanite or impostors | Vehicles as meshes; infantry squads as instanced low-LOD meshes, then as squad markers | Unit icons fade in above the units |
| Operational | 1.5–10 km | Low-res terrain plus imagery-like albedo; HLOD towns | Units replaced entirely by icons, aggregated by platoon/company when overlapping | Frontlines, supply routes, objectives |
| Strategic / "map table" | >10 km or a toggle | Stylised map shader (contours, hillshade, OSM-styled roads/forest) as a top-down render | NATO symbols, aggregated to battalion level | Full C2 overlays |

### 6.2 Techniques

- **NATO symbology:** APP-6(D)/MIL-STD-2525D define the frame shapes (friendly rectangle, hostile diamond), function icons and echelon markers. Open SVG generators exist: `milsymbol` (JavaScript, MIT) can batch-render symbol SIDCs to a texture atlas offline. A Python script generates the atlas, and the engine draws icons as GPU-instanced screen-space quads (UE: a Niagara sprite renderer, or a custom instanced static mesh with a screen-aligned material, or Slate for few icons; Unity: GPU-instanced quads or UI Toolkit).
- **Aggregation:** cluster icons in screen space by hierarchy (squad → platoon → company) based on zoom and overlap. This is a simple per-frame spatial hash on the CPU.
- **Impostors:** UE's Impostor Baker or HLOD with an impostor mode for trees and buildings. Nanite reduces the need for impostors on static geometry, but dense foliage at distance still benefits. Octahedral impostors suit vehicles at mid-zoom.
- **Terrain at altitude:** blend the landscape material to a "macro" texture (a hillshade-tinted land-cover colour map baked by the Python pipeline) as height increases. Fog and weather fade out at strategic zoom for readability.
- **Weather at zoom-out:** volumetric clouds in UE look spectacular at strategic height, but they hide the board. Make cloud opacity zoom-dependent, or show them as a translucent overlay layer.
- **Campaign transition:** to "dive" from the campaign map into a battle map, animate the camera down over the campaign render, cross-fade to the loading battle level, and start at operational height. This reads as continuous zoom without being one world.

---

## 7. Recommended first map

**Area:** an 8 × 8 km box in **Wiltshire, England: Vale of Pewsey and the northern escarpment of Salisbury Plain**.
- British National Grid (EPSG:27700): **x 410000–418000, y 153000–161000** (approximately; check the box in QGIS before fetching).
- Expected contents: the small town of **Pewsey** (with railway line and station), the village of **Upavon**, the River Avon valley, scattered villages, an abrupt chalk escarpment of ~100 m relief, open chalk downland (long sightlines for armour and ATGMs), woodland blocks, hedgerowed farmland in the vale, and minor roads.
- It sits next to a real military training area, which gives credible flavour. Its mix of open downland and close vale country is a good test of LOS, cover and mobility contrast.

**Why England:** the EA LiDAR 1 m DTM and DSM are open under OGL. That gives free bare earth *and* canopy/building heights. OS OpenData and OSM coverage are excellent, and WorldCover adds land cover. Few other places offer all of this freely.

**Alternative (non-UK, Cold War flavour):** an 8 × 8 km box in the Fulda Gap area of Hesse, Germany. Use Copernicus GLO-30, or Hessen DGM1 if its open-data terms allow (verify [?]), plus OSM and WorldCover.

**Build steps (M1):**
1. `config/maps/pewsey.yaml`: bbox, CRS, target spacing 1 m (8001² → resample to 8129² with padding, or to 4033² at 2 m for the first pass).
2. Fetch EA 1 m DTM and DSM tiles, the WorldCover tile and a Geofabrik England extract clipped with osmium.
3. Run the Python pipeline from §3.2 to produce: heightmap, 6–8 weight masks, road splines, a hedgerow polyline set, footprint→prefab points, tree scatter density rasters, and the GameplayMap binary.
4. In UE 5.7/5.8: import the Landscape with the emitted settings, run the PCG graph(s) for forest, crops, hedges and buildings, and use simple materials. No streaming at first.
5. A debug overlay draws GameplayMap layers on the terrain (a terrain_class colour, LOS from the selected unit). This view is how to confirm that the visual and gameplay layers line up.
6. Success criteria:
   - 60+ fps at tactical zoom on the owner's GPU.
   - Visual and gameplay layers agree, e.g. LOS through hedgerow gaps matches what you see.
   - Full map regeneration in under 30 minutes, without manual editor steps beyond "import" and "regenerate PCG".

---

## 8. Risks

| Risk | Impact | Mitigation |
|---|---|---|
| Content volume at scale (hedges, buildings, interiors) | High | Procedural placement plus small prefab kit. Accept "generalised reality" as Broken Arrow does |
| Visual and gameplay layer drift (tree visible but not blocking, or the reverse) | High | Single source of truth in pipeline output. Seeded scatter. Debug overlay. Automated consistency test |
| RTS camera jumps vs World Partition streaming | Medium | Keep 8 km maps resident. Strong HLODs. Sim independent of streaming |
| Real terrain is "unfun" (too flat, no chokepoints, dead zones) | Medium | Pick areas deliberately. Allow vertical exaggeration. Hand-edit objective areas. Playtest early |
| Experimental UE features (Nanite Foliage, PVE, Mesh Terrain, MCP plugin) change or break | Medium | Build on production features (Landscape, PCG, Nanite meshes). Isolate experimental use |
| UE5 photoreal performance with hundreds of units + Lumen + foliage + weather | High | Profile from M1. Lumen Lite in 5.8 is reportedly ~2× faster than High-Quality Lumen [V]. Use scalability presets |
| Licensing (OSM attribution, Copernicus/EA attribution, marketplace asset terms, **Google 3D Tiles must not be baked**) | Medium | Credits file generated by the pipeline. Record licence per asset |
| Chaos destruction cost and non-determinism | Medium | State-swap as truth; GC only as cosmetic |
| Unity path: floating origin, more DIY scatter tooling | Medium | Keep maps ≤16 km centred on origin, or adopt Cesium for Unity |
| Solo dev without art skills: photoreal requires curated assets | High | Buy/curate Fab or Megascans kits. Focus effort on lighting, weather and post-processing |

---

## 9. Open questions

1. Single-player only, or multiplayer? Lockstep determinism would push the gameplay grid toward fixed-point maths and strict separation, which is recommended regardless.
2. Is the target battle size closer to WARNO (company to battalion, 10 km maps) or CoH (platoon to company, 1–2 km)? This drives map size and building interior detail.
3. Is the campaign layer in scope for v1? If not, drop Cesium entirely.
4. Real places or fictionalised? Real UK places are easy for data, but geopolitically real conflict settings carry PR and sensitivity considerations. "Real data, fictional names" is a common compromise.
5. Has Gaea 3.0 shipped, and are its road/river vector tools useful enough to replace part of the Python pipeline? Verify in early 2027.
6. How mature is UE Mass in 5.7/5.8 for 1,000+ units with grid-based pathing? (Sim spike.) Compare with Unity DOTS.
7. Interiors: do garrisoned buildings need visible interiors (CoH has none, units simply "enter"), or are abstracted garrisons acceptable? Abstraction is strongly recommended.
8. Seasons and weather as map variants: bake separate masks, or drive everything through runtime material parameters?
9. Are Hessen or other German state DGM1 data openly licensed for commercial games? (Needed only for the alternative map.)

---

## 10. Sources

Engine and tools
- UE 5.7 release announcement: https://www.unrealengine.com/news/unreal-engine-5-7-is-now-available
- UE 5.7 release notes: https://dev.epicgames.com/documentation/unreal-engine/unreal-engine-5-7-release-notes
- UE 5.7 coverage (PCG production-ready, Nanite Foliage experimental, PVE): https://digitalproduction.com/2025/11/12/unreal-engine-5-7-foliage-pcg-and-in-editor-ai/
- UE 5.7 preview, PCG production-ready: https://www.tweaktown.com/news/107858/unreal-engine-5-7-preview-now-out-with-production-ready-procedural-content-generation-framework/index.html
- UE 5.8 announcement: https://www.unrealengine.com/news/unreal-engine-5-8-is-now-available
- UE 5.8 coverage (Mesh Terrain, PVE, Lumen Lite, MCP plugin): https://www.pcgamer.com/au/software/unreal-engine-5-8-launches-with-improved-terrain-and-vegetation-tools-a-lumen-lite-option-for-faster-global-illumination-and-for-the-times-we-now-live-in-an-open-standard-plugin-for-llm-systems/
- UE Large World Coordinates: https://dev.epicgames.com/documentation/en-us/unreal-engine/large-world-coordinates-in-unreal-engine-5
- UE LWC rendering: https://dev.epicgames.com/documentation/en-us/unreal-engine/large-world-coordinates-rendering-in-unreal-engine-5
- UE PCG generation modes: https://dev.epicgames.com/documentation/en-us/unreal-engine/using-pcg-generation-modes-in-unreal-engine
- UE Chaos destruction overview: https://dev.epicgames.com/documentation/en-us/unreal-engine/destruction-overview
- UE Geometry Collections: https://dev.epicgames.com/documentation/en-us/unreal-engine/geometry-collections-user-guide
- Unity large-world discussion (2026): https://discussions.unity.com/t/big-worlds-will-ever-a-built-in-solution-for-float-precision-loss-be/1697586
- Cesium releases Nov 2026: https://cesium.com/blog/2026/11/03/cesium-releases-in-november-2026/
- Cesium for Unreal releases: https://github.com/CesiumGS/cesium-unreal/releases
- Cesium Photorealistic 3D Tiles in Unreal: https://cesium.com/learn/unreal/unreal-photorealistic-3d-tiles/
- Gaea 3.0 announcement: https://www.cgchannel.com/2025/12/quadspinner-unveils-gaea-3-0/
- Gaea 2.2: https://blog.quadspinner.com/gaea-2-2-released/
- Gaea2Unreal open source: https://blog.quadspinner.com/gaea2unreal-now-open-source/

Data
- Copernicus DEM: https://dataspace.copernicus.eu/explore-data/data-collections/copernicus-contributing-missions/collections-description/COP-DEM
- Copernicus DEM on AWS: https://registry.opendata.aws/copernicus-dem/
- Copernicus GLO-30 licence: https://documentation.dataspace.copernicus.eu/APIs/SentinelHub/Data/DEM/resources/license/License-COPDEM-30.pdf
- Copernicus GLO-30 on Earth Engine: https://developers.google.com/earth-engine/datasets/catalog/COPERNICUS_DEM_GLO30
- EA LIDAR Composite DTM: https://environment.data.gov.uk/dataset/ce8fe7e7-bed0-4889-8825-19b042e128d2
- OSMF Licence and Legal FAQ: https://osmfoundation.org/wiki/Licence_and_Legal_FAQ
- OSM attribution guidelines: https://osmfoundation.org/wiki/Attribution
- OSM legal-talk thread on game worlds: https://lists.openstreetmap.org/pipermail/legal-talk/2021-February/009055.html
- ESA WorldCover: https://esa-worldcover.org/ (not re-fetched)

Shipped games
- Broken Arrow dev diary 11 (maps based on real Baltic places): https://www6.slitherine.com/news/broken-arrow-dev-diary-11-upcoming-beta-maps-and-tools
- Broken Arrow interview (real layouts to block level, ~350 units): https://www.pcgamesn.com/broken-arrow/rts-game-interview
- What makes Broken Arrow unique: https://www6.slitherine.com/news/what-makes-broken-arrow-unique
- Supreme Commander Q&A (battlefields thousands of km², strategic view): https://www.gamespot.com/articles/supreme-commander-updated-qanda-army-size-strategic-view-and-nuclear-warfare/1100-6164174/
- The making of Supreme Commander: https://www.pcgamer.com/the-making-of-supreme-commander
- WARNO on Steam: https://store.steampowered.com/app/1611600/WARNO/
- WARNO map discussion: https://steamcommunity.com/app/1611600/discussions/0/595145468747471287
- Arma 3 terrain (Altis 270 km²): https://arma3.com/features/terrain
- Arma Reforger Everon/Arland sizes: https://xgamingserver.com/blog/arma-reforger-maps-everon-arland/
