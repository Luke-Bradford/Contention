# Cargo truck bodywork at the Vale junction

15 December 2026 · #916 · Private Motorpool study for #907

Open the local art gallery and choose **Bodywork**. Pause on Door or After.
Switch to 40 m and 150 m for the corresponding stills. These use the zoom
bands and field of view in the game configuration. The close film is an
inspection camera. The game-height views are six stills per height on the
same Blender street. The animation is silent and has no damage bars.
The earlier **Battle review** is an Unreal diagnostic on map 01.

## What the study establishes

Three staged contacts remove the near side pane and mirror, tear away a
wheel arch and buckle the cab as the door swings off. The mesh actually
opens. Look for the exposed seat, glass still caught in the windscreen
frame, the missing panel over the wheel and the door lying face up.
Debris shadows and dust are rendered with the scene. The truck stays
cold so the damage remains visible.

The cab opening reads at 40 m. At 150 m the lost door is easy to miss,
especially against dark asphalt. This fails the distance test on its own.
For the next proof, pair movement and a changed stance with the correct
state, compare a damaged survivor against a cold wreck, and judge the
aftermath again. Do not give a functioning truck a wreck indicator or a
decorative fire to solve this. There is no live verdict yet.

## Engine handoff

Private files are under `Saved/Court/Organic/Bodywork/Cab`. The public
[kit record](bodywork.json) pins six FBXs and the motion file. Validate
with [bodywork_rules.py](bodywork_rules.py) before an import. Keep the
other #916 and combat deliveries intact.

- Use this with the corresponding Motorpool `adc_logistics` axles and cover.
  The frame **replaces** the formed cab and ladder frame. Never overlay
  a second cab on the original truck or on the older game model.
- At rest use `frame` plus `arch`, `mirror`, `door` and `glass` at the bind
  transforms. The intact frame contains the near windscreen. `glass` is
  the side window. Hide it on break. The door has an empty window frame.
  A bent cab uses `crushed` in place of `frame` after the door is released.
  That substitution includes the broken near windscreen. Suppress
  incompatible states and do not reuse the same opening for a different hit.
- Bind material names to the Motorpool haul texture and preserve the UVs.
  Door, trim, glazing and cab skins need two-sided rendering. On the
  **crushed paint only**, read the red channel of the linear vertex
  colour layer `Wear` as the mix towards dark damaged paint.
- Study transforms are metres, front −Y, quaternion XYZW in Blender
  export axes. Convert position and rotation in the same basis as the
  imported mesh. Check orientation against both the first and last poses.
  `motion.json` contains absolute transforms relative to a stationary
  vehicle origin at 24 samples per second from frame 1. Use shortest-path
  interpolation. Check the first sample against `bind`. Use `study_frames`
  only to reproduce this take. Live transitions need corresponding game
  events. Never drive damage from the frame numbers.
- The short release and door swing are authored. Bullet handles the free
  fall, impacts and settling on a flat plane. The scene places the result
  on an approximate local road grade. The solver omits vehicle collision
  after release. These curves are a stationary reference. Moving vehicles,
  slopes and obstructions need a separate test with world-space release,
  inherited motion and the presentation ground. Keep the original damage
  when the camera or simulation detail changes.
- The detached door, arch and mirror total 920 triangles. Use an existing
  intact representation until a visible event needs parts. Pool at most
  these three moving pieces per example truck, then instance or retire
  the settled debris without restoring the bodywork. The 19 glass shards
  are a close-view study only. The renderer omits them at 150 m. The
  exported kit includes the original pane and no shard actors. The motion
  bake, dust, lights and body rock are visual references. No asset here
  changes movement, cover, sight or fire rules.

Measure actual draw calls, GPU time, frame-time percentiles and memory in
the combined #904 and #907 load case before considering more families.
Triangle counts alone cannot establish that cost.

## Reproducing the study

Requires the original private Motorpool yard and ValeOrganic scenes,
Blender 5.3 and FFmpeg with libx264 and libwebp. Use a fresh staging tree
with the same private inputs. The output directories must be new. Check
the cab topology before remapping any updated model.

```powershell
$a = 'tools/art/court'
$c = 'Saved/Court'
$d = "$c/Organic/Bodywork"
blender -b --factory-startup --disable-autoexec --python-exit-code 1 -P "$a/bodywork_bake.py" -- $c "$d/Cab"
blender -b --factory-startup --disable-autoexec --python-exit-code 1 -P "$a/bodywork_stage.py" -- $c "$d/close" 0
foreach ($h in 40,150) {
    blender -b --factory-startup --disable-autoexec --python-exit-code 1 -P "$a/bodywork_stage.py" -- $c "$d/rt$h" $h 1 22 42 58 75 120
}
python "$a/bodywork_review.py" $d ffmpeg
python -m unittest discover -s $a -p test_bodywork.py
```

Re-import the FBXs and check bounds, slots, UVs, triangle counts and the
Wear layer. Compare each camera and watch the full encoded film. FBX and
render bytes can vary between builds. After reviewing a **new** release,
update the pinned kit index and the mapping of media filenames to SHA-256
in [bodywork_review.json](bodywork_review.json). The original private
delivery remains pinned until the replacement is reviewed.

For the pinned release run `python tools/art/court/bodywork_rules.py
Saved/Court/Organic/Bodywork/Cab`, then `python tools/art/court/bodywork_review.py
Saved/Court/Organic/Bodywork` on the gallery machine. The second command
requires the local gallery index. The #971 publisher checks the generated
page digest and each linked file. Update its pin on a reviewed change
and rebuild the gallery in that checkout. Keep all generated files private.
