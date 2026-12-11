# Ground: material, contact, roads, scatter

Tags and gates: see SKILL.md. The ground fills most of every gameplay frame and is judged before building surfaces.

## 1. What art may change

- **Representation is under review.** ADR-0004 (Landscape) stands until the lead writes a superseding ADR. Today the
  ground is a `UProceduralMeshComponent` per 64-cell chunk, built at load from the 2 m sim grid, with per-vertex class
  weights, no Runtime Virtual Texture and constant tangents [disk]. The measurements that decide it are issue #721
  item 3 and `open-questions.md` Q2 and Q3. Until an ADR says otherwise, an art issue does not change how the terrain
  is represented.
- **Heights are sim data** on gameplay maps (SKILL.md "Who owns what"). Relief, grade, roads and cover changes go to
  the design lane. Art owns the ground material, dressing meshes and scatter appearance.
- Section geometry that presents a road already in the data (kerb, gutter, camber) is dressing, allowed while the
  ground-parity gate holds (`scene.md` section 6).

## 2. Ground material

- **Layers come from data masks, not noise:** land use, slope, flow and drainage, height, "near building", path use,
  mow lines [practice]. Thresholded noise is allowed only as an edge breaker inside a data mask.
- **Bands** [estimate]: tiling detail at 0.5-2 m repeat (128-256 px/m); use-mask breakup at 2-8 m; drainage and
  growth at 8-30 m; field tint at 50-200 m. Vary texture phase independently of the macro tint.
- **Feathers** [estimate]: worn path edge 0.15-0.5 m; grass to dirt 0.5-2 m; yard margins 1-3 m.
- **Anti-tiling:** BaseMaterial hex-tile coordinate functions (`MF_ResolveCoordinateFrame_HexTile_BasicUV` and its
  siblings [disk]), low-contrast sources, and a distant "vista" texture made to match the near set [practice].
  `Texture_Bombing` [disk] is expensive and damages natural detail [practice]. Blend with Blend Material Attributes so
  normals blend too [practice]. The functions are binary assets: list their inputs and outputs from Python before
  wiring (`open-questions.md` Q28).
- **Roughness** [estimate]: dry asphalt 0.75-0.9; dry dust and gravel 0.8-0.95; damp asphalt 0.40-0.65 in local
  patches; puddles 0.06-0.18 with a flat normal. Base colour: `surfaces.md` section 2.
- **Wet:** puddles 0.3-2 m, irregular, only at real low points, with broken edges and dark damp shoulders; wet porous
  ground 20-40% darker [estimate]. One material parameter collection value drives wetness for ground, walls, roofs and
  vehicles.
- **Faults in the current `M_Terrain`** [disk]: two scales averaged 50/50 (both repeats visible); height blend from
  colour luma; crop rows as sine stripes; constant specular 0.35; relief from a normal map only.

## 3. Ground-to-object contact

- Runtime Virtual Texture blending is the standard route [doc]: ground meshes write base colour, normal, roughness
  and a world-height RVT; plinths, walls, kerbs, poles and props read and blend their base with
  `saturate(1 - max(0, PixelWorldZ - RVTWorldHeight) / band)`, band 12-30 cm [estimate], at 8-16 cm per texel over
  the core [estimate]. Whether today's procedural mesh can write an RVT is Q3; do not build on it before.
- RVT pitfalls [practice]: no virtual textures into the RVT output; blur means pool exhaustion or forced low mips
  (`r.VT.Residency.Show 1`); tiles may stay blurry after a camera jump, so captures warm up after every cut.
  `CameraDepthFade` does not work inside an RVT.
- Lane marks and thin stripes do not survive RVT mips: give them their own mesh strip or a DBuffer decal.
- No uniform dirt halo around buildings. Contact darkening follows grade, drainage and use.

## 4. Roads, paths, tracks

Today roads are a colour layer at 2 m vertex resolution with straight hard edges and no camber; kerbs read as thin
white lines at 40 m [disk]. Present them with section geometry on the sim's road:
- Road section [estimate]: crossfall 1.5-2.5%; kerb reveal 10-15 cm with a 1-2 cm bevel; gutter 0.25-0.5 m; lane
  marks 0.10-0.15 m; sections every 0.5-2 m, closer at bends; UV in metres along and across.
- Asphalt patches at 1-6 m; one-off repairs as DBuffer decals with their own colour, normal and roughness [estimate].
- Never a straight asphalt-to-grass line: 10-30 cm edge breakup, a 0.2-0.5 m gravel or soil shoulder, encroaching
  grass [estimate]. Field tracks: worn centre strip, two ruts 1.6-1.8 m apart and about 0.3 m wide, darker and wetter.
- Kerbs, walls, fences and hedges along plots: spline meshes (Nanite spline meshes are allowed [disk]). Lift road
  meshes clear of the ground and exclude scatter from road masks, or they z-fight and grass pokes through [practice].

## 5. Scatter and the far sward

- At 40-150 m blades are sub-pixel; the sward is colour and value clumping at 0.3-3 m plus mid-size objects that cast
  shadows [estimate].
- `grass_rough` fades from 110 m and is gone at 170 m [disk]; at 150 m only coarse tussock, bracken and reeds remain
  [disk]. Do not just extend the cull (about 682,000 clumps exist [disk]). Fix the far sward in the material: tint the
  ground under grass to the clump's mean colour at the cull distance and dither the fade with `PerInstanceFadeAmount`
  [practice]. No visible ring where clumps end.
- Tilt grass vertex normals upward so clumps shade like the ground [practice].
- Starting densities [estimate]: tussocks and tall weeds in a 0.5-1.5 m band along verges and fences, 2-6 per m²;
  stones 0.05-0.3 per m², clustered; debris and leaves 0.1-1 per m² near buildings; shrubs 0.01-0.05 per m² in groups
  of 3-7. Lawns and fields carry their sward in the material. On gameplay maps cover density is design data.
- Placement is computed by our seeded Python or C++; PCG or instancing only draws it [practice].

## 6. Battle marks

A map-wide render target (2048² over the slice map to start [estimate]) receives ruts, foot paths, scorch and crater
earth from sim events through `DrawMaterialToRenderTarget` [disk]; the ground material reads it. Cosmetic only.

## 7. Checks

Three transitions at 40 and 150 m beside the target (kerb to verge, plinth to soil, track to field); a 3x3 repeat
panel per tiling layer at 150 m with no readable repeat; patch samples per `review.md` section 4.
