# One transport, three finishes

The [current moving cab](CARRIER.md) keeps this driver's pose and door
number. The vehicle row and the trim comparisons below remain separate
tests of the earlier geometry.

Open **Saved/Art/index.html → Vehicles → Three transports**.
Choose **Same paint → Compare** to hold the roof rolls and ochre colour
fixed across the row. The middle vehicle keeps No. 46 in both pictures.
Choose **Three doors** or **Doors in sun** to see all three alongside
one another. Click a picture to see **No. 87** or **No. 30** beside
the repeated No. 46 at the same distance. Click **Three doors** to return. Check the pale specks behind the
front wheel, the dark patches at the hinge and the lower edge of the step.
**Shop** adds differences in paint and luggage.
Choose **[Roof loads](HAUL.md) → All three** to see the alternative
silhouettes with the same roof fittings.

**Light transport → Step** and **Stencil** keep the same driver in the
starting vehicle. Choose **Compare** and **Enlarge**. The other
angles use the original installed cab as their baseline. **On the move**
follows the private starting transport from three cameras. Escape returns
to Overview.

## What should change when something repeats

Give a building a stable address and a moving vehicle a stable ID. Make
independent choices for each attribute. A change to the roof rack should
leave the door colour and the scratches where they were. Use a limited
palette within a unit and choose among fittings that fit that particular
model. Keep broad differences in load and colour visible across the field.
Save the smaller scratches and numbers for close views.

The [parked assignments](fleet_livery.py) vary shade, deposits, local
pattern offsets and loads. They keep previous choices when a vehicle
leaves the group and returns. On these three records the two offsets
also pick the door number. That shortcut can collide in a larger group.
It ties the number to the pattern, so the runtime needs a separate saved
choice. [The art assignment tool](footboard_marks.py) carries these
three numbers forward and reserves absent vehicles' marks within a group.
It draws new two-digit numbers independently from paint, using the stable
vehicle ID and the remaining choices. An offline test fills all 100 slots,
reloads the record in a different order and checks a partial group.
The current shader still uses the offsets. The private cab with the
peaked cap uses the finish of No. 87.
The [two drivers](DRIVER.md) still use separate static meshes.

For buildings the same idea drives [plaster in Battle](WASH.md) and
[porch fittings in Blender](PLOTS.md#same-porch). The shared structure
keeps its openings and damage coordinates. A different seed can pick
another coat, shift rain streaks or leave the letterbox off. Repeating the
roofline and floor plan down an entire street still gives away the reuse.

## What changed on the model

The [Blender export](footboard_export.py) removes the connected pieces of
the original step by dimensions, section and face count. The [replacement](footboard_form.py)
has eight open slots, 72 raised grips, three supports, five bolt heads
and two amber reflectors on each side at close range. Both sides use the
existing body section. The middle distance keeps the outline and the
mounts. The last level uses two simple solids for both sides together.

| Triangles | Near | Middle | Far |
|---|---:|---:|---:|
| Original steps removed | 344 | 216 | 72 |
| New steps added | 4,032 | 824 | 24 |
| Parked cab with new steps | 52,728 | 19,480 | 5,256 |
| Peaked cap with new steps | 61,506 | 23,580 | 6,088 |
| Wool hat with new steps | 62,520 | 23,576 | 6,022 |

The [material](footboard_import.py) keeps three sections and five UV
channels. Values above ten in UV4 identify the [steel and reflectors](footboard_metal.ush).
The [door shader](footboard_door.ush) locates dust, brush marks and
chips in cab coordinates. The lettering fades as it gets small. No
texture or material slot was added. The first 3 closed up like an 8 on
the ochre cab. [The final stencil](footboard_print.py) trims the three
strokes on the parked material. The occupied vehicle only uses 87.

## Matched views

Seven separate projects use the archived b012d28 appearance build from
#862. Plain and Shop retain the previous occupied and parked models.
Current and Other carry the two drivers. Tyre, Identical and Ochre use
the same new parked mesh and material packages. The earlier [wheel](RIM.md)
and [front trim](NOSE.md) comparison pictures come from separate controls.
Use Shop against Tyre for the measured change on the parked model.

On the two outer ochre doors the overcast samples changed at 10,337 and
9,371 pixels. The same rectangle on the middle door changed at zero
pixels under either sky. The step samples changed at 31,434 and 21,806
pixels under cloud, with zero in the middle. In low sun the corresponding
figures were 71,063, 71,304 and eight. These are counts above 22 levels
in any displayed colour channel at 1920 × 1080. The [checks](footboard_check.py)
also test that the two gaps on the left of the 3 remain open in both skies.
A separate check compares all three numbers with themselves across skies.

At game height, each count below samples the centre of one vehicle
at the same map position. Overcast views use the same three layouts.
The changed pixels show where variation survives downsampling. They
cannot establish whether players can identify the vehicle or its number.

| Height | Same paint and bags, left / centre / right | Mixed paint and luggage, left / centre / right |
|---|---|---|
| 40 m | 926 / 0 / 919 | 1,768 / 0 / 1,284 |
| 90 m | 215 / 0 / 235 | 481 / 0 / 302 |
| 150 m | 74 / 0 / 94 | 170 / 0 / 127 |

## Shading at three distances

The [UV check](footboard_uv.py) found 214, 178 and 68 tiny first-channel
UV triangles at the three distances before and after the change. Their
positions match. None belong to the wheels or new steps. Blender found
no short tangents. Unreal's first import nevertheless produced six short
directions at the base of raised grips on each occupied close mesh.
The [build trial](footboard_basis.py) inspects each section independently.
The [readback](footboard_normals.py) starts a fresh editor process and
checks the saved mesh against the recorded attempt and the earlier cab.
Reading buffers in the editor prompts a warning about CPU access in a
cooked build. This inspection does not change that flag or add runtime
mesh reads. The commandlet also warns that its fallback for creating
the editor subsystem is deprecated.

The two occupied cabs now retain the authored split normals and use
Unreal's built-in tangent calculation at the closest level. The two
farther levels retain the prior MikkTSpace settings. Rebuilding those
two the same way as the close cab introduced two short directions at
each level. After saving and reopening both occupied assets there are
zero short directions at all levels. At absolute normal and tangent dot
products above 0.2, the close count went from 20 on the previous model
to zero. The farther models still have the same 16 exceptions each
as before. The parked asset has 20, 16 and 16 and no short directions.
The checks keep the initial import diagnostics and reject new failures.


## At the door and in motion

The 191 stills comprise three rows of 32 parked frames, the 26 older
shop angles repeated on #862 and 23 starting angles on each of three
vehicles. At the matched side camera, 2,834 pixels in the door patch
and 16,907 over the step changed. The grass sample did not change.
The wheel sample changed at 325 pixels. Rebuilding the close shading
affects the whole mesh. Check the bright triangle on the mirror and
the dark step inside the wheel arches. The two driver meshes give
different window views up close. Swapping drivers alone changed no
pixels by more than 22 levels in the 40, 90 or 150 m pictures.

The [side check](footboard_track.py) centres a sample on the blue
paint and finds both amber reflectors independently on every frame.
Across 144 frames the median correlation of the registered number with
frame index 85 is 0.863. Shifting the sample drops the median to 0.067.
The reflector heights stay within six pixels in this side view.

### Checking the wheel estimate

The first approach run had four incorrect frame stamps. The replacement
passed the same timing check as the other two clips. The page uses three
4.8 second takes, each with 144 frames. The separate [60 Hz run](footboard_roll.ps1)
repeats the side camera and timing. Its 288 samples give 957.25 pixels
of door travel against 957.24 in the published take. The aligned and
shifted number correlations are 0.867 and 0.076 respectively.

| Rim sample | Apparent rotation | With three alternate contrast weights |
|---|---:|---:|
| Published 30 Hz side view | 696.17° | 696.55° to 697.35° |
| Separate 60 Hz side view | 788.09° | 788.09° to 788.10° |
| Even frames of the 60 Hz drive | 788.09° | 743.09° |
| Odd frames of the 60 Hz drive | 743.03° | 788.04° |

[The measurement](footboard_roll.py) tracks eight identical openings
per rim. Half-rate estimates differ by a whole 45° interval depending on
sample choice. The full run is consistent with the [earlier drive](DRIVE.md)
at roughly 2.19 turns. Its largest apparent step is 22.4°, close to the
22.5° point where forward and backward are ambiguous. Ask Claude to
compare actual axle rotation, wheel centre travel and terrain contact.
The pictures alone cannot verify slip.

## Rebuild from the private source projects

Start with the [Driver](DRIVER.md) and [Enamel](ENAMEL.md) captures,
their signed Blender sources and the local #862 runtime archive. Use
a fresh Footboard folder for creation. Keep the shared editor free for
one run at a time. The independent copies use about 43 GB before capture
data. All paths below are relative to the main checkout.

```powershell
$art='tools/art/court'
$blender='D:/Contention/tools/blender-5.3.0-windows-x64/blender.exe'
$ErrorActionPreference='Stop'
foreach ($part in 'export','uv') {
    & $blender --background --factory-startup --disable-autoexec --python-exit-code 1 -t 6 --python "$art/footboard_$part.py"
    if ($LASTEXITCODE) {throw "Check Blender $part"}
}
foreach ($mode in 'Plain','Shop','Current','Other','Tyre','Ochre','Identical') {
    python "$art/footboard_project.py" $mode --create
    if ($LASTEXITCODE) {throw "Check copy $mode"}
}
foreach ($mode in 'Tyre','Current','Other') {
    & "$art/footboard_stage.ps1" -Mode $mode
}
foreach ($mode in 'Ochre','Identical') {
    python "$art/footboard_project.py" $mode --install
    if ($LASTEXITCODE) {throw "Check transfer $mode"}
}
& "$art/footboard_press.ps1"
python "$art/footboard_print.py"
if ($LASTEXITCODE) {throw 'Check the 3'}
foreach ($mode in 'Plain','Tyre','Current','Other') {
    if ($mode -in 'Current','Other') {& "$art/footboard_basis.ps1" -Mode $mode}
    & "$art/footboard_normals.ps1" -Mode $mode
}
foreach ($mode in 'Tyre','Ochre','Identical') {
    & "$art/footboard_row.ps1" -Mode $mode
}
foreach ($mode in 'Shop','Plain','Current','Other') {
    & "$art/footboard.ps1" -Mode $mode
}
foreach ($view in 'Side','Front','Game') {
    & "$art/footboard.ps1" -Mode Current -View $view
}
python "$art/footboard_check.py"
if ($LASTEXITCODE) {throw 'Check stills'}
python "$art/footboard_check.py" --motion
if ($LASTEXITCODE) {throw 'Check recordings'}
python "$art/footboard_track.py"
if ($LASTEXITCODE) {throw 'Check travel'}
& "$art/footboard_roll.ps1" -Mode Current
python "$art/footboard_roll.py"
if ($LASTEXITCODE) {throw 'Check the 60 Hz run'}
python "$art/footboard_gallery.py"
```

To refresh just the current overview against existing captures, run
the last command. The [gallery](footboard_gallery.py) checks the
models, captures and tracking record before updating the existing page.
