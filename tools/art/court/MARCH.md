# Individual kit in Battle

Open **Infantry → Compare** in `Saved/Art/index.html`. **Individual kit**
compares the same six poses at the same spot outside the shop. **Pack
details** has the four attachments and two side views. **Squad uniforms**
now opens the [live roster comparison](WASH.md). The six posed figures
below have empty hands and study IDs. Live assignments in the private
#862 copy use the actual game roster.

## What changes

Each side uses one skeletal mesh, one walking clip at three different
phases and one parent material. Start with an immutable roster ID and
save the chosen appearance. The example IDs belong to the study.
`march_cast.py` draws independent values for print placement, canvas dye,
wash, damp, soil and cloth tone. It uses the role and faction to keep
each combination within the intended range. Tape colours come from the
original atlas. The conditions are cosmetic. Weather does not simulate
a changing environment here.

On first assignment, sort stable IDs, favour the less used luggage
choices and avoid immediate repeats in that order. Retain absent records
so returning people keep the same kit. The order is a proxy for a group.
A formation change may still put similar figures beside each other.
Do not seed from transforms, camera distance or a temporary actor index.

| Faction | Example ID | Luggage | Triangles, close / middle / far |
|---|---|---|---|
| ADC | 14 | Rolled dry bag | 1,892 / 478 / 272 |
| ADC | 27 | Plain | 0 |
| ADC | 43 | Wool bedroll | 4,168 / 488 / 214 |
| EDP | 16 | Plain | 0 |
| EDP | 22 | Folded canvas | 1,500 / 272 / 224 |
| EDP | 36 | Two pouches | 2,752 / 732 / 428 |

The repeated side uses the same pose, shader and base body for each
corresponding character with one fixed cut per faction and no extras.
Every attachment uses a single material slot. UV0 follows the panels,
and UV1 carries swatch and contact shading. The new straps wrap the
outer surface across their full width. The preview uses a rigid,
collision-free attachment snapped to `spine_03`. There is no cloth
simulation. These are separate draw submissions. Check their cost
before adding them to moving units.

## Checks and limits

- The offline fit test projects the original four-weight skinning into
  moving spine space. It checks overlap with moving triangles for 855
  sampled frames per rig and detail level across walk, run, idle, kneel,
  prone and crawl. Each shell must connect to the back or a supported
  shell. All 12 exports passed. A deliberately misplaced object failed
  the fit test on both rigs. This excludes interpolation between samples
  and the latest runtime blends, falls and hand props.
- Blender reopens each export and checks the slot, UVs, bounds and counts.
  Unreal checked the same bounds, all three triangle counts, slots, UV
  channels and the saved attachments and parameters after reopening
  Battle. The importer warns about the optional automatic LOD filename
  convention. All eight lower levels are imported explicitly. UE 5.8
  returned no static mesh editor subsystem in the commandlet. This trial
  uses the deprecated explicit constructor for that import.
- The ground track near the shop darkened a leg and a pack up to waist
  height in the first pass. Disabling decal reception on the posed bodies
  and luggage restored the print while retaining the marks on the ground.
  Keep the dirty leg and ground visible together when checking this in
  game. Confirm whether character decals need a separate route.
- Cameras and lighting match for all 20 pairs. The gallery shows 19.
  One additional return to the starting camera checks repeatability.
  Its mean largest-channel pixel changes were 2.95 and 2.74 out of 255.
  Both runs reached the same tick 1200 hash. A capture stall in Control
  rules out a cost comparison from these two runs.
- The blue tape, red bands and the larger shapes matter most in the group.
  The weave and stitching fade away by the 40 m game view. There is still
  clipping in the old pack webbing and the hands are stiff. See
  [the refit](SEAM.md) for the collar and hip pocket changes. The six poses show
  no independent choices on moving soldiers. Runtime save and reload,
  cooked cost, streaming, transitions and Luke's visual decision remain open.

## Rebuild

Use a matching UE 5.8 runtime and intact private [Sleeve](SLEEVE.md)
projects, poses and archive. Use the two creation commands only for fresh
copies. The launcher takes the shared editor reservation. The two runs
use the same Battle executable and slice, a fixed camera and exposure
per view, no team overlay, no fog of war and no texture streaming.

```powershell
$art='tools/art/court'
$blender='D:\Contention\tools\blender-5.3.0-windows-x64\blender.exe'
python "$art/march_project.py" Control --create
python "$art/march_project.py" Individual --create
& $blender --background --factory-startup -t 5 --python-exit-code 2 --python "$art/march_export.py"
& "$art/march.ps1" -Mode Individual
& "$art/march.ps1" -Mode Control
python "$art/march_bundle.py"
python "$art/gallery.py"
```

`Saved/Court/Field/March/outfits.zip` contains 13 private editor packages,
12 FBXs, two shader fragments, the pose layout and a manifest with hashes
and example assignments. Keep paths and use the matching uniform archive
in a closed, disposable copy. No map, executable or shared content is
shipped in the outfit archive.
