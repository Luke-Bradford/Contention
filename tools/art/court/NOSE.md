# One ADC cab at three distances

Open **Saved/Art/index.html → Vehicles** in the main checkout.
The gallery uses [the revised wheels](RIM.md) on the latest parked cab.
The measurements below refer to the front and glass study. Keep its
original private projects as inputs for the wheel comparison.

* **Three transports → Compare** holds the revised model fixed and varies
  the paint, grime and load. Look at the empty rack position on the green
  vehicle and the tied cover at the other end. The middle cab stays ochre
  with a [holdall and bedding](HAUL.md). Use **Low sun** to check the
  colours in stronger light.
* **Cab details → Compare** holds the finish, parking position and luggage
  fixed. Compare the front at eye level, then look along the side at the
  wheel arch. **Glass** looks past the dashboard at the inner mirror face.
  The latest pair includes the wheel change. **Tyres and rims → Compare**
  isolates that change on the revised cab.
* **Group at 40–150 m → Compare** repeats the first comparison at game
  heights, including low sun at 40 m and 90 m.

The [saved appearance records](FLEET.md) use the same technique as the
[nine addresses](BANK.md). Select features separately, discourage matching
neighbours and keep each resolved combination attached to its owner. The
parked group uses a sorted list of example IDs. Three copies share a mesh
at each level. A bare roof has no extra mesh. Each loaded roof adds one
section. The shared map, game packages and simulation remain unchanged.

## What changed

A local reference photograph in `assets-r12-civ/refs/pickup/shape/pickup_102.jpg`
informed the dark moulding, ridged lamp lens and amber corner. The geometry
and material are original. [The profile builder](nose_form.py) rounds the
outer rails, sets the grille back, shapes the bumper around two pads and
sweeps four wheel arches over the existing tyres. The mirrors have separate
stems, curved shells and inset faces. [The material](nose.ush) fades the
mesh and ribbing with distance and places dirt low on the fittings. These
lenses and mirror highlights use opaque shading. They do not show a live
reflection or project light.

| Triangles per cab without luggage | Near | Middle | Far |
|---|---:|---:|---:|
| Previous | 40,492 | 18,004 | 4,744 |
| Revised | 47,144 | 19,712 | 5,224 |
| Of which wheels, unchanged | 24,824 | 9,160 | 1,200 |

The [Blender export](nose_export.py) removes complete connected fittings.
It checks the new shells for closed edges, outward winding and a contact path
to the cab. It reads back wheel geometry and all five UV channels at the
wheel corners from each FBX and reopens the saved near model. The Unreal
readback found three sections, the same slot order and five UV channels
at all distances. The new parts share the interior section. The paint and
window slots stay in place.

The first checks caught inward arch faces and a disconnected mirror mount
at the far level. The first Unreal render still had white fittings after
reimport. Geometry alone missed that. A five-bit palette index on UV4 now
selects the finish. Every exported corner of the new geometry is checked.
A second render showed square grain on the bumper. Interpolating the noise
removed the grid. The [image check](nose_check.py) samples the front mirror
housing, grille, bumper and lamp separately to catch missing colours.

## Battle comparison

All three private projects use the same UE 5.8 build
`e8861c12-17e5-4243-b6d4-6c699d86bf1d` and slice seed 1 with data hash
`27ef677eb96c789c`. Control and Trim share the Fleet Individual level.
Trim changes the cab package and adds the front material. Identical copies
those two files byte for byte and uses the Fleet Control level with three
matching finishes. Each run records 20 poses at 1920 × 1080, 100% screen
percentage and scalability 2 with dynamic resolution, fog of war, HUD and
texture streaming disabled. The camera comparison permits one micrometre
of vertical rounding. At 150 m the forecourt and the ground below the
camera differ in height by 0.392 m.

In each matched 1920 × 1080 frame a pixel counts if any RGB channel changes
by more than 22 out of 255. Comparing the previous and revised cab changed
30.06% of the front view, 48.03% at the lamp, 14.57% at the arch and 9.09%
at the mirror. At the game heights the full-frame fractions fell to
0.135%, 0.035% and 0.011%. The small fittings contribute most at street level.
Front sample means on the 0–255 scale were 66 for the mirror housing, 32 for
the grille, 96 for the bumper and 141 for the lens.

The table isolates the finish and luggage changes on the revised model.
These counts use the same projected [sample squares](FLEET.md#what-survives-at-distance)
on each vehicle. The two ends differ in every view. The fixed centre gives
a check on unrelated changes.

| View | Clear roof | Same rolls | Tied cover |
|---|---:|---:|---:|
| Shop | 10,079 | 0 | 12,798 |
| Shop in sun | 11,161 | 0 | 13,500 |
| 40 m | 1,401 | 0 | 1,574 |
| 90 m | 346 | 0 | 417 |
| 150 m | 118 | 0 | 169 |
| 40 m in sun | 1,491 | 0 | 1,733 |
| 90 m in sun | 395 | 0 | 446 |

At 150 m look for the roof load and broad colour, especially the darker
green on the left. The test can detect a change much smaller than a player
can recognise. It does not establish team recognition or visual acceptance.

A separate fixed close camera forced levels 0, 1, 2 and 0, then restored
automatic selection. Against level 0 the revised middle and far views
changed 3.35% and 11.68% of the frame. Repeating level 0 changed 0.0074%
on the revised cab and 0.0077% on the previous one. The command acts on
the whole scene. Actual transitions while driving still need a live test.

### Does the paint still vary when luggage is out of the sample?

The bonnet check samples ahead of each windscreen, 1.90 m along the
vehicle's own forward direction and 1.44 m above its origin. The square
has a projected half-width of 16 cm. It shrinks from 42 pixels across on
the nearest bonnet at the shop to four pixels across at 150 m. The table
gives rounded mean RGB on a 0–255 scale. These are screen samples including
the effect of the light and surroundings.

| View | Green | Ochre | Sand |
|---|---|---|---|
| Shop | 152, 161, 119 | 168, 161, 113 | 206, 197, 160 |
| Shop in sun | 157, 160, 111 | 176, 160, 105 | 213, 198, 153 |
| 40 m | 138, 149, 103 | 158, 147, 96 | 197, 186, 141 |
| 90 m | 130, 140, 95 | 146, 134, 85 | 183, 170, 122 |
| 150 m | 128, 136, 92 | 136, 123, 75 | 183, 170, 122 |
| 40 m in sun | 155, 158, 103 | 177, 158, 96 | 212, 195, 143 |
| 90 m in sun | 155, 156, 100 | 177, 155, 92 | 210, 191, 136 |

Against the matching three ochre examples the centre stays within one
level in each channel. The left bonnet shifts towards green and the right
is lighter in all three channels at every height. At 90 m in cloud the
green and ochre bonnets have very similar brightness. For a reusable
model, vary something visible on the roof as well as the pigment. The
same principle favours different roof features and entrances on a street.

## Timing on 14 December

The uncapped runs used the same three parked vehicles, finishes and
overcast light with no screenshots. Control went first. Each run cycles
three times through the front quarter and the two game cameras, with four
frame markers over six seconds for each measurement. The table gives
the three samples in order and the change in median frame time.

| View | Previous fps | Revised fps | Previous median fps | Revised median fps | Change in ms |
|---|---|---|---:|---:|---:|
| Front quarter | 67.50, 66.90, 66.62 | 67.60, 66.80, 66.67 | 66.90 | 66.80 | +0.02 |
| 40 m | 73.37, 72.35, 73.04 | 73.04, 73.28, 72.44 | 73.04 | 73.04 | 0.00 |
| 90 m | 65.72, 67.22, 67.40 | 66.14, 66.47, 65.66 | 67.22 | 66.14 | +0.24 |

The ranges overlap at each camera. Peak process memory was 6,473 MiB
and 6,537 MiB respectively. This small comparison cannot isolate the
GPU cost of the extra geometry and material, or explain the 90 m dip.
Repeat in reverse order and profile the cooked build with several moving
groups before scaling up.

## Still open

The empty cab, sharp bonnet transitions, stiff wipers, door handles and
regular tread remain conspicuous at eye level. The frontal fittings share
the same ageing pattern across all three copies. The existing main paint
varies per vehicle. Check the shadows under the tyres, the mirror highlights
in motion and the two warmer finishes in low sun with Luke. Verify identity
on save, return and damage with Claude before moving any work into the
live roster. The old infantry poses remain diagnostic evidence pending
the [new design review](INFANTRY.md).

## Rebuild privately

Start with [the verified parked lineup](FLEET.md#rebuild-privately).
Create the three independent copies once. Keep the trial projects,
materials, models, captures, camera files and logs under
`Saved/Court/Field/Nose`. The control keeps the earlier model, Trim
imports the new exterior and Identical reuses the verified Trim files.
Run one Unreal job at a time on this machine with the editor closed.
The two short import logs flag the deprecated editor subsystem constructor
on UE 5.8. The mesh checks completed. Use the supported subsystem getter
when refreshing the import tools for a new build.

```powershell
python tools/art/court/nose_project.py Control --create --full
python tools/art/court/nose_project.py Trim --create --full
python tools/art/court/nose_identical.py --create --full
& 'D:/Contention/tools/blender-5.3.0-windows-x64/blender.exe' --background --factory-startup --disable-autoexec -t 5 --python-exit-code 2 --python tools/art/court/nose_export.py
.\tools\art\court\nose.ps1 -Mode Control
.\tools\art\court\nose.ps1 -Mode Trim
.\tools\art\court\nose_identical.ps1
python tools/art/court/nose_check.py
.\tools\art\court\nose_perf.ps1 -Mode Control
.\tools\art\court\nose_perf.ps1 -Mode Trim
python tools/art/court/nose_perf.py
python -m unittest discover -s tools/art/court
```

`Build/trim.json` signs the source and export files. Each `model.json`
records the imported package hashes. `review.json` records hashes for the
60 stills, sample values and counts. To refresh the local page, use
[the current publishing and browser checks](RIM.md#rebuild-privately).
