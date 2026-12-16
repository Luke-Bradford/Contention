# Brodek Vale effects review

Open `Saved/Art/index.html` and select **Effects**. The four silent, eight-second
studies show the pickup, cargo truck, armoured vehicle and cottage. A single
720p film loads on selection. The media controls allow seeking and pausing.
Replay starts from the clean frame. Half speed helps inspect the first flash.
Back or Escape restores the previous comparison or gallery selection.

Each shot uses two Cycles passes of the same local 3D asset, projected particles,
the existing game flipbooks, animated light spill, smoke drift and local scorch.
The cottage silhouette mask is specific to its locked camera. Moving that camera
requires checking the window and mask together. The vehicles use the Motorpool
verge with Vale planting. The house is the west_4 Farmsteads mesh in Vale.
These are staged timing and lighting studies. No runtime damage, mesh deformation,
gameplay outcomes or in-engine performance are demonstrated. The smoke
uses the fallback colour channel. Niagara lighting and scene depth need their
own in-battle comparison.

## Rebuild privately

Use Blender 5.3, Python with NumPy and Pillow, and FFmpeg with libx264.
Use new output folders. The local Farmsteads scripts and the CC0 library
are the ones used for the Vale comparison. From the repository root run

```powershell
$art = 'tools/art/court'
$court = 'Saved/Court'
$farm = "$court/916-farmsteads/tools/art/court"
$env:CONTENTION_CC0 = 'D:/Contention/tools/cc0/ambientcg'
blender -b --factory-startup --disable-autoexec --python-exit-code 1 -P "$art/scene_lighting.py" -- $court $farm "$court/Organic/SceneTrial"
python "$art/scene_reel.py" $court "$court/Organic/SceneTrial" "$court/Organic/ReelTrial"
```

Use `--encoder` for an explicit FFmpeg path. Use `--stills` with a separate
output folder to inspect representative frames before encoding. The encoder
checks the three combat manifests, the referenced main atlas files, the outer
tile pixels and the final non-looping frames. It records film hashes, sizes
and the sampled atlas hashes in reel.json. The recorded atlas hashes document
the build inputs. The offline encoder caches up to twelve decoded RGBA sheets
(192 MiB of pixel data) and releases the cache between scenes. Playback
needs only the movies and release record.

After visual review, publish the folder as `Saved/Court/Organic/Reel` and copy
its reel.json into `tools/art/court/scene_release.json`. The gallery checks the
record and all four movies before replacing its index. Leave the entire Reel
folder absent to publish a catalogue without videos. Refresh the three old
standalone HTML inspectors and gallery with

```powershell
python tools/art/court/scene_review.py Saved/Court/Combat
python tools/art/court/showcase.py
node tools/art/court/check_scene_gallery.cjs
```

The last command requires Playwright, Edge and the full local 15 December
review set. The standalone pages open paused and load one sheet. They support
scrubbing, quarter speed, playback according to clip duration, a display gamma
approximation for emissive RGB and links to the gallery and staged scenes.
The original texture, geometry and engine handoffs stay unchanged.
