# Art pipeline audit, 2026-12-11 (read-only)

Scope: what the code does today, and what the frames show. Repo `d:/Repos/Contention` at `main` c2f62a1, plus the
uncommitted #705 worktree `d:/Repos/Contention/.claude/worktrees/unreal-705`. **The `D:/Contention/work/705/after` frames come from that
worktree, not from main.** Its light rig (`ContentionLightRig.cpp`), layered master (`setup_material_705.py`) and kit additions
(`building_kit_705.py`) are untracked files and are not on `main`. "WT:" below marks a path in that worktree.
Unmarked `tools/...` and `Source/...` paths are on main.

---

## 1. Light, sky, fog, exposure, tone mapping, post

**Main (what the battle map is built with)**
- `tools/unreal/level_rig.py:15-31` (OVERCAST): sun **1.0 lux**, pitch -40, source angle 60°, shadow amount 0.4, colour (1, .95, .92).
  Sky light intensity 2.6, real-time capture (`:140`). Height fog density 0.008, falloff 0.15, start 20 m, volumetric fog on,
  extinction 0.6 (`:144-148`). Volumetric cloud 1.2 km base, 4 km thick. Grade: saturation 0.82, contrast 1.04, gain
  (.97, .99, 1.03), vignette 0.3, bloom 0.15, grain 0.
- `tools/unreal/setup_battle_map.py:95-99` overrides this for the battle map: fog 0.0035, start 40 m, exposure bias -0.3, contrast 1.12.
- **Exposure is automatic.** `level_rules.py:49-56` returns `histogram` unless `exposure_fixed` is in the table, and no table
  sets it. `level_rig.py:171-175` writes AEM_HISTOGRAM with min -4 / max 16 EV, so in practice it is unclamped.
- Lumen GI and reflections are set on the post volume (`level_rig.py:183-184`) and in config
  (`Config/DefaultEngine.ini:13-14`). Also in config: VSM on (`:11`), mesh distance fields on (`:15`), extended luminance range
  on (`:16`), VSM directional SMRT rays cut to 4 (`:23`), TSR history 100% (`:22`).
- Not set anywhere in config: the AA method (the engine default applies, presumably TSR, not verified), hardware ray tracing,
  virtual textures or RVT, contact shadows, and any Lumen quality or scene-detail setting on main.
  There is no tonemapper or film setting except `film_toe`, which is optional and unused.
- Low-sun preset, `Source/Contention/Private/ContentionLookPreset.cpp:46-47`: sun **8 lux**, 35°, 0.5° source; sky 3.0 tinted
  (190, 212, 255). The struct carries `FogDensity 0.011` and a warm fog colour, but the command body (`:102-109`) never applies
  fog. **The comment at `:43-45` claims denser warm haze that the code does not produce.** The preset also leaves exposure on
  histogram.

**WT #705 rig (used for the after frames)**
- WT `ContentionLightRig.cpp:45-57`. Overcast: sun 1,500 lux, -45°, source 10°, sky light 8. Sky light tint (1, 0.60, 0.33),
  an orange tint added to cancel a blue capture. SkyAtmosphere sky-luminance factor **45**. Fixed EV100 12.3.
  Low sun: 55,000 lux, -16°, 0.55°, sky 3, EV100 12.0.
- Both rigs force neutral film (saturation, contrast and gain 1, bloom 0.1, vignette 0; `:216-222`). They set Lumen scene
  detail, quality and final gather to 1, view distance 400 m, trace distance 150 m (`:224-231`).
- Exposure is pinned as histogram with min = max (`:132-139`).
- Grey cards were measured (`D:/Contention/work/705/meter.txt`): overcast open/blocked ratio **1.48**, low sun **3.04**. This is the
  first light measurement in the project.
- The overcast values are not physical: a 1,500 lux sun, 45× sky luminance and an orange-tinted sky light were tuned until the
  card ratio fit. The skill's `references/unreal.md:9-15` asks for 10-20k lux behind overcast and EV 12-13.

**Seen in the frames**
- 150 m frames are low in contrast and dark-mid. `s705_01_village_150_overcast.png` luma p5/p50/p95 is 41/81/113; the
  10-point anchor photo is 77/131/216.
- Overcast reads as flat light with no sky gradient. Low sun gives long hard shadows with blue-grey shadow fill
  (`s705_08`, `ba_07`).
- At 150 m and -52° no horizon is in frame, so aerial perspective barely acts. In the church oblique, `s705_12`, the distance
  shows only a thin, even haze band before a flat horizon.

## 2. Ground

- **Representation.** No Landscape. `ContentionMapView.cpp:225-228` builds a `UProceduralMeshComponent` per 64×64-cell chunk
  from the sim grid. Cells are 2 m (`simcore/include/simcore/grid.h:28`): 512×512 cells, 64 chunks plus a skirt, 658,952 tris
  (log `D:/Contention/work/705/after/s705.log`).
- **Relief.** Relief is the sim's height plus 0.34×(45 m noise) + 0.16×(13 m noise), at most about 0.5 m
  (`ContentionTerrainMesh.cpp:123-126`). It is zeroed on road, urban and water cells (`:128-133`), so villages and roads are
  dead flat. There is no micro-relief (ruts, kerbs, ditches) in the geometry.
- **Material `M_Terrain`** (`setup_battle_map.py:229-517`):
  - 15 layers, each one ambientCG 2K JPG set (`:143-152`), world-aligned at 2-6 m tiles (`:46-75`), tinted by constant multipliers.
  - Two-scale sampling: near and far = tile × 5.3, averaged 50/50 (`:373-375`).
  - Weights come from vertex colour and UV0-UV3 written per 2 m vertex (`:271-287`), plus a baked 2048² ground mask at 0.5 m
    per texel (log; `ContentionGroundMask`). Height blend uses the colour's luma as height (`:425-451`).
  - Macro variation: brightness 0.78-1.12 from a 31 m sample, a hue field from a 97 m sample of one CC0 height map
    (`:467-480`), and a per-field tint (`:470-471`).
  - Crop rows are sine stripes (`:391-404`). Puddles come from a threshold on a 9 m mask (`:453-463`).
  - Specular is a constant 0.35 (`:512`). Relief is normal map only, with no displacement or POM.
  - **No runtime virtual texture.** Nothing writes to or blends with the ground: buildings, walls and props simply intersect it.
- **Roads** are a terrain layer weight at 2 m vertex resolution with a noise-ragged edge (`:314-318`). They have no geometry
  (no camber, no kerb height). 151 kerb stones are instanced separately (log). In `s705_08`, the road is a flat grey band
  with straight hard edges and kerbs drawn as thin white lines.
- **Grass and clutter.** HISM, no shadows, no collision (`ContentionMapView.cpp:863-872`).
  - `grass_rough`: 0.90 clumps per m² at 100% cover, 3 mesh variants, scale 0.9-1.5, fade from **110 m**, gone at **170 m**
    (`ContentionCover.cpp:27-28`).
  - Each clump is about 30 two-sided blades of 0.15-0.45 m (`dressing_meshes.py:703`). 682,739 grass clumps on the map (log).
  - **At the 150 m camera (about 190 m slant at -52°) every clump is culled**, so the 150 m ground is the flat texture alone.
  - At 40 m the clumps read as separate tufts on a smooth lawn (`s705_04`, `s705_12`), not as a continuous sward.
- **Not drawn**, per the log: `grass_verge`, `leaf_litter`, `pavement`, `kerb` (as an item), `garden_plot`, `woodpile`, `bench`,
  `garden_shed`, `washing_line`, `track_dirt`, `mud_yard` and about 60 more. Four props are missing meshes and draw as grey
  boxes. The plain brown box beside house 2 in `s705_04` appears to be one of these.
- **Horizon.** A skirt ring runs to 6 km (`ContentionTerrainMesh.h:24`). It continues the paint, with low hills far out. In
  `s705_12` it reads as empty flat field to a straight horizon, with no tree lines, settlements or layered distance.

## 3. Building materials

**Main: `M_Building`** (`setup_buildings_r20.py:145-353`)
- Inputs: shared BC/N/ORM on UV0, a per-building `Ageing` and `Ageing2` on UV1, and a world-XY weathering tile on roofs.
- Base colour = set BC × vertex colour (a per-building façade tint, `buildings.py:44-73`) × repair tint.
- Opaque glass is the same master with `GlassMix = 1` and a hash per window.
- **One material instance per building per set** (`:355-369`, `MI_B_<id>_<set>`). There is no per-instance custom data
  anywhere in `Source/`.
- **No decals on intact buildings.** `ContentionDecals.cpp` places only ground decals (crater, scorch, ruts, plot, mud), and
  `ContentionMapView.cpp:671-709` places only ruin decals.

**Texture sets**
- Run 20 (`D:/Contention/work/assets-r20-map01-buildings/source/textures.py`):
  - **512²** for LimeRender, CastMineral, TimberBoard, PaintedJoinery, ProfileSheet and Glazing; **1024²** for ClayTile and
    FiredBrick. Each set repeats every 0.68-1.8 m (`:23-32`).
  - Colour is "normalized": `target + (rgb - mean) * strength` (`:57-59`). The strength for lime is **0.22**, which keeps 22%
    of the source's variance (`:125-133`).
  - Roughness for lime is compressed to 0.77 ± 0.06 (`:137-139`).
  - AO is derived from height and packed in ORM.R (`:210`). Normal is derived from height at 18-34 mm depth.
  - ProfileSheet metallic is **0.56** (`:156`).
- Run 21 (WT #705 only; `D:/Contention/work/assets-r21-materials/build_sets.py`): 2048² sets over 4 m = 512 px/m (`:471`).
  - Built from Gaussian random fields plus source photos (`lime()` `:137-190`). Lime relief range is 5 mm.
  - **Broad luminance is removed at 0.49 m** (`:449-452`), so no variation wider than about half a metre survives in base colour.
  - Lime BC luma p5/p95 is 174/197, roughness p5/p95 0.62/0.81 (`D:/Contention/work/705/source_sets.txt`).

**Weathering**
- `tools/unreal/building_age.py` bakes masks into the run's UV1 atlas: a 6×4 grid of **340×508 px** cells, one per wall or
  roof face (`model.py:117-126`). A 12 m wall therefore gets about 28 px/m horizontally.
- **The window streak term is the full width of the window** (`building_age.py:317-322`: `body = smooth(w/2+.25, w/2-.05, dt)`
  decaying 1.5-4 m), plus a reveal darkening of the same width.
  - This is the cause of the grey rectangular panels under every window in `crop_house_window_after.jpg` and `rake_sheet.jpg`.
- Eave streaks are 1-D noise columns across the whole wall (`:299-303`). They read as evenly spaced vertical bars.
- Repairs are axis-aligned rectangles (`:371-375`).
- Roof weathering (`building_weather.py`) is, in its own words, "made from noise only" (`:11`): periodic value-noise fBm.

**WT #705 `M_BuildingL`** (WT `setup_material_705.py`)
- Adds render over brick, height-blended: coat loss reveals FiredBrick.
- Wear drives colour, roughness and normal; a damp splash band at 0.9 m.
- Macro variation is **±8%** at 11 m and 3.4 m (`:49`, `:272-279`), sampled from the noise weathering tile.
- Nanite tessellation displacement of at most **25 mm** (`:43-44`), which cannot be seen at 40-150 m.
- A detail normal at 6.1× tile, 35% strength.
- Glass is opaque with a per-pane id from vertex colour.

**Seen in the frames**
- Walls read as one flat pastel per house: mint, salmon, white (`s705_01`, `s705_04`). The tint is constant per building and
  the set's own variance is about 10% of the value.
- Large-scale tonal change on walls comes only from the dirt masks, so it shows as bars and rectangles.
- Roofs are uniform salmon-red with a visible regular tile print (`s705_04`, `rake_04`).
- Glass is uniformly dark blue-black, with no sky reflection visible at 40 m.
- In the 705 pairs, before and after differ mainly in light. The material change is barely visible at 150 m.

## 4. Building geometry (Blender-side generator, run 20)

`D:/Contention/work/assets-r20-map01-buildings/source/` (`buildings.py`, 1,176 lines; `model.py`; `glb.py`). The meshes are written
straight to glTF by a custom writer, not by the Blender exporter.

- **No bevels.** Every solid is a `prism` or `block` from raw faces (`model.py:240-266`).
- **Flat normals per triangle** (`glb.py:21-22`): no smoothing, no weighted normals. Vertices are split per face.
- **Perfectly straight and planar.** Walls are offset polygons from the map footprint and roofs are exact planes
  (`buildings.py:961-976`). There is no sag, lean, out-of-plumb or edge irregularity anywhere.
- **Window reveals.** Frame inset 0.176 m, frame depth 0.075 m (`buildings.py:738`). The #705 PR measured glass **29 cm** behind
  the face and sills projecting 12 cm. Reveal depth is adequate; the reveal's inner faces use the wall material.
- **Roof** (`:961-1176`):
  - A 10 cm slab (`ROOF_DEPTH .10`, `:25`) with a flat textured top.
  - **Modelled tiles only on the eave row(s) and verges** (`build_tiles` `:1071-1080` skips every other tile). The field is
    a flat plane with a tile texture.
  - Ridge caps are modelled (`:1097-1139`). Gutters, downpipes and brackets are modelled on LOD0 (`:890-953`). The chimney has a
    pot and flashing (`:1142-1176`). Soffit and rafter tails come from `build_eave` (`:1026-1058`), with a fascia drop of 0.15 m.
- **Plinth.** 0.35 m (`PLINTH`, `:21`). WT #705 adds a 4 cm proud plinth and lintels as boxes.
- **Interior.** Dim room boxes and curtain quads behind the glass (`build_rooms` `:858-887`).
- **LODs.** lod0, lod1, lod2 and `_far`, authored separately. In Unreal, LOD0 is Nanite (`setup_buildings_r20.py:426-428`),
  so LOD1-2 are only the fallback.
- **UVs.** UV0 is dominant-axis world projection in metres (`model.py:225-229`). UV1 is the ageing atlas.
- **Vertex colour** is a flat per-face tint (`glb.py:25`). There is no edge-wear, damp or moss vertex data, which contradicts
  `references/blender.md:69`.
- **Exported:** POSITION, NORMAL, TEXCOORD_0/1 and COLOR_0. No tangents (Unreal generates MikkTSpace) and no collision.

## 5. Vehicles and soldiers

**Vehicles** (`D:/Contention/work/assets-r13-army/source/materials.py`)
- All paint, wear and camo are numpy noise: bicubic-upscaled random grids (`:30-34`).
- EDP camo is **nearest-neighbour** 22×17 and 11×9 grids (`:128`), which gives blocky pixel camo.
- Roughness is 0.63 + chalk × 0.16 + dirt × 0.08 - oil × 0.23 (`:65`).
- **Metallic on paint is 0.02 + chip × 0.30** (`:49`, `:66`): fractional metal, against the skill's "0 or 1".
- A 24% lerp toward pale `#aaa28b` "chalk" is applied over everything (`:56-57`).
- Atlases are 2048², shared by 4 vehicles and 2 states. Atlas luma p50 is 86, and the normal map is nearly flat (mean
  z = 254).
- In Unreal (`setup_vehicles_r13.py:158-201`): BC × vertex colour^2.2, plus N and ORM. Nanite is off (`:253-255`).
- Meshes have small chamfers (`mesh.py:213-227`, bevel 8-34 mm), but faceted hull planes are visible in `lineup_02`.

**Soldiers** (`setup_units.py`)
- Kit base colour is **multiplied by 2.0** (`KIT_BRIGHTNESS`, `:372-383`) to make up for the engine/Blender display difference.
- Face roughness is a constant 0.55 (`:368`).
- An **unlit, translucent side-colour overlay** fades in from 40 m to 110 m. It is 50% body opacity plus a 50% top cap and
  fresnel, emissive and divided by eye adaptation (`:180-238`).

**Why they look pale and flat in `D:/Contention/work/659/b20`** (inferred, partly measured)
- The frames are shot on the look-dev pad. Its albedo is 0.10 (`setup_lookdev_map.py:32-34`) under **histogram auto exposure**:
  the comment there says "the exposure is automatic, so the ground sets how bright a model on it is shown".
- The pad renders at sRGB about 125, where 0.10 albedo at correct exposure would be about 89, so the frame is lifted.
- The APC hull samples at about 155/146/124.
- The camo is low-contrast noise with a chalk lift, fractional metallic, and almost no normal relief, so shading carries no form.
- The green soldiers in `lineup_02` show the unlit side-tint overlay, which replaces lit shading with flat colour.

## 6. Vegetation

- Trees come from `tools/art/vegetation/bare_tree.py` (155 lines, recursive branch cylinders) and `dressing_meshes.py:115-171`.
  Pines have "needle masses" made of noise-displaced ellipsoid blobs (`blob`, `:82-95`).
- The map's mood is winter: deciduous trees are bare (`data/maps/greybox_01/dressing.json:13`).
- Counts (log): 135 sim trees, 589 street trees, 4,265 understorey shrubs, 1,123 hedge cells; 864 birch, 567 hornbeam, 504 oak
  and 1,468 pine in the woods.
- **Hedges** are lumpy displaced ellipsoids per 2 m cell (`:208-240`). Their colour lerps between two dark constants
  (hawthorn 0.014-0.06 linear).
- **Shading** (`setup_dressing.py:265-333`): default lit, opaque. Colour = lerp(dark, light) by a CC0 *ground* texture's
  roughness channel, world-projected. **Constant roughness, no normal, no two-sided foliage or subsurface model, no wind.**
- Grass cover is masked and two-sided (`:336-341`).
- **Third-party meshes are present:** the power pole, lamp, barrel, tyre, bin, utility box and one covered car are Poly Haven
  models (`dressing_meshes.py:7-8`, `:616-638`).
- Seen: at 150 m, bare trees are thin grey scribbles that add no mass. Hedges are dark smooth sausages.
  The concept target `town_edge_sun.png` has dense autumn canopy everywhere.

## 7. The skill (`.claude/skills/photoreal-art/`)

**Concrete and checkable**
- Dimensions within 5%. Albedo 30-240.
- Texel density 512 px/m ±25%.
- Roughness p5/p95 spread ≥ 0.08, and the roughness band table (`material-light.md:27-37`).
- Luma correlation between sets < 0.3. Base colour/AO correlation < 0.5.
- Grey-card ratios 1.1-1.5 and 2.5-4. Fixed camera heights and pitches. Metallic 0/1.
- Reveal 10-25 cm, sills 3-5 cm.
- Judge calibration on three named rejected sheets.

**Vague**
- "Macro variation at 3-12 m": no amplitude is given, and ±8% passes.
- "Structure at three scales": no measure.
- "Every stain has a cause". "No readable repeat" (no metric). "Toy-like saturation". "Atmospheric depth at 150 m".
- Village density: no objects per hectare and no canopy cover %.
- The layout tripwire is explicitly "by eye, no script yet" (`SKILL.md:50`).

**Contradicted by the code**
- `unreal.md:9-15` fixed EV and 10-20k / 100k lux: main uses histogram exposure, a 1 lux overcast sun and an 8 lux low sun.
- `unreal.md:12` "Stay on Landscape": the ground is a procedural mesh. `unreal.md:14` RVT: none.
- `unreal.md:16` "no per-building material instances": `setup_buildings_r20.py:355`.
- `unreal.md:17` "1-3 decals per building; vertex-colour edge wear": none.
- `unreal.md:8` Nanite Foliage for trees: plain ISM meshes.
- `SKILL.md:94` and `blender.md:4` "bevel every hard edge": no bevels on buildings, flat normals.
- `SKILL.md:101` and `material-light.md:44` "no procedural noise as colour or relief": `building_weather.py:11`, the r21
  Gaussian fields, the vehicle materials and the terrain sine rows.
- `material-light.md:39` metallic 0/1: vehicle paint at 0.02-0.32; ProfileSheet at 0.56.
- `SKILL.md:126` "meshes always self-built": Poly Haven props.
- `blender.md:16` vertex RGBA wear: unused.
- `material-light.md:4` "Overcast casts no hard directional shadow" is honoured only by the WT rig; main overcast is a 60° source.

**Absent entirely**
- Exposure and tone-mapping pipeline parity between Blender (AgX) and Unreal; it is handled ad hoc by the ×2 kit gain.
- Anti-aliasing, resolution, sharpening, mip bias and texture streaming at 150 m.
- Contact shadows, short-range AO and shadow softness settings.
- Foliage shading (two-sided, subsurface, translucency) and wind.
- The ground-to-object interface: RVT blending, foundation dirt, grass against walls, ruts at gates.
- Road geometry (camber, edges, verges as relief).
- Object density targets per hectare, and canopy cover.
- Season consistency with the accepted target: the target is autumn foliage, the map is winter bare.
- Terrain micro-relief.
- Sky content and the distant backdrop (tree lines, settlements) as a deliverable.
- Camera lens, FOV and depth-of-field cues.
- Per-building colour palette and history at street scale beyond "vary colour".
- Any use of real-world scanned or measured data for colour calibration (colour chart in frame).
- Profiling of what dominates the 150 m image: the skill orders work by asset, not by screen area.

## 8. Process

- Look shots use fixed cameras (`run_705_shots.ps1`, `run_village_look_shots.ps1`): the same views, before and after, in one
  launch. The #705 pairs are **before vs after of our own frames**. No photo is in any 705 pair, and `pr.md` "what still gives
  it away" is still `FILL`.
- `grade_compare.py` compares luma and saturation bands against a **Codex-generated** street image. Its docstring says the two
  frames "never show the same things" (`:11-13`).
- The house-bench judge scores against anchors. The 10-point anchor `score10_photo.jpg` is a sunny spring drone view of a
  different village, from a low oblique, in a different season and light (`BENCH.md` "comparable house at comparable view").
- `D:/Contention/work/art-process/bars/` is **empty**: no PO-accepted bar exists.
- **No comparison anywhere is same subject, same camera and same light as a reference.** The only calibrated measurement is
  the #705 grey-card ratio.

## 9. Top 15 shortfalls, ranked by cost to realism at 40-150 m

1. Ground cover is culled entirely at 110-170 m (`ContentionCover.cpp:28`), so the 150 m view is a flat tiled texture with no
   relief, sward or clutter. *Confirmed in code.*
2. Main uses histogram auto exposure, with a 1 lux overcast and 8 lux low-sun sun (`level_rig.py:18,29`; `level_rules.py:49-56`;
   `ContentionLookPreset.cpp:46`). Every value and colour judgement floats with frame content; the #705 fix is uncommitted and
   non-physical (sky luminance ×45, orange sky tint). *Confirmed in code.*
3. Building base colour is a constant per-house tint over sets whose variance was cut to about 22% (`textures.py:57-59,125-133`).
   In r21, all variation above 0.5 m is subtracted (`build_sets.py:449-452`) and only ±8% macro is restored (WT
   `setup_material_705.py:49`). Walls read as flat pastel. *Confirmed in code.*
4. Village density and season are far from the target: winter bare trees (`dressing.json:13`), large empty lawns, 13 buildings
   in 1 km². About 60 dressing items are logged "not drawn yet", and the target has dense autumn canopy. *Confirmed in code and log.*
5. No geometry irregularity on buildings: no bevels, flat per-face normals, perfectly planar walls and roofs
   (`model.py:240-266`, `glb.py:22`). This is the "model railway" read. *Confirmed in code.*
6. Wear masks draw window-wide rectangles and evenly spaced vertical bars (`building_age.py:299-303,317-322,371-375`) at about
   28 px/m (`model.py:117-126`). Wear reads as stencil, not weathering. *Confirmed in code and frames.*
7. The roof field is a flat 10 cm slab with a tile texture; tiles are modelled only at the eaves and verges
   (`buildings.py:25,1071-1080`). Roofs read as printed planes at 40 m. *Confirmed in code.*
8. The ground is a procedural mesh on a 2 m grid with no RVT, and is flattened under roads and villages
   (`ContentionTerrainMesh.cpp:128-133`). Buildings, walls and props intersect it with no blend, and roads have no relief.
   *Confirmed in code.*
9. Vegetation uses an opaque default-lit material with constant roughness, no normal and no foliage shading
   (`setup_dressing.py:265-333`). Hedges are noise blobs and trees are bare cylinders. *Confirmed in code.*
10. The distance is empty: the skirt to 6 km shows flat field, and the low-sun fog values are never applied
    (`ContentionLookPreset.cpp:102-109`). The oblique and horizon views show no depth layering. *Confirmed in code; visual inferred from frames.*
11. Nothing is judged against a same-subject, same-camera, same-light photo. The bars folder is empty, and the pairs are
    before/after (`D:/Contention/work/705/pairs`). The loop cannot measure the gap it is trying to close. *Confirmed.*
12. Building weathering, r21 relief, terrain rows and vehicle paint are all procedural noise (`building_weather.py:11`,
    `build_sets.py:137-190`, `materials.py:30-66`), against the skill's own rule. The surfaces lack the specific structure of
    real materials. *Confirmed in code.*
13. Vehicles and soldiers: fractional metallic paint, a chalk lift, near-flat normals and blocky nearest-neighbour camo
    (`materials.py:49,56,66,128`). Soldiers get ×2 albedo and an unlit translucent side tint from 40 m (`setup_units.py:372-383,180-238`).
    *Confirmed in code; paleness inferred from frames.*
14. Glass is opaque and dark with almost no visible reflection at 40 m (`setup_buildings_r20.py:316-344`; WT `M_BuildingGlass`).
    Windows read as black holes. *Inferred from frames.*
15. Third-party Poly Haven meshes are in the dressing (`dressing_meshes.py:7,616`); several dressing props are grey placeholder
    boxes (log). Both break the skill's own-work rule and the layout rule. *Confirmed in code and log.*
