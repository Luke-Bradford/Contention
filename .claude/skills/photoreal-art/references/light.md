# Light, exposure, atmosphere, Lumen, shadows, post

Tags and gates: see SKILL.md. Light is fixed and measured before any material is judged: under floating exposure every
colour judgement floats with the frame content. Scripting: set properties with `set_editor_property`; every Post
Process Volume value needs its `override_<name>` flag true, and the `settings` struct is read, changed and written
back whole every time [doc; practice] (`unreal.md` section 1).

## 1. Exposure (fixed in every capture)

- The project has `r.DefaultFeature.AutoExposure.ExtendDefaultLuminanceRange=True` [disk], so exposure values are
  EV100. Never change it: that breaks every exposure value [doc].
- One unbound Post Process Volume per preset: `auto_exposure_method` Basic, `auto_exposure_min_brightness` =
  `auto_exposure_max_brightness` = the preset's EV100, `auto_exposure_bias` 0.
- Starting EV100 [estimate]: sun preset `log2(sun lux x sin(elevation) / 2.5)` (the incident-light meter equation
  at ISO 100 [doc]), which gives about 14.2 for 100,000 lux at 28 degrees; overcast 12 (heavy overcast [doc]). Trim
  in 0.25 EV steps only after the grey cards pass.
- Today the battle map runs histogram exposure from -4 to 16 EV with a 1 lux overcast sun, and the look-dev street
  pins -1.8 [disk]. Neither is a preset to copy.

## 2. Presets and grey cards (`cards.txt`; gate 3)

Neither preset exists on main yet: the only fixed-exposure rig is in the uncommitted #705 worktree. The light gate is
BLOCKED until the rig is ported (SKILL.md "Tools the gates need").

**Sun preset (also low sun).** One Movable Directional Light: `atmosphere_sun_light` on, index 0; intensity 100,000
lux [practice] (zenith sun is about 120,000 lux [doc]) with the Sky Atmosphere dimming it at low elevation;
elevation from the target (town edge about 28 degrees: shadows 1.9x object height) [estimate]; temperature 5,200 K
[estimate]; `light_source_angle` 0.7 degrees [estimate] (default 0.5357 [disk]), up to 1.5 for hazy sun. Movable
Sky Light with `real_time_capture` on, intensity 1.0 [estimate].

**Overcast preset.** Sky Light from a specified cubemap of a generic CC0 overcast HDRI (licence logged), real-time
capture off; direct sun off at first; a weak broad directional light only if the cards require it, source angle 3-5
degrees [estimate]. Do not reuse the #705 overcast values (1,500 lux sun, sky luminance x45, orange sky tint [disk]):
they were tuned until one ratio fit.

**Grey cards.** Two identical matte horizontal cards of linear albedo 0.18: one in open sun, one blocked from the sun
but open to the sky. Read scene-linear luminance before tone mapping (needs the HDR metering capture: BLOCKED today;
`ShowFlag.VisualizeHDR 1` can spot-meter by eye [disk]).

| Preset | Open : blocked card |
|---|---|
| Sun | 2.5-4 : 1 [gate, provisional] |
| Overcast | 1.0-1.5 : 1 [gate, provisional] (#705 measured 1.48 [disk]) |

Also required: overcast casts no hard directional shadow; under low sun the ground in shadow keeps visible texture;
no clipped diffuse highlight; sky occlusion visible under eaves. Log EV100, sun lux, elevation, source angle, sky
source and intensity, both readings and the ratio.

## 3. Sky, haze, horizon (`depth_wedge.png`)

- Height fog coloured by the atmosphere: `r.SupportSkyAtmosphereAffectsHeightFog` on [disk] (a restart-required
  project setting, unreal lane), the fog's inscattering and directional inscattering colours black [doc].
- Starting values [estimate]: fog density 0.006, height falloff 0.20, start 50 m; Aerial Perspective Start Depth 0.1
  km; Mie Scattering Scale 1.0. Overcast street fog density 0.015-0.025.
- Height fog units [shader, #940]: extinction per metre (base e) = (ln 2)^2 x 0.1 x FogDensity, about 48 x
  FogDensity per km, not FogDensity x 100 per km. 1/e height = 10 / (Height Falloff x ln 2) m. To aim at a
  visibility, port the shader's line integral into a test rather than deriving it by hand.
- The main lever against the clean-air miniature look is the Sky Atmosphere's aerial perspective distance scale
  [doc]. The engine spells it `AerialPespectiveViewDistanceScale` (C++ setter
  `SetAerialPespectiveViewDistanceScale`; Python `aerial_pespective_view_distance_scale`) [disk]. Start at 1, try 2
  and 4 [practice]; the wedge decides, not the number.
- Depth wedge: repeated dark and neutral patches at 50, 150, 400 and 1,000 m, fog on and off. Sun preset: under 10%
  loss of patch contrast at 150 m and 20-40% by 1 km [gate, provisional]; skyline silhouettes stay distinct. BLOCKED
  today: no wedge scene exists.
- Volumetric fog off: it cannot be decoupled from the camera, ignores start distance and max opacity, and turns off
  at Low and Medium shadow quality; for top-down views Epic points to Local Fog Volumes [doc].
- Cloud shadows need cast cloud shadows on the sun (default off [disk]). For overcast, a grey sky with the cubemap
  sky light is cheaper than volumetric clouds [estimate].
- Horizon: terrain ring 2-4 km, a broken tree or roof skyline, haze over it, no visible world edge [estimate].
- `ContentionLookPreset.cpp` declares low-sun fog values it never applies [disk]: do not trust its comment.

## 4. Lumen

- Software Lumen is in use [disk]. Hardware against software on the 2080 Ti is open (`open-questions.md` Q1).
- PPV starting values [estimate]: `lumen_scene_view_distance` 40,000 cm (default 20,000 [disk] ends before the top of
  the 150 m frame at 243 m); `lumen_max_trace_distance` 20,000 cm; scene detail, scene lighting quality and final
  gather quality 1; skylight leaking 0; max roughness to trace reflections 0.4.
- `r.Lumen.Reflections.MaxRoughnessToTraceForFoliage 0` [doc].
- Lumen inputs (check with the views in `review.md` section 5): walls at least 10 cm thick; a mesh gets 12 cards by
  default (`MaxLumenMeshCards`; raise to 24 [estimate] or split the mesh); one merged multi-storey mesh self-occludes;
  a mesh imported small and scaled up gets a coarse distance field; a material override with a different blend mode
  or two-sidedness desyncs the distance field [doc]. Foliage needs Affect Distance Field Lighting on to enter
  software Lumen [doc]. Moving "static" actors invalidate the global distance field: find them with
  `r.GlobalDistanceField.Debug.LogModifiedPrimitives` [doc].

## 5. Shadows and ambient occlusion

- Virtual shadow maps are on [disk]. Softness comes from the source angle; reduce the angle before lowering ray or
  sample counts [doc].
- `r.Shadow.Virtual.SMRT.RayCountDirectional` is forced to 4 in `[SystemSettings]` [disk]; High and Epic use 8 [disk].
  `r.Shadow.Virtual.ResolutionLodBiasDirectional` stays 0; try -0.5 only for unresolved landmark contact [estimate].
- Contact shadow length 0 at first: virtual shadow maps make it largely unnecessary [doc].
- Keep `r.Lumen.ScreenProbeGather.ShortRangeAO` on [disk]: it draws the dark line where wall meets ground. No distance
  field AO on top [doc].

## 6. Tone, post, scalability (match and judging frames)

- Judging frames run at the High tier (`sg.GlobalIlluminationQuality=2`, `sg.ReflectionQuality=2` and the other
  groups at 2), logged in `camera.json` [estimate: Epic's 60 fps figure is for consoles [doc]]. At High,
  `r.TSR.History.ScreenPercentage` is already 100 [disk], so the project's override of it changes nothing there;
  the shadow-ray override (4 against 8) does. Moving those overrides is issue #721 (unreal lane).
- Stock filmic curve (slope 0.88, toe 0.55, shoulder 0.26, black clip 0, white clip 0.04 [disk]); do not edit it.
- Local exposure neutral first (highlight and shadow contrast 1.0, detail strength 1 [disk: defaults]); after the
  cards pass a trial at 0.8 / 0.85-0.9 is allowed [estimate]; never below 0.6 [doc].
- Bloom, vignette, grain, scene fringe, lens flare 0; depth of field and motion blur off; saturation 1.0 [estimate].
- `r.TSR.ThinGeometryDetection 1` (default 0 [disk]) for wires and fences [estimate]; check with `r.TSR.Visualize`
  [disk].
- Main rig code: `tools/unreal/level_rig.py`, `tools/unreal/level_rules.py`,
  `Source/Contention/Private/ContentionLookPreset.cpp` (unreal lane).
