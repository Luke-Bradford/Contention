# Brodek Vale grade study

Run `python tools/art/court/vale_plan.py` and then
`python tools/art/court/vale_landform.py` with NumPy installed. The result in
`Saved/Court/Field/BrodekVale/Organic/grade.zip` contains grade.json and a little-endian
float32 pair per sample. Check both SHA-256 values against the input map and
the raw file. The first row runs east from the southwest corner. Each row
moves north half a metre. The last row and column include the far boundary.
Use [the engine brief](../../../docs/art/claude-brief.md) for placement.

For a local comparison, use the existing private BrodekVale.blend beside its
matching maps folder. Open it in background Blender 5.3 with
`--python-exit-code 1 -P tools/art/court/vale_landform_stage.py`. This adjusts
the existing one-metre stage mesh in memory and renders the four fixed poses.
For unchanged frames call `vale_proof.render(folder, list(vale_proof.SHOTS))`
in the original scene. Use a pathlib.Path for the output folder. No Blender
scene, photos or generated rasters ship with the source.

At 40 m the lip beside Mill Lane now casts a narrow band of shade. A fence
in the original study crosses the lane. At 150 m the pond has a level surface
and a broken bank, but the dark straight marsh polygon and track stripes
still dominate. The reference for the connected valley and irregular tree
lines is [Nagodzice](https://commons.wikimedia.org/wiki/File:Nagodzice_aerial_2025.jpg)
by Adrian Tync, CC BY-SA 4.0. Compare plot scale with
[Kadłubiec](https://commons.wikimedia.org/wiki/File:2022-05_Kad%C5%82ubiec_(13)_Z_lotu_ptaka.jpg)
by Ralf Lotys, CC BY 4.0. These photos have different camera angles.
The fixed live Battle comparison and frame time remain open.
