# Brodek garden sheds

Open `Saved/Art/index.html` and choose Village → Garden sheds → Compare. Tool stores
gives a second comparison and the potting shed. The images come from the same Battle
run with the actual plot transforms. Only the independent trial has these models.
Luke's review, integration, cost and live damage behaviour remain open.

## What varies

The existing selector hashes the feature ID and dressing seed 244 and chooses a
consecutive numbered slot. A fourth slot changes the modulus. Three shapes appear
on the five current plots. Slot 3, a shorter glazed annex with a higher brick wall,
is exported and bound but receives no placement in this slice.

| Plot | Slot | Visible details |
|---|---:|---|
| `shed_plot_w3` | 0 | Green lap boards and an orchard ladder |
| `village_shed_3` | 0 | Red-brown boards, a raised vent and stacked split firewood |
| `shed_plot_w1` | 2 | Crossed door braces, boarded sides and repaired rear |
| `village_shed_1` | 2 | Crate shelves, pointed braces and a green stain |
| `village_shed_2` | 1 | Brick potting shed with reclaimed sashes |

The meshes are original Blender geometry. The tiling wood, metal, brick, asphalt
and concrete surfaces reuse the private Court CC0 library. Each plank samples its
own grain along its length. Vertex colour holds the cut variation, damp base and
fading near the top. A separate UV chart fits the baked occlusion, dirt and wear.

The Unreal material transforms the instance origin into world coordinates. It
hashes XY once per location, independent of which face is visible. It shifts colour,
roughness and normal samples together, selects a stain and switches between two
sets of attached geometry on slots 0 and 2. The baked shadow chart omits the
switchable parts. This keeps a hidden ladder from leaving a dark outline.

This technique suits static props. Translating the pivot can change the result.
A moving or destructible object needs a persistent seed across state changes.
The masked fittings stay in the mesh and cost geometry even when hidden. They
cannot detach in response to game events. Keep the existing shared asset until
review. Discuss stable attachment IDs and removal with Claude before integration.

## Measurement

The control and trial used the same Battle slice, seed 1, executable, config and
38 camera positions. The 13 authored exteriors, 45 dressed props, four garden pines
and 1,468 forest pines stayed in place. The views include fixed overcast and low
sun and game cameras at 40, 90 and 150 m. A fresh process visited the five front
views in reverse order. The central 572 × 580 pixels in each pair changed by a
mean of 0.85–1.28 levels using the maximum absolute difference across RGB for
each pixel. Some temporal variation remains.

| Sweep under the 60 fps cap | Average fps | Peak process memory |
|---|---:|---:|
| Stock shed | 55.1 | 6,097 MB |
| Garden family | 54.6 | 5,994 MB |

One run per set cannot isolate cost. The four models have 11,860, 8,328, 13,004
and 8,808 triangles and 10–12 material sections. Reduce sections, measure
uncapped shadow and material cost, and inspect close glass and step contacts.
The rear vent is clipped at the top of one diagnostic camera. The overview uses
the clear side view. Low sun leaves both gable fronts in deep shadow. The door
and rear planting edges still look regular. The import log has an Unreal
deprecation warning for the static mesh collision removal helper.

## Rebuild from the checked pine trial

The independent project, control, import logs and evidence live in
`Saved/Court/Field/Sheds`. Use the same compatible engine and [Grove](GROVE.md)
snapshot. The launcher reserves the editor, checks the build and never writes
into the shared project. Repeating Control temporarily parks the signed trial
packages and restores them on exit.

```powershell
python tools/art/court/shed_project.py --copy
.\tools\art\court\sheds.ps1 -Mode Control
& 'D:\Contention\tools\blender-5.3.0-windows-x64\blender.exe' --background --factory-startup --disable-autoexec --python-exit-code 1 -t 12 --python tools/art/court/export_sheds.py
.\tools\art\court\sheds.ps1 -Mode Import
.\tools\art\court\sheds.ps1 -Mode Sheds
.\tools\art\court\sheds.ps1 -Mode Repeat
python tools/art/court/shed_project.py --full
python tools/art/court/gallery.py --proof --works --fog --house --field --homes --verge --grove --sheds
```

The exporter reopens each saved model and checks full and half precision UV area.
The importer checks package paths, materials and source hashes. The gallery checks
the plot picks, runtime signatures, capture settings, population counts, paired
visibility and the reload comparison before updating the single page.
