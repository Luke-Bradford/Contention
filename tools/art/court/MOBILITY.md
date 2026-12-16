# After the hit · Brodek Vale · 16 Dec 2026

Open **Latest → Compare vehicle outcomes** in the private `Saved/Art/index.html`.
Play A then B at 150 m first, with the answer folded. At 40 m pause at
**Debris** and **Landing**, then change passes. The player keeps the time,
speed and camera. The longer [junction film](JUNCTION.md) stays on Latest.
These are six-second Blender studies with guide audio and no health bars.
The art team checks the films before asking for a decision. Live readability,
cost and PO acceptance remain open.

## The visual test

Both passes share the approach. On the same cue a sand-coloured vehicle
loses body panels. In A, a length of track separates in two, flexes, falls
and stays behind. The vehicle leans to a stop and idles. In B, the wheels
and track continue to turn. The body draws away from the dropped panels.
New smoke follows the moving source while older clouds drift over the road.

| Film time | Junction frame | Check |
| --- | --- | --- |
| 0–1.38 s | 48–81 | Same approach, first loose panel and road damage. |
| 1.42 s | 82 | Local flash, road reflection and a common contact sound. |
| 1.92 s | 94 | Metal separates under the rising plume. |
| 2.00–2.04 s | 96–97 | Two landings in A, followed by a quieter rattle and low dust. |
| 3.17 s | 124 | Settled pieces retain the same positions when motion ends. |
| 5.96 s | 191 | Check the silhouette, the gap to the dropped parts and the sound of the engine. |

At 40 m the first dust pass masked the separation. The revised plume lifts,
leaving the lower pieces visible as they fall. At 150 m movement and the
dark gap carry further than individual links. Check whether a stationary
survivor could still be mistaken for a wreck. Under cloud at 40 m the
dropped strips remain visible. Small panels blend into the mottled paving.
The bright foreground roof competes with the action in both lights.
Recheck the roof colour and material contrast in the live scene before
retuning either. The tracks at the gate are authored into this scene.
They do not record a live route.

## Private art handoff

This is a visual example for one fictional `adc_mbt`, one side and one
road grade. The two outcomes are deliberately staged from the same event.
The artist does not decide whether a hit causes immobilisation. Keep the
[engine request](../../../docs/art/claude-brief.md) open. The live game
must supply visibility, actual transforms, motion, the damage outcome and
an appropriate appearance. Do not infer track loss from low speed, a health
threshold, a hit position or the mere fact that a vehicle has stopped.

`Saved/Court/Organic/Mobility/Kit` contains four FBXs with matching sidecars,
`poses.json` and the pinned [kit manifest](mobility_kit.json). Total 409,285
bytes on disk. Mesh prefix `SM_adc_mbt_mobility_`, local metres, front −Y,
one `Shoes` material using linear corner colour `Paint`. Replace only the
corresponding original side. Overlaying the full original tread would fill
the gap. The opposite side and the underlying body are separate.

| Detail | On vehicle | On ground | Triangles for this side |
| --- | --- | --- | ---: |
| 40 m | `anchor`, 56 links | `strip`, 38 links | 9,024 |
| 150 m | `anchor_far`, 56 links | `strip_far`, 38 links | 2,256 |

* The anchor follows the body. The strip is one merged mesh in its settled
  pose, relative to the stopped vehicle's level reference frame. Keep that
  reference fixed in the world from release. Never move the debris with a
  later body pose. Adapt the landing to the actual grade before reuse.
* The JSON has 43 samples at 24 fps from release to rest inclusive. Each
  contains 38 rows in original FBX control point order, first 16 links then
  22. Use 60 consecutive source points per link at 40 m, 16 at 150 m.
  Capture this membership **before** a mesh importer welds or reorders points.
  The seven values are tx, ty, tz, qw, qx, qy, qz. Rotate each settled position
  around the common origin then add the translation in metres. Transform
  the result with the fixed reference. The final transform is identity.
* These rows describe an offline bake. No per-link simulation or independent
  rigid bodies are required. At rest use the single static strip for the
  selected detail. Test a pooled or baked presentation, including during a
  camera change. Triangle counts and file sizes do not measure battle cost.
* The exporter checks full footprints against a 25 mm road sample grid,
  motion at rest and a Blender FBX round trip. It does
  not model contact against all surrounding props or a moving collider.
  The film checks both levels at release and uses the imported meshes.

## Rebuild privately

First prepare the dependencies, environment variables and junction volume
cache described in [JUNCTION.md](JUNCTION.md). Use the same support sources
for armour and street, Blender 5.3, Python with NumPy and FFmpeg with ffprobe.
Audio reuses the registered cuts from that film. No new external assets.
Start in this worktree and use a fresh private output location. Run one
render at a time if GPU memory is limited.

```powershell
# Point these environment variables at the existing private input locations.
$court = $env:CONTENTION_COURT                 # absolute Saved/Court
$vehicles = $env:CONTENTION_ARMOUR_CODE       # #977 tools/art/court
$street = $env:CONTENTION_HOUSE_CODE          # #978 tools/art/court
$work = $env:CONTENTION_AUDIO_WORK            # registered source cuts
$blender = (Get-Command blender -CommandType Application -ErrorAction Stop).Source
$ffmpeg = (Get-Command ffmpeg -CommandType Application -ErrorAction Stop).Source
if (!$court -or !$vehicles -or !$street -or !$work) { throw 'Set the private input directories' }
$code = 'tools/art/court'
$organic = Join-Path $court 'Organic'
$study = Join-Path $organic 'Mobility'
$batch = @('-b','-t','8','--factory-startup','--disable-autoexec','--python-exit-code','1','-P')
& $blender @batch "$code/mobility_bake.py" -- $court $vehicles "$study/Kit"
if ($LASTEXITCODE) { throw 'Kit export failed' }
foreach ($pass in 'hold','roll') {
    & $blender @batch "$code/mobility_flow.py" -- $study $vehicles $pass
    if ($LASTEXITCODE) { throw 'Volume bake failed' }
    foreach ($height in 40,150) {
        & $blender @batch "$code/mobility_stage.py" -- $court $vehicles $street $height $pass "$pass$height" 5
        if ($LASTEXITCODE) { throw 'Rendering failed' }
        & $blender @batch "$code/mobility_stage.py" -- $court $vehicles $street $height $pass "guard$pass$height" 7 proof 94 191
        if ($LASTEXITCODE) { throw 'Lighting check failed' }
    }
}
python "$code/mobility_audio.py" $organic $work $vehicles $street
if ($LASTEXITCODE) { throw 'Stereo mix failed' }
foreach ($job in 'hold40','hold150','roll40','roll150','verify') {
    python "$code/mobility_review.py" $job $study $ffmpeg
    if ($LASTEXITCODE) { throw "Failed $job" }
}
```

The encoder shares frames 48–81, retaining the 150 m background outside
the active region. Verify the feathered perimeter during encoding. Check
the two stereo inputs, decoded stream formats, audio correlation, seven
pairs of flash and contact cues, the matching approach and both positions
at the end. The internal lighting check compares independent full-frame
sunlit stills against the films during separation and after the dust clears.
It checks both final positions under cloud as well. The 16 source stills are
private and never loaded by the player. These checks catch missing media
and timing faults. They cannot judge visual quality.

Compare the kit against its source manifest before using the bake. Inspect
the four encoded films before promoting `candidate.json` to
[mobility_review.json](mobility_review.json). Any changed hashes need a new
review. The `publish` job stages a separate copy of the five files from
`encoded`, checks the bytes and installs the complete `review` directory
once. It rejects a changed release. It checks the files again just before
replacing the private player next to the main gallery. The gallery branch
verifies the page, cover, four movies
and complete junction film before showing the new entry. Rebuild the master
gallery, then run `node tools/art/court/check_mobility_gallery.cjs` with
Playwright and Edge, passing the absolute path to the private index if
running from a separate worktree. Only source, tests and records go to Git.
