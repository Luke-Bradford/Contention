# Cab fire on the Vale road

15 December 2026 · #916 and #907 · private staging handoff

Open the main local art gallery and choose **Truck damage**. Start at 40 m.
Switch to 150 m at the same moment. **Close** shows the break and the fire
inside the opening. **After fire** shows a separate later state at the
original angle. Select **No fire** for the same three blows without the
burn. The cold study has a five-second close film and six stills per game
height. The burning study has three nine-second films. All are silent
Blender views of a stationary truck. There is no shooter in this take.
**Battle review** remains the separate map 01 Unreal diagnostic.

## What to judge

Watch the mirror and glass leave first. The arch drops. The door swings
out and falls. Only then does the cab begin to smoke and light up. Look
for the windscreen post crossing the flames, flicker on the step and
wheel, falling embers, a separate burning patch and darkening paint.
Compare the cold truck with the later scorched one after the smoke clears.

At 40 m the opening and the road fire are visible. The tree obscures some
debris. At 150 m the burn stands out but the fallen door is easy to miss.
Smoke hides much of the crushed roof. The shot cannot prove a player can
tell a damaged survivor from a cold wreck. It also cannot establish the
state of a moving vehicle, damage spreading through a building, sound,
wind response in battle or frame cost. Keep these items open.

## What the films use

The [bodywork study](BODYWORK.md) supplies geometry, motion and camera
settings. The close camera holds until frame 120, then moves around the
opening. The fixed 1920 × 1080 views use one static full village render
per height. Every frame rerenders the region around the truck in 3D at
the same perspective and pixel scale. The final composite retains the
static village outside that region. The close film is 1280 × 720.
Close and region renders cull small distant dressing. The map mist
compositor is off for the hot study because it washed out nearby smoke.

A 180-cell-high Mantaflow solve uses the crushed cab floor, roof, back and
far wall as obstacles. The door and near window are open. A second,
coarser solve continues the column above the roof. The volumes are lit
in the scene. The road material changes roughness and colour under the
cab. A separate shader darkens truck paint. This is one authored outcome.
The road patch, lamp timing and embers convey the relationship visually.
There is no simulated leak, secondary damage or claim about ignition time.

## Lower-cost candidates for Unreal

The private release lives under `Saved/Court/Organic/CabFire`. Use the
[bodywork kit](bodywork.json) with matching crushed mesh hash and original
front −Y. The following are optional layers for a live comparison with
the existing wreck treatment. The films above use 3D volumes.

- [Assets](cab_fire.json) contains three lamp positions and a 512² linear
  road mask. Read red for wetness, green for soot, blue for the burnt
  edge and alpha for their union. Modulate existing road shading. Orient
  by the recorded axes, conform to the actual ground and leave the mark
  in world space after placement. Retain paint damage when fire stops.
- [Loop](cab_loop.json) contains one linear emissive sheet derived from
  the cab volume. The pivot is inside the opening in **export** metres.
  Test a depth-tested plane aligned to its recorded axes behind the
  pillars. Never disable depth testing. Check for edge-on collapse and
  loss of glow in a camera orbit. Verify the source with a single
  interior light before trying more. Keep it off intact vehicles.
- [Rising](cab_smoke.json) contains a lower-plume sheet and the paired
  six-way responses from the second solve. Use either the sRGB fallback
  or the linear right, left, top and bottom, back, front response data.
  Take opacity once. The mask softens below the existing drifting trail.
  Apply live wind once and check the join from above. Compare against
  the current base column separately to avoid double smoke.
- Both loops are 64 frames at 24 fps, 8 × 8 tiles of 256², top left first.
  Use straight alpha and pivot (0.5, 0.9609375). The last 20 samples
  transition to pre-roll in premultiplied space. The smoke sheets share
  opacity. Check the UV margin through the actual mip chain. Preserve the
  existing [combat deliveries](COMBAT.md) and engine packages.

The art timeline must never drive a gameplay transition. Use authoritative
state and presentation events for the outcome. Test the cold case first.
Measure the actual vehicle, smoke, lights and decals separately. Keep the
distant silhouette and persistent scars if the renderer drops fine detail.

## Reproduction

Use the private Yard and Vale scenes required by BODYWORK.md. Run the
existing cold study first. On the art machine point `$c` at the actual
Court directory. Use a fresh `$d` for a rebuild. The setup below uses
Blender 5.3, FFmpeg, Python, NumPy and Pillow.

```powershell
$a = 'tools/art/court'
$c = 'Saved/Court'
$d = "$c/Organic/CabTrial"
$bg = '-b','-t','8','--factory-startup','--disable-autoexec','--python-exit-code','1'
python "$a/cab_effects.py" "$d/Assets"
blender @bg -P "$a/cab_gas.py" -- "$d/Solve"
blender @bg -P "$a/cab_column.py" -- "$d/Tail"
blender @bg -P "$a/cab_loop.py" -- "$d/Solve/data" "$d/Loop"
blender @bg -P "$a/cab_smoke.py" -- "$d/Tail/data" "$d/Rising"
blender @bg -P "$a/cab_stage.py" -- $c $d "$d/close" 0
foreach ($h in 40,150) {
    blender @bg -P "$a/cab_stage.py" -- $c $d "$d/rt$h" $h 1 58 86 112 145 178 216 217
}
blender @bg -P "$a/cab_stage.py" -- $c $d "$d/tile40" 40 region
blender @bg -P "$a/cab_stage.py" -- $c $d "$d/region150" 150 region
python "$a/cab_review.py" $d ffmpeg
python -m unittest discover -s $a -p 'test_cab*.py'
```

Frame 217 is a separate inspection still. Keep it out of the film.
Encoding uses a temporary directory and reserves a new review folder.
It copies the verified set with exclusive creation and removes its own
partial output on a failed copy.
The renderer checks the road asset against the tracked record before use.
New solver and encoder builds can change bytes. Compare the new films
and new asset records before changing release hashes. Retain the original
release separately.

For the pinned installation with the gallery already built, run
`python tools/art/court/cab_review.py Saved/Court/Organic/CabFire`.
The publisher checks the bodywork kit, both media manifests and all
five new textures before replacing the comparison page. If a file is missing,
this command stops and preserves the previous page. The separate
gallery publisher in #971 checks the page digest and all nineteen media
files when rebuilding navigation. Only that menu can fall back to the
verified cold study. Keep all generated content private.
