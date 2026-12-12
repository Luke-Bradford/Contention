# Hero asset pipeline (ADR-0012, #479)

How every environment and vehicle asset is built from now on. Code: `tools/art/pipeline/`. First asset
through it: the panel apartment block (`panel_block_kit.py`). Outputs never go into git (ADR-0009); they go to
`D:\Contention\work\462-assets\`, which the Unreal street level imports.

## The method in six steps
1. **Model it.** Real geometry in metres with `assetlib.MeshBuilder`: boxes, slabs with openings, tubes. A
   reveal, a frame, a sill, a rail is geometry, never a picture of one. Use `Facade` (in the panel kit) when the
   same detail goes on several sides.
2. **Unwrap for masks, then bevel.** `unwrap_mask_uv()` gives every face its own rectangle on one UV set;
   `bevel()` then rounds every hard edge. In that order: unwrapping a bevelled mesh spends the texture on
   slivers. Faces nobody sees (unlit interiors) are passed as `skip_layers` and get no texels.
3. **Bake three masks** with `bake_masks()`: R ambient occlusion, G edge wear, B grime (ground splash, rain
   streaks, blotches, and drips under anything that overhangs within 1.2 m).
4. **Surfaces are layers** (`assetlib.Layer`): a CC0 tiling set projected in object space, a tint, and how
   much dirt and wear it takes. No painting and no per-asset albedo by hand. Variation comes from several
   layers of the same surface (panels cast in different batches) chosen with the asset's seed.
5. **Render at the game cameras** (`render()`): about 150 m at RTS pitch, and a close shot. Overcast sky.
6. **Compare** with `compare_sheet.py`: the renders beside the reference, with luminance, saturation and
   dark-pixel share for each. Write down the visible gaps, fix the biggest, run again. Then a fresh reviewer
   agent that sees only the sheet names the gaps it sees. Only then is the PO asked to look.

## Commands
```powershell
# full run: masks, previews, baked textures, FBX + LOD, manifest entry (about 4.5 min on CPU, 4K masks)
blender -b -P tools/art/pipeline/panel_block_kit.py -- --id panel_block_a --out D:/Contention/work/462-assets `
    --place=-42,78,0 --preview D:/Contention/work/479/v7

# fast look at geometry and layers only (about 45 s)
blender -b -P tools/art/pipeline/panel_block_kit.py -- --out D:/Contention/work/462-assets --no-bake --preview D:/Contention/work/479/try

# whole pipeline on a tiny block, as a smoke test after changing the library (about 15 s)
blender -b -P tools/art/pipeline/panel_block_kit.py -- --id smoke_block --out D:/Contention/work/479/smoke `
    --bays 3 --storeys 2 --mask-size 1024

python tools/art/pipeline/compare_sheet.py --ref D:/Contention/tools/refs/2026-12-07_concept_overview.png `
    --crop 60,95,420,350 --render D:/Contention/work/479/v7/panel_block_a_rts.png --out D:/Contention/work/479/v7/compare.png
```
Start Blender at below-normal priority on the home server (`Start-Process -PassThru`, then
`.PriorityClass = 'BelowNormal'`). Rendering and baking are on CPU (GPU volume fault, STATUS 2026-12-06).

## What is handed to Unreal
`D:\Contention\work\462-assets\manifest.json` (format fixed by the lead on #462) lists each asset: FBX and LOD, metres,
Z up, pivot at the base centre, and four textures on UV0: `bc` (albedo with dirt and wear baked in), `n`
(tangent normal, OpenGL), `orm` (AO, roughness, metallic), `masks` (R wear, G dirt, B wetness, none yet).

Next to it, `<id>/<id>.json` carries the layer list and `masks_aeg.png` (AO, edge, grime). That is the better
route for big buildings: a master material that samples the CC0 sets world-aligned and applies the masks keeps
full texel density at the close camera, where one baked albedo for a 45 m block is about 46 px/m.

## Measured on the panel block (2026-12-08, home server, CPU, low priority)
| Stage | Time |
| --- | --- |
| build + unwrap + bevel | 3 s |
| mask bake, 4K | 149 s |
| two previews, 1280 × 720, 48 samples | 48 s |
| texture bake, 4K | 57 s |

397,876 triangles (meant for Nanite; the LOD is a quarter of that), 20 layers, 45.4 × 12.4 × 26.7 m.

## Lessons already paid for
- A new UV layer starts every face on the full 0..1 square. Faces left out of the unwrap must have their UVs
  set to zero, or they bake over the whole atlas. Found by measuring UV area (sum was 1,686 instead of under 1),
  after two wrong guesses at the cause.
- An argument that starts with a minus needs the `--place=-42,78,0` form.
- Check a baked mask by looking at it before tuning any shader that reads it.

## Panel block v2 (2026-12-08, #491)
`--collapse N` brings down the front of the last N bays in steps to the +X corner (rule and tests:
`blockplan.collapse_profile`). Torn flats show ragged floor slabs, papered cross and back walls, a door,
hanging slabs and rebar; a rubble heap (fines, slab and panel pieces, wall pieces, blocks, rebar) lies at the
foot and reaches about 11 m beyond the footprint. `--wear` sets the share of other windows that are open,
broken or boarded (more near the collapse). Loggias get cupboards and washing lines; some coping is missing.
Streaks, ledge drips and dirt are stronger, tuned at the 150 m camera.

Measured against the street concept (`D:/Contention/tools/refs/2026-12-07_codex_street_rts.png`, crop 60,20,760,560):
close camera luminance +0.00, saturation +0.01; RTS camera luminance +0.09, saturation -0.02 (the preview
has no fog or grade). Full run 11 min at 4K (530,000 triangles; the mask bake is 400 s of it).

## Corner house and block v3 (2026-12-08, #491)
`corner_house_kit.py` builds the three-storey plastered brick house: brick walls with openings, a plaster skin
that has fallen in patches (`MeshBuilder.sheet`: one smooth surface with edges only where it is broken), a
tiled pitched roof with holes over rafters and battens, brick gables (`MeshBuilder.extrude`), chimneys, gutters,
a porch. Where plaster and tiles are missing is decided by `blockplan.patches` (tested: share, bias, patches
not single cells, determinism). Every kit now ends in `kitrun.produce()` (unwrap, bevel, bake, previews,
hand-off textures, FBX + LOD, manifest), so a new kit is a `build()` function and its arguments.

Block v3 changes after the first Unreal import: torn rooms are shallower (back wall 4.2 m in) and lighter, and
the hand-off AO never goes below 0.35, because they rendered black under Unreal's lighting; parapet colours are
about 30% less saturated; base concrete is darker; the roofline covers the end posts again.

Measured against the street concept: house close camera luminance +0.01, saturation +0.09 (brick still too
orange); house and block at the RTS camera about +0.1 to +0.16 brighter than the reference, in a preview with
no fog or grade. House: 267,000 triangles, 5.5 min. Block: 530,000 triangles, 5 min.

## Gaps, biggest first (v3)
Panel block:
1. The break is a clean vertical cutaway. Wanted: a stepped diagonal failure, slabs hinged down onto the floor
   below, a ragged torn facade edge, debris on every exposed floor.
2. The rubble is a tidy disc beside the block. Wanted: a cone banked against the face to the second or third
   floor, mostly small pieces and dust, a few big slabs, an uneven spill.
3. Streaks are an even pinstripe on every panel: vary per panel, gather under sills and balconies.
4. No soot (proximity bake into the dirt mask).

Corner house:
5. Fallen-plaster edges are staircases along straight diagonals at the close camera. Wanted: irregular, with
   thin remnants and cracks running out of the patches.
6. Brick is too orange and too clean; roof tiles too uniform (no slipped or broken tiles at the hole edges).
7. No collapsed section, though the reference's roof has sagged.

Both:
8. No ground contact: kerb, apron, bins, cables between buildings.
9. Texels are spent on hidden faces (panel and wall backs): cull them before the unwrap.
10. `handoff.update_manifest` can leave `manifest.json.tmp` behind if the write itself fails (tracked as
    item 5 of #491).

## Street props: barriers, yard wall, fences (2026-12-09, #541)
`street_props_kit.py` builds four kinds of prop with one `build()` each, chosen by `--kind`:

| Kind | What is modelled | Variants published |
| --- | --- | --- |
| `barrier` | a 3 m precast road barrier: chips out of the top and the toe, lifting slots and loops, bars showing in the deepest chips; `--tipped` lays it on its side | `barrier_a` to `barrier_d` (d is tipped) |
| `yard_wall` | 22 m of plain framed precast panels (2 m) between posts: panels lean, lose a corner, are holed with bent bars left in the hole, lie fallen in two pieces, or are gone | `yard_wall_a` to `yard_wall_d` |
| `mesh_fence` | 20 m of wire mesh on steel posts: every wire is a bar; the top line sags, posts lean, a bay hangs torn from one post or is missing | `mesh_fence_a` to `mesh_fence_c` |
| `picket_fence` | 12 m of pointed timber boards on two rails: boards missing in runs, snapped, hanging by one nail, lying where they fell | `picket_fence_a` to `picket_fence_c` |

Which panel fell, where a chip is and which wires make the mesh are decided in `propplan.py`, which needs no
Blender and has tests. New in the library for this: `MeshBuilder.loft` (a skin over cross-sections), `wire` (a thin
bar along a polyline), `mark` and `move` (turn or lay down a finished piece), `bevel(skip_layers=...)` (wire is
thinner than the bevel), and several places in one `--place` (`x,y,yaw;x,y,yaw`).

### The batch file and publishing
`tools/art/pipeline/street_props.json` is the record of what stands on the street: each asset's kit, arguments and
places. `kitbatch.py` checks the whole file, builds each asset into a staging folder (Blender on the CPU at
below-normal priority, two at a time), and with `--publish` copies the built assets into the shared folder after
checking every one of them (`handoff.publish`: every file there, every checksum right, then replace).
Writers of a manifest take turns through `manifest.json.lock` (an operating-system file lock; the empty file stays
in the folder and nothing reads it).

```powershell
# everything, into staging (14 assets: about 30 min with the machine shared)
python tools/art/pipeline/kitbatch.py tools/art/pipeline/street_props.json --staging D:/Contention/work/541/staging
# a few of them again, then publish those
python tools/art/pipeline/kitbatch.py tools/art/pipeline/street_props.json --staging D:/Contention/work/541/staging `
    --only barrier_a --only barrier_b --publish D:/Contention/work/462-assets
# the props standing on the street, from the street shots' cameras and four close ones (about 6 min)
blender -b --python-exit-code 1 -P tools/art/pipeline/street_preview.py -- --assets D:/Contention/work/462-assets `
    --assets D:/Contention/work/541/staging --out D:/Contention/work/541/v2
```
`street_preview.py` is the compare loop's render for props: a barrier alone on a plane says little, so every asset
of the manifests stands at its `place[]` on a stand-in of the street (road, pavements, verge, no trees, no fog)
and wears its baked hand-off textures.

### What the Unreal side needs to know
- Props are `"collision": "none"`: they are dressing, and cover is sim data (golden rule 3).
- A barrier stands on the road, which is 13 cm below the level assets are placed at (`propplan.ROAD_TOP_M`, the
  same number as `ROAD_TOP` in `tools/unreal/setup_street_map.py`). `place[]` has no height, so the barrier's mesh
  starts at z = -0.13 and its manifest entry says so (`base_z_m`). The importer will warn that its base is not
  at 0; that warning is expected for `barrier_*`.
- `size_m` of a prop is its real extent, fallen panels included (the importer refuses a mesh far from `size_m`).
  A wall with a fallen panel is not centred on its fence line, so the importer's off-centre warning is expected
  for `yard_wall_*` too.
- The yard wall stands where the street's blockout wall is (x = -8.2 m): the blockout has to go (#548).

### Measured (2026-12-09, home server shared with other lanes, CPU, below-normal priority)
| Asset | Triangles | Masks | Mask bake | Texture bake |
| --- | --- | --- | --- | --- |
| barrier | 2,400 | 2K | 260 s | 96 s |
| yard wall, 11 panels | 28,000 to 36,000 (first version, with pads: 38,000 to 47,000, timed here) | 2K | 120 to 195 s | 33 to 79 s |
| mesh fence, 8 bays | 36,800 | 2K | 65 to 89 s | 63 s |

The mesh fence's unwrap takes 100 to 120 s (one rectangle per wire face); everything else unwraps in under a
second. Barriers and picket fences are baked at 1K since (a quarter of the texels).

### Gaps, biggest first (street props v1)
1. Wire mesh is real wire 6 mm thick. Close up it reads; at the RTS camera it is thinner than a pixel and only
   the posts show. A card with an opacity mask would hold up better at distance, but needs a texture slot the
   hand-off does not have (follow-up #549).
2. A panel's broken edge still follows the 10 cm cell grid: ragged, but with right-angle steps at the close camera.
3. No rust runs from the lifting loops and the bars, no moss at the wall's foot (the grime mask knows height and
   overhangs, not metal).
4. Fence posts are bare tubes in a concrete pad: no caps, no stays at the ends, no gate.
5. The picket fence has no gate either, and its boards are all one width.
6. Nothing grows through or against any of it: weeds and leaf litter are the Unreal level's (`setup_street_map.py`).
