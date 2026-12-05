# Spike 01: Engine and Rendering

Status: research complete, December 5, 2026. Facts about versions and licensing were checked against the web on that date. Points marked *(not re-verified)* come from general knowledge and should be confirmed before anyone relies on them.

---

## 1. Summary and recommendation

**Recommendation: Unreal Engine 5 (5.8 at the time of writing; track 5.x), using C++ only. Put the game simulation in a separate, engine-agnostic, deterministic C++ library, and use Unreal only for presentation (rendering, audio, input, UI, VFX).**

Why:

1. **Photorealism comes built in.** Lumen GI, Nanite geometry (now including Nanite foliage), Virtual Shadow Maps, MegaLights (production-ready in 5.8), volumetric clouds and fog, Niagara VFX, and Chaos destruction all ship with the engine. A solo developer can't rebuild that look in any other engine without a lot of art and rendering-engineering work.
2. **It fits AI-written code well, as long as we skip Blueprints.** Gameplay code is plain C++ in text files, builds run from the command line (UnrealBuildTool/RunUAT), and UE 5.8 ships an official experimental **Unreal MCP** editor plugin. Through that plugin, Claude Code can spawn actors, author materials, Niagara and PCG content, import assets, and run automation tests through the editor when the human has it open.
3. **There is RTS precedent at scale.** Stormgate (Frost Giant) runs its own "SnowPlay" RTS layer on top of UE5, and Tempest Rising (a C&C-style RTS, 2025) shipped on UE5. Together they validate the "own simulation + Unreal presentation" pattern.
4. **The license costs nothing until $1M gross.** After that the royalty is 5%, and Epic Games Store sales are royalty-free. Full source is available.
5. **Large worlds work out of the box.** Large World Coordinates (doubles) are on by default, World Partition handles streaming, and the new Mesh Terrain (experimental) and PCG cover procedural terrain and forests.

**Runner-up: Unity 6 (moving to Unity 7 in Q1 2027).** C# is easier for both the AI and a beginner, iteration is much faster, scenes and prefabs can be stored as text (YAML), and ECS/DOTS is mature and now a core package. Broken Arrow, the closest genre match, moved to Unity 6 in October 2026. Unity loses on photorealism risk: **HDRP is in maintenance mode with no new features**. Unity's investment is in URP plus new real-time GI ("Surface Cache GI", Unity 7). The engine is also partway through a CoreCLR/Unity 7 transition, and Pro costs $2,310 per seat per year once revenue or funding passes $200K.

**Not recommended:** Godot 4.7 (rendering and RTS-scale tooling are well below the photoreal target), O3DE (small ecosystem, steep learning curve), Flax (small community), and a custom engine (impossible for a solo beginner at this fidelity).

**The lock-in hedge is the important part.** If the sim core is a plain C++20 library with no Unreal headers, built with CMake, tested headlessly, and driven by data in JSON/TOML, then the engine choice only affects the presentation layer. The same core could later be wrapped for Unity (C# via P/Invoke) or Godot (GDExtension) if Unreal stops working for us.

---

## 2. Options compared

| Criterion | Unreal Engine 5.8 | Unity 6.x (6.7 LTS / Unity 7 in Q1 2027) | Godot 4.7 | O3DE 26.05 | Flax | Custom engine |
|---|---|---|---|---|---|---|
| Photoreal out of box | **Best**: Lumen, Nanite (incl. foliage), MegaLights, VSM, volumetric clouds and fog, Niagara, Chaos | Good with HDRP, but HDRP is frozen (maintenance only). URP gaining GI, SSR, physical sky | Fair: SDFGI/VoxelGI, volumetric fog, new area lights. Well below UE | Good (Atom renderer, PBR, sky atmosphere), but needs more manual work | Good PBR and GI, below UE | Whatever you build: years of work |
| Large worlds | LWC doubles on by default. World Partition streaming. Mesh Terrain (exp.) | Float32 transforms. HDRP camera-relative rendering. No built-in streaming partition (addressables/scenes) | Double-precision builds need a custom engine compile | Prefab/level streaming is limited | Origin shifting is supported | Custom |
| Thousands of units | Mass Entity (ECS) + Instanced Static Meshes / Nanite. Requires C++ | **Strongest ECS** (Entities, Burst, Jobs), now core packages | Needs custom C++ (GDExtension) + MultiMesh | Component model, no mature ECS crowds | C# jobs, no ECS | Custom |
| AI-assistant friendliness | C++ text code, CLI builds, official MCP plugin. **Blueprints/.uasset are binary**: avoid | **Best**: C# text, YAML scenes/prefabs (Force Text), CLI batchmode builds; Unity 7 adds CLI + MCP | Very good: everything text (.tscn/.tres/GDScript) | C++ + Lua/Python, text prefabs | C# + C++, binary assets | Fully text, but huge scope |
| Beginner learning curve | Steep (C++, build system, huge editor) | Moderate | Gentle | Steep | Moderate | Extreme |
| Compile/iteration | Slow C++ builds. Live Coding helps | Fast C# domain reload (CoreCLR in Unity 7) | Fast | Slow | Moderate | Depends |
| Windows tooling | VS 2022 / Rider, PIX, Unreal Insights, RenderDoc | VS / Rider, Profiler, Frame Debugger | Built-in editor, VS Code | VS | VS / Rider | Anything |
| Cost | Free < $1M gross. 5% above. EGS sales royalty-free. Source included | Personal free <= $200K revenue + funding. Pro $2,310/seat/yr (+5% Jan 2026). Runtime fee cancelled | Free (MIT) | Free (Apache 2.0) | 4% above $250K per product per quarter | Free |
| RTS precedent | Stormgate (UE5 + SnowPlay), Tempest Rising (UE5) | Broken Arrow (Unity 6), Cataclismo (DOTS), many indie RTS | Few/none at commercial scale *(not re-verified)* | None known | None known | WARNO (Eugen in-house), CoH3 (Essence), SupCom (Moho), BAR (Recoil) *(not re-verified)* |
| Lock-in risk | Medium (C++ core is portable; Unreal gameplay framework is not) | Medium (C# portable; DOTS code is Unity-only) | Low (open source) | Low | Medium | None |

---

## 3. Details per option

### 3.1 Unreal Engine 5 (current: 5.8, released June 17, 2026)

**Version state.** UE 5.7 (November 2025) added Nanite Foliage and pushed MegaLights forward. UE 5.8 (June 2026) brought:
- MegaLights now production-ready, which means many shadow-casting dynamic lights. Good for muzzle flashes, burning vehicles, and flares at night.
- **Lumen Lite**, which Epic says is about 2x faster than Lumen High Quality and keeps most of the look. This is useful headroom for an RTS camera that sees a lot of the map at once.
- **Mesh Terrain** (experimental): true 3D terrain with overhangs and tunnels that works with World Partition and One-File-Per-Actor.
- A **Procedural Vegetation Editor** (experimental) that produces Nanite-ready trees.
- PCG improvements (arrays, structs, maps, manual edits on procedural output) and Fast Geometry Streaming improvements for open worlds.
- Fog screen-space scattering (experimental), Dataflow + Chaos Destruction production-ready.
- **Unreal MCP plugin** (experimental, see below).

**Photoreal capability.** Best in class for this project. Several requested features come largely out of the box:
- Dynamic lighting and time of day: Lumen, Sky Atmosphere, Volumetric Clouds, Exponential Height Fog with volumetrics.
- Weather: Niagara plus material parameter collections. Rain, snow, and wetness are custom but well documented by the community.
- Tracers, explosions, smoke plumes, ricochet sparks: Niagara GPU particles.
- Building destruction: Chaos.
- Dense forests and towns: Nanite and Nanite foliage.

The usual problem with Lumen in an RTS is the high, wide camera. Lumen and VSM are tuned for third-person views, so expect to adjust scalability per zoom level (strategic view vs. close combat). Lumen Lite helps here.

**Large worlds.** Large World Coordinates (64-bit doubles) are on by default in UE5 projects. The default world bound is enormous, so precision isn't a problem for 10–30 km RTS maps. Niagara uses a tile-plus-offset position type internally to avoid doubles on the GPU. World Partition handles cell-based streaming, HLODs, and data layers. RTS caveat: an RTS needs the *simulation* of the whole map always loaded, even when visuals stream. That is another reason to keep the sim outside Unreal's actor world.

**Thousands of units.** Do **not** make each soldier a full `AActor`/`ACharacter`. That approach struggles well before 1,000 units. Options:
- **Mass Entity** (Unreal's ECS, used for City Sample crowds and in 5.8 for MetaHuman crowds). It works, but it's complex and lightly documented. Community RTS templates report a few hundred fully featured units at 60 fps. Larger counts need custom work.
- **Our approach:** the sim core owns unit state. Unreal renders through Instanced Static Meshes / Nanite with per-instance custom data and animation via vertex animation textures, or through a small pool of skeletal-mesh actors for units near the camera (LOD by zoom). This is the "presentation LOD" pattern. Mass can still serve as a fast render-side proxy layer.

**AI-assistant friendliness.**
- Good: C++ is plain text. Projects build from the command line (`Build.bat` / UnrealBuildTool, `RunUAT BuildCookRun`), and automation tests run headless (`UnrealEditor-Cmd -ExecCmds="Automation RunTests ..."`).
- Good: config lives in text `.ini` files, and data can be imported from CSV/JSON into DataTables.
- Good: editor Python scripting is available for batch asset setup.
- **New:** the official Unreal MCP plugin runs an MCP server inside the editor on localhost. Agents like Claude Code can spawn and edit actors; build Blueprints; author materials, Niagara, PCG, and Sequencer content; import assets; profile; and run automation tests. Custom tools can be added in C++ or Python. It is experimental and has no authentication, and the AI only gets this when the human has the editor running.
- Bad: `.uasset`/`.umap` files (Blueprints, materials, Niagara systems, levels) are **binary**, can't be diffed, and the AI can't read them. Policy: no gameplay logic in Blueprints. Use Blueprints only as thin data/asset bindings, or not at all. Materials and Niagara assets will be binary no matter what, so author them through the MCP plugin or Python scripts where possible and keep the art pipeline small.
- Bad: C++ compile and link times are long (minutes), the engine install is 100+ GB, and Unreal's C++ dialect (UObject macros, reflection, GC) trips up both people and AIs. Claude knows UE C++ well, but expect API drift between 5.x versions.

**Learning curve.** The steepest of the mainstream options. The human mainly runs the editor and playtests, which softens this, but debugging crashes and editor issues will take human time.

**Windows tooling.** First-class: Visual Studio 2022 or Rider, Unreal Insights for profiling, RenderDoc and PIX, Live Coding for hot-reload.

**Licensing.** Free until $1M lifetime gross per product. Then 5% royalty on gross above $1M that is attributable to the engine. Epic Games Store revenue is royalty-free. Source code is included. Seat fees ($1,850/seat/yr) only apply to non-game commercial users above $1M, so they don't affect us.

**RTS precedent.**
- **Stormgate** (Frost Giant, ex-Blizzard StarCraft II team) built "SnowPlay" as an abstraction layer over UE5, with rollback netcode and its own RTS editor (GDC 2024 talk). Frost Giant has said publicly that the sim is a separate deterministic engine, which is exactly the pattern recommended here *(details not re-verified)*.
- **Tempest Rising** (2025) is a C&C-style RTS on UE5.

### 3.2 Unity 6 (6.3 LTS current long-term; 6.7 LTS due end of 2026; Unity 7 beta December 2026, full release Q1 2027)

**Render pipeline status (important).** Unity's own "Render Pipelines strategy for 2026":
- **HDRP is not deprecated but is in maintenance mode.** No new features, only stability and critical fixes.
- **URP gets all the investment**, including real-time GI, SSR, and physical sky.
- Built-in RP deprecation starts in 6.5.

Unity 7 adds "Surface Cache GI" real-time global illumination. In practice:
- HDRP today offers volumetric clouds, volumetric fog, physically based sky, and camera-relative rendering, so it can reach a photoreal military look.
- But starting a multi-year project on a frozen pipeline is a risk, and URP's photoreal features are still arriving.

**Large worlds.** Transforms are float32. HDRP's camera-relative rendering prevents jitter near the camera, and 10–20 km RTS maps are fine with float32 and good practice. There's no World Partition equivalent built in; you'd use scenes, Addressables, or a third-party solution.

**Thousands of units.** The strongest option.
- Entities, Burst, and the Jobs system are mature.
- All ECS packages are now **core packages** shipped with the editor (6.6 status update, June 2026).
- Unity is working to unify Entities and GameObject workflows ("ECS for all").
- Precedents: V Rising (1,600 ECS systems), Cataclismo (DOTS + custom flowfields), Diplomacy is Not an Option *(not re-verified)*.

**AI-assistant friendliness.** The best of the big engines.
- C# is easier than UE C++ for an AI to get right, and compile errors are faster to fix.
- With "Force Text" serialization, scenes, prefabs, and ScriptableObjects are YAML: diffable and, carefully, editable.
- Builds and tests run from the command line (`Unity.exe -batchmode -executeMethod ... -runTests`).
- Unity 7 adds an official CLI, a public API, and a free MCP connector for AI coding agents.

**Learning curve.** Moderate. There's a lot of beginner material, and C# is forgiving.

**Licensing.**
- Personal is free up to $200K revenue + funding (2026).
- Pro costs $2,310/seat/yr (or $210/month), with a 5% increase from January 12, 2026.
- The runtime fee was cancelled.
- Havok Physics is no longer bundled with Pro from 6.3.
- Unity's 2023 runtime-fee episode damaged trust, and the policy-change risk is still worth noting.

**RTS precedent.** **Broken Arrow** (Steel Balalaika / Slitherine, modern combined-arms RTS, the closest genre match to this project) runs on Unity and moved to Unity 6 with DLSS 4.5 and FSR in update 1.2.1 (October 2026). Others include Cataclismo and Mechabellum *(not re-verified)*.

### 3.3 Godot 4.7 (June 2026)

- **Photoreal:** Forward+ renderer with SDFGI/VoxelGI, volumetric fog, and new AreaLight3D in 4.7. 4.6 added Jolt physics as an option and LibGodot embedding. There is no Nanite/Lumen equivalent and no built-in volumetric clouds (community shaders exist). It falls clearly short of the brief's photoreal target.
- **Large worlds:** double precision requires compiling the engine yourself with `precision=double`.
- **Many units:** MultiMeshInstance plus C++ GDExtension. There's no first-party ECS.
- **AI friendliness:** excellent. Every scene and resource is a text file (`.tscn`/`.tres`), and the engine is open source (MIT) and small enough to read.
- **Cost:** free.
- **Fit:** a good fallback for a stylized look, or a cheap prototyping host for the sim core. Not the main target.

### 3.4 O3DE (26.05, June 2026)

Apache-2.0, modular C++ engine (Amazon Lumberyard heritage) with the Atom PBR renderer, sky atmosphere, and a new open particle system in 26.05. It's text-friendly (JSON prefabs) and free, but the community is small, documentation is thin, the learning curve is steep, and there's no RTS precedent. Not recommended for a beginner.

### 3.5 Flax Engine

C++ core with C# scripting and full source on GitHub. Royalty is 4% above $250K per product per quarter. Rendering is decent but well behind UE5. The community and asset ecosystem are small. A reasonable Unity-like alternative, but there's no compelling reason to pick it over Unity or Unreal here.

### 3.6 Custom engine

This is what the genre leaders use (Eugen's IRISZOOM for WARNO, Relic's Essence for CoH3, Moho for Supreme Commander, Recoil for Beyond All Reason). It only makes sense for studios with rendering engineers. For a solo beginner chasing photorealism, it isn't viable. We get its main benefit, full control of the simulation, through the separated sim core instead.

---

## 4. Lock-in mitigation architecture

```
+--------------------------------------------------------------+
|  Presentation layer: Unreal Engine 5 (C++ module "RtsClient")|
|  - Camera/zoom, input -> Commands, HUD/UI (UMG or CommonUI)  |
|  - Renders sim state: ISM/Nanite instances, skeletal LOD pool|
|  - Interpolates between sim ticks; VFX (Niagara), audio      |
|  - Terrain/foliage/buildings visuals (World Partition, PCG)  |
+-----------------------------^--------------------------------+
                              | read-only snapshot / event stream
                              | (unit moved, shot fired, hit, died)
+-----------------------------+--------------------------------+
|  Adapter (thin C++): converts sim units <-> UE units, maps   |
|  sim entity IDs -> visual handles, pumps fixed-rate ticks    |
+-----------------------------^--------------------------------+
                              | pure C ABI / C++ API
+-----------------------------+--------------------------------+
|  Simulation core "rts-sim" (C++20, NO engine headers)        |
|  - Fixed tick (e.g. 10-20 Hz), fixed-point or carefully      |
|    controlled math -> deterministic                          |
|  - ECS-style data (e.g. EnTT or hand-rolled SoA)             |
|  - Pathfinding (flowfields/navgrid from heightmap),          |
|    squads/formations, cover, line of sight, ballistics,      |
|    logistics/supply, construction, AI commanders             |
|  - Terrain represented as heightfield + cover/obstacle grids |
|    exported from the engine (or generated from GIS data)     |
|  - Data-driven: units/weapons in JSON/TOML (text, diffable)  |
|  - Command log + replay + state hash for desync checks       |
|  - CMake build, unit tests + headless batch sims in CI       |
+--------------------------------------------------------------+
```

Key rules:

1. **The sim never includes engine headers.** It builds as a static library with CMake and links into Unreal as a ThirdParty module (precompiled `.lib` + headers via `Build.cs`) or as source in a plugin. The same library builds a **headless console runner** for tests, AI-vs-AI balance runs, and replays. Claude can run all of that in its own environment with no GPU or editor, which matters most given the constraint that the AI can't run the editor.
2. **One-way data flow.** The engine sends commands (player orders) and receives snapshots and events. Visuals never feed back into the game result, so a ricochet spark in Niagara is cosmetic. Hits are decided in the sim.
3. **Determinism** (enables lockstep multiplayer, replays, and reproducible bug reports):
   - Use fixed-point (for example Q32.32 or Q16.16) for positions and velocities, or floats with strict compiler flags (`/fp:strict`) on one platform only.
   - Use a seeded PRNG owned by the sim.
   - Iterate in a fixed order; no unordered-container iteration.
   - No wall-clock time inside the sim.
   - Lockstep RTS architecture (SupCom, StarCraft, Stormgate's rollback variant) keeps network traffic small even with thousands of units.
4. **Terrain in two forms.** The visual terrain (UE Landscape or Mesh Terrain, Nanite, PCG forests and towns) is authored in the engine. A build step exports a **sim terrain**: heightfield, terrain-type grid (road, forest, urban, water), cover and building footprints, line-of-sight blockers. Text or binary data files are versioned separately. The sim only sees this abstraction.
5. **Presentation LOD.** Strategic zoom draws icons and instanced meshes. Mid zoom uses ISM + vertex-animation units. Close zoom swaps nearby units to full skeletal meshes with IK, cover poses, and takedown animations. All of this is driven by the same sim state.

Feasibility per engine:
- **Unreal:** high. Third-party C++ libraries are a normal pattern, and Stormgate is proof at commercial scale. Cost: you write the adapter and give up Unreal's built-in replication, AI controllers, and navmesh for gameplay. That's acceptable, because RTS games don't fit those systems well anyway.
- **Unity:** high. Either a native plugin (C ABI + P/Invoke; Burst can call native code) or the sim written in plain C# with no `UnityEngine` references (a .NET library). A C# sim would also run under Godot (C#) or a custom renderer.
- **Godot:** high, via GDExtension (C++) or C#.
- Choosing **C++** for the sim core keeps every engine open (Unreal native, Unity via P/Invoke, Godot via GDExtension). Choosing C# would tie us to Unity/Godot/Flax.

---

## 5. Risks

1. **Unreal complexity for a beginner.** Build-system, editor-crash, and asset-pipeline problems land on the human. Mitigation: keep the Unreal surface small (one C++ game module plus adapter), keep the sim testable outside the engine, and use the MCP plugin and Python for editor chores.
2. **Binary assets.** Materials, Niagara, levels, and animation assets can't be reviewed by the AI. Mitigation: no Blueprint logic; script asset creation; use Git LFS or Perforce for binaries.
3. **Performance at RTS scale.** Lumen, VSM, and Nanite with a wide top-down camera plus thousands of animated units plus heavy VFX is untested territory for us. A **rendering stress-test prototype** is needed early: 2,000 instanced units, 200 Niagara emitters, volumetric clouds, a 10 km map, measured on an RTX 3070.
4. **Experimental features.** Mesh Terrain, the Procedural Vegetation Editor, Fog SSS, and the MCP plugin are experimental in 5.8. Prefer production-ready Landscape and PCG for the core map pipeline.
5. **Engine upgrades.** UE minor versions break C++ APIs. Pin one engine version per milestone.
6. **Determinism is hard.** Fixed-point maths and strict ordering add development cost. Start deterministic from day one; retrofitting it is much harder.
7. **Licensing drift.** Both Epic and Unity have changed terms before (Unity's 2023 runtime fee). Keep the sim portable.
8. **Art content, not engine, is the real bottleneck for photorealism.** Plan on Fab/Quixel Megascans and marketplace military packs. Check whether license terms allow use outside Unreal if we ever port.

---

## 6. Open questions

1. Single-player first, or is multiplayer required? This decides how strict the determinism and lockstep work must be.
2. Target map size and unit counts (for example 10x10 km and 2,000 units vs. 30x30 km and 10,000)? This drives sim tick rate and render LOD design.
3. Should UE 5.8 be pinned, or should we wait for the next 5.x release before starting? Check the Epic roadmap before the first milestone.
4. Would the product owner accept a Unity prototype first, using Unity's faster iteration to find the fun, and then commit to Unreal for the visuals? The engine-agnostic sim core makes this cheap.
5. Source control: Git + LFS (free, AI-friendly) vs. Perforce (Unreal's default, better locking for binaries)?
6. Real-world terrain: import GIS/DEM heightmaps (for example via Cesium for Unreal or custom import)? This is a separate spike.
7. Fixed-point vs. float determinism: decide in the simulation spike.

---

## 7. Sources

- Unreal Engine 5.8 announcement: https://www.unrealengine.com/news/unreal-engine-5-8-is-now-available
- UE 5.8 release forum thread (dated June 17, 2026): https://forums.unrealengine.com/t/unreal-engine-5-8-released/2729274
- PC Gamer on UE 5.8 (Lumen Lite, Mesh Terrain, MCP): https://www.pcgamer.com/au/software/unreal-engine-5-8-launches-with-improved-terrain-and-vegetation-tools-a-lumen-lite-option-for-faster-global-illumination-and-for-the-times-we-now-live-in-an-open-standard-plugin-for-llm-systems/
- UE 5.7 release notes: https://dev.epicgames.com/documentation/unreal-engine/unreal-engine-5-7-release-notes
- Wccftech on UE 5.7 (Nanite Foliage, MegaLights): https://wccftech.com/unreal-engine-5-7-out-now-with-nanite-foliage-and-megalights-powered-stunning-dynamic-shadow-casting-lights/
- Unreal MCP in Unreal Editor docs: https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-mcp-in-unreal-editor
- UE Large World Coordinates docs: https://dev.epicgames.com/documentation/en-us/unreal-engine/large-world-coordinates-in-unreal-engine-5
- World Partition docs: https://dev.epicgames.com/documentation/en-us/unreal-engine/world-partition-in-unreal-engine
- Unreal Engine license: https://www.unrealengine.com/license
- Unreal Mass RTS community template (unit count reports): https://forums.unrealengine.com/t/rts-unit-template-a-multiplayer-rts-framework-for-ue5-mass-entity-gas-250-units-60fps/2735388
- Stormgate / SnowPlay GDC 2024 talk listing: https://forums.unrealengine.com/t/1835255
- SnowPlay overview: https://foro3d.com/en/2026/mayo/stormgate-como-unreal-engine-5-y-snowplay-dominan-el-rts-escalable.html
- SnowPlay rollback (PC Gamer): https://www.pcgamer.com/an-upcoming-rts-will-incorporate-the-rollback-tech-that-took-fighting-games-by-storm/
- Tempest Rising on UE5 (PCGH): https://www.pcgameshardware.de/Tempest-Rising-Spiel-73832/Specials/Test-Release-Steam-Review-Command-and-Conuer-1470023/
- Unity Render Pipelines strategy for 2026: https://unity.com/topics/render-pipelines-strategy-for-2026
- Unity pricing updates: https://unity.com/products/pricing-updates
- Unity ECS development status for 6.6: https://discussions.unity.com/t/ecs-development-status-for-unity-6-6/1724480
- Unity 7 announcement coverage (GameDev.net): https://gamedev.net/news/4582-unity-7-to-launch-in-q1-2027-new-engine-is-a-direct-continuation-of-unity-6/
- HDRP camera-relative rendering: https://docs.unity3d.com/Packages/com.unity.render-pipelines.high-definition@17.3/manual/Camera-Relative-Rendering.html
- Broken Arrow moves to Unity 6 (ixbt.games): https://ixbt.games/en/news/2026/10/26/rossiiskaia-strategiia-broken-arrow-polucila-novyi-dvizok-texnologii-i-saundtrek-rosgvardii.html
- Cataclismo DOTS (80.lv): https://80.lv/articles/learn-how-this-unity-powered-rts-displays-thousands-of-entities-on-screen-at-the-same-time
- V Rising ECS case study: https://unity.com/resources/stunlock-studios-v-rising
- Godot 4.7 (AlternativeTo summary): https://alternativeto.net/news/2026/6/godot-4-7-adds-arealight3d-asset-store-overhaul-gabe-support-and-hdr-output/
- Godot 4.6 release page: https://godotengine.org/releases/4.6/
- Godot large world coordinates: https://docs.godotengine.org/en/stable/tutorials/physics/large_world_coordinates.html
- O3DE 26.05 release (GameDev.net): https://gamedev.net/news/3641-o3de-2605-released/
- Flax Engine FAQ (licensing): https://flaxengine.com/faq/
