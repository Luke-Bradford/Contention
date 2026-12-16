# Vehicle combat by the Vale shop · 15 December 2026

Open **Vehicle combat** on the main local gallery at `Saved/Art/index.html`.
Play once at 40 m with sound. Pause on **Impact**, switch A and B, then
compare **End** at 150 m. Use **Inspect the cab** for the earlier close
study of the opening, door and fire. Both pages return to the main gallery.

This is a 7.5 second Blender staging comparison. The focus is continuity
from a visible source on the right to the surface struck, the material
coming away and the state left behind. Hide the HUD and ask which truck
can still move, where the last impact landed and what changed on the road.

## Look for these events

The clocks start at frame zero, with 24 frames per second.

| Frames | A · stops | B · carries on |
| --- | --- | --- |
| 0–37 | Truck approaches the shop | Same approach |
| 38–40 | First flash, travel, glass breaks | Same |
| 55–57 | Second flash, travel, arch releases | Same |
| 64 and 72 | Mirror then arch reach the road | Same |
| 70–73 | Third flash, travel, door releases and the cab folds | Strike on tarmac, chips and mark on the ground |
| 95 | Door hits the shoulder | Damaged truck continues with its door attached |
| 100–179 | Fire grows in the opening and reaches the road | Truck turns into the lane beside the shop, no fire |
| Last frame | Lost parts remain where they fell | Mirror and arch stay behind |

The first 58 frames use one render per height. The same graded street,
lighting and lens carry through the split. At 40 m the initial glass and
mirror are brief. Watch the empty arch and the door separating. The tree
makes the loose metal hard to pick out on the shoulder. At 150 m judge
movement, the last contact, the smoke and the persistent silhouette.
Individual fragments are too small to count. The shop and ground remain
coarse in this stage. The fixed source, short stylised travel cue, staged
light pulses and simplified road contact need comparison in live play.

## Engine handoff

The game owns outcome, event order, timestamps, contacts, visibility and
persistence. Use actual game events and vehicle transforms in battle.
All numbers here serve only to align a reference playback. Never infer
another hit or a fire from the art. Do not grant cosmetic chips collision
or use a rendered column to change who can see a unit.

The camera uses the configured 50 degree horizontal field of view, 16 by 9,
and game zoom bands. Look at (515.193, 494.220, 11.901) in art map metres.
The two eyes are (471.362, 488.935, 51.901) and (402.081, 480.581, 161.901).
Convert map metres with (100x, -100y, 100z) for the engine.

* `Saved/Court/Organic/Exchange/Timing/{stopped,moving}.json` has absolute
  map positions for the source **vehicle origin** and the visible contacts.
  The light origin is offset from that vehicle in `exchange.carrier`.
  The cue sheets also give the truck assembly origin and the reference
  path before suspension movement. Check `exchange_takes.json` first.
* Body and detached poses use metres then quaternion x, y, z, w in the
  [original cab](BODYWORK.md) export axes. Forward is local negative Y.
  The basis stays fixed on the graded road at the original assembly.
  The body array begins at zero. Each piece array starts on its own
  `release` frame and already includes motion inherited on separation.
  Do not parent it to the departing truck or add the truck motion twice.
  The landing sound uses the first reimported mesh vertex within 12 mm
  of the road plane after separation. Fine particles use a simple bounce.
* A uses the [cab volumes and scorch](CAB_FIRE.md). B keeps the damaged
  survivor cold. The third contact is on the road in B. Give it the
  road sound and leave the dark mark there, even after the truck turns.
* Each stereo mix follows the same clock. The engine moves across the
  picture. The source report comes from the right. Contact and loose
  parts sound on the truck side. The 150 m mix is narrower and softer.
  The recorded CC0 cuts are from the existing #802 and #353 deliveries
  in the audio register. See `exchange_audio.json` for hashes of the WAVs.
  The glass ringing and fire bed are generated here. No additional imports.

## Rebuild privately

Use a separate empty Exchange directory beside the prior Organic deliveries.
Keep previous releases intact. From the repository root with those inputs,
Blender 5.3, Python with NumPy and Pillow, and FFmpeg with FFprobe beside it,
run the following in PowerShell. Set the three executable and work paths
for the local machine. The work root contains `802/wav` and `353/wav2`.

```powershell
$blender = 'D:/Contention/tools/blender-5.3.0-windows-x64/blender.exe'
$ffmpeg = 'D:/Contention/tools/ffmpeg/ffmpeg-9.1-essentials_build/bin/ffmpeg.exe'
$work = 'D:/Contention/work'
$folder = 'Saved/Court/Organic/Exchange'
& $blender -b --factory-startup --disable-autoexec --python-exit-code 1 -P tools/art/court/exchange_tracks.py -- $folder
if ($LASTEXITCODE) { throw 'Track export failed' }
foreach ($height in 40,150) {
    foreach ($take in 'stopped','moving') {
        & $blender -b -t 8 --factory-startup --disable-autoexec --python-exit-code 1 -P tools/art/court/exchange.py -- Saved/Court $take $height "$take$height"
        if ($LASTEXITCODE) { throw 'Render failed' }
    }
}
python -B tools/art/court/exchange_review.py $folder $work $ffmpeg
python -B tools/art/court/exchange_proof.py $folder $work $ffmpeg
python -B -m unittest discover -s tools/art/court -p "test_exchange*.py"
```

The encoder checks the full 40 m frames and the moving region in the 150 m
view. Only the outer village is held still in that view. It verifies both
streams and decodes every file before releasing the four films together.
The proof checks decoded audio against the mix, flash, travel and contact
windows in the delivered pictures, the common approach and distinct endings.
It cannot establish whether the effect feels convincing.

Inspect the four films privately. Match their SHA-256 values against
`exchange_review.json`. Re-encodes on another machine can differ. Review
and pin a new set together if it changes. With the earlier cab release and
gallery installed, run `python -B tools/art/court/exchange_review.py $folder`.
Pin the resulting page digest in the gallery publisher and refresh the
collection. Run `node tools/art/court/check_exchange_gallery.cjs` from
the repo root with Playwright and Edge. Check the entry and both routes
home before giving out a review link. Commit only source and records.

## Still open

Obtain both live outcomes with sound and no HUD. Verify on return after
camera movement, at normal speed, and under simultaneous fire with many
units in view. Measure timings, memory, overdraw and audio voices with
the Unreal lane. Offline render times say nothing about the frame budget.
Record the PO verdict against the battle capture before closing this item.
