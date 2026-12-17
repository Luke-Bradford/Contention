# One vehicle from first contact to fire damage

Open `Saved/Art/index.html` and select **Effects**. **Sequence** is a seven
second Blender shot of a staged RPG impact on the ADC cargo truck. **Intact**
and **Damaged** are a fixed inspection pair with the light, gas and airborne
sparks removed. **Unreal** is a separate 15 December #957 capture on map 01.
It does not show this truck or this action. Escape or Back exits the player.

The cargo truck study replaces the four earlier #960 composites in the
gallery. Those files are historical. Do not use them to approve the look.
The inspector pages still allow single-sheet playback and scrubbing.

## What is staged

The hit point, outcome and time to ignition are authored. The same local
point drives an incoming trace, a torn cover and the initial gas source.
The body moves independently of the wheels. A hoop buckles, an animated
shape key deforms the side and five progressively cut covers expose the
load. The cover swaps are discrete. The scorch shader uses distance and
noise. A fragment tumbles, bounces and settles. Its resting position drives
a second inflow after landing. A single 3D Mantaflow bake provides fire and
smoke and Cycles renders every frame in the scene. No atlas or background
plate is used in this shot. The volume does not solve airflow around each
truck part. Neither the progression nor the fragment determines sim damage.

## Reproduce in isolation

Requires the private Motorpool yard, ValeOrganic.blend and #957 engine
capture. Use Blender 5.3, FFmpeg with libx264, Python with Pillow and NumPy.
Use fresh output folders. The selected Blender device is OptiX when available.
The render supports optional frame numbers after the output directory for
quick checks. Only the full render includes the effect-free inspection pair.

```powershell
$art = 'tools/art/court'
$c = 'Saved/Court'
$o = "$c/Organic"
blender -b --factory-startup --disable-autoexec --python-exit-code 1 -P "$art/truck_gas.py" -- "$o/GasTrial"
blender -b --factory-startup --disable-autoexec --python-exit-code 1 -P "$art/truck_stage.py" -- $c "$o/GasTrial/data" "$o/TruckTrial"
blender -b --factory-startup --disable-autoexec --python-exit-code 1 -P "$art/truck_cover.py" -- $c "$o/CoversTrial"
python "$art/truck_release.py" "$o/TruckTrial" D:/Contention/work/957/b/vd_04_burning.png "$o/ReviewTrial"
```

Review all 168 frames, both clean stills and the unchanged Unreal capture.
For the live gallery publish the checked review folder as
`Saved/Court/Organic/TruckDamage` and record release.json as truck_release.json
in this directory. The publisher checks digests, sizes and still formats
before replacing the gallery index. A catalogue without TruckDamage is
allowed. A partial release stops the rebuild. Refresh and test from the root
with the full 15 December review set. The browser test uses Playwright and Edge.

```powershell
python tools/art/court/showcase.py
node tools/art/court/check_scene_gallery.cjs
python -m unittest discover -s tools/art/court -p test_truck.py
```

The separate cover kit lives at `Saved/Court/Organic/TruckCovers`. Compare
covers.json with truck_covers.json before use. Only the six alternate covers
are exported. See the handoff in docs/art/claude-brief.md.
