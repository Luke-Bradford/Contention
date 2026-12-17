# The EDP truck after a hit · #916 and #907

**17 December 2026 · Blender study on Brodek Vale.** In the private
`Saved/Art/index.html`, choose **Latest → Breakup**. Select **Door**
to freeze the panel in flight and switch the camera between 40 m and
150 m. **Fire** shows the cab and the spot on the road. **Cold wreck**
jumps ahead. The last second holds the result. The **Truck hit** tab
keeps the separate [Unreal Battle test](vale-contact.md).

This tests one stationary truck on the staging street. Both clips use
the same clock and shot list. The gun is out of frame. The three hits,
breakage and ignition are art direction. They do not describe the
autocannon engagement in Battle. There is no new gameplay here.

## What to look for

| Film frame at 30 fps | In the study |
| ---: | --- |
| 23 | The window breaks. At 40 m, 14 moving facets fit the original opening and torn edges remain on the door. |
| 28 | The wing mirror comes away with its two supports. |
| 35–58 | The door swings, separates, hits the road and rolls. Look through the empty cab entrance. |
| 55 and 58 | First mirror and door contacts on the flat test surface. |
| 94 | The first tear exposes supports at the front of the load bed. |
| 117 | The cab buckles. The opening and the loose parts remain. |
| 141–149 | Ragged canvas stays over the rear. The open cab burns and a small fire reaches the road. |
| 150–179 | A cut to the cold state. Wreckage, dark road mark and loose parts persist. |

At 40 m the open entrance, displaced door and change in bed shape are
readable. Smoke hides part of the canopy transition. The fire has a noisy
edge and the canvas still changes in steps. The glass pieces are large
enough to read as plates close up. There is no continuous cloth burn,
fluid runoff or simulated fire spread. At 150 m read the loss of cover
and darkened hull first. Loose glass is omitted at that distance.

## Release for the Unreal lane

Use `Saved/Court/ValeBreak`. Check the ten FBXs and their sidecars
against [the release](../../tools/art/court/vale_break.json). The folder
also contains `contact.json` and `movement.json`. The input is the
intact EDP hull from [the Battle delivery](../../tools/art/court/vale_hauler.json).
Preserve that release as the control. This kit **replaces** it for
one damage history. Never layer it over another whole hull. The earlier
[ADC cab](../../tools/art/court/BODYWORK.md) is a different model.

- Place one of `body` or `burnt`, one of `wheels` or `wheels_far`, and
  one cover from `tilt`, `split` and `spent`. Use the burnt cab only
  for the tested state with pane, mirror and door already gone. Remove
  the pane before moving the door. Do not respawn a detached part on a
  state change, camera switch or return from outside the view.
- Use the original whole hull for undamaged traffic where possible.
  The separate door and mirror begin at their `bind_m` translations.
  The other pieces use the vehicle origin. Use two-sided linear vertex
  paint from `Paint` and the `ContactPaint` slot. Glass needs its own
  material treatment. The study uses partial transparency. Keep
  the fourteen small facets in one transient batch if used.
- Source coordinates are metres with front −Y and up +Z. For the
  [previous import rotation](../../tools/art/court/vale_hauler_import.py),
  map (x,y,z) to 100 × (−y,−x,z) in Unreal centimetres. Transform
  rotation matrices by the same change of basis on both sides.
  The local `sites` points include the exterior of pane, mirror and
  door and the light inside the window. They are relative to the
  vehicle origin even for pieces with a separate pivot.
- `movement.json` stores absolute, vehicle-local XYZ and quaternion
  **WXYZ** in `xyz_wxyz`. Each track has 150 samples. Interpolate
  rotations along the short arc. `glass` contains the local vertices,
  indices and colour for each chip. Freeze the vehicle transform
  at release for this stationary study. A moving trial still needs
  inherited motion. Ground the loose parts against the local rendered
  surface and keep them independent of later hull motion.
- The staged lights use the mirror pivot and small offsets at the cab.
  The delivery's three surface points are independently measured on
  the bound meshes. Repeat the placement test with the posed weapon
  muzzle, tracer endpoint and a *single* impact at the chosen point.
  The combat event owns the outcome and time. Never select a real
  vehicle fate or damage zone from this film or these probes.

| Camera | Intact assembly | Cold assembly including loose pieces |
| --- | ---: | ---: |
| 40 m | 32,818 triangles | 31,268 triangles |
| 150 m | 19,554 triangles | 17,976 triangles |

These counts include wheels. They exclude smoke, street and lighting.
Splitting the truck adds draw work. Benchmark whole versus split,
near versus far, with and without fire on the same replay. Include
the transition frame, peak component counts and several villages in
view. No runtime cost or Unreal import has been verified for this set.

### Why the game shot needs its own comparison

In `ce7b41a` the [vehicle aim point](../../Source/Contention/Private/ContentionVfxComponent.cpp)
uses 1.8 m horizontally towards the shooter and 1.2 m above ground.
For a horizontal approach from the struck side the endpoint lies
outside this truck's maximum half width of 1.428 m. The selected
door strike sits 1.155 m off centre and 1.84 m high. The old aim
point would also miss its position along the length of the truck.
These are local placement checks. The [simulation event](../../simcore/src/world.cpp)
does not identify the three specific damaged parts. The game needs
a reliable connection to a visible shot before applying local
presentation. Without it keep the previous generic response.

## Repeat the private checks

1. Use Blender 5.3 in background mode, with Python exit code 1 on
   script failure. Run [the bake](../../tools/art/court/vale_break_bake.py)
   with `-- <Court> <fresh folder>`. It checks its input digest, bakes
   Bullet after a short authored release and reimports the FBXs. Keep
   regenerated hashes separate. For the existing release run the same
   script with `-- verify <Court>/ValeBreak`.
2. The verifier checks the three outer hits to 0.1 mm. Short inward
   rays sample the backing wall, the pane and the mirror. The burnt
   roof crosses the high probe at 2.56 m, leaving the lower probe at
   2.40 m clear. For each track check every vertex against the flat
   plane and the first sample within 15 mm. Glass contacts span
   frames 46–59. Shards collide with the floor only. The staged road
   uses a second, vertical fit to the street and land beneath each
   piece. This is a presentation check with no simulation collision.
3. Run [the stage](../../tools/art/court/vale_break_stage.py) with
   `-- <Court> <Court>/ValeBreak <output>/clip40 40`. Repeat for
   `clip150 150`. It loads the private Vale scene and the CabFire
   volume sequences. The cab lighting, volume grids and road stain
   move as a group to the EDP window. The earlier solver used the ADC
   cab as an obstacle. A new EDP flow solve remains open. The camera
   uses the game zoom bands with a fixed view of the street. The
   stage culls distant small dressing and locks the light.
4. Run [the encoder](../../tools/art/court/vale_break_film.py) with
   `<Court>/ValeBreak <work> <FFmpeg bin> <output> 40` and then
   `150`. The film holds the intact view to the first impact,
   uses a registered region for the moving centre and returns to a
   full frame for the cold state. The private stereo guide draws
   from the [registered sound bank](../../tools/art/court/exchange_audio.json).
   Three heavy machine gun reports precede the contact cues by three
   frames. Fracture, landing and burn sounds follow the study clock.
   The guide cannot verify the game audio or fill missing gun sets.
