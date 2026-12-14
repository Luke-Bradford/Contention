# Brodek Map 01 · ground art for #883

Open **Saved/Art/index.html → Map → Original Battle map and ground studies
→ Open demo ground review**. The new [Brodek Vale](BRODEK_VALE.md)
layout has its own study.
**Engine captures** shows seven fixed cameras from `before2`, `a2` and
`a3` in `D:/Contention/work/883`. Whole map and Gate also include
[generated art targets](brodek_targets.json) based on A2. Compare pairs
A3 with the target where available and the earlier capture elsewhere.

**Ground studies** compares 40 m and 150 m for each class. These Blender
renders use the Brodek plan and game camera settings. The editable
`Saved/Court/Field/BrodekGround/Brodek.blend` uses local references.
Four vehicles give scale. Ground is flat, some buildings are stand-ins
and forest coverage is partial. Judge colour, texture frequency and
transitions here. Judge terrain, shadows and density in the engine.

## For Claude

Use `Saved/Court/Field/BrodekGround/Import/manifest.json`. The shared
loader reads all 12 assets, with empty placement lists and collision
disabled. Source texture licences and checksums are in `sources.json`.
The nine GLB squares are material samples. Apply the texture sets to
the corresponding map classes. Each has a packed Blender source,
1K base colour and ORM, and the detail source's 2K NormalGL map.
Roughness is approximate. Use the importer's normal conversion once.

| Asset suffix | Repeat in m | Check in the next captures |
|---|---:|---|
| open | 4 | Rough grass with warmer, patchy hollows |
| garden | 3 | Shorter, cooler lawn beside houses |
| fallow | 5 | Broken pale cover and exposed soil |
| stubble | 4.2 | Warm straw with short scattered stalks |
| ploughed | 4.5 | Dark turned earth with subtle ridges |
| wheat | 4.5 | Low green winter growth and visible soil |
| yard | 4 | Compacted gravel and wet earth |
| verge | 3 | Straw and weeds at the road edge |
| track | 3 | Paler worn strip through darker margins |

Use the `brodek_` prefix. The three small GLBs are `tuft`, `weed` and
`stalk`. Try short, irregular groups where the ground changes. Keep
the centres of paths bare. At 150 m check the field shapes before adding
more plants. The field textures already carry fine rows. Check for
doubled stripes with the engine row mask and for tiled patches in the
open ground. Break up long, straight colour boundaries at the field gates.

## Planting trials for the next engine pass

Keep the existing map geometry and gaps. These are visual trials based
on the captures and [dressing plan](../../../data/maps/greybox_01/dressing.json).
Review again with the new materials in the same light.

- **North-west and south-east woods** — retain current core density.
  Try small, uneven groups of birch at the edges. Leave breaks between
  groups so the forest boundary has depth.
- **Western stubble and power gate** — preserve both hedge openings and
  the farm track. Vary the clipped hedge top, darken its base and keep
  trees away from the gaps. Check the Gate camera for visible wheel wear.
- **Northern ploughed field and north-east wheat** — leave centres open.
  Use occasional lone trees along existing boundaries only.
- **Southern fallow, marsh and slopes** — try low clumps every 50–80 m
  along the fallow margins. Keep the marsh and slopes free of new canopy.
- **Village and farm** — try lower garden hedges near porches and gates.
  Leave yard entrances clear. Cluster weeds around damp edges and drains.

## Rebuild

Use the PowerShell helper in [Motorpool](MOTORPOOL.md#rebuild-locally),
the local ambientCG cache, the vehicle studies and the capture folders above.
Preserve the two generated target images. Run the following from the repo root.

```powershell
Invoke-VehicleStudy brodek_ground @()
Invoke-VehicleStudy brodek_views @()
python tools/art/court/brodek_demo.py
node tools/art/court/check_prototype.cjs
```

Publication checks the shared manifest, GLB attributes, target hashes
and 18 distinct renders. Engine import, terrain blending, scatter cost
and fresh captures remain with Claude. No Battle or Court level was edited.
