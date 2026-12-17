# Fire in the wreck · Brodek Vale · 16 Dec 2026

Open the private `Saved/Art/index.html` gallery. Choose **Latest → Watch
burnout**. In the [current player](DRIFT.md), select **Old smoke**
for this study. Play the spill once at 150 m, then press **Fire** and
change to **Old fire**. Check the shape at 40 m, especially
where steel hides a flame or the wet road catches its light. **After**
shows the cooled surface. No HUD appears in either take.

Both are accelerated staging studies with the same already burnt shell,
lighting bases, camera and ten-second timeline. The [previous study](RUNOFF.md)
uses cutouts of the same flame at several scales. The revised shot samples
moving volumes at two openings and along the spill. The specular return
uses the same changing road volume. The firelight and guide audio respond
to the new pulse. The upper smoke, glints, measured road, persistent
stain and cooling times still follow the earlier study.

The new silhouette is smaller and less regular. In some frames the road
fire separates into bright islands. Check for flicker, bright backgrounds,
oblique visibility and convincing contact in motion. The small opening
still shares a volume with the large one, with a different scale, phase
and turn. Two fixed views cannot prove that the illusion holds from behind.
No change to damage decisions, fuel behaviour, smoke visibility or hazards.

## What changed in the pictures

The two 1080p spill films were decoded at each height. The fixed crop
around the main flame is (x, y, width, height) = (966, 402, 90, 106) at
40 m or (961, 496, 32, 34) at 150 m. Count pixels with R > 207, G > 87,
G − B > 22 and R − B > 68 in decoded 8-bit RGB. For frames 0–63 compare
the mask with the one eight frames later (0.3125 s), dividing intersection
by union. These are medians. The selected patch stayed lit in every
sample. The change in light and area also affects the overlap.

| Camera | Earlier pixels | Revised pixels | Earlier overlap | Revised overlap |
| --- | ---: | ---: | ---: | ---: |
| 40 m | 2,702.5 | 1,670.5 | 0.683 | 0.503 |
| 150 m | 339 | 204 | 0.710 | 0.493 |

The check guards against a return to a stationary shape or a missing
flame. Whether it looks natural is still open.

## Trial inputs for Unreal

This is an optional presentation trial on the one Vale wreck. Keep the
existing materials available for the control. Use only a game-authorised
fire or a forced staging event. A road spill also needs its own state.
Compare the records against [fire_volume.json](fire_volume.json) and
[fire_ranges.json](fire_ranges.json) before trying the private inputs
under `Saved/Court/Organic/Volume`.

| Source | Dimensions | Contents |
| --- | --- | --- |
| `Kit/crown.png` | 3584 × 3072 | 64 frames of 56 × 48 × 64, local spacing 0.068 m |
| `Kit/skirt.png` | 3584 × 1920 | 64 frames of 56 × 48 × 40, local spacing 0.052 m |
| `Ranges/limits.png` | 64 × 104 | RGBA8 bounds, one texel per frame and height layer |

The first two images contain a single linear R8 art field per voxel.
Each packs eight by eight frames in row order, top left first. Within
each frame the Z planes form an eight-column grid, lowest plane first.
Within a plane move right for +X and down for +Y. The source is at
(0, −0.31, 0) in the local gas domain. Centre the plane in X and Y,
add 0.31 m to local Y, then apply the placement. The first layer centre
is half a step above the base. The loop lasts 2.5 seconds at 25.6 fps.
Avoid sRGB, lossy compression, resizing and filtering across cell
boundaries. At full resolution the two R8 fields total 17,891,328 bytes
before any mipmaps. Measure actual engine residency.

In the [staging code](fire_study.py), local +X turns counterclockwise
about +Z in art metres. The first opening uses the first source in
the Runoff scene record, lowered 0.22 m, scaled by 1.22 and turned
0.313 radians. The second lowers its source by 0.16 m, uses scale
0.65, turn 0.853 and a 29-frame offset. Both stretch only their height
by a further 1.28. The road uses (503.01, 583.12, 11.945), scale 1.07,
turn 1.18 and height stretch 1.04. The bed is gated by the wetting
time and coverage from Runoff. Do not reuse those road coordinates
for another placement.

[The ray integrator](fire_rays.py) is the reference for colour response,
density taper, ignition and depth. It samples each horizontal layer
bilinearly within its own plane. Shorten the last visible segment at
opaque depth. Compute alpha as one minus exp(−extinction × path length
in layer thicknesses) and composite premultiplied light from back to
front. The mirrored path starts at the wet surface and traverses the
stack in reverse. It has no secondary scene occlusion. The staging
method assumes a raised camera. A near-horizontal view needs a different
sampling direction.

### Empty space and cost

Use point loads on `limits.png`, with byte values preserved. Column is
the phase. Rows 0–63 cover crown Z and 64–103 cover skirt Z. RG and BA
give inclusive minima and exclusive ends in X,Y for the integer lower
corner of a bilinear gather. Four zeroes indicate an empty layer.
Filtering across additional phases or planes requires the union of their
bounds. Glow or noise added outside nonzero cells would invalidate this
optimisation. The study keeps every depth layer and uses only one phase
at a time. Coarser depth steps broke the edges in the far view.

| Camera | Unbounded samples | Mean with limits | Peak with limits |
| --- | ---: | ---: | ---: |
| 40 m | 1,411,533 | 681,469.42 | 776,235 |
| 150 m | 171,629 | 82,396.09 | 93,944 |

These are counts of bilinear volume samples per frame for a single
staged fire, after framing and opaque depth clipping. The check fixes the
spill state at 3.18 s and both powers at one while sweeping 64 phases
including the second opening's offset. It includes the reflected rays.
All four passes matched their unrestricted floating point outputs exactly.
This excludes the cost of checking the limits, lighting, the decal and
the upper smoke. No GPU speedup or battle budget has been established.

## Rebuild and verify

Use Blender 5.3 with OpenVDB, Python 3.12+ with NumPy and Pillow, and
FFmpeg with ffprobe. Use the private [Runoff inputs](RUNOFF.md#reproduce)
including both scene bases and the selected Runoff review media. From
the branch root set `CONTENTION_COURT` to the private Court directory.

```powershell
$code = 'tools/art/court'
$root = Join-Path $env:CONTENTION_COURT 'Organic/Volume'
$ff = (Get-Command ffmpeg -CommandType Application -ErrorAction Stop).Source
python -B -m unittest discover -s $code -p test_fire_volume.py
python -B "$code/fire_volume.py" verify $root
python -B "$code/fire_ranges.py" verify $root
foreach ($h in 40,150) {
    python -B "$code/fire_check.py" $root $h
    if ($LASTEXITCODE) { throw 'Check volume bounds' }
}
python -B "$code/fire_review.py" verify $root $ff
```

For a fresh study use the same variables with a separate private tree
and no existing Volume folder. The solves may differ across machines.
Inspect new fields and review their records before selecting changed
pins. Subsequent stages stop if the selected inputs differ.

```powershell
if (Test-Path -LiteralPath $root) { throw 'Use fresh output' }
New-Item -Path $root -ItemType Directory
$blender = (Get-Command blender -CommandType Application -ErrorAction Stop).Source
$batch = @('-b','-t','8','--factory-startup','--disable-autoexec','--python-exit-code','1','-P')
foreach ($kind in 'crown','skirt') {
    & $blender @batch "$code/fire_flow.py" -- $root $kind
    if ($LASTEXITCODE) { throw 'Motion bake failed' }
}
& $blender @batch "$code/fire_volume.py" -- bake $root
if ($LASTEXITCODE) { throw 'Volume bake failed' }
python -B "$code/fire_ranges.py" bake $root
if ($LASTEXITCODE) { throw 'Check volume pins' }
foreach ($h in 40,150) {
    foreach ($take in 'dry','spill') {
        python -B "$code/fire_study.py" encode $root $h $take $ff
        if ($LASTEXITCODE) { throw 'Film encode failed' }
    }
}
python -B "$code/fire_review.py" cover $root $ff
if ($LASTEXITCODE) { throw 'Cover failed' }
python -B "$code/fire_review.py" verify $root $ff
```

Verify writes a private candidate. Publishing takes the same arguments
with `publish` in place of `verify`, requires the canonical root and
[the selected record](fire_review.json), and checks both releases again
in a fresh process. Refresh the #971 gallery under its own account. With
Playwright and Edge, run `node tools/art/court/check_runoff_gallery.cjs`
followed by the absolute master index path and `--require-volume` to
exercise the comparison. No generated media belongs in Git.
