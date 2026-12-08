# Hero asset pipeline (ADR-0012, #479)

How every environment and vehicle asset is built from now on. Code: `tools/art/pipeline/`. First asset
through it: the panel apartment block (`panel_block_kit.py`). Outputs never go into git (ADR-0009); they go to
`D:\build\462-assets\`, which the Unreal street level imports.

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
blender -b -P tools/art/pipeline/panel_block_kit.py -- --id panel_block_a --out D:/build/462-assets `
    --place=-42,78,0 --preview D:/build/479/v7

# fast look at geometry and layers only (about 45 s)
blender -b -P tools/art/pipeline/panel_block_kit.py -- --out D:/build/462-assets --no-bake --preview D:/build/479/try

# whole pipeline on a tiny block, as a smoke test after changing the library (about 15 s)
blender -b -P tools/art/pipeline/panel_block_kit.py -- --id smoke_block --out D:/build/479/smoke `
    --bays 3 --storeys 2 --mask-size 1024

python tools/art/pipeline/compare_sheet.py --ref D:/Tools/refs/2026-12-07_concept_overview.png `
    --crop 60,95,420,350 --render D:/build/479/v7/panel_block_a_rts.png --out D:/build/479/v7/compare.png
```
Start Blender at below-normal priority on the home server (`Start-Process -PassThru`, then
`.PriorityClass = 'BelowNormal'`). Rendering and baking are on CPU (GPU volume fault, STATUS 2026-12-06).

## What is handed to Unreal
`D:\build\462-assets\manifest.json` (format fixed by the lead on #462) lists each asset: FBX and LOD, metres,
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

Measured against the street concept (`D:/Tools/refs/2026-12-07_codex_street_rts.png`, crop 60,20,760,560):
close camera luminance +0.00, saturation +0.01; RTS camera luminance +0.09, saturation -0.02 (the preview
has no fog or grade). Full run 11 min at 4K (530,000 triangles; the mask bake is 400 s of it).

## Gaps on the panel block (v2), biggest first
1. The break is too clean: straight vertical edges, no half-hanging panels, no torn window frames. The
   reference's edge is ragged and steps unevenly.
2. Torn rooms read as dark boxes at 150 m. They need lighter walls catching the sky, furniture, fallen
   ceilings; and no soot yet (proximity bake into the dirt mask).
3. The rubble heap is a tidy disc beside the block. It should pile against the wall, spill unevenly, and
   carry brick and plaster tones.
4. Streaks are too regular ("combed"). Stains should gather under balconies, sills and joints and leave
   other panels almost clean.
5. No ground contact: kerb, apron, bins, cables to the next block.
6. Texels are spent on hidden faces (panel backs): cull them before the unwrap; it will also cut the bake time.
7. `corner_house` is not built.
