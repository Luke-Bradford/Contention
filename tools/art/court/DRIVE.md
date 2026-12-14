# ADC transport moving in Battle

Open **Saved/Art/index.html → Vehicles → On the move** in the main
checkout. The [current vehicle](CARRIER.md) adds a **Rear** take with the
spare and matching fleet number. The measurements below describe
the earlier cab. Press play or scrub through the clip. **Side** shows the
entire crossing, **Approach** shows the vehicle coming towards the
camera, and **40 m** shows the game view. Changing study or pressing
Escape stops playback. **Light transport → Compare** holds the camera
still on the starting unit. **Transport at height → Compare → Enlarge**
magnifies the original game pixels in both pictures.

The [current captures](DRIVER.md) use the same cameras and orders
with [revised paint](ENAMEL.md) and a seated driver. The measurements below describe the
first moving trial. Keep the signed files for the comparison.

## What is in the game

The game spawns the transport on the starting field in these private
copies of Battle. The [previous study](RIM.md) placed three static
display models at the village shop. Those parked actors are absent
from this test. The new clips show the same player-controlled unit
moving on the field in three separate runs.

The [import](drive_import.py) uses the [original cab work](MOTOR.md),
[front trim](NOSE.md), [wheels](RIM.md) and the sage finish with a
bare roof from [the parked group](FLEET.md). That finish is baked
into the choice of material for this one type in this private copy.
The renderer creates its normal dynamic material instances. The road
dirt and finish follow the body. The blue square is the existing door
mark. The shared project, roster, player controls and simulation are
unchanged. Live choice by persistent ID, luggage attachment, save and
rejoin, damage and wider deployment remain open.

The [project checks](drive_project.py) verify both copies against the
same signed source and replace the parked level in both with the
clean private Tilebed level. The original vehicle body has the same
SHA-256 digest as the installed package. The two copies have identical
level, scenario, data, lighting, executable and material packages.
Only `Content/Units/Vehicles/SM_adc_ltv_Hull.uasset` differs. The
[readback](drive_check.py) checks all original attachment transforms,
slots and mesh levels, including three sections and five UV channels
at 49,040, 18,872 and 5,304 triangles. The older body had one section.
Both imports used the same UE 5.8 commandlet. Its legacy subsystem
fallback reports a deprecation warning.

## Matched stills

The [12 cameras](drive_views.json) include nine close angles and three
game heights. One close view uses low sun. The [launcher](drive.ps1)
runs at 1920 × 1080 with scalability 2, 100% screen percentage, fixed
30 Hz game time, no motion blur, no texture streaming and no fog of war.
The slice uses seed 1 and data hash `b497d74c34d627d5`. Both copies
use build `a2710efc-ab6a-41fc-83ee-2d8cb71a9edb` from the 861 worktree
at `ee5b77a30fc714a4ca6ebc7bde7d95b65ac96b26`. The log reports a
missing crown fade material. Tree crowns remain solid. They do not
cover the vehicle.

At least one channel must differ by more than 22 out of 255 to count
a changed pixel. At the front quarter 355,475 pixels changed. At the
wheel 1,022,151 changed. The game samples compare a rectangle covering
the vehicle and shadow, x 825–1139 and y 380–649, to the rest of the frame.

| Height | Inside the vehicle region | Outside |
|---|---:|---:|
| 40 m | 3,922 | 0 |
| 90 m | 962 | 0 |
| 150 m | 373 | 0 |

## Motion

Each [motion run](drive_motion.ps1) selects the same starting unit,
issues one normal move from the nominal location (264, 100) towards
(264, 108) and clears the selection. The game accepted the command on
tick 301 in all three takes. These are the requested coordinates. The
actual path and stopping point belong to the game. The camera stays
fixed. The [footage check](drive_motion.py) verifies the order, hashes
all source images, checks the consecutive frame numbers against the
game log, and checks the camera again after the stop.

Each silent H.264 clip preserves all 144 full-size frames in order at
30 fps for 4.8 seconds. No interpolation or camera warping. The first frame,
frame 85 and the final encoded frame are compared against the source.
The clips use game time. Rendering and saving every PNG slows down the
capture. The wall-clock frame rate during capture cannot establish play
performance.

### Do the wheels follow the cab?

A separate [60 Hz side run](drive_roll.ps1) repeated the same command
on the same tick and captured 288 consecutive frames. Only the 30 Hz
take appears on the page. The [image analysis](drive_track.py) tracks
the blue door mark and looks for the eight openings around each wheel
in an elliptical band. It measures their angle relative to the first
frame. Each wheel contributes in proportion to the square of its
contrast at the frequency of the openings. The method combines both
axles. It assumes less than half the 45° spacing between successive
frames. The check uses no distance parameter or speed from the game.

| Game sampling | Door travel in pixels | Apparent rotation | Largest step | Correlation |
|---|---:|---:|---:|---:|
| 30 Hz | 957.19 | 785.2° | 17.70° | 0.986 |
| 60 Hz | 957.17 | 787.45° | 15.86° | 0.986 |

Correlation compares changes in door position and wheel angle over
overlapping 0.133 s intervals, including the start and stop. Both
runs give about 2.18 turns. Repeating the measurement after subtracting
one, two and three levels of contrast before weighting gave
785.56–786.32° and 787.41–787.44° respectively. The eightfold pattern
can produce an error of a whole 45° step if the tracker loses a rim.
A harsher cut of four levels on the 30 Hz take gave 741.7°. At 60 Hz
the final third of a second still showed 2.45° of apparent movement.
A changing view of the wheel, grass and shading can all affect the fit.

This shows the visible roll follows the motion. It cannot establish
whether the wheel ever slides. The requested eight metres are not a
measurement of the driven distance. Check travel, the active mesh level,
animated normals and tyre contact through a turn with Claude. The
front wheels still appear straight when the vehicle changes heading.

## Review

The cabin is empty. The paint is soft, some door edges are sharp and
the low sun leaves the shaded door very dark. The blue deployment
line is visible behind the vehicle. The starting area needs more ground
detail. Review **Approach** at the stop and the group of parked finishes
at 90 m with Luke. Keep the shared assets unchanged until acceptance.

## Rebuild privately

The retained inputs are the [wheel project](RIM.md#rebuild-privately),
the original Daylight asset, the Tilebed level and the 48-file runtime
under `Saved/Court/Field/Drive/Runtime861`. Keep the matching engine
build and close the editor. The commands below run from the repository
root. Only create and import the two copies when building them for the
first time. They are already staged here. Use `drive_project.py Current
--full` and the same command for Original to check existing projects.

```powershell
foreach ($mode in "Current","Original") {
    python tools/art/court/drive_project.py $mode --create
    .\tools\art\court\drive_stage.ps1 -Mode $mode
}
.\tools\art\court\drive.ps1 -Mode Current
.\tools\art\court\drive.ps1 -Mode Original
python tools/art/court/drive_check.py
foreach ($angle in "Side","Front","Game") {
    .\tools\art\court\drive_motion.ps1 -Mode Current -View $angle
}
.\tools\art\court\drive_roll.ps1 -Mode Current
python tools/art/court/drive_track.py
python tools/art/court/drive_motion.py
python tools/art/court/drive_gallery.py
python -m unittest discover -s tools/art/court
node Saved/Art/checkDrive.cjs
node Saved/Art/checkRim.cjs
```

The optional first [movement probe](drive_probe.ps1) makes 17 stills.
It does not supply the final clips. The signing steps write
`Stills/review.json`, `Rotation/review.json` and `review.json` under
`Saved/Court/Field/Drive`. The [gallery update](drive_gallery.py)
checks the records, signs the MP4 names with SHA-256 and refreshes
the single HTML page. Rebuild the media with the existing
`imageio_ffmpeg` installation. The local Edge checks exercise all three
clips and the still comparisons on desktop, tablet and phone layouts.
