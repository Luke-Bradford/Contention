# Burnout · Brodek Vale · 16 Dec 2026

In the private `Saved/Art/index.html` gallery (#971), open **Latest →
Watch burnout**. In the [current player](DRIFT.md), select **Old fire**
for the original pair. Press **Play dry then spill** or stop at **Fire**
and switch takes. Use **After** to compare the two cold wrecks and the kerb
at 40 m and 150 m. The camera, body, smoke above the wreck and existing
scorch stay matched. There are no health bars.

These are ten-second time-lapses, starting with the same stationary
burning shell. The composition uses the Vale meshes and game camera
settings in Blender, composited effects and synthetic stereo sound.
The ground fire can still look like a cluster of narrow flames. At
150 m the final mark is small. Judge contact and the transition to
wisps again from a moving battle camera. This study makes no claim
about gameplay timing, additional damage, spread or performance.

## One placement on one road

The private handoff contains `Organic/Runoff/Kit/road_film.png` and
`runoff.json` under Saved/Court. Match [the record](runoff.json) and
the texture SHA-256 before use. This 256² RGBA mask spans 12 m around a
single pose. Use linear data. In the stage's metre coordinates,
`u = (x - 496) / 12` and `v = (589 - y) / 12`. Reject outside UVs and
non-asphalt receivers. The ground contact is at (502.24, 583.36).
The body transform and camera aim are in [runoff_scene.py](runoff_scene.py).
Do not attach the footprint to a moving body or tile it across the map.

| Channel | Use |
| --- | --- |
| R | First wetting in normalised solver time |
| G | Residual wet sheen |
| B | Weight for the matte burnt edge |
| A | Fractional coverage |

For filtering, multiply RGB by A before interpolation and divide by
filtered alpha above zero. The PNG stores straight channels. The stage
uses `age = smoothstep(0.48, 5.48, t)` for time in seconds, then
`A * smoothstep(-0.017, 0.017, age - R) * smoothstep(0.48, 0.76, t)`.
The six areas in the record count texels with nonzero coverage and
arrival at or below each fifth of solver age, including both endpoints.
The last is 5.616 m² before occlusion. These are sample counts converted
to areas, without weighting by alpha.

The offline solver samples the top street surface on a 46.875 mm grid.
It adds small variations in surface height and a worn edge beside the
kerb. At each step eight neighbours exchange a limited amount according
to height difference and the layer left behind. The simulation in the
game does not run this solve. The mark is a local art study.

## Reading the result

The shader study combines dry and wet Cycles lighting, the same moving
flame samples reflected on rough asphalt, extra light against steel, and
a progressively less glossy edge. Five short ground flames wait until
their centres are wet. Near-camera glints drop, split on contact and
fade. Their landing times cue short hisses. The main fire fades into
thin smoke. At 150 m the small glints are omitted.

| Time in the spill take | Cue |
| --- | --- |
| 0–0.48 s | Both roads dry |
| 0.48–5.48 s | Wetting front advances |
| 1.14–2.12 s | Ground flames start in sequence |
| 5.94 / 6.46 s | Road / body flames finish |
| 9.48–10 s | Residual mark and cold wreck |

At full coverage the sum of projected alpha on the visible road was
3,105 pixels at 40 m and 335 at 150 m. The renderer checks these within
8% for this framing only. The uncompressed first frames matched exactly.
The verifier decodes 640×360 greyscale samples from the 1080p films and
checks the fixed road patch, the hull and a background strip. Mean
absolute differences between the road patches, in levels out of 255,
were 0.26 / 31.61 / 11.09 at 40 m and 0.07 / 22.18 / 6.95 at 150 m
over the opening ten frames, frames 56–107 and last eight frames.
These guard against drift, missing contact and a lost final stain.
They cannot establish realism or GPU cost.

## Reproduce

Use the tools, three code directories and private inputs described in
[Wreck fire](WRECK_FIRE.md#rebuild-and-checks), plus the selected WreckFire
kit, its sibling oxide.png and `Combat/Kills/Textures/smoulder_loop.png`.
Run from the source root with the same environment variables. The first
block checks existing source and private files.

```powershell
$code = 'tools/art/court'
$court = $env:CONTENTION_COURT
$root = Join-Path $court 'Organic/Runoff'
$ff = (Get-Command ffmpeg -CommandType Application -ErrorAction Stop).Source
python -B -m unittest discover -s $code -p test_runoff.py
python -B "$code/runoff.py" $root verify
python -B "$code/runoff_review.py" verify $root $ff
```

For a fresh bake use the same variables in a separate private Court
tree with no Runoff directory. The grade and texture checks stop the
render if the new inputs differ from the selected release.

```powershell
$street = $env:CONTENTION_HOUSE_CODE
$junction = $env:CONTENTION_JUNCTION_CODE
$motion = $env:CONTENTION_MOBILITY_CODE
$blender = (Get-Command blender -CommandType Application -ErrorAction Stop).Source
$batch = @('-b','-t','8','--factory-startup','--disable-autoexec','--python-exit-code','1','-P')
if (!$street -or !$junction -or !$motion -or (Test-Path -LiteralPath $root)) { throw 'Check paths and use fresh output' }
& $blender @batch "$code/runoff_grade.py" -- $court
if ($LASTEXITCODE) { throw 'Survey failed' }
python -B "$code/runoff.py" $root Kit
if ($LASTEXITCODE) { throw 'Mask failed' }
python -B "$code/runoff.py" $root verify
if ($LASTEXITCODE) { throw 'Check survey and mask' }
foreach ($h in 40,150) {
    & $blender @batch "$code/runoff_scene.py" -- $court $street $junction $motion $h 16
    if ($LASTEXITCODE) { throw 'Basis failed' }
    foreach ($take in 'dry','spill') {
        python -B "$code/runoff_film.py" $root $h $take $ff
        if ($LASTEXITCODE) { throw 'Encode failed' }
    }
}
python -B "$code/runoff_review.py" cover $root $ff
if ($LASTEXITCODE) { throw 'Cover failed' }
python -B "$code/runoff_review.py" verify $root $ff
```

Verify writes a candidate record privately. Inspect the actual clips
before choosing any new hashes. The publisher takes the same arguments
with `publish` in place of `verify` and requires the canonical private
root and [selected release](runoff_review.json). It reopens the installed
media in a fresh process under the same account before replacing the
player. Refresh the #971 gallery under its own account and run
`node tools/art/court/check_runoff_gallery.cjs` with the absolute master
index path using Playwright and Edge. The gallery checks the page and all
five media pins independently. Keep the work directory, clips and
textures private.
