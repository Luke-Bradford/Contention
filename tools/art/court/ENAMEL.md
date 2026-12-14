# ADC vehicle finishes in Battle

Open **Saved/Art/index.html → Vehicles → Compare**. **Shop** puts three
different finishes beside the identical set. **Same paint** keeps all
three ochre with the same bags. **Same paint up close** looks at the
first cab and **Same paint in sun** checks colour under different light.
The game camera is under **Group at 40–150 m → Same paint · 40 m**.
Use **Light transport → Doors** or **Cabin** to inspect the paint and
**On the move** to watch the starting vehicle cross the field. The
[driver study](DRIVER.md) adds a seated driver to this paint study.
The [current views](FOOTBOARD.md) add door numbers and a weathered step.
The measurements below cover the original finish pass.

## What varies

The [three stored records](fleet_livery.py) supply independent paint
multipliers, pattern offsets and soil amounts to a shared material.
The [second parked group](enamel_ochre.py) uses the exact same tint and
roof rolls as the middle vehicle for every cab. Only the offsets and soil
amount change. The middle vehicle retains the same parameters throughout.
The editor reopened the map and checked actor positions and identities,
attachments, paint and cargo before the captures.

The [projection](enamel_faces.py) takes 22,304 fixed triangles from the
near mesh, omitting glass and rotating parts. The [bake](enamel_mask.py)
projects both sides and the top to different strips of one 4096² RGB map.
The red channel picks up seams and downward staining. Green holds edge
wear and scratches. Blue carries road splash. Finer marks fade with
projected size. The [paint shader](enamel.ush) uses the original local
positions for all three detail levels. The shape and intensity of the
large patches vary by ID, as do the strength and colour of road dirt.
The exact small chips and droplets share locations between vehicles.
Each side has its own pattern.

Only the shared cab material and new texture changed in the private
moving copy. The [material import](enamel_import.py) preserves the wheel
motion graph. The game spawns the revised mesh with the green finish from
the [driving trial](DRIVE.md). Its selected finish is fixed in that copy.
The shop uses display actors. These trials do not implement appearance
selection on units in the shared game.

## Measurements

One executable from the 861 worktree, build
`a2710efc-ab6a-41fc-83ee-2d8cb71a9edb`, slice seed 1 and data hash
`b497d74c34d627d5`. The original driving cameras, overcast and low sun rigs
and 1920 × 1080 output are unchanged. Each parked setup uses the same
[26 views](rim_views.json). In the following table a pixel counts when
any colour channel differs from the identical set by more than 22 out of
255. Samples are square regions centred on the three parked vehicles,
with a half-width corresponding to 83 cm at each vehicle's depth.

| Camera | Same tint and bags, left / middle / right | Different finishes and bags, left / middle / right |
|---|---:|---:|
| Shop | 8,976 / 2 / 6,864 | 14,446 / 0 / 11,088 |
| Low sun | 8,569 / 0 / 6,111 | 15,047 / 0 / 10,931 |
| 40 m | 905 / 0 / 909 | 1,771 / 0 / 1,286 |
| 90 m | 224 / 0 / 233 | 465 / 0 / 317 |
| 150 m | 73 / 0 / 94 | 168 / 0 / 120 |
| 40 m low sun | 839 / 0 / 846 | 1,776 / 0 / 1,437 |
| 90 m low sun | 190 / 0 / 242 | 482 / 0 / 365 |

These numbers show the location and scale of changes. Recognition by
players remains an open question. The [checks](enamel_check.py) also
look at the actual bonnet colour, wheel contrast, forced detail switches
and near repeats. At the forced wheel camera in the mixed group, the
fraction of pixels changing by more than 22 levels from near to middle
was 4.11%. From near to far it was 13.35%. The near repeat changed
0.00053%. These are forced switches viewed at close range.
The wheel and cab comparison cards show the revised
finish together with the geometry changes. The original geometry-only
measurements remain in [RIM.md](RIM.md) and [NOSE.md](NOSE.md).

The starting transport has twelve matched [views](drive_views.json).
Against the previous cab with the same wheels, the finish alone changed
123,029 pixels in Doors, 535,966 in Cabin and 3,056, 814 and 314 at
40, 90 and 150 m respectively. Against the installed body, the totals at
those heights were 3,822, 953 and 388, all inside the original test region.
The video uses three separate orders from the same starting position.
Each order ran on tick 301. Each clip has 144 contiguous source frames,
one decoded frame per source frame and three decoded samples compared to
the original pixels. The [tracking check](enamel_track.py) registers the
rear door against the blue mark and the centre door seam. Across the 957
pixels of horizontal movement, the median correlation with the paint in
frame 85 was 0.817. Shifting the reference by 24 of 76 sample columns
gave 0.179. The weakest aligned match was 0.406. This estimates whether
the pattern follows the body during this crossing. It cannot establish
the exact surface position through a turn or a save and reload.

## Open checks

The blue mark and step are still very clean. The empty cabs are
the control for the seated driver. The shaded door looks dark. Check the body at the
rear corners and the change of material at the wheel arches. The new
texture package is 27,901,985 bytes in this editor copy. Measure cooked
size, residency, shader cost and transitions under motion before wider
use. Keep live IDs, saved cargo, damage, steering and ground contact with
Claude. The shared packages remain unchanged pending Luke's review.

## Rebuild in the main checkout

Use the signed [driving](DRIVE.md) and [parked](RIM.md) sources.
The [isolated project](enamel_project.py) expects fresh destinations
under `Saved/Court/Field/Enamel` and the matching UE 5.8 build.
All editor runs reserve the shared editor and use offscreen capture.
Keep other sessions' reservations intact.

```powershell
$art='tools/art/court'
$blender='D:/Contention/tools/blender-5.3.0-windows-x64/blender.exe'
& $blender --background --factory-startup --disable-autoexec --python-exit-code 1 -t 6 --python "$art/enamel_faces.py"
if ($LASTEXITCODE) {throw 'Check face extraction'}
python "$art/enamel_mask.py"
python "$art/enamel_project.py" Current --create
& "$art/enamel_stage.ps1"
& "$art/enamel.ps1" -Mode Current
foreach ($angle in 'Side','Front','Game') { & "$art/enamel.ps1" -View $angle }
foreach ($mode in 'Tyre','Identical','Ochre','Control','Stock') {
    python "$art/enamel_project.py" $mode --create
    if ($LASTEXITCODE) {throw $mode}
    if ($mode -eq 'Ochre') { & "$art/enamel_ochre.ps1" }
    if ($mode -in 'Tyre','Identical') { python "$art/enamel_project.py" $mode --install }
    & "$art/enamel.ps1" -Mode $mode
}
python "$art/enamel_check.py"
python "$art/enamel_check.py" --motion
python "$art/enamel_track.py"
python "$art/enamel_gallery.py"
python -m unittest discover -s tools/art/court
node Saved/Art/checkRim.cjs
node Saved/Art/checkDrive.cjs
```
