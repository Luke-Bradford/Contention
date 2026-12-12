# Verification of audit.md (2026-12-11), read-only

Checked against `d:/Repos/Contention` `main` (c2f62a1) and the worktree `.claude/worktrees/unreal-705`. The worktree is at
581100c, three commits behind main (none of them art). It has **no modified tracked files**, only 16 untracked additions
(`ContentionLightRig.*`, `setup_material_705.py`, `building_kit_705.py`, run scripts). So every main-side claim below holds
in the worktree too, except where noted. Engine facts were checked in `D:/UE/5.8` source.

---

## 1. Grass fades out at 110 m, gone at 170 m; the 150 m camera is about 190 m from the ground, so it shows no grass. PARTLY

Read: `Source/Contention/Private/ContentionCover.cpp:18-43,146-152`; `ContentionMapView.cpp:838-884`;
`ContentionCameraPawn.cpp:295-333,368-381,415-433`; `Config/DefaultGame.ini:8-25`; `tools/unreal/run_village_look_shots.ps1:7-43`;
WT `run_705_shots.ps1:21-45`; `tools/unreal/ContentionCapture.ps1:81`; `tools/unreal/setup_dressing.py:336-372`;
engine `InstancedStaticMesh.cpp:1767-1778`, `Shaders/Private/Nanite/NaniteCullingCommon.ush:430-447`, `Config/BaseScalability.ini:110-128`.

- **The fade values are right.** `grass_rough` is `{110, 170}` (line 32). `BuildCover` passes them to
  `HISM->SetCullDistances` (line 869), and `M_Cover_*` dithers on `PerInstanceFadeAmount`.
- **What the distance is measured from.** On the GPU-scene path, `GetInstanceDrawDistanceMinMax` hands the raw
  `EndCullDistance` to the culling shader. That shader measures from the view origin to each instance's centre. On this path
  `r.ViewDistanceScale` is not applied, and no project config sets `foliage.*`, `r.ViewDistanceScale` or `sg.*`. So the
  distance is camera to clump, with nothing scaling it.
- **The 150 m camera.** `CameraHeight 150` with `CameraPitch -52` puts the eye exactly 150 m above the focus ground. The eye
  is `Focus - Dir*H/sin(pitch)`, so the slant to the frame centre is 150/sin 52° = **190 m**.
- **The edges of the frame.** The capture is 1920x1080 with FieldOfView 50 (horizontal), so the vertical half-FOV is 14.7°.
  - Bottom-centre ray: 150/sin 66.7° = **163 m**.
  - Bottom corners: about 179 m.
  - Top edge: 248 m.
- **What that means for grass.** Only a thin strip at the bottom centre lies inside 170 m, and there `grass_rough` is about
  88% dithered out. So "no grass_rough at 150 m" is effectively true. But the follow-on, "every clump is culled, so the
  150 m ground is the flat texture alone", is **wrong**. The same table keeps other cover drawn across most or all of that
  frame:

  | Cover | Mesh | Fade starts | Gone at |
  |---|---|---|---|
  | `grass_verge` | tussock | 130 m | 200 m |
  | `sedge_tussock` | tussock | 130 m | 200 m |
  | `bracken_dead` | | 150 m | 230 m |
  | `reeds_low` | | 160 m | 240 m |
  | `log_fallen`, `stump` | | 220 m | 320 m |
  | `rock_low` | | 260 m | 360 m |

  The log `D:/Contention/work/705/after/s705.log:1506` shows 8,489 verge, 11,095 bracken, 775 sedge and 2,241 reed clumps placed.
- **The 40 m view.** Ground distances are about 43-66 m, so grass is fully drawn.

## 2. Main has auto exposure; sun is 1 lux (overcast) and 8 lux (low sun); the low-sun preset never applies its fog. CONFIRMED, one side remark wrong

Read: `tools/unreal/level_rig.py:15-31,117-191`; `level_rules.py:49-56`; `setup_battle_map.py:78-99`;
`setup_street_map.py:118,136`; `Source/Contention/Private/ContentionLookPreset.cpp:20-112`; `Config/DefaultEngine.ini:16`.

- **The battle map** spreads `**level_rig.OVERCAST` (`sun_lux 1.0`) into its look table and has no `exposure_fixed`.
  `level_rules.exposure` therefore returns histogram, and `spawn_lighting` writes `AEM_HISTOGRAM` with EV -4..16 (an
  extended luminance range, so effectively unclamped).
- **The low-sun preset** is `SunLux 8.f`. Its `FogDensity 0.011` and `FogColour` are declared, but the command body
  (lines 101-109) sets only sun rotation, intensity, source angle, shadow amount, colour, and sky intensity and colour. The
  fog-component header is included and never used.
- **The audit's side remark "no table sets `exposure_fixed`" is wrong.** `setup_street_map.py:136` sets
  `"exposure_fixed": -1.8`, so the street look-dev level has fixed exposure. That level is not the battle map.
- **Context.** Under histogram exposure the absolute lux means little. What matters is the sun-to-sky balance, which was
  never measured on main.
- **Worktree.** The untracked `ContentionLightRig.cpp` replaces all of this when it is used. It applies fog density and
  falloff (lines 201-204), locks EV with min = max (lines 133-140) and uses a 1,500 / 55,000 lux sun. It is not on main.

## 3. Wall colour is one tint over sets whose variation was cut to about 22%; r21 removes all variation wider than 0.5 m; only ±8% macro is added back. PARTLY (the r21 half is wrong)

Read: `D:/Contention/work/assets-r20-map01-buildings/source/textures.py:22-31,54-63,145-200`; `buildings.py:43-73,663,695-699`;
`tools/unreal/setup_buildings_r20.py:145-353`; `D:/Contention/work/assets-r21-materials/build_sets.py:28-55,447-452`;
WT `setup_material_705.py:39,49,273-280,305`.

- **One tint per building: true.** Walls get `tint=style.facade` (buildings.py:695) as a flat vertex colour, which
  `M_Building` multiplies with BC. The tint is one per building, or per wing where `WING_FINISHES` applies.
- **The "22 percent".** `normalized()` is `target + (rgb - mean) * 0.22` for LimeRender. That keeps 22% of the source's
  deviation (amplitude), which is about **5% of its variance**, not "22% of the variance" as audit.md:100-101 says. The
  conclusion (very flat lime) stands, and is stronger than the audit says. Other sets keep more: TimberBoard .63,
  CastMineral .37, ProfileSheet .34. Brick .66 and clay .38 also get a random tint per tile.
- **Main has more than tint × set.** `M_Building` also lerps in mask-driven fade or chalk (Ageing2.G ×1.22),
  bare-brick patches, soot, dirt, moss and repair. These come from the baked UV1 masks. So the "only dirt masks" variation
  is really "only the baked masks", which is substantively the same point.
- **r21 "no variation wider than about 0.5 m survives": WRONG.** `broad_luma(lum, .49)` is a Gaussian blur with
  **σ = 0.49 m** (15.7 cells of 3.125 cm, transfer `exp(-2π²σ²f²)`). The result is subtracted from luminance only, so it is
  a soft high-pass, not a 0.5 m cutoff. Luminance kept, by wavelength:

  | Wavelength | Luminance kept |
  |---|---|
  | 1 m | 99% |
  | 2 m | 69% |
  | 4 m (the tile period) | 26% |

  Chroma is untouched. A 4 m tile cannot carry anything wider than 4 m anyway.
- **±8% macro: confirmed.** `MACRO_AMOUNT = 0.08` reads the weathering tile's R at 11 m and 3.4 m, 0.6/0.4 weighted. The real
  range is narrower than ±8% because R rarely spans 0..1.
- **Scope of the worktree change.** It applies only to `BUILDINGS = ("village_house_2", "village_church")`. Every other
  building stays on main's `M_Building`.

## 4. No bevels, flat per-triangle normals, perfectly planar walls and roofs. CONFIRMED

Read: r20 `model.py:208-284`; `glb.py:12-33`; `buildings.py:20-26,960-976`; `tools/unreal/setup_buildings_r20.py:409-433`.

- **No bevels.** Every solid is built from raw faces by `face`, `polygon`, `prism`, `block`, `beam` and `tube`. "bevel" or
  "chamfer" appears nowhere in buildings.py.
- **Flat normals.** `glb.py:22` writes one cross-product normal per triangle onto that triangle's vertices, and the vertices
  are deduplicated including the normal, so every face is hard. Unreal imports the file's normals and does not recompute
  them. Gutters, downpipes and other `tube` parts are faceted too.
- **Planar.** Roof top and bottom are exact `plane.z(p)` (+0.10). The only noise in the geometry is horizontal opening
  stagger (`buildings.py:552`). There is no sag, lean or vertex jitter.

## 5. Window-wide dark rectangles, evenly spaced eave bars, rectangular repairs, about 28 px/m. CONFIRMED, with details

Read: `tools/unreal/building_age.py:268-354,366-388`; r20 `model.py:117-127`; `buildings.py:155,207,247,445-452`;
`setup_buildings_r20.py:270-301`.

- **Under windows.**
  - `body = smooth(w/2+.25, w/2-.05, dt)` spans the full window width plus 0.25 m. It runs for 1.5-4 m × neglect, and its
    floor is 45% because of the `(0.45+0.55*smooth(...noise1 0.22 m))` term.
  - A reveal darkening of the same width (`*0.4`, decay 0.12 m) sits on top.
  - The top edge is hard at the sill, the bottom fades exponentially, and the sides are soft over 0.3 m. In the material
    it is multiplied by the tiling grain (`edge = 0.55 + 0.9*wd_r`).
  - So the shape is a soft-bottomed panel, not a hard rectangle. The "panel under every window" read is correct.
- **Eave streaks.** Value noise on a fixed **0.28 m lattice** along the wall (`noise1(t, 0.28, ...)`), constant in z apart
  from the exponential fade. That is quasi-regular vertical bars, about one cell per 8 texels at the mask's resolution.
- **Repairs.** `_rect` writes hard-edged, axis-aligned rectangles of value 1.0 (and `_roof_patch` does the same on roofs).
- **Resolution.** There is one chart per wall, 324 usable px wide (340 - 16). A 12 m wall gets 27 px/m horizontally. The
  vertical density is about 82 px/m for a 6 m wall, so the masks are anisotropic.

## 6. Roofs are a 10 cm slab with a tile texture; tiles are modelled only along eaves and verges. CONFIRMED

Read: r20 `buildings.py:25,960-992,1064-1094`.

- `ROOF_DEPTH = .10`.
- `build_tiles` `continue`s every tile that is neither in the eave row(s) nor within 0.146 m of a verge (the verge rule is
  LOD0 only).
- **Correction to the audit's wording.** It does not "skip every other tile": it skips the whole field.
- Modelled tiles are 10 mm prisms raised 12-32 mm. Only `CLAY` roofs get them; `SHEET` roofs are a plain slab.

## 7. No Landscape and no RVT: a procedural mesh on a 2 m grid, flattened under roads and villages. CONFIRMED, with a nuance

Read: `Source/Contention/Private/ContentionTerrainMesh.cpp:16-37,123-137`; `ContentionMapView.cpp:219-236`;
`simcore/include/simcore/grid.h:28`; `data/maps/greybox_01/map.json` (`relief`).

- **No Landscape, no RVT.** There is no `ALandscape` and no virtual-texture reference in `Source/`, `Config/` or
  `tools/unreal`. The ground is a `UProceduralMeshComponent` per 64-cell chunk plus a skirt. `kCellSizeM = 2`.
- **What "flattened" means.**
  - Only the cosmetic undulation (0.34 × 45 m noise + 0.16 × 13 m noise) is masked to 0 on any corner touching
    road, urban or water. The sim height stays.
  - Value noise is 0..1, so the undulation is always **positive**, from 0 to 0.5 m. Roads and villages therefore sit up to
    0.5 m *below* the surrounding fields, with a ramp one cell (2 m) wide.
  - The sim relief of the whole map is one ridge (`ridge_ne`, 8 m, half-width 160 m), so villages are dead flat.

## 8. Vegetation materials are opaque, with constant roughness, no normal, no foliage shading model and no wind. CONFIRMED

Read: `tools/unreal/setup_dressing.py:58-75,265-333,336-372,508-509`; searched `tools/` for TWO_SIDED_FOLIAGE, subsurface,
wind and WPO.

- `build_plant` makes a default-lit, opaque material:
  - Colour is a lerp of two constants by a CC0 ground texture's **roughness** channel, world-projected on XZ and YZ.
  - Roughness is the constant `p["rough"]` and specular is 0.3.
  - There is no normal input, no two-sided flag and no world-position offset.
- No TWO_SIDED_FOLIAGE or subsurface shading model, and no SimpleGrassWind or PivotPainter, exists anywhere in `tools/`.
- Battle-map trees, hedges and shrubs all load `/Game/Environment/Dressing` meshes with these `M_Plant_*` materials.
- One small correction: the meshes are Nanite instanced (`used_with_nanite`), not "plain ISM".

## 9. Window glass is opaque and dark, with almost no reflection at 40 m. CONFIRMED in code (reflection strength not code-checkable)

Read: `tools/unreal/setup_buildings_r20.py:54,316-344`; WT `setup_material_705.py:366-385`.

- **Main.**
  - Glass is the opaque `M_Building` with `GlassMix = 1`.
  - Base colour is a 0.006-0.026 linear room value, from a hash per window cell; a few cells get a curtain colour.
  - Metallic is 0, specular 0.5 (F0 0.04), normal flat.
  - **Roughness is 0.3.** The audit does not say this, and it is a direct cause of the weak, blurred sky reflection.
- **Worktree.** `M_BuildingGlass` is opaque too, with roughness 0.07-0.24 from grime.
- **Physics.** Even with perfect glass, Fresnel at the 52° view is only about 5%. Windows seen from this height are
  physically dark-ish, so "black holes" is partly expected and partly the 0.3 roughness.

## 10. Vehicle paint has partial metallic and a pale chalk layer; soldiers get an unlit side-colour overlay at 40 m; soldier colour is multiplied up for exposure. PARTLY

Read: `D:/Contention/work/assets-r13-army/source/materials.py:25-131`; `tools/unreal/setup_vehicles_r13.py:150-200,250-255`;
`tools/unreal/setup_units.py:180-238,366-406`; `Config/DefaultGame.ini:153-160`;
`Source/Contention/Private/ContentionBattleView.cpp:122,506-553`; `D:/Contention/work/assets-r15-soldiers-b/source/atlas.py:44-116`.

- **Vehicle metallic: true.** `metal = 0.02 + chip*0.30`. The paint is 0.02 everywhere and up to 0.32 at chips. Other
  parts are fractional too: steel .58, "light" .19, "dark" .15. Unreal passes ORM.B straight to Metallic.
- **Chalk: overstated.** `lerp(color, #aaa28b, chalk*0.24)` is weighted by a noise mask,
  `band(.57*mottled + .43*n2, .38, .71)`. It is 0 to 24% by place, not "24% over everything".
- **Soldier overlay: the audit's numbers are wrong because config supersedes them.**
  - The overlay is unlit, translucent, divided by eye adaptation, and on by default (`GSoldierTint = true`).
  - The audit quotes the material defaults: 40-110 m, 50% body, 50% top. But `DefaultGame.ini` sets **Near 35 m, Far
    100 m, body Opacity 0.0, Rim 0.35, Top 0.4, Glow 1.2**, and `ContentionBattleView.cpp:536-541` applies these.
  - So there is **no body fill**: it is a rim plus a top cap.
  - Fade is by pixel depth. At the 40 m camera the depth to the men is about 50 m, so the cap is at about 25% of
    full strength (about 0.1 opacity). At 150 m it is at full strength.
- **×2 kit brightness: true** (`KIT_BRIGHTNESS = 2.0`). But the stated reason is Blender's display transform against the
  engine's, not exposure as such.
- **r15 soldier atlas.** Fractional metallic as well (weapon paint .10, glass .30, steel .76), and albedo is pre-multiplied
  by `ao**0.56` on top of the ORM AO.

## 11. About 60 dressing items are logged as not drawn. WRONG as stated

Read: `D:/Contention/work/705/after/s705.log:1495-1508`; `Source/Contention/Private/ContentionMapView.cpp:1286-1294`;
`ContentionDressing.cpp:259-275,310,381,460`; `ContentionCivilFleet.cpp:37`; `ContentionMapViewTrim.cpp:138`.

- **What the log line is.** `NotDrawn` belongs to the prop or tree scatter pass alone. Its line lists 66 names, but many
  of them are drawn by other passes in the same log:

  | Drawn by | Items |
  |---|---|
  | Ground cover (log line 1506) | `grass_rough`, `grass_verge`, `bracken_dead`, `field_fallow`, `log_fallen`, `molehill`, `reeds_low`, `sedge_tussock`, `stump` |
  | Decals | `crater_decal`, `scorch_decal`, `garden_plot` (plot decals) |
  | Kerb stones (151) | `kerb` |
  | Fence posts and panels | `fence_post_wire` |
  | Civil fleet | `car_parked`, `car_burnt` |
  | Grey prop boxes | `garage`, `hen_house`, `lean_to` |
  | Ground paint or mask | `field_*`, `gravel`, `pavement`, `paving_path`, `track_dirt` |

- **The real count.** About **40** genuinely undrawn names, not "about 60". The audit's own "not drawn" examples
  `grass_verge`, `kerb`, `pavement`, `garden_plot` and `track_dirt` are wrong.
- **Grey boxes.** The log says **6** grey props (line 1498), not 4.

---

## Missed by the audit

1. **Not all ground cover is lost at 150 m.** At 150 m it is only grass_rough that vanishes, and the clumps that remain
   are sparse coarse tussock, bracken and reeds against bare texture. The real gap is the missing fine sward between
   about 110 and 250 m. Fixing it needs a far-grass or RVT/height-blended ground solution, not just a longer cull distance
   (which would also cost 682k clumps).
2. **Sunken roads and villages.** The undulation is always positive and masked off on road and urban corners. Every road
   and village therefore sits up to 0.5 m below the fields, with a 2 m ramp. At grazing low sun this can read as a trench
   edge along every road.
3. **The map has almost no landform.** One 8 m ridge on the whole map, plus at most 0.5 m of noise. The 150 m oblique and
   horizon views have nothing to model the light on. This matters more than micro-relief.
4. **Glass roughness is 0.3 on main.** This blurs the sky reflection into a dim smear and is a direct, one-line cause of the
   "black hole" windows.
5. **The soldier side-tint settings live in config.** `DefaultGame.ini` (35-100 m, rim and top only) supersedes the
   material defaults. Any change has to be made there, not in `setup_units.py`.
6. **Faceted tubes.** The flat-normal writer also faceted every `tube` (downpipes, gutters, round parts). They read as
   prisms at 40 m.
7. **Terrain tangents.** The terrain `CreateMeshSection_LinearColor` passes no tangents, so ProcMesh uses a constant
   (1,0,0) tangent for every vertex (`ProceduralMeshComponent.cpp:577`). This is harmless on near-flat ground but wrong on
   the ridge flanks for any tangent-space normal in `M_Terrain`.
8. **Sun:sky balance, not lux.** Under histogram exposure the absolute lux is largely irrelevant. What matters is the sun's
   direct light against the sky light's fill. The real-time sky capture also scales with the sun, because the atmosphere is
   lit by it. So the balance cannot be read straight from "1 lux vs intensity 2.6". It needs a grey-card measurement like
   #705's, which exists only for the worktree rig. Treat the main-side "1 lux / 8 lux" numbers as a symptom of unmeasured
   balance, not as the defect itself.
