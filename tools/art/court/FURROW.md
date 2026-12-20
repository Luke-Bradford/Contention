# Brodek Vale field surfaces · #916 · 20 Dec 2026

Open `Saved/Art/index.html?fields` on the art machine. Choose
**Original** or **Revised**. Start at 150 m for the different
working directions and follow the edge of the fallow field at 40 m.
**Earlier field study** opens the separate tank and impact study.

## What changed

The original colour bake painted a sine wave with a period of 82 cm
and double wheel marks every 17 m across every large field. That
explains the regular bands visible even in the fallow ground near the
west lane. It does not explain all blur. Texture filtering, the
one-quarter-metre grid, the broad colour patches between fields and
the distance between individual tufts also matter.

`furrow.py` checks all 24 strips against the original crop plan.
The strip mask follows the bends from the edge bake. Coverage near
the edge estimates the room available for a turning pass. Each
strip keeps the direction of its longest edge. Down the rows the
surface changes more slowly than across them.

- Wheat has broken pairs of tramlines and turns along the headland.
- In stubble, longer straw runs give way to patches of exposed soil.
- Ploughed fields use more of the soil scan up to a narrow turned edge.
- Fallow ground retains faint cultivation marks under patchy regrowth.

The bake replaces the two 4096 by 4096 inputs to the existing material.
It adds no material samples or runtime mesh. Colour is sRGB. The linear
channels remain roughness, exposed soil and moisture. The treatment is
cosmetic. No gameplay state is written or inferred from these textures.

## Reproduce

Use the art Python environment with NumPy and Pillow. Supply the
original `Organic` folder containing edges.json and its two pinned
images. Use a fresh output directory. In the example, run from a
checkout with the private art inputs in Saved.

```powershell
python tools/art/court/furrow.py Saved/Court/Organic data/maps/brodek_vale/map.json Saved/Court/FurrowTrial
```

The private delivery is `Saved/Court/Furrow916Kit`. Its ground.json
is recorded in [furrow_release.json](furrow_release.json). Verify the
two file hashes before use. Different Python or image library versions
can change a PNG's encoding. Keep the original files, hashes and
`Organic` path intact.

For the comparison, use the isolated Reload setup from [Wattle](WATTLE.md).
Include the standing Wattle sections, Bough meshes and original ADC
hull, turret, materials and textures. Start with an empty Vale ground
material path. Use separate physical copies for control and candidate.
Respect the shared editor lock and leave 60 seconds free between runs.

Set `CONTENTION_REPO` to the checkout, `CONTENTION_CC0` to the same
scan library used for #934 and `CONTENTION_VALE_GROUND` to the original
Organic folder or the kit. In the private project put tools/art/court
and tools/unreal on the Python path. Run `import_vale_ground.run()`
once, then `furrow_study.record(root, organic, dest)`. Use absolute
pathlib paths for the study folder containing the project, the original
Organic folder with grade, edges and plant records, and a new frame folder.
On reload call only record.

## Evidence and limits

Views use the game ground material at map coordinates (381, 786) with
the same 2 m sampling grid, tank, planting and light. This is an Unreal
staging comparison. It uses the target grade channel, a fixed tank and
plant proxies. It omits the live blend with surveyed heights, streamed
LODs, traffic overlay and combat. The lane still has conspicuous dark
puddle ends. Grass remains mottled and sparse at 40 m. The ploughed
field has a notch along the north edge. Check those in the battle.

A full pixel comparison found no changes to either map on the
192,751 pixels marked for wheel wear or puddles, the 29,418 pixels
in garden beds or the 9,047,658 pixels outside both field outlines.
These sets can overlap. The first import and clean reload measurements
below include a synchronous pixel read after each render. Each figure
is the median of 18 samples after 60 warm captures and four discarded
samples. UE 5.8, D3D12, RTX 2080 Ti, 1920 by 1080.

| Scene | 40 m, ms | 150 m, ms |
|---|---:|---:|
| Original import | 4.918 | 4.684 |
| Revised import | 6.515 | 5.455 |
| Revised reload | 5.389 | 4.901 |
| Original reload | 5.816 | 6.576 |

These runs were too variable for a performance comparison. At 150 m
just reopening the original changed the median from 4.684 to 6.576 ms.
The numbers record the conditions of the captures only. Measure GPU
and frame time at the same battle tick before judging cost. Streaming
and player acceptance remain open.
