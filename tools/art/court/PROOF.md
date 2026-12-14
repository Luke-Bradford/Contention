# Contention model gallery

Open `Saved/Art/index.html` on the art machine. The showcase works offline.
**Featured** opens eight highlights. **Infantry** and **Vehicles** have faction
filters. **Places** includes the parish church and the current Brodek Vale street.
Choose a thumbnail or use the arrow keys. Click the large image to enlarge
it and press Escape to close it.

## Refresh the collection

From the repository root with the local render sources available, run

```powershell
python tools/art/court/gallery.py
python -m unittest discover -s tools/art/court
node tools/art/court/check_prototype.cjs
```

The browser check needs Edge and Playwright on Node's module path. It checks
the files on disk and the controls at 1440, 390 and 320 pixels. The Python
publisher needs Pillow, the project data tools and the private renders.
It reads [the selection](showcase.py) from the current vehicle and crew
manifests and the chosen locations. Keep all images and published files
in the ignored `Saved` directory. The public repository contains the
template and tools only.

Each subject gets one image. The featured list references those same files.
Change the selection in `showcase.py` when a model is replaced. The builder
checks the source files, publishes the new selection, then removes unused
generated media copies from `Saved/Art/media`. It preserves the source files.
Study scripts still produce their individual inspection outputs in
`Saved/Court`. Their old comparison controls are retired. The reproduction
notes below cover the source studies.

## Rebuild on the project machine

Run from the main checkout with the original CC0 library and Run 15B present. Python needs Pillow and NumPy.
The off-screen Unreal job uses the shared capture launcher and the directory lock agreed in the
[handoff](../../../docs/art/claude-brief.md). If another editor holds the lock, let its run finish first.

```powershell
python -m unittest discover -s tools/art/court -v
$blender = 'D:\Contention\tools\blender-5.3.0-windows-x64\blender.exe'
& $blender --background --factory-startup --disable-autoexec --python-exit-code 1 --python tools/art/court/openings.py
& $blender --background --factory-startup --disable-autoexec --python-exit-code 1 --python tools/art/court/proof.py
& $blender --background --factory-startup --disable-autoexec --python-exit-code 1 --python tools/art/court/verify_proof.py
python tools/art/court/wear.py
.\tools\art\court\proof.ps1 -Import -Capture
```

Every successful full `-Capture` publishes after checking both logs and decoding all 18 frames.
For an existing capture, `python tools/art/court/gallery.py --proof` repeats the validation and publish.
The original control and single-state runs generate raw images only.

## Tram works on the Unreal test maps

Build the lane variants once using the command in Current overview. It writes the four resolved
addresses to `Saved/Court/Lane/Flats.json`. Keep the file when adding an unrelated building.
The two maps live under `/Game/Maps/BenchmarkCourtWorks` and `/Game/Maps/BenchmarkCourtWorksLoss`.
Their art packages live under `/Game/Bench/Court/Works`. Run each step in order from the main checkout.

```powershell
& $blender --background --factory-startup --disable-autoexec --python-exit-code 1 -t 12 --python tools/art/court/export_works.py
& $blender --background --factory-startup --disable-autoexec --python-exit-code 1 -t 8 --python tools/art/court/verify_works.py
python tools/art/court/masonry.py
.\tools\art\court\works.ps1 -Set Import
.\tools\art\court\works.ps1 -Set Street
.\tools\art\court\works.ps1 -Set Damage
python tools/art/court/gallery.py --proof --works
```

The export includes 15 editable Blender scenes and their FBXs, plus `Saved/Court/Works/works.json`.
The apartment shell pivot is the centre of the 17.3 × 10.43 m footprint at grade. Steps,
balconies, aerials and other projections are outside that envelope. The verify script checks
dimensions, slots, triangle counts, UVs, opening IDs and the common origin of both pairs of inserts.
Each window uses the recorded key for its address and its own position within the building.
The tint comes from a material instance. Mirroring and roof details are baked into each model.

The masonry bake projects the evaluated front geometry including the intact inserts. The
four charts share a 2048² atlas. UV0 tiles the scans, UV1 carries IDs and seed on the glass and
UV2 addresses the wear map on walls or local height on glass. Front occlusion and relief
come from projected depth. A separate field covers side walls. Surface wear, underlying
cement, brick, normal detail and street wetness use local mask textures.

The import reloads both maps and compares static mesh names, transforms and material
bindings outside the two inserts. The gallery requires 13 camera pairs newer than the import.
It checks changes in two regions of the locked 1920 × 1080 facade view, allowing for small
temporal differences elsewhere. Reproject these regions if the camera or wall position changes.
The study uses EV 12.15 with angled light. Both scenes are static. Live events, collision,
save and reload, state selection, replay and performance still require Claude's integration.

## Current overview

Run the following individually with a free editor slot. Each survey uses one directory lock.

```powershell
.\tools\art\court\survey.ps1 -Set Brodek
.\tools\art\court\survey.ps1 -Set Roster
.\tools\art\court\survey.ps1 -Set CourtLight
.\tools\art\court\survey.ps1 -Set Battle
.\tools\art\court\survey.ps1 -Set Street
```

For the separate city study, use the same Blender installation as above.

```powershell
& $blender --background --factory-startup --disable-autoexec --python-exit-code 1 -t 14 --python tools/art/court/district.py
& $blender --background --factory-startup --disable-autoexec --python-exit-code 1 -t 14 Saved/Court/District/District.blend --python tools/art/court/district.py -- Quarter Estate Plan Boulevard Skyline
& $blender --background --factory-startup --disable-autoexec --python-exit-code 1 -t 14 --python tools/art/court/lane_render.py
& $blender --background --factory-startup --disable-autoexec --python-exit-code 1 -t 14 Saved/Court/Lane/Tramworks.blend --python tools/art/court/lane_render.py -- Door Street Shop Aerial Foundry
& $blender --background --factory-startup --disable-autoexec --python-exit-code 1 -t 14 --python tools/art/court/lane_render.py -- variants
python tools/art/court/gallery.py
```

`urban.py` lays out the district in metres. `district.py` builds the editable scene, aerial cameras,
lighting and street dressing. Check the images in `Saved/Court/District` and `Saved/Court/Survey`
before publishing with `gallery.py`. Edit the current selection in `showcase.py` for new work.
Each publish replaces the visible selection of pictures. No separate review links or version menu.
Map geometry comes from `greybox_01` and its slice scenario. City geometry is separate from the playable map.
The close street and four apartment placements live under `Saved/Court/Lane`. Each is a separate
editable Blender study. The overview also reads the five captures from the project's
`run_destruction_b_shots.ps1` in `Saved/Court/Survey`. Run that existing fixture only with the
same shared editor lock. See [production checks](PRODUCTION.md) for scope and next steps.

## Provenance

- Original additional mesh and material generators in this folder. No additional purchases.
- In addition to the [original inputs](README.md), the local ambientCG CC0 manifest covers
  PaintedPlaster017, Plaster001, Plaster002, Plaster007, Wood098, Wood099, Concrete034, Concrete046,
  Concrete047A, Asphalt033 and ScatteredLeaves009. 2K scans are read from `CONTENTION_CC0`.
- Leader and scout use `D:\Contention\work\assets-r15-soldiers-b\work\adc_2.blend` and `adc_0.blend`,
  their adjacent material JSON and the same project's `textures/`. See its `REPORT.md` and the project's
  MPFB and MakeHuman asset records. Winter trees and civilian cars come from the existing Street content.
- District uses the project's R5 winter trees, R12 civilian vehicles and R20 homes from
  `D:\Contention\work`, plus local Poly Haven overcast soil sky and ambientCG textures.
- The near street adds local ambientCG Bricks106A, Concrete049, PavingStones152, Metal027
  and Gravel043 to the shared materials. The rear gardens use Gravel043 and Ground106
  from the local ambientCG CC0 collection. The near street's frost damage, damp, exposed surface layers and
  puddles use Blender procedural nodes. The Unreal test maps have their own material graphs.
- Faction asset views come from the project's Run 13 and Run 15B render sets. The lineup,
  village and action cameras are captured separately from Unreal.
