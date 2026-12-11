# Blender craft for "real at 40-150 m": what pros do, and how to script it

Research note, 2026-12-11. Scope: self-built, script-generated meshes (bpy + geometry nodes, headless) exported to UE 5.8, judged from an RTS camera 40-150 m away.

**Legend.** `[doc]` = name or parameter checked in the Blender manual or API docs at the URL given (fetched 2026-12-11, "latest" = current manual). `[src]` = practitioner or other source, URL given. `[calc]` = my own arithmetic, shown. `[start]` = a starting value I chose from judgement; tune it against the distance test in section 8. **UNVERIFIED** = not confirmed in documentation.

Key doc URLs (shortened below as M = `https://docs.blender.org/manual/en/latest/`, A = `https://docs.blender.org/api/current/`).

---

## 0. The distance budget (it decides everything else)

Footprint of one screen pixel = `2 · d · tan(hFOV/2) / W` `[calc]`:

| hFOV, width | 40 m | 80 m | 150 m |
|---|---|---|---|
| 90° (UE default), 1920 px | 4.2 cm | 8.3 cm | 15.6 cm |
| 60°, 1920 px | 2.4 cm | 4.8 cm | 9.0 cm |
| 45°, 2560 px | 1.3 cm | 2.6 cm | 4.9 cm |

Consequences `[calc]`:
- Anything under about 1 px (≈2-15 cm) only reaches the eye as **average value, average roughness and the normal's effect on lighting**. It does not read as shape. This includes chips, bolts, mortar lines and 1 cm bevels.
- Shapes of **10 cm to 1 m** read as form: eaves overhang, window reveals, gutters, chimneys, sag, lean, hull plates and stowage. The "toy" look comes from errors at this scale and in the **0.3-10 m value variation** band, not from missing micro detail.
- Texel density for **1 texel per pixel** at 40 m and 60° hFOV is about 42 px/m. More than that is only used when the camera zooms in.

---

## 1. Form

### 1.1 Bevels plus weighted normals
| Step | Blender feature | Key params (verified names) | Start value `[start]` |
|---|---|---|---|
| Bevel hard edges | Bevel modifier (`BevelModifier`) `[doc]` M/modeling/modifiers/generate/bevel.html, A/bpy.types.BevelModifier.html | `limit_method` ('ANGLE' default; `angle_limit` default 0.523599 rad = 30°), `width` (default 0.1, too big), `segments` (default 1), `use_clamp_overlap` (default True), `harden_normals`, `face_strength_mode` ('FSTR_NONE'/'NEW'/'AFFECTED'/'ALL' per manual), `affect` | Buildings: width 0.02-0.04 m, segments 1-2, ANGLE 30°. Vehicles: 0.01-0.02 m on armour plate edges, 0.005 m on small parts, segments 2. Use `limit_method='WEIGHT'` to drive per edge from the `bevel_weight_edge` attribute |
| Fix shading | Weighted Normal modifier (`WeightedNormalModifier`) `[doc]` M/modeling/modifiers/normals/weighted_normal.html | `mode` ('FACE_AREA' default, 'CORNER_ANGLE', 'FACE_AREA_WITH_ANGLE'), `weight` 1-100 (50 neutral), `thresh` (default 0.01), `keep_sharp`, `use_face_influence` | FACE_AREA, weight 50, `keep_sharp=True`, `use_face_influence=True` together with bevel `face_strength_mode='AFFECTED'` |
| Auto Smooth is gone | Since 4.1 meshes behave like Auto Smooth on at 180°. Use the "Smooth by Angle" modifier node-group asset or `bpy.ops.mesh.set_sharpness_by_angle(angle=…)` `[doc]` https://developer.blender.org/docs/release_notes/4.1/modeling/ , A/bpy.ops.mesh.html | `angle` default 0.523599 | 30° for buildings and vehicles |

- Harden Normals "keeps the surrounding faces flat … with the bevel faces shading smoothly into them". It needs custom split normals and creates the attribute automatically `[doc]` (bevel page).
- Polycount defines face-weighted normals as making vertex normals "perpendicular on the larger flat polygons … forces the shading to be blended across the smaller bevel faces". It warns that bevels make "long thin triangles" that cost performance `[src]` https://web.archive.org/web/2024/http://wiki.polycount.com/wiki/Face_weighted_normals
- **Why it matters at 40-150 m even when sub-pixel:** a bevel catches a sun or sky highlight along the edge, which reads as a 1 px light line. Without it the silhouette edge is aliased and dead. The Bevel shader node docs say: "Slight rounding on edges helps to capture specular highlights that you would also see in the real world" `[doc]` M/render/shader_nodes/input/bevel.html. The shader node is Cycles-only and costs about 20% render time, so use it **for baking only**.
- Hard rule `[start]`: use real geometry bevels on large edges (wall corners, roof verges, hull plate edges) and **baked Bevel-node normals** for everything smaller than about 1 cm.

### 1.2 Breaking perfect straightness (the biggest "toy" tell)
Real buildings are out of true by centimetres. All of the following are scripted and **seeded per instance** `[start]`:

| Defect | Real-world magnitude `[start]` | Blender method |
|---|---|---|
| Roof ridge sag (old timber roofs) | 3-10 cm mid-span on a 10 m ridge | Geometry nodes: `Set Position` with offset `-sag · sin(π·t)` along the ridge axis. `t` = normalised position along X `[doc]` M/modeling/geometry_nodes/geometry/write/set_position.html |
| Wall lean or bulge | 1-3 cm per storey; gable bulge 2-5 cm | Lattice modifier (`Object`, `Strength`, optional vertex group) `[doc]` M/modeling/modifiers/deform/lattice.html. Script: create a 2×2×3 lattice, jitter its points by ±1-3 cm with `random.Random(seed)` |
| Low-frequency surface wobble | ±0.5-1.5 cm, wavelength 1-3 m | Displace modifier (`direction='NORMAL'`, `texture_coords='GLOBAL'`/'OBJECT', `strength`, `mid_level` 0.5) `[doc]` A/bpy.types.DisplaceModifier.html, driven by a Noise texture at scale ≈0.5. Needs enough vertices: subdivide flat walls to about 0.5 m quads first, or use GN `Subdivide Mesh` `[doc]` |
| Roof tile courses | Course lines ±5-10 mm vertical wobble; single tiles ±2-4 mm lift; 1-3% of tiles slipped or replaced | If tiles are geometry, use GN `Instance on Points` + `Random Value` per instance for rotation and offset `[doc]` M/modeling/geometry_nodes/instances/instance_on_points.html. If tiles are texture, give each course a random V offset and each tile a hue/value jitter keyed by tile ID (see 2.4) |
| Settlement | Sills and lintels off-level by 0.5-1°; one corner 2-4 cm low | Rotate opening frames a random 0-1°; Lattice on the whole house |
| Eave and gutter line | Gutter sag 1-2 cm between brackets | Curve geometry: `Curve to Mesh` `[doc]` with control points dropped between brackets |

The deformations must survive export: apply modifiers (glTF `export_apply=True`, FBX `use_mesh_modifiers=True`) `[doc]` A/bpy.ops.export_scene.html.

### 1.3 Silhouette break-up (what the eye reads at 150 m)
These must be **real geometry**. At 150 m they are 2-10 px features `[calc]`: chimneys (with flashing step and a pot), eaves overhang of 0.3-0.6 m with a visible fascia thickness, bargeboards, gutters (0.1 m half-round) and downpipes, aerials and dishes, lean-tos, porches, ridge tiles proud of the roof (≈5-8 cm), dormer cheeks, walls with copings, fence posts. Vehicles: stowage bins, jerrycans, tow cables, antennas (thin cylinders 6-8 mm read as 1 px lines at 40 m only, and need a TAA-safe width; UNVERIFIED in UE), mudguards, track skirts with sag.

### 1.4 Window reveals and glass set-back
- Reveal depth = wall thickness minus frame position: 10-25 cm in old masonry and 5-15 cm in panel blocks `[start]`. **The inset must be real geometry.** It produces the shadow line under the lintel that makes a facade read as heavy, and normal maps do not cast shadows.
- Glass is set 3-6 cm behind the frame face `[start]`. The frame itself is 5-8 cm proud of the glass.
- Window sills project 3-5 cm with a drip edge. That drip edge decides where rain streaks start (see 2.4) `[src]` https://www.buildingscience.com/documents/published-articles/pa-1904-how-look-house-building-scientist-part-4-water
- Glass albedo is very dark with low roughness and varied reflection. Give each pane a slightly different roughness (0.02-0.15) and tilt (±0.3°) so reflections do not repeat `[start]`.

### 1.5 Geometry or normal map at 40-150 m `[calc]`/`[start]`
| Real geometry | Normal map (baked) | Albedo/roughness only |
|---|---|---|
| Anything ≥ 5 cm of relief, or anything that casts a shadow: reveals, eaves, chimneys, string courses, plinths, hull plates, wheels, turret ring gap | 1-5 cm relief: brick and stone courses, tile edges, weld beads, panel lines, bolts, hinges, rivets, small bevels | < 1 cm: mortar colour, chips, grime, rust specks |

---

## 2. Surfaces

### 2.1 Albedo calibration (stop "pale" and "flat")
Epic's measured base-colour intensities (linear): charcoal 0.02, fresh asphalt 0.02, worn asphalt 0.08, bare soil 0.13, green grass 0.21, desert sand 0.36, fresh concrete 0.51, fresh snow 0.81. Metallic is 0 or 1, and painted metal uses a hard black/white mask. Specular defaults to 0.5 `[src]` https://dev.epicgames.com/documentation/en-us/unreal-engine/physically-based-materials-in-unreal-engine

Rules `[start]`:
- Most weathered building materials sit at linear 0.08-0.35 (old brick ≈0.12-0.2, weathered render ≈0.25-0.4, dark roof tile ≈0.06-0.12). Pale vehicles are almost always **too bright**: military green paint ≈0.06-0.10 and sand ≈0.25-0.35.
- Keep a project CSV of material target ranges and fail the build if a baked albedo's mean falls outside its range (section 8).
- Bake albedo as Diffuse with **Color only**: "If only Color is selected you get the pass color, … independent of sampling" `[doc]` M/render/cycles/baking.html.

### 2.2 Baking procedural networks to textures (the core scripted tool)
`bpy.ops.object.bake(type=…, pass_filter=…, margin=16, margin_type='EXTEND', use_selected_to_active=False, max_ray_distance=0.0, cage_extrusion=0.0, normal_space='TANGENT', target='IMAGE_TEXTURES', use_clear=False, uv_layer='')`. The operator defaults are shown `[doc]` A/bpy.ops.object.html. Scene-level settings live in `scene.render.bake` (`BakeSettings`). Note that its `margin_type` default is 'ADJACENT_FACES' while the operator default is 'EXTEND' `[doc]` A/bpy.types.BakeSettings.html.

| Map | Bake type `[doc]` | Settings | Colour space |
|---|---|---|---|
| Albedo | `DIFFUSE`, pass_filter={'COLOR'} | Cycles | sRGB |
| Roughness | `ROUGHNESS` | n/a | Non-Color |
| Metallic | No metallic bake type. Route the value through an Emission shader and bake `EMIT` (common practice, workaround) | n/a | Non-Color |
| Normal (high to low, or Bevel-node detail) | `NORMAL`, normal_space TANGENT, swizzle +X+Y+Z | `use_selected_to_active`, `cage_extrusion` or `max_ray_distance` | Non-Color ("normal maps … should be marked as Non-Color Data" `[doc]` M/render/color_management/color_spaces.html) |
| AO | `AO` ("as specified in the World panels. Ignores all lights") | ≥ 64 samples `[start]`; for a self-only mask use the AO **shader node** `only_local=True`, `Distance` 0.5-2 m, baked via EMIT | Non-Color |
| Position / height gradient | `POSITION` ("world-space position data into RGB … relative to the scene origin") | Put the object origin at ground level first, or bake in object space by moving the object to the origin | Non-Color, 16-bit/EXR |
| Curvature | No curvature bake type. Use Geometry node `Pointiness` (Cycles only, per vertex, so it needs dense mesh) → EMIT; or the Bevel node normal vs. true normal difference → EMIT (technique UNVERIFIED as a named recipe) | n/a | Non-Color |
| Thickness | Not a bake type. AO shader node with `inside=True` → EMIT `[doc]` M/render/shader_nodes/input/ao.html | n/a | Non-Color |

- Bake target: "the active and selected Image Texture node". If a material has none, "nothing will be baked for this material" `[doc]`. Script: for each material, add an `ShaderNodeTexImage` with the target image, set `nodes.active = node`, and select it.
- Margin: "Extend" or "Adjacent Faces". Starting values `[start]`: 16 px at 2K, 8 px at 1K. It must be at least as large as the mip chain needs for the distance you view from. At 150 m low mips are sampled, so err high.
- Selected to Active: rays are cast "from the low-poly object inwards". Use a cage when the high-poly is not enclosed. "Hard splits … should be avoided" `[doc]`.
- Vertex-colour alternative: `target='VERTEX_COLORS'` bakes to the Active Color Attribute (manual: "Active Color Attribute") `[doc]`. Exact enum string UNVERIFIED; check `BakeSettings.target` items.
- Cheap cavity without Cycles: `bpy.ops.paint.vertex_color_dirt(blur_strength=1.0, blur_iterations=1, clean_angle=π, dirt_angle=0, dirt_only=False, normalize=True)` `[doc]` A/bpy.ops.paint.html. GN alternatives: `Edge Angle` (Signed Angle: "Concave angles are positive and convex angles are negative", mesh-density dependent) plus `Blur Attribute` `[doc]` M/modeling/geometry_nodes/mesh/read/edge_angle.html, …/attribute/blur_attribute.html → `Store Named Attribute` `[doc page exists]`.

### 2.3 Macro variation 0.3-10 m, baked per building (not tiled)
- The problem: a tiled material repeats its variation every 1-4 m, so at 100 m it averages to one flat colour. Real walls vary at the scale of whole bays: patch repairs, different render batches, sun-bleached south faces, gable stains.
- Method `[start]`: give every building a unique UV (UV1, see section 3) and bake a **macro map** at 32-64 px/m. Bake value/hue offset (R), roughness offset (G), dirt mask (B) and damp/moss mask (A). Compose it from:
  1. Low-frequency noise: `ShaderNodeTexNoise` with `noise_type` FBM/MULTIFRACTAL/… `[doc]` (A/bpy.types.ShaderNodeTexNoise.html), using object or world coordinates at scale 0.1-0.5 (2-10 m features) and amplitude ±8-15% value.
  2. **Structured patches**: Voronoi `feature='DISTANCE_TO_EDGE'` or F1 cells `[doc]` (A/bpy.types.ShaderNodeTexVoronoi.html), thresholded hard. Rectangular patches should come from aligned boxes (GN-generated rectangles snapped to the brick or course grid), not noise blobs.
  3. Orientation: facing-sun bleach (dot of normal with sun direction) and up-facing deposits (Z of normal).
  4. Height gradient from the POSITION bake (ground damp, splash zone).
- In UE, multiply the tiling material by the macro map. UE side UNVERIFIED for this project; it is standard material practice.

### 2.4 Why soft noise masks look like stickers, and how real marks are built
Soft masks fail because real marks have **causes and therefore direction, a source edge and a hard boundary on one side**. A threshold of smooth noise has none of those: it is isotropic, has the same softness all round, and has no anchor. Rules for each mark `[start]`; the physical behaviour is sourced:

| Mark | Physics `[src]` | Shape rule | Edge | Scripted construction |
|---|---|---|---|---|
| Rain streaks under sills and openings | Glass sheds wind-driven rain onto the wall below, "especially at the corners … 'mustaching'". Runoff "redistributes particulate matter" into streaks https://www.buildingscience.com/documents/published-articles/pa-1904-how-look-house-building-scientist-part-4-water | Starts at the sill drip ends and corners; runs straight **down**, widening 10-30%; length 0.5-2.5 m; fades in value toward the bottom | Hard at the start (top) and sides, soft fade at the bottom | In UV1 space: for each opening, emit 2-6 vertical strips from its sill-end positions (known from the generator, so no raycast is needed). Strip width 3-15 cm, jittered with 1D noise along X only (anisotropic: noise scaled ×20 in Y). Both darkening and cleaning occur: streak centres can be *lighter* (washed) with dark borders |
| Rising damp | Usually 0.5-1.5 m above ground, with a visible "tide mark" and white salts https://www.environment.nsw.gov.au/sites/default/files/heritage-maintenance-rising-damp-2004.pdf , https://www.designingbuildings.co.uk/wiki/Rising_damp | Horizontal band from ground to height h(x), h varies slowly (±10-20 cm over metres) | **Sharp, wavy top edge (the tide mark), often with a lighter salt line just above** | Mask = step(z_local < h(x)) with h(x) = base + 1D noise(x·0.5). Add a 2-4 cm salt line at the edge. Darken albedo 15-30% and lower roughness slightly below the line. z comes from the POSITION bake |
| Splash zone | Rain splash from ground (judgement) | 0.2-0.5 m band, darker, flecked | Ragged | Noise high frequency × step(z < 0.4) |
| Patch repairs (render, brick, roof) | n/a | **Rectangles and polygons aligned to the construction grid** (brick courses, render panels, tile rows) | Hard, straight, slightly offset value (±5-15%) and different roughness | GN or Python: pick random grid-aligned rectangles and write them as a per-face or per-UV-region ID, then bake |
| Tile and brick batch variation | n/a | **Per-unit random value** (each tile or brick its own ±3-8% value and ±3° hue), plus a few runs of a different batch | Hard per unit | Brick texture node `[doc]` M/render/shader_nodes/textures/brick.html has per-brick colour variation. For geometry tiles use `Random per Island` (Cycles) `[doc]` (geometry page) or a GN `Random Value` per instance stored as an attribute |
| Moss and algae | n/a | North faces, under drips, on horizontal ledges, in tile overlaps | Clumped | Mask = up-facing × AO × (1 − sun-facing) × clumped Voronoi |
| Leaks from gutters and downpipes | Same runoff physics | Vertical, anchored at the joint, 0.1-0.4 m wide | Hard top | Anchors come from the generator's gutter-joint list |
| Edge wear (plaster corners, paint) | n/a | Only on convex edges at hand and knee height or exposed corners | Hard, broken | Curvature (convex) × high-frequency noise, thresholded hard (step, not smoothstep) |

Principles `[start]`: (1) every mark is **anchored** to a generator-known feature; (2) **anisotropic** noise oriented along gravity; (3) **hard threshold** plus a separate soft halo rather than one soft gradient; (4) each mark changes **roughness** as well as albedo; (5) multi-scale, with the large mark broken by small noise at the edge only.

---

## 3. UVs and texel density at 40-150 m

| Option | Use for | Notes |
|---|---|---|
| **A. Tiling material on UV0 plus unique macro/mask on UV1** (recommended for all buildings) | Brick, render, tiles, concrete | UV0: world-scale box or planar projection, 256-512 px/m tiling detail. UV1: unique non-overlapping unwrap at 32-64 px/m, from `bpy.ops.uv.smart_project(angle_limit=1.15192 default, island_margin…)` then `bpy.ops.uv.average_islands_scale()` and `bpy.ops.uv.pack_islands(rotate=True, margin=…, shape_method='CONCAVE')` `[doc]` A/bpy.ops.uv.html. Smart UV is "a good method for … mechanical objects or architecture" `[doc]` M/modeling/meshes/editing/uv.html |
| B. Fully unique atlas per building | Hero buildings, church | 2048² unique: a 10×8×7 m house has about 300 m² of surface, so 2048² ≈ 4.2 Mpx ÷ 300 m² ≈ 118 px/m before packing loss, ≈ 80 px/m after `[calc]` |
| C. Vertex colour masks | Cheap per-building tint, damp band, AO on dense meshes | Resolution tied to vertex spacing (≥ 0.5 m spacing gives only very soft masks). Good for value offsets, bad for hard edges |
| D. Trim sheets | Frames, sills, copings, fascia boards, gutters, vehicle stowage straps | Build trims at the project's density "so the same trim appears at several sizes" `[src]` https://www.patreon.com/posts/lets-talk-about-94999921 ; author trims "with as little surface detail as possible to hide the variation" `[src]` https://medium.com/@legacykraft/trim-sheet-detailed-breakdown-bd35c78d16c3 . Script: UV-snap strips to trim bands by face tag |

Recommended sizes `[calc]`/`[start]`:
- Small house: tiling sets 1K-2K shared. UV1 macro map 1024² (≈40-60 px/m).
- Church or panel block: 2048² UV1.
- Tank or IFV (≈7×3.5×2.5 m): a vehicle fills ≈290 px at 40 m and 60° `[calc]`, so 2048² body + 1024² running gear covers zoom-in with margin. CryEngine says "the majority of assets fit within the region of 512 texels per meter" for first-person games `[src]` https://www.cryengine.com/docs/static/engines/cryengine-5/categories/23756816/pages/25535458 . An RTS needs about ¼ to ½ of that, except where zoom-in is allowed.
- Soldier: 512²-1024².
- Maxon gives top-down density as "2.56 or smaller" against 10.24 for first person (units not stated) `[src]` https://help.maxon.net/c4d/en-us/Content/html/Texel_Density.html

---

## 4. Vehicles: paint stack by script

A real stack, as described in practitioner breakdowns: base colour → colour variation plus roughness break-up → machining marks (mostly roughness) → edge wear and chips showing bare metal plus rust at some edges → markings worn with the paint "so they don't read as decals" → dirt on running gear and lower hull → dust last, on horizontal surfaces `[src]` https://80.lv/articles/creating-game-ready-fictional-military-vehicle-in-3d . A WoT artist built the dust map "on the base of Ambient Occlusion and Curvature Maps" `[src]` https://80.lv/articles/graphite-from-world-of-tanks-breakdown/ . A tank breakdown starts from "cast homogeneous steel, patina, primer and topcoat" `[src]` https://discover.therookies.co/2020/07/28/how-to-create-an-army-tank-for-games/

Blender translation. Build each layer as a mask in one shader, then bake albedo, roughness, metallic and normal `[start]`:

| Layer | Mask source | Value starts `[start]` |
|---|---|---|
| Steel | n/a | Metallic 1, base ≈ iron (0.56,0.57,0.58) `[src Epic]`, roughness 0.4-0.6 |
| Primer (shows in chips' halo) | Chip mask dilated 2-4 mm | Red-brown or grey, rough 0.6 |
| Base coat | n/a | Matte: roughness 0.55-0.75, value per 2.1; ±3-5% value variation per panel (`Random per Island` if panels are separate islands) |
| Camouflage | Pattern in UV1 or object space: Voronoi cells or noise, **hard step**, with a 2-6 mm soft edge for spray (sprayed camo has a narrow overspray, not a wide gradient). Patch size 0.5-1.5 m so it survives at 150 m | 2-3 colours, value contrast ≥ 25% between darkest and lightest |
| Panel lines and bolts | Normal detail: GN-placed bolt instances on the high-poly, or Bevel node plus grooves baked via `NORMAL` selected-to-active | Groove 2-5 mm. Dark AO line baked into albedo at ≈10-15% so it survives mips |
| Chipping | Convex curvature (Pointiness or Edge-Angle bake) × noise threshold, **hard step**; concentrated on hatch edges, steps, front glacis and track guards | 2-8% coverage, bare metal or primer |
| Dust | Up-facing (normal Z) × (1−AO) inverted to favour open horizontal surfaces + POSITION Z low bias | Colour taken from the **terrain albedo** of the map; roughness 0.8-0.9 |
| Mud | POSITION Z < 0.8 m × AO × splatter Voronoi, strongest behind wheels and tracks | Darker, wetter: roughness 0.4-0.7 in core, 0.9 at dry edge |
| Rain streaks | Anisotropic vertical noise below horizontal edges and hatches | Lighter (dust-washed) or darker (grime) |
| Rust at seams | Concave curvature (AO, narrow distance 2-5 cm) × noise | Orange-brown, rough 0.8, metallic 0 |
| Exhaust soot | Distance from the exhaust outlet, stretched along the exhaust flow direction (GN `Geometry Proximity` `[doc page exists]` to an outlet empty, stored as an attribute, then baked) | Near-black 0.03, rough 0.9 |
| Markings | Decal geometry or a mask texture, worn with the same chip mask | Fictional only (ADR-0008) |

What stops the "card" look at distance `[start]`:
1. **Value contrast inside the silhouette**: dark running gear, mid hull, lighter dusty top, about 3:1 between darkest and lightest areas.
2. **Specular response**: roughness break-up in 0.45-0.85 lets edges and glacis catch sky. Pure 1.0 roughness looks like cardboard.
3. **Contact shadow**: UE needs AO and contact shadows. In Blender, check with a ground plane in the test render.
4. **Dust tone tied to the ground**: the lower 30-50% of the vehicle carries the terrain's own albedo.
5. Real geometry gaps: turret ring, mantlet and track-to-hull gaps are 3-8 cm dark slots.

---

## 5. Vegetation without SpeedTree

| Tool | Status | Notes |
|---|---|---|
| Sapling Tree Gen | Add-on, Add › Curve. Based on Weber & Penn "Creation and Rendering of Realistic Trees". Panels: Geometry (Bevel, Bevel Resolution, Curve Resolution, Handle Type, Shape, Branch Distribution, Random Seed, Scale…), Branch Radius, Branch Splitting (levels, height, split angle), Branch Growth (length, angle, curvature), Pruning, Leaves, Armature, Animation `[doc]` https://docs.blender.org/manual/en/4.1/addons/add_curve/sapling.html | In 4.2+ it moved to the Extensions platform (distribution UNVERIFIED). Operator id and property names UNVERIFIED for scripting: read them from the add-on source |
| Space colonisation | "Space colonization tree generator" extension (targets 4.2+) https://extensions.blender.org/add-ons/space-colonization-tree-generator/ ; Modular Tree https://extensions.blender.org/add-ons/modular-tree/ | Third-party add-ons: these are *tools*, not assets, so they are allowed under "own work". Check their licences |
| Own GN or Python | Write a small space-colonisation script in Python (attraction points in a crown volume, nearest-node growth step 0.1-0.3 m, kill distance 2× step), then a curve with per-point radius (pipe model, r_parent² = Σ r_child² `[start]`) → `Curve to Mesh` `[doc]` | Deterministic by seed; full control |

What reads at distance (bare winter trees) `[start]`:
- At 100 m a 15 m tree is about 150-600 px tall. Trunk and first 2-3 branch orders must be geometry. Twigs below 1-2 cm diameter are sub-pixel and must become **twig cards**: alpha planes carrying a dense rendered twig texture, oriented outward along the branch, 0.3-1 m long.
- The crown's **grey-brown haze** (overall value and transmittance) is what makes a winter tree real at range, not branch detail. Card density gives 40-70% crown coverage when seen against the sky.
- Nanite supports Masked materials and says WPO foliage "is less problematic because the foliage is filled with holes". UE5 has a Nanite Foliage system `[src]` https://dev.epicgames.com/documentation/en-us/unreal-engine/nanite-virtualized-geometry-in-unreal-engine
- Hedges: hull mesh (Remesh-modified box, irregular top, 5-15 cm noise displacement) plus GN `Distribute Points on Faces` → `Instance on Points` of twig/leaf cards along the normal `[doc pages exist]`. The silhouette must be ragged at 5-20 cm scale. Bake a hedge AO so the interior is dark.
- In the WoT update, trees were 3.5-4k triangles at LOD0, then impostors `[src]` https://80.lv/articles/world-of-tanks-graphical-update-technical-overview/

---

## 6. Soldiers at distance `[calc]`/`[start]`
- A 1.8 m soldier at 40 m and 60° is about 75 px tall; at 150 m about 20 px `[calc]`. What reads: silhouette (helmet bump, pack volume, weapon line, plate carrier bulk), **value separation from the ground**, and pose.
- Kit volume: helmets, pouches and packs must be modelled 10-20% "chunky". Real webbing adds 5-10 cm to the torso outline.
- Value: uniform greens and tans sit near the ground's value (that is the point of camouflage), so readability comes from darker kit, skin, shadow under the helmet and a slightly brighter top light. UE outline or selection rings do the rest (design choice, not art).
- Camouflage scale: multi-scale patterns pair micro and macro elements, and US-patent examples put micro effectiveness around 30-90 ft and macro around 200-300 ft `[src]` https://en.wikipedia.org/wiki/Multi-scale_camouflage , https://image-ppubs.uspto.gov/dirsearch-public/print/downloadPdf/8307748 . UCPM "lacked contrast… appeared as a single colour" at moderate distance `[src]` https://www.wikiwand.com/en/articles/Digital_camouflage . **Game rule** `[start]`: macro blobs 15-40 cm (≥ 6 px at 40 m) with ≥ 20% value contrast. Micro detail drops out in the mips anyway.

---

## 7. LODs and export

**LODs.** Decimate modifier: Collapse (`Ratio`, Symmetry, Triangulate, Vertex Group), Un-Subdivide, Planar (`Angle Limit`, Delimit by Normal, Material, Seam, Sharp, UVs) `[doc]` M/modeling/modifiers/generate/decimate.html. "Planar" suits flat architecture: delimit by UV and material so UV seams survive.
- Buildings: make Nanite the default ("should generally be enabled wherever possible") `[src]` Epic Nanite page, so hand LODs matter less. Still, **rebuild** far LODs for non-Nanite cases (glass, translucency): Nanite supports only Opaque and Masked blend modes `[src]`.
- Nanite derives tangents in the pixel shader and stores no per-vertex tangents `[src]`. Supports multiple UVs and vertex colours `[src]`. No morph targets `[src]`.
- Vehicles with moving parts: separate meshes per part. Nanite on skinned meshes is UNVERIFIED for UE 5.8.

**Export, either format** `[doc]` A/bpy.ops.export_scene.html:

| Concern | FBX (`export_scene.fbx`) | glTF (`export_scene.gltf`) |
|---|---|---|
| Modifiers | `use_mesh_modifiers=True` | `export_apply=True` |
| Normals | `mesh_smooth_type='OFF'` (Normals Only, "prefer … if your target importer understands custom normals") | `export_normals=True` |
| Tangents | `use_tspace=True` (tris/quads only) | `export_tangents=True` |
| Vertex colour | `colors_type='SRGB'` or `'LINEAR'`; `prioritize_active_color` | `export_vertex_color='ACTIVE'`/`'NAME'`; `export_all_vertex_colors` (COLOR_1, COLOR_2…) |
| Extra attributes | n/a | `export_attributes=True` (names must start with `_`) |
| Axes/units | `axis_forward`, `axis_up`, `apply_unit_scale`, `apply_scale_options` (FBX_SCALE_NONE/UNITS/CUSTOM/ALL), `global_scale` | `export_yup` |
| UVs | All UV maps are written (UNVERIFIED as a documented guarantee) | `export_texcoords=True`. "Not all glTF readers support multiple UV maps" `[doc]` M/addons/scene_gltf2.html |

**UE import (FBX)** `[src]` https://dev.epicgames.com/documentation/en-us/unreal-engine/fbx-import-options-reference-in-unreal-engine : `Convert Scene` (FBX → UE axes), `Force Front XAxis`, `Convert Scene Unit` (→ centimetres), `Normal Import Method` = Compute Normals / Import Normals / **Import Normals and Tangents**, `Normal Generation Method` (MikkTSpace or Built-in), `Vertex Color Import Option` (Replace/Ignore/Override), `Generate Lightmap UVs` (adds a UV channel; leave **off** so the importer does not add one beside your UV1. Epic notes it adds "a significant amount of data for very dense meshes" on Nanite).

**glTF to UE**: imports through Interchange `[src]` https://dev.epicgames.com/documentation/en-us/unreal-engine/importing-gltf-files-into-unreal-engine . Attribute, UV-set and vertex-colour handling is not documented there, so it is UNVERIFIED.

**Pitfalls**
1. **Normal map green channel.** Blender bakes OpenGL (+Y). UE expects DirectX: tick **Flip Green Channel** on the texture, or bake with `normal_g='NEG_Y'` `[src]` https://forums.unrealengine.com/t/opengl-or-directx-for-normal-maps/1931367 (community, not Epic docs). The `NEG_Y` swizzle value is from the Normal Swizzle items, which I did not open separately (UNVERIFIED spelling).
2. Tangent mismatch: bake in Blender (MikkTSpace) and import with MikkTSpace or imported tangents, or baked normals shade wrong. Nanite derives tangents anyway (see above).
3. Colour spaces: albedo sRGB; everything else Non-Color/linear. In UE untick sRGB on mask textures.
4. Units: Blender metres → UE centimetres via Convert Scene Unit, or set the scene `unit_settings.scale_length=0.01`. **Pick one**: a doubled conversion gives 100× scale (common failure, UNVERIFIED in 5.8).
5. Apply scale and rotation before export, or Weighted Normal and Bevel results differ from what you previewed.
6. Discontinuous UVs and hard edges split vertices, which raises vertex counts `[doc]` glTF page.

---

## 8. Verification in Blender before export

**Standard distance test scene** (script it once, reuse for every asset) `[start]`, with Blender names `[doc]`:
- Render engine Cycles, 64-128 samples, denoise on. Resolution 1920×1080.
- Camera: horizontal FOV matching the game camera. Three shots at 40, 80 and 150 m, pitch 35-55° down, plus one 10 m shot only for debugging.
- Light: Sky Texture `Multiple Scattering` (Nishita "Single Scattering" is legacy). Sun Elevation 25-35°, turbidity-free model, so use Air/Aerosols ≈1. "Single and Multiple Scattering skies are very bright by default (hence accurate)… lower the Exposure" `[doc]` M/render/shader_nodes/textures/sky.html. Or a Sun light at Strength **1000 W/m²** (clear sky; cloudy 500, overcast 200) `[doc]` M/render/lights/light_object.html, plus a dim sky HDRI.
- View transform **AgX** (or "Khronos PBR Neutral", which also ships `[doc]` M/render/color_management/color_spaces.html), Look None, `view_settings.exposure` ≈ −3 to −4 stops for physical sun values `[start]`. The exact enum strings are set by the OCIO config: the API lists only 'NONE' statically `[doc]` A/bpy.types.ColorManagedViewSettings.html. So read `bpy.types.ColorManagedViewSettings.bl_rna.properties['view_transform'].enum_items` at runtime.
- A ground plane with the real map's terrain albedo (≈0.13-0.21) and a neighbouring reference object of known albedo (grey card 0.18).
- Output: colour PNG plus a greyscale (luma) copy. Compare side by side with a real reference photo at the same framing.

**Measurable "CG-clean" checks** (all scripted with numpy on baked maps and renders) `[start]`:

| Check | How | Fail threshold `[start]` |
|---|---|---|
| Albedo range | Mean and 5th-95th percentile of the baked albedo (linear) per material ID, against the target table (2.1) | Mean outside range; p95−p5 < 0.04 (flat) |
| Low-frequency variation energy | Downsample albedo to 1 texel ≈ 0.5 m. Std-dev of luminance across the wall | < 3% of mean means a flat wall at distance |
| Edge straightness | For long feature edges (ridge, eaves, wall top), max deviation from the fitted line in world units | < 5 mm means too perfect; > 15 cm means broken |
| Value structure in render | Luma histogram of the 80 m render inside the asset mask | Fewer than ~3 distinct value clusters, or a darkest-to-lightest ratio < 3:1 |
| Mark anchoring | Correlation of the streak mask with known sill positions | Streaks not starting at sources means "sticker" |
| Silhouette complexity | Count of silhouette direction changes over 10 px in the 150 m render vs. the reference photo | Much lower than the reference |
| Normal map energy at mip | Mean angular deviation of the normal map at the mip used at 80 m | ≈ 0 means detail wasted (all sub-pixel) |

---

## 9. Ten highest-leverage scripted steps for the "clean toy" symptom (in order)

1. **Calibrate albedo**: bake Diffuse-Color, clamp means into Epic-style measured ranges, and darken vehicles to ≈0.06-0.12. Pale, low-contrast albedo is the number-one CG tell.
2. **Break straightness at centimetre scale**: seeded Lattice jitter (1-3 cm), ridge sag (3-10 cm), Displace low-frequency wobble (±1 cm), settled openings. Apply before export.
3. **Real-geometry depth where shadows form**: window reveals 10-25 cm, glass 3-6 cm behind the frame, eaves 0.3-0.6 m, sills with drip, vehicle part gaps.
4. **Bevel plus Weighted Normal on every hard edge** (Bevel `limit_method='ANGLE'` 30°, width 1-4 cm, `harden_normals`, `face_strength_mode='AFFECTED'` → WeightedNormal FACE_AREA, `use_face_influence`, `keep_sharp`).
5. **UV1 unique unwrap per asset** (smart_project → average_islands_scale → pack_islands) so macro maps can exist.
6. **Bake the mask kit per asset**: AO (Distance 0.5-2 m), Position (height), convex/concave curvature (Pointiness/Edge Angle), thickness (AO inside). Store in one RGBA Non-Color map.
7. **Bake a macro map at 0.3-10 m**: per-bay value and roughness variation, grid-aligned patch repairs, sun-bleach and per-unit tile/brick variation, with hard edges.
8. **Anchored, directional weathering**: streaks from sill and gutter anchors downward with anisotropic noise; damp band with a sharp tide-mark top at 0.5-1.5 m; dust and mud by height × AO; chips by convex curvature with a hard step.
9. **Roughness break-up as its own map** (0.45-0.9 on vehicles, 0.6-0.95 on masonry; wet and damp zones lower). Specular variation reads at distance when colour detail does not.
10. **Distance test plus numeric gates on every asset** (section 8): renders at 40, 80 and 150 m in AgX with physical sun, a luma view, and albedo, LF-variation and straightness thresholds. Nothing ships on a close-up render.

---

## What I could not verify

- **Polycount wiki** (texel density, trim sheet pages) was unreachable (connection refused). Only the Face weighted normals page came through archive.org. Texel figures come from CryEngine, Maxon and trim-sheet blog sources instead.
- The **Sapling Tree Gen** operator id, property names and current distribution (bundled add-on or Extensions platform in 4.2+/5.x) were not checked. I only read the 4.1 manual.
- The bake `target` enum string for colour attributes (`'VERTEX_COLORS'`?) and the Normal Swizzle string `'NEG_Y'` were not opened.
- The **metallic bake via Emission** workaround and **curvature from the Bevel node** are common practice, not documented recipes.
- Whether the FBX exporter writes **all** UV maps, and how UE 5.8 Interchange imports glTF multiple UVs, vertex colours (sRGB vs linear) and custom `_attributes`. Test with a round-trip asset.
- Behaviour of UE 5.8 with **Convert Scene Unit plus Blender unit scale 0.01** (double-scaling risk), Nanite on skinned or moving vehicle parts, and TAA/TSR stability of 1-px antennas and wires.
- That UE expects **DirectX (green-down) normals** is from community forums, not an Epic doc page I fetched. The *Flip Green Channel* option is named in those posts.
- Relic, CoH3 and other RTS studios published no technical art breakdown I could find. RTS texel and readability numbers here are my own arithmetic `[calc]`, not studio-sourced.
- All `[start]` magnitudes (sag, lean, bevel widths, streak sizes, thresholds) are judgement starting points to tune against photos and the distance test, not measured standards. Rising-damp height (0.5-1.5 m) and the window "mustaching" behaviour are the only weathering geometry backed by sources.
- The Blender manual blocks plain fetchers (HTTP 403). Pages were read with a browser user-agent from the "latest" manual (5.x era), so a few names may differ in 4.x.
