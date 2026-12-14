# House by the car

Open **Saved/Art/index.html → Village → House in Battle → Compare**. The
two images show the installed and revised versions of `village_house_4` in
private copies of Battle. Both logs identify a two-storey, state 0 Run 20
house. **House at height** shows the game camera. **House by the car** shows
five Blender views with a separate grass, path and sky study.
The same source is used for the [three-plot comparison](LANE.md) and
[individual panes](PANES.md). The [window planting study](SILLS.md)
replaces the four original planters in Blender and tests a distance model.
See [Pots by the porch](BLOOM.md) for the fitted private Battle comparison.

## What changed

The photographs `bonov14.jpg` and `rouch04.jpg` under
`D:/Contention/work/house-bench/refs/photos` informed the salmon lime wash,
light trim, raised roof lights, downpipes, window boxes and clay roof. The
house has the existing pitched wing and two storeys. The photos show other
buildings and are reference material only. The studio has a simple flat
horizon. The muted winter verge uses the three grass meshes from this project.
Generic material scans come from the local CC0 ambientCG collection. The
sky uses the local Poly Haven overcast soil HDRI. All model geometry is original.

The [survey](car_plot_survey.py) compares the original GLB with its source
and registers the eight wall charts. The [new model](rose_house.py) uses
that survey at the plot centroid, 535.3333 m east and 472.3333 m north.
Both doors and the two entry windows keep their game cell centres. The
doorstep stands above the test ground, 20 cm above the mesh pivot.
Recheck the actual threshold and the overhead wire in Battle.

The old dirt mask sampled a surface 73.3 cm inside the room under every
upper window. [Measurements](PICKET.md#the-repeated-pale-panels-beside-the-car)
include the attic. The new material applies rain to the exterior only. Its
largest jump across those 13 former seams is 2.4 percentage points. Two
sills with planters have a newer coat. The two pitched [roof fields](rose_roof.py)
have independent sag, an older wing, different repairs, slipped tiles, gutters
and flashing. A slatted shutter stands open 38 degrees on the long face.
The windows vary by stable address and opening. Their appearance is baked
at asset generation. The shutters, repairs and planters belong to this plot.

## What the checks establish

- The signed studio build is under `Saved/Court/Field/Rose/Build`. The
  editable file is `SM_village_house_4.blend` and the game handoff is
  `SM_village_house_4.fbx`. The current mesh has 145,574 triangles, eight
  material slots, three UV channels, 29 separate opening IDs and 75 panes.
  The source face and elevation attributes remain in the Blender file.
- The Blender exporter reopens the source and FBX. It checks dimensions,
  triangle count, slots, pane IDs and seeds. Twelve narrow timber bevels
  needed a local texture offset to preserve distinct vertices at half
  precision. Both precision checks pass. The published material fields
  exactly match the numerical arrays at 4,096 by 2,048.
- The five renders use CPU Cycles, 16 samples and 1,920 by 1,080. The
  [studio check](rose_check.py) validates their hashes and model provenance.
  Glass is opaque. Room colours, blind heights and cloth patterns are shader
  approximations. The Unreal shader uses the project's village glass,
  so a render in Blender cannot establish how those windows read in Battle.
- Two private projects use the [Timber comparison](PICKET.md) as their
  starting point. Both copies were checked against 3,481 source files and
  pinned to the same build at `da297d96`. The reviewed difference in the
  presentation scope from `bcad17c1` was a prop test. The importer only
  targets `Rose/Trial`. Keep the original house in `Rose/Original/Trial`.
  Both runs used the same 197 fence panels. The commandlet read back
  the two wall sockets, all 29 opening IDs and the eight material bindings.
  Nanite was enabled. The source triangle count and the LOD readback
  describe different representations.
- The [paired check](rose_battle.py) verifies map, project, module, script,
  assets, exposure, camera, log and shot order. The current sweep passed
  twelve 1920 × 1080 pairs plus the grocer control. With a threshold
  of 22 on an 8-bit RGB channel the 40, 90 and 150 m images changed at
  143,978, 38,118 and 13,724 pixels respectively. The grocer changed at
  zero pixels. Counts include changes in light and shadows.
  A sightline test checks roof, rear and both front cameras. Positive
  pitch looks up, and increasing map north means decreasing Unreal Y.
  Only the current full sweep is published.
- The [private importer check](rose_fit.py) reads #760 at `bcad17c1`.
  This plot's area centroid is 66.67 cm west and 33.33 cm north of the
  centre of its bounding box. A centred 20 by 8 m socket pair would miss
  the surveyed bounds by more than the 25 cm socket tolerance. The
  private test uses local extrema in Unreal centimetres and reads them
  back. The ordinary bounds fallback has different tolerances.

## Rebuild

From the main checkout with the local Run 20 survey inputs, Blender and
the prior checked studies available, run the following.

```powershell
$blender='D:/Contention/tools/blender-5.3.0-windows-x64/blender.exe'
& $blender --background --factory-startup --disable-autoexec --python-exit-code 1 -t 10 --python tools/art/court/car_plot_survey.py
python tools/art/court/car_plot_check.py
python tools/art/court/rose_weather.py
& $blender --background --factory-startup --disable-autoexec --python-exit-code 1 -t 10 --python tools/art/court/rose_export.py
& $blender --background --factory-startup --disable-autoexec --python-exit-code 1 -t 10 --python tools/art/court/rose_render.py -- Lane Sills Roof Door Wing
python tools/art/court/rose_check.py
& $blender --background --factory-startup --disable-autoexec --python-exit-code 1 -t 10 --python tools/art/court/rose_parts.py
& $blender --background --factory-startup --disable-autoexec --python-exit-code 1 -t 10 --python tools/art/court/rose_views.py -- Low_Original Low_Clear Low_Star Low_Lost Low_Pair Low_Reset Top_Clear Top_High West_Clear West_Corner Both_Clear Both_Lost Both_High Both_Two
python tools/art/court/rose_light_check.py
python tools/art/court/rose_row.py
& $blender --background --factory-startup --disable-autoexec --python-exit-code 1 -t 10 --python tools/art/court/rose_terrace.py -- Lane_Mixed Lane_Repeated Along_Mixed Along_Repeated Vine_Mixed Gable_Mixed Tin_Mixed
python tools/art/court/rose_row_check.py
python -m unittest discover -s tools/art/court
undefined
node Saved/Art/one.cjs
```

For the separate Unreal check, create the copies once before importing.
The current copies are ready. The runtime command below uses a local
worktree with a compatible module. Check the revision and build ID first.
The editor launcher checks for competing work and takes the shared
reservation. Run each stage separately when available.

```powershell
python tools/art/court/rose_project.py --copy --full
python tools/art/court/rose_project.py --runtime .claude/worktrees/unreal-353 --full
python tools/art/court/rose_fit.py
.\tools\art\court\rose.ps1 -Mode Control
.\tools\art\court\rose.ps1 -Mode Import
.\tools\art\court\rose.ps1 -Mode Rose
python tools/art/court/rose_project.py --full
python tools/art/court/rose_battle.py
```

## Open work

The long wall now shows several room treatments. Frames and lintels are
too even, two adjoining planters have very similar angular stems and the
recesses read dark. Inspect contact with the wire, the step, grass near
the paving, the corner behind the drain and the abrupt tile repair. The
high triangle count and single combined model need a rendering cost and
Lumen check. In-game damage variants, actor selection, saved states, independent
visual review and Luke's acceptance remain open. Keep the shared game intact.
