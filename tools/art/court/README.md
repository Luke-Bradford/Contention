# Court 12 · apartment study for #757

The [model gallery](PROOF.md) presents the current collection. This page records the original study.
Open `Saved/Art/index.html` to browse the current images. The original apartment comparison below
uses raw control images in `Saved/Court`. All ten PNGs come from Unreal in game
mode at 1920 × 1080, Epic scalability and 100% screen percentage. The distance labels
are approximate slant ranges to the building, with fixed cameras for comparison.

**Scope.** One original residential exterior based on the brick apartments at lower
right in the project's intact city concept. The control is the Poly Haven apartment
assembly in Building A. Both use a 21 × 12 m footprint. The experiment changes the
architecture and the materials together, so the comparison cannot tell us how much
each change contributes. The street, trees, vehicles, sun, haze, fixed EV 12.2 and
camera transforms are shared. Neither map changes Battle, Benchmark, or simulation
data. This is a visual test. Interiors, damage states, collision, authored LODs and
battle performance remain untested or unbuilt.

## Findings on 12 December 2026

- **The most visible surface got little modelling attention.** In the local
  `bench_building_a.blend`, counting mesh triangles before modifiers by object
  name prefix gives 357,968 in wall objects out of 448,916 total. The roof deck
  starts as one box (12 triangles), with separate stacks, parapet and hatch. A flat
  roof is plausible, but at 60 m the broad empty area dominates. Court 12 uses
  geometric hips, cut metal sheets, flashing, skylights, ventilators and projecting
  balconies. Unreal imported 62,328 triangles for the building, plus 45,640 for
  the separate street. The counts describe geometry only. No frame-rate claim.
- **The glass shader can change midway through a pane.** In `build_glass` in
  `tools/unreal/bench_materials.py` at 5890156, the colour seed includes
  `floor(world_z_cm / 300)`. The apartments start at 1.25 m in the source
  assembly. Of 656 glass polygons within 0.52 m of the front plane, 276 span a
  3, 6, 9 or 12 m boundary by more than 1 mm on both sides. This measures exposure
  to a split, not how many are visible. An additional seed uses both horizontal
  world axes. Moving the house can change the pattern. Store a per-opening value
  on the mesh or use local geometry. Court 12 gives each opening a recessed sash,
  an opaque reflective pane and optional shade or curtain.
- **Import success missed a runtime warning.** The original Building A capture
  warned about missing Nanite usage on all nine material instances. In
  `import_court.control` the three copied parent materials opt into Nanite and
  the copied instances use those parents. That removed the warnings in a fresh
  game process. The original source and assets stay intact. For the shared
  importer, set `used_with_nanite=True` on each relevant parent before compiling
  and saving it. The warning alone does not establish that fallback shading
  caused an earlier visual fault.
- **Scene context affects both models.** The same A looks more convincing on a
  street with scale cues than on the default floor. In Court's first direct-sun
  run the entrance was nearly black. The final rig keeps a 0.53 degree source,
  uses haze and fixed exposure, and leaves the doorway legible. Check the two
  models in the same setting before changing texture values.

The strongest change at 150 m is the roof and balcony outline. At street level
the glass still looks flat, the chimneys repeat, and the road and plot edges
are too clean. The comparison does not establish acceptance. Keep the five
views for the next pass and compare one change at a time.

## Rebuild on the project machine

The Blender file keeps editable groups for the storeys, roof, services and street.
Building the FBXs joins a copy. The Blender material previews use local scans.
The game uses the Unreal materials built by `import_court.py`. The importer
regenerates only the Court levels and its own assets. It expects the existing
Building A mesh for the comparison, with material instances on all slots. The
street trees and cars come from the project's existing Street assets if present.
Run the captures serially because the shared launcher uses a common screenshot
directory. Close any editor using these two test levels before rebuilding them.

```powershell
python -m unittest discover -s tools/art/court -v
$env:CONTENTION_CC0 = 'D:\Contention\tools\cc0\ambientcg'
& 'D:\Contention\tools\blender-5.3.0-windows-x64\blender.exe' --background --factory-startup --disable-autoexec --python-exit-code 1 --python tools/art/court/build.py
& 'D:\UE\5.8\Engine\Binaries\Win64\UnrealEditor-Cmd.exe' "$PWD\Contention.uproject" -run=pythonscript "-script=$PWD\tools\art\court\import_court.py" -unattended -nosplash -nosound -RenderOffscreen "-abslog=$PWD\Saved\Court\Import.log"
.\tools\art\court\capture.ps1 -Compare
```

Without Building A, omit `-Compare` for Court 12 shots only. The capture disables
experimental editor toolsets for the game process because their startup Python
looked for unavailable `AgentSkill` and `PythonTestRunner` classes in game mode.
The project plugin settings stay unchanged. Check both logs for five matching
`CameraMatch: frozen` entries, material warnings and errors. A failed run may
leave older shots in the output folder.

## Inputs

Generated meshes, textures, reference imagery and captures stay outside Git.

| Input | Local record |
|---|---|
| Original Court 12 and street geometry | `block.py` and `build.py`, 2026-12-12 |
| Bricks105, Concrete042A, Concrete048, Metal064, Asphalt031, PavingStones151, Ground108, Grass004 | The project ambientCG manifest in `$env:CONTENTION_CC0\manifest.json` records source URLs and CC0-1.0. Used here on 2026-12-12. |
| Building A control | [Poly Haven apartment kit](https://polyhaven.com/a/modular_urban_apartments_facade), source recorded in the local kit's `LICENCE.txt` as CC0 1.0, fetched 2026-12-12 |
| Visual references only | Project city concept and Koefbac's winter photograph from the local R5 pack, credit and source in `D:\Contention\work\assets-r5\refs\sources.csv` under `estate_blocks` |
