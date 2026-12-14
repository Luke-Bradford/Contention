# Moving infantry in Battle

Open **Saved/Art/index.html → Infantry → Moving infantry**. The film
contains four seconds of the running private slice. Choose ADC or EDP
for the side view or use a 40 m or 90 m camera. The six cameras start
at different simulation times. Pause on any step and change **Overcast**,
**Low sun** or **Team colour**. The time stays put when the light or
overlay changes. Switching to another camera starts that view at its
own beginning. Step back or forward with the minus and plus buttons.
**EDP → Foot plant** stops at the instant the boot sinks. The page
numbers frames from one. Frame 65 corresponds to burst index 64.

**Follow** at a game height puts a small frame around a moving person
and magnifies that area in the top right. It uses the same decoded
video and displays the original capture alongside the detail. The
native full-screen player shows the original video alone. The four
cameras each follow a single person in view. Each camera starts at a
different time and position, so do not infer the same roster ID at
both heights.

## Which assets were actually moving

The running project uses the b012d28 code after #861. That code also
shipped with #862 on d82ba7f. Having the code did not establish which
animation packages were present. The private crossing project had
17 clips per variant. The installed set has 21, adding crouch walk,
dive and left and right turns. All eight skeleton assets match. To
isolate the change, [the independent Steps project](step_project.py)
copies the checked Bracken trial and replaces only the 168 animation
packages with installed copies. The map, road, vegetation, clothing,
character meshes, kit and renderer stay fixed.

[The pose export](step_export.py) read ten sequences from each of
eight character variants, including walking and running. A previous
export supplied comparison samples for role zero on both teams.
Animation files changed on disk, but their recorded walk and run
transforms match exactly across all 45 frames each, including
translation, rotation and scale. The kneeling pose changed. Treat
the 24 crossing clips as evidence for the recorded movement. They do
not cover turning, diving or crouching.

The movement trial uses [the Cuff models](CUFF.md) for the two
role-zero bodies through [the wardrobe import](wardrobe_import.py).
The staged [Bend models](BEND.md) are separate. Do not apply the
Bend boot measurements to a Cuff screenshot. Both sets predate Luke's
decision to replace the figures. These comparisons check existing
models and supply constraints for the next body.

## Boot heights

[The Blender readback](step_soles.py) checks each boot and exports
the vertex weights and original coordinates at the three detail levels.
The earlier models have separate sole and upper components. The fitted
boots use the authored vertex lists. [The offline replay](step_contact.py)
applies the recorded joint transforms and takes the lower boot vertex
at each frame. The table gives the lowest point over a clip in cm,
relative to the actor origin on the nearest mesh, using the installed
poses. Negative numbers are below that origin.

| Model | Walk | Run | Idle | Kneel | Crouch walk | Left turn | Right turn |
|---|---:|---:|---:|---:|---:|---:|---:|
| ADC moving | −7.99 | −8.33 | −4.75 | −8.83 | −6.45 | −7.39 | −8.57 |
| ADC fitted | −3.14 | −2.48 | −2.22 | −4.89 | −2.52 | −3.36 | −3.89 |
| EDP moving | −8.20 | −8.47 | −4.48 | −9.63 | −6.61 | −7.50 | −8.78 |
| EDP fitted | −3.25 | −2.25 | −1.94 | −5.74 | −2.74 | −3.04 | −3.97 |

For EDP walking on the near mesh, the lowest point in each frame
ranges from −8.20 to −3.35 cm on the moving model and −3.25 to
−0.76 cm on the fitted model. The deepest sample moves from pose
index 30 to 20. Raising the entire actor by the largest offset would
leave a gap at other steps. The recorded pose index and the Battle
video frame index are different clocks. Actual penetration depends
on actor placement, current animation blend and the local ground.
Measure those in Battle with Claude before changing actor height.


## Lighting and legibility

The six camera and time pairs in [the shot list](bracken_views.json)
cover the two road crossings under the [two Battle light rigs](daylight.json).
For each camera [the launcher](squad_light.ps1) preserves the fixed step,
normal order at tick 72, roster and HUD settings. Each clip has 120
consecutive 1920 × 1080 frames at 30 Hz. [Verification](squad_light.py)
checks camera metadata at both ends, ordered frame logging, input hashes,
the tick 1200 simulation hash and the nearest reference time. All 24
recordings have distinct capture IDs and video hashes. Reuse the six
overcast captures from [Bracken](BRACKEN.md) as the unmarked baseline.
On the two close sun views at frame index 60, toggling the team overlay
changed 36 and 62 pixels by more than 22 in a 590 × 540 central sample.

[The game-height check](squad_read.py) uses two frames at the same
instant. It samples every fifth frame plus the last, giving 25 samples
per camera and light. It starts from a known centre at index 60 and
follows the local change in team colour outwards through the take.
ADC measures the increase in blue minus red. EDP measures red minus
blue. The tracked centres from the two skies differ by at most four
source pixels on either axis. The page interpolates their average to
move the inset without touching the game camera.

| Camera | Light | Typical pixels | Colour shift | Smallest brightness gap | Samples below 10 |
|---|---|---:|---:|---:|---:|
| ADC 40 m | Sun | 618 | 20 | 56.2 | 0 |
| ADC 40 m | Overcast | 546 | 19 | 13.5 | 0 |
| EDP 40 m | Sun | 237 | 16 | 29.2 | 0 |
| EDP 40 m | Overcast | 383 | 16 | 18.0 | 0 |
| ADC 90 m | Sun | 231 | 40 | 48.1 | 0 |
| ADC 90 m | Overcast | 226 | 36 | 23.0 | 0 |
| EDP 90 m | Sun | 145 | 20 | 0.5 | 18 |
| EDP 90 m | Overcast | 182 | 26 | 1.9 | 7 |

Typical pixels is the median number shifting by more than 11 levels
in the expected direction. Colour shift is the median of the frame
medians on those pixels. The brightness gap is the absolute difference
between the median unmarked luma on those pixels and the unmarked
outer edge of a 72 pixel square at 40 m or 36 pixel square at 90 m.
The outer edge can include a shadow or a change of surface. All values
are display levels. The threshold of ten is descriptive. It does not
predict recognition, and the marked area excludes parts of the body.
Look at **EDP 90 m → Low sun → Follow** near 0.67 seconds, frame 21.
Compare with team colour enabled. The next body should retain a
distinct upper silhouette and two readable areas of light and dark
cloth on the road in both skies. Test groups with Luke before scaling up.

## Comparing outfits on the road

In **Infantry → Road crossing → Compare**, select **ADC landing** and
**Enlarge**, then **ADC stride**. These are frames at indices 60 and
68 from two overcast runs with the installed animation set. The road
and camera stay fixed. The original uses the Cuff outfit. The revision
uses the existing fitted Bend outfit on role zero. The knee, trousers
and kit also change. In the first view, the curved toe becomes shorter
and the sole thicker. In the second, the foot on the road still loses
some of its outline. These two images do not establish a contact fix.

The [paired captures](step_check.py) also test changing just the
animations. In the foreground ADC boot rectangle, that changes three
pixels at index 60 and two at 68 by more than 22 display levels in
any channel. The outfit swap changes 4,539 and 3,541 pixels there.
At EDP index 64 the same checks change one and zero pixels respectively
in the boot rectangle. The outfit swap changes 2,164 pixels elsewhere
in that frame. Only the two role-zero meshes were swapped. **Landing**
and **Planted** use [the separate comparison](CROSSING.md#foot-contact-on-the-original-road)
that keeps the outfit fixed and changes the surface.

## Identifying the foreground EDP model

The [colour diagnostic](step_role.py) reuses the private [Twill
materials](twill_probe.ush). The three EDP kits numbered 1, 2 and 3
have separate red, green and blue marks. Role zero keeps its own
material. The capture checks the same executable, roster, move, map,
tick 1200 hash, overcast lighting and the cameras at 62, 65 and 71 s.
The earlier diagnostic project has different ground materials. Its
close view shows a different leg pose at the same simulation time.
Use it to identify a model at that position, never as a subtraction
pair to measure a footprint. Keep the colour pass off the review page.

At 65 s the foreground pack, jacket and legs all identify EDP 2.
The marked areas contain 5,691, 6,165 and 8,832 green pixels. The
largest competing count is three. The 40 m sample also identifies
EDP 2 with 520 green pixels. The 90 m sample has no decisive colour.
Leave that role unknown. A shared role does not prove a shared ID.

[The source replay](step_source.py) uses the three supplied EDP
models at each of their three detail levels, with the installed
animation for each skeleton. On role 2 the nearest mesh reaches
−8.27 to −3.75 cm in Walk across 45 samples. The lowest point
reaches −8.43 and −8.71 cm on the two coarser meshes. The nearest
mesh reaches −8.64 cm in Run and −8.91 cm in Kneel. The role 1
and 2 source hashes agree with the earlier kit surveys. Role 3
was checked against its rig and filename only. We still need
the active mesh level, character transform, blended ankle and
local road height in the actual recorded step.

## Reproduce

Keep the shared editor free. Use the private [Bracken](BRACKEN.md)
project after its captures and the prepared [Twill](TWILL.md) Trace
project for the last two commands. The launcher rejects already recorded
takes. Pass a subset of cases and runs when resuming. The processing
commands can be rerun against retained files. The three additional
cases use separate runs for the side views, 40 m and 90 m. All outputs
stay under `Saved/Court/Field/Bracken` and `Saved/Art`.

```powershell
$art="tools/art/court"
$blender="D:/Contention/tools/blender-5.3.0-windows-x64/blender.exe"
.\tools\art\court\squad_light.ps1
python "$art/squad_light.py"
python "$art/squad_read.py"
python "$art/squad_gallery.py"
python "$art/step_project.py" --create --full
& $blender --background --factory-startup --disable-autoexec --python-exit-code 1 -t 4 --python "$art/step_soles.py"
.\tools\art\court\step_export.ps1
python "$art/step_contact.py"
.\tools\art\court\step_motion.ps1
python "$art/step_fitted.py" --create --full
.\tools\art\court\step_bind.ps1
.\tools\art\court\step_fitted.ps1
python "$art/step_check.py"
python "$art/step_gallery.py"
& $blender --background --factory-startup --disable-autoexec --python-exit-code 1 -t 4 --python "$art/step_source.py"
.\tools\art\court\step_trace.ps1
python "$art/step_role.py"
```

Create the two trial directories once. Re-use the existing directories
with the creation flags omitted. The animation and mesh trials measure
only the two close overcast views. Their results should not be extended
to the other 22 lighting and camera combinations without a capture.
