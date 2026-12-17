# Junction under fire · Brodek Vale · 16 Dec 2026

Open the private `Saved/Art/index.html` and choose **Latest → Watch the
exchange → Earlier → Original timing notes and stills**. This is the
earlier control for [the revised film](VALE_TAKE.md). With only the
original release installed, choose **Junction under fire**.
The first screen fetches a single 40 m still. The player requests the selected
film and keeps its time when switching heights. **Compare stills** pairs four
moments in low sun and overcast. The after view jumps to a cold wreck. The
two videos show low sun at normal speed, with optional slow playback.
**Changes** holds the older landscape comparisons. **Battle review** is Map 01.

This is an authored Blender scene with a stereo guide. Nothing here changes
a battle, supplies a game damage model or measures engine performance.
Keep the live test and PO call open. The [brief](../../../docs/art/claude-brief.md)
asks the Unreal lane for matched evidence.

## Review at speed

Watch the 11 seconds once at each height before expanding **Inspect the
sequence**. No markers or health bars. Record which vehicle can still move,
which lost bodywork, which burns and which parts of the street changed.
Then check the events against [the staging record](junction_take.json).
The points are in the illustration's world metres. They belong only to
this camera study. In a game replay the simulation determines the outcome.

| Frame at 24 fps | What the art should convey |
| --- | --- |
| 24–35 | Three short flashes and glancing marks on moving armour. Watch the change of direction of the sparks. |
| 44, 55 | The road breaks first. A panel comes off the moving vehicle. |
| 72, 82 | Dark sod and a torn verge, then a second group of panels and a trailing plume. |
| 104, 116 | A local opening, falling roof material, masonry dust and rubble at the wall. |
| 128, 145, 161 | Glass, a mirror, the arch and door separate as the truck stops. |
| 188 onward | Fire begins in the cab. Light falls on nearby surfaces. The smoke builds as earlier dust clears. |
| After | An authored time jump retains the breach, disturbed road and ground, loose pieces and burnt cab. |

At 40 m the exposed roof and burning cab are easy to locate. The loose
metal competes with the mottled paving. At 150 m the breach and fire
carry further than the smaller pieces. Vehicle mobility after the hits
remains ambiguous. The church wall, repeated roof forms, worn tracks and
some garden edges still look regular. Check these against the oblique
[Slepotice view](https://www.frantisekskipala.cz/prodej-domu-se-zahradou-ve-slepoticich-21)
and [Nagodzice aerial](https://commons.wikimedia.org/wiki/File:Nagodzice_aerial_2025.jpg).
Those photos are visual references only and are outside the delivery.

The stage adds local verge growth, shoulder litter, planting and changes
to material response. It reuses the released kits unchanged. Missing live
evidence includes surface-dependent response, tyre and track contact,
breaking glass, debris budgets, concealment, fire propagation, fluids,
persistence after returning to the area, mix under load, and damage
readability across multiple locations. A road stain is no proof of
liquid flow. A visual hit supplies no decision about cover or visibility.

## Reproduce the private take

Use Blender 5.3 with OpenVDB, Python with NumPy, FFmpeg with ffprobe and
the existing private Vale, Motorpool, CabFire, Bodywork, StreetDamage,
Armour and Exchange deliveries. Source dependencies in this review were
#977 at `89faa14` and #978 at `dd9ad21`. Both are required at render time.
Point the two support paths to their respective `tools/art/court` directories,
or to the combined directory once both have landed. No downloads, new
recordings, paid assets, editor runs or changes to earlier deliveries.
Audio uses the registered #353 and #802 cuts checked by the existing
exchange, armour and street manifests.

The following PowerShell example starts in the junction worktree. Define
`$court` as the absolute private Saved/Court directory, `$vehicles` and
`$street` as the two support paths, `$work` as the private audio workspace,
and `$blender` and `$ffmpeg` as the executables. Use a fresh private build
directory tree with the input packages available. Render folders are
create-only. Do not rebuild over the published release.

```powershell
$code = 'tools/art/court'
$root = Join-Path $court 'Organic'
$take = Join-Path $root 'Junction'
New-Item -ItemType Directory -Path $take -ErrorAction Stop
$batch = @('-b','-t','8','--factory-startup','--disable-autoexec','--python-exit-code','1','-P')
& $blender @batch "$code/junction_air.py" -- "$take/Flow" $vehicles
if ($LASTEXITCODE) { throw 'Volume bake failed' }
foreach ($height in 40,150) {
    & $blender @batch "$code/junction_stage.py" -- $court $vehicles $street $height sun "sun$height" 5
    if ($LASTEXITCODE) { throw 'Film render failed' }
    foreach ($sky in 'sun','cloud') {
        $label = if ($sky -eq 'sun') { "print$height" } else { "cloud$height" }
        & $blender @batch "$code/junction_stage.py" -- $court $vehicles $street $height $sky $label 10 0 112 226 cold
        if ($LASTEXITCODE) { throw 'Still render failed' }
    }
}
python "$code/junction_audio.py" $root $work $vehicles $street
if ($LASTEXITCODE) { throw 'Audio failed' }
foreach ($part in 'stills','40','150','verify') {
    python "$code/junction_review.py" $part $take $ffmpeg
    if ($LASTEXITCODE) { throw "Review failed for $part" }
}
```

The wide film combines a fixed full-frame background with a moving crop.
The checks inspect the decoded length, each local source and contact,
stereo agreement with the PCM, and framing against independent full-frame
stills. They cannot assess realism. Inspect the start, shadows, dust, door
and last frame by eye. The comparison print renders are full-frame at both
heights. A separate gas bake continues the armoured vehicle's smoke
through its fade. No game grid, asset package or previous shot is edited.

After review compare the private `candidate.json` with
`junction_review.json`. Only the reviewed release can use
`python tools/art/court/junction_review.py publish $take $ffmpeg`.
The master publisher on #971 also checks the page and all 18 media files.
Refresh its existing index and run
`node tools/art/court/check_junction_gallery.cjs "$court/../Art/index.html"`
with Playwright and Edge before sharing the gallery. Hold any changed
release for inspection. Never promote the generated hashes automatically.
