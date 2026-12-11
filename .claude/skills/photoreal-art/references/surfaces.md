# Surfaces: layers, calibration, weathering, decals

Tags and gates: see SKILL.md. Light must pass its gate before a surface is judged. The channel layout is the
pipeline's (`pipeline.md` section 2); this file says what goes into it.

## 1. How a surface is built today

- A kit names **layers** (`assetlib.Layer`): a generic CC0 tiling set projected in object space at `size_m` metres per
  repeat, `tint` (linear multiplier), `roughness`, `metallic`, `dirt` (how strongly occlusion and grime darken it),
  `wear` and `wear_rgb` (edge chipping colour) [disk].
- The mask bake writes `masks_aeg.png` on the `mask` UV: R ambient occlusion (1 = open), G edge wear (1 = edge),
  B grime and streaks (1 = dirty) [disk]. The hand-off bakes `bc.png` (layer colour with dirt and wear), `n.png`,
  `orm.png` and `masks.png` from it (`pipeline.md`).
- In Unreal an asset with a layers manifest gets one material instance per layer, `MI_<id>_<layer>`, which projects
  the CC0 set in mesh space and dirties and wears it with `masks_aeg` [disk: `tools/unreal/import_street_assets.py`].
- So the levers are: the layer values, the layer split (which faces get which layer), the geometry the masks are
  baked from, and the mask bake itself. What the research asks for beyond that (no occlusion in base colour, a damp
  channel, per-building variation) is a proposed migration (`open-questions.md` M1-M3), not something an art issue
  adds on its own.

## 2. Base colour calibration

Measure each surface as the sRGB encoding of the median linear luminance (`0.2126 R + 0.7152 G + 0.0722 B`) inside
that surface's mask: on the layer's colour before dirt, on `bc.png` per layer slot, and in the engine's Base Color
buffer. Non-metals 50-243 [gate] (the outer limit for any surface; each row's own range below is narrower and provisional);
below 50 only for the named dark rows [gate, provisional]; metallic exactly 0 or 1
[gate]. Each row's range is [gate, provisional] unless marked [doc]. BLOCKED until the albedo checker and its data file
exist (SKILL.md "Tools the gates need"); this table becomes that file.

| Surface | Linear luminance | About sRGB |
|---|---|---|
| Fresh asphalt, charcoal, soot | 0.02 [doc] (floor 0.015) | 39 |
| Worn asphalt | 0.06-0.10 (Epic 0.08 [doc]) | 69-89 |
| Moist soil | 0.04-0.08 | 56-80 |
| Bare dry soil | 0.10-0.19 (Epic 0.13 [doc]) | 89-121 |
| Green grass | 0.10-0.21 (Epic 0.21 [doc]; about 0.12 [practice]) | 89-126 |
| Dry or winter grass | 0.10-0.16 | 89-111 |
| Aged concrete | 0.19-0.35 (fresh 0.51 [doc]) | 121-160 |
| Pale lime render, aged | 0.30-0.50: a compromise band, not an overlap (sources give 0.25-0.40, 0.30-0.48, 0.35-0.55) | 149-188 |
| Painted render, pastel | sRGB value 140-175, saturation under 0.25 | |
| Red brick | 0.12-0.22 (about 0.13 [practice]) | 97-129 |
| Muted clay roof tile | 0.10-0.23 | 89-132 |
| Dark slate | 0.07-0.16 | 75-111 |
| Military green paint | 0.06-0.10 | 69-89 |
| Sand-coloured paint | 0.25-0.35 | 137-160 |
| Fresh snow | 0.81 [doc] | 232 |
| Raw metal (metallic 1) | sRGB 186-255 [doc] | |

## 3. Roughness [estimate]

| Surface | Roughness |
|---|---|
| Lime render, dry / damp | 0.60-0.85 / 0.40-0.60 |
| Brick face / mortar | 0.60-0.82 / 0.78-0.95 |
| Clay tile / deposits, lichen | 0.45-0.72 / 0.75-0.90 |
| Sheet: paint / bare metal / rust | 0.35-0.60 / 0.25-0.45 / 0.70-0.90 |
| Paint on joinery / bare wood | 0.28-0.50 / 0.60-0.82 |

Log roughness p5/p50/p95 per state at the mips sampled at 40 and 150 m. A clean single-state surface may be narrow;
a worn surface must show its states (dry, damp, deposit, bare) where the masks and the construction data put them.
Metallic 0 on paint, rust, dirt and brick: today vehicle paint, `ProfileSheet` and soldier parts are fractional
[disk], which fails the gate.

## 4. Weathering by cause

Soft noise masks read as stickers: real marks have a cause, a direction, a source edge and a hard boundary on at
least one side. Today's grime bake mixes vertical noise, blotches, under-ledge occlusion and a height splash [disk];
the run 20 ageing put a full-width panel under every window and streaks on a fixed 0.28 m lattice [disk]. New marks
are anchored to features the generator knows (its anchor list, `pipeline.md` section 1). Sizes [estimate] except where
tagged:

| Mark | Anchor and shape | Edge |
|---|---|---|
| Rain streaks | from sill drip ends and corners: 2-6 strips of 3-15 cm, straight down, widening 10-30%, 0.5-2.5 m; centres may wash lighter [practice] | hard top and sides, soft bottom |
| Rising damp | from the ground to 0.5-1.5 m [practice], varying 10-20 cm over metres; 15-30% darker, slightly smoother | sharp wavy tide mark, 2-4 cm salt line above |
| Splash | 0.15-0.5 m band with nearby soil colour | ragged |
| Gutter and downpipe leaks | at the joint, vertical, 0.1-0.4 m wide | hard top |
| Patch repairs | rectangles on the construction grid, 0.3-2 m, value 5-15% off, own roughness | hard, straight |
| Tile and brick batches | each unit 3-8% value and up to 3 degrees hue; a few runs of another batch | hard per unit |
| Moss and algae | north and shaded faces, under drips, ledges, tile overlaps | clumped |
| Edge wear | convex edges at hand and knee height, exposed corners | hard, broken |
| Soot | above chimneys and burnt openings, spreading upward | soft above, hard at the source |

Principles: anchored; anisotropic along gravity; a hard threshold plus a separate soft halo; every mark changes
roughness as well as colour; cut the dirt back by about 30% after the first pass [estimate]. Changing the shared mask
bake in `assetlib.py` changes every kit: that is migration M2, not an art-issue edit. Until it lands, add anchored marks
as DBuffer decals (section 5) and tune the existing layer `dirt` and `wear` values.

## 5. Decals

One-off marks (soot over an opening, a leak, an oil stain, a road patch) are DBuffer decals with a real shape and
their own normal and roughness, placed from generator anchors; `r.DBuffer` is on by default [disk]. Intact buildings
carry none today [disk]. Mesh decals are a trial only: they are not Nanite and are pushed toward the camera with
distance [practice] (Q8).

## 6. What it is made of

`data/constructions.json` holds records per material (`materials`: lime render, cement render, brick ...) and per type
(`walls`, `roofs`, `floors`, `openings`, `defaults`) [disk]. Each building's `construction` object in
`data/maps/*/map.json` assigns walls, skin, roof, floors and openings [disk]. The sim reads them for strength and
failure; art reads the same records for the surface, what shows inside a hole and what rubble falls. A skin over a
structure (render over brick) shows the structure where the skin is lost. Both files are design data.

## 7. Master material in Unreal

One master per surface family; per-building variation from Custom Primitive Data or per-instance custom data, never a
material instance per building (run 20 has one per building per set [disk]). Details: `unreal.md` section 2.
