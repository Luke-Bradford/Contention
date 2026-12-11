# Unreal 5.8: scripting, materials, instancing, features, budgets, forbidden content

Tags and gates: see SKILL.md. Unreal only presents; the sim owns state. Everything under `Source/`, `Config/`,
`tools/unreal/` and `Contention.uproject` is unreal-lane work.

## 1. Scripting

- Properties through `set_editor_property` [doc]. Post Process Volume: set each value's `override_<name>` flag true;
  read `settings`, change it, write it back with `set_editor_property("settings", pp)` every time [doc; practice].
- Masters built once by script with `unreal.MaterialEditingLibrary` (`create_material_expression`,
  `connect_material_expressions`, `connect_material_property`, `set_material_usage`, `recompile_material`,
  `layout_material_expressions`) [disk]; then parameters and custom data only.
- Use engine functions through `MaterialExpressionMaterialFunctionCall` instead of rebuilding them node by node:
  `WorldAlignedTexture`, `WorldAlignedBlend`, `MacroUVs`, `DetailTexturing`, `Texture_Bombing`, `CameraDepthFade`; the
  BaseMaterial hex-tile coordinate frames and `MF_Blend_HeightMask2`/`3` [disk]. Today the scripts use only
  `DitherTemporalAA` [disk]. Function pins are not visible to Claude: list them first (Q28).
- Headless: `-run=pythonscript -script=...` loads no level by itself; `-ExecutePythonScript` starts the full editor
  [doc]. Asynchronous work (PCG generation, streaming, shader compiles) needs the editor ticking (a Slate pre-tick
  callback, `unreal.register_slate_pre_tick_callback` [disk]) and polling until the result exists [practice].
- Where Python stops (Landscape creation, PlanarCut fracture, TextureGraph graphs), a C++ editor helper is the route.
- Restart-required cvars go in `Config/DefaultEngine.ini`; runtime ones through the capture launcher.

## 2. Masters and variation

- One master per surface family. Per-building variation from Custom Primitive Data, per-instance variation from
  `PerInstanceCustomData` with `NumCustomDataFloats` set before instances are added [disk; practice]; suggested floats
  0-3: seed, tint, weather exposure, state [estimate]. Written from C++ when the sim state changes. No material
  instance per building (run 20 has one per building per set [disk]); the pipeline's one instance per layer per asset
  stays (`surfaces.md` section 1).
- Wetness: one material parameter collection value read by ground, walls, roofs and vehicles.
- Substrate is off [disk]; any use is a branch trial on one material with frame time logged (Q13).

## 3. Nanite and instancing (log the choice per family; check with `r.Nanite.Visualize overdraw` on the worst pan)

| Family | Representation |
|---|---|
| Building shells, rubble, ruins, static props | Nanite, opaque [doc]; the street importer turns Nanite on above 20,000 triangles [disk] |
| Glass, translucent parts | separate non-Nanite meshes (Nanite takes opaque and masked only) [doc] |
| Vehicles and moving parts | mesh LODs, non-Nanite [disk: today] |
| Soldiers | skeletal meshes; Nanite skinning gives nothing visible at 12-46 px [estimate] |
| Trees, hedges, grass | `vegetation.md` section 4 |

Near-coplanar layers draw twice: check overdraw [doc]. Clamp `MaxWorldPositionOffsetDisplacement` on WPO materials
[doc]. Buildings stay one identifiable actor each so the sim can swap damage states; HLOD only for non-interactive
far groups [estimate]. Small or moving props: Affect Distance Field Lighting off [estimate].

## 4. Destruction

Persistent state: sim-owned damage-state mesh swaps (intact, damaged, ruin) built from the construction data and
pre-cut offline (Blender Boolean `EXACT`, or Geometry Script booleans in the editor) [disk]. Transition: a short,
seeded, cosmetic debris burst settling into static rubble, with a lifetime cap [disk: `docs/research/37-destruction.md`].
Never one geometry collection per building; for a hero collapse, one per repeatable element rendered through its root
proxy until it breaks [practice], watertight [doc]. Broken openings show the structure behind the skin.

## 5. Engine features and forbidden content

| Feature | Status here | Use |
|---|---|---|
| BaseMaterial functions, engine material functions | enabled by default (BaseMaterial beta) [disk] | now |
| Geometry Script (editor) | pulled in by an enabled-by-default plugin [disk] | bakes, pre-cut damage; terrain only after an ADR |
| PCG | enabled by default [disk] | instancing our own placements; trial |
| Niagara | enabled by default [disk] | smoke, fire, dust |
| Spline meshes, DBuffer decals, Local Fog Volumes, render targets | core [disk] | now |
| Cable component | enabled by default [disk] | only for wires that swing after a hit; static wires are catenary meshes |
| Movie Render Graph (`MovieRenderPipeline`) | not enabled [disk] | reference stills; enable in `Contention.uproject` (unreal lane) |
| Functional screenshot tests (`FunctionalTestingEditor`) | not enabled [disk] | look regression; enable (unreal lane) |
| Niagara Fluids | beta, not enabled [disk] | offline flipbooks; enable (unreal lane) |
| Impostor Baker | not enabled; Blueprint and Editor Utility Widget content only [disk] | far tree belts; enable, then prove a headless call (Q30) |
| SunPosition | not enabled [disk] | sun direction per mission; enable (unreal lane) |
| Geometry collections, Fracture, Chaos Cache | beta or experimental, not enabled [disk] | hero collapses only, trial |
| Hardware Lumen, path tracer, MegaLights | need ray tracing compiled in (`r.RayTracing` default 0) [disk] | Q1 |
| Nanite displacement, Nanite Foliage, Substrate, Lumen "Lite" | experimental or beta [disk; practice] | branch trials (Q5, Q7, Q13, Q4) |
| Landscape, Mesh Terrain, World Partition, Water | not used | terrain: ADR-0004 and Q2/Q3; the rest later |
| Mutable, motion matching, Chaos vehicles and Mover, TextureGraph authoring, runtime booleans, DLSS and similar | skip | not visible at this camera, fights the sim, or third-party binaries |

**Forbidden content** (the only full list):
- Bridge (Megascans link) and Fab: enabled by default and not yet disabled in the project [disk]; disabling them is
  issue #721. Never open or import through them.
- `Plugins/MegascansPlugin/Content/MSPresets` (Megascans materials and textures) [disk].
- PCG Biome sample content (meshes, materials, a level) [disk]: read its graphs as patterns only.
- Procedural Vegetation Editor presets and their functions (`PVE_Preset_*`, `MF_*_MS`, `MSVTTextures`,
  `MF_MegaPlantAttributes`) [disk]; Epic says the editor uses Fab assets [doc].
- AnimToTexture sample characters [disk]; City Sample trees and crowds; Game Animation Sample; MetaHuman; any Fab
  pack (fences, wind, weather, decay, building kits); SpeedTree.
- Third-party tree generators' bundled textures; the tools themselves wait for a lead ruling (`open-questions.md`).

## 6. Budgets and profiling (`frametime.txt`)

- Target 60 fps on the 2080 Ti class card, 16.7 ms [estimate]. Hypotheses to test: Lumen at or under 4 ms, shadow
  depths at or under 2-3 ms [estimate]; hardware ray tracing under 100,000 instances after culling [doc].
- After #609 the GPU frame was 10.1 ms at the RTS camera and 11.7 ms at 5 m [disk: `Config/DefaultEngine.ini`
  comment], bought by lowering shadow rays and TSR history globally.
- Measure on the same machine, build and tier, after warm-up, standing and during a 10-15 s pan through the densest
  point: `stat unit`, `stat gpu`, `ProfileGPU`. Record median and p95 CPU and GPU, the Lumen, shadow and base-pass
  split, resolution, screen percentage, tier and visible instance counts.

## 7. Project facts that catch agents out

- `GameDefaultMap` and `EditorStartupMap` point at the engine's OpenWorld template [disk]: every launch names a map.
- World Partition, Landscape, PCG, RVT and Movie Render Queue are not used today [disk].
