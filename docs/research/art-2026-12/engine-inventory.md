# UE 5.8 engine inventory for Contention: what is on the table, and what to adopt

Date: 2026-12-11. Engine: `D:/UE/5.8` (Build.version 5.8.4). Project: `d:/Repos/Contention` at c2f62a1.
Research only: nothing in the repo or the engine was changed, no editor and no build was run.

How claims are marked:
- **[DISK]**: I checked a file under `D:/UE/5.8/Engine` (plugin descriptor, source cvar default, ini).
- **[WEB]**: a web source, linked in the Sources section at the end.
- **[PROJ]**: the Contention repo.
- **UNVERIFIED**: I could not confirm it in either.

Statuses come from each `.uplugin`'s `IsExperimentalVersion` / `IsBetaVersion` flags where a plugin exists. Core renderer features have no descriptor, so their status comes from release notes [WEB]. Epic's 5.8 release-notes page (dev.epicgames.com) returned only a title and an empty table of contents to the fetcher, so the 5.8 statuses here come from Epic's forum announcement and press summaries.

---

## 0. What the project uses today [PROJ]

- **`.uproject` plugins:** PythonScriptPlugin, EditorScriptingUtilities and ProceduralMeshComponent are turned on, and AndroidFileServer is turned off. Nothing else is listed, so every plugin flagged `EnabledByDefault` is also on. That includes **Bridge ("Megascans Link for Quixel Bridge") and Fab** (see §B1).
- **Terrain:** runtime `UProceduralMeshComponent` chunks (`ContentionMapView.cpp:225`). The terrain classes are blended per vertex through vertex colour and UV0 to UV3, on the sim's grid with cosmetic undulation. Collision is cooked at runtime.
- **Rendering:**
  - Lumen GI and reflections, software tracing (`r.RayTracing` is not set, and its source default is 0 [DISK]).
  - Mesh distance fields, VSM, TSR, DX12 SM6.
  - Histogram exposure with EV100 range. Levels can choose a fixed (manual) exposure instead.
  - SkyAtmosphere, ExponentialHeightFog with volumetric fog, and VolumetricCloud, all set by `tools/unreal/level_rig.py`.
- **Meshes:** buildings and street assets are Nanite (imported FBX, with three authored LODs). Dressing is HISM with distance fade, and ground cover is not Nanite.
- **Units:** soldiers use one `USkeletalMeshComponent` each, with AnimSequences.
- **Materials:** built node by node from Python (`unreal.MaterialExpression*`). The only engine function the scripts use is `DitherTemporalAA`. No other `/Engine/Functions` content is used.
- **Effects:** combat VFX (puffs, glows, flashes, tracer streaks) and the smoke plume are **InstancedStaticMesh with per-instance custom data**. Niagara is not used at all. Ground decals (craters, scorch, tyre ruts, mud) are `UDecalComponent`s.
- **Not used:** Landscape, World Partition, PCG, RVT, render targets, Geometry Collections, Cable, SplineMesh, Interchange (import goes through FBX), Movie Render Queue, Substrate, Local Exposure.

---

## A. Inventory by area

### A1. World building

| Feature | In 5.8 on disk? (path) | Status | What it gives at 40–150 m | Scriptable | Cost / risk | Verdict |
|---|---|---|---|---|---|---|
| Landscape (edit layers, heightmap/weightmap import) | Yes, core: `Engine/Source/Runtime/Landscape`, `Source/Editor/LandscapeEditor` | Production | Virtual heightfield, RVT, Nanite landscape, grass, and Lumen heightfield tracing. Python has `LandscapeImportHeightmapFromRenderTarget` and `LandscapeImportWeightmapFromRenderTarget` [DISK `LandscapeProxy.h`]. | Partly. Python can drive import and material parameters, but has no clean "create landscape of size N" call (UNVERIFIED that one exists). C++ can do it. | It re-plumbs the whole terrain. It is a heightfield, so it cannot follow the sim grid's hard edges exactly. Our terrain is derived from the sim grid at load, and Landscape is an editor asset. | **LATER**. Bake terrain to static meshes first (A1 row "Static mesh terrain"). Revisit only if streaming maps over 8 km arrive. |
| Landscape Patch | `Plugins/Editor/LandscapePatch` | No flag (stable descriptor) | Craters or building pads that deform the landscape | C++/BP | Needs Landscape | **SKIP** (no Landscape) |
| Landmass (brushes) | `Plugins/Experimental/Landmass` | Beta | Brush-based terrain sculpting | BP | Needs Landscape | **SKIP** |
| Mesh Terrain / Mesh Partition | `Plugins/Experimental/MeshPartition`, `MeshTerrainMode` | Experimental. A forum tester reports it does not work in a packaged build [WEB]. | True 3D mesh terrain, PCG-aware | Has GeometryScripting dependency; editor tools | Brand new in 5.8, and the Water plugins reportedly don't work with it [WEB] | **LATER**. Watch it, since it is the closest match to our mesh terrain. |
| Static mesh terrain baked per map (our own path) | Uses core StaticMesh plus GeometryScripting `MeshAssetFunctions.h` [DISK] | Production pieces | Gets distance fields (Lumen, DFAO), Nanite, Nanite displacement, RVT output and cooked collision. PMC has none of the first four (see §B2). | Python (Geometry Script create-static-mesh-asset) or C++ | The terrain becomes a per-map baked asset, not built at runtime. The sim grid is still the source. | **ADOPT NOW** (first step in §(a) #1) |
| World Partition + HLOD + Level Instances | Core; `Plugins/Editor/WorldPartitionHLODUtilities` (default on) | Production | Streaming and distant proxies. The repo's research note says maps of 8 km or less can stay resident (`docs/research/02-terrain-and-world.md`). | Python (WorldPartition builder commandlets) | Workflow complexity; one file per actor | **LATER** (only for the town and for maps over 8 km) |
| FastGeo streaming | `Plugins/Experimental/FastGeoStreaming` | Experimental | Faster streaming of static geometry | — | Needs World Partition | **SKIP** for now |
| PCG framework | `Plugins/PCG` (default on, v1.0) | Production since 5.7 [WEB] | Deterministic, seeded scatter: clutter, rubble, verge weeds, fence posts and wires along splines, hedges. Has a GPU execution path. | **Python can build graphs.** `UPCGGraph::AddNodeOfType / AddEdge` and `UPCGComponent::Generate` are BlueprintCallable [DISK `PCGGraph.h`, `PCGComponent.h`]. PCGPythonInterop (Beta) is on disk. | We already have a deterministic C++ dressing planner. PCG would be a second scatter system. Its density noise must be seeded from map data, never wall clock. | **TRIAL**. Use it for editor-time clutter and rubble passes on the look-dev street. Keep the sim-relevant dressing in C++. |
| PCG Biome Core / Sample | `Plugins/Experimental/PCGBiomeCore`, `PCGBiomeSample` | Experimental (v0.2) | Biome rules: forests, crop fields, ground scatter. Ships 235 sample assets: meshes, materials, a sample level. | BP/PCG | The sample content is Epic's and could be traced to its source. No "Megascans"/"Quixel" strings found in the binaries [DISK grep], but the provenance of its meshes is UNVERIFIED. | **SKIP the content.** Read the graphs as patterns only. |
| PCG Primitives | `Plugins/Experimental/PCGPrimitives` | Experimental | 483 example graphs: facade assignment rules, grids, parcels, fill-area-with-fitting-assets | PCG | Example graphs, mostly logic | **TRIAL** as a learning library: facade and parcel rules for the panel-block town |
| PCG Geometry Script interop | `Plugins/PCGInterops/PCGGeometryScriptInterop` | Beta | Run Geometry Script inside PCG: mesh booleans, sampling | PCG/Python | — | **LATER** |
| Procedural Vegetation Editor (PVE) | `Plugins/Experimental/ProceduralVegetationEditor` | Experimental. Epic: 5.7 assets are not compatible with 5.8 [WEB]. | Node-graph trees that come out as Nanite-foliage-ready skeletal assets with wind (DynamicWind) | Editor graph. Python coverage UNVERIFIED. | **Content flag:** ships presets (`PVE_Preset_Leaf_Tree_01..`, Spruce, Pine) and material functions named `MF_DefaultLit_Trunk_MS`, `MF_HealthSeason_MS`, `MSVTTextures/*`, `MF_MegaPlantAttributes`. The `_MS` and MegaPlant naming suggests Megascans/MegaPlants origin (UNVERIFIED). Epic's docs say PVE uses assets from Fab [WEB]. API churn between versions. | **SKIP** the presets and their textures. **LATER** for the graph with our own bark and leaf cards. |
| Water (rivers, lakes, ocean) | `Plugins/Experimental/Water`, `WaterAdvanced`, `WaterExtras` | Experimental | Rivers with flow, shoreline, and a single-layer water shading model | BP/C++ splines | Designed to carve Landscape; reported not to work with Mesh Terrain [WEB]. Experimental for years. | **LATER**. For a village stream or pond, a flat mesh with the `SingleLayerWater` shading model (core) is enough. |
| Puddles | No dedicated engine feature found. There is no wetness/puddle function under `Engine/Content/Functions` [DISK grep]. | — | Puddles come from the material (height-masked water layer), decals or RVT | Python material build | Own work | **ADOPT** as material work (see A3) |
| Spline Mesh component (roads, kerbs, rails, fences, hedges) | Core `Components/SplineMeshComponent.h`. Nanite spline meshes are allowed by default (`r.Nanite.AllowSplineMeshes=1`, read-only) [DISK]. | Production | Continuous kerbs, ditches, hedge rows and rail lines that bend with the terrain, without hand-cut pieces | C++/Python | Many components. Use one per segment or PCG spline sampler. | **ADOPT NOW** for kerbs, fences and walls along plots |
| Cable component | `Plugins/Runtime/CableComponent` (default on) | Stable descriptor | Verlet-sagging cables. Power and phone lines are a strong "real place" cue at 40–150 m. | C++/BP | CPU sim per cable. For static wires, a baked catenary spline mesh is cheaper. The repo already has wire shots (`run_wire_shots.ps1`). | **SKIP** for static wires (use a catenary mesh). **TRIAL** only for snapped, swinging wires after a hit. |
| Geometry Script (dynamic mesh) | `Plugins/Runtime/GeometryScripting` (Runtime + Editor modules) | No beta flag (v0.1). Production status UNVERIFIED. | Mesh booleans, remesh, simplify, UV, **MeshBakeFunctions** (bakes AO/normal/curvature textures), voxel ops, create StaticMesh assets | **Python: yes** (BlueprintCallable libraries; 40 headers [DISK]). C++ at runtime. | Editor bakes are cheap. Runtime booleans cost CPU per cut. | **ADOPT NOW** in the editor: terrain bake, AO/curvature bakes, damage-state cuts |
| Modeling Mode tools | `Plugins/Editor/ModelingToolsEditorMode` (Beta), `Runtime/MeshModelingToolset` (Beta) | Beta | Interactive tools. Most operations are reachable through Geometry Script instead. | Interactive tools are not cleanly scriptable (UNVERIFIED per tool) | — | **SKIP** (use Geometry Script) |
| Wave Function Collapse | `Plugins/Experimental/WaveFunctionCollapse` | Experimental | Tile synthesis (street furniture, facades) | BP | Toy-level | **SKIP** |
| Impostor Baker | `Plugins/Experimental/ImpostorBaker` | No flag | Octahedral impostors for far trees in the skirt | BP/Geometry Script | Mostly redundant with Nanite | **LATER** (only if tree counts in the skirt hurt) |
| GeoReferencing | `Plugins/Runtime/GeoReferencing` | No flag | Lat/long to world. Needed for SunPosition at real coordinates. | BP/C++ | — | **LATER** |
| SunPosition | `Plugins/Runtime/SunPosition` | No flag | Physically correct sun angle by date, time and latitude | BP/C++ | Trivial | **TRIAL**. Cheap way to get believable shadow directions per mission. |

### A2. Rendering

| Feature | On disk? | Status | At 40–150 m | Scriptable | Cost / risk | Verdict |
|---|---|---|---|---|---|---|
| Nanite (static) | Core | Production | Already used for buildings. Should also cover rubble, ruins, props and the baked terrain. | Python (`nanite_settings`) | — | **ADOPT** (extend) |
| Nanite tessellation / displacement | `r.Nanite.Tessellation` default 1 [DISK `NaniteCullRaster.cpp`]. `Plugins/Experimental/NaniteDisplacedMesh` (Beta). | Experimental in 5.4. 5.8 status UNVERIFIED. | Real relief on ploughed furrows, cobbles, rubble heaps and crater rims: the silhouette and self-shadow that a normal map lacks at grazing angles | Material plus mesh setting | GPU cost scales with screen area. Ground fills most of the frame here, so measure. Needs Nanite terrain (B2). | **TRIAL** after terrain bake |
| Nanite foliage (assemblies, voxels, skinned wind) | `r.Nanite.Foliage=0`, `r.Nanite.AllowAssemblies=0`, `r.Nanite.AllowVoxels=0`: all read-only project settings [DISK `NaniteResources.cpp`]. `Plugins/Experimental/DynamicWind` is described as "Extremely experimental". | Experimental (5.7) [WEB] | Dense tree canopies and hedges at full detail at any distance. Voxel mode for canopies seen from above. | Project ini plus assets | Turning it on is a shader-wide project switch. It is experimental, there are reports of Nanite-foliage CPU tick costs [WEB], and the asset format changed between 5.7 and 5.8. | **TRIAL** on one tree species in look-dev only |
| Nanite skinned meshes | `r.Nanite.AllowSkinnedMeshes=1` [DISK] | UNVERIFIED (forum: "most items still missing" [WEB]) | Soldiers at 40–150 m are about 20–60 px tall. Nanite gives them nothing visible. | — | — | **SKIP** |
| Lumen, software ray tracing | In use | Production | GI bounce from walls onto streets, sky occlusion in alleys | ini / post-process volume | Our terrain is likely absent from Lumen's distance-field scene (B2) | **ADOPT** (fix inputs) |
| Lumen Irradiance Field Gather ("Medium" GI, marketed as Lumen Lite / medium quality) | `GlobalIlluminationQuality@1` sets `r.Lumen.FinalGatherMethod=0` (Irradiance Field Gather; the source text says it targets mid-range PC) [DISK `BaseScalability.ini`, `Lumen.cpp`] | Beta per press [WEB]. One forum user calls it "not usable" [WEB]. | Big GI saving on a 2080 Ti | Scalability | Lower quality, possible light leaks | **TRIAL** as the Medium preset; measure against High |
| Lumen hardware RT | `r.Lumen.HardwareRayTracing=1` but needs `r.RayTracing=1` (default 0) [DISK] | Production | Better thin-object and off-screen accuracy | ini | A 2080 Ti is first-generation RT. BVH cost with thousands of instances. | **SKIP** for gameplay. Enable RT support only for capture (see path tracer). |
| MegaLights | `r.MegaLights.EnableForProject=0`. Source text: "requires Hardware Ray Tracing, and does not support Directional Lights" [DISK `MegaLights.cpp`]. | Production in 5.8 [WEB] | Many shadowed local lights: burning buildings, muzzle flashes, vehicle lights, night battles | Post-process / ini | Needs HW RT; cost on a 2080 Ti UNVERIFIED | **LATER** (night maps). Today's day scenes are lit by the sun. |
| Virtual Shadow Maps | In use | Production | Crisp building and tree shadows from 150 m | ini | Our SMRT override (B4) | **ADOPT** (already) |
| Substrate | `r.Substrate` source default 0, read-only. The project does not set it, so **Substrate is off** [DISK `RenderUtils.cpp`, PROJ]. | Production since 5.7; new 5.7 projects get it on [WEB] | Physically layered slabs: paint over plaster, dust over paint, a wet coat, rust under paint. Coverage-weighted mixing done right. | Python can create `MaterialExpressionSubstrate*` nodes (same API as now; per-node coverage UNVERIFIED) | Project-wide shader rebuild. Every scripted material must be ported. The GBuffer format changes, which costs bandwidth (exact cost UNVERIFIED). At 40–150 m most layering reads as albedo/roughness change, which the legacy model can blend. | **TRIAL** in a branch on the house material only. Do not switch the project on faith. |
| Runtime Virtual Texture (RVT) | Core `Components/RuntimeVirtualTextureComponent.h`, `VT/RuntimeVirtualTexture.h` [DISK] | Production | Bakes the ground's albedo/normal/roughness once into a VT. Roads, ruts, crater decals and paint all compose into it. Buildings, props and grass sample it to blend their bases into the ground (no hard seams), cheaply. | C++/Python (volume actor, material output node) | The PMC plugin source has no virtual-texture code, so whether a PMC can draw into an RVT is UNVERIFIED (likely no). Another reason for B2. | **ADOPT** after terrain bake |
| Mesh paint virtual texture | `VT/MeshPaintVirtualTexture.h`, `r.MeshPaintVirtualTexture.Support=true` [DISK]; `Plugins/MeshPainting` (default on) | Status UNVERIFIED | Per-object painted masks (soot, damp) stored without vertex density | Editor painting; scripting UNVERIFIED | — | **LATER** |
| Sparse Volume Textures (OpenVDB) | `Source/Editor/SparseVolumeTexture`, `r.SparseVolumeTexture*` [DISK]; `Interchange/Extensions/OpenVDB` (Experimental) | Experimental (5.3 notes) [WEB]; 5.8 status UNVERIFIED | Baked volumetric smoke columns or explosions from our own Blender/EmberGen-free simulations | Import by Python | Memory per frame of animation; streaming | **LATER** |
| Heterogeneous Volumes | `Components/HeterogeneousVolumeComponent.h`, `r.HeterogeneousVolumes=1` [DISK] | Beta in 5.7 [WEB] | Truly volumetric, shadow-casting smoke (Niagara Fluids grid or SVT) | C++/Niagara | Expensive for real time. Epic docs say these volumes "begin rendering when the path tracer is enabled", which suggests real-time support is limited [WEB]. | **TRIAL** for one hero smoke column; measure ms |
| Volumetric clouds, Sky Atmosphere, height fog with volumetric fog | In use (`level_rig.py`) | Production | Aerial perspective is the strongest depth cue at 150 m | Python (in use) | — | **ADOPT** (already) |
| Local Fog Volumes | `Components/LocalFogVolumeComponent.h` [DISK] | Production (UNVERIFIED for 5.8) | Ground mist in hollows, lingering battle haze over a street, dust after a collapse: cheap local density | C++/Python | Cheap | **ADOPT NOW** |
| Fog Screen Space Scattering | `r.Fog.ScreenSpaceScattering=1` (scalability) [DISK `FogSeparateComposition.cpp`]; new in 5.8 per forum [WEB] | UNVERIFIED | Fog that blurs and blooms bright sources (fires, sun through smoke) | ini | Already on by default if our scalability includes it | **TRIAL** (judge on/off in shots) |
| Local Exposure | `r.LocalExposure` plus post-process settings [DISK `SceneView.cpp`]. Not used [PROJ]. | Production | Keeps detail in dark alleys and bright sky at once, like a photo; avoids crushed shadows under eaves | Post-process volume from Python | Over-use looks HDR-tonemapped | **ADOPT NOW** (mild settings) |
| TSR | In use; history reduced to 100% (B4) | Production | Stable thin wires, fences, branches | ini | — | **ADOPT** (revisit setting) |
| DLSS / FSR / XeSS | **Not on disk.** No such plugin found; only NVIDIA Reflex and GeForceNOW under `Plugins/Runtime/Nvidia` [DISK]. | Third party | Performance headroom. A 2080 Ti supports DLSS Super Resolution but not frame generation (general knowledge, UNVERIFIED here). | Plugin | Third-party binaries; must not be committed to the public repo | **LATER** |
| Path tracer + Movie Render Graph | `Plugins/MovieScene/MovieRenderPipeline` (v1.3, no flag) [DISK]. Path tracer needs `r.RayTracing=1`; `r.RayTracing.EnableOnDemand` exists [DISK]. OptiX/OIDN denoisers: `Plugins/Experimental/OptiXDenoise`, `OpenImageDenoise`. | MRG production in 5.8 [WEB] | Ground-truth reference frames of our own scene to judge Lumen and materials against, without any outside photo licence issue | Python plus command line (`-MoviePipelineConfig`) | Turning on RT support costs shader compile time and possibly memory (UNVERIFIED) | **ADOPT NOW** (capture-only) |
| Buffer visualisation, lighting-only, Lumen/Nanite/VSM views | Core | Production | Diagnosis: is a surface too bright in albedo or in light? | Console (`viewmode lightingonly`, `r.Lumen.Visualize.*`, `ShowFlag.VisualizeMeshDistanceFields`) | — | **ADOPT NOW** in the capture shot list |
| Neural rendering / post | `Plugins/Experimental/NeuralRendering` | Experimental | — | — | — | **SKIP** |
| Color Correct Regions | `Plugins/Experimental/ColorCorrectRegions` | No flag | Local grading per volume | BP | Cosmetic hack | **SKIP** |

### A3. Materials and textures made in engine

| Feature | On disk? | Status | At 40–150 m | Scriptable | Cost / risk | Verdict |
|---|---|---|---|---|---|---|
| Engine material functions: Texture_Bombing, TextureBomb_SingleSample, WorldAlignedTexture/Normal/Blend, MacroUVs, DetailTexturing, CameraDepthFade | `Engine/Content/Functions/Engine_MaterialFunctions01/Texturing/*`, `.../AlphaBlend/WorldAlignedBlend`, `.../Engine_MaterialFunctions02/MacroUVs` [DISK] | Production | **Anti-tiling.** Tiling repeats are the most visible CG tell on fields, roofs and plaster at this distance. Macro variation breaks up large fields; world-aligned blends give moss and soot on upward faces. | Python: `MaterialExpressionMaterialFunctionCall` with a function path | A few extra samples | **ADOPT NOW** |
| BaseMaterial plugin (unified function library) | `Plugins/BaseMaterial` (Beta, default on) [DISK] | Beta | `MF_Coordinate_CellBombing`, `MF_ResolveCoordinateFrame_HexTile_*`, `TextureVariation_*`, `Biplanar/Triplanar/Octaplanar`, `MF_Blend_HeightMask2/3`; material-layer blends `MLB_WorldHeight`, `MLB_DirectionalMask`, `MLB_MeshPaint` | Same | Beta | **ADOPT NOW**. Hex-tile or variation UVs for the ground and walls; height-mask blends. |
| Wetness, snow, puddle functions | None found under `Engine/Content/Functions` or in the BaseMaterial function list [DISK grep] | — | Rain and wet streets are a major realism lever | Own material function | Own work | **ADOPT** (write one `MF_Weather`: darken albedo, lower roughness, height-masked puddles; driven by a material parameter collection) |
| Material Layers | Core; BaseMaterial ships `Layers/`, `Blends/` | Production | Layered paint/plaster/dirt stacks per instance | Python can set layer stacks (coverage UNVERIFIED) | Editor UX heavy; compile cost | **TRIAL** (versus our master-material lerps) |
| TextureGraph | `Plugins/TextureGraph`, version "1.0 Beta" [DISK] | Beta | Procedural texture authoring in engine (blur, height blend, PBR outputs) | **Partly.** Python/BP can set parameters and run render/export (`TG_BlueprintFunctionLibrary`, `TG_AsyncRenderTask/ExportTask` [DISK]). Graph construction (`UTG_Graph::Connect`) is C++ only (`UE_API`, not a UFUNCTION). | Graphs are binary and Claude cannot read them; graph building needs C++. Blender/Python texture generation already works. | **SKIP** as an authoring tool. Our generators stay in Python/Blender. |
| Per-instance custom data | In use (`SetCustomData`, 3 files) [PROJ] | Production | Per-house tint, age, dirt, damage state without new materials | C++ | — | **ADOPT** (extend to every HISM: buildings, walls, cars) |
| Decals: DBuffer and mesh decals | Core; `ApplyDBuffer`, `StaticMeshDecal` functions [DISK]; `r.DBuffer` [DISK]; ground decals in use [PROJ] | Production | Soot over windows, bullet pocks, water streaks under sills, oil stains, road patches | C++/Python | Overdraw per decal; DBuffer must be on (default on, UNVERIFIED for our ini) | **ADOPT NOW** on buildings (mesh decals for streaks) |
| Render targets for dirt/track maps | Core (`UKismetRenderingLibrary::DrawMaterialToRenderTarget`, Canvas) | Production | **Persistent battle marks.** Tyre and track ruts, foot paths across fields, crater scorch and darkened earth, drawn at runtime from sim events into a map-sized mask that the terrain material reads. Thousands of marks cost nothing after drawing. | C++ | Must stay cosmetic (rule 3); resolution versus map size, e.g. 4096² over 2 km is about 0.5 m/texel | **ADOPT NOW** |
| Blueprint material texture nodes | `Plugins/Editor/BlueprintMaterialTextureNodes` | No flag | Editor helpers to bake materials to textures | BP/Python | — | **LATER** |

### A4. Destruction and effects

| Feature | On disk? | Status | At 40–150 m | Scriptable | Cost / risk | Verdict |
|---|---|---|---|---|---|---|
| Chaos Geometry Collections | `Plugins/Experimental/GeometryCollectionPlugin` (Beta); engine module `Source/Runtime/Experimental/GeometryCollectionEngine` (incl. `GeometryCollectionISMPoolComponent`, `DamagePropagationData`) [DISK] | Beta | Physically breaking walls and roofs into pieces | C++ | **Cost** grows with active rigid bodies; the repo already decided "kept to cosmetic debris with a cap and frozen" (`docs/research/37-destruction.md:91`) | **TRIAL** for hero collapses only. Piecewise damage stays sim-driven module swaps (ruin kit). |
| Fracture editor / PlanarCut | `Plugins/Experimental/Fracture` (Beta), `PlanarCutPlugin` (Beta) | Beta | Voronoi/planar pre-fracture of our own wall meshes | **No Python**: no BlueprintCallable in Fracture or PlanarCut sources [DISK grep]. The PlanarCut C++ API is usable from an editor module. | Needs a C++ editor helper | **TRIAL** via C++ in ContentionEditor |
| Dataflow (non-destructive GC authoring) | `Plugins/Dataflow` (default on), `Experimental/GeometryDataflow` | **Production in 5.8** [WEB] | Scriptable fracture recipe as a graph asset | Graph asset; Python graph building UNVERIFIED | Binary graphs | **LATER** |
| Chaos Cache (record/playback) | `Plugins/Experimental/ChaosCaching` (Experimental) | Experimental | Record a collapse once, then play it back cheaply and deterministically-looking | BP/C++ | Experimental; memory per cache | **TRIAL** with GC |
| Field System | `Plugins/Experimental/FieldSystemPlugin` (descriptor has a JSON trailing comma; flags not read) | UNVERIFIED | Strain fields for blasts | C++ | — | **LATER** |
| Chaos-to-Niagara | `Plugins/Experimental/ChaosNiagara` (Beta, default on) | Beta | Dust and debris spawned from fracture events | Niagara | Needs both | **LATER** |
| Niagara (core) | `Plugins/FX/Niagara` (default on) | Production | **Not used today.** GPU sprites with lit flipbooks for smoke, fire, dust, sparks; ribbons for tracers; mesh particles for debris; one system per type with pooling. Lumen-lit translucency. | Systems are binary assets. A C++ data interface and parameters drive them. Python creation of emitters is limited (UNVERIFIED). | Learning curve; assets not readable by Claude. Our ISM VFX is readable and deterministic. | **ADOPT NOW** for smoke, fire and dust only (where ISM puffs look like geometry). Keep ISM for tracers and flashes. |
| Niagara Data Channels | `Plugins/FX/Niagara/Source/Niagara/Public/NiagaraDataChannel*.h` [DISK] | Status UNVERIFIED (production per earlier research, `docs/research/23-combat-vfx.md`) | One batched system receives thousands of impact events from C++ | C++ | — | **ADOPT** with Niagara |
| Niagara Fluids | `Plugins/FX/NiagaraFluids` (Beta); content ships `FluidEffectType`, materials, data channels [DISK] | Beta | Real-time 2D/3D gas sims are too dear for gameplay. **Offline: simulate our own smoke and fire, then bake to flipbooks (Niagara Baker) or SVT.** Self-made, traceable to nothing. | Editor | GPU heavy live | **ADOPT NOW** as an offline flipbook generator; **SKIP** live |
| Niagara Nanite renderer | `Plugins/FX/NiagaraNanite` (Experimental) | Experimental | Nanite debris chunks as particles | — | — | **LATER** |
| Niagara sim caching | `Plugins/FX/NiagaraSimCaching` (default on) | No flag | Record sims for sequencer captures | — | — | **LATER** |
| Dynamic mesh booleans at runtime | GeometryScripting `MeshBooleanFunctions.h` (runtime module) [DISK] | See Geometry Script | Holes punched where shells hit | C++ | CPU per cut, loss of Nanite on the cut mesh (dynamic meshes are not Nanite; UNVERIFIED in 5.8), collision rebuild | **SKIP** at runtime. **ADOPT** in the editor for pre-cut damage states. |
| Piecewise building destruction in shipped UE games | — | — | Patterns other games use (UNVERIFIED as UE5-specific): pre-authored damage states and modular wall panels swapped per hit; GC only on the destroyed piece; debris as instanced meshes that settle and freeze | — | — | Our ruin kit and construction records (#706/#712) already follow this pattern. Keep it. |

### A5. Characters and crowds

| Feature | On disk? | Status | At 40–150 m | Scriptable | Cost / risk | Verdict |
|---|---|---|---|---|---|---|
| Mass Entity / MassGameplay / MassCrowd / ZoneGraph | `Plugins/Runtime/MassGameplay` (Exp 0.4), `Plugins/AI/MassCrowd` (Exp 0.4), `Runtime/ZoneGraph` (Exp) | Experimental | Visualisation LOD and instanced representation for hundreds of agents | C++ | **Our sim lives in simcore.** Mass's simulation half duplicates it; only its representation half helps. | **LATER** (representation processors only, if soldier count hurts) |
| Instanced Skinned Mesh + AnimBank / AnimSequenceTransformProvider | `Components/InstancedSkinnedMeshComponent.h`, `Animation/AnimBank.h`, AnimSequenceTransformProvider in AnimGraph [DISK] | Epic staff: "early development… pre-experimental"; 5.8 recommendation is Mass + ISKM + AnimSequenceTransformProvider [WEB] | One draw for a squad of animated soldiers | C++ | Forum reports of game-thread spikes and a GPU memory leak in 5.8 [WEB] | **LATER** |
| AnimToTexture (vertex animation textures) | `Plugins/Experimental/AnimToTexture` (Exp v2.1), with sample `Characters/` content [DISK] | Experimental | Soldiers as ISM with baked VAT: hundreds at near-zero CPU cost | Editor bake (BP/Python on the AnimToTexture data asset, UNVERIFIED) | Loses blending and IK; the sample characters are Epic's (do not use) | **TRIAL** only if a frame-time measurement shows soldier ticking is the bottleneck |
| Animation Budget Allocator / Significance Manager | `Plugins/Runtime/AnimationBudgetAllocator`, `SignificanceManager` | No flag | Throttle soldier anim ticks by distance and on-screen size | C++ | Cheap | **ADOPT** when soldier count rises (one component swap) |
| Mutable (kit variation) | `Plugins/Mutable` (Beta), plus Experimental extensions | Beta | Mix-and-match uniforms, kit and helmets into merged meshes | Editor graphs (binary) | Heavy system for a 20–60 px soldier | **SKIP**. Per-instance colour and 3–4 mesh variants are enough at this distance. |
| Skeletal Merging | `Plugins/Runtime/SkeletalMerging` | No flag | Merge kit pieces into one mesh at runtime | BP/C++ | — | **LATER** |
| IK Rig / Retargeter | `Plugins/Animation/IKRig` | Production (UNVERIFIED) | Foot placement on slopes is visible at 40 m on hillsides | Python (retarget batch) | — | **LATER** |
| Motion matching (PoseSearch) | `Plugins/Animation/PoseSearch` | — | Invisible at this distance | — | — | **SKIP** |

### A6. Vehicles

| Feature | On disk? | Status | At 40–150 m | Scriptable | Cost / risk | Verdict |
|---|---|---|---|---|---|---|
| Chaos Vehicles | `Plugins/Experimental/ChaosVehiclesPlugin` (Experimental) | Experimental | Suspension bounce and body roll | C++ | Physics would fight the deterministic sim (rule 2, rule 3) | **SKIP**. Kinematic placement from the sim, plus cosmetic suspension: sample 4 ground heights for pitch and roll, add a spring in presentation. |
| Chaos Modular Vehicle, Mover, Chaos Mover | `Experimental/ChaosModularVehicle`, `Mover*`, `ChaosMover` | Experimental | — | — | Same conflict | **SKIP** |
| Track and wheel animation | No dedicated engine feature found | — | Track tread scrolls via a material panner driven by sim speed; wheels via bone or component rotation | C++ | Own work | **ADOPT** (cheap) |
| Track marks on ground | Via render-target mask (A3) or decals | — | Persistent ruts across fields | C++ | — | **ADOPT** with A3 render targets |

### A7. Import and automation

| Feature | On disk? | Status | Use | Scriptable | Cost / risk | Verdict |
|---|---|---|---|---|---|---|
| Interchange (glTF/FBX) | `Plugins/Interchange/Runtime`, `Editor`, `Assets` (default on) | Production (stable descriptor) | Import with extra UV sets, vertex colour, and material instances made by a pipeline asset. Python can subclass pipelines. glTF is a cleaner Blender export than FBX. | Python (Interchange pipelines) | Changing the import path for every asset | **TRIAL** (one asset class via glTF + Python pipeline) |
| Python editor scripting | `Plugins/Experimental/PythonScriptPlugin` (Beta) | Beta | Already the backbone | — | Limits (verified above): no Fracture API, no TextureGraph graph building. Niagara and Material Layers coverage UNVERIFIED. | **ADOPT** (already). Add C++ editor helpers in ContentionEditor where Python stops. |
| Commandlets / `-run=pythonscript` | Core | Production | Headless asset builds | CLI | — | **ADOPT** (already, presumably) |
| Functional tests + screenshot comparison | `Plugins/Tests/FunctionalTestingEditor`, `Source/Developer/ScreenShotComparison*`, `FunctionalTesting` [DISK] | Production | `AFunctionalTest` with `TakeAutomationScreenshot` stores ground-truth images and diffs new runs against them. That is automatic look-regression in CI on the home server. | C++/BP/CLI (`-ExecCmds="Automation RunTests ..."`) | GPU nondeterminism. Needs a tolerance and a fixed `r.` set. | **ADOPT NOW** |
| Gauntlet / AutomatedPerfTesting | `Plugins/Experimental/Gauntlet` (Beta), `Performance/AutomatedPerfTesting` (Experimental) | Beta/Exp | Scripted perf captures with CSV | CLI | Setup effort | **TRIAL** (frame-time gate per PR) |
| Movie Render Queue/Graph from command line | `Plugins/MovieScene/MovieRenderPipeline` | Production (MRG, 5.8) [WEB] | Deterministic high-quality stills with temporal sample accumulation; path tracer frames | Python/CLI | — | **ADOPT NOW** for reference frames |
| Deterministic capture cvars | Core | — | `r.TemporalAA` history reset, fixed `t.MaxFPS`, `-benchmark -fixedtimestep`, fixed exposure (already present) | CLI | — | **ADOPT** |
| MCP / AI toolsets | `Plugins/Experimental/ModelContextProtocol`, `Toolsets/PCGToolset`, `NiagaraToolsets` | Experimental | Lets an assistant drive the editor (PCG, Niagara) | MCP | Experimental. **Could give Claude a way to read and write Niagara and PCG graphs**, which are binary today. | **TRIAL** (Claude-workflow payoff, not a visual one) |

### A8. Performance and diagnosis

| Feature | On disk? | Status | Use | Verdict |
|---|---|---|---|---|
| Unreal Insights, `stat gpu/unit/rhi`, `ProfileGPU`, `r.ProfileGPU` | Core; Niagara/Mass/Chaos/World Streaming Insights plugins on disk | Production | Per-pass GPU timing (already used for #609) | **ADOPT** (already) |
| Nanite/Lumen/VSM/HLOD visualisation | Core | Production | Overdraw, Lumen scene coverage, VSM page cost | **ADOPT NOW** in the capture list |
| Scalability groups, device profiles | `BaseScalability.ini`, `BaseDeviceProfiles.ini` [DISK] | Production | Our own `DefaultScalability.ini` with a "2080 Ti / 60 fps" preset, instead of `[SystemSettings]` overrides | **ADOPT NOW** |
| ExternalGPUStatistics | `Plugins/Runtime/ExternalGPUStatistics` (Experimental) | Experimental | Vendor GPU utilisation | **LATER** |
| RenderDoc / PIX plugins | `Plugins/Developer/RenderDocPlugin`, `PixWinPlugin` | — | Frame capture | **ADOPT** on demand |

---

## B. Features we already use badly or with wrong defaults

1. **Bridge (Megascans Link) and Fab are on by default.** `Plugins/Bridge/Bridge.uplugin` and `Plugins/Fab/Fab.uplugin` both have `EnabledByDefault: true` [DISK]. Contention.uproject does not disable them [PROJ]. `Plugins/MegascansPlugin/Content/MSPresets` (21 Megascans master materials and textures) sits on disk. Nothing stops a session from importing Megascans or Fab content, which the project's rule forbids.
   - Fix: add `{"Name":"Bridge","Enabled":false}` and `{"Name":"Fab","Enabled":false}` to the `.uproject`.
   - Add a CI or import-script check that no asset references `/MSPresets/`, `/Bridge/` or `/Fab/`.

2. **The terrain is a ProceduralMeshComponent, so it probably drops out of Lumen's distance-field scene.**
   - The PMC plugin source has no distance-field, Lumen-card, Nanite or virtual-texture code (grep returned nothing) [DISK].
   - With software Lumen and `r.GenerateMeshDistanceFields=True`, buildings get SDFs and the ground does not. Ground bounce and occlusion then come only from screen traces, which vanish at screen edges and under the camera tilt. Sky occlusion (DFAO) at building bases is also affected. Inferred from source; **verify** with `r.Lumen.Visualize.Mode` / `ShowFlag.VisualizeMeshDistanceFields` on the battle map.
   - The PMC also blocks RVT (likely), Nanite displacement and cooked collision (it cooks at runtime with `bUseAsyncCooking`).
   - Fix: bake the terrain to per-map static meshes (Nanite, distance fields).

3. **Materials are built node by node with no engine functions.** Only `DitherTemporalAA` is referenced [PROJ]. The engine ships tested anti-tiling (`Texture_Bombing`, BaseMaterial `HexTile`/`TextureVariation`/`CellBombing`), macro-variation and world-aligned functions [DISK]. Each hand-rebuilt equivalent costs review rounds and is likely worse.

4. **Global `[SystemSettings]` overrides cap quality at every scalability level, captures included.** `r.Shadow.Virtual.SMRT.RayCountDirectional=4` and `r.TSR.History.ScreenPercentage=100` live in `DefaultEngine.ini [SystemSettings]` [PROJ]. Engine Epic is 8 rays [DISK `BaseScalability.ini`], and the TSR history default is 200% (per the #609 comment).
   - Reference and look-judging captures therefore run at the reduced settings.
   - Halved TSR history hurts exactly the thin geometry that sells realism at 40–150 m: wires, fences, branches, aerials.
   - Fix: move both into a project `DefaultScalability.ini` level, and have the capture launcher raise them.

5. **No ray-tracing support compiled in.** `r.RayTracing` is unset (default 0) [DISK/PROJ]. That rules out the path tracer for reference frames, MegaLights, and HW-Lumen comparisons. `r.RayTracing.EnableOnDemand` exists [DISK]: support can be compiled in and left off at runtime. Measure the shader-compile and memory cost first (UNVERIFIED).

6. **Substrate is off while 5.7+ defaults new projects to it** [WEB; `r.Substrate` source default 0, the project does not set it]. That is not wrong, but it should be a recorded decision (ADR), not an accident of project age.

7. **Smoke and fire are opaque instanced meshes.** `AContentionSmokePlume` and `UContentionVfxComponent` use ISM with custom data [PROJ]. Fine for flashes and tracers. For smoke this gives hard silhouettes and no self-shadowing or soft lighting, and smoke columns are the dominant battle read from 100 m.

8. **`GameDefaultMap` / `EditorStartupMap = /Engine/Maps/Templates/OpenWorld`** [PROJ]. That is an engine template (World Partition plus landscape). It is harmless when every launch names a map, but a bare `-game` run loads an engine sample world. Point it at the look-dev map.

---

## (a) Fifteen highest-payoff adoptions for realism at 40–150 m, in order

1. **Bake terrain to Nanite static meshes per map** (unlocks 2, 3, 5, 10 and fixes Lumen ground). First step: run the battle map with `r.Lumen.Visualize.Mode 1` and `ShowFlag.VisualizeMeshDistanceFields 1` and capture whether the ground appears. Then write `tools/unreal/bake_terrain.py`, which uses Geometry Script `CreateNewStaticMeshAssetFromMesh` on one map's chunks, with Nanite and distance fields on.
2. **Anti-tiling and macro variation in the ground and wall materials** (engine `Texture_Bombing` / BaseMaterial `MF_ResolveCoordinateFrame_HexTile_*` / `MacroUVs`). First step: in the M_Terrain builder, replace one class's texture sample with a `MaterialExpressionMaterialFunctionCall` to the BaseMaterial hex-tile function. Compare a 90 m shot before and after.
3. **Runtime render-target battle-marks map** (ruts, foot paths, scorch, crater earth), read by the terrain material. First step: a `UTextureRenderTarget2D` of 2048² over the slice map, with one `DrawMaterialToRenderTarget` call per sim vehicle-move event, sampled in M_Terrain as a darkening/roughness mask.
4. **Runtime Virtual Texture for the ground**, so roads, decals and paint compose once and buildings, walls and props blend into the ground at their bases. First step: after step 1, add one `ARuntimeVirtualTextureVolume` plus an RVT output node to M_Terrain on the look-dev street. Have the house material sample it for a 30 cm base blend.
5. **Niagara smoke and fire with self-made flipbooks baked from Niagara Fluids.** First step: enable nothing new (Niagara and NiagaraFluids are already on by default). Simulate one smoke column in a Fluids 3D grid offline, bake an 8×8 flipbook with the Niagara Baker, and render it on a GPU sprite emitter beside the current ISM plume in `run_vfx_shots.ps1`.
6. **Weather material function (wet, puddles, damp streaks)** driven by a material parameter collection. First step: write `MF_Weather` in the Python material builder: wetness darkens albedo by 0.6–0.8, roughness goes to 0.1, and puddles are masked by height and flatness. Apply it to the street ground and one wall.
7. **Building decals**: soot over openings, water streaks under sills, bullet pocks, all as mesh or DBuffer decals placed from construction records. First step: a C++ pass in `ContentionDecals.cpp` that places one soot decal above every opening of a burning or burned building state.
8. **Local Exposure plus Local Fog Volumes** (mist in hollows, battle haze, collapse dust). First step: set `local_exposure_highlight_contrast_scale` / `shadow_contrast_scale` to about 0.8 in `level_rig.py`'s post-process volume, and spawn one `LocalFogVolume` over the street; shoot the pair.
9. **Path-traced reference frames through Movie Render Graph.** First step: in a branch, set `r.RayTracing=1` and `r.RayTracing.EnableOnDemand=1`, measure editor load and memory, then render one look-dev camera path-traced next to the Lumen frame.
10. **Nanite displacement on ground and rubble** (furrows, cobbles, crater rims). First step: after step 1, add a displacement map to the ploughed-field class only, and measure GPU ms at 90 m.
11. **Spline meshes for kerbs, garden walls, fences and hedges** (follow the terrain, no seams). First step: one C++ helper that lays `USplineMeshComponent`s along a plot boundary from the dressing plan, used for one fence type.
12. **Screenshot-comparison functional tests for the look.** First step: one `AFunctionalTest` on the look-dev map that takes `TakeAutomationScreenshot` from the 90 m camera, run from the home-server CI with a fixed exposure and a fixed cvar set.
13. **Per-instance custom data on every instanced class** (age, dirt, tint, damage) plus Geometry Script AO/curvature bakes for edge wear. First step: run `MeshBakeFunctions` on the r20 house mesh to bake a curvature map, and use it as the edge-wear mask in the house material.
14. **Nanite foliage trial on one tree species** (our own meshes, not PVE presets). First step: in a throwaway branch, set `r.Nanite.Foliage=1`, `r.Nanite.AllowAssemblies=1` and `r.Nanite.AllowVoxels=1`, then import one self-built tree as a Nanite assembly and compare canopy read and ms at 150 m.
15. **Substrate trial on the house material** (dust and wet coats as layered slabs). First step: in a branch, set `r.Substrate=1`, rebuild only the house material with Substrate slab nodes, and measure GPU ms and the visible difference at 90 m before any project-wide decision (ADR).

Also do now, though it is not a realism item: disable **Bridge** and **Fab** in the `.uproject` (§B1).

---

## (c) What I could not verify

- **5.8 release notes text.** The dev.epicgames.com 5.8 notes page returned only a title and an empty table of contents to the fetcher. 5.8 statuses come from Epic's forum announcement (MegaLights, Movie Render Graph, Dataflow: Production-Ready) and press (Mesh Terrain experimental; Lumen medium/"Lite" beta).
- **5.8 maturity of:** Nanite tessellation, Nanite skinned meshes, Sparse Volume Textures, Niagara Data Channels, Geometry Script, IK Rig, Local Fog Volumes, Mesh Paint VT, Fog Screen Space Scattering. All of these exist on disk; their labels are unconfirmed.
- **Whether PMC terrain is really absent from Lumen's scene.** The inference comes from the PMC plugin source having no SDF or card code. It needs the visualisation check in (a) #1.
- **Whether a PMC can draw into an RVT.** There is no VT code in the PMC plugin; not tested.
- **Provenance of the PVE presets and PCGBiomeSample meshes.** The binaries have no "megascans"/"quixel" strings, but the PVE material names (`*_MS`, `MSVTTextures`, `MegaPlantAttributes`) suggest MegaPlants origin, and Epic's docs say PVE uses Fab assets. Treat both as off-limits.
- **Real GPU cost on a 2080 Ti** of: Heterogeneous Volumes, MegaLights (HW RT), Nanite foliage/voxels, Substrate, Nanite displacement over a ground-filling view. Nothing was run.
- **Python coverage** for Niagara emitter authoring, Material Layer stacks, Dataflow graph building and the AnimToTexture bake. Not checked in source.
- **Cost of compiling ray-tracing support** (`r.RayTracing=1` with EnableOnDemand) on shader count and memory.
- **Nine descriptors failed strict JSON parsing** (trailing commas), so their beta/experimental flags were not read: `FieldSystemPlugin`, `MeshLODToolset`, `StaticMeshEditorModeling`, `NiagaraMRQ`, `ZoneGraphAnnotations`, `PCGExternalDataInterop`, `PythonAutomationTest`, `HairModelingToolset`, `UAFMass`.
- **DLSS on a 2080 Ti** (Super Resolution yes, frame generation no) is general knowledge, not checked against NVIDIA's current UE 5.8 plugin.
- **Piecewise building destruction in shipped UE5 RTS games.** The pattern described (authored damage states plus GC on the broken piece) is common practice, but I did not confirm it for named titles.

## Sources

- [Unreal Engine 5.8 Released (forum announcement)](https://forums.unrealengine.com/t/unreal-engine-5-8-released/2729274)
- [UE 5.8 release notes (page returned no text)](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-engine-5-8-release-notes)
- [Unreal Engine 5.8 is now available](https://www.unrealengine.com/en-US/news/unreal-engine-5-8-is-now-available)
- [80.lv: UE 5.8 out with optimisation improvements and Mesh Terrain](https://80.lv/articles/unreal-engine-5-8-is-out-today-with-big-optimization-improvements-and-mesh-terrain/)
- [PC Gamer: UE 5.8 launches with Lumen Lite option](https://www.pcgamer.com/software/unreal-engine-5-8-launches-with-improved-terrain-and-vegetation-tools-a-lumen-lite-option-for-faster-global-illumination-and-for-the-times-we-now-live-in-an-open-standard-plugin-for-llm-systems/)
- [What is Mesh Terrain? (Epic docs)](https://dev.epicgames.com/documentation/unreal-engine/mesh-terrain-in-unreal-engine?lang=en-US)
- [Knowledge Base: Introduction to Mesh Terrain](https://forums.unrealengine.com/t/knowledge-base-introduction-to-mesh-terrain/2707493)
- [Unreal Engine 5.7 is now available (PCG and Substrate production-ready; MegaLights beta)](https://www.unrealengine.com/news/unreal-engine-5-7-is-now-available)
- [UE 5.7 release notes](https://dev.epicgames.com/documentation/unreal-engine/unreal-engine-5-7-release-notes)
- [Digital Production: UE 5.7 foliage, PCG and in-editor AI](https://digitalproduction.com/2025/11/12/unreal-engine-5-7-foliage-pcg-and-in-editor-ai/)
- [Procedural Vegetation Editor (Epic docs)](https://dev.epicgames.com/documentation/unreal-engine/procedural-vegetation-editor-in-unreal-engine)
- [Heterogeneous Volumes (Epic docs)](https://dev.epicgames.com/documentation/en-us/unreal-engine/heterogeneous-volumes-in-unreal-engine)
- [Forum: AnimBank and Instanced Skinned Mesh Component](https://forums.unrealengine.com/t/animbank-and-instanced-skinned-mesh-component/2734825)
- [Forum: Mass crowds using SkinnedMeshInstance leak GPU memory (5.8)](https://forums.unrealengine.com/t/mass-crowds-using-skinnedmeshinstance-leak-gpu-memory-every-wave-of-spawned-and-killed-entities-permanently-grows-the-animation-track-pool-5-8/2742508)
- [Forum: Status of skinned meshes and Nanite support](https://forums.unrealengine.com/t/status-of-skinned-meshes-and-metahuman-and-nanite-support/2835575)
- [Forum: Nanite Foliage CPU cost in USkinnedMeshComponent::TickComponent](https://forums.unrealengine.com/t/nanite-foliage-tanks-cpu-performance-in-uskinnedmeshcomponent-tickcomponent/2699677)
