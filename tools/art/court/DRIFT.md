# Smoke over the road · Brodek Vale · 16 December 2026

Open **Latest → Watch burnout** on the private `Saved/Art/index.html` site.
At 150 m, watch the plume against the hedge as the fire subsides. Pause
at **Fire** and switch from **Revised** to **Old smoke**. Look for the
dark core, moving sunlit edge and the shadow across the lane. At 40 m,
check for a gap over the steel. **Drift** isolates the smoke after the
flames die. **After** holds on the cooled wreck.

These ten-second time-lapses start with the same wreck. **Old smoke**
uses the [fire volume study](FIRE_VOLUME.md) with identical guide sound.
**Old fire** goes back one further step to the [spill study](RUNOFF.md).
Only the selected movie loads. All three versions are staged. The weather,
rate of cooling and leak are illustrative. The sim decides which effects
are visible and when a fire starts or stops.

## What to try in Unreal

Compare one visible wreck first. Leave the live materials and earlier
files available for a control. The new inputs are under the private
`Saved/Court/Organic/Drift` directory.

1. Compare `Kit/smoke_light.json` and both hashes to
   [the selected record](smoke_light.json). Each linear RGBA8 sheet is
   1024². Two sheets total 8 MiB before mips. Each holds 8 × 8 tiles of
   128². Use a central pivot and top-left row order. Each pair of rows
   follows one of four pockets through 16 frames of the original Blender
   gas solve. The four pockets never blend into each other.
2. Pick a stable pocket per particle. With normalized age in [0, 1],
   set phase to age × 15. Start at tile 16 × pocket + min(floor(phase), 14)
   and interpolate with its successor by phase − min(floor(phase), 14).
   Clamp sampling inside each tile. At 150 m the study uses one 2×2 box
   reduction. Use the same age, UV and filtering for both sheets.
3. In `drift_rlt.png` RGB is right, left and top lighting. In
   `drift_bbf.png` it is bottom, back and front. Both alphas carry the
   same coverage. RGB is already multiplied by coverage. Filter and mix
   the two frames before dividing light by max(alpha, 0.00001).
   Express the direction toward the sun in the rotated particle axes.
   Square the positive components along the six directions and sum the
   light with these weights. [The lighting reference](smoke_light.py)
   applies the same response to the rolling plume and the existing
   lower plume, with extra warmth near the opening. The original lower
   textures store straight light. Keep that distinction.
4. [The motion reference](smoke_stage.py) releases 2.5 particles per
   second with an average nine-second life. Wind and lateral motion are
   in world space. Keep emitted smoke moving after the source dies. Vary
   established motion by wreck and retain phase across camera changes.
   The fixed study seed only serves the comparison. Test sorting through
   other smoke, crossings behind trees and camera turns in the game.

The moving shadow is a separate staging approximation. The CPU render
with the sun off must match the camera and depth of the original. Subtract
that render from the cold plate and clamp to the available response. This
includes changes in indirect light. Each particle casts a soft extinction
profile onto visible surfaces toward the sun. The same attenuation leaves
sky fill, firelight and the separately composited wet reflection alone.
The original dry surface supplies depth. The extra plates only fit these
two views. In the game compare an unshadowed control and a low-resolution
transmittance pass with a stable world projection. Avoid darkening ambient
light, UI or concealed actors. A shadow must never disclose a hidden source.

## Geometry and cost

Start with a square. The shared outline in the light record is optional.
For a tighter fit use [the cut record](smoke_cut.json) with
`Cut/drift_uv.png`. This 6 × 64 RGBA8 lookup costs 1,536 bytes of texels
and extra vertex reads. Use uncompressed linear point loads without mips.
Row is the lower tile index from step 2. Column is floor(vertex / 2).
Take RG for an even vertex and BA for an odd one. The normalized values
are tile-local (u, v). Put that vertex at (u − 0.5, 0.5 − v) before sizing
and rotating the particle. Derive both frame UVs from that same local UV.
Use the record's 10 triangles. Repeated final vertices collapse any unused
triangles. The final row of each sequence repeats its preceding interval.

[The generator](smoke_cut.py) checks every decoded vertex set against the
bilinear footprint of both cells at box widths 1, 2 and 4, including
quantization. Wider filters, additional mips and lossy compression need
separate coverage checks. Inspect popping in motion, including at tile
changes. The films use square particles. The lookup only trims empty space.

There is an optional second [lookup for full resolution](smoke_near.json)
at `Near/drift_near.png` with the same layout and cost. It covers only the
bilinear footprint at mip zero. Use it only if **both** frames on **both**
sheets are sampled at explicit level zero. Screen height alone cannot
select it. Switch back to the wider outline before any mip transition or
trilinear blend. Keep the square fallback for untested filter widths.

[The projection check](smoke_check.py) sums clipped upper trail areas
as percentages of 1920 × 1080 over the first 128 frames, counting overlap.
Use the Runoff lens and pose for both, with five origins at Y offsets
−20, −10, 0, 10 and 20 m in the larger test. Single-source results use
the central position. The five trails share timing for this test.

| Height | Trails | Earlier square | Earlier trimmed | Revised square | Shared outline | Lookup | Lookup p95 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 40 m | 1 | 20.370 | 10.414 | 25.068 | 15.878 | 12.730 | 14.251 |
| 40 m | 5 | 119.872 | 61.484 | 147.323 | 93.311 | 73.718 | 80.839 |
| 150 m | 1 | 16.418 | 8.541 | 20.927 | 13.499 | 8.390 | 8.883 |
| 150 m | 5 | 83.837 | 43.783 | 105.012 | 67.690 | 41.901 | 43.611 |

All columns except p95 are means. For the 40 m shot with explicit mip
zero, the optional second lookup gives 10.744% mean and 12.155% p95 for
one trail and 62.112% mean and 68.344% p95 for five. The five-trail mean
still exceeds the earlier 61.484%. The earlier outline is from #982.
This camera differs from its original test. Coverage at 40 m increases
even with the lookup. Lighting needs four texture samples for each
upper particle pixel. These figures exclude shading, the base plume,
depth rejection and shadows. They establish no GPU budget or speedup.

## Rebuild and checks

Use the private Court root and the three source directory variables from
[the Runoff rebuild](RUNOFF.md#reproduce). The previous release inputs,
both earlier film sets and the original WreckFire plume VDBs are required.
The commands below assume Python 3.12 or newer with NumPy and Pillow,
Blender 5.3 with OpenVDB and FFmpeg with ffprobe beside it.

```powershell
$court = $env:CONTENTION_COURT
$root = Join-Path $court 'Organic/Drift'
$code = 'tools/art/court'
$ff = (Get-Command ffmpeg -CommandType Application -ErrorAction Stop).Source
python -B "$code/smoke_light.py" verify $root
python -B "$code/smoke_cut.py" verify $root
python -B "$code/smoke_cut.py" verify-near $root
python -B "$code/smoke_check.py" $root
python -B "$code/smoke_review.py" verify $root $ff
python -B -m unittest discover -s $code -p test_smoke_drift.py
```

For a new bake use a **separate** private Court tree with the same
upstream inputs and no Drift directory. Check each result before the
next operation. New solves or encoders can change hashes. Inspect the
images before selecting a new record. Keep previous handoffs unchanged.

```powershell
if (Test-Path -LiteralPath $root) { throw 'Choose fresh output' }
New-Item -ItemType Directory -Path $root
$blender = (Get-Command blender -CommandType Application -ErrorAction Stop).Source
$batch = @('-b','-t','8','--factory-startup','--disable-autoexec','--python-exit-code','1','-P')
& $blender @batch "$code/smoke_cells.py" -- $root
if ($LASTEXITCODE) { throw 'Smoke bake failed' }
python -B "$code/smoke_light.py" candidate $root
if ($LASTEXITCODE) { throw 'Inspect smoke' }
python -B "$code/smoke_cut.py" bake $root
if ($LASTEXITCODE) { throw 'Check the selected lighting record' }
python -B "$code/smoke_cut.py" bake-near $root
if ($LASTEXITCODE) { throw 'Check full resolution lookup' }
foreach ($h in 40,150) {
    & $blender @batch "$code/smoke_sun.py" -- $court $env:CONTENTION_HOUSE_CODE $env:CONTENTION_JUNCTION_CODE $env:CONTENTION_MOBILITY_CODE $h
    if ($LASTEXITCODE) { throw 'Street basis mismatch' }
    python -B "$code/smoke_stage.py" registration $root $h
    if ($LASTEXITCODE) { throw 'Compare smoke_sun.json' }
    foreach ($take in 'dry','spill') {
        python -B "$code/smoke_stage.py" encode $root $h $take $ff
        if ($LASTEXITCODE) { throw 'Check lighting and input hashes' }
    }
}
python -B "$code/smoke_review.py" cover $root $ff
if ($LASTEXITCODE) { throw 'Cover failed' }
python -B "$code/smoke_review.py" verify $root $ff
```

Verify decodes all four new films and writes a private candidate. Compare
it with [the selected page and films](smoke_review.json). The `publish`
mode takes the same arguments, requires the canonical location, checks
the earlier movies and reopens the new set in a fresh process. Refresh
the #971 gallery as its owner. Use Playwright and Edge with
`node tools/art/court/check_runoff_gallery.cjs`, the absolute master
index path and `--require-drift` to test the entry and all 12 combinations.
