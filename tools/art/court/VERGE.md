# Brodek winter hedges

Open `Saved/Art/index.html` in the main checkout. Choose **Village → Winter hedges**.
Compare pairs the mixed hedge with the evergreen stretch by the field fence. Bench and Steps
show the ground line. Cottage and barn and Outer plots at height use this same Battle run.

## What varies

The game already distributes seven hedge variants, adjusting scale and orientation.
Three overlapping cores and repeated rounded clumps made them read as a string of boulders.
The replacement preserves the seven game names and builds the plants from their roots.
Crooked stems, laid wood, forks and young shoots vary with a fixed seed. A bent surface
carries a branching spray of individual leaves. Its mask encodes coverage, diffuse light
and leaf versus wood. Two-sided foliage passes light through the thinner leaves.
A continuous field in world coordinates moves the colour between cooler and drier tones.
Hawthorn, copper beech and holly have separate ranges. Each type still belongs to the same hedge.

The three grass meshes and one tussock have a mixture of long curved stems and flattened blades.
Each clump inherits the game's orientation, scale, distance fade and per-instance value.
The small colour offset on grass can change when Unreal rebuilds the instance group.
All four keep their original triangle counts. The model for each hedge section has
5,160–6,458 triangles compared with 7,026–8,104 on the original assets. The new meshes
use conventional rendering. The original hedges use Nanite. Leaf overdraw, especially in
shadows, means the triangle counts cannot establish runtime cost.

The contact data comes from the same geometry as [the outer plots](HOMES.md).
The lowest 35 cm of the relevant sections give eleven bounds across the two buildings.
The grass material samples a pressure map at each vertex, lowering blades into the ground
at contacts and fading out unevenly around them. The map starts at (429, 475) in metres,
covers 160 m per side at 2,048 samples, and has a clear outer border. The game world uses
negative Y for north. This private test only covers grass and tussocks on these plots.
It leaves the placement, terrain, entrances, collision rules and simulation intact.
A moving object or damaged building needs a new way to update these contacts.

## Reproduce

Start from the completed private Homes trial and a fresh `Saved/Court/Field/Verge`
directory. Copy and hash the trial before changing any plants. An existing copy is
checked and reused. The first control requires the original eleven mesh files. Use
a matching already-built checkout for the runtime. The example is the one used here.
If the engine changes, make a fresh matched pair. Never change a build ID by hand.

```powershell
$art = "tools/art/court"
$blender = "D:/Contention/tools/blender-5.3.0-windows-x64/blender.exe"
python "$art/verge_project.py" --copy
python "$art/verge_project.py" --runtime .claude/worktrees/unreal-197
.\tools\art\court\homesteads.ps1 -Mode VergeControl
python "$art/verge_masks.py"
& $blender --background --factory-startup --disable-autoexec --python-exit-code 1 -t 12 --python "$art/export_verge.py"
.\tools\art\court\homesteads.ps1 -Mode VergeImport
.\tools\art\court\homesteads.ps1 -Mode Verge
python "$art/verge_project.py" --full
python "$art/verge_check.py"
python -m unittest discover -s tools/art/court
python "$art/gallery.py" --proof --works --fog --house --field --homes --verge
```

For art iterations with the same build and buildings, start at `verge_masks.py`.
The current UE commandlet has no static mesh editor subsystem. It uses the existing
dressing importer's deprecated collision removal helper. Revisit that call before
switching UE versions.

## Evidence

Both runs use the slice, seed 1, identical game binary and the same 21 camera poses
at 1920 × 1080. Four ground views supplement the 17 Homes poses including low sun,
overcast, 40, 90 and 150 m game cameras. The checker compares the camera data,
requires all 13 authored buildings, 45 props, 9,132 dressing objects and 713,287
ground plants in both runs. That includes 1,123 hedge sections and 682,739 rough grass
clumps. Changes to the source recipes, imported assets or matched camera data invalidate
the comparison. Only current views appear on the private page.

The control averaged 55.0 fps with peak process memory of 5,935 MB. The plant trial
averaged 54.3 fps and peaked at 6,073 MB. Both were off-screen with a 60 fps cap.
Use uncapped, repeated runs to evaluate the GPU time and memory cost. The current
page uses the [pine trial](GROVE.md) for the evergreen in the 40 m view. The straight
field margin, dark holly interiors and some straight canes remain visible shortcomings.
