# When the tread hits the road · Brodek Vale · 16 December 2026

Open **Latest** on the private `Saved/Art/index.html` gallery. Choose
**Tread landing**. At the first pavement contact use **Earlier** and
**Revised**. Try **150 m**.
The frame comes from the final movie. No player or movie loads for
this comparison. **Compare vehicle damage** opens the stills. Use
**Replay → At landing** for the same instant with the option of slow
playback. **At impact** returns to the earlier flash. Changing version
or height while paused keeps that time. Both links back lead to Latest.

These are Blender staging views of one fictional vehicle. Both films
use the same three seconds, camera, motion of the two loose lengths and
stereo guide as [the previous cut](AFTERMATH.md). **Parked** and
**Burnt out** are separate stills. The longer exchange remains a
different study. No live playtest or performance result is implied.

## What changes

* At 40 m the previous cloud hid the landing. The new one separates
  the two sources and leaves the hanging section, curling length and
  loose bodywork visible together. Small dust lifts follow the two
  landing cues. Three upper trim sections fold at different rates,
  rebound and stay bent. The damaged finish stays with the vehicle.
* At 150 m the dark upper patch and change of outline are stronger cues
  than the individual folds. The opposite side still hides the tread.
  In low sun from that side the mean absolute difference from parked
  rose from 4.30 to 5.73 on the same 78 × 78 pixel luma crop. That
  guards against stale stills. Whether a player can name the outcome
  from movement and appearance alone needs a blind battle check.
* Compared with the private Slepotice and Drslavice village photographs,
  the roofs are too even, scrub appears too regularly spaced and
  neighbouring gardens lack the varied planting of the real plots.
  The wide shot still gives away the staging scene.

## Private candidate

Keep earlier assets in place. The six new files in
`Saved/Court/Organic/Shear/Kit` match [the recorded hashes](shear_kit.json).

* `trim.json` holds 15 samples from frames 82 to 96 inclusive, 24 fps.
  Positions use metres in the original vehicle space, prior to export.
  The 24 indices refer to Blender's upper mesh, which has 17,254
  vertices before export. Preserve correspondence across vertex splits.
  Hold the first pose before the cue and the last pose after it.
* `paint.png` is linear RGB, 512 square. The channels control carbon,
  dust and chipped paint. Sample at `(0.5 + x/8, 0.5 - y/8)`.
  The shader also varies exposed paint with local height. The proof
  uses the float mask before quantisation to 8-bit channels.
* `wake.png`, `soot.png` and their `_far.png` versions contain optical
  depth in all four channels. Preserve alpha as data. Use linear
  sampling within the layer, without sRGB, premultiplication or
  filtering across ages. Each sheet is an 8 × 8 sequence at 24 fps.
  The near version packs sixteen 128 × 128 layers in four quadrants of
  a 256 square frame, RGBA in each. Decode with `4 * sample²`. The far
  version packs four bands into a 64 square frame. Decode with
  `8 * sample²`. The cuts are at 0, 2, 6, 10 and 16 steps of 0.45 m.
  Both occupy 16 × 16 m in plan. The peaks differ by at most 0.22% of
  the near maximum when comparing the integrated depths at each age.
  Each far sheet takes 1 MiB as plain RGBA8 before any mip levels.
  The two near sheets together take 32 MiB under the same assumptions.
* The film reconstructs the near layers with travelling fine detail.
  At 150 m it reconstructs up to sixteen slices from the four bands.
  It sorts intersecting clouds by world height, tests the moving depth
  pass, shades each cloud against its own density and projects a ground
  shadow. It does not calculate mutual light extinction between clouds.
  Landing dust locations and the moving wisp fit this shot. The engine
  needs the actual visible contacts and motion on other grades.

## Cost and loss of detail

[The bounds record](shear_budget.json) tests four horizontal planes per
cloud. Use the same half-open boxes and expansion as #988, in cue order,
then age, then RGBA band. Each box uses four unsigned bytes, for 2,048
bytes altogether. Retain filtering and directional sweep margins. The
study checks the two event origins and the corners of the stress layout
against all 64 ages. The synthetic load is 30 simultaneous instances at
6 m spacing centred on the vehicle. It counts overlapping projected area
after screen clipping, before occlusion. The savings compare the sum over
all ages against the same nonempty layers without cropping.

| Camera | Peak full area / screen | Peak cropped area / screen | Area saved over clip |
| --- | ---: | ---: | ---: |
| 40 m | 11.009 | 2.368 | 81.83% |
| 150 m | 1.415 | 0.245 | 85.62% |

To test a cheaper reconstruction, sample just one plane per band at both
heights. The following numbers compare the earlier render, the new film
and this cheaper alternative against the new render before adding vehicle
smoke. The metric is mean absolute channel difference on 8-bit RGB before
grading and encoding. Measure low foreground surfaces displaced by the
new tread relative to the original continuous exchange. Require their
depths in the previous and revised cuts to agree within 1 cm. Differences
include sampling and lighting. Smaller means closer to the clear view.

| Height and frame | Matched pixels | Earlier | Revised | Four planes |
| --- | ---: | ---: | ---: | ---: |
| 40 m, 96 | 1,237 | 89.14 | 19.82 | 30.10 |
| 40 m, 97 | 1,204 | 84.51 | 21.28 | 29.77 |
| 150 m, 96 | 118 | 85.83 | 15.07 | 18.37 |
| 150 m, 97 | 112 | 84.69 | 19.30 | 20.99 |

Try four planes at distance first. Compare the actual game camera in
motion, behind cover and on return after culling. Check the same battle
with this pass disabled and enabled, including the roof, road, fire and
sound together. Record CPU, GPU, overdraw, retained memory, spikes and
missed or repeated events. Keep simulation and visibility authoritative.
The [brief](../../../docs/art/claude-brief.md) asks Unreal for that evidence.

## Rebuild

Use the private prerequisites and PowerShell variables from
[VALE_TAKE.md](VALE_TAKE.md) and the completed [Aftermath](AFTERMATH.md)
release, including its working depth plates, guide, masks and review
folder. Keep the #988 version of the street support scripts. Start with
a fresh Shear folder. Blender outputs and Kit are create-only.

```powershell
$study = Join-Path $root 'Shear'
New-Item -ItemType Directory -Path $study -ErrorAction Stop
foreach ($h in 40,150) {
    & $blender @batch "$code/shear_stage.py" -- @deps "$study/moving$h" $h moving
    if ($LASTEXITCODE) { throw 'Motion failed' }
    & $blender @batch "$code/shear_stage.py" -- @deps "$study/finalstill$h" $h still
    if ($LASTEXITCODE) { throw 'Still failed' }
}
python -B "$code/shear_kit.py" $study $street bake
if ($LASTEXITCODE) { throw 'Kit failed' }
python -B "$code/shear_kit.py" $study $street verify
if ($LASTEXITCODE) { throw 'Kit changed' }
foreach ($h in 40,150) {
    foreach ($pass in 'stills','clip') {
        python -B "$code/shear_movie.py" $pass $study $street $h $ffmpeg
        if ($LASTEXITCODE) { throw 'Composition failed' }
    }
    python -B "$code/shear_budget.py" $h $study $street
    if ($LASTEXITCODE) { throw 'Camera check failed' }
}
python -B "$code/shear_budget.py" verify $study $street
if ($LASTEXITCODE) { throw 'Changed coverage' }
python -B "$code/shear_review.py" verify $study $street $fire $ffmpeg
if ($LASTEXITCODE) { throw 'Review failed' }
```

Compare the generated candidate with `shear_review.json`. A release
requires the matching gallery and both source records. Run the last
command with `publish` instead of `verify`, then refresh #971. Run
`node tools/art/court/check_aftermath_gallery.cjs <absolute-index-path> --require-shear`
and the existing exchange and gallery checks from the main page.
The publisher checks media again from the write-once review folder
in an isolated Python process before replacing the player.
