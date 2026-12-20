# Ardent suspension on Brodek Vale · 20 Dec 2026 · #916

A rigid plate under both tracks put the rear corner of the right belt
through the bank. This trial keeps the two recorded moves, contact
surfaces and terrain from [Till](TILL.md). It changes the visible
running gear and which parts of the route can receive pressure.

## Runtime handoff

* Trial the intact Run 13 ADC tank only. Match the two private files in
  `Saved/Court/Ride916Kit` against [the release](ride_release.json).
  The single FBX is a LOD0 alternative for the existing intact hull.
  It carries the original triangles, colour and atlas, plus a new UV
  layout. Use the original turret socket in the original hull frame.
  Keep the turret, gun pitch, Spur sheets and Pannier mounts separate.
  Retain the original damaged, immobilised, burnt and thrown parts.
* In [ride.h](ride.h), supply the observed map pose in metres and radians.
  Advance Travel once per visible movement using consecutive interpolated
  poses. A pivot gives opposite travel on the two belts. Reset on cuts,
  hidden units, seeks, new lifetimes and handover to a different mesh.
  Call solve on the drawn ground. Return NaN for unknown samples. On
  failure discard the result and use the prior vehicle path. Never move
  the simulation to suit the art.
* The result supplies the pivot height in metres, pitch and roll in
  radians. Apply the original sign convention for yaw. Use the same
  transform for all fittings. Seat the turret on the tilted ring and
  apply its relative bearing there. Keep the old actor material on
  ordinary hulls. Never use the spinning wheel graph with the new UVs.
* Each side has 77 shoes, seven road wheels, a drive and an idler.
  UV1.U is zero for the rigid body, 1–172 for the moving parts and
  173–186 for the arms. UV2.U and UV3.U hold local X and Z in metres.
  On an arm UV2.U is the weight at the axle. Only the axle end moves.
  Roll the links around the closed path. The seven wheel stops and
  terrain constrain a tensioned lower run. Straight sections span dips.
  This is a geometric fit. It has no sprung mass or force simulation.
* For the material, use the local displacement in
  [ride_material.py](ride_material.py). One float4 per moving part
  holds the X and Z centre and cosine and sine of its tangent. A live
  buffer could use one row per visible tank. The private test packs
  each float4 into two linear RGBA8 texels and addresses recorded
  rows by tick. Keep that playback texture out of battle content.
* [ride_contact.h](ride_contact.h) visits absolute 16 px/m Tread
  texels under oriented shoes. Check the receiver and viewer rules
  from [Tread](TREAD.md) at each sample. Apply support to incoming
  ink before retaining it. Never let unsupported texels erase prior
  visible damage. The fully observed single-drive study intersects
  the saved layer with maximum support over the drive. It cannot
  distinguish repeated passes over the same pixel. Existing foliage
  also responds to hull contact between the belts.

## Reproduce privately

1. Prepare the [Till](TILL.md) drives and two clean disposable Unreal
   projects below the same scratch root `$d`. Keep the shared editor
   lock with a full minute clear between commandlets. Use the same
   `$a`, MSVC developer shell, NumPy and Pillow. With Blender 5.3
   build the alternate mesh or use the verified kit as `$kit`.
   Blender assigns fresh object IDs and times. Compare the vertex
   layout and triangle counts on rebuild. The importer pins the
   delivered FBX bytes. The release bake requires Windows and the
   MSVC 19.52.37029 x64 compiler pinned in `ride_bake.py`. It compiles
   this checkout's reader in a temporary directory for both outputs.
   The release machine used Python 3.14.4, NumPy 2.5.5 and Pillow 13.0.
   Keep the output hash checks when updating tools. Portable C++ tests
   exercise the geometry without claiming byte equivalence across
   math libraries or PNG encoders.

   ```powershell
   $kit = "Saved/Court/Ride916Kit"
   $glb = "D:/Contention/work/assets-r13-army/assets/adc_mbt/intact_lod0.glb"
   blender -b --factory-startup --python-exit-code 1 --python "$a/ride_bind.py" -- $glb "$d/Rebuilt"
   blender -b --factory-startup --python-exit-code 1 --python "$a/ride_bind.py" -- --reopen $kit "$d/readback.npz"
   New-Item -ItemType Directory -Path "$d/Poses"
   python -B "$a/ride_bake.py" Saved/Court/Organic "$d/Drive" "$d/Poses/Road"
   python -B "$a/ride_bake.py" Saved/Court/Organic "$d/Trample" "$d/Poses/Field"
   foreach ($route in @("Road","Field")) {
       python -B "$a/ride_check.py" Saved/Court/Organic "$d/Poses/$route" "$d/readback.npz"
   }
   python -B -m unittest discover -s tools/art -p test_ride.py
   python -B -m unittest discover -s $a -p test_ride_bake.py
   ```

2. In Unreal Python with absolute pathlib paths call
   `ride_study.record(root, fields, kit, output, moving=True)`.
   Here root is the scratch directory, fields is Till916Kit, kit
   is Ride916Kit and output is a fresh folder. Repeat with another
   project, a different output and `fallow=True`. Discard each
   project after use. The trial modifies the material in memory.
   The two sets of final frames share a contact mask per route.
   Stock is the prior body. Ride uses the alternate hull. Open
   hides both sets of side sheets for inspection. Tick and Move
   are diagnostic frames with the final ground prints turned off.
   The plants still carry the completed passage.

## Geometry results

The Blender round trip retained 43,276 triangles, all 186 moving
bindings and the rigid body. The clearance audit applies the material
math to the imported positions with half-precision UVs. It samples
the actual 2 m triangles at each distinct recorded pose. Each route
covers ticks 100 through 600. The numbers below show the deepest shoe
vertex below the ground in cm.

| Route | Stock peak | Fitted peak | Stock stop | Fitted stop |
| --- | ---: | ---: | ---: | ---: |
| Road via bank | 82.72 | 3.12 | 6.23 | 2.03 |
| Fallow field | 37.36 | 2.93 | 33.31 | 2.41 |

On the road run the lowest rigid hull vertex went from 19.7 cm below
the ground to 30.7 cm above it. The wheels stayed clear of the terrain.
The test checks vertices on the body below 1.1 m, wheels and shoes.
It excludes the arms, separate armour and vegetation. It does not
establish continuous surface clearance between vertices or ticks.
The solver uses 37 samples along each belt at three offsets with up
to three corrections for the rotated plane. A bank pose had only four
shoes within 3 cm at once. Check the weight transfer there in motion.

## Review limits

The two offscreen Unreal 5.8 imports retained all 43,276 triangles.
All 25,157 distinct positions in centimetres rounded to two decimals
matched the game hull. Convert scene units on FBX import and retain
the small faces. The alternate UVs replace the Run 13 pivot and spin
inputs on this hull. The shader moves vertices only. Wheel normals
still refer to the original pose. Check highlights at a grazing angle.

Open **West lane → Watch drive · 5 s** in the private gallery.
It plays the road Move frames 208–308 in order at 20 Hz. Back to
fields restores the still and viewing height. The film is silent.
It shows the pitch change as the tank mounts the bank and turns
onto the lane. The field stills are the preceding Till study.
The film shows no damage, live orders or changing ground layer.

At 40 m the tyre line is clearest on the lane as the tank turns.
It merges into deep shade at the bank. At 150 m the path is clearer
than the mechanism. Do not infer the state of either belt from those
pixels alone. Check the stop and independent turret movement in battle.
The forward set of wheels can rise clear of a dip. Review that with
the visual handover to thrown track and damaged geometry still open.

One MSVC run took 4.98 ms to fit 199 distinct poses on the road and
2.45 ms for 166 in the field. Including projected pressure gave
7.04 and 5.59 ms respectively. These are totals for each recording.
Single offscreen scene draw and readback medians at 40 m went from
7.41 to 7.80 ms on the road and from 6.62 to 7.06 ms in the field.
At 150 m they went from 7.86 to 8.31 and 6.67 to 8.03 ms.
These timings include the scene and the readback stall. They cannot
predict the cost per unit. Measure the live buffer, culling bounds,
screen transitions, visibility cuts and 1% lows across a full battle
before enabling any variant. Keep the simpler distant hull available.
