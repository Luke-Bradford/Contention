# After the fire · Brodek Vale · 16 December 2026

Open the private `Saved/Art/index.html` and use **Latest → Truck wreck**.
At 40 m switch between **Earlier** and **Revised**. Open **Compare
truck wrecks** for the second angle, the stripped film model and a
link to the 21 s fire study. The first visit requests one 216,180 byte
still. The twelve stills together occupy 2,342,108 bytes.

These are Blender renders of one street with the HUD absent. **Earlier**
uses the existing #906 burnt truck. **Film model** uses the deformed
cab and step 22 of the cooling study, before film compositing. **Revised**
uses the reimported mesh selected for that height. We keep the same
light, camera, crater, ruined house and loose door, arch and mirror at
each angle. No version has the film's composited stain or smoke here.
The link plays the previous film. No live vehicle binding has changed.

At 40 m the old cab appears closed even with its loose door lying at the
kerb. The replacement keeps the torn opening. The bent frame over the bed
and the lowered nose read better than the glass loss. At 150 m the truck
is about 60 pixels across. The dark bed and frame survive, individual
parts largely disappear and the road looks too clean. Recheck with a
persistent ground stain at both heights. Compare the nearby garden edges
and roof colours to the private Drslavice aerial and Slepotice oblique
in `Saved/Court/Organic/HouseFire`. The yards still look sparse and
the secondary roofs are too uniform. These village references inform
scale and lighting only.

## Private handoff

Use **one** of the following under `Saved/Court/Organic/Cinders/Kit`
when the simulation confirms a burnt truck with this damage history.
Keep the already loose pieces separate. The whole mesh replaces cab,
bed, supports and all three axles. Never draw a second copy of them.
Do not apply this missing-door variant to all burnt vehicles.

| Camera | FBX basename | Triangles | Worst silhouette overlap | Worst 95th-percentile depth error |
|---|---|---:|---:|---:|
| 40 m | SM_adc_logistics_cinders | 29,763 | 99.296% | 0.0256 m |
| 150 m | SM_adc_logistics_cinders_far | 11,618 | 97.892% | 0.1925 m |

The earlier #906 burnt truck has 145,912 triangles. The overlap and
depth figures compare each reimport to the **new** 105,293 triangle
reference over eight headings at 1920 px width. Compare foreground
intersection to union and measure depth only on common pixels.
For a separate doorway check the original burnt mesh blocks all 25
short rays from the near side. Both new exports match the unreduced
shape ray for ray. One probe still touches the cab edge. These tests
inspect visible geometry only. They have no gameplay significance.

The origin and orientation follow Motorpool in export metres, front
−Y and up +Z. Keep the single BurntSteel slot, Surface UVs and linear
Paint vertex colours. The five shared local origins clear the measured
upper surfaces by 0.009–0.040 m after rounding to millimetres.
No effect starts from a cold model by default. Match the FBXs, JSON
sidecars and source hashes to [the selected record](cinder_truck.json).
Leave #906, Bodywork and Canopy untouched. Triangle counts cannot
establish the cost of an Unreal battle.

## Reproduce

From the repository root, use
Blender 5.3, Python with NumPy and Pillow, FFmpeg with libwebp and the
existing Vale, Bodywork, Motorpool, Canopy and Combat sources. The
scripts from #977, #973, #988 and #985 now share the same directory.
Keep the selected private deliveries in place.

```powershell
$art = 'tools/art/court'
$out = 'Saved/Court/Organic/Cinders'
$vehicles = $art
$lod = $art
$street = $art
$fire = $art
$ff = (Get-Command ffmpeg -CommandType Application -ErrorAction Stop).Source
python -B -m unittest discover -s $art -p 'test_cinder*.py'
python -B "$art/cinder_shape.py" "$out/Kit"
blender -b -t 10 --factory-startup --disable-autoexec --python-exit-code 1 -P "$art/cinder_bake.py" -- Saved/Court $vehicles $lod "$out/NewBake"
```

Use a fresh output directory for each bake. The FBX writer may change
file hashes on re-export. A new candidate needs separate review. To
recreate the comparison from the selected Kit on a clean staging tree,
start with the two view directories absent.

```powershell
foreach ($h in 40,150) {
    blender -b -t 14 --factory-startup --disable-autoexec --python-exit-code 1 -P "$art/cinder_stage.py" -- Saved/Court $vehicles $street $fire $out Kit "view$h" $h 10
    if ($LASTEXITCODE) { throw 'Render failed' }
}
python -B "$art/cinders_review.py" verify $out $fire $ff
```

Compare the candidate with [the selected previews](cinders_review.json).
Publication uses the same command with `publish` and requires matching
hashes. It checks the write-once review directory again in an isolated
Python process. Refresh Latest with #971 and run
`node tools/art/court/check_cinders_gallery.cjs Saved/Art/index.html`
with Playwright and Edge available.
