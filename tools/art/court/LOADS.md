# Three packs on the same character

Open **Saved/Art/index.html → Units → Pack variations → Compare**. Look at the roll on the
left, the rain cover in the centre and the plain pack on the right. The
comparison replaces the first two with plain bags while keeping the same
figures, positions, walking phases, camera and lighting. Check **Low sun**,
then **Walking** and **Next step**. These three actors are staged outside
the village shop in a private copy of Battle. They walk in place.

**Units → Squad packs** shows the actual Battle squad at the start of the
slice. Each run changes the mesh for the whole ADC 0 role. Other roles keep
their models. This checks how each pack looks on a game character. It leaves
the choice per soldier open. The three live runs have no animation phase lock.

## Keep an individual recognisable

Choose the visible shape first. A tied blanket widens the top of the bag.
The rain cover hides most buckles and the pockets beneath it. The plain
canvas shows the flaps and webbing. The three versions share body proportions
and team markings. See [the source study](KIT.md) for credits and the
original choices of cloth, wear and weave.

[loads_catalog.py](loads_catalog.py) assigns a finished version to an example
ID once, keeping existing choices when the group changes. It favours a less
frequent option and penalises adjacent repeats in the sorted IDs. A stable
hash breaks ties. Those neighbours may be far apart on screen. Reordering
the group, adding a member and removing and returning a member are covered
by tests. Persist the returned assignments, including absent IDs, for the
lifetime of the roster. Keep cosmetic choices separate from simulation RNG.

**Saved/Court/Field/Loads/catalogue.json** holds the example mapping, rig,
materials, triangle counts and export hashes. The staged actors have authored
assignments which the catalogue checks. Neither the simulation nor the game
view reads this file. The ID contract, save and reload, streaming and live
selection need an engine trial with Claude.

## Models and evidence

The [Kit](KIT.md) character supplies the body, existing pack, atlas and rig.
The two new versions use original cloth surfaces. On the near mesh the
blanket panel reduces from 45,696 triangles to 720 and the cover panel
from 115,200 to 1,450. A 1024 × 512 texture for each transfers normal
detail, local occlusion and curvature from the dense surface. UV0 keeps
the source atlas, UV1 carries wear, and UV2 locates the fabric detail.
The materials still use the Kit and Face slots. Counts below include
the full exported character.

| Load | Near | Middle | Far |
|---|---:|---:|---:|
| Plain | 28,254 | 5,403 | 1,500 |
| Roll | 29,830 | 5,693 | 1,540 |
| Cover | 26,738 | 5,357 | 1,484 |

Blender reads back all six new FBXs and checks the same 53 bones, parents,
rest transforms, original body positions and weights. It also checks UV
area after conversion to half precision. Unreal checks the original
skeleton, physics asset, face, three detail levels and saved material
references. The staged bodies use fixed skeletal bounds as in the live view.
Earlier captures lost parts of the bodies and a plain comparison package.
The import now persists the separate plain mesh and uses mask compression
on the fabric maps. The checks reject missing packages and material errors.

The three runs share one private build. The runtime manifest records DLL
hash prefix `8b3181edeb88`, taken from the unreal-309 checkout at
`f5e45cd` with local tree fading work in progress. The checkout revision
alone cannot identify that binary. The trial keeps the Kit map and render
settings. It uses the slice, seed 1, fog of war off, 100% screen percentage,
no texture streaming and a 60 fps cap. No shared map or character changed.

The checks match 13 cameras per run at 1920 × 1080. Under cloud, 36.8%
and 41.4% of the left and middle pack samples changed above a 16-level RGB
threshold. The right sample was unchanged. In low sun the first two changed
by 39.4% and 49.3%, the third by less than 0.01%. With two shots requested
0.42 seconds apart, all three moving figures changed and both fixed groups
stayed still. These checks catch missing comparisons and motion failures.
They cannot judge the quality of the fit.

## Rebuild

Run from the main checkout after [Kit](KIT.md). Use a built checkout whose
module IDs match the installed editor. For a fresh project use the first
command once. Skip it for an existing compatible copy. To switch an existing
copy to a new reviewed build, use `--pin <checkout> --refresh` while the
editor is free, then recapture all three modes together. Keep all output in
**Saved/Court/Field/Loads**. The PowerShell script takes the shared editor
reservation for one import and one run at a time.

```powershell
python tools/art/court/loads_project.py --pin .claude/worktrees/unreal-309 --copy
python tools/art/court/loads_bake.py
$blender='D:\Contention\tools\blender-5.3.0-windows-x64\blender.exe'
foreach ($job in 'export_loads','loads_readback') {
    & $blender --background --factory-startup --disable-autoexec --python-exit-code 1 -t 12 --python "tools/art/court/$job.py"
    if ($LASTEXITCODE) { throw $job }
}
.\tools\art\court\loads.ps1 -Mode Roll
.\tools\art\court\loads.ps1 -Mode Plain
.\tools\art\court\loads.ps1 -Mode Cover
python tools/art/court/loads_project.py --full
python tools/art/court/loads_catalog.py
python tools/art/court/loads_check.py
python -m unittest discover -s tools/art/court
python tools/art/court/gallery.py --proof --works --fog --house --field --homes --verge --grove --sheds --saloon --shop --kit --loads
```

## Next review

The cover has regular vertical ribs. Loosen them around the seams and vary
the tension near the pocket. The matching collars, exposed necks, hand pose
and stiff elbows still give away the common model. Check the shoulders,
waist and straps across complete clips. The bags read clearly close up,
become small at 40 m and are difficult to distinguish at 150 m. Prioritise
stance and silhouette at those distances. Verify the active detail levels
and uncapped cost with Claude before expanding to other roles. Luke's
visual acceptance remains open.
