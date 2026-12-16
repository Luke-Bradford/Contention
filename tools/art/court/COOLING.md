# From impact to cold wreck · Brodek Vale · 16 December 2026

On the private `Saved/Art/index.html` page choose **Latest → Truck
fire**. Switch between **Burning** and **Cold wreck** at either camera
height. Open **Watch the full film** and use **Play from start**. Try
**Tread lands** and **Cab ignites**, then change height while paused.
**Tread landing** on Latest holds the earlier and revised landing test.
**Watch the exchange** below the film is the earlier 11-second comparison.

The 21-second film is a Blender staging study. The first 11 seconds
preserve the street clock. The final 10 compress the passage of time.
The moving truck sheds glass, trim and a door. The lead stays stranded.
Canvas sinks between the hoops, tears away and exposes the load bed.
The hoops bend, the underside chars and the ground retains a stain.
The hot volumes stop before the last grey curls drift away. The final
second holds the scene with the same broken roof, two lengths of tread,
scored road, crater and damaged vehicles. There is no health display.

## What I could see

* At 40 m the cab, road and exposed bed have distinct flame sources.
  The light on the bent frame makes the opening easier to follow. At
  150 m the missing cover and black silhouette are clearer than the
  individual bars or loose glass. The first three orange pixels in the
  registered cab window arrive at frame 188 and frame 193 respectively.
  That difference is a visibility warning. The clocks match.
* Against the existing Slepotice and Drslavice village references under
  `Saved/Court/Organic/HouseFire`, the grass and verge detail still look
  soft and the secondary roofs too even. Those photos establish scale
  and surface cues. They do not validate the fire.
* This offline cut uses registered renders, including the earlier fixed
  street take and the [revised landing](SHEAR.md). The first smoke
  transition spans nine frames before the tread breaks. A short fade
  clears residual haze over the stopped lead. The truck pass blends
  into the earlier fire over frames 234–263. Its 23 Cycles poses use
  the original deformed cab, the cover mesh, individual hoops and
  moving lights. Between poses the colour blends and the nearest pose
  supplies depth. Smoke uses separate births, six lighting directions
  and approximate projected shadows. The street mask uses the existing
  cab decal. The audio guide carries over the registered stereo impacts
  and returns. The extended crackle is synthetic.
* [Coverage](cooling_cost.json) counts bilinear volume samples after
  clipping and smoke pixels above 0.015 opacity, counting overlaps.
  Peaks need not coincide. These figures exclude other street effects,
  receiver shading, light passes and all engine costs. They cannot
  establish a safe concurrency limit. The 150 m cut omits one small
  source and shortens the sampling pass on secondary sources.

## Rebuild on the art workstation

The earlier private deliveries, raw fixed cameras and stereo guides
must be present. Keep those unchanged. Use a fresh private Cooling
directory. The vehicle, street and lighting scripts from #977, #988
and #985 now share one directory. Use the same Blender 5.3 CPU build,
Python with NumPy and Pillow, Node with Playwright and local FFmpeg
with ffprobe. Run from the repository root.

```powershell
$art = 'tools/art/court'
$ffmpeg = (Get-Command ffmpeg -CommandType Application -ErrorAction Stop).Source
$out = 'Saved/Court/Organic/Cooling'
$vehicles = $art
$street = $art
$effects = $art
New-Item -ItemType Directory -Path $out -ErrorAction Stop
python -B "$art/cooling_audio.py" $out $vehicles D:/Contention/work
foreach ($height in 40,150) {
    blender -b -t 17 --factory-startup --disable-autoexec --python-exit-code 1 -P "$art/cooling_stage.py" -- Saved/Court $vehicles $street $effects "$out/truck$height" $height
    if ($LASTEXITCODE) { throw 'Truck render failed' }
    python -B "$art/cooling_movie.py" $out $street $effects $height encode $ffmpeg
    if ($LASTEXITCODE) { throw 'Movie failed' }
}
python -B "$art/cooling_review.py" verify $out $effects $ffmpeg
```

Check the six local files
and both full films before selecting the candidate. Compare candidate
and budget to `cooling_review.json` and `cooling_cost.json`. Publishing
runs the checks again, snapshots the selected files and independently
reads them back. To use this exact selection run

```powershell
python -B "$art/cooling_review.py" publish $out $effects $ffmpeg
```

After refreshing the main gallery with #971, run
`node tools/art/court/check_cooling_gallery.cjs Saved/Art/index.html`.
The four gallery stills are extracted from the final films at frames
326 and 480. The player and preview both use those frames. No video
loads on Latest. The only new files under Saved are local review or
working files. There is no new game import in this step.

The [art brief](../../../docs/art/claude-brief.md) requests live evidence.
The simulation owns damage, fire state, spread and visibility. The
illustrative film cannot settle those questions.
