# Ardent side armour · #916 · 19 December 2026

This is the original moving armour kit and a private Unreal 5.8 test.
**Tank film** now uses the [shorter plates](SPUR.md) at the field
entrance. **Battle tank** remains separate. No sim or live game change.

## What is tied to contact

A hull hit already admitted by the game arrives with its steel verdict. The
presenter tests the segment from the shooter to the **existing visible hull
contact** against the surviving panels in their current poses. A gap or a shot
through an existing aperture leaves the original contact alone. A scrape marks
the outer sheet. The first penetration leaves a torn opening through the two
skins. The cut is a material mask with a dark lip. There is one retained mark
per panel. The first penetration takes priority over later marks.

A caller can grant a loose part and an outward kick on penetration. Only a
successful release hides the mounted instance. Neighbouring sheets swing on
upper pins and hang crooked. The rack stays with the turret. The carrier stays
with the hull. A loose panel keeps the same material and local mark during
flight. The support solver uses the sampled ground. There is no collision
between loose parts, contact with nearby structures or new cover.

In the film the incoming line, penetration verdict, ejection kick, time of
ignition and turret arc are fixed test inputs. The struck panel, contact,
plate motion, settling, hinge response and ground cues come from the C++ run.
The smoke and flame are the existing staged volume. The original turret landing had a
fixed patch of crushed grass. [Keel](KEEL.md) now uses the contacts
of the ring, housing and gun in the film.
The lighting, grass, windrows, fresh tread and the hull's temporary topcoat
are study materials and dressing. Do not stamp this track onto Vale.

## Handoff to the Unreal lane

Use the private folder `Saved/Court/ArdentDamage916/`. Verify the nine root
files against `ardent_damage.json` and the six files under `Install/` against
`ardent_install.json` before use. Packages live at `/Game/Bench/Court/Ardent`.
They reference the existing `/Game/Environment/Vale/T_Ground112_Color` scan.
Keep the previous `Ardent916` intact. Choose one set of fittings per vehicle.

1. Load `plate.raw` once as a Steel mesh. Include the matching generated
   `ardent_shape.h` on the private include path. The physical frame is +X
   forward, centimetres. Pass the driving hull pivot, including when the
   displayed body switches to the wreck. Apply the kit's local -90° yaw to
   every **render** pose. See `ardent_study.py` for the conversion.
2. Keep one `CourtDoor::Ardent::History` per vehicle. Reset with a fresh
   nonzero lifetime and supply increasing nonzero event numbers. Resolve
   the hull face before changing meshes. Feed admitted events in order once.
   Record consumes an event number even if it has no panel effect. Use the
   returned contact for the surface burst only when the index is nonnegative.
   A loose part requires a dedicated inactive Flight. Velocities are cm/s,
   angular velocity is rad/s and kick is an outward change in velocity.
3. Call `advance` with unpaused elapsed seconds, including time out of view.
   Draw surviving panels with `mounted`. Tick loose bodies at 120 Hz against
   the visual surface. Keep the last pose at rest. Keep each plate's mark
   when it leaves its seat and retire loose bodies separately on reset.
   Each batch has six instance floats in order, paint seed, damage code,
   contact X and Z in local cm, heat fraction and longitudinal offset in m.
   Use `Mark::pack` for panels and zero damage on rail and rack.
4. Test retained holes, a later crossing of the hole, intact neighbours,
   loss during motion, slopes, camera return and reset against the **same**
   battle seed. Keep the old fallback until the new mesh and history are
   both available. Use the game destruction event to permit any loss.
   Damage, visibility, fire and penetration decisions remain with the sim.

## Reproduce without private content

From the repository root in a C++20 developer shell with Python and NumPy,
choose a new local output folder under Saved.

```powershell
python -B tools/art/court/ardent_export.py --tables Saved/PlateCheck
cl.exe /nologo /EHsc /std:c++20 /O2 /Itools/art/court /ISaved/PlateCheck /FoSaved/PlateCheck/test.obj /FeSaved/PlateCheck/test.exe tools/art/court/test_ardent_sides.cpp
Saved/PlateCheck/test.exe Saved/PlateCheck/plate.raw
python -B -m unittest discover -s tools/art/court -p test_ardent_panel.py
```

The repository's art test discovery builds and runs the synthetic C++
test in a fresh directory when a C++20 compiler is present. The Linux
validation job requires the compiler. For a standalone run use the commands
above. With the local driving geometry, append `Saved/Court/Steel907/Mesh` to the
test invocation. The test fires at all fourteen positions on a translated
and rotated body and checks the support pose, replay, invalid kick, gap,
hinges and reset. Both versions passed. The original steel trace was also
byte-identical after extracting the shared capture code.

## Private reproduction and checks

- `ardent_export.py` also runs under Blender with `-- <fresh folder>` for a
  new FBX candidate. Keep the pinned release for import. Re-exports can have
  different FBX bytes. In a physical Reload project with the Brew and Bough
  dependencies, use `ardent_import.run(kit)` in a fresh destination. Reload
  into a separate editor run. Observe the shared lock and 60 second gap.
- Generate `grid.raw` with `ardent_ground.py <new path>`. Compile
  `ardent_trace.cpp` as for the test and pass the Steel mesh directory,
  kit, grid and new trace directory. Use `ardent_study.record(root, dest,
  trace)` with the study root containing the private project. Render 180
  frames at 30 Hz for each camera. `brew_sound.py` takes the usual work
  directory, sound destination, turret contact frame 98 and the trace.
  `brew_encode.py` takes the frames directory, ffmpeg path and 40 150 18.
  Place the WAVs one level above the frames directory.
- Reloaded LOD0 matched 664 contact triangles at a worst vertex error below
  0.000006 cm. The release from slot 4 used 53 support points. All 366
  unique panel vertices were checked against the triangulated strip over
  620 samples. Worst intrusion was 0.40 mm rounded up. The pose held from
  tick 228. The three strong ground cues at ticks 71, 90 and 183 after frame
  25 drive both local dust and the sound guide.
- Rail 6,008 triangles, rack 8,216, fourteen plates of 664 each. Total
  23,520 extra LOD0 triangles per tank in three instanced groups. The
  separate ground study adds 48,160 shoulder triangles and 2,624 visible
  landing grass triangles. Neither is a budget for a whole map.
- `ardent_probe.run(root, kit, trace)` timed the capture and one synchronous
  pixel read on a plain floor with 24 tanks, fixed LOD0 and 1920 × 1080.
  Ten warm-up pairs then 36 pairs per pass, alternating order. Median
  paired cost of enabling all three groups was +0.48 and +0.33 ms at
  40 m, +0.32 and +0.17 ms at 150 m. Scene capture includes stalls and
  CPU work. Measure GPU, game thread, resident memory and simultaneous
  releases in battle before deciding the distance cut.

## Visual review still open

The local Ardent class photographs show exposed wheels, torn side sheets
and pale burnt metal. They are different views, useful for material and
shape only. At 40 m the hole in the skirt and loose sheet are legible. At
150 m the turret and plume carry the event. The final turret still lies
level. The crushed area reads weakly under it. The side sheets and lighter
tufts repeat and the turret and running gear still go dark together.
The first light pass hid the running gear. A second produced a repeating
deck pattern. The retained pass lights the near side and breaks up the
finish with a scan. The gate has thicker overlapping growth, but the lane
and two fields still read in bands. Judge against the earlier battle
control and matching aerial references in the live build. PO decision open.
