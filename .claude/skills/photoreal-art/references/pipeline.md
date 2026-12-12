# The asset pipeline: Blender to Unreal

Tags and gates: see SKILL.md. `tools/art/pipeline` is the contract (#479, #491, #541; ADR-0012). Read the kit you
are changing and `kitrun.py` before writing anything. Blender 5.3 headless on the CPU; Blender names here were checked
in the installed 5.3 [disk].

## 1. How an asset is made

1. A kit (`tools/art/pipeline/*_kit.py`) builds geometry with `assetlib.MeshBuilder` in metres (boxes, panels with
   openings, tubes, lofts, wires), one material slot per layer name, seeded by `--seed`.
2. `kitrun.produce()` runs the rest: `unwrap_mask_uv` (one unique UV named `mask`, `lightmap_pack`), then
   `assetlib.bevel` (8 mm, 2 segments, edges over 40 degrees, applied after the unwrap) [disk].
3. `bake_masks` bakes `masks_aeg.png` in Cycles on the CPU: R ambient occlusion, G edge wear (Bevel node against true
   normal), B grime and streaks [disk].
4. Previews: `assetlib.render` in AgX with an overcast CC0 HDRI, at the kit's cameras [disk].
5. `bake_textures` bakes `bc.png` (`DIFFUSE`, colour only), `n.png` (`NORMAL`, tangent, OpenGL +Y) and roughness, then
   writes `orm.png` and `masks.png` (section 2) [disk].
6. Export: FBX (`axis_forward='-Y'`, `axis_up='Z'`, `apply_unit_scale=True`, `mesh_smooth_type='FACE'`), a GLB and the
   layers JSON; LOD1 by Decimate at ratio 0.25; one entry in `manifest.json` with sha256 per file [disk].
7. `kitbatch.py <batch.json> --staging ... [--publish ...]` builds a list of kit assets and publishes only when every
   file checks out; `street_preview.py` renders them standing on the street; `compare_sheet.py` puts renders beside a
   reference [disk]. Blender is `$CONTENTION_BLENDER` or `--blender` [disk].
8. Unreal: `tools/unreal/import_street_assets.py` (unreal lane) reads the manifest (`tools/unreal/street_manifest.py`,
   version 1) [disk].

Kits may pass extra manifest keys through `entry_extra`; the importer ignores keys it does not name [disk]. A shared
anchor-list format for weathering and decals (sill ends, downpipes, roof seams, outlets) is proposed migration M5.

## 2. The contract (do not define another)

| Item | Today [disk] |
|---|---|
| Units and axes | metres, Z up, +X forward, pivot at the base centre |
| UVs | one unique UV, `mask` (UV0 in Unreal); tiling layers have no UVs: object-space box projection at `size_m` per repeat |
| `masks_aeg.png` | R ambient occlusion (1 open), G edge wear (1 edge), B grime and streaks (1 dirty); linear |
| `bc.png` | sRGB; the layer colour with dirt and wear baked in |
| `n.png` | tangent space, OpenGL (+Y); the importer flips green |
| `orm.png` | R ambient occlusion squeezed into 0.35-1 (`handoff.AO_FLOOR`), G roughness, B metallic (0 today); linear |
| `masks.png` | R wear, G dirt, B wetness (0 today); linear |
| Layers manifest | per layer: texture folder, tint, `size_m`, roughness, metallic, dirt, wear, `wear_rgb`; Unreal rebuilds `MI_<id>_<layer>` from it |
| Collision | `box`, `mesh` or `none` in the manifest |
| Nanite | turned on by the importer above 20,000 source triangles |

Research that argues for a different layout (no occlusion in `bc`, a damp channel, per-building variation, weighted
normals, per-material bevel widths) is listed as migrations M1-M6 in `open-questions.md`. Until one is accepted, kits
keep this layout.

## 3. Blender rules

- Seed every random choice with `random.Random(seed)` from a stable id. Rebuild from parameters; never patch a mesh.
- Since 4.1 there is no `use_auto_smooth`; use `bpy.ops.object.shade_auto_smooth(angle=...)` or
  `bpy.ops.mesh.set_sharpness_by_angle` [disk]. Geometry Nodes sockets: `node_group.interface.new_socket` [disk].
- Triangulate (Triangulate modifier, `keep_custom_normals`) before both the normal bake and the export, so both use
  the same triangles; a different split is a tangent mismatch [estimate].
- Bake operator `bpy.ops.object.bake(type, pass_filter, margin, margin_type, use_selected_to_active, cage_extrusion,
  max_ray_distance, normal_space, target, use_clear, uv_layer)` [disk]. Scene `render.bake.margin_type` defaults to
  `ADJACENT_FACES`; `normal_g` accepts `NEG_Y` for a DirectX bake [disk]. Bake only into the active Image Texture node
  of each material. The pipeline's mask bake uses margin 6 px [disk]; raise it if low mips bleed at 150 m.
- Colour spaces: `bc` sRGB; everything else Non-Color.
- Organic assets (trees, people) come from our own generators (`vegetation.md`); whether `kitrun.py` fits them is Q29.

## 4. Unreal import and the hand-off tests

- The importer uses `unreal.AssetImportTask` with no import options [disk]. Whether an FBX then goes through
  Interchange depends on `Interchange.FeatureFlags.Import.FBX` [disk; effective value unverified, Q27]. Run 20
  buildings import their custom GLB the same way, so through Interchange's glTF path with default settings [disk].
- Interchange class defaults: `bRecomputeNormals` and `bRecomputeTangents` true, `bUseMikkTSpace` true,
  `VertexColorImportOption` Replace, `bBuildNanite` true, `bGenerateLightmapUVs` false,
  `bImportCollisionAccordingToMeshName` true [disk: class default; effective value unverified].
- Textures: base colour sRGB with default compression; normal `TC_NORMALMAP`, sRGB off, `flip_green_channel` true;
  ORM and masks `TC_MASKS`, sRGB off [disk].
- Never compensate a hand-off error downstream (a gain, a power curve, a flipped input). The vehicle material's
  `VertexColor^2.2` and the soldier kit's x2 base-colour gain are such compensations [disk].

Hand-off tests (BLOCKED until the test scene exists; then required once per path and after any Blender, engine or
pipeline-setting change; results in `D:\Contention\work\art-process\log\handoff\`):

| Id | Build | Pass |
|---|---|---|
| S1 units | 1 m cube, pivot at a corner; 1.8 m figure | 100 cm and 180 cm in Unreal, pivot where Blender put it |
| N1 normals | 1 m cube with 2 cm bevel and Weighted Normal; 24-sided smoothed cylinder | same shading as the Blender raking-light render; no facets; vertex-to-triangle ratio under 2:1 [gate]. The test log prints the effective pipeline values used |
| T1 tangents | N1 cube with a baked normal map of a raised panel | reads raised from four light directions; no seam at island borders |
| U1 UV sets | plane, UV0 checker, UV1 left-to-right gradient | UV1 arrives with the same direction and range |
| V1 vertex colour | five quads, R = 0, 0.25, 0.5, 0.75, 1 | a debug unlit material shows green where `abs(R - expected) < 0.03` on every quad; 0.5 reading about 0.73 is linear read as sRGB [practice] |
| G1 green | height map of one raised ridge, as a normal map | lit from the left, the left flank is lit |
| C1 colour space | the imported textures of one asset | the import script prints sRGB flag and compression per texture, matching section 2 |
| K1 collision | one mesh with a `UCX_` child, and one with manifest `box` | the expected hulls in the collision view |

## 5. The distance-test render in Blender

`street_preview.py` renders the street's three shot cameras [disk]; there is no scene at the gameplay heights (40, 90,
150 m with their pitches, FOV 50 with horizontal sensor fit) yet: BLOCKED as a tool. When it exists: Cycles, 64-128
samples, 1920x1080 [estimate]; sky texture `MULTIPLE_SCATTERING` [disk] or a Sun lamp (strength in W/m² [disk]),
starting at 1000 for clear sky [estimate]; AgX; a ground at the map's terrain albedo with a 0.18 card, a 1.8 m figure and
a 1 m staff. It checks geometry, silhouette and input maps; exposure, haze and the final read are judged in Unreal.
