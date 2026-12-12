# Critique of the photoreal-art skill draft (D:/Contention/work/art-research/gap-1211/skill-draft/), 2026-12-11

Reviewer: independent read. Nothing else was changed. No editor, no build, no Blender run. Engine names were checked by a
text scan of `D:/UE/5.8/Engine/{Source,Plugins,Config,Shaders}` (.cpp/.h/.ini/.ush/.usf/.py/.uplugin) plus the list of
`.uasset` names under `Engine/Content` and `Engine/Plugins/**/Content`. Blender names were checked against the installed
Blender 5.3.0 (`D:/Contention/tools/blender-5.3.0-windows-x64`): the add-on sources under `5.3/scripts` and the strings in
`blender.exe`. docs.blender.org returned HTTP 403 to the fetcher, as blender.md also reports.

Paths below are relative to `skill-draft/` unless they start with a drive or a repo folder. Severity: BLOCKING (agents
will do the wrong thing or fail), WARNING, NIT.

Counts: **6 BLOCKING, 21 WARNING, 8 NIT.**

---

## 1. Invented or wrong names

### Not found, or found under a different name

- **B1 BLOCKING, `references/open-questions.md:13` (Q2):** `r.Lumen.Visualize.Mode 1` is not a console variable.
  `r.Lumen.Visualize.Mode` appears only as a comment (`Renderer/Private/Lumen/LumenVisualize.h:22`). The real cvar is
  `r.Lumen.Visualize` (`LumenVisualize.cpp:29`): 1 Overview, 3 Lumen Scene, 5 Surface Cache Coverage. Q2 is the test that
  the terrain decision (ground.md section 1) depends on. An agent will type a dead command, see nothing, and may log
  "ground absent from Lumen". The same wrong name is in engine-inventory.md and PLAN; CHANGES U8 flagged it, and the draft
  still ships it.
  **Fix:** `ShowFlag.VisualizeLumen 1` + `r.Lumen.Visualize 3` (Lumen Scene) and `r.Lumen.Visualize 5` (surface cache), plus
  `ShowFlag.VisualizeMeshDistanceFields 1`. Use the same commands in review.md section 5.
- **W1 WARNING, `references/light.md:58`, `CHANGES.md` C7:** "Aerial Perspective View Distance Scale". The engine property is
  misspelled: `AerialPespectiveViewDistanceScale` (`Engine/Classes/Components/SkyAtmosphereComponent.h:156`; the setter is
  `SetAerialPespectiveViewDistanceScale`). Python reads it as `aerial_pespective_view_distance_scale`. An agent that types
  the correct spelling gets an attribute error.
  **Fix:** give the exact Python name and C++ setter, and say the spelling is the engine's.
- **W7 WARNING, `references/vegetation.md:81-83`, `references/engine-features.md:40-41`:**
  - Impostor Baker: "FramesXY" is in no text source. The plugin is Blueprint and Editor Utility Widget content only
    (`Plugins/Experimental/ImpostorBaker/Content/BP/EUW_Generate_Impostor_using_Preset`,
    `AssetAction_StaticMeshImpostor`), with no C++ module. It is not enabled by default and not in `Contention.uproject`.
    "Batch them through Scripted Asset Actions" is a right-click Content Browser action, and running it headless from Python
    is unproven. CLAUDE.md rule 5 (Claude cannot read Blueprints) applies.
  - SunPosition: described as "plugin with no flag", but its descriptor has `"EnabledByDefault": false`.
  - **Fix:** list both as "enable in `Contention.uproject` (unreal lane), then prove a headless call", and tag FramesXY 12
    and 2048 as [doc: Epic page], "parameter name unverified".
- **W8 WARNING, `references/review.md:67-72`, `references/light.md:39`:** diagnostic views are named without the commands a
  `-game` capture needs. These exist on disk:
  - `ShowFlag.VisualizeHDR 1` (HDR Eye Adaptation)
  - `r.Shadow.Virtual.Visualize casters` (`VirtualShadowMapVisualizationData.cpp:52-57`, mode "casters")
  - `r.Nanite.Visualize overview|overdraw`
  - `r.Lumen.Visualize 5`
  - buffer views through `viewmode` and `r.BufferVisualizationTarget`

  **Fix:** one table of exact commands, and the shot list in the launcher.
- **W9 WARNING, `SKILL.md:130`, `references/blender.md:8`:** `blender -b ...`. Blender is not on PATH on the server. The
  project convention is `CONTENTION_BLENDER`, defaulting to `D:/Contention/tools/blender-5.3.0-windows-x64/blender.exe`
  (`tools/art/pipeline/kitbatch.py:41,128`; `tools/lookdev/render_all.ps1:8`). An agent's first command fails.
  **Fix:** name the variable and the path. Say "Blender 5.3".
- **W10 WARNING, `references/handoff.md:22-29`:** the Interchange "defaults [disk]" are C++ member initialisers
  (`InterchangeGenericAssetsPipelineSharedSettings.h:111,127,131,135`; `InterchangeGenericMeshPipeline.h:134,149`;
  `InterchangeGenericTexturePipeline.h:48`). What an import actually uses comes from the pipeline assets and the project's
  Interchange settings, which can serialise other values.
  **Fix:** tag them "[disk: class default; effective value unverified]". Have test N1 print the effective pipeline values.
- **N1 NIT, `references/buildings.md:26`, `references/blender.md:10`:** the "Smooth by Angle modifier" is a node-group asset
  from the Essentials library. Under `--factory-startup` it has to be added through `modifier_add_node_group` with an asset
  path. `bpy.ops.object.shade_auto_smooth` / `shade_smooth_by_angle` exist in 5.3 (found in `blender.exe`) and are simpler.
  **Fix:** name them.

### Confirmed on disk (no action)

**Unreal cvars:**
- `r.DefaultFeature.AutoExposure.ExtendDefaultLuminanceRange`, `r.SupportSkyAtmosphereAffectsHeightFog`,
  `sg.GlobalIlluminationQuality`, `sg.ReflectionQuality`, `r.Lumen.Reflections.MaxRoughnessToTraceForFoliage`
- `r.GlobalDistanceField.Debug.LogModifiedPrimitives`, `r.Shadow.Virtual.SMRT.RayCountDirectional` (BaseScalability: 4
  Medium, 8 High and Epic, 16 Cine), `r.Shadow.Virtual.ResolutionLodBiasDirectional`, `r.Lumen.ScreenProbeGather.ShortRangeAO`
- `r.TSR.History.ScreenPercentage` (100 at High, 200 at Epic), `r.TSR.ThinGeometryDetection` (default 0), `r.VirtualTextures`,
  `r.VT.Residency.Show`, `r.Lumen.ScreenProbeGather.ScreenTraces.HZBTraversal.SkipFoliageHits`
- `r.Nanite.Foliage`, `r.Nanite.AllowAssemblies`, `r.Nanite.AllowVoxels`, `r.Lumen.Visualize.CardPlacement`, `r.DBuffer`,
  `r.RayTracing.EnableOnDemand`, `r.AntiAliasingMethod`, `r.Substrate`, `r.Fog.ScreenSpaceScattering`,
  `Interchange.FeatureFlags.Import.FBX`

**Unreal properties and defaults:**
- Post-process: `AutoExposureMin/MaxBrightness`, `AutoExposureBias`, `AEM_Basic`; `LumenSceneViewDistance` (default 20000 cm),
  `LumenMaxTraceDistance` (20000), `LumenSceneDetail`, `LumenSceneLightingQuality`, `LumenFinalGatherQuality`,
  `LumenSkylightLeaking`, `LumenMaxRoughnessToTraceReflections`
- Local exposure: `LocalExposureHighlightContrastScale`, `LocalExposureShadowContrastScale`, `LocalExposureDetailStrength`
  (all 1.0)
- Film defaults: 0.88 / 0.55 / 0.26 / 0 / 0.04
- Lights and sky: `bAtmosphereSunLight`, `AtmosphereSunLightIndex`, `bCastCloudShadows`, `bRealTimeCapture`,
  `LightSourceAngle` 0.5357, `SLS_SpecifiedCubemap`, `MieScatteringScale`, `AerialPerspectiveStartDepth`
- Fog: `FogInscatteringLuminance`, `DirectionalInscatteringLuminance`
- Meshes and instances: `MaxLumenMeshCards`, `bAffectDistanceFieldLighting`, `bGenerateDistanceFieldAsIfTwoSided`,
  `bPreserveArea`, `WorldPositionOffsetDisableDistance`, `ShadowCacheInvalidationBehavior`,
  `MaxWorldPositionOffsetDisplacement`, `NumCustomDataFloats`, `PerInstanceFadeAmount`
- Shading models: `MSM_TwoSidedFoliage`, `MSM_SingleLayerWater`
- Functions: `DrawMaterialToRenderTarget`, `TakeAutomationScreenshot`, `bDisableNoisyRenderingFeatures`
- Show flags: `VisualizeMeshDistanceFields`, `VisualizeHDR`; the VSM "Shadow Casters" mode

**Unreal libraries and Python:**
- Geometry Script `CreateNewStaticMeshAssetFromMesh` (GeometryScriptingEditor) and `MeshBakeFunctions`. The plugin is not in
  the `.uproject` but is pulled in by SkeletalMeshModelingTools, which is enabled by default.
- MaterialEditingLibrary: `CreateMaterialExpression`, `ConnectMaterialExpressions`, `ConnectMaterialProperty`,
  `SetMaterialUsage`, `RecompileMaterial`, `LayoutMaterialExpressions`
- `register_slate_pre_tick_callback`; `NumWarmUpFrames` (MRG)

**Unreal material functions (`.uasset` names):**
- BaseMaterial: `MF_ResolveCoordinateFrame_HexTile_BasicUV` (and DitherUV, UVPOM, DitherUVPOM), `MF_Blend_HeightMask2/3`
- Engine: `WorldAlignedBlend`, `WorldAlignedTexture`, `Texture_Bombing`, `DetailTexturing`, `CameraDepthFade`, `MacroUVs`

**Blender 5.3:**
- Bake: `margin_type` / `ADJACENT_FACES`, `pass_filter`, `normal_space`, `IMAGE_TEXTURES`, `NEG_Y` / `POS_Y`
- Bevel and normals: `face_strength_mode`, `harden_normals`, `use_face_influence`, `keep_sharp`, `set_sharpness_by_angle`
- UVs: `average_islands_scale`, `shape_method` / `CONCAVE`
- Other operators and nodes: `paint.vertex_color_dirt` (Python operator, `bl_operators/vertexpaint_dirt.py:136`),
  `only_local`, `MULTIPLE_SCATTERING` / `SINGLE_SCATTERING` (`NISHITA` is gone), `interface.new_socket`, GN Blur Attribute,
  Edge Angle, Distribute Points on Faces, Instance on Points, Set Position
- Exporters: FBX `mesh_smooth_type='OFF'` ("Normals Only", already the default), `use_mesh_modifiers`, `use_tspace`;
  glTF `export_normals`, `export_tangents`, `export_apply`

**Could not confirm:**
- Blender: Sun lamp "1000 W/m² clear, 500 cloudy, 200 overcast" and "Single Scattering is legacy" (manual blocked).
- "Support Sky Atmosphere Affecting Height Fog" as a UI label (the cvar exists).
- Movie Render Graph "production in 5.8" (announcement only).
- `stat virtualtexturing` as a typed command (the stat group exists).
- That PostProcessSettings has no `sharpen` field (Q25, correctly left open).

---

## 2. Values

- **B2 BLOCKING, `SKILL.md:16` against `SKILL.md:47-53, 77-85`, `references/scene-first.md:37-38, 64-65`,
  `references/review.md:52-53, 61-62`:** the tag rule says "an [estimate] is never a pass or fail on its own". The gates then
  fail work on [estimate] thresholds: anchors 2% and 3%, blur 10 pp and 15%, dimension 5%, sRGB 30 floor, 2 cm float,
  patch 20%, and the base colour table, which is mostly [estimate]. A zero-context agent cannot tell whether the gate binds.
  Worse, it can escape any gate by calling the failing number an estimate.
  **Fix:** split numbers into two kinds.
  - **Gate thresholds:** project policy, untagged, binding until the lead changes them (like the process counts in line 17).
  - **Technique starting values:** [estimate], logged and never pass/fail.

  Mark every gate number in SKILL.md as policy.
- **W2 WARNING, `references/distance-read.md:16`, `references/scene-first.md:39-41`, `references/blender.md:72-73`:** "40 m,
  pitch -52 [disk]" is presented as the gameplay view, and it is not.
  - The -52 comes from the shot script's pitch override, held through the height change
    (`tools/unreal/run_village_look_shots.ps1:41-43`).
  - The real game camera pitch is `PitchForHeight`: a log-height smoothstep between the bands close 12 m / -28 and tactical
    90 m / -50 (`Source/Contention/Private/ContentionCameraSettings.cpp:45-61`; `Config/DefaultGame.ini:8-10`). That gives
    **-42.2 at 40 m** and **-52.8 at 150 m**.
  - Real 40 m view: slant 59.6 m, 2.9 cm/px, **34 px/m**, vertical-line factor 0.74 (not 51 m / 2.5 / 40 / 0.62).
  - 40 m and 150 m are not bands at all; the bands are 12, 90 and 1,500 m.
  - CHANGES U1 left this open, but the source answers it.

  **Fix:** two rows per height (look-shot camera, gameplay camera). Re-derive the mip (distance-read.md:72) and texel targets
  from the gameplay row.
- **W3 WARNING, `references/vehicles-soldiers-fx.md:56,61`:** "1.8 m soldier about 73 px at 40 m, 20 px at 150 m
  [disk-derived]" ignores the draft's own foreshortening rule (distance-read.md:20-22). The figure was copied from blender.md,
  which assumed a horizontal view.
  - Correct: 1.8 x sin 38 = 1.11 m, so about **45 px** at the 40 m shot camera (46 px at the -42 gameplay camera).
  - At 150 m: 1.8 x sin 37.2 / 0.0925 = **12 px**.

  The LOD thresholds on line 61 (LOD1 45-55 px) would then switch at the closest play view. **Fix:** the numbers, then the
  LOD thresholds.
- **W4 WARNING, `references/surfaces.md:35,45`, CHANGES C15:** "0.30-0.50, the overlap" is wrong. The overlap of 0.25-0.40,
  0.30-0.48 and 0.35-0.55 is 0.35-0.40.
  **Fix:** call 0.30-0.50 a compromise band [estimate], or use the true overlap. Either way, a pale render that measures 0.33
  must not be told it is "outside the overlap".
- **W5 WARNING, `SKILL.md:78`, `references/surfaces.md:22-24`:** "non-metal below sRGB 30 or above 243". It is not said
  whether this is per channel, per pixel or the sRGB-encoded median luminance. The surface table is in linear luminance.
  **Fix:** "sRGB encoding of the median linear luminance (Rec.709 weights) of each surface's mask". Put the table in a
  machine-readable file (see W14).
- **W6 WARNING, `references/light.md:80, 98-99, 116-117`, `references/unreal.md:90-92`:** the draft recommends High
  (`sg.*=2`) for 60 fps, then treats `r.TSR.History.ScreenPercentage=100` and SMRT 4 as captures "at reduced quality"
  against Epic.
  - At High, TSR history is already 100 (`BaseScalability.ini` `[AntiAliasingQuality@2]`).
  - SMRT at High is 8, so only the SMRT override is a real cut at the shipping tier.
  - No file states which scalability tier match and judging frames use.

  **Fix:** fix the tier (`sg.*` values) in `camera.json` and in the launcher, and state that judging frames run at that tier.
- **N2 NIT, `references/light.md:13,21`:** sun 100,000 lux with EV100 14. Incident 100k lux is about EV 15.3
  (log2(E/2.5)). PLAN paired EV 14 with 65k lux (about 14.7). The cards decide, but the start is about a stop hot. **Fix:**
  EV 15 with 100k lux, or keep PLAN's pair.
- **N3 NIT, `references/distance-read.md:34`:** "0.2 m = 2 px at 150 m" ignores the 0.79 ground factor (about 1.7 px).
  `references/buildings.md:64-65`: the roof-course pixels hold only for roofs facing the camera; roofs facing away are
  foreshortened about 5x.
- **N4 NIT:** `references/vehicles-soldiers-fx.md:4-5` "r20 lineup" is the #659 `b20` lineup. `references/scale.md:98` "13
  buildings in a square kilometre [disk]" comes from audit.md alone, which audit-verify did not check: tag it [audit].
- **N8 NIT, `references/light.md:80`:** `sg.GlobalIlluminationQuality=2` "for 60 fps [doc]". Epic's figure is for consoles at
  1080p internal; on the 2080 Ti it is [estimate] until measured.

Arithmetic re-derived and correct:
- 0.000486 m per px per m of distance; slants 51, 117 and 190 m (163 and 248 m at the frame edges); cm/px 2.5, 5.7, 9.2.
- Factors 0.62 and 0.79; the 10 cm reveal at 2.5 and 0.7 px.
- Fresnel about 5% at 52°; f = 33.9 mm for 56° hFOV; shadow run 1.88x at 28°.
- Every sRGB equivalent in the surfaces.md table; the dry-grass luminance 0.13.

---

## 3. Faithfulness and conflict resolutions

- **B3 BLOCKING, `references/ground.md:10-36`, CHANGES C1 and U3:** the terrain section is written as "**Decision:** bake the
  terrain to static meshes".
  - **It contradicts ADR-0004**, which says the GIS pipeline goes "into Unreal Landscape plus PCG placement". The draft never
    names ADR-0004.
  - **The reasoning contradicts the draft itself.** "Python has no clean create-Landscape call" is the main argument, yet
    `references/unreal.md:24` tells agents to write C++ editor helpers exactly where Python stops (Landscape creation), and
    engine-inventory says C++ can do it.
  - **The bake's costs are missing:**
    - The terrain becomes a per-map editor asset in Perforce `Content/`, instead of being built at load from `data/maps`. Every
      map-data change then needs an editor re-bake, which the sandbox and CI cannot run or check.
    - Sim heights and the baked mesh need a parity check.
    - The 1 m vertex spacing (line 34) is finer than the 2 m sim grid, so the visible ground can depart from the ground the sim
      uses.
  - **It is decided before its own measurements:** Q2 (is the ProcMesh in Lumen's scene?) and Q3 (can it write an RVT?) are
    open.
  - **Fix:** rewrite as two options with costs. The default until an ADR amending ADR-0004 is merged: keep the runtime
    ProcMesh, run Q2 and Q3 first, and do no terrain-representation work inside an art issue.
- **B4 BLOCKING, `references/scene-first.md:48-51, 75-78`, `references/ground.md:34-36, 73-79`:** art agents are told to build
  1-3 m town grade, 0.3-1 m plot steps, 3-12 m field relief over 250-800 m, crossfall, kerbs and a 2-4 km distance ring.
  - **Heights are sim data:** `data/maps/greybox_01/map.json` `relief`, owned by the design lane and read by the sim for
    movement and line of sight (ADR-0005).
  - Relief built only in visuals breaks "gameplay never reads visuals" in spirit. Players would see rises that block nothing,
    and units would float or sink on visual grade the sim does not know.
  - audit-verify "missed" item 3 (almost no landform) is a map-data gap, not an art gap.
  - **Fix:**
    - Landform and plot grades go into map data through a `role:design` issue (validator first, per CLAUDE.md).
    - Visual-only relief is limited to sub-cover features (for example under 0.3 m; kerbs and ditches as meshes).
    - Add a gate: the visual ground height minus the sim height at every unit and footing position stays under a set
      tolerance.
- **B6 BLOCKING, `references/blender.md` (whole), `references/handoff.md`, `references/surfaces.md:65-80`:** the existing
  ADR-0012 asset pipeline is ignored:
  - `tools/art/pipeline/assetlib.py`: bevel, mask UV, bake and GLB export, with a manifest.
  - `kitrun.py`; `handoff.py` (with unit tests in `tools/art/test_pipeline.py`); `compare_sheet.py`; `street_preview.py`
    (#479, #491, #541).
  - Its contract conflicts with the draft's. assetlib bakes R = AO, G = edge wear, B = grime onto one mask UV, with tiling
    projected in object space. The draft has UV0 tiling in metres, and UV1 RGBA = value/hue, roughness, dirt, damp.

  Agents will either build a second pipeline or break the kits that use the first. **Fix:** name the pipeline in SKILL.md and
  blender.md. State the contract change explicitly (old to new, which kits migrate, in which issue), or keep the existing
  channel layout.
- **W10b WARNING, `references/handoff.md:9-13`, `references/open-questions.md:31` (Q20):** for buildings this is answerable
  now. `tools/unreal/setup_buildings_r20.py:67-71` imports the custom-written GLB through `AssetImportTask` with no options,
  so through Interchange's glTF path with default pipeline settings. handoff.md repeats engine-inventory's wrong "imports go
  through FBX, Interchange unused" as a live possibility. **Fix:** record the known path per `setup_*.py`; keep Q20 only for
  the scripts not yet read.
- **W11 WARNING, `references/vehicles-soldiers-fx.md:65-67`, CHANGES U12:** the overlay switch exists as the console command
  `Contention.SoldierTint` (registered in `Source/`). **Fix:** name it in the capture rule.
- **W12 WARNING, `SKILL.md:111-118`, CHANGES C25/C26:** the draft overrides ADRs without routing the change.
  - ADR-0009's addendum allows Megascans, ADR-0010 lists Poly Haven models, and ADR-0012:31 allows the CC0 MPFB body.
  - The draft decides that "later decisions win" but does not say those ADRs need superseding notes.
  - "Start no new work from it" (open-questions.md:56-57) silently blocks every soldier issue, because the current soldiers
    are MPFB-based.

  **Fix:** the lead amends ADR-0009, 0010 and 0012 in the same PR as the skill (or before it), and rules on the MPFB body
  before any soldier issue is made ai-ready.
- **W13 WARNING, `references/surfaces.md:136-140`, `SKILL.md:102-103`:** "Each building part has one record in
  `data/constructions.json`" is wrong. That file holds records per material and type (`materials`, `walls`, `roofs`,
  `floors`, `openings`, `defaults`); each building's assignment is the `construction` object in `data/maps/*/map.json`.
  **Fix:** describe both files.
- **W14 WARNING: dropped findings.**
  - blender.md 2.1: keep the albedo target ranges as data and fail on them. The draft keeps them only as a markdown table.
    Put them in a CSV or JSON beside the checking script.
  - PLAN 3.2: triangulate the export in the same order used for the bake. Dropped; it is a tangent-mismatch cause.
  - engine-inventory A7 and (a)#12: Functional screenshot tests as the look-regression gate. Reduced to a list item;
    review.md has no regression mechanism.
  - audit.md 4: reveal depth is already adequate (glass about 29 cm behind the face) and ridge caps, gutters and chimneys are
    modelled. buildings.md section 1 lists only faults, so a rebuild may "fix" what was right, against the draft's own "keep
    what the last version got right".
- **Reasonable resolutions (no action):** C5, C6, C8, C9, C10, C11, C12, C14, C21, C22, C24 and C27. audit-verify is followed
  where it corrects audit.md (grass cull, r21, 22% deviation, chalk, Nanite trees, street exposure, glass 0.3, overlay config).

---

## 4. Followability by a zero-context agent

- **B5 BLOCKING, `SKILL.md:44-66`; `references/scene-first.md` sections 2, 4, 6; `references/light.md` section 2;
  `references/review.md` sections 3-5:** gates name evidence that no tool produces today.
  - **Match camera:** there is no console command to set FOV. The `Contention.*` commands are CameraLook, CameraHeight,
    CameraPitch and CameraPreset; `FieldOfView=50` is fixed in config. The worked match needs 56°. `camera.json` and
    `overlay.png` have no writer.
  - **Blur test:** "draw land-use masks by hand" on the target (an agent cannot hand-draw reliably), and render masks "from
    scene data" (needs a per-class ID or stencil capture). Nothing computes coverage per depth tier.
  - **Grey cards:** "scene-linear luminance before tone mapping" exists only in the uncommitted #705 worktree. The launcher
    writes tonemapped PNGs.
  - **Light presets:** the sun preset at 100k lux and the overcast cubemap preset do not exist on main (1 lux and 8 lux there;
    `ContentionLightRig` is worktree-only).
  - **Other missing tools:**
    - the depth-wedge scene
    - `layout_check.txt` from placement data
    - base-colour medians per surface (need surface masks in the Base Color buffer)
    - patch masks
    - buffer captures in the launcher
    - the Blender distance-test scene (`tools/lookdev/build_scene.py` is a different, Poly Haven-based mood renderer)
    - hand-off tests S1 to K1
  - **Estimate:** about 10 tools.
    - Unreal-lane C++ and Python (all in the unreal lane's folders: `Source/`, `Config/`, `tools/unreal/`): FOV and camera
      freeze command; port of the #705 light rig to main; launcher flags for buffers and scalability; HDR/EXR capture for
      metering.
    - Python analysis (blur, tiers, patches, layout, medians) and a Blender test scene, in `tools/art`. That folder has no
      lane owner today (see W17), so the lead must give it one before these issues are filed.

    That is 2-4 issues and several days.

  **Fix:** make "art-gate tooling" its own `role:unreal` + `role:lead` issues in the current milestone, merged before any art
  issue is ai-ready. Until then each gate says "tool missing → file issue, report BLOCKED", never "fail" and never "skip".
- **W15 WARNING, `SKILL.md:38-70`:** the order of work is written for a scene. Nothing says which of steps 2-6 an
  asset-family issue (one vehicle, one tree species) must pass; lines 69-70 cover only where to shoot. **Fix:** a table of
  issue type (scene, asset family, material, light, effect) → required gates → evidence files.
- **W16 WARNING, ordering:** gate B (`references/scene-first.md:56`) requires the light preset "with grey cards in band", but
  the light gate is step 5, after gate C (`SKILL.md:57-58`). **Fix:** make the light gate step 2b (after the match camera), or
  make gate B explicitly provisional.
- **W17 WARNING: lane ownership (CLAUDE.md "Lanes own folders").**
  - `SKILL.md:132-133`, `references/unreal.md:90-92` and `references/open-questions.md:61-63` send config and `.uproject`
    changes to the lead. CLAUDE.md gives `Config/` and `Contention.uproject` to the unreal lane.
  - The draft never says which lane owns `tools/art`, `tools/lookdev`, the checking scripts, or the map data (design) that
    holds grade, dressing density and season.

  **Fix:** a deliverable → lane table.
- **W18 WARNING, every "Sources" section:** sources point at `D:/Contention/work/art-research/gap-1211/*.md` and
  `D:/Contention/work/gpt-critique2/PLAN.md`. These are uncommitted scratch files on one machine: a PR reviewer cannot see them, and they
  will be cleaned away. **Fix:** commit the seven notes under `docs/research/art/` (05-...) in the same PR and cite repo paths.
- **W19 WARNING, `SKILL.md:44-46`, `references/scene-first.md:10-12`:** "the accepted target frame" is never located.
  - `target_town_edge_sun.png` and `target_street_40m.png` live in `D:/Contention/work/gpt-critique2/`, and their PO-acceptance status is
    not stated.
  - The PO-accepted city frames (`D:/Contention/work/concept-city/`) are not mentioned.
  - The worked examples are all town-edge, while the current work is the village.

  **Fix:** a "targets" list with paths and acceptance status.
- **W20 WARNING: places to pass the letter and miss the point.**
  - The 24 px blur "same value structure" test passes almost any blockout.
  - "At least 5 located faults" can be five trivial faults.
  - The material-read test names no reviewer.
  - [estimate] tags can be used to dodge gates (B2).

  **Fix:**
  - Faults must include one from each of the top three layers in the order of work.
  - The material-read reviewer is the blind judge session.
  - The blur pair passes only on the numeric coverage and area checks, not on "looks the same".
- **N5 NIT, `SKILL.md:3`:** the description promises "concept-image (Codex) runs", but no file gives guidance. Add one line
  pointing at the Codex recipe, or drop it from the description.
- **N6 NIT:** `D:\` paths throughout tie the skill to the home server. That is acceptable (CLAUDE.md "Machines"), but say so
  once in SKILL.md so a sandbox session knows to stop.
- **N7 NIT, `references/ground.md:44-48`, `references/surfaces.md:123-125`:** BaseMaterial and engine functions are binary;
  Claude cannot see their pins. **Fix:** give one tested recipe that lists a function's inputs and outputs from Python before
  wiring.

---

## 5. Size and shape

- **W21 WARNING:** SKILL.md (134 lines) plus 15 references come to about 1,840 lines, against 553 before.
  - The "Read first" table is a good entry point, but row 1 makes every visual issue read scene-first and distance-read
    (221 lines) first.
  - A building issue in practice needs scene-first, distance-read, buildings, surfaces, blender, handoff, light, review and
    scale: about 1,150 lines.
  - **Duplication:**
    - PPV override and write-back: light.md:10-12, 122-124 and unreal.md:9-10
    - custom-data floats: surfaces.md:130-133 and unreal.md:32-35
    - wetness MPC: ground.md:52-53, surfaces.md:134 and unreal.md:36-37
    - Lumen 12 cards and wall thickness: light.md:82-86 and buildings.md:77-78, 84-86
    - bevel rules: distance-read.md:52-54, buildings.md:20-29 and blender.md:10-12
    - glass roughness: buildings.md:105 and surfaces.md:57
    - forbidden content: SKILL.md:111-126, vegetation.md:91-95 and engine-features.md:48-61
    - restart cvars: light.md:125 and unreal.md:26
    - capture settings: scene-first.md:33-36 and review.md:24-36
    - layout checks: SKILL.md:83-84, scene-first.md:83-91 and review.md:62
  - **Cut or merge:**
    - Move the per-file "Sources" blocks (about 15% of the text) into one `sources.md`.
    - Fold engine-features.md sections 2 and 4 into a 15-line table in unreal.md; keep its forbidden list (section 3) as the
      only copy.
    - Move the town-edge worked counts and camera fit into a target file.
    - Replace the "Read first" table with issue type → files (W15), so a vehicle issue reads about 4 files.

---

## 6. Rule breaches

- **ADR-0004** (Landscape): B3.
- **ADR-0005** (visuals separate from gameplay; heights are sim data): B4.
- **ADR-0009 addendum, ADR-0010 and ADR-0012:31** overridden without amendment: W12.
- **Lane ownership:** W17. Grade and density edits belong to the design lane's `data/maps`.
- **Stale references:**
  - `STATUS.md:43` names `references/material-light.md` (noted in CHANGES).
  - `D:/Contention/work/lanes/LEAD-HANDOFF.md` also names it.
  - The old SKILL pointer "Research: docs/research/art/01-04" is not carried into the new SKILL.md; add it.
- **No breach found** of fictional names, public-repo content or the own-work rule. Generic CC0 HDRI skies are within "generic
  CC0 textures", and the forbidden-content list is thorough.

---

## 7. The five changes that would most improve the draft, in order

1. **Make the gates enforceable.** Thresholds become untagged, binding policy (B2). Add an issue type → gates → evidence table
   (W15). Every gate whose tool is missing reports BLOCKED and files the tool issue (B5).
2. **File and merge the art-gate tooling first, as its own issues:**
   - camera FOV and freeze command
   - #705 light rig on main
   - HDR metering
   - launcher buffer and scalability flags
   - blur, tier, patch, layout and median scripts
   - the Blender distance scene

   Each issue goes to the lane that owns its folder; the Python analysis and Blender scene wait for the lead to assign
   `tools/art` (W17).
3. **Take architecture and data decisions out of the art skill.**
   - Terrain representation becomes an ADR amending ADR-0004, with Q2 and Q3 measured first (B3).
   - Landform goes into map data through the design lane, with a sim-versus-visual height parity gate (B4).
   - ADR-0009, 0010 and 0012 get their supersession notes (W12).
4. **Reconcile with what exists:**
   - the `tools/art/pipeline` contract and tests (B6)
   - the real gameplay camera pitch at 40 m (W2)
   - the GLB/Interchange import path (W10b)
   - `Contention.SoldierTint` (W11)
   - the `constructions.json` structure (W13)
   - `CONTENTION_BLENDER` (W9)
5. **Fix names and arithmetic, then shrink.**
   - Names: `r.Lumen.Visualize` (B1), `AerialPespectiveViewDistanceScale` (W1), view commands (W8), Impostor Baker and
     SunPosition enablement (W7).
   - Arithmetic: soldier pixels (W3), lime band (W4), base colour units (W5), judging scalability tier (W6).
   - Then cut duplication and sources to bring every reading path under about 600 lines (W21).

## Verdict: READY AFTER FIXES

Blocking: B1 (invented `r.Lumen.Visualize.Mode`), B2 (tag rule contradicts the gates), B3 (terrain decision against ADR-0004),
B4 (visual-only landform diverges from sim heights), B5 (gates need tooling that does not exist; tooling issue first),
B6 (existing `tools/art/pipeline` contract ignored and contradicted). If B3-B5 cannot be fixed inside the skill (they need an
ADR, design-lane data and tooling issues), the skill must at least say so and route agents to BLOCKED rather than to build.
