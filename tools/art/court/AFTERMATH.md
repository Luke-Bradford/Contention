# After the smoke clears · Brodek Vale · 16 December 2026

On the private `Saved/Art/index.html` choose **Latest → Compare vehicle
damage**. The gallery entry comes from #971. The stills open with the
stranded vehicle at the bend. Change **Parked**, **Stranded** and
**Burnt out** without moving the camera. These are alternatives. The
**Earlier** still shows the previous straight lengths on the ground
under the same lighting and colour treatment.

**Replay** shows just the stranded case in low sun from the street,
with sound. Select **Half speed** or change height while paused. The
three seconds span frames 72–143 of the [original 24 fps exchange](VALE_TAKE.md).
The longer film remains under **Watch the exchange** on Latest and uses
the earlier tread. Both studies use Blender. Neither is battle footage.

## What I can read

At 40 m the hanging section is visible against the pavement and the loose
length crosses the kerb. After the flash and smoke fade, the scuffed road
helps connect the displaced parts to the stopped body. During the event,
smoke hides the precise landing. At 150 m the blackened hull and carbon
under it still separate the wreck from the two survivors. From **Other
side** the body hides the damaged side. The difference between parked
and stranded is weak there, even with the scrapes.

At 150 m under low sun the mean absolute 8-bit luma difference between
parked and stranded is 7.06 at the bend and 4.30 from the other side
in a 78 × 78 px region around the vehicle. This is a check for missing
or repeated images. It cannot show whether someone understands the
damage. A live, unlabelled comparison and PO verdict remain open.

The private Slepotice oblique and Drslavice aerial references in
`Organic/HouseFire` show connected gardens, irregular boundaries and
larger tree masses. The straight drive edges, sparse shrubs, bright
uniform roofs and repeated paths still give away the staging set.
The new timing guide uses the existing registered recordings.

## Private art handoff

Paths below are relative to `Saved/Court/Organic/Aftermath`. Keep the
existing `Mobility`, `ValeTake` and wreck packages intact.

* `Kit/aftermath_kit.json` matches [the source record](aftermath_kit.json).
  Four FBXs named `SM_adc_mbt_aftermath_{anchor,strip}[_far]`, their JSON
  sidecars and `poses.json` use the original fictional body mesh. The
  anchor retains 56 elements and the strip contains 38. Combined triangle
  counts are 9,024 near and 2,256 far, unchanged from the earlier pair.
  Each moving sample describes those same 38 elements in the merged
  mesh. The last transform is identity for every element.
* Frame 82 matches the existing moving silhouette. The first section
  remains attached at one end. The loose length contacts at 96 and the
  hanging length at 97. Two stereo cues follow those frames. The largest
  coordinate change between 123 and 124 is 1.48 mm to two decimal places
  in the bake. The free length and tip sit 3 mm above this sampled
  street at rest. This is an offline solve on the local grade. The same
  result on a slope or after a different stop needs a new ground fit.
* `Contact/Vale_scrape_ash.png` and [its record](aftermath_mask.json)
  describe a linear RGB mask over 12 m square in original vehicle space.
  Red darkens the dragged surface and green exposes lighter aggregate.
  Blue is a separate carbon footprint for the burnt alternative. The
  image is 512 × 512 and costs 768 KiB as raw RGB8 before mipmaps. The
  orientation check reads the PNG back against the procedural field.
  The grey ash shader and extra surface mixes are staging examples.
* The [art brief](../../../docs/art/claude-brief.md) requests the real
  state transitions, visibility, camera return and combined load test.
  There is no runtime performance measurement here. Keep gameplay in the sim.

## Rebuild in a fresh private staging tree

Use the prerequisites, support checkouts and PowerShell variables from
[VALE_TAKE.md](VALE_TAKE.md). Keep its original frames, depth, lighting
plates, sounds and all original private inputs. Run in this worktree.
The new motion pass replaces a rectangular region of both colour and
depth in the original render before applying the original surface dust.
The compositor rejects changed geometry in the feathered border. One
white balance is applied across every still and clip. The two camera
heights can run independently. Output folders for the renders, kit and
mask are create-only.

```powershell
$study = Join-Path $root 'Aftermath'
New-Item -ItemType Directory -Path $study -ErrorAction Stop
& $blender @batch "$code/aftermath_bake.py" -- $court $vehicles "$study/Kit"
if ($LASTEXITCODE) { throw 'Body or movement changed' }
python -B "$code/aftermath_mask.py" export "$study/Contact"
if ($LASTEXITCODE) { throw 'Mask export failed' }
python -B "$code/aftermath_mask.py" verify "$study/Contact"
if ($LASTEXITCODE) { throw 'Check the recorded mask' }
python -B -c "import sys,pathlib; sys.path.insert(0,sys.argv[1]); import vale_take_sound as v; v.render(*map(pathlib.Path,sys.argv[2:]),variant='aftermath')" $code $root $work $vehicles $street
if ($LASTEXITCODE) { throw 'Guide mix failed' }
foreach ($h in 40,150) {
    & $blender @batch "$code/aftermath_scene.py" -- @deps "$study/still$h" $h 10 sun cloud
    if ($LASTEXITCODE) { throw 'Lighting or pose failed' }
    & $blender @batch "$code/aftermath_scene.py" -- @deps "$study/move$h" $h 5 move
    if ($LASTEXITCODE) { throw 'Release animation failed' }
    foreach ($pass in 'stills','clip') {
        python -B "$code/aftermath_compose.py" $pass $study $street $h $ffmpeg
        if ($LASTEXITCODE) { throw 'Composition failed' }
    }
}
python -B "$code/aftermath_review.py" verify $study $fire $ffmpeg
if ($LASTEXITCODE) { throw 'Review failed' }
```

Check the output under `light` and compare `candidate.json` with
[the selected record](aftermath_review.json). For a replacement release,
review any changed bytes and update both the selection and the matching
gallery hash. Run the final command with `publish` in place of `verify`.
The publisher requires the matching private gallery and verifies a
write-once copy under `review` in an isolated Python process before
replacing the page. Refresh #971 and run
`node tools/art/court/check_aftermath_gallery.cjs <absolute-path-to-index.html>`
with Playwright and Edge. Keep all photos, rendered files and exports private.
