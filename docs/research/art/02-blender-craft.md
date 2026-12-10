# 02 — Blender craft for realistic RTS assets (research, 2026-12-10)

Goal: give an AI agent working in headless Blender (bpy) the professional rules that separate "boxy, flat, clean,
no scale" from a realistic modern-era European environment seen from 40-150 m at 45-60 degrees, and sometimes close.

Status labels: **[src]** the number comes from the linked source. **[derived]** worked out here from sourced numbers
(shown). **[craft default]** common practice that I could not tie to a primary source; check it against photo reference.

---

## 1. Real-world scale and proportions

Work in metres in Blender (1 BU = 1 m). Every asset is checked against a 1.80 m human figure (see section 9).

**Doors**
- Germany (DIN 18101, 1985 sizes): leaf **860 x 1985 mm**, nominal opening **885 x 2005 mm**. Other leaf widths: 610, 735, 985 mm. **[src]** https://www.westag.de/en/doors-frames/end-consumers-diy-store/tips-and-information/guides/about-doors-and-door-frames/ and https://www.novoferm.com/fileadmin/novoferm_group/Images/PDF/Novoferm_Broschuere_Innentueren_Zargen_GB_KV2.pdf
- UK: internal **762 x 1981 mm** (35 mm thick). External **838 x 1981** or **813 x 2032 mm** (44 mm thick). **[src]** https://www.designingbuildings.co.uk/wiki/Door_size
- Malta national standard: minimum **2.1 m** aperture height. **[src]** https://bca.gov.mt/wp-content/uploads/2025/02/Technical-Document-Standardisation-of-Apertures-for-Buildings-in-Malta.pdf
- Rule: leaf height 1.98-2.03 m, frame/opening ~2.0-2.1 m. Entrance doors on older town houses are often taller, with a transom light above, so the head can reach 2.4-2.8 m. **[craft default]**

**Storey heights**
- Residential floor-to-floor about **3.1 m**; commercial about **3.9 m**. **[src]** https://en.wikipedia.org/wiki/Storey
- Storey heights usually run **3-4.5 m**, depending on room type. **[src]** https://www.designingbuildings.co.uk/wiki/Storey
- German minimum clear room height is **2.40 m** (Hessen; **2.20 m** in basements and attics). **[src]** https://bau.de/forum/neubau/11569.php (forum quoting the state building code)
- Defaults for our kit: post-war residential floor-to-floor **2.8-3.0 m**; pre-1914 town houses **3.3-3.8 m**; shop ground floor **3.5-4.5 m**; plinth 0.3-0.8 m above grade. **[craft default]** The ground floor of a town house should be visibly taller than the floors above.

**Masonry**
- UK brick **215 x 102.5 x 65 mm** with 10 mm joints (coordinating size 225 x 112.5 x 75). **[src]** https://www.designingbuildings.co.uk/wiki/Brick_sizes
- Continental "octametric" grid: base unit **12.5 cm** (1/8 m), DIN 4172. A 24 cm brick plus 1 cm joint gives the 25 cm grid. **[src]** https://de.wikipedia.org/wiki/Baurichtmaß
- **[derived]** The common German NF brick (240 x 115 x 71 mm) gives 3 courses per 25 cm, so each course is about 83 mm. Brick texture tiles must therefore repeat in whole courses: 0.25 m holds exactly 3 courses. The NF size is cited widely but was not confirmed by the search above.

**Roofs (Central Europe)**
- German gable roofs are typically **35-45 degrees** (some sources say 38-45). Snow regions go flatter, from about 20 degrees; rainy regions go steeper. **[src]** https://www.hausjournal.net/dachneigung-satteldach
- North Germany often has **60-degree** roofs with short overhangs; the south is mostly about **30 degrees**. A pitch near 60 degrees is called "altfränkisch"; above 62 degrees, "altdeutsch" or "gotisch". **[src]** https://www.baunetzwissen.de/bauen-im-bestand/fachwissen/dach-konstruktion/historische-dachformen-3473659
- UK guidance treats **35 degrees** as the usual minimum for slate and clay. **[src]** https://www.homebuilding.co.uk/advice/roof-pitch
- Rule: a roof at 20-30 degrees on a German village house reads as "American suburb". Default 40-50 degrees, 0.3-0.6 m eave overhang, 0.15-0.3 m verge overhang, visible fascia and gutter. **[craft default]**

**Windows** (no primary source found, so verify against photos)
- Sill 0.85-0.95 m above floor; window head level with door heads (~2.0-2.2 m); residential openings 0.9-1.3 m wide and 1.2-1.5 m tall. Pre-war European windows are vertical (about 1:1.5-1:2) and set **10-25 cm back** from the façade plane, with a sill projecting 3-5 cm. **[craft default]** That recess is the main thing that makes a façade read as heavy masonry rather than a decal.
- Reference method: in a straight-on photo, count brick courses or measure against the door (about 2.0 m) to get every other dimension. Megascans-style scans always record a known scale. **[craft default]**

---

## 2. Modular kits, grids, pivots

- Grid size is the foundation of a kit. Bethesda used **512 x 512 x 512** units and narrower 256 x 256 x 768/1024; **128 units ~ 2 m**. Sub-kits must use the same grid or a power-of-two fraction of it (256 matches 512; 384 does not). Use large snaps. **[src]** https://www.slideshare.net/JoelBurgess/gdc2013-kit-buildingfinal
- Pivot: **bottom-centre** by default. Exceptions follow use: hinge pivot for pipes, platform-bottom for platforms, edge for alcoves. Name with a `_01` suffix so variants can follow. **[src]** (same slides)
- Unreal: "create your meshes at the origin, with the origin generally being located at one corner of the mesh"; the pivot is always the export origin. **[src]** https://dev.epicgames.com/documentation/en-us/unreal-engine/fbx-static-mesh-pipeline-in-unreal-engine
- Decide tiling rules first (all axes, horizontal only, or one direction). "Equilateral kits are very versatile but will tend to look the most repetitive." Lock pivot, footprint and transition sizes before levels use them; late changes break "hundreds or thousands of layouts". Use one door/window portal standard across all kits. Avoid patch pieces. **[src]** https://80.lv/articles/building-huge-open-worlds-modularity-kits-art-fatigue
- Abolish copy-paste; encourage mix and match; separate setting from inhabitants. **[src]** Burgess slides.
- Example kit (UE5 chapel): 12 wall, 5 roof, 5 loose roof-plank, 3 fence, 3 façade and 3 beam pieces, plus chimney, pillars, door and stairs. Damaged variants were built into the modules; decals hid the seams. **[src]** https://80.lv/articles/building-a-modular-snowy-church-environment-in-unreal-engine-5
- Brick-building system (Soviet-era VR): split each façade into **left/right** modules so the texture is never mirrored. Use **wraparound corner strips about 40 cm** along both walls, cut per brick course. Collapse 11-18-actor windows into single meshes (3 closed variants per type), which took a façade from 550-900 actors to <80. Use at most **4 material layers**, with per-instance colour and dirt through Custom Primitive Data. **[src]** https://80.lv/articles/breakdown-designing-large-scale-soviet-era-architectural-system-for-vr-game/
- Recommended for us **[derived from the above]**: a 0.25 m snap (octametric, so it matches bricks) inside a façade **bay width of 2.5-3.5 m** (one window per bay), storey modules of 3.0 m (residential) and 4.0 m (shop ground floor), corner pieces separate, and pivot at bottom-left-front of each module so bays chain along +X.

---

## 3. Trim sheets, tileables, decals, vertex blending, texel density

- A trim sheet is strips of texture in one bitmap; the mesh is fitted to the texture, the reverse of normal UV work. **[src]** https://polycount.com/discussions/tagged/trim-sheet
- Frozenbyte rules: environment density **200 px/m** (1k texture = 5 m, 2k = 10 m). Each trim strip tiles in at least one direction. Keep strip segments divisible by 10. Pseudo-decals use **alpha test, not alpha blend**. Unique (non-tiling) models get their own texture rather than space in the atlas. Trim edges baked flat, with a normal of (128,128,255) at the blend edge. **[src]** https://wiki.frozenbyte.com/index.php/3D_Asset_Workflow:_Tile_Textures_and_Trimsheets
- Insomniac's "ultimate trim": a standard atlas of trims at different widths (thin at top, thick below, end pieces at the bottom). The same model takes brick, wood, metal or concrete materials. Bevels are standardised like bricks and never stretched. **[src]** https://www.blog.radiator.debacle.us/2017/07/bevels-in-video-games.html
- Keep trim-sheet UV islands within **±25%** of the scene's target density. **[src]** https://www.beyondextent.com/deep-dives/deepdive-texeldensity
- Density by camera: first person highest, top-down lowest. Set it by the closest playable camera distance, not by object size. Typical figures: **1024 px/m** (10.24 px/cm) for current-gen first/third person (the chapel used exactly this), 256-512 px/m for environment and architecture. **[src]** Beyond Extent, above; https://80.lv/articles/building-a-modular-snowy-church-environment-in-unreal-engine-5
- **[derived] What a pixel covers on our camera.** Pixel size at distance d = 2·d·tan(vFOV/2) / vertical pixels. With UE's default 90-degree horizontal FOV at 16:9 (vFOV ≈ 58.7 degrees) at 1080p:
  - 150 m: ~15.6 cm/px; 100 m: ~10.4 cm/px; 40 m: ~4.2 cm/px; 10 m: ~1.0 cm/px; 3 m: ~0.3 cm/px.
  - A narrower 30-degree vFOV halves these; 4K halves them again.
  - So the strategic camera needs only ~10-50 px/m. Close zoom (3-10 m) needs ~100-330 px/m. **Target 512 px/m for buildings and 1024 px/m for hero props.** That leaves headroom for close zoom while keeping texture memory sane. Avoid going under 256 px/m.
  - At 100 m any feature **under ~10 cm is sub-pixel**. Shape must therefore come from metre-scale geometry: recesses, overhangs, roofs, chimneys. Value contrast does the rest. Fine detail only shows as averaged colour and roughness.
- Vertex-colour blending: paint RGBA channels at polygon intersections to blend a second material (moss, damp, plaster loss) with a **height-blend** material whose contrast is a parameter. This is the main repetition breaker. **[src]** https://80.lv/articles/england-world-war-2-modularity-and-storytelling-in-environment-art
- **UE5 caveat:** Nanite meshes do **not** support in-editor vertex *painting*, but colours authored in the DCC and imported still work. So bake the vertex colours in Blender. For per-instance variation use Custom Primitive Data, virtual textures or decals. **[src]** https://dev.epicgames.com/documentation/unreal-engine/paint-vertex-colors-tool-in-unreal-engine and https://forums.unrealengine.com/t/vertex-color-and-nanite-geometry/2001330
- Distance repetition: repeat a few decals with varied tint, scale, rotation and blend. Lay a level-wide macro diffuse/normal over tiling surfaces. **[src]** https://80.lv/articles/environment-building-for-world-of-tanks/

---

## 4. Edges, bevels, normals, silhouette

- "Even the sharpest edge in real life has a slight bevel", and under PBR, fresnel makes edges catch light. Bevels are a main cue for solidity and craftsmanship. **[src]** https://www.blog.radiator.debacle.us/2017/07/bevels-in-video-games.html
- Keep bevel width **constant in world units** across a kit, and apply scale before bevelling: non-uniform scale gives stretched bevels. **[src]** https://novedge.com/blogs/design-news/cinema-4d-tip-beveling-best-practices-for-realistic-hard-surface-modeling ; https://morphic.com/3d-glossary/bevel
- Blender Weighted Normal modifier: **Face Area** mode, with **Keep Sharp** on. **Face Influence** reads face strength from the Bevel modifier's *Set Strength*. This gives mid-poly bevel shading without a baked normal map. **[src]** https://docs.blender.org/manual/en/4.2/modeling/modifiers/normals/weighted_normal.html
- Blender 4.1+: `use_auto_smooth` and `auto_smooth_angle` are **removed**. Use the "Smooth by Angle" modifier/node group (operator `object.shade_smooth_by_angle`, or `object.shade_auto_smooth`). Custom normals are always used when present. Old scripts crash on `mesh.use_auto_smooth`. **[src]** https://developer.blender.org/docs/release_notes/4.1/modeling/ ; https://github.com/lasa01/Plumber/issues/184
- **[craft default]** Bevel sizes for architecture: masonry and plaster corners 1-3 cm (2 segments), window reveals and sills 1-2 cm, timber beams 0.5-1.5 cm, metal sheets 2-5 mm. At strategic zoom these are sub-pixel ([derived] above), so they act only as a soft specular line. That is still worth it, because sharp 90-degree CG edges alias and read as "plastic".
- Silhouette: work **big to small**. Make the main massing first, then the subnets that break the silhouette. Bend and lattice the roof, shrink and stretch it, and give windows a slight random rotation. **[src]** https://80.lv/articles/learn-how-to-make-procedural-building-generator-in-houdini/
- Check silhouette during blockout. The chapel's main reads were tower, roofline and lit entrance. Damage is **geometry** (bent planks, offset boards, a construction layer behind holes), not texture alone. **[src]** https://80.lv/articles/building-a-modular-snowy-church-environment-in-unreal-engine-5
- **What reads at 100 m [derived + craft]:** roof shape and colour, ridge and eave lines, chimneys, dormers, window *rhythm* (dark recesses), the base/plinth band, the top cornice, drainpipes only as a vertical line, and ground-contact darkening. A roof never lies perfectly flat: add sag, ridge tiles and uneven eaves. Nothing else survives.

---

## 5. PBR correctness, variation, wear

- Dielectric albedo **30-50 sRGB minimum** (30 tolerant, 50 strict) and **240 sRGB maximum**. Coal is not 0 black. Raw metal reflectance is **180-255 sRGB**. **[src]** https://www.adobe.com/learn/substance-3d-designer/web/the-pbr-guide-part-2
- Metallic is binary. **Rust, oxidation and scratched-through paint are dielectric (metallic 0)**; dirt layers take intermediate greys. Raw metal sits at 235-255 in the metallic map. **[src]** (same)
- **No lighting or AO baked into base colour**: only micro-occlusion. AO affects diffuse only. Dielectric F0 is **0.04**. **[src]** (same)
- Unity rule of thumb for painted non-metal: albedo < 0.2 is too dark, > 0.8 too bright (linear). Fresh snow 0.7-0.9 linear (216-243 sRGB). **[src]** https://docs.unity3d.com/es/2019.4/Manual/BestPracticeMakingBelievableVisuals5.html ; https://shinsoj.artstation.com/blog/Q9j6/pbr-color-space-conversion-and-albedo-chart
- **[craft default]** Working albedo (sRGB) for European towns: render/plaster 150-210; red brick ~(120,65,50); concrete 120-170; clay roof tile ~(140,70,50) when new, darker and browner when weathered; slate 50-70; asphalt 40-60; grass 50-90 green channel. Saturation stays low. Real roofs are mottled, never one hue.
- Roughness carries the story. Start from the normal and let the surface's condition decide. **[src]** Adobe PBR guide.
- Grime logic: dirt follows gravity. It collects on horizontal surfaces and **streaks downward** on vertical ones, below sills, cornices, roof edges and fixings. Streaks run straight down a wall and follow the steepest path on a slope. Clean water leaves faint streaks; dirt- or rust-laden water leaves opaque ones. High-contact points (handles, step edges, corners at hip height) are worn clean. Fine dust settles on up-facing surfaces; grime sits in crevices. Ask why each area is dirty. After the dirt pass, cut its opacity by about 30%. **[src]** https://www.tripo3d.ai/blog/explore/hd-model-dirt-dust-and-grime-placement-logic ; https://www.tripo3d.ai/blog/explore/hd-model-water-streaks-and-drip-marks-realism
- Generators should combine curvature, AO **and** artist masks with the asset's history in mind. **[src]** https://experienceleague.adobe.com/en/docs/substance-3d-painter/using/effects/generators/dirt
- Storytelling: "Never lose a chance to tell a story": who lived here, what happened. **[src]** https://80.lv/articles/england-world-war-2-modularity-and-storytelling-in-environment-art
- **[craft default]** Wear bands for buildings: splash-back zone 0-0.5 m (darker, damp, green tint on north faces); a plinth that differs in material or colour; rust streaks under every metal fixing; soot above chimneys and fire damage; lichen and moss on north-facing roof slopes and in shaded corners; paint fade strongest on south faces.

---

## 6. Procedural generation without the "procedural look"

- Barebones first: colour-coded boxes confirm the randomisation works before any detail goes in. Face attributes decide which module applies where. Most detail is geometry scattered to points. **[src]** https://80.lv/articles/learn-how-to-make-procedural-building-generator-in-houdini/
- Structure rules beat noise. **Adjacent windows share a style**. Use two random layers: style, then variant within style. Add a second door past a width threshold, and give every balcony a door. Each floor picks its own wall style. Large assets overwrite their neighbours instead of clipping. **[src]** (same)
- Variation weights: give the main variant a higher weight than its variations. **[src]** https://www.sidefx.com/forum/topic/76112
- Break uniform tiling deliberately. In a brick-wall generator, about **10% of bricks** are randomly kept apart from the damage pass, and edge bricks are rotated. **[src]** https://80.lv/articles/creating-a-procedural-wall-generator-for-unreal-in-houdini/
- **[craft default]** Anti-procedural checklist: vary building width, storey count and roof pitch (±5 degrees) per lot. Offset eave heights between neighbours. Never align all windows across a street. Use 1-3 extensions or annexes per block. Give each house an owner story (repaint, shutters, satellite dish, signage). Jitter wall verticals 0.5-1 cm and roof ridges 2-5 cm. Seed every random choice from a stable building ID so results are deterministic and reviewable.

---

## 7. bpy specifics (headless, Geometry Nodes, export)

- Headless call: `blender -b --factory-startup -P build.py -- --arg value`. `-b` runs with no UI, `--factory-startup` ignores user prefs and startup.blend, and everything after `--` reaches `sys.argv`. Arguments run in order, so load the .blend before options that need it. **[src]** https://docs.blender.org/manual/en/4.4/advanced/command_line/arguments.html
- Geometry Nodes from Python (4.x and 5.x): `ng = bpy.data.node_groups.new(name, 'GeometryNodeTree')`, then `ng.interface.new_socket('Geometry', in_out='INPUT', socket_type='NodeSocketGeometry')` and the same for OUTPUT. Add `NodeGroupInput` and `NodeGroupOutput` nodes and wire them with `ng.links.new()`. `inputs.new()` on groups was removed in 4.0. Socket min/max are set on the returned interface socket. **[src]** https://docs.blender.org/api/4.4/bpy.types.NodeTreeInterface.html ; https://sources.debian.org/src/blender/4.3.2%2Bdfsg-2/scripts/startup/bl_operators/geometry_nodes.py
- Attach it with `obj.modifiers.new('GN', 'NODES').node_group = ng`. Before export, apply it with a depsgraph-evaluated mesh (or the exporter's Apply Modifiers). **[craft default]**
- FBX settings for UE5 static meshes: Unit Scale 1.0 (metres; UE converts), **Apply Scalings = "FBX Units Scale"** (not "FBX All"), Apply Unit on, -Z forward / Y up (defaults), **Smoothing = Face** (Normals Only gives "No smoothing group information"), Tangent Space on, Apply Modifiers on, Triangulate off, Add Leaf Bones off. Apply all transforms before every export; the object origin becomes the UE pivot. **[src]** https://sarahhyperdense.substack.com/p/blender-to-ue5-the-complete-export
- Interchange (default from UE 5.4) recomputed imported normals by default in 5.4/5.5. If shading differs from Blender, check normal import settings first. **[src]** https://forums.unrealengine.com/t/ue-5-5-interchange-throws-away-imported-mesh-normals-really-bad-default/2313203
- glTF goes through the same Interchange path. It imports each object as a separate static mesh (no combine option), and some users report only one UV map importing. FBX is the safer default for multi-UV and collision. **[src]** https://dev.epicgames.com/documentation/unreal-engine/importing-gltf-files-into-unreal-engine ; https://forums.unrealengine.com/t/gltf-import-only-supports-one-uv-map-need-guidance-with-fixing/2124547
- Collision: `UCX_<RenderMeshName>_00` (closed convex), `UBX_` (box), `USP_` (sphere, unmoved verts), `UCP_` (capsule). The name must match the render mesh exactly. Boxes and spheres fail on non-uniformly scaled meshes. Sockets are `SOCKET_<Name>_00`. LODs must share position and pivot. **[src]** https://dev.epicgames.com/documentation/en-us/unreal-engine/fbx-static-mesh-pipeline-in-unreal-engine
- If UCX is ignored, parent the UCX objects to the render mesh before export. **[src]** https://forums.unrealengine.com/t/blender-custom-collision-box-fbx-importing-madness/2693477
- Materials: only Principled BSDF inputs carry over (base colour, roughness, metallic, normal via a Normal Map node, alpha). Procedural nodes, ColorRamp, Math and Mix Shader do not, so **bake** procedural Blender materials to textures. Values fed from separate Value nodes can export as defaults. **[src]** https://sarahhyperdense.substack.com/p/blender-to-ue5-the-complete-export
- Lightmap UVs go in channel 1, non-overlapping, when lightmaps are used; Lumen does not need them. **[src]** (same)
- Pitfalls: Blender's Cycles GPU volumes crash our 2080 Ti, so bake and render on CPU (local memory note). Files saved in 4.1+ lose the smooth-by-angle look when opened in 4.0 or earlier. **[src]** https://projects.blender.org/blender/blender/issues/116922

---

## 8. Reference gathering and measurement

- Gray-box, then reference, then modules. Use human-height reference models to check entrances, stairs and roof height. **[src]** https://80.lv/articles/building-a-modular-snowy-church-environment-in-unreal-engine-5
- Collect references to set the map's identity; reuse library assets and build new ones only where the map must stand out. **[src]** https://80.lv/articles/environment-building-for-world-of-tanks/
- Megascans maps show realistic albedo/roughness/normal/AO ranges; sample them for value calibration. **[src]** https://80.lv/articles/england-world-war-2-modularity-and-storytelling-in-environment-art
- **[craft default]** For each asset keep 3-6 photos: one front elevation (measured via doors and brick courses), an oblique from 45 degrees above (matches our camera; use aerial or drone photos), close-ups of the material, and one of wear.

---

## 9. Review and critique methods

- **Greyscale check:** desaturate the frame and confirm the focal objects sit in a different value band from the background. Backgrounds get less contrast than gameplay elements. **[src]** https://gojoentertainment.itch.io/wizardjustice/devlog/766242/greyscale-shader ; https://bugnet.io/blog/readable-game-art-why-clarity-beats-detail
- **Squint / blur test:** shrink or blur until only masses remain; readability failures are usually value, not detail. **[src]** https://bugnet.io/blog/readable-game-art-why-clarity-beats-detail ; https://gbstudiocentral.com/?p=2094
- **Thumbnail test:** at actual display size, is the subject still recognisable? Also check during the busiest combat moment. **[src]** https://gdevelop.io/blog/game-thumbnail-design ; bugnet above
- **Lightmap density / view modes** in UE (red bad, green good) to catch density mismatch. **[src]** https://80.lv/articles/england-world-war-2-modularity-and-storytelling-in-environment-art
- **[craft default]** Lead's checklist used here:
  1. A scale figure (1.80 m) and a 1 m grid are in every render.
  2. Shots match the game camera: 45-60 degree pitch at 40, 100 and 150 m, plus a 5 m close-up.
  3. Side-by-side with the reference photo at the same angle.
  4. Albedo view: no values below 30 or above 240 sRGB.
  5. Greyscale and blur version beside the colour shot.
  6. Roofline and silhouette check.
  7. Repetition check: 9 copies in a 3 x 3 block; can you spot the tile?
  8. Wear logic: name the cause of each stain.

---

## Rules for our AI asset skill

1. Model in metres, 1 BU = 1 m. Put a 1.80 m figure and a 1 m grid in every review render; reject any asset whose door is not 1.98-2.1 m tall.
2. Use the octametric 0.25 m snap. Façade bays are 2.5-3.5 m wide. Storey modules are 2.8-3.0 m (post-war residential), 3.3-3.8 m (pre-1914) and 3.5-4.5 m (shop ground floor).
3. Brick textures repeat in whole courses: 3 courses per 0.25 m (continental) or 75 mm per course (UK).
4. Central European gable roofs are 40-50 degrees by default (30 in the south, up to 60 in the north), with 0.3-0.6 m eaves and a visible fascia and gutter. Never use a flat slab roof on a village house.
5. Recess windows and doors 10-25 cm into the façade, with projecting sills (3-5 cm) and lintels. That recess is the single biggest change from "box with decals" to "building".
6. Build big to small: massing, then roofline and silhouette breakers (chimneys, dormers, annexes, overhangs), then openings, then trim. Check the silhouette before adding any detail.
7. At 100 m a pixel is about 10 cm, so anything smaller is texture or roughness, not geometry. Spend polygons on metre-scale relief.
8. Chamfer every visible hard edge with a constant world-space bevel (masonry 1-3 cm, timber 0.5-1.5 cm, metal 2-5 mm). Apply scale first, then add the Weighted Normal modifier (Face Area, Keep Sharp).
9. In Blender 4.1+, never touch `use_auto_smooth`; use `shade_smooth_by_angle` or the Smooth by Angle modifier.
10. Texel density is 512 px/m for buildings, 1024 px/m for hero props, never below 256 px/m. Trim-sheet islands stay within ±25% of the target.
11. Texture large surfaces with tileables and edges, frames and cornices with a shared trim sheet. Unique textures are for unique props only.
12. Bake per-building vertex colours (RGBA: damp, moss, plaster loss, soot) in Blender, and blend them in UE with a height-blend material. Nanite cannot be vertex-painted in the editor.
13. Albedo stays within 30-240 sRGB (dielectric floor 50 where possible). No baked lighting or AO in base colour. Metallic is 0 or 1; rust and dirt are 0.
14. Roughness varies everywhere: no surface uses a single constant roughness value.
15. Every stain needs a physical cause: gravity streaks under sills, cornices and fixings; a 0-0.5 m splash zone; worn-clean contact points; moss on north and shaded faces; soot above chimneys. Cut the dirt pass about 30% after the first pass.
16. Each building gets an owner story (repaint, shutters, signage, dish, patched render): at least 2 of these per building.
17. Procedural rules before noise: neighbouring windows share a style; use two-level randomness (style, then variant); every balcony has a door; large modules overwrite neighbours.
18. Seed all randomness from a stable building ID so output is reproducible and diffable.
19. Vary per lot: width, storeys, ±5-degree roof pitch, eave height, colour. Never align windows across adjacent houses.
20. Split façades into left/right modules and wrap corner strips (~40 cm) so textures are never mirrored or visibly seamed at corners.
21. Kit pivots sit at bottom-left-front on the grid, with `_01` names. Freeze pivot and footprint before any level uses the kit.
22. Damage is geometry: broken edges, offset boards, an inner construction layer behind holes. Decals only supplement it.
23. Bake every procedural Blender material to texture maps. Only Principled BSDF inputs survive export.
24. Export FBX: scale 1.0, Apply Scalings "FBX Units Scale", -Z forward / Y up, Smoothing = Face, Apply Modifiers on, transforms applied, origin = intended pivot.
25. Collision is `UCX_<exact mesh name>_00`, closed convex and parented to the render mesh. LODs share pivot and position.
26. Run headless as `blender -b --factory-startup -P script.py -- args`. Create GN sockets through `node_group.interface.new_socket` (4.x+). Bake and render on CPU.
27. Review renders from the game camera (45-60 degrees at 40, 100 and 150 m, plus a 5 m close-up), each with a greyscale and a blurred version beside it, and the reference photo at the same angle.
28. Repetition test: place 3 x 3 copies; if the tile or module is obvious at 100 m, add variation before shipping.
29. Never call an asset done from numbers alone. It is done when the side-by-side with the photo holds up at game distance.
