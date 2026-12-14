# Infantry on two stretches of road

Use **Saved/Art/index.html → Infantry → Moving infantry**. Each silent
clip shows four seconds of live Battle. Scrub the ADC and EDP side views
to check the gait. The 40 and 90 m clips show a wider part of the
movement, timed for the groups. They start at different times. The
[lighting controls](STEPS.md) show natural cloth or team colour in
two skies. All versions keep the revised [two EDP packs](SATCHEL.md) and the [individual assignments](WASH.md). These
are the existing bodies. The [new figures](INFANTRY.md) await Luke's
review.

The current clips use the [woodland and dry grass](BRACKEN.md). The
measurements below isolate the road on the earlier ground cover.
Use the Bracken instructions to update the page after a new road bake.

## Variation on the same road

**Road crossing → Compare** keeps the sky, exposure, camera, order and
time fixed. South has a broad dark repair and patches beside the
centre paint. North has a long thinner strip and a cut across the lane.
The road follows the mapped line. Each 12 × 48 m panel includes its
verges and fades back into the existing terrain. The centres are at
simulation y 60 m and 875 m.

The [bake](crossing_bake.py) keys independent noise and crack patterns
by map, road and location using the [building seed](variation.py).
The large repairs have explicit footprints. Smaller branches, broken
paint edges, drying marks, aggregate and edge loss vary along them.
Changing one stream leaves the others fixed. Like the [house
finishes](WASH.md), placement determines appearance. The material
samples the existing asphalt grain and one 2048 × 4096 packed mask.
It changes base colour and roughness and preserves the existing
surface normal and geometry. The whole ground material pays for
the extra texture samples even outside the two sections. Check the
cooked cost and streaming with Claude before expanding it.

The 40 and 90 m comparisons changed 46,646 to 175,176 pixels by more
than 22 levels in at least one channel. Outside the broad road band
the same check found zero to two changed pixels per view. The band
extends 410 pixels either side of centre horizontally at the southern
site and 294 vertically at the northern one. The separate off-road
camera changed 169 pixels in overcast light and 189 in low sun across
the full frame. This allows for small rendering differences between
runs. The low sun still washes out the southern verge. The red or
blue deployment line is visible, distant ground cover looks angular
and some grass still comes through the shoulder.

## How much colour reaches the squad

In **Team colours → Compare**, choose **Enlarge** to centre one person
in both frames. Team cloth and the small coloured fabric markers stay
in view when the optional overlay is off. The close camera had very
little response to the switch. The comparison uses the two play
heights where the difference is visible.

| Camera | Pixel centre | Pixels shifted | Median shift |
|---|---|---:|---:|
| ADC 40 m | 769, 532 | 539 | 19 |
| EDP 40 m | 823, 498 | 405 | 17 |
| ADC 90 m | 818, 543 | 248 | 32.5 |
| EDP 90 m | 960, 574 | 160 | 26 |

Count shifts above 11 in blue minus red for ADC and red minus blue for
EDP. Use a 72 pixel square at 40 m and 36 pixels at 90 m. The median
covers just the shifted pixels. This checks direction and visibility
of the overlay in these shots. Luke still needs to judge recognition
during play, particularly on dark ground.

## Reproduce the trial

Use the retained private #862 build from [Satchel](SATCHEL.md) with
the matching UE 5.8 editor. Keep the editor free. From the main checkout
run the following on a clean new trial. Existing trials can start at
the checks. The base pass uses the Satchel project. The private copy
changes only M_Terrain and adds T_Crossing.

```powershell
.\tools\art\court\crossing.ps1 -Mode Base -Runs Cloud,Sun
python tools/art/court/crossing_project.py --create
python tools/art/court/crossing_bake.py
.\tools\art\court\crossing_stage.ps1
.\tools\art\court\crossing.ps1 -Mode Tar -Runs Cloud,Sun,Tint
.\tools\art\court\crossing_motion.ps1
python tools/art/court/crossing_check.py
python tools/art/court/crossing_motion.py
python tools/art/court/crossing_gallery.py
```

For a mask-only update run the bake again and use
`crossing_refresh.ps1` in place of the initial stage. Recapture the
Tar views and movies. The refresh checks the old material and texture
before replacing the mask. Keep captures and reports private in
`Saved/Court/Field/Crossing`.

The five still runs and three movie runs use the slice, overcast or
low sun, 1920 × 1080, scalability 2, 100% resolution, no texture
streaming, fixed 30 Hz, fog off and a hidden HUD. ADC gets a normal
movement order accepted on tick 72. EDP follows the existing behaviour.
The checks require the saved roster, the tick 1200 hash
`f4dcdd4d6402e4d6`, a fixed camera through each burst and 120
consecutive frames per movie. The clip poster is frame 60 of its own
burst. The camera settles earlier in a burst than a still, and limb
poses can differ between the runs. The encoder checks all frame counts,
size and timing and compares three decoded frames to source. The
capture rate includes image writes and cannot establish gameplay cost.


## Foot contact on the original road

**Road crossing → Compare → Landing → Enlarge** centres the EDP lead
boot at 2.00 s. Select **Planted** to see the same foot four frames
later. The two views use full frames from separate 30 Hz bursts.
The shoe is visible in frame 60, sinks almost entirely below the road
in frames 62–64 and starts to return in 65. It happens with the
original surface and with the new finish. The terrain normal, geometry
and animation files were unchanged. Compare the actor height, ankle
pose and locally rendered ground with Claude before choosing a fix.
The [earlier walk measurement](BEND.md) used a different mesh.
[The current comparison](STEPS.md#boot-heights) checks both boot
models against the actor origin. It cannot establish terrain penetration.

To reproduce the two extra comparisons with the original material,
run the following after recording the movies.

```powershell
.\tools\art\court\crossing_contact.ps1
python tools/art/court/crossing_contact.py
python tools/art/court/crossing_gallery.py
```

The additional launch uses the same two bursts as the close movie run
on the original Satchel copy. The checks match both cameras, ordered
frames, daylight, movement, roster and a patch of the lead figure's
uniform. Source files for each view are recorded in the two Boots
folders under `Original` and `Movement`. The names in `takes.json`
point into each project's `Saved/Capture` directory.


## Page checks

The single-page viewer keeps the six movement views in four
lighting and team colour combinations, plus three transport clips. On narrow screens, after a change under a picture
the viewer brings the top of the comparison below the navigation if
it was scrolled out of view. A passive refresh leaves the scroll
position alone. Edge checks at 320, 390, 768 and 1366 pixels covered
playback progress, seeking, stopping on Escape, the overlay zoom,
the original and revised road and both foot positions. The browser
can cancel a local media range request during a seek or source
change. The checks listen separately for playback errors and require
the requested frame to load.
