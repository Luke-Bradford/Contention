# Brodek pines

Open `Saved/Art/index.html`. In **Village → Village pines**, compare the cottage and north
yards. Trunk and Crown bring the camera closer. Garden in sun and Crown in sun retain the
same positions and change the light. **Western wood** follows the family into the forest.

## Placement and scale

The yard and forest share three `SM_tree_pine_*` meshes. The street tree list has no
pine override. The placement code uses the measured top of the asset to scale the yard
pines to their map height and uses the model scale for woodland. The FBX files keep the
original ground pivot, lowest point and maximum Z. The crown spread can change.

| Slot | Crown | Height from pivot | Trunk below ground | New triangles | Original UE triangles |
|---|---|---:|---:|---:|---:|
| 0 | Broad | 18.384 m | 0.2025 m | 5,078 | 5,986 |
| 1 | Upright | 20.3174 m | 0.2068 m | 6,120 | 4,209 |
| 2 | Forked | 22.249 m | 0.2132 m | 5,336 | 4,547 |

| Map tree | X and Y in metres | Height | Slot | Sim yaw |
|---|---|---:|---:|---:|
| tree_pine_w3 | 448.5, 580.5 | 14.5 m | 2 | 76.2° |
| tree_pine_e2 | 560.5, 510.5 | 12 m | 0 | 207.8° |
| tree_pine_w1 | 448.5, 462.5 | 13 m | 1 | 319.5° |
| tree_pine_e4 | 560.5, 584.5 | 15.5 m | 2 | 91.2° |

The slot and yaw columns reproduce the dressing draw from the tree ID and dressing
seed 244. The cottage and northern pine differ by just 15° before the material treatment.
A slow change in the shape and colour of each crown follows world XY. Vertex alpha
weights its static horizontal displacement from zero at the roots to full strength
at the tip. The bark and needles share one formula. There is no per-frame draw or
wind animation. This is a test on standing trees. Branches moving with a fallen tree
need a separate check because a changed world position could shift their deformation.

The four yard views on the page look west from the eastern side of the gardens.
The northern approach hid the cottage pine behind a bare tree. The east set keeps
the same horizontal and vertical angle and scales the offset by tree height. On the
1,920 pixel frames, the upper crown centres land at x 998 for the cottage and x 927
for the north yard. This is a silhouette check on the final appearance, including
the original yaw. It measures the mean x of pixels with blue below 142 in the sky
window x 760–1139, y 50–299.

## Model construction

The control tree had a smooth cylindrical stem, a sharp orange band and an assembly
of dark solid lobes. The new silhouettes come from separate growth patterns with
root flares, an irregular taper, old branch scars, unequal branches and young tips.
The high fork carries its own branches. Each needle spray bends about its midrib
and varies in width, direction and exposure. Fixed seeds determine the geometry.
World position shifts the balance between blue and dry green through a stand.

The source for trunk colour, normal and surface response is the existing Poly Haven
CC0 bark scan. The [material manifest](pine_materials.json) lists exactly three input
files and their hashes. Geometry, UVs and needle cutouts are original. No downloaded
tree mesh enters the build. Keep all generated and scanned textures private.

## Reproduce

Use the completed [Verge trial](VERGE.md) and a fresh `Saved/Court/Field/Grove`
folder. The second copy has its own binaries and three replaceable mesh files. Set
the runtime to an existing compatible built checkout. The example records the checkout
used for this pair. Confirm that its build matches Unreal at the time of capture.
The collection routine checks the original packages and refuses to run the stock
control against a new model.

```powershell
$art = "tools/art/court"
$blender = "D:/Contention/tools/blender-5.3.0-windows-x64/blender.exe"
python "$art/grove_project.py" --copy
python "$art/grove_project.py" --runtime .claude/worktrees/unreal-140
.\tools\art\court\homesteads.ps1 -Mode GroveSurvey
.\tools\art\court\homesteads.ps1 -Mode GroveControl
python "$art/pine_needles.py"
& $blender --background --factory-startup --disable-autoexec --python-exit-code 1 -t 12 --python "$art/export_grove.py"
.\tools\art\court\homesteads.ps1 -Mode GroveImport
.\tools\art\court\homesteads.ps1 -Mode Grove
.\tools\art\court\homesteads.ps1 -Mode GroveLine
python "$art/grove_project.py" --full
python "$art/grove_check.py"
python -m unittest discover -s tools/art/court
python "$art/gallery.py" --proof --works --fog --house --field --homes --verge --grove
```

Unreal retained a third material slot when reimporting directly over the old asset.
On first import the script holds the three matching private originals in `Grove/Stock`.
The editor imports two fresh sections, Bole and Needles. Any missing package is restored
when the commandlet exits. Further art iterations can start at the needle recipe on the
same pinned build. A changed build requires a fresh matched control.

The two runs use seed 1 of the slice and the same executable, exposure settings and
camera poses. The checks cover 21 existing plot and hedge views plus 16 pine studies.
Ten additional views use the same camera offset relative to tree height in four yards,
with two light settings on the repeated model. The game cameras over the forest use heights of 40, 90 and 150 m. The trial runs with
the existing 60 fps cap and no texture streaming. Conventional masked foliage and the
original Nanite surfaces have different draw costs. Check uncapped performance, memory,
moving cameras, shadows, distance transitions and tree state changes before integration.

| Capped 37-pose sweep | Average fps | Peak process memory |
|---|---:|---:|
| Original trees | 55.4 | 5,969 MB |
| New trees | 53.2 | 6,074 MB |

The first close views exposed flat panels and dark back faces. Smaller needle groups,
interleaved branches and two-sided normals improved the canopy. Thin edges can still
read as flat in the close photos. The woodland also has brown low-detail deciduous
crowns. Keep those and the small garden sheds separate from the pine comparison.
