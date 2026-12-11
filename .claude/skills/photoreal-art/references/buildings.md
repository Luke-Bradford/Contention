# Buildings: form, sections, roofs, openings, glass

Tags and gates: see SKILL.md. Building kits are `tools/art/pipeline/*_kit.py` run by `kitrun.py` (`pipeline.md`).
Footprints, heights and construction types of gameplay-map buildings are design data (`data/maps/*/map.json`).

## 1. Keep and fix (run 20 village buildings, the last full set)

- **Keep** [disk: audit]: reveals deep enough (glass about 29 cm behind the face, sills projecting about 12 cm);
  modelled ridge caps, gutters, downpipes and brackets; chimneys with pot and flashing; soffits and rafter tails; a
  0.35 m plinth; dim room boxes and curtains behind the glass; authored LODs.
- **Fix** [disk]: no bevels; one flat normal per triangle from the custom glTF writer (every face and tube faceted);
  walls and roofs as exact planes; the roof field a 10 cm slab with a printed tile texture; reveal returns in the
  wall material; glass roughness 0.3; one flat tint per building.
- Run 20 used its own writer and ageing atlas outside the pipeline. New building work goes through
  `tools/art/pipeline`; the run 20 path is not extended.

## 2. Order and form

1. Massing from the footprint, eave and ridge heights (`scale.md`). Overlay the silhouette on the reference in the
   photo-matched camera before any detail.
2. Roofline and silhouette breakers: chimneys, dormers, annexes, porches, lean-tos, overhangs.
3. Openings with depth, then trim (sills, lintels, string courses, plinth, fascia, gutters).
4. Then surfaces (`surfaces.md`). A surface reads as its material before any stain goes on it.

**Bevels and normals.** The pipeline bevels after the mask unwrap with one width for the whole asset
(`assetlib.bevel`: 8 mm, 2 segments, edges over 40 degrees [disk]). Pick the width for the dominant material
[estimate]: masonry 1-3 cm, timber 5-15 mm, sheet and hardware 2-5 mm. Per-material widths and Weighted Normals are a
proposed migration (`open-questions.md` M4). Outside the kit runner use the Bevel modifier (`limit_method='ANGLE'`,
`angle_limit` default 30 degrees, `face_strength_mode='FSTR_AFFECTED'`, `harden_normals`) and the Weighted Normal
modifier (`mode='FACE_AREA'`, `keep_sharp`, `use_face_influence`) [disk: names]; `bpy.ops.object.shade_auto_smooth`
takes an angle [disk]. A vertex-to-triangle ratio of 2:1 or more on a smooth-intended mesh is faceted [doc]: [gate].

## 3. Broken straightness (seeded per building; on look-dev and gameplay maps alike, inside the footprint)

| Defect | Magnitude [estimate] | Method [disk: names] |
|---|---|---|
| Ridge sag, old timber roofs | 3-10 cm mid-span on a 10 m ridge | Geometry Nodes Set Position, `-sag * sin(pi * t)` along the ridge |
| Wall lean, gable bulge | 1-3 cm per storey; bulge 2-5 cm | Lattice modifier, 2x2x3 points jittered from `random.Random(seed)` |
| Surface wobble | 0.5-1.5 cm over 1-3 m | Displace modifier along the normal; subdivide flat walls to about 0.5 m first |
| Settlement | sills and lintels 0.5-1 degree off level; one corner 2-4 cm low | rotate opening frames |
| Roof courses | lines wobble 5-10 mm; tiles lift 2-4 mm; 1-3% slipped or replaced | per-instance offset by tile id |
| Gutter | 1-2 cm sag between brackets | curve points dropped between brackets |

Apply before export. Ridges, eaves and wall tops deviate from a fitted line by 5 mm to 15 cm [gate, provisional].

## 4. Openings

- Reveal depth is real geometry: 10-25 cm generally, 18-25 cm in solid masonry, 5-15 cm in panel blocks, 25-45 cm for
  portals [estimate]. Reveal returns get their own layer (plaster return, stone dressing).
- Glass 3-6 cm behind the frame face; frame 5-8 cm proud of the glass; sills project 3-7 cm with a drip edge that
  sets where streaks start [estimate]. Balconies 0.8-1.4 m deep; shutters, porches and canopies as geometry.
- Proof: an oblique engine crop of one opening and one eave at 40 m beside the reference photo.

## 5. Roofs

- Volumes from ridges, hips and measured pitch (`scale.md`); thickness visible at verges and eaves. Eave 0.30-0.55 m,
  fascia 0.12-0.23 m, verge 0.15-0.3 m, ridge caps 5-8 cm proud, half-round gutters about 0.1 m [estimate].
- **The tile field is geometry.** A 0.35 m course facing the camera is 12 px at 40 m and 4 px at 150 m [disk-derived],
  so each course is a stepped strip standing proud by the tile butt, 2-3 cm [estimate]. Joints are baked normal and
  colour; per-tile value varies by tile id (`surfaces.md` section 4). Sheet roofs: corrugation breaks, laps and repair
  sheets as geometry, fine ribs as normal.
- Chimneys 1-4 on readable roofs; repair batches 0.3-2 m aligned to courses or sheets [estimate].

## 6. Walls, kits and Lumen

- Plinth 0.35-0.70 m visible, 2-5 cm proud [estimate]. Courses and trims carry round corners; never mirror a facade
  texture.
- Walls are closed solids at least 10 cm thick (`Solidify` before Bevel where thickness shows) [doc]. Unique arches and
  pre-cut damage: Boolean modifier with the `EXACT` solver, then clean and bevel [disk]. Damage inputs watertight
  [practice].
- Export houses as parts (walls per storey or face, roof, chimneys, trims), not one merged mesh: one merged
  multi-storey mesh self-occludes in Lumen and runs out of its 12 default cards [doc]. A roof as four parts (plane,
  ridge, fascia, eaves) [practice]. Grid 0.25 m; bays 2.5-3.5 m; storeys 3.0 m (shop ground floor 4.0 m) [estimate].
- Variety, seeded from a stable id: style per street, variant per house; per lot vary width, storeys, pitch (up to 5
  degrees), eave height and colour [estimate]; adjacent houses differ; at least 2 owner traces per building (repaint,
  shutters, fictional sign, dish, patched render, extension, garden use); check whole blocks at 150 m for repeated
  mass, setback and roof colour.

## 7. Glass

- Opaque approximation for every pane seen at 40-150 m: Default Lit, metallic 0, specular 0.5, roughness 0.05-0.15
  clean and 0.18-0.30 grimy, each pane its own roughness offset and a tilt up to 0.3 degrees [estimate].
- Base colour a dark room shade from a stable pane seed, curtain masks and a few brightness bands; a dark backing
  0.4-1.2 m behind near panes [estimate]. At the 40-53 degree view Fresnel reflects about 5% [disk-derived]: windows are
  dark by physics, but some panes must show sky under the sun preset at 40 m.
- Thin translucent glass only on separate non-Nanite near meshes; Nanite takes only opaque and masked [doc].

## 8. LODs

Nanite for opaque shells (`unreal.md` section 3). Non-Nanite far LODs keep the silhouette and bake bay depth and trim.
The kit runner writes one LOD1 by Decimate at ratio 0.25 [disk]; budgets for non-Nanite houses: LOD0 5-15k triangles,
LOD1 about 50%, LOD2 about 20% [estimate].
