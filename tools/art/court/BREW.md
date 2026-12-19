# Ammunition fire · #907 and #916

The new layer is a short flash of hot gas above a burning deck. Eight
vents feed one Blender gas solve. The leading face opens quickly,
then the outer pockets cool to soot as the deck fire and smoke take
over. All three fields share one volume and stop at the nearest opaque
surface. This is a precomputed flow with per-wreck variation. The gas
does not solve around vehicle parts, cause casualties or obscure game
sight lines.

## Binding for the Unreal lane

Verify [the delivery](brew_release.json) relative to
`Saved/Court/Brew907`. Install the three packages from `Install/Content`
with their paths intact. Reuse [Hull907](HULL_FIRE.md) and its Roof1035
column dependencies without moving or rebuilding either kit. Keep the
current presentation as fallback if the new set is incomplete.

- Only on a visible, admitted burning wreck with a confirmed
  `brewed_up` event, use `/Game/Bench/Court/Brew/M_Brew` in place of
  the HullFire material for the first 2.25 seconds. Use the same cube,
  Fire socket, wind shear, positive heat and elapsed time as Hull907.
  This replaces the round glow lobes and their follow-on puffs from
  #1159. Avoid stacking the old card or a second gas box over this one.
  Keep the first contact flash, pooled light, sound, hatches, crew and
  thrown parts on the existing timeline.
- The first eleven **per-instance** floats are unchanged. Append the
  three outputs of [event](brew.py) to the instance. Given age `t` in
  seconds and existing stable phase `p` in [0, 1], set
  `s = 5 + 3 * frac(17 * p)`. Float 11 is
  `47 * log(1 + s*t/2.25) / log(1 + s)`. Float 12 is
  `2 * pi * p` radians. Float 13 is `0.81 + 0.19 * frac(11 * p)`,
  negated when `p < 0.5`. The sign mirrors the field. Do not take an
  additional random draw.
- Time starts at the confirmed event, including after a seek or
  visibility change. Never loop. At 2.25 seconds transfer back to
  HullFire at its existing age. If retaining a Brew instance, zero
  the last three slots for ordinary fires and expired events. Rewrite
  all 14 on reuse. A frame of zero alone would reignite the wreck.

## Rebuild in a private stage

Use Blender 5.3 in background mode with `--factory-startup` and
`--python-exit-code 1`. Run `-P brew_gas.py -- <new-cache>` and then
`-P brew_volume.py -- <cache> <new-bake>`. The linear source is a
4096 × 3072 PNG tiled in 16 columns of slices. The volume is
256 × 256 × 192, with 48 frames of 64³ samples. The last is empty.
The solver can differ between builds. Compare a new solve before
changing the pin in `brew_import.py`.

In a blank UE 5.8 SM6 staging project, use the approved copy of the
PNG, `brew_import.run(folder)` and a fresh load with
`brew_import.run(folder, verify=True)`. A run does not replace an
existing Brew folder. The test scripts expect the court and Unreal
Python tools on the import path. Only use disposable blank projects.

## Ardent at close range

[Optional fittings](ardent_release.json) live separately in
`Saved/Court/Ardent916`. The hull adds 6,336 triangles and the turret
6,324 to the intact 49,540 triangle LOD0. Test the two parts on the
ADC tank at 18 and 40 m. Leave the far mesh alone. Measure both the
cost of two extra draws per vehicle and silhouette changes across
a camera transition before integration.

* The parts carry linear vertex paint. Preserve it through import.
  The study uses the Vale soil scan for wear. Its UV projection is
  specific to the study. Compare colour and shadow against the parent.
* Each part follows its own parent at local zero with a local yaw
  of −90 degrees after import. The turret follows traverse independently
  of the hull. On the detached Wreck13 mesh use the Turret socket
  position and its component axes instead, with no yaw correction.
  Test full traverse, gun depression and contact near the hatches.
* These are optional visual fittings. Keep the existing hit surfaces,
  aim and muzzle sockets authoritative. The close study drops the side
  equipment when changing hulls and retains the upper equipment through
  the throw. This leaves a break in continuity for the side plates.
* To rebuild, use Blender with `-P brew_export.py -- <new-output>`.
  The exporter converts the procedural local coordinates to kit axes.
  Re-import and check against the original anchors before changing pins.

## Camera study

The short film uses a staged hit with fixed outcome. It is separate
from the #1159 and #1162 battle captures on the local page. The
follow-up test is the live vehicle sequence with the same camera,
weather, seed, culling and light budget. Measure several simultaneous
kills and the return to steady burning at both heights before sign-off.

1. Build `brew_study.cpp` as C++20 and pass the Steel907 Mesh folder
   and a new output file `steel.txt`. The trace supplies the contact
   and the short burst of exterior sparks against the intact tank.
2. Place the disposable project in `Saved/Court/<study>/Stage1` as
   `Reload.uproject` and `steel.txt` in `Saved/Court/<study>`. Use physical
   copies of the assets. The loader rejects linked Content and expects
   a blank untitled level. Include Brew, Hull907, [Steel907](STEEL.md),
   [Eject904](EJECT.md), the ADC tank and Wreck13 parts, Vale ground
   and dressing. Call `brew_study.record(root, hull, dest)` with
   absolute Path objects for the trace directory, Hull907 and a new
   output directory. The study changes only the in-memory Vale, vehicle
   and plant materials. It rebuilds the staged Nanite meshes without streaming. It does not save
   the packages. Exit without saving the transient world. All the
   placements, lighting, [loose metal](brew_fragments.py) and
   [rut profile](brew_track.py) belong to
   the test scene. [Planting and surface detail](brew_field.py) follow
   the bank, verge, field edge and wheel grooves. The local strip uses
   its own coordinates and cannot be applied across Vale as a tile.
   The pose, soil strikes, seed heads and [paint loss](brew_finish.py)
   are visual studies. The initial hit follows the measured plate.
   The hull swap approximates the surviving livery. The fixed turret
   landing was checked against this ground profile only. The tip of the
   barrel briefly leaves the 18 m frame during the throw. Check the arc
   at 40 m. The close view is for the intact fittings and the impact.
3. `python brew_sound.py <work> <output> 98` uses the existing pinned
   game cuts in the work directory for a separate stereo mix. The
   final argument is the landing frame. Downsample the 2880 × 1620
   renders to 1920 × 1080 at 30 fps with the corresponding WAV using
   `python brew_encode.py <dest> <ffmpeg> 18 40 150`. Put the WAVs in
   the parent of `<dest>`. Keep media and solver caches out of git.
