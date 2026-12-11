# UE 5.8 photographic look for an elevated RTS camera: a checklist you can script

Scope: camera 40–150 m from the subject, 35–60° down, a northern European village (later a panel-block town). RTX 2080 Ti class GPU at 60+ fps. Every asset is self-built, and the level is set up from Python.

How claims are marked:
- **[SRC]** means I checked the cvar or property and its default in the local engine source at `D:/UE/5.8/Engine/Source` or in `D:/UE/5.8/Engine/Config/BaseScalability.ini`.
- **[DOC]** means Epic documentation, with the URL given.
- **[PRAC]** means my own practitioner judgement, not a sourced fact.
- **UNVERIFIED** means I could not confirm it.

---

## 1. Exposure and tone

### Use manual exposure for a fixed-height RTS camera

Auto exposure "pumps" as the camera pans from a bright field to dark roofs, which is a strong CG tell [PRAC]. Fix exposure per time-of-day preset.

**Metering modes and defaults** [DOC] https://dev.epicgames.com/documentation/en-us/unreal-engine/auto-exposure-in-unreal-engine
- Modes: Histogram (the default), Basic, Manual.
- With Manual, "Apply Physical Camera Exposure" off means ISO 100, f/1.0, 1 s, so you only drive *Exposure Compensation*.

**Project setting** [SRC: `SceneView.cpp`]
- `r.DefaultFeature.AutoExposure.ExtendDefaultLuminanceRange` (default **0**). Set it to **1** in `DefaultEngine.ini` `[/Script/Engine.RendererSettings]` so that Min/Max/Histogram values are expressed in EV100.
- The Game preset leaves it off; the ArchViz and Film presets turn it on. Source: forum, https://forums.unrealengine.com/t/extend-default-luminance-range-for-ev100-to-unreal-engine-5/506163
- Changing it breaks existing exposure setups [DOC]: https://dev.epicgames.com/documentation/en-us/unreal-engine/using-physical-lighting-units-in-unreal-engine
- Related defaults: `r.DefaultFeature.AutoExposure` = 1 and `r.DefaultFeature.AutoExposure.Method` = 0 (histogram) [SRC].

### Physical light values

| Item | Value | Source |
|---|---|---|
| Sun at zenith | 120,000 lux, 0.545° disc | [DOC] https://dev.epicgames.com/documentation/en-us/unreal-engine/sky-atmosphere-component-in-unreal-engine |
| Bright direct sun | 111,000 lux | https://en.wikipedia.org/wiki/Daylight |
| Overcast midday | 1,000–2,000 lux | same |
| Clear sunrise or sunset (horizontal) | ~400 lux | same |
| Directional light unit | lux (normal illuminance) | [DOC] physical units page |
| Sky light unit | cd/m² | [DOC] physical units page |
| `LightSourceAngle` default | **0.5357°** ("Angle of earth's sun") | [SRC] `DirectionalLightComponent.cpp` |
| `LightSourceSoftAngle` default | 0 | [SRC] |

### EV100 targets (ANSI table, ISO 100)

Source: https://en.wikipedia.org/wiki/Exposure_value

| Scene | EV100 |
|---|---|
| Full sun, distinct shadows | 15 |
| Hazy sun, soft shadows | 14 |
| Bright cloudy, no shadows | 13 |
| Heavy overcast | 12 |
| Just before sunset | 12–14 |
| At sunset | 12 |

Starting values for the presets:
- Midday clear: sun 100k lux at EV100 14.5–15.
- Low winter sun: leave the sun at about 100k lux with the SkyAtmosphere transmittance doing the dimming and reddening, then EV100 ~12.5–13.5 [PRAC].
- Overcast: set the sun (now hidden behind cloud) to about 10–20k lux or disable it. The sky light carries the scene, at EV100 ~11.5–12.5 [PRAC; overcast lux from the Wikipedia Daylight page].
- If you keep auto exposure, clamp Min = Max EV100 or give it a narrow ±0.5 EV window [PRAC].

### Local exposure

Local exposure stops the "flat CG" look of sunlit walls plus crushed shadows. It sits under PPV **Lens > Local Exposure**.

- **Highlight Contrast** and **Shadow Contrast**: Epic says "good values are usually between 0.6 and 1".
- **Detail Strength**: 1.
- **Blurred Luminance Blend**: 0.4–0.6.
- Method: Bilateral or Fusion.
- Source [DOC]: https://dev.epicgames.com/documentation/en-us/unreal-engine/auto-exposure-in-unreal-engine
- Japanese and Chinese docs say to keep it on with Lumen (via search summary, UNVERIFIED wording).
- Engine defaults [SRC]: `r.LocalExposure`=1, `r.DefaultFeature.LocalExposure.HighlightContrastScale`=1.0, `...ShadowContrastScale`=1.0.

Starting point for an outdoor village [PRAC]:

| Setting | Value |
|---|---|
| Highlight contrast | 0.8 |
| Shadow contrast | 0.85–0.9 |
| Detail strength | 1.0 |
| Blurred luminance blend | 0.6 |

Do not go below 0.6, or the image turns "HDR-tonemapped photo" fake.

### Filmic tonemapper

Source [DOC]: https://dev.epicgames.com/documentation/en-us/unreal-engine/color-grading-and-the-filmic-tonemapper-in-unreal-engine

| Parameter | Default |
|---|---|
| Slope | 0.88 |
| Toe | 0.55 |
| Shoulder | 0.26 |
| Black Clip | 0 (Epic: "should not be adjusted") |
| White Clip | 0.04 |

- Leave these at default. Grade with *Color Grading* (Global / Shadows / Midtones / Highlights: Saturation, Contrast, Gamma, Gain, Offset) rather than a LUT; Epic notes LUTs are applied after tonemapping.
- White balance: Temp and Tint, with Temperature Type = White Balance by default [DOC]. For a low sun, use Temp ~5,800–6,000 K to keep the warm cast without making grass orange [PRAC].

### Why the image looks CG, and the numeric checks [PRAC]

1. **Albedo too bright or too saturated.**
   - Walls at sRGB 200+ and grass at saturation > 0.5 read as toy-like.
   - Keep non-metals within sRGB 50–243. That range comes from DONTNOD/Lagarde-chart guidance, quoted via https://shinsoj.artstation.com/blog/Q9j6/pbr-color-space-conversion-and-albedo-chart and https://polycount.com/discussion/215236/albedo-material-vaules-chart
   - Most real ground and walls sit at sRGB 60–150.
2. **Not enough value range in the frame.** Check with **Buffer Visualization > Base Color** and the HDR (Eye Adaptation) show flag. A photographic frame has true near-blacks in gaps under eaves and in tree interiors, but no clipped black planes.
3. **Global saturation.** Real overcast or low-sun northern European frames are desaturated. Try Global Saturation 0.85–0.95 rather than boosting.
4. **No atmospheric depth.** Everything is equally contrasted at 50 m and 1 km; see section 2.

---

## 2. Sky and atmosphere

### SkyAtmosphere

Source [DOC]: https://dev.epicgames.com/documentation/en-us/unreal-engine/sky-atmosphere-component-in-unreal-engine

- **Directional light:** enable *Atmosphere Sun Light* (index 0), *Cast Shadows on Atmosphere*, and *Cast Cloud Shadows*.
  - `bAtmosphereSunLight` defaults to true; `bCastCloudShadows` defaults to **0** [SRC].
- **Mie Anisotropy:** default 0.8.
- **Mie Scattering Scale:** raise it for hazy northern-European air [PRAC: about 1.5–3x default].
- **Aerial Perspective View Distance Scale:** "scales distances… to make them look thicker".
  - Our scenes span 100 m–2 km, so Earth-scale haze is nearly invisible at that distance.
  - Set **4–10** to get visible blue-grey falloff at 1–2 km [PRAC].
- **Height fog + atmosphere:** enable *Support Sky Atmosphere Affecting Height Fog* (Project Settings > Rendering > Optimizations) and set fog Inscattering Color to black when the atmosphere drives the fog colour [DOC].
- **Cost and scalability.** `r.SkyAtmosphere.AerialPerspectiveLUT.FastApplyOnOpaque` is 1 on every level except Cine [SRC BaseScalability].

`r.SkyAtmosphere.*` sample counts by EffectsQuality level [SRC BaseScalability]:

| Setting | Low | Medium | High | Epic | Cine |
|---|---|---|---|---|---|
| `SampleCountMax` | 16 | 32 | 64 | 128 | 256 |
| `AerialPerspectiveLUT.DepthResolution` | 8 | 16 | 16 | 16 | 32 |

`r.SkyAtmosphere.FastSkyLUT.Width/Height`: Epic suggests 256 for sharper sky [DOC].

### Volumetric clouds and cloud shadows

Source [DOC]: https://dev.epicgames.com/documentation/en-us/unreal-engine/volumetric-cloud-component-in-unreal-engine

- Moving cloud shadows are the single cheapest "this is a real place" cue from an elevated camera [PRAC]. Turn on *Cast Cloud Shadows* on the sun. `CloudShadowStrength` defaults to 1.0 [SRC].
- *Cloud Shadow Extent* sets the shadow-map radius around the camera; smaller is sharper.
- *Cloud Shadow Map Resolution Scale* drives cost.
- Beer shadow maps are the cheaper option.
- Sample cvars: `r.VolumetricCloud.ViewRaySampleMaxCount`, `r.VolumetricCloud.ReflectionRaySampleMaxCount`; quality mode `r.VolumetricRenderTarget` 0–2.
- Sky Light real-time capture is time-sliced over 9 frames [DOC].
- Cost on a 2080 Ti is UNVERIFIED; profile with `stat gpu`.
- Overcast option: a full-cover cloud layer, or no volumetric clouds and a grey sky with a strong sky light. The latter is cheaper and very convincing at 35–60° pitch, where little sky is in frame [PRAC].

### Exponential Height Fog and volumetric fog

Source [DOC]: https://dev.epicgames.com/documentation/en-us/unreal-engine/exponential-height-fog-in-unreal-engine

Parameters:
- Fog Density, Fog Height Falloff ("smaller values make the transition larger"), Start Distance.
- *Second Fog Data*: a second layer, e.g. ground mist in valleys with a high falloff and a negative height offset.
- Volumetric: Scattering Distribution, Albedo (near white for water haze, darker for dust), Extinction Scale, View Distance, Start Distance.
- Volumetric fog does **not** support Start Distance, Fog Max Opacity or Fog Cutoff Distance [DOC].

Volumetric fog grid by ShadowQuality level [SRC BaseScalability]:

| Setting | High | Epic | Cine |
|---|---|---|---|
| `r.VolumetricFog.GridPixelSize` | 16 | 8 | 4 |
| `r.VolumetricFog.GridSizeZ` | 64 | 128 | 128 |

From 40–150 m, volumetric fog mainly sells sun shafts at low sun. For 60 fps, use **High** values (16/64) [PRAC].

New in 5.8: **Fog Screen Space Scattering**, which blurs scene colour through fog.
- `r.Fog.ScreenSpaceScattering`=1 by default; also `...ScreenSpaceScattering.TAA`=1 and `...MaxExposedLuminance`=10 [SRC `FogSeparateComposition.cpp`, `FogRendering.cpp`].
- Forum announcement: https://forums.unrealengine.com/t/unreal-engine-5-8-released/2729274
- Its effect on haze softness at distance is UNVERIFIED visually.

### Ending the world without a hard horizon [PRAC, standard practice]

At 35–60° pitch the horizon is often in frame only at the low pitch, but when it shows, it must not be a cut. Recipe:

1. **Far ring of real terrain** 2–5 km out, low-poly, with the same landscape material at macro scale only.
2. **Silhouette layer:** continuous tree-line cards or HLOD/impostor forests on ridges. A broken, irregular skyline is the main cue.
3. **Haze:** the aerial perspective scale and fog density together should take 2 km objects to ~60–80% fog colour.
4. **No visible world edge:** extend the ground plane to the far terrain; never let sky colour meet a terrain edge.

Engine support for the far ring:
- World Partition HLOD for far buildings and trees.
- Lumen Far Field (`r.LumenScene.FarField=1`) needs HWRT and HLOD1 [DOC], https://dev.epicgames.com/documentation/en-us/unreal-engine/lumen-technical-details-in-unreal-engine. It is probably not worth it on a 2080 Ti [PRAC].

---

## 3. Lumen, sky light, AO, shadows

### Lumen

Lumen technical details [DOC]: https://dev.epicgames.com/documentation/en-us/unreal-engine/lumen-technical-details-in-unreal-engine
- **Software ray tracing** needs *Generate Mesh Distance Fields*. The Lumen scene covers **200 m** by default; *Lumen Scene View Distance* raises it to 800 m.
- Sky occlusion and sky GI exist only inside that distance. With the camera up to 150 m from its target, the far half of the frame can lose sky occlusion, so **set Lumen Scene View Distance 400–500 m** [PRAC based on DOC].
- Foliage and ISM instances are in the surface cache **only if Nanite**.
- WPO is not represented in the Lumen scene.
- **Walls ≥ 10 cm thick** prevent leaks. Check this in the Blender generators.

Lumen performance guide [DOC]: https://dev.epicgames.com/documentation/en-us/unreal-engine/lumen-performance-guide-for-unreal-engine
- **High** scalability targets 60 fps (4 ms at 1080p internal on consoles); **Epic** targets 30 fps (8 ms).
- On a 2080 Ti use `sg.GlobalIlluminationQuality=2` and `sg.ReflectionQuality=2`.
- `r.Lumen.Reflections.MaxRoughnessToTraceForFoliage=0` is "a significant performance win".
- Medium GI = Irradiance Field Gather (`r.Lumen.FinalGatherMethod 0`).
- 5.8 adds **Lumen Lite** (Beta), "up to twice as fast as Lumen High Quality" (5.8 forum announcement). A forum user reported the irradiance field gather as unusable; quality is UNVERIFIED.

Lumen PPV properties [DOC]: https://dev.epicgames.com/documentation/en-us/unreal-engine/lumen-global-illumination-and-reflections-in-unreal-engine
- Final Gather Quality, Lumen Scene Detail, Lumen Scene Lighting Quality, Max Trace Distance.
- *Skylight Leaking*: keep it at 0 outdoors [PRAC].
- *Ambient Occlusion Intensity* (0–1) controls Lumen short-range AO.

### Sky light

- Use **Real Time Capture = on** (`bRealTimeCapture` [SRC]) with SkyAtmosphere and clouds, so the sky light tracks the time of day.
- `r.SkyLight.RealTimeReflectionCapture` exists to disable it per platform and "cannot be changed at runtime" [SRC `SkyLightComponent.cpp`].
- Intensity: start at 1.0 with real-time capture and adjust by eye; overcast scenes need it [PRAC].

### Ambient occlusion

- **Lumen short-range AO:** `r.Lumen.ScreenProbeGather.ShortRangeAO`, "full resolution AO to add high frequency occlusion (contact shadows) which Screen Probes lack" [SRC `LumenScreenProbeGather.cpp`].
  - Per scalability [SRC BaseScalability]: High = DownsampleFactor 2, BentNormal 0, FoliageOcclusionStrength 0.7. Epic = DownsampleFactor 1, BentNormal 1.
  - Keep it on; it provides the dark line where wall meets ground and the darkening under eaves [PRAC].
- **SSAO under Lumen:** `r.Lumen.DiffuseIndirect.SSAO` applies only when ShortRangeAO is off [SRC].
- **DFAO** is replaced by Lumen GI [DOC]; don't stack it.
- **Contact shadows:** VSMs "make Contact Shadow Length largely unnecessary". Still use them for grass that doesn't cast into shadow maps [DOC VSM page]. On the light, set Contact Shadow Length 0.02–0.05 [PRAC]. Cvars `r.ContactShadows`=1 and `r.ContactShadows.OverrideLength` [SRC].

### Virtual Shadow Maps

Source [DOC]: https://dev.epicgames.com/documentation/en-us/unreal-engine/virtual-shadow-maps-in-unreal-engine

- **Softness comes from Source Angle.** The default 0.5357° is physically correct for a clear sun.
  - Hazy or low sun: 1–2°. Overcast: 3–5° if the sun is kept [PRAC].
  - Epic: "Reduce Source Radius or Source Angle before lowering ray or sample counts."
- SMRT cvars [SRC `VirtualShadowMapArray.cpp`]:
  - `r.Shadow.Virtual.SMRT.RayCountDirectional`: code default 7. Scalability sets 4 at Medium, 8 at High and Epic, 16 at Cine.
  - `r.Shadow.Virtual.SMRT.SamplesPerRayDirectional`: default 8. Epic says "4 and 8 samples works well".
- `r.Shadow.Virtual.ResolutionLodBiasDirectional`: default 0 [SRC]; -1 doubles resolution. From 100 m the default is generally adequate [PRAC].
- **WPO foliage invalidates VSM cache pages every frame** [DOC].
  - Use *World Position Offset Disable Distance* on grass and trees.
  - Keep `r.Shadow.Virtual.Cache` on.

---

## 4. Materials that read at distance

### Calibrated albedo

Source: https://physicallybased.info/ and its API. The site gives no colour space. Its reference renders are Cycles, whose Base Color input is linear, so I treat the values as **linear**; that reading is UNVERIFIED. I converted to sRGB 8-bit with the standard sRGB curve.

| Material | Linear RGB | ≈ sRGB 8-bit | Roughness (site) |
|---|---|---|---|
| Brick | 0.262, 0.095, 0.061 | 140, 87, 70 | 0.9 |
| Clay | 0.256, 0.118, 0.091 | 138, 96, 85 | – |
| Concrete | 0.51 grey | 189 | 0.5 |
| Asphalt (fresh) | 0.043, 0.041, 0.040 | 58, 57, 56 | – |
| Grass | 0.105, 0.133, 0.041 | 91, 102, 57 | – |
| Sand | 0.44, 0.386, 0.231 | 177, 167, 132 | 0.9 |
| Snow | 0.85 | 237 | 0.5 |

The site has no entries for render/plaster, clay roof tile, soil or dry grass. Starting ranges, all UNVERIFIED [PRAC]:

| Material | sRGB 8-bit |
|---|---|
| Lime/cement render, off-white, weathered | 150–185 |
| Painted render, pastel | Value 140–175, saturation < 0.25 |
| Red clay roof tile, weathered | ~120, 70, 55 to ~150, 90, 70 |
| Moist soil | 55–80 |
| Dry soil | 90–120 |
| Dry or winter grass | ~110, 100, 70 |
| Aged asphalt | 70–90 grey |
| Aged concrete | 120–160 |

Concrete at 189 is fresh and clean; aged real-world concrete is darker.

### Macro variation, scale 0.3–10 m

The model-railway look comes largely from missing variation at this scale [PRAC].

**Engine material functions** (verified by file name in `Engine/Content/Functions`):
- `WorldAlignedTexture`, `WorldAlignedBlend` (grime on top or bottom faces by normal), `MacroUVs`, `DetailTexturing`.
- `Texture_Bombing` and `TextureBomb_SingleSample` (texture bombing).

**Material expressions** (verified in Engine headers):
- `PerInstanceRandom`: per-instance tint or brightness ±5–10% on every scattered or instanced building part.
- `PerInstanceCustomData`: deterministic variation written by PCG or Python.
- `VertexColor`: Blender-baked masks for AO, edge wear and rising damp.
- RVT Sample and Output.

**Hex tiling** (Mikkelsen, JCGT 2022, https://jcgt.org/published/0011/03/05/paper.pdf, code at https://github.com/mmikk/hextile-demo):
- There is no built-in UE node, so port `hextiling.h` into a Custom node or material function.
- Use it for ground, render and asphalt to kill repetition.
- Cost is about three samples per texture [PRAC from paper design].

**A practical stack for a wall material** [PRAC]:

| Layer | What it adds |
|---|---|
| Base CC0 albedo/normal/roughness at 1:1 | |
| × world-space low-frequency noise (2–8 m) | ±8% value, ±3% hue |
| × per-instance random | ±5% value |
| + vertex-colour or height-based rising damp and splash band | 0–0.6 m above ground, darker by 15–25%, rougher |
| + `WorldAlignedBlend` top-surface grime | sills, ledges |
| + streaks below sills from a mask texture in UV space | NOT a blurry world mask |
| Roughness | vary 0.6–0.95 via the same macro noise |

Uniform roughness is the second-biggest "plastic" tell after albedo [PRAC].

### Grounding objects with RVT

Source [DOC]: https://dev.epicgames.com/documentation/en-us/unreal-engine/runtime-virtual-texturing-in-unreal-engine

1. Landscape writes Base Color / Normal / Roughness, plus a World Height RVT.
2. Buildings, walls, poles and rocks sample the RVT and blend the ground colour into their bottom 0.2–1 m using (WorldPos.z − RVT height).
- Project setting `r.VirtualTextures` (default 1; restart required) [SRC `RendererSettings.h`, `Texture.cpp`].
- Formats: Base Color; BC+Normal+Roughness+Specular; YCoCg+Mask (~25% more memory); World Height (R16).
- Set *Virtual Texture Num LODs* to 0. ISMs written into an RVT get no instance culling or LOD.
- `r.VT.RVT.TileCountBias` -1 halves resolution.
- Landscape *Draw in Main Pass* exists [SRC `LandscapeProxy.h`].
- 80.lv Slavic village example (macro colour variation plus RVT blending for grounding structures): https://80.lv/articles/a-cozy-slavic-style-village-set-up-in-unreal-engine-5

### Decals instead of soft masks

- **DBuffer decals:** `r.DBuffer` is 1 by default [SRC]. Tooltip: they "correctly affect lightmap and sky lighting… forces a full prepass".
  - Use DBuffer translucent decals for stains, leaks, oil spots, patched render, crack networks and road repairs, each with its own normal and roughness.
  - The stain should come from a texture with a real shape (drip, splash), placed by a script at the wall base, under sills and at downpipes. A screen-blurred noise mask does not do this [PRAC].
- **Mesh decals:** geometry strips bonded to the surface, offset about 0.5 cm, using a DBuffer decal blend material. Use them for kerb edges, roof flashing, damp bands and road-edge breakup. They are cheap and work with Nanite. That they work with Nanite as of 5.8 is UNVERIFIED.
- Script placement from the same building generator that knows the sills and downpipes [PRAC].

### Wetness [PRAC]

- Wet ground darkens albedo by ~20–40% for porous materials and drops roughness to 0.1–0.3 in puddles.
- Drive it with a scalar "wetness" Material Parameter Collection plus height or cavity masks so puddles fill low spots.
- Puddles need Lumen reflections: roughness < 0.4 traces rays [DOC perf guide].

### Distance detail fade

Fade micro-detail normals by `PixelDepth`, e.g. full detail < 60 m and macro only > 200 m, to avoid shimmer under TSR [PRAC].

---

## 5. Nanite displacement vs parallax vs normal maps at 40–150 m

**What exists in 5.8** [SRC]:
- `r.Nanite.Tessellation` default **1** ("Whether to enable runtime tessellation").
- `r.Nanite.DicingRate` default **2.0** px.
- `r.Nanite.MaxPixelsPerEdge` default 1.0.
- The old `r.Nanite.AllowTessellation` from 5.3–5.4 forum posts was **not found** in 5.8 source.

**Per material** [SRC `Material.h`]:
- `bEnableTessellation`, which "Required for displacement to work".
- `DisplacementScaling` (Magnitude, Center).
- `DisplacementFadeRange` (StartSizePixels, EndSizePixels): "fading out… dynamic displacement in the distance".

A user reports 5.8 landscape displacement regressions vs 5.7: https://forums.unrealengine.com/t/nanite-displacement-bugged-in-exact-same-landscape-in-ue-5-8-but-not-in-ue-5-7/2739815

**What is visible at this camera distance** [PRAC, geometric reasoning]:
- At 100 m with ~60° FOV at 1440p, one pixel ≈ 4–5 cm. At a 2 px dicing rate, displacement resolves ~10 cm features.
- Worth displacing:
  - Roof tile rows, which are 30–40 cm courses.
  - Stone and cobble ground.
  - Brick only where mortar recess is deep (unlikely to show).
  - Rubble and debris, rutted dirt tracks.
- Better done as real geometry in Blender (Nanite meshes): window and door reveals (10–25 cm), sills, eaves and overhangs, roof ridges, gutters, kerbs. These carry most of the "not a model railway" depth via shadows [PRAC].
- Skip:
  - Parallax occlusion mapping: it does not cast VSM shadows and swims at oblique angles.
  - Displacement on render or plaster walls.
- Normal maps alone are fine for plaster, render texture and fine brick.
- Nanite meshes from Blender are the main tool for "clean geometry" fixes. Bevel every edge (1–3 cm), add sag and irregularity to roof planes and ridges (±2–5 cm), and keep walls ≥ 10 cm thick for Lumen [PRAC + DOC].

---

## 6. Landscape and ground

- **Landscape vs mesh terrain.**
  - Landscape supports `bEnableNanite` (default false) [SRC `LandscapeProxy.h`], RVT, Grass Types and PCG.
  - 5.8 adds **Mesh Terrain** (reported Experimental; users report slow loads): https://forums.unrealengine.com/t/unreal-engine-5-8-released/2729274
  - Stay on Landscape + Nanite for the slice [PRAC].
- **Layer blending with height.** Use height-blend layers (soil, grass, dry grass, gravel, mud) with the heightmap in each layer's alpha. Weight-blended exclusive painting was fixed in 5.7.2 (release thread). Write the layer weights from Python or the heightmap pipeline rather than painting by hand [PRAC].
- **Landscape Grass Types.**
  - `GrassDensity` is **instances per 10 m²**: https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Landscape/FGrassVariety
  - Epic's quick start uses 400 (= 40 / m²): https://dev.epicgames.com/documentation/en-us/unreal-engine/grass-quick-start-in-unreal-engine
  - Options: Use Grid, Random Rotation, Align to Surface, Start/End Cull Distance.
  - Global cvars [SRC `LandscapeGrass.cpp`]: `grass.densityScale` and `grass.CullDistanceScale`.
  - Scalability sets `grass.DensityScale` / `foliage.DensityScale` to 0 / 0.4 / 0.8 / 1.0 / 1.0 (Low…Cine) [SRC BaseScalability].
- **PCG** is production-ready since 5.7 (release thread).
  - The Surface Sampler property is `points_per_squared_meter`: https://dev.epicgames.com/documentation/en-us/unreal-engine/python-api/class/PCGSurfaceSamplerSettings
  - `PCGComponent.Generate` is not callable from Python; use `ExecuteGraphInstance` [DOC Python page].

### Scatter density starting values from 40–150 m [PRAC, all UNVERIFIED as "industry" figures]

At this distance individual grass blades are sub-pixel. Ground realism comes from colour and value clumping at 0.3–3 m and from mid-size objects that cast shadows.

| Layer | Density | Size | Notes |
|---|---|---|---|
| Grass clumps (cards or Nanite) | 4–10 / m² on lawns, 1–3 / m² on rough pasture | 0.2–0.5 m | Cull 150–250 m; beyond that the landscape material carries it |
| Tall weeds / tussocks at verges and fence lines | 2–6 / m² in a 0.5–1.5 m band | 0.4–1 m | The biggest single cue at edges |
| Stones and pebbles | 0.05–0.3 / m² | 5–30 cm | Clustered with noise, not uniform |
| Debris, leaves, twigs (decals or flat meshes) | 0.1–1 / m² near buildings | | |
| Shrubs | 0.01–0.05 / m² in rough zones | | Clumped in groups of 3–7 |

- **Clumping matters more than count.** Modulate density with 3–10 m noise so patches of bare soil and denser growth show from 100 m.
- Also drive the landscape material's grass albedo and roughness variation with the same noise.

### Worn paths, verges, ruts, puddles, road edges [PRAC]

- Use spline-driven masks written into the RVT or landscape layers:
  - Worn soil strip down the middle of field tracks, with two tyre ruts 1.6–1.8 m apart, each 0.3 m wide.
  - Darker, wetter ruts.
  - Grass strip between the ruts.
- **Road edge breakup:** asphalt edge noise ±10–30 cm, a 0.2–0.5 m gravel or soil shoulder, and grass encroaching in clumps. Use mesh decals for cracks and patch repairs.
- Never let asphalt meet grass on a straight line.

---

## 7. Vegetation without SpeedTree or bought assets

- **Nanite Foliage** (Experimental, 5.7+). Source [DOC]: https://dev.epicgames.com/documentation/en-us/unreal-engine/nanite-foliage
  - Enable via Project Settings > Rendering > *Nanite Foliage*, which is cvar `r.Nanite.Foliage` (default 0, restart required) [SRC `RendererSettings.h`, `NaniteResources.cpp`].
  - **Voxels:** Static Mesh > Nanite Settings > *Shape Preservation = Voxelize*. Distant trees become voxel clusters that keep silhouette. The stored normal distribution **overwrites vertex colour alpha**, so don't use VC.a in foliage materials.
  - **Assemblies:** up to 65k part instances per mesh. One Blender-built branch set gives a tree from instanced parts; Epic's demo cut 3.5 GB to ~29 MB.
  - **Skinning and wind:** the Dynamic Wind plugin (experimental) uses bone hierarchies, with skeletal data imported from JSON that a Python script can generate. It replaces WPO and its VSM-invalidation cost.
  - Enabling Nanite Foliage also turns on TSR thin-geometry handling [SRC `TemporalSuperResolution.cpp` line ~499].
  - The **Procedural Vegetation Editor** (5.7 Experimental, 5.8 "Nanite-ready, react to wind") ships Quixel Megaplants species. Its presets are Megascans-derived, so they are **forbidden for this project**. Using the editor itself with self-made parts is UNVERIFIED.
- **Shading:** *Two Sided Foliage* shading model with Subsurface Color. Lumen gathers backface light and scatters it through the leaf [DOC Lumen GI page]. Subsurface colour: a darker, more saturated version of the leaf albedo, ~0.3–0.5 of it [PRAC].
- **Winter bare trees** are hard. From 100 m the twig mass reads as a grey-brown haze. Use:
  - Geometry for trunks and first- and second-order branches.
  - A Nanite-voxelized or card "twig shell" for the rest.
  - Without voxels, use a soft dithered alpha card shell with an opacity of 0.3–0.6 [PRAC].
- **Density for a real village** [PRAC]: gardens with 1–3 trees per plot, continuous hedges on plot boundaries (1–2 m high), tree rows along roads, and a woodland edge behind the village. A village with trees only as isolated lollipops reads as a model.
- **Billboards and impostors:** use HLOD or impostor cards beyond ~400 m for the silhouette ring (section 2).

---

## 8. Post process

| Feature | Use? | Starting value |
|---|---|---|
| Bloom | Yes, subtle | Intensity 0.2–0.4 (method Standard). `r.DefaultFeature.Bloom`=1 [SRC] |
| Vignette | Very light | 0.2–0.3 |
| Chromatic aberration (Scene Fringe) | No | 0 (`r.SceneColorFringeQuality` exists [SRC]) |
| Film grain | Optional, tiny | 0.02–0.05; it hides banding in sky and fog |
| Sharpen | Light | `r.Tonemapper.Sharpen`: default −1 = inherit from PPV, clamped at 10 [SRC `PostProcessTonemap.cpp`]. Try 0.3–0.6 |
| Depth of field | Tilt-shift DOF is **the** model-railway tell | Keep DOF off |
| Motion blur | Off for an RTS camera | |
| LUT | Prefer Color Grading controls | [DOC] |

Values in the table are [PRAC] unless a source is marked.

### TSR for wires and fences

TSR [DOC]: https://dev.epicgames.com/documentation/en-us/unreal-engine/temporal-super-resolution-in-unreal-engine
- `r.TSR.History.ScreenPercentage`: code default 100. Scalability sets **200 at Epic/Cine**, 100 at Low/Medium/High [SRC]. 200 helps thin-line stability but makes the history update ~4x as expensive [DOC].
- Flicker controls: set `r.TSR.ShadingRejection.Flickering.FrameRateCap` to the target fps and tune `...Flickering.Period` [DOC].

`r.TSR.ThinGeometryDetection` [SRC] (default 0) relaxes history rejection for sub-pixel geometry. Related settings:

| Cvar | Default | Meaning |
|---|---|---|
| `...Coverage.ShadingRange` | 3 | 0 = foliage only, 1 = foliage + hair |
| `...Coverage.MaxRelaxationWeight` | 0.037 | |
| `...HighContrastLineWeight` | 0.6 | |

- **Turn ThinGeometryDetection on (1)** for power lines and fences [PRAC on SRC].
- Starting point for 1440p on a 2080 Ti: screen percentage 67–75 [PRAC].
- Wires: keep a minimum on-screen thickness. Scale the wire radius by distance in the material (WPO) or use a minimum of ~1.5 cm. Sub-pixel cables shimmer under any temporal AA [PRAC].

---

## 9. Scripting it from Python

**What scripts can set:**
- Actor and component properties via `set_editor_property` (preferred: it runs pre- and post-edit hooks) [DOC]: https://dev.epicgames.com/documentation/en-us/unreal-engine/scripting-the-unreal-editor-using-python
  - DirectionalLight: `light_source_angle`, `intensity`, `atmosphere_sun_light`, `cast_cloud_shadows`.
  - SkyLight: `real_time_capture`.
  - SkyAtmosphere, VolumetricCloud, ExponentialHeightFog.
  - PPV `settings`.
- `unreal.PostProcessSettings` exposes every PPV field as an editor property, including:
  - Exposure: `auto_exposure_method`, `auto_exposure_bias`, `auto_exposure_min_brightness`, `auto_exposure_max_brightness`.
  - Local exposure: `local_exposure_method`, `local_exposure_highlight_contrast_scale`, `local_exposure_shadow_contrast_scale`, `local_exposure_detail_strength`, `local_exposure_blurred_luminance_blend`.
  - Tone and colour: `white_temp`, `film_slope`/`toe`/`shoulder`/`black_clip`/`white_clip`, `color_saturation`.
  - Post: `bloom_intensity`, `vignette_intensity`, `film_grain_intensity`, `scene_fringe_intensity`.
  - Lumen and GI: `lumen_scene_view_distance`, `lumen_scene_detail`, `lumen_scene_lighting_quality`, `lumen_final_gather_quality`, `lumen_max_trace_distance`, `lumen_skylight_leaking`, `dynamic_global_illumination_method`, `reflection_method`, `ambient_occlusion_intensity`.
  - Source: https://dev.epicgames.com/documentation/en-us/unreal-engine/python-api/class/PostProcessSettings
  - A `sharpen` field was not confirmed; use the cvar instead (UNVERIFIED).
- **Override flags:** each PPV value has a matching `override_<name>` bool that must be set True, or the value is ignored (e.g. `override_auto_exposure_method`, confirmed on the API page).
- **Struct copy pitfall:** `pp = ppv.get_editor_property("settings")` returns a struct. Modify it, then **write it back** with `ppv.set_editor_property("settings", pp)`. That the read returns a copy is UNVERIFIED in docs but widely reported; write back regardless.
- **Materials:** `unreal.MaterialEditingLibrary` provides:
  - `create_material_expression`, `connect_material_expressions`, `connect_material_property`, `recompile_material`, `layout_material_expressions`.
  - Material instance setters, including `set_material_instance_runtime_virtual_texture_parameter_value`.
  - `set_material_usage`.
  - Full method list: https://dev.epicgames.com/documentation/en-us/unreal-engine/python-api/class/MaterialEditingLibrary
  - Build master materials once by script, then drive everything through instances.
  - `bEnableTessellation` is an EditAnywhere UPROPERTY, so it is likely reachable as `enable_tessellation` (UNVERIFIED name).
- **Cvars:** write project-wide ones to `Config/DefaultEngine.ini` `[/Script/Engine.RendererSettings]` (`r.Nanite.Foliage`, `r.DefaultFeature.AutoExposure.ExtendDefaultLuminanceRange`, `r.VirtualTextures`; restart-required ones *must* go here). Runtime ones go through `unreal.SystemLibrary.execute_console_command(world, "r.X v")` (UNVERIFIED here, standard API) or a Device Profile or Scalability ini.
- **PCG:** set node settings (`points_per_squared_meter`); generate with `ExecuteGraphInstance`, because `Generate` is not exposed [DOC].
- **Headless runs:**
  - `-run=pythonscript -script=…` does **not load levels automatically**.
  - `-ExecutePythonScript` launches the full editor.
  - Don't use `py` in ExecCmd.
  - Python is Experimental and editor-only [DOC].
  - Landscape layer painting and Grass Type assets: Python coverage is partial and UNVERIFIED. Import weightmaps instead of painting.

---

## 10. Ten highest-leverage fixes for the "model railway" symptom, in order [PRAC, built on the sources above]

1. **Lock exposure and turn on local exposure.**
   - Extended luminance range on; Manual (or Min = Max) EV100 per preset: 14.5 midday, 13 low sun, 12 overcast.
   - Local exposure highlight/shadow contrast 0.8 / 0.9.
   - Physical sun ~100k lux with SkyAtmosphere.
2. **Recalibrate every albedo** into the table ranges (most surfaces sRGB 60–150). Cut global saturation to ~0.9. Check with the Base Color buffer view.
3. **Aerial perspective and haze.** Aerial Perspective View Distance Scale 4–10, a higher Mie scattering scale, and height fog tied to the atmosphere, so 1–2 km is clearly hazed.
4. **Kill the horizon line.** A far terrain ring, an irregular tree-line silhouette (HLOD or impostors) and haze; no visible world edge.
5. **Macro variation at 2–10 m** on ground and walls (world noise × per-instance random), plus roughness variation 0.6–0.95. Hex-tile the ground and render.
6. **Ground the buildings.** RVT ground blend on wall bases, a rising-damp band, and DBuffer and mesh decals for leaks, stains, cracks and patches placed by the generator. Replace the soft world masks.
7. **Geometry depth from Blender.** Window reveals, sills, eaves, gutters, bevels, roof sag, ≥ 10 cm walls. Nanite displacement on roof tiles and cobbles only. No POM.
8. **Clumped ground scatter.** Grass clumps at 4–10/m² with 3–10 m density noise, tall weed bands at verges and fences, stones and debris. Worn tracks with tyre ruts. Broken road edges.
9. **Vegetation mass.** Hedges on every plot boundary, garden trees, a woodland edge. Two-sided foliage with subsurface. Trial Nanite Foliage (voxels, assemblies) on one self-built tree species.
10. **Light and shadow quality.** Cloud shadows on, sun Source Angle 1–2° for hazy or low sun, Lumen Scene View Distance 400–500 m, short-range AO on, TSR thin-geometry detection on, no DOF, bloom ≤ 0.4, no chromatic aberration.

---

## What I could not verify

- **Albedo colour space.** That the physicallybased.info values are linear: the site doesn't say, and I inferred it from its Cycles renders. I found no sourced values for render/plaster, roof tile, soil or dry grass, so those ranges are practitioner estimates.
- **Scatter densities.** The per-m² figures for grass, weeds, stones and debris "that read as real" have no authoritative source; I found no GDC talk with such numbers.
- **Costs.** The 2080 Ti cost of volumetric clouds, volumetric fog, Lumen High and Nanite Foliage. Epic numbers are for consoles: Lumen High at about 4 ms at 1080p internal.
- **Lumen Lite.** Its visual quality, and whether to prefer it on a 2080 Ti.
- **5.8 rendering release notes.** The dev.epicgames.com pages render client-side and returned no text. My 5.8 facts come from the forum announcement and local engine source only.
- **Nanite tessellation in 5.8.** No official 5.8 doc page text was retrievable. Behaviour comes from source cvars and a forum regression report.
- **Mesh decals with Nanite in 5.8.** Not checked.
- **Python details:**
  - Whether `PostProcessSettings` has a `sharpen` field.
  - The exact Python name of `bEnableTessellation`.
  - The struct-copy semantics of `get_editor_property`.
  - Python coverage of Landscape layer painting and Grass Types.
- **Procedural Vegetation Editor.** Whether it is usable without Megascans-derived presets.
- **Fog Screen Space Scattering.** Its visual effect on distant haze.
- **Local exposure with Lumen.** The "always on with Lumen" advice comes from a search summary of the Japanese and Chinese docs; I did not read it verbatim.
