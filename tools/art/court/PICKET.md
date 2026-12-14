# Timber fences in Brodek

Open **Saved/Art/index.html → Village → Village fences → Compare**. The grocer and its
neighbours stay in place. The left side has the installed garden fencing
and the right side has the revised family. **Other side** shows the pale
boards next to the parked car. **Fence details → Across the road** shows
rough boards looking back at the shop. **Fences at height** covers 40,
90 and 150 m at the actual game pitches.

This is a private, in-engine comparison of one asset family. It changes all
instances of that family in the test copy. The map, simulation, shared game
packages and engine are unchanged. The previous building and lighting
comparisons still isolate their own subjects with the installed fencing.
The visual standard, damage transitions and rollout remain open.

## What actually renders

The basic 10 cm panel in `ContentionMapViewProps.cpp` is a fallback.
The control loads `SM_prop_fence_garden_0`. The original generator in
[the dressing tools](../../unreal/dressing_meshes.py) places full posts at
both ends of a 2 m strip. Two neighbouring ends read as an oversized post.
The Battle log counts **197 panels**, 45 dressed props and zero fallback props.
The 345 separate posts logged by the trim pass are along the hedges.

The private comparison uses the same 16 named fence runs and the existing
variant loader. The map dressing seed is 244. The renderer hashes each prop
ID with that seed before choosing a mesh. Both revised runs loaded all four
consecutive mesh names. [The CPU check](picket_form.py) predicts the slot of
each run and records it in `Build/models.json`. This checks the existing
choice rule. It does not log an actor ID from the renderer.

| Slot | Profile | Typical location | Near triangles | Far triangles |
|---|---|---|---:|---:|
| 0 | Round top with bottle green paint | South of shop entrance | 2,460 | 648 |
| 1 | Clipped corners, chestnut and repairs | North of shop entrance | 2,104 | 436 |
| 2 | Pale pointed boards | Beside the parked car | 2,256 | 464 |
| 3 | Broad rough boards with occasional splits | Across the road | 1,668 | 324 |

The private projects are under `Saved/Court/Field/Picket`. Each began with
3,477 independent files from [the checked transport project](MOTOR.md).
The original panel matched the shared asset byte for byte, SHA-256 starting
`c9d39bf46ba2`. Control retains it. Timber uses the replacement, three
additional mesh packages and one material. The shots use the same game
module from `bcad17c13dea`, greybox_01 slice seed 1, data hash
`0577f7201ec6d7eb`. The camera and lighting logs are under each mode.

## How the variation works

The reference for board width, rounded tops, spacing and the change of
construction between plots is the project's village reference set under
`D:/Contention/work/assets-r17-village/refs`, particularly brick_house-1
and brick_house-2. These photographs are for visual study only. The artwork
is self-built. The material uses existing generic CC0 ambientCG Wood099,
Metal064 and Concrete034 maps in the Court library.

Each strip has one material section. The material uses the instance origin
and each board's local code to change grain phase, weathering, bare boards
and tip height. The tips move by at most 3 cm up or down. The rails and
caps do not move vertically. The renderer can extend a 2 m panel to reach
the ends of a line. The shader compensates the extra width on posts and
62% of the stretch on the boards. Gaps can still be too wide.

The Blender source is `Build/Pickets.blend`. The exporter bevels the stock,
samples contact shade on a short hemisphere, stores an edge mask and reopens
both FBXs for every style. Each mesh has four UV channels. Unreal checks the
actual imported coordinates, sizes, material and sections. Nanite is enabled.
The table records source triangles. Actual on-screen cluster cost depends on
distance and visibility.

Three rendering faults were visible during this pass.

- The default material was substituted until the material was enabled for
  Nanite. The capture rejects that warning.
- The FBX importer flipped the second coordinate of the data charts. Before
  decoding it, the shader moved the post caps and assigned metal to timber.
  A fifth UV chart survived in source but was lost in Nanite. This build's
  `NANITE_MAX_UVS` is four. The finish now uses four charts and decodes
  wood and hardware from the finish code. The image checks include both.
- Rail ends inside the posts gave a mean contact value of 0.08 over an
  exposed face and nearly black rails. Cuts near the ends allow independent
  samples on exposed timber. Blender checks the exposed face after export.
  Splits and broken corners are now occasional on the rough timber.

## Evidence and limits

Fifteen camera pairs use High, 1920 × 1080, 100% screen percentage,
fixed exposure and the [village light settings](daylight.json). Dynamic
resolution, fog of war and texture streaming are off. Four views were
captured again in a separate game process. The comparison counts pixels
with an absolute difference above 22 in at least one RGB channel.

| Camera | Installed versus revised | Revised versus reload |
|---|---:|---:|
| 40 m | 31,705 | 25 |
| 90 m | 22,712 | — |
| 150 m | 14,493 | — |
| Shop corner | 195,168 | 1,897 |
| Panel join | 826,653 | 1,502 |
| Close boards | 1,583,441 | 502 |

The overcast view looking through the open gate changed zero pixels above
the threshold. Low sun casts shadows across that opening. Patches on the
two runs, the shop, the cap and a repair board are checked after reload.
The warm and green paint, the bare replacement boards and dark metal heads
are visible in the final views. This is a reload comparison on an idle map.
Save restoration, streaming and changes in panel state still need a live test.

The open ends are half posts. They need separate end treatment, as do bends
and stepped ground. The long blade-like gaps in stretched panels remain.
The paint flakes are too even in places. The repeated panels and black
speckled windows of the house by the car are especially clear from this angle.
The grass and kerb still meet too neatly. The original and revised images
establish progress only. A matched photographic comparison and independent
visual review are outstanding, along with Luke's acceptance.

## The repeated pale panels beside the car

In **Village → Village fences → Other side**, the house behind the saloon is
`greybox_01/village_house_4`. [The survey](car_plot_survey.py) checks the
source mesh against all 23,718 source faces and the exported GLB. This
house has different openings and orientation from the grocer. The defect
is visible on both the long wall and the gable.

[The check](car_plot_check.py) follows each upper sill down its own UV
chart. On all 13, including the attic, the old raster picked a surface
0.733 m inside the room facing inwards and then switched back to the
outside wall in one texel. The original dirt channel jumps by 15.3 to
73.7 percentage points across that boundary. Using the exterior wall
profile and this address for the wear pattern reduced the largest jump
to 1.6 points for Loft and 2.4 for Granary at the same positions.

These are measurements of the material inputs. The [new house](ROSE.md)
is visible in Blender. The fence comparison retains the original wall.
The next capture should isolate the exterior
change at this address using the same saloon, fence and camera. Keep
the roof weathering, check the corners and treat the dark glazing separately.
The two commands below produce `walls.json` and `seams.json` under
`Saved/Court/Field/Picket/Neighbour` without writing to either game copy.

```powershell
& 'D:/Contention/tools/blender-5.3.0-windows-x64/blender.exe' --background --factory-startup --disable-autoexec --python-exit-code 1 -t 10 --python tools/art/court/car_plot_survey.py
python tools/art/court/car_plot_check.py
```

## Reproduce from the repository root

The first line requires the verified Motor trial. Keep the control copy
intact. The scripts reserve the editor and run quietly. The last two
commands require the other signed studies and the local browser harness.

```powershell
python tools/art/court/picket_project.py Both --copy
.\tools\art\court\picket.ps1 -Mode Control
& 'D:/Contention/tools/blender-5.3.0-windows-x64/blender.exe' --background --factory-startup --disable-autoexec --python-exit-code 1 -t 10 --python tools/art/court/picket_export.py
.\tools\art\court\picket.ps1 -Mode Import
.\tools\art\court\picket.ps1 -Mode Timber
.\tools\art\court\picket.ps1 -Mode Repeat
python tools/art/court/picket_project.py Both --full
python tools/art/court/picket_check.py
python -m unittest discover -s tools/art/court
python tools/art/court/gallery.py --proof --works --fog --house --field --homes --verge --grove --sheds --saloon --shop --kit --loads --fronts --daylight --skyline --motor --picket
node Saved/Art/one.cjs
```

For uncapped timings without screenshots, use two independent copies of
the verified captures. [Timing setup](picket_clock.py) takes the four
module files and game configuration from the verified
`Rose/Original/Trial` runtime and checks the other files against each
source. This preserves the earlier captures and their build signatures.
Each timing run needs the editor reservation.
Both timing projects passed the full copy checks on the local build at
`da297d96`. The control has 3,477 files, the timber copy 3,481.

```powershell
python tools/art/court/picket_clock.py Both --copy --full
.\tools\art\court\picket_perf.ps1 -Mode Control
.\tools\art\court\picket_perf.ps1 -Mode Timber
python tools/art/court/picket_perf.py
```
