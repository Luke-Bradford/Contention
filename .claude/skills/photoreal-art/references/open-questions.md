# Measure first, proposed migrations, rulings

Tags and gates: see SKILL.md. Nothing here is a rule until its test has run on this machine (UE 5.8.4, Blender 5.3)
and the result is logged in `D:\Contention\work\art-process\log\measure\<id>.md`. The lead then moves it into the right reference.
Until then, use the default given.

## 1. Measurements

| Id | Question | Test | Default meanwhile |
|---|---|---|---|
| Q1 | Hardware or software Lumen on the 2080 Ti class card? | branch with `r.RayTracing=1` and `r.RayTracing.EnableOnDemand`: log compile time and memory; one 150 m and one 40 m shot, `stat gpu` and `ProfileGPU`, both modes | software |
| Q2 | Is the procedural-mesh terrain in Lumen's scene? (issue #721 item 3) | battle map, `ShowFlag.VisualizeLumen 1` with `r.Lumen.Visualize 3` and `5`, and `ShowFlag.VisualizeMeshDistanceFields 1` | assume not |
| Q3 | Can the terrain write a Runtime Virtual Texture? | one RVT volume and output on the look-dev street, one wall reading it for a 30 cm base blend | no RVT |
| Q4 | Lumen irradiance field gather against High | Q1 shots at GI quality 1 and 2 | High |
| Q5 | Nanite displacement cost and cracks on a ground-filling view | one displaced class at 90 m | off |
| Q6 | Opaque Nanite leaves with Preserve Area against masked non-Nanite cards with LODs | one tree family both ways, worst canopy pan | opaque Nanite with Preserve Area [doc] |
| Q7 | Nanite Foliage cost and canopy read | branch, one species | off |
| Q8 | Mesh decals over Nanite in 5.8 | one strip on a Nanite wall at 40 and 150 m | DBuffer projected decals |
| Q9 | Volumetric clouds and fog cost | on and off at 150 m | off |
| Q10 | Fog screen-space scattering: visible effect? | `r.Fog.ScreenSpaceScattering` on and off | engine default, recorded |
| Q11 | Anti-aliasing method in use | print `r.AntiAliasingMethod` in a capture | assume TSR, record |
| Q12 | Is "keep local exposure on with Lumen" an Epic recommendation? | read the Epic page text | neutral values |
| Q13 | Substrate cost and gain on the house material | branch, `r.Substrate=1` | off |
| Q14 | Warm-up frames that make two captures of one shot match | repeat one shot after 30, 60, 120 frames | 60 |
| Q20 | Import path of vehicles, soldiers and dressing | read `setup_vehicles_r13.py`, `setup_units.py`, `setup_dressing.py` (street assets and run 20 buildings are known: `pipeline.md` section 4) | treat as untested |
| Q21 | Second UV set from glTF and FBX | hand-off test U1 | nothing essential on a second UV |
| Q22 | Vertex colour conversion per path | hand-off test V1 | masks in textures |
| Q23 | Are authored normals kept on our path? | hand-off test N1, printing the effective pipeline values | set recompute off explicitly |
| Q25 | Python names not confirmed: a PPV sharpen field; the material tessellation flag; whether `get_editor_property` returns a copy | `dir()` on the class | do not use them; always write structs back |
| Q26 | Does PCG generation called from Python complete, and how to wait? | look-dev street, poll each tick, count instances | compute placements ourselves |
| Q27 | Does FBX import run through Interchange unless `Interchange.FeatureFlags.Import.FBX` is off? | import one FBX, log which settings applied | test both paths |
| Q28 | Pins of a binary material function | create a `MaterialExpressionMaterialFunctionCall`, set its function, print `MaterialEditingLibrary.get_material_expression_input_names(call)` [disk] and the function's output expressions from `get_material_function_expressions` [disk] | wire nothing unlisted |
| Q29 | Does `kitrun.py` fit foliage (cards, masked leaves, one mask UV)? | one hedge segment through the kit runner | trees outside the kit runner, same manifest format |
| Q30 | Can the Impostor Baker run headless from Python? | enable the plugin (unreal lane), call its asset action on one tree | hand-made far LODs |
| Q31 | Are physicallybased.info colours linear? | render its brick both ways beside a photo patch, overcast preset | linear |
| Q32 | Far sward: tint-matched ground or longer cull? | both at 150 m, GPU ms and ring visibility | tint-matched ground |
| Q33 | Blender AgX against Unreal's filmic on one chart | same chart and sun ratio in both | look decisions in Unreal only |
| Q34 | Sun intensity: 100,000 against 65,000 lux | cards at both, EV trimmed to the same reading | 100,000 |
| Q35 | Names not confirmed on disk: the UI label "Support Sky Atmosphere Affecting Height Fog" (the cvar exists); `stat virtualtexturing` as typed; Movie Render Graph production status in 5.8; the Impostor Baker frames parameter; Sun lamp 500 and 200 W/m² for cloudy and overcast | inspect in the editor or the docs | use the cvar names only |

## 2. Terrain: input for the ADR (the lead decides)

| | Runtime procedural mesh (today; ADR-0004 names Landscape) | Baked static mesh per map | Landscape |
|---|---|---|---|
| Source of heights | built at load from `data/maps`; matches the sim | baked in the editor from `data/maps` | imported heightmap from the same data |
| Gains | no editor step; CI and the sandbox can check it | Nanite, distance fields, cooked collision, RVT writer | grass types, splines, layer blend, Lumen heightfield, Epic recipes |
| Costs | maybe absent from Lumen (Q2), maybe no RVT (Q3), no Nanite | a binary per-map asset in Perforce; every map-data change needs an editor re-bake the sandbox and CI cannot run; a sim-to-mesh parity check | an editor asset built by a C++ helper; partial Python coverage; a second scatter system |

## 3. Proposed migrations of the pipeline contract (not to be built inside an art issue)

| Id | Today [disk] | Proposal | Why |
|---|---|---|---|
| M1 | `bc.png` is baked from a layer colour already darkened by occlusion and grime | occlusion only in `orm` R; only real deposits darken `bc` | base colour should hold no light [doc] |
| M2 | grime (`masks_aeg` B) from vertical noise, blotches, under-ledge occlusion and a height splash | anchored, directional marks from the generator's anchors, same channel meaning | noise reads as stickers (`surfaces.md` section 4) |
| M3 | no channel for damp or moss, none for per-building value and roughness offsets; `masks.png` B (wetness) is written 0 and `masks_aeg` alpha 1 | damp in `masks.png` B; per-building offsets as Custom Primitive Data | the 0.2-12 m variation bands (`distance-read.md`) |
| M4 | one bevel width per asset, 8 mm; flat face shading; FBX smoothing `FACE`; no Weighted Normal | bevel width per layer; Weighted Normal; export smoothing decided by hand-off test N1 | 1-3 cm masonry against 2-5 mm hardware; faceted bevels |
| M5 | no anchor list | an `anchors` key in the manifest entry (ignored by today's importer) | weathering and decals need sources |
| M6 | run 20 buildings: own glTF writer, a second UV ageing atlas at 27 by 82 px/m | rebuild village buildings as pipeline kits; retire the run 20 path | one contract, isotropic masks |

## 4. Rulings the lead must make

- Season per issue (dressing is winter-bare; the town-edge target is autumn).
- Third-party generator tools (a GPL or MIT tree add-on) under the own-work rule; meanwhile our own generators.
- Whether the 12 m close band [disk] needs its own bar.
- Terrain representation (section 2): an ADR amending ADR-0004.
- Acceptance status of `D:\Contention\work\gpt-critique2\target_*.png`.
