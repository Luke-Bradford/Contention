# Two drivers in the same transport

The [current comparisons and drive](FOOTBOARD.md) carry these drivers
on the updated model. The measurements below refer to the first fit.

Open **Saved/Art/index.html → Vehicles → Two drivers → Compare**.
**At the wheel** shows a peaked cap and a knitted hat in the same cab.
**Through the door** includes the surrounding panels. **Front** shows
the view through the wiper. Use the last two angles to check both faces
under low sun. **On the move** follows the driver in the peaked cap.

## How repeats can differ

The [appearance function](driver_form.py) starts with a persistent crew ID.
Separate labels feed the existing [stable hash](variation.py) for each choice.
The hat sets the silhouette. Its shape controls the fit of the rim or peak.
Other labels determine jacket dye, skin colour, facial width, beard shadow,
turn, pitch and lean. Each detail mesh uses the same choices. The seat,
steering, hand contact and glass remain fixed. These are two selected IDs
from one generator. The same crew ID retains its appearance if the vehicle
paint changes or the list loads in reverse order.

Other examples in the viewer use the same principle at different distances.

- **Vehicles → Compare → Same paint** isolates spray patches and road
  dirt. **Shop** also varies roof cargo and tint. The three parked
  [paint samples](ENAMEL.md) have empty cabs.
- **Village → Nine houses → Compare → All nine** shows the effect of
  [different plots and rooflines](PLOTS.md) in Blender. Keep a common
  district palette. Pick windows and marks by stable opening or wall
  ID so a change to one opening leaves its neighbours alone. Changes
  to the shape of a building require matching map data.

## What Battle draws

Three private projects start from the same empty, painted vehicle and
3,588 copied files. Two copies each replace only the starting mesh and
the interior material. The third keeps the empty cab for comparison.
The [export](driver_export.py) checks all retained positions and UVs,
wheel masks and slot indices after FBX round trip. It removes six complete
pieces from each of the two closer models to fit the steering and arm.
The distant cab had no steering assembly. A new wheel meets the hands in
each pose. All new faces use the interior slot. The [shader](driver.ush)
reads the new corner colours from existing UV channels, retaining the
trim on the other faces.

| Cab | Near triangles | Middle | Far |
|---|---:|---:|---:|
| Empty | 49,040 | 18,872 | 5,304 |
| Peaked cap, ID 11 | 57,818 | 22,972 | 6,136 |
| Wool hat, ID 75 | 58,832 | 22,968 | 6,070 |

The [import](driver_import.py) checks all original sockets, materials,
three sections per level and five UV channels. Both commandlet runs
warned about the deprecated subsystem constructor used as the editor
fallback. Keep that off the shipping path.

## Evidence

The [camera check](driver_check.py) matches 23 overcast and low sun
views in all three projects. It checks the command log, camera data,
capture settings, signatures and the hashes of the source and copied
files. On returning from the far mesh to the near one, 474 pixels
differed in the peaked cap view and 439 in the wool hat view, compared
with 470 in the empty control. A pixel here counts when a channel
changes by more than 8 out of 255. Output was 1920 × 1080.

| Matched views of both drivers | Pixels changed by more than 8 in the window sample |
|---|---:|
| Profile | 139,879 |
| Profile in low sun | 40,347 |
| Front | 25,484 |
| Front in low sun | 13,373 |

At 40, 90 and 150 m the entire frame changed by 46, 12 and 6 pixels
respectively between drivers. None crossed 22 levels. Keep the larger
differences in outline, cargo and finish for play distance.

Three clips show the same order on tick 301 in the slice. Each has
144 consecutive frames sampled at 30 Hz. The [moving window check](driver_track.py)
matches the driver to the empty [paint run](ENAMEL.md) by frame and
the door mark on the side take. The cab travels 957 pixels. At least
154 pixels change in the side glass on every frame. None change in
the paint sample directly below. The largest counts over the two wheels
are 7 and 34 pixels per 120 × 120 sample. This test counts differences
over 15 levels. The occupied and empty runs look very similar around
the wheels.

The eight-hole rotation tracker estimates 586° on the occupied side
take and 631° on the empty paint run. The 45° difference is one repeat
of the pattern. The estimates are sensitive to which feature the
tracker follows. Both are well below the [earlier drive](DRIVE.md).
Do not infer an exact turn count, steering or tyre slip here. For
the next check, use an asymmetric visual reference and compare with
the angle supplied by the presentation code.

## Limits

The driver is a static upper body for the closed cabin. Both hands and
the steering wheel remain fixed while the vehicle moves. The faces still
look angular, particularly the ear and jaw. The glass dulls the cap
in shade and the front wiper crosses the brim. Review the fit and lighting
with Luke before reuse. Keep the independent infantry design review open.

The private copies bake one crew choice into each cab to test fit and
lighting. For live use, keep a shared vehicle mesh. Select a reusable
occupant and its material parameters by persistent crew ID. Claude owns
the link to occupied and vacant seats, saved assignments, steering,
movement, damage and visibility. Test whether the driver can disappear
at distance without changing the glass or shadow. Measure draw cost,
memory and frame time on a group before extending the roster.

## Rebuild

Use a compatible local editor and the retained [paint trial](ENAMEL.md).
Run from the main checkout with fresh private driver folders. Use the
editor lock for one run at a time. The capture tool writes to Saved.
Keep these binaries out of the public repository.

```powershell
$art='tools/art/court'
$blender='D:/Contention/tools/blender-5.3.0-windows-x64/blender.exe'
& $blender --background --factory-startup --disable-autoexec --python-exit-code 1 -t 6 --python "$art/driver_export.py"
if ($LASTEXITCODE) { throw 'Check the driver geometry' }
foreach ($mode in 'Empty','Current','Other') {
    python "$art/driver_project.py" $mode --create
    if ($LASTEXITCODE) { throw $mode }
    if ($mode -ne 'Empty') { & "$art/driver_stage.ps1" -Mode $mode }
    & "$art/driver.ps1" -Mode $mode
}
python "$art/driver_check.py"
if ($LASTEXITCODE) { throw 'Check stills' }
foreach ($angle in 'Side','Front','Game') { & "$art/driver.ps1" -Mode Current -View $angle }
python "$art/driver_check.py" --motion
if ($LASTEXITCODE) { throw 'Check footage' }
python "$art/driver_track.py"
if ($LASTEXITCODE) { throw 'Inspect the moving cab' }
python "$art/driver_gallery.py"
python -m unittest discover -s tools/art/court
node Saved/Art/checkRim.cjs
node Saved/Art/checkDrive.cjs
```
