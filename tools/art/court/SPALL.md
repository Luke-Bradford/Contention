# Shell holes in two Vale roofs

20 Dec 2026 · #916 · Unreal 5.8 staging

Open **Houses** in `Saved/Art/index.html` on the art machine. Compare **Boxes** and **Roof hit** at 150 m first, then 40 m. Switch to the farmhouse to see the break over the entrance. The older **Intact** and collapse views have different light. Only Boxes and Roof hit are a matched pair.

The village house uses the six positions visible in the south view of the #1228 holed-house capture. I reconstructed the markers from the picture and the 3 m gable rise in BuildingParts. The farmhouse tests adjacent hits, a ridge and the far corner. Both are controlled inputs in the same yard, camera and daylight. These are neither battle captures nor a record of the sequence of hits.

## Unreal handoff

The seven local files under `Saved/Court/Spall916Kit/Install/Content` are pinned by SHA-256 in [spall_install.json](spall_install.json), relative to Spall916Kit. Preserve the paths below Content. The master and four material instances depend on the installed run-20 building textures. Each attic depends on its building's existing materials. The original model, windows and footprint sockets stay in place.

| Model | Vale buildings | Cells | Added triangles once per damaged building |
|---|---|---|---|
| village_house_1 | west_2 | 36 | 5,908 |
| farmhouse | orchard_farm_home, dairy_home, mill_home | 44 | 7,120 |

* Only use the kit while that exact pitched model is drawn. Stage both materials and the companion mesh before suppressing the existing boxes. Keep the fallback for missing dependencies, other families, a different plan or a procedural shell.
* Track one entry per visible roof cell from `FRoofDraw`. Use `RoofMarkerM` (zero clears the entry). Index column and row by subtracting the building footprint minimum from `CellMinM` in **sim metres** and dividing by two. X runs east, Y north. No UE axis conversion here. Require integral coordinates within [the plan](spall.py). The southwest corner can lie outside the building.
* Pack one full read after coalescing, as in `spall.pack`. Floats 0 through 6 hold integer rows south to north. Each row contains two bits per column, with the west column in the low bits. Write 0 for intact, 1 for holed and 2 for open. The largest row has 20 bits. Float 7 is a stable 10-bit building seed. Use a fixed hash of map and building, independent of hit order. The study uses 83. Clear all eight floats on reset.
* On the intact component replace **only** the ClayTile and TimberBoard slots by name with `/Game/Environment/Buildings/Materials/MI_Spall_<model>_<slot>`. Attach one `/Game/Environment/Buildings/Meshes/SM_<model>_attic` at the same transform including the plinth sink, with collision and navigation disabled. Override its **ClayTile** slot with that same masked clay instance. Its timber and chimney stay opaque. Apply the same custom primitive data floats 0–7 to both components together. Check those indices are free first. Never show the attic with its default clay slot.
* On the last repair, stale read, visibility reset, model change, fire roof loss or collapse, clear the presentation before rebuilding from the currently visible state. Restore the installed slot bindings, clear the floats and remove the companion. Avoid leaking current damage to a remembered building. Wall openings still use the existing presenter.

The mask follows the two original roof planes and their overhangs. Nearby breaks share a ragged edge. The holes remove tile and soffit pixels including in shadow passes. Rafters, snapped laths, wall plates and a continuation of the stack are recessed geometry. UV1 codes above one on the companion clay select fragments by source cell and threshold. The original two slots use normalized UV1. The fragment positions are authored and repeat for a given cell. They do not move, affect cover or change the simulation.

## Reproduce and verify

Run from the repo root with NumPy available.

```
python -B tools/art/court/spall_export.py Saved/Court/CheckSpall/Export
python -B -m unittest discover -s tools/art/court -p test_spall.py
```

Create the empty parent directory first. Use the isolated 5.8 Reload setup in [COURSE.md](COURSE.md) with both original houses, Vale ground and Bough. Add the paths to the two Python folders described there. Use the shared editor lock and keep 60 seconds free between commandlets.

1. Pass absolute Path objects for the study root and fresh Export folder to `spall_import.run(root, folder)`. The exporter checks public footprints. Import checks both GLBs against [spall_attics.json](spall_attics.json). Use the pinned packages for handoff. A fresh import can assign different package IDs.
2. Copy just the seven packages beside the same dependencies in a fresh sibling Reload project. Run `spall_study.record(root, folder, new_image_directory)`. It checks the saved assets before switching off Nanite streaming for the in-memory capture, then draws the two plans. Compare First to Open, Hit to Reload, Zero to Clear and Intact to Restored. Reload reapplies the same section read after the all-open stress case. It does not load a battle save.
3. Use the normal battle camera, cover and visibility rules for the live check. Run a single hit, a promotion and adjacent hits, then cross the fog boundary, load a save, burn through the roof and collapse a side. Watch for missing supports, tile shimmer, detached fragments and left-over boxes on both camera headings. Compare masked Nanite shading and the added components at battle scale against the original renderer.

### Hash and gallery checks

The import host uses Windows, Python 3.14 and NumPy 2.5.5. The host checks the exact GLB pins. CI checks the hash of each written GLB against its manifest and checks all ordered vertex channels against fixed hashes on a 0.0001 grid. Positions use metres. A 9-decimal normalization ahead of the grid absorbs small math library differences. The test perturbs every vertex channel by ±1e-10 before normalization and requires identical hashes. The Unreal importer always requires the exact two pins and checks the actual custom node code feeding opacity against `spall_mask.ush`.

The private gallery files live under `Saved/Art/playback` on the art machine. Use its eight `Spall*.webp` files with the SHA-256 entries in `gallery.py`. To regenerate from the new image directory, take the south PNGs named `<kind><state>_<height>_-90.png` for House and Farm, Boxes and Hit, 40 and 150. Encode one frame at native resolution with FFmpeg libwebp, quality 85, compression level 6. Name each file `Spall<kind><state><height>.webp`. A different render or encoder can change bytes. Keep those results separate from the pinned set. Houses falls back to the earlier collapse views if any of the eight files is unavailable.

## Open

The clean eaves and repetitive tile courses remain conspicuous on the larger breaks. The stress case removes an entire field of tiles while leaving standing timbers. The kit adds no bent gutters, falling physics, ground debris, new smoke or wall damage. Porches, ground contact on slopes, shadows in the battle sky, live cost and PO acceptance still need review.
