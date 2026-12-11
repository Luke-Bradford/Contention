# Vegetation: canopy, hedges, shrubs, grass

Tags and gates: see SKILL.md. Canopy mass is the second-largest gap after layout: at 150 m the village shows empty
lawns and bare trees as thin grey scribbles, while the targets have dense, porous crowns.

## 1. How much and where

On gameplay maps tree positions, hedge lines and density are design data in `data/maps` (`dressing.json`): art
proposes counts through a `role:design` issue. On look-dev maps art places them. Place canopy first, then understory,
then ground cover. `count = density x eligible area in m² / 10,000`; settle the count by plan canopy cover and by
overlap in the match camera. All values [estimate].

| Type and place | Density | Size |
|---|---|---|
| Street and avenue trees on planted strips | 90-170/ha of strip, uneven rows 12-18 m apart, broken at drives | crowns start 8-14 m high, 5-9 m wide |
| Residential blocks, gross | 35-65 shade, 20-45 fruit or volunteer, 4-10 conifers per ha | shade 8-17 m; fruit 3-6 m; conifers 10-19 m |
| Residential plan canopy cover | 25-40% including plot margins | |
| Rail, yard and industrial margins | 110-230 trees and 300-800 shrubs per ha | trees 5-12 m; shrubs 0.6-2.5 m |
| Distant shelterbelts | 220-450/ha, 55-80% plan closure, uneven crests | 9-20 m |
| Open fields | 0-4 trees/ha | |
| Garden hedges | 100-250 linear m/ha gross | 1.0-2.0 m high, 0.8-1.6 m deep |
| Tufted clumps | 1,500-5,000/ha in verge, swale and uncut masks only | 0.10-0.45 m |

- Spacing 4-7 m for shade trees, 2-4 m for fruit trees; clear of buildings, paving and wires.
- Big trees seed medium ones, which seed small ones and bushes; several growth stages per species and fewer species
  per rule look more natural [practice].
- **Season must match the target.** The map's dressing is winter-bare [disk]; the town-edge target is autumn. Which
  season an issue builds is a lead ruling (`open-questions.md`).

## 2. Trees and hedges in Blender (own generators only)

- Generators live in `tools/art/vegetation/`. Today: recursive branch cylinders, pine "needle masses" of
  noise-displaced ellipsoids, hedges of lumpy ellipsoids per 2 m cell [disk]. Replace them; do not tune them.
- Skeleton by a seeded space-colonisation script: attraction points in a crown volume, growth step 0.1-0.3 m, kill
  distance twice the step, radius by the pipe model `r_parent² = sum(r_child²)` [estimate]; curve to mesh. Tiered
  branch silhouettes, irregular crown lobes, visible holes, trunk flare.
- 5-8 deciduous families with 2-4 crown or leaf-retention variants each, 2-3 conifer forms [estimate].
- Geometry: trunk and the first 2-3 branch orders. Twigs under 1-2 cm are cards 0.3-1 m long along the branch
  [estimate]. A bare crown reads by its grey-brown haze: 40-70% coverage against the sky [estimate].
- Leaves: opaque curved leaf clusters, or tight crossed cards with little empty alpha [practice].
- Hedges: a bent envelope with lean, gaps and old woody turns, broken by sprays: a remeshed hull with an irregular top
  and 5-15 cm displacement, then cards placed with Geometry Nodes Distribute Points on Faces and Instance on Points
  [disk: node names]; ragged at 5-20 cm, dark baked interior [estimate].
- Textures: bark 128-256 px/m; leaf atlas 1-2K per family; leaf tint kept separate from stem material [estimate].
- Export through the pipeline hand-off (`pipeline.md`) where the kit runner fits; whether `kitrun.py` handles
  foliage cards and its single mask UV is untested (`open-questions.md` Q29).

## 3. Shading

- Two Sided Foliage shading model with Subsurface Color for leaves [doc]: subsurface a darker, more saturated leaf
  colour at 0.3-0.5 of the albedo; roughness 0.55-0.80; 5-15% luminance variation per leaf batch [estimate].
- Boost leaf normals by (1, 1, 0.2); enable `bGenerateDistanceFieldAsIfTwoSided` on foliage [practice].
- Today's plant material is opaque default-lit, a lerp of two constants, constant roughness, no normal [disk].

## 4. Nanite, wind, shadows

- On Nanite, masked pixels cost nearly as much as drawn ones: prefer opaque leaf geometry with Preserve Area on
  foliage only [doc]. Compare against non-Nanite masked cards with LODs before choosing (Q6).
- Trees static in the base presets. WPO on trees invalidates virtual shadow pages every frame (one report: 20 ms
  against 2 ms) [practice]: set `WorldPositionOffsetDisableDistance` and Shadow Cache Invalidation Behavior Static
  [disk: property names]. Optional near grass-tip WPO 2-4 cm, disable distance 35-50 m [estimate].
- Trees and big bushes cast virtual shadows; grass and small clutter do not [estimate].
- Canopies over-occlude under software Lumen [practice]; if dark patches appear, trial
  `r.Lumen.ScreenProbeGather.ScreenTraces.HZBTraversal.SkipFoliageHits 0` [disk: `LumenScreenProbeTracing.cpp`, default 1; the
  benefit is one practitioner report, so A/B it].

## 5. Distance

- Far belts beyond about 400 m [estimate]: Upper Hemisphere impostors from the Impostor Baker plugin [doc]. It is
  not enabled in `Contention.uproject` (enabling it is unreal-lane work) and it is Blueprint and Editor Utility Widget
  content only [disk], so it cannot be read or driven from Python without a proven headless call (Q30). Epic's settings
  of 12 frames per axis and 2048 textures [doc] use a parameter name we have not confirmed.
- Nanite Foliage (assemblies, voxels, skinned wind): `r.Nanite.Foliage`, `r.Nanite.AllowAssemblies`,
  `r.Nanite.AllowVoxels` default 0 and are read-only project settings [disk]; experimental. Trial in a branch only
  (Q7). Voxelize overwrites vertex colour alpha [doc].

## 6. Checks

Plan canopy cover per mask against section 1 (`bands.txt`); crown coverage against the sky per family in the 150 m
frame; the worst canopy pan with Nanite overdraw and shadow-depth time in `frametime.txt`; no ring where grass ends.
