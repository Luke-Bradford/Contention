# Brodek Vale · intact exterior trial

The art checkout holds the new package at `Saved/Court/Organic/Intact`.
The existing `Homes` and `StreetPass` folders remain the inputs for
the first Battle comparison. Use this trial separately, after those
bindings work. Each plot has its own LOD0 mesh and 512 × 512 RGB map.
This trades mesh sharing for the ability to compare fitted silhouettes
and wear in Battle. Measure rendering cost before adopting this approach.

## Import for a comparison

1. Check the local `intact.json` against `vale_intact_release.json`
   by parsed JSON equality. For each plot the three SHA-256 values are
   `sha256` for the FBX, `record` for the adjacent importer JSON and
   `texture` for the PNG. The `broken` flag indicates a fitted break.
   For example, `west_1` uses `SM_Vale_west_1.fbx`,
   `SM_Vale_west_1.json` and `T_Vale_west_1.png`.
2. Use the shared `asset_import.import_mesh` with the adjacent JSON,
   vertex colours, no generated lightmap UVs and a separate destination.
   Use the survey ID in `plot` to choose the variant in Vale only. Place at
   the original polygon area centroid at ground height with zero yaw.
   The rotation and offset are already in the geometry and survey.
   Keep the footprint sockets where provided. Never add the model's
   layout offset again.
3. Use `source` for the original surface family. For `village_church`
   use the parish church from StreetPass. For the cottage and barn use
   the Homes recipes. Keep the original UV and vertex colour bindings.
   The house and shed materials from run 20 still use UV1 for ageing.
4. For **only** the material names in `weather.slots`, sample
   `weather.file` as linear RGB with sRGB off, clamp and mipmaps.
   Use zero-based `weather.uv` from each record. It is 1 on the parish
   church, 2 on the run 20 models and 3 on the cottages and village barns.
   Some joined trim has an extra, unused UV set. Select by index.
   Multiply the existing base colour by `1.5 * sample.rgb` once. A byte
   of 170 is neutral. Keep the opacity, normal and roughness inputs.
   The overlay covers the wall faces and roof plan separately. The roof
   uses the horizontal projection, so dormers may share the roof pattern.
5. Use flat linear RGB (0.051, 0.049, 0.035) and roughness 0.54 for
   `Zinc`, and RGB (0.188, 0.051, 0.021) and roughness 0.5 for
   `RidgeClay`. Both are joined to the mesh. The roof sag, gutters and
   ridge caps from #925 are baked. Do not apply the deformation again.
   Change back to the usual damage assets on the first damage swap.
   No collision, occupancy, ground or sight changes are part of this trial.

## Reproduce and inspect

Start from the private #925 ValeOrganic.blend. The file and handoffs
in the same folder are pinned in `vale_intact_inputs.json`. The script
accepts a fresh sibling directory. The Blender file stays unchanged.
Run from the repository root with Blender 5.3 in background mode.
Set the three paths to the private Organic directory, a new child of
it and the local house-bench refs folder containing credits.json.

```powershell
$organic = 'D:/Repos/Contention/Saved/Court/Organic'
$out = Join-Path $organic 'IntactCheck'
$refs = 'D:/Contention/work/house-bench/refs'
blender -b --factory-startup "$organic/ValeOrganic.blend" --python-exit-code 1 -P tools/art/court/vale_intact_stage.py -- $out --preview
blender -b --factory-startup --python-exit-code 1 -P tools/art/court/vale_intact_check.py -- $out
python tools/art/court/vale_intact_review.py $out $refs
```

The checker opens all exported files in fresh Blender scenes, checks
the importer records, sizes, triangles, slots, weather channels and
hashes, and compares the trim with the fitted controls. To check the
delivered Intact folder itself, add `--release` after the output path
on the second command to verify the Git release record. FBX files can
contain timestamps. A new bake gets its own listing. Preserve the old
delivery until the engine lane explicitly switches.

Open the new folder's index.html to compare the **Blender** views with
the earlier #925 study and the credited photos. These use the same
camera settings at 40 and 150 metres. The renderer uses the fitted
study objects and the exported colour multipliers. The engine still
needs its own shots with the game materials and lighting.

## Art review on 15 December

At 40 m the tiles break up the red roof and damp marks collect beneath
the eaves. I softened the first bake's square repair patches. The
Tykocin photograph shows stronger individual tile edges, more broken
fence lines and busier spaces between the front doors and the road.
At 150 m, clay, slate and sheet roofs now differ more clearly. The
churchyard perimeter is still very straight and gaps between buildings
are wider than in the Kadłubiec aerial. Compare these again in Battle
before deciding on a further pass. The two photos and their credits
are on the local comparison page.
