# 03 — Making UE5 (5.8) look photoreal at RTS scale, driven from C++/Python

Researched 2026-12-10. Scope: a modern-era RTS, camera 40–150 m up at 45–60°, real-terrain villages and towns (dozens to hundreds of buildings), farmland, roads and forest, everything destructible, assets made in Blender plus CC0 scans.

Confidence tags:
- **[Epic]**: official docs.
- **[forum]**: Epic forum report. Anecdotal unless marked as an Epic staff reply.
- **[practice]**: common industry practice I did not verify against a source this session. Test it before relying on it.

---

## 1. Lighting realism

### Physical units
- Directional light intensity is in **lux**. Sky light and emissive surfaces are in **cd/m²** (resulting luminance = texture value × intensity). [Epic] https://dev.epicgames.com/documentation/en-us/unreal-engine/using-physical-lighting-units-in-unreal-engine
- Reference daylight targets: about **150,000 lux in total** on a white surface under a zenith sun. The sky gives about 20% of that, so the sun is about **100–120k lux** and the sky about 20–25k (a 1:5 to 1:6 sun:sky ratio). [forum, citing Epic's Sky Atmosphere guidance] https://forums.unrealengine.com/t/lighting-ratio-using-physically-based-light-with-skyatmosphere/2651660
- A 100,000 lux sun meters at about **EV 14** (photographers' sunny-16 rule). [Magnopus] https://www.magnopus.com/blog/lighting-in-unreal-with-photography-principles
- Turn on **Extend default luminance range** (Project Settings > Rendering) **at project start**. Changing it later breaks every existing exposure setup. [Epic, same page]
- Turn on **"Apply pre-exposure before writing to scene colour"**. Without it, a 100k-lux sun can give badly wrong results. [forum] https://forums.unrealengine.com/t/4-19-physical-lights/105121/165
- Directional light: tick **Atmosphere Sun Light**, so the Sky Atmosphere colours the sun by its elevation. [Epic] https://dev.epicgames.com/documentation/en-us/unreal-engine/sky-atmosphere-component-in-unreal-engine
- Sky Light: use **Real Time Capture** with Sky Atmosphere and Volumetric Cloud, and use the cloud's Cloud Ambient Occlusion to darken the sky under cover. [Epic] https://dev.epicgames.com/documentation/en-us/unreal-engine/environmental-light-with-fog-clouds-sky-and-atmosphere-in-unreal-engine

### Exposure
Source: https://dev.epicgames.com/documentation/en-us/unreal-engine/auto-exposure-in-unreal-engine [Epic]
- **Metering modes.** Manual gives a fixed exposure from the camera settings. With *Apply Physical Camera Exposure* on, most scenes get much darker. Setting **Min EV100 = Max EV100 turns auto exposure off.**
- **RTS recommendation [practice]:** the camera height and sun barely change, so fix exposure.
  - For a sunny day, about EV100 14–15; for overcast, about 12–13. Set these as a Manual or Min=Max pair in one unbound Post Process Volume.
  - Auto exposure makes the image "breathe" as the camera pans from a field to a dark forest, which looks game-y.
- **Local Exposure: always set it up when using Lumen GI.** [Epic]
  - Highlight and Shadow Contrast: 0.6–1.
  - Detail Strength: 1.
  - Blurred Luminance Blend: 0.4–0.6.
  - Check the result with the Local Exposure visualisation.
- If you do use auto exposure [Epic]:
  - Histogram percentiles: Low 70–80, High 80–95.
  - Narrow the Histogram Min/Max EV100 range around the values the scene actually uses, which reduces flicker.
  - A centre-weighted metering mask also reduces flicker.

### Tonemapper and grading
- Set the filmic tonemapper (Slope, Toe, Shoulder, White Clip) **once, project-wide**, and do artistic changes in Color Grading. [Epic] https://dev.epicgames.com/documentation/en-us/unreal-engine/color-grading-and-the-filmic-tonemapper-in-unreal-engine
- ACES hue-shifts saturated colours that blow out (they go yellow or magenta). Keep albedo saturation realistic rather than fighting it in the grade. [community: AgX vs ACES posts]
- Environment artists who reach near-photoreal mostly keep **default post** and change only exposure, bloom, the tone curve and small colour tweaks. [Epic tech blog] https://www.unrealengine.com/tech-blog/environment-artist-explains-how-he-created-near-photo-realistic-train-station-using-ue5
- A strong sky light fills the shadow side and flattens form, a classic "game-y" cause. Keep the sun:sky ratio near 5:1 on clear days. [community LinkedIn tip, consistent with the PBL ratio above]

### Overcast and atmosphere
- Overcast recipe [forum]:
  - Turn the Rayleigh scattering colour of the Sky Atmosphere toward grey.
  - Lower the Exponential Height Fog's Height Falloff so the horizon is hidden.
  - Use thick Volumetric Clouds so the sun is blocked and the sky light carries the scene. Drop the sun to about 10–20k lux, or let the clouds block it. [practice]
  - Source: https://forums.unrealengine.com/t/how-to-create-overcast-day/146114/3
- Enable **Support Sky Atmosphere Affecting Height Fog** (Project Settings > Rendering) so the fog takes the sky's colour. [Epic]
- Volumetric fog: keep the global density low and raise the directional light's Volumetric Scattering Intensity to get shafts. [Epic] https://dev.epicgames.com/documentation/en-us/unreal-engine/volumetric-fog-in-unreal-engine
- **Aerial perspective matters most at 150 m.** Keep the Sky Atmosphere's aerial perspective and a light height fog on, so distant fields shift toward blue and lose contrast. A scene with no aerial perspective reads as a miniature. [practice]

### Common causes of a "game-y" look, and fixes [practice, consistent with the sources above]
1. Albedo too bright or too saturated → keep scanned albedo in the 0.04–0.9 linear range; CC0 scans are already calibrated.
2. Auto exposure drift → fix the exposure.
3. Too much sky fill → keep the PBL sun:sky ratio.
4. No aerial perspective or fog → turn both on.
5. Uniform tiling ground → add macro variation (section 3).
6. Hard ground/object seams → blend with RVT, decals and grass.
7. Pristine geometry → add bevels, dirt, edge wear and vertex paint.
8. No contact shadows or AO → Lumen plus VSM give these; check they are not turned off.
9. Over-strong bloom and vignette.

## 2. Lumen, Nanite, VSM and instancing at RTS height

### Lumen
- Budgets [Epic] https://dev.epicgames.com/documentation/en-us/unreal-engine/lumen-performance-guide-for-unreal-engine
  - About **4 ms at 60 fps** and about **8 ms at 30 fps** (console, 1080p internal, TSR upscaling).
  - `sg.GlobalIlluminationQuality`/`sg.ReflectionQuality` = 2 is the 60 fps level, and each level down roughly halves the cost.
- **Lumen Lite (5.8)** is advertised as up to twice as fast as High, for 60 fps on low-end hardware. [forum: 5.8 release thread] https://forums.unrealengine.com/t/unreal-engine-5-8-released/2729274
  - Irradiance Field Gather (`r.Lumen.FinalGatherMethod 0`) was called "not usable" in its current state by one user. [forum]
- Software ray tracing traces the merged global distance field: it is the cheapest option and immune to instance overlap. [Epic]
  - **Moving a static actor invalidates the distance-field cache, which is expensive.** Destruction swaps on many buildings will hit this.
  - Turn off *Affects Distance Field Lighting* on debris and small props.
  - Find the offenders with `r.GlobalDistanceField.Debug.LogModifiedPrimitives`.
- Hardware ray tracing [Epic]:
  - Rebuilds the TLAS every frame, so keep under about **100k RT instances** after culling.
  - Culling settings: `r.RayTracing.Culling=3`, `Radius=15000`, `Angle=0.5`.
  - Turn off *Visible In Ray Tracing* for grass and small clutter.
- Foliage reflections: `r.Lumen.Reflections.MaxRoughnessToTraceForFoliage 0` gives a big saving with little visible loss. [Epic]
- **Elevated cameras** (Epic's Matt Oztalay, in a forum thread) [forum] https://forums.unrealengine.com/t/change-dynanic-lighting-rendering-level-scale-to-optimise-for-gameplay-with-elevated-camera-positions-like-with-legacy-lightmass-static-lighting-level-scale/2688866
  - Lower *Lumen Scene Detail*, but not as low as 0.25, or distant walls lose surface-cache coverage.
  - Raise *Lumen Scene View Distance* and *Max Trace Distance*. Use Far Field for very high views.
  - There is no "level scale" equivalent: tune the camera height range directly.

### Nanite
- Use Nanite for buildings, rubble, rocks and the landscape. [Epic]
  - A Nanite landscape helps VSM cost.
  - It streams alongside the non-Nanite data, which RVT and water still need, so **landscape memory roughly doubles when RVT is used**.
  - Enable the Nanite Skirt to hide cracks between proxies.
  - The Nanite build is out of date after sculpting, so editor performance is not representative until it is rebuilt.
  - Source: https://dev.epicgames.com/documentation/en-us/unreal-engine/using-nanite-with-landscapes-in-unreal-engine
- **Nanite tessellation/displacement** was still Experimental as of 5.6 [forum]. Reports:
  - Landscape displacement roughly halved fps (120→50 on a 2×2 km map).
  - Crashes in 5.4.
  - At 40–150 m the gain is small: **skip it, and use normal and parallax detail on the ground instead.**
  - Sources: https://forums.unrealengine.com/t/nanite-landscape-displacement-performance/1999581 and https://forums.unrealengine.com/t/is-nanite-tessellation-broken-on-terrain-since-5-6/2163989
- **Nanite Foliage** (Experimental, 5.7+): Project Settings > Rendering > *Nanite Foliage*, then restart. [Epic] https://dev.epicgames.com/documentation/en-us/unreal-engine/nanite-foliage
  - **Assemblies**: branches are instanced parts, up to 65k per tree; one example tree went from 3.5 GB to 29 MB.
  - **Voxels**: set Shape Preservation = *Voxelize* on the mesh so trees keep their volume at distance. This overwrites vertex colour alpha.
  - **Skinning**: wind through bones instead of WPO, which gives correct bounds and costs about 0.1 ms per 100k bones.
  - Set **Animation Min Screen Size** (`r.Skinning.DefaultAnimationMinScreenSize` 0.1) so distant trees freeze. With VSM, animation must be off at distance.
- **Procedural Vegetation Editor** (Experimental, 5.7/5.8): grows Nanite-ready, wind-ready trees in the editor. This is a free alternative to SpeedTree for our trees. [forum: 5.8 release thread]

### Virtual Shadow Maps
- VSM is designed for Nanite; non-Nanite meshes are a poor fit. [Epic] https://dev.epicgames.com/documentation/en-us/unreal-engine/virtual-shadow-maps-in-unreal-engine
- **WPO foliage invalidates cached shadow pages**: one report saw Shadow Depths drop from about 20 ms to 2 ms with WPO off. [forum] https://forums.unrealengine.com/t/vsm-with-nanite-foliage-wpo/776406
- Fixes [forum]:
  - Set the per-component *Shadow Cache Invalidation Behavior* to Static on WPO meshes.
  - Set a WPO disable distance.
  - Raise `r.Shadow.Virtual.MaxPhysicalPages` (for example 4096).
- In 5.7+, `r.Shadow.Virtual.UseReceiverMaskDirectional` defaults on and was reported to break the static cache override; setting it to 0 restored the expected behaviour. [forum] https://forums.unrealengine.com/t/constant-invalidation-of-vsm-dynamic-shadows-in-5-7-0/2686534
- **Keep the sun still** (no running time of day) so the VSM cache holds. [Epic Fortnite VSM blog, via search summary]

### Instancing
- **Nanite meshes go in ISM; non-Nanite meshes go in HISM.** [Epic staff reply, Oct 2025] Nanite culls on the GPU, so HISM clustering only wastes CPU. Grass and foliage still derive from HISM. https://forums.unrealengine.com/t/questions-on-best-practices-for-nanite-lod-interaction-and-ism-hism-combination/2672255
- **FastGeo** (Experimental, 5.8): fast streaming for static, non-gameplay geometry in large worlds. Worth trying for scenery that never changes, but *not* for destructible items. [forum: 5.8 release thread]
- World Partition: the City Sample PCG uses a **128 m grid**, with about 2,600 actors for the city. Keep streaming off while iterating. [Epic] https://dev.epicgames.com/documentation/en-us/unreal-engine/city-sample-pcg-for-unreal-engine
- A battle map of a few km² can live in one World Partition level. Use HLODs for out-of-range cells. [practice]

## 3. Ground: landscape materials, RVT, data-driven layers

### Layers and blending
- Blend layers with LandscapeLayerBlend (Alpha, Weight or **Height blend**; feed the texture's alpha as height). [Epic] https://dev.epicgames.com/documentation/unreal-engine/landscape-materials-in-unreal-engine
- Auto-material inputs [forum]:
  - Slope: `VertexNormalWS.b`.
  - Altitude: `AbsoluteWorldPosition.z`.
  - Macro variation: use **Absolute World Position XY**, not landscape UVs.
  - Source: https://forums.unrealengine.com/t/landscape-material-blending/155976
- Every distance blend or detail normal adds samplers. Compute UVs once and reuse them. Avoid triplanar except on cliffs. [forum]
- Macro and distance [forum]:
  - Do not stack 4K macro textures.
  - Past X metres, fade to a macro variant plus one colour.
  - Or render the whole landscape material into an RVT and drop the distance blending.
  - Source: https://forums.unrealengine.com/t/landscape-performance-issue/85657/82
- **RTS rule [practice]:** the camera sees 100–400 m of ground at once, so tiling at 2–4 m scale is the biggest tell. Every ground layer needs:
  1. Two scales of the same texture.
  2. A large-scale (50–200 m) noise or colour tint.
  3. A per-field colour shift taken from data.

### Runtime Virtual Texturing
- RVT caches the shaded landscape, which makes a complex material cheap. Store normals in **world space**. [Epic] https://dev.epicgames.com/documentation/en-us/unreal-engine/runtime-virtual-texturing-in-unreal-engine
- Objects (rocks, building bases, roads) sample the RVT and blend into the ground with Blend Material Attributes. [community tutorial] https://forums.unrealengine.com/t/community-tutorial-runtime-virtual-texture-optimize-landscape-landscape-material/2677138
- **Roads, tracks and craters can be drawn into the RVT** (meshes or splines that write to it), so they cost nothing per frame. [practice]
- Large landscapes: use **Adaptive Page Table** and more tiles instead of splitting the RVT. A blurry landscape (low mip) means more tiles and a smaller tile size. [forum] https://forums.unrealengine.com/t/best-practice-pipeline-for-rvts-on-a-16k-landscape-procedural-content-bottleneck/2739200

### Driving layer weights from our JSON polygons
- No stock Python call imports a weightmap PNG into an edit layer. [forum/API]
  - **C++ (editor):** fill `FLandscapeImportLayerInfo`, then create the landscape with layer infos at import. A missing LayerInfo makes the layer disappear or crash. https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Landscape/FLandscapeImportLayerInfo
  - **Blueprint/Python:** `LandscapeImportWeightmapFromRenderTarget(RT, LayerName)` is editor-only and has been reported broken with Edit Layers. https://forums.unrealengine.com/t/support-landscape-edit-layers-on-function-landscapeimportweightmapfromrendertarget/152393
  - Known bugs: reimporting a changed weightmap kept loading the old one until the editor restarted, and 5.5 shows a false "resolution mismatch" error. [forum] https://forums.unrealengine.com/t/landscape-keeps-importing-the-same-weightmap-until-the-editor-restarts/2691854 and https://issues.unrealengine.com/issue/UE-241268
- **Recommended path for us [practice]:**
  1. Python, offline: rasterise the JSON polygons into one 8-bit weight PNG per layer at the landscape resolution. Feather the edges by 2–4 px, then add noise.
  2. A C++ editor commandlet or Python wrapper creates the landscape from heightmap + PNGs with `FLandscapeImportLayerInfo`.
  3. For per-field **colour** (crop type, ploughed or fallow), skip layers: write an **RGBA "field ID / tint" texture** sampled in world XY by the landscape material. It is cheaper, has unlimited field types, and changes at runtime (shell scarring).
- **Mesh Terrain (5.8, Experimental)**: 3D mesh terrain with non-destructive modifiers. **Weight channels** can be painted or supplied by modifiers or **PCG**, and it supports RVT. [Epic] https://dev.epicgames.com/documentation/unreal-engine/mesh-terrain-in-unreal-engine
  - Drawbacks [forum]: a 16K terrain takes about a minute to load (a landscape loads instantly), and Water plugins don't work with it.
  - **Stay on Landscape for now**; revisit Mesh Terrain when it leaves Experimental.

## 4. PCG: scatter, towns, grammar, runtime

- **Generation modes** [Epic] https://dev.epicgames.com/documentation/en-us/unreal-engine/using-pcg-generation-modes-in-unreal-engine
  - Non-partitioned, Partitioned (grid on PCGWorldActor), **Hierarchical** (needs partitioning: big meshes on big grids, grass on small grids, expensive samplers on Unbounded) and **Runtime** (generate and clean up around sources).
  - Default runtime limits: `pcg.FrameTime` 16.7 ms, 16 parallel components, pool of 100.
  - Radii must grow with grid size.
- GPU PCG suits point processing and static mesh spawning at runtime. [Epic] https://dev.epicgames.com/documentation/en-us/unreal-engine/using-pcg-with-gpu-processing-in-unreal-engine
- Fully runtime setups: try `pcg.cache.enabled 0` (or `pcg.cache.runtime.enabled 0`). GPU grass vanishing at startup was reported in 5.6. [forum] https://forums.unrealengine.com/t/runtime-cost-in-pcg-hierarchical-generation/2708776
- **Shape Grammar** (5.4+) [Epic] https://dev.epicgames.com/documentation/unreal-engine/using-shape-grammar-with-pcg-in-unreal-engine
  - Syntax:
    - `A`, `A,B`: place in sequence.
    - `A*`, `A+`: fill.
    - `[A,B]2`: repeat a group.
    - `{A:2,B:1}`: weighted random pick.
    - `<A,B,C>`: first that fits.
  - Nodes: Spline To Segment, Subdivide Spline/Segment, **Duplicate Cross-Sections** (extrude a footprint upward by a grammar, i.e. floors), Select Grammar (per-point style), Print Grammar.
  - Modules carry Symbol, Size and Scalable; downstream nodes map Symbol to mesh.
  - Pitfalls: tight corners, "grammar does not fit" errors, and nodes saved before 5.6 warn about clockwise direction.
  - Example facade string: `{[W,P]:3,[W,W]:1}*,[D,P],{[W,P]:3,[W,W]:1}*`.
- **City Sample PCG** is the reference for "buildings from footprints" [Epic] https://dev.epicgames.com/documentation/en-us/unreal-engine/city-sample-pcg-for-unreal-engine
  - Inputs: closed footprint splines plus `@data.MaxHeight` (or a min/max range) and a style string.
  - Process: extrude, apply the grammar, add rooftops.
  - **One actor per building** (other content goes into ISMs). Collision is opt-in.
  - Building graphs are the most expensive: use debug mode, pause PCG while editing, and expect minutes for a full city.
- **5.8 PCG adds** hand edits that survive regeneration and array/struct attributes. Many 5.8.x fixes, including the Point Generator seed default and generation radii. [forum] https://forums.unrealengine.com/t/unreal-engine-5-8-released/2729274
- **Fit for Contention [practice]:**
  - The **sim is the source of truth** for buildings and trees: positions, damage states, felled trunks.
  - So **don't let PCG decide anything gameplay-relevant at runtime.** Use PCG (or our own C++ spawner) only to *present* what the map data says:
    - Facade dressing from footprint plus style.
    - Cosmetic scatter: grass, clutter, crop rows, hedgerow fill.
  - Seed it deterministically from map data so editor shots and the game match.

## 5. Buildings at scale: modules, material variation, decals, destruction

- City Sample kit [Epic/CGChannel] https://www.cgchannel.com/2022/04/download-epic-games-free-city-sample-assets-for-ue5
  - 24 modular kits, about 2,000 meshes, 44 sample buildings, textures from 2K to 8K.
  - Buildings are broken into rule-sized pieces for procedural assembly.
- Material variation without unique textures [80.lv breakdowns]:
  - **Vertex-paint blending** of 2–3 material layers (clean / dirty / damp / peeled), plus **decals** for stains and damage, to break up repeated modules.
  - Sources: https://80.lv/articles/building-a-game-ready-nordic-village-scene-with-day-night-lighting-setups , https://80.lv/articles/building-detailed-caribbean-inspired-city-environment-in-unreal-engine-5 , https://80.lv/articles/vertex-painting-peeling-effect-in-unreal-engine-5
- **Our scale version [practice]:** one master material per surface family (plaster, brick, tile roof, timber, metal).
  - Use **per-instance custom data** (ISM `NumCustomDataFloats`) for wall tint, dirt amount, roof hue and damage, written from C++ when the sim's building state changes.
  - Use world-aligned grime, plus a **height-from-ground gradient** (dirt and damp at the base), plus vertex-colour wear authored in Blender.
  - This avoids hundreds of material instances.
- Decals [Epic] https://dev.epicgames.com/documentation/en-us/unreal-engine/decal-actors-in-unreal-engine
  - DBuffer is the UE5 default.
  - Cost scales with shader complexity and screen-space box size, not with the receiving mesh.
  - Too many distinct sort values break batching.
  - Mesh decals can show red in shader complexity [forum]; Nanite meshes receive decals but can't *be* mesh decals; offset mesh-decal planes to avoid z-fighting.
  - **For hundreds of craters and tracks, write them into the RVT instead of spawning decal actors.** [practice]
- **Destruction** [forum consensus] https://forums.unrealengine.com/t/how-to-make-modular-destructible-buildings/2615466 , https://forums.unrealengine.com/t/chaos-cache-for-destruction-of-pcg-building-ue5-5/2741887
  - Don't use one big Geometry Collection per building: too many pieces and too much CPU and memory.
  - The pattern that works:
    1. Buildings are ISMs or plain meshes.
    2. **On a damage event, swap** to authored damage-state meshes (intact → damaged → ruin) and spawn a *short-lived* coarse GC or Chaos-cached debris burst for the visual.
    3. Settle into a static rubble mesh.
  - Fractured pieces have no LODs.
  - Chaos End Frame cost reportedly grows with accumulated debris, so put a lifetime on the pieces.
  - Chaos **Cache** plays back destruction with minimal runtime cost. [Epic, via search summary]
  - **This matches our sim-owned damage states and #633/#641 (ruin kit, trunk swaps).** Keep Chaos purely cosmetic and seeded, because gameplay never reads visuals.

## 6. Automation: Python/C++ set dressing and review captures

- Python scene building:
  - Spawn with `unreal.EditorLevelLibrary` / `EditorActorSubsystem`.
  - Set ISM instances and custom data through components.
  - Use `unreal.SystemLibrary.execute_console_command` for cvars.
  - Keep heavy work (landscape import, PCG triggers) in C++ editor utilities or commandlets. [forum/API]
- **HighResShot**: `HighResShot 3840x2160` or `HighResShot 2`. [Epic] https://dev.epicgames.com/documentation/en-us/unreal-engine/taking-screenshots-in-unreal-engine
  - The command sets a flag read on the **next tick**, so shots in a script need several frames between them. [forum] https://forums.unrealengine.com/t/taking-multiple-highresshot-from-a-command-line-python-script/151672
  - Output goes to `Saved/Screenshots`.
  - Don't mix it with `shot` (reported crash).
- **Movie Render Queue/Graph** (preferred for review shots: anti-aliasing via temporal samples, no UI, deterministic) [Epic] https://dev.epicgames.com/documentation/en-us/unreal-engine/using-command-line-rendering-with-move-render-queue-in-unreal-engine
  - Command line: `-LevelSequence= -MoviePipelineConfig=`, or a custom Python executor registered through `init_unreal.py`.
  - Queue access: `unreal.get_editor_subsystem(unreal.MoviePipelineQueueSubsystem)`.
  - Movie Render Graph can be built from script: https://dev.epicgames.com/documentation/en-us/unreal-engine/programming-a-render-in-mrg-in-unreal-engine
  - In 5.5+, the `mrq_stills.py` sample breaks on `add_master_track`; use `add_track` instead. [forum] https://forums.unrealengine.com/t/movie-render-queue-still-image-automation-not-working-in-ue-5-5-3/2329626
- **5.8 MCP plugin** connects LLMs to the editor (asset creation, testing). It does nothing until the toolset registries are enabled, and the docs are thin. [forum] Worth trying for set dressing, but our Python and C++ path is more reliable.

## 7. Pitfalls and budgets (forum-reported)

- Nanite landscape displacement roughly halves fps; tessellation was crash-prone in 5.4 and still Experimental in 5.6.
- WPO foliage plus VSM: shadow depths of 20 ms instead of 2 ms. Use the Static invalidation flag and a WPO distance cutoff.
- RVT plus Nanite landscape means double the landscape streaming memory.
- Software Lumen: moving static meshes invalidates the distance field (destruction swaps!). Hardware ray tracing: keep under 100k RT instances.
- Mesh Terrain: slow loading, no water support, Experimental.
- PCG: building graphs cost minutes; runtime GPU grass vanished in 5.6; the 5.8.x point-generator seed default bug.
- Lumen budget is about 4 ms at 60 fps. The Lumen Lite option in 5.8 is about 2× cheaper.
- Editor performance with an out-of-date Nanite landscape is not representative.
- Nanite Foliage Voxels overwrite vertex-colour alpha, so don't store wind or AO there.

---

## Rules for our Unreal look skill

1. **Fix the light first, then judge assets.**
   - Sun about 100k lux on a clear day (10–20k lux behind overcast cloud).
   - Sky Atmosphere with Atmosphere Sun Light on; Sky Light on Real Time Capture.
   - Sun:sky about 5:1 on clear days.
2. Turn on *Extend default luminance range* and *pre-exposure* once, at the start. Never change them later.
3. **Fixed exposure**: Min = Max EV100, about 14–15 sunny and 12–13 overcast, in one unbound Post Process Volume. No eye adaptation drift while panning.
4. Turn on Local Exposure (Highlight and Shadow Contrast 0.6–1, Blurred Luminance Blend about 0.5) because we use Lumen.
5. Set the tonemapper once, project-wide; grade only in Color Grading. Bloom and vignette stay subtle.
6. Always keep aerial perspective and light height fog on. Distance must desaturate and lighten, or the map reads as a miniature.
7. The sun stays still during a battle (no live time of day), so the VSM and Lumen caches hold.
8. Albedo comes from calibrated CC0 scans or is checked against them. No pure white or black and no over-saturation.
9. Nanite on everything static: buildings, rubble, rocks, landscape. Put Nanite instances in **ISM**; use HISM only for non-Nanite meshes.
10. Trees: build them with the Procedural Vegetation Editor or Blender as **Nanite Foliage**.
    - Assemblies plus *Voxelize*, with skinned wind.
    - Set Animation Min Screen Size so distant trees freeze.
    - No WPO wind on anything that casts VSM shadows.
11. Grass and clutter cast no VSM shadows and are not *Visible In Ray Tracing*; use a WPO disable distance where WPO is unavoidable.
12. Don't use Nanite tessellation or displacement on the ground at RTS height; use normal and parallax detail instead.
13. Ground material = 4–6 height-blended layers + two-scale sampling + world-XY macro noise at 50–200 m + a data-driven **field tint texture**. No visible 2–4 m repeat from 150 m up.
14. Put the shaded landscape in a **world-space-normal RVT**. Rocks, building bases, road edges and rubble blend into it, and roads, tracks and craters are written into it rather than added as decal actors.
15. Layer weights come from map JSON:
    - Python rasterises the polygons into feathered, noised PNGs.
    - A C++ editor tool imports them with `FLandscapeImportLayerInfo`.
    - The landscape is never hand-painted.
16. Stay on Landscape; Mesh Terrain is Experimental, slow to load and has no water support.
17. Lumen [Epic]:
    - Budget about 4 ms (60 fps) and try Lumen Lite.
    - Lower Lumen Scene Detail moderately (not 0.25) and raise view and trace distance to cover a 150 m camera.
    - Use `MaxRoughnessToTraceForFoliage 0`.
18. Small or moving props (debris, wrecks) get *Affects Distance Field Lighting* off, so destruction doesn't keep invalidating the global distance field.
19. Buildings share one master material per surface family and vary through **per-instance custom data** (tint, dirt, damage) written from C++ on sim state changes. No per-building material instances.
20. Every building gets base grime (a height-from-ground gradient), vertex-colour edge wear from Blender, and 1–3 stain or damage decals. Bare modules never ship.
21. Destruction = **sim-owned damage-state mesh swaps** (intact / damaged / ruin) plus a short, seeded, cosmetic Chaos-cached or coarse-GC burst that settles into static rubble.
    - Never one big Geometry Collection per building.
    - Debris has a lifetime.
22. PCG only *presents* sim and map data: facades from footprint plus style via Shape Grammar (`Duplicate Cross-Sections` for floors), plus cosmetic scatter.
    - It is seeded from map data.
    - Nothing gameplay-relevant is generated at runtime.
23. Use Hierarchical plus Partitioned PCG (big meshes on big grids, grass on small grids); runtime generation only for grass and clutter near the camera.
24. Buildings are one actor each (City Sample pattern); scatter goes into ISM. World Partition grid about 128 m, with HLODs for the far ring.
25. Scenery that is static and non-destructible may try FastGeo (5.8 Experimental). Never use it for destructible items.
26. Review captures:
    - Use Movie Render Queue/Graph from a Python executor with a named shot list (#461 launcher): off-screen, deterministic, with temporal anti-aliasing samples.
    - `HighResShot` is for quick checks only, with several ticks between shots.
27. Every look change is judged in-engine, from the **gameplay camera band (40, 90, 150 m at 45–60°)**, beside the reference image. Editor viewport impressions don't count (an out-of-date Nanite build lies).
28. Profile with `stat gpu`/`ProfileGPU` at the 150 m view over the densest village before accepting density. Targets:
    - Lumen ≤ 4 ms.
    - Shadow depths ≤ 2–3 ms.
    - Hardware RT instances < 100k.
