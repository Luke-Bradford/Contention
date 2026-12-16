# Wreck fire · Brodek Vale · 16 Dec 2026

Open **Latest → Compare wreck fire** on the private `Saved/Art/index.html`
gallery (#971). The revised look loads first. **Play previous then revised**
shows both five-second clips. At 40 m, pause at 2.3 s and change treatment
to see the fire roots. Switch to dusk to check light on steel. At 150 m,
follow the plume back to its source. Both gallery returns go to Latest.

## What this checks

Both takes use the same burnt vehicle, damaged house, broken road, stain,
lens, depth and light bases. The scene uses the game pitch and field of view
at each height. The stage has no HUD. It holds the mature fire state still
to isolate the differences. The hit, loose parts and cessation of movement
are separate studies in **After the hit** and **Junction under fire**.

The previous look uses the actual building fire and oil sheets, two offsets
and a half-size shift toward the eye. The centre is estimated from the two
local sources. The engine uses the camera forward axis for the shift. This
study uses the direction to the eye. Both looks use our own exposure, shading,
upper trail motion and synthetic stereo sound. Neither clip is a battle
capture or a reproduction of the engine's full post-processing.

The replacement has two sizes of flame breaking around an interrupted lip,
smoke lit through six directions, worn steel and sparse embers only at 40 m.
A depth pass hides the roots against the mesh. The two Cycles light passes
are mixed by flame energy, with a steady weaker contribution in the control.
The dusk lighting is an art test. No time of day, fire spread, vehicle state,
power, visibility or audio gameplay was added.

| Staging observation | Previous | Revised |
| --- | ---: | ---: |
| Median fraction of active columns ending on the most common scanline, 64 flame tiles | 34.73% | 13.45% |
| Largest such fraction | 58.45% | 30.19% |
| Flame alpha lost to the depth test and fade at 40 m, range across 128 frames | 0% | 4.14–8.51% |
| Same measure at 150 m | 0% | 7.38–14.49% |

For the first two rows count columns above 0.31 alpha. For the last two use
summed flame coverage after the foot taper, before compositing. This measures
contact and soft intersections, without judging realism. The larger flame
still splits into two similar tongues in some frames. At 150 m in dusk,
dark smoke over foliage loses contrast. Check those first in a moving battle.
The longer trail increases screen coverage even at the same particle count.

### Depth correction for subsequent renders

The table describes the original #981 films, preserved with their original
pins. In checking [road contact](RUNOFF.md), projecting positions back onto
the surveyed street showed that these Cycles Z passes already hold camera
forward depth. Dividing by the off-axis ray length factor again moved the
ground toward the eye. With that conversion removed, the revised flame
loss over 64 daylight phases is 3.90–7.99% at 40 m and 7.26–14.26% at
150 m. The control remains at zero. Use the #981 source at 70af565 to
rebuild the earlier look. Fresh renders with the corrected depth will
differ from those published files.

## Engine handoff

Use the six private textures under `Saved/Court/Organic/WreckFire/Kit/Textures`.
Match the adjacent JSON to [wreck_fire.json](wreck_fire.json) and verify the
six SHA-256 values before importing. These are new inputs. Keep the older
combat sets, building flames, wreck meshes and attachment records intact.

| Input | Playback |
| --- | --- |
| `wreck_flame.png` | Straight linear emissive, 2.5 s loop |
| `wreck_plume.png` | Straight alpha, sRGB, 5 s loop. Mean linear RGB across channels for alpha above 127/255 is 0.0047868. |
| `wreck_plume_rlt.png`, `wreck_plume_bbf.png` | Linear light data in right, left, top and bottom, back, front order. Same alpha and frame as the plume. |
| `wreck_curls.png` | Four linear, centre-pivot knots in a 2×2 grid. Pick one per particle. |
| `oxide.png` | 512² linear repeat. Scale metre UVs by 1/2.8. R multiplies vertex colour and linear tint (1.37, 1.66, 2). G roughness, B bump height. |

Both loops use 8×8 tiles of 256², top left first, row major. Use the foot
at UV (0.5, 246/256) and no half-card camera shift on these attached effects.
The art proxy is the #973 burnt shell with 36,610 triangles near and 17,630
far. Transform its local `attach_m.fire` and `attach_m.hatches[1]` by the
rendered body pose. For this shell, lower each by 0.115 m in the world and
use a 0.16 m depth fade. The staging card widths are 3.92 and 1.96 m with
a half-cycle offset and a horizontal flip on the second. The smoky base
sits a quarter of the way from their unlowered midpoint to `attach_m.smoke`.

Treat these settings as a trial for this one mesh. Keep already released
smoke in world space when an emitter moves. In the study, upper knots start
0.58 s along the flow, rise at 6 m/s with wind, and overlap the lower plume.
The 2.5 knots/s and nominal 9 s life are shared with the control. Wider
transparent quads can be costly. Profile smaller tight bounds and reduce
far trail detail before changing the fire's contact or the burnt silhouette.
Use the game's fire state and existing transitions to grey smoke and rest.
Never infer an outcome or an obstruction from an art effect.

## Optional upper smoke mesh · 16 Dec

The wider upper trail is expensive in projected area. Try the single mesh in
[smoke_bounds.json](smoke_bounds.json) on **wreck_curls.png only**. The private
copy is `Saved/Court/Organic/WreckBounds/smoke_bounds.json`. The existing
WreckFire kit and gallery pins stay unchanged. The gallery shows the square
reference. This geometry is intended to give the same image.

The record contains 12 local UV points and 10 zero-based triangles. For
each vertex (u, v), put its local position at (u − 0.5, 0.5 − v) on the
camera right and up axes **before** applying the existing size and rotation.
Keep the square's centre, full width and orientation. Sample the selected
cell at ((column + u) / 2, (row + v) / 2) with row zero at the top.
Use a two-sided pass or check winding after converting the axes. One shared
shape covers all four cells. No per-particle mesh build is needed.

The generator takes every nonzero alpha value, including the soft edges.
For the base level and the 2×2 and 4×4 box reductions, it encloses the full
bilinear filter footprint and adds one source pixel of padding along each
axis before fitting the outline. A wider filter, deeper mip, atlas bleed
or compression can change that support. Keep the square fallback for
unverified sampling modes and compare both silhouettes in motion in Unreal.

| Height | Square mean | Outline mean | Square p95 | Outline p95 |
| --- | ---: | ---: | ---: | ---: |
| 40 m | 25.723% | 13.185% | 28.036% | 14.792% |
| 150 m | 19.415% | 10.173% | 20.511% | 10.742% |

Each figure is projected upper trail area as a percentage of a 1920×1080
frame, for one staged wreck across 128 daylight frames. Rotate and project
each particle, clip to the viewport and sum, counting overlaps. The measure
excludes the flame, base plume, embers, depth rejection and shader cost.
The extra eight triangles per particle could offset some savings. Test GPU
time on overlapping plumes in the battle before choosing either geometry.

With the private inputs below, run
`python -B tools/art/court/smoke_bounds.py verify "$root"` to regenerate
the mesh and camera figures in memory and compare the record. Run
`python -B -m unittest discover -s tools/art/court -p test_smoke_bounds.py`
for the independent topology, clipping and filter checks.

## Rebuild and checks

Use Blender 5.3 with OpenVDB, Python 3.12+ with NumPy and Pillow, FFmpeg and
ffprobe together. The controls come from `Combat/Followup/Textures` and the
scorch from `Combat/Kills/Textures` under the private Court folder. Also
prepare `Organic/ValeOrganic.blend`, `Organic/WreckLOD` (#973) and
`Organic/StreetDamage/Kit` including its finish (#978). Set the three code
paths below to the respective `tools/art/court` directories. The published
runs used #978 at dd9ad21, #979 at 477fcae and #980 at 9fecc34.

For an existing release, run these from this branch with the private Court
root in `CONTENTION_COURT`. The first command after setup checks the new
textures and previous sources. The second also checks the eight MP4s, sound
and cover, then writes a candidate file in the private work directory.

```powershell
$court = $env:CONTENTION_COURT
$root = Join-Path $court 'Organic/WreckFire'
$code = 'tools/art/court'
$ff = (Get-Command ffmpeg -CommandType Application -ErrorAction Stop).Source
python -B "$code/deck_check.py" "$root/Kit"
python -B "$code/deck_review.py" verify $root $ff
python -B -m unittest discover -s tools/art/court -p test_deck.py
```

For a fresh bake use a separate private Court tree with those inputs and no
WreckFire directory. A new solve or encoder version can change bytes.
Inspect changes before selecting any new pins. Candidate checks compare
the generated manifest with its files, while normal checks also require
the source record. Never replace a live handoff from an unreviewed bake.

```powershell
$street = $env:CONTENTION_HOUSE_CODE
$junction = $env:CONTENTION_JUNCTION_CODE
$movement = $env:CONTENTION_MOBILITY_CODE
$blender = (Get-Command blender -CommandType Application -ErrorAction Stop).Source
$batch = @('-b','-t','8','--factory-startup','--disable-autoexec','--python-exit-code','1','-P')
if (!$street -or !$junction -or !$movement -or (Test-Path -LiteralPath $root)) { throw 'Check paths and use fresh output' }
New-Item -ItemType Directory -Path $root
python -B "$code/deck_steel.py" "$root/oxide.png"
python -B -c "import sys;sys.path.insert(0,'tools/unreal');from vfx_textures import puff_atlas;puff_atlas(sys.argv[1])" "$root/control.png"
foreach ($layer in 'flame','plume') {
    & $blender @batch "$code/deck_gas.py" -- $root $layer
    if ($LASTEXITCODE) { throw 'Gas bake failed' }
}
& $blender @batch "$code/deck_atlas.py" -- $root "$root/Kit"
if ($LASTEXITCODE) { throw 'Atlas bake failed' }
python -B "$code/deck_check.py" "$root/Kit" candidate
if ($LASTEXITCODE) { throw 'Invalid candidate' }
python -B "$code/deck_check.py" "$root/Kit"
if ($LASTEXITCODE) { throw 'Review the changed art first' }
foreach ($height in 40,150) {
    foreach ($sky in 'sun','dusk') {
        $view = $(if ($sky -eq 'sun') { 'day' } else { 'dusk' }) + $height
        & $blender @batch "$code/deck_scene.py" -- $court $street $junction $movement $height $sky $view 14
        if ($LASTEXITCODE) { throw 'Basis render failed' }
        python -B "$code/deck_film.py" $root $view $ff
        if ($LASTEXITCODE) { throw 'Film encode failed' }
    }
}
python -B "$code/deck_review.py" cover $root $ff
python -B "$code/deck_review.py" verify $root $ff
```

The private installer `deck_review.py publish` takes the same root and FFmpeg
arguments as verify. It requires [deck_review.json](deck_review.json) to
match. It installs a checked media directory and replaces the private player
page last. The child reader inherits the publisher's account. It cannot check
access for another user. As a separate manual step, refresh the #971 gallery
with its corresponding pin under the account that maintains the gallery.
Confirm that Latest still opens the wreck comparison. With local
Playwright and Edge, run `node tools/art/court/check_deck_gallery.cjs` with
the absolute master index path. The gallery needs one cover before playback.
No media, caches or external assets enter this source change.
