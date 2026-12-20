# West lane under fire · 20 Dec 2026 · #916

Open `Saved/Art/index.html` on the art machine. **West lane** opens on
**Now**. Compare **Before** at the same height and **Return fire** at
+0.30 s. **Gun down** shows the second observation from the side.
**Fields and drive** leads to the previous study. **Battle tank** stays
separate. All four new views are HUD-free Unreal 5.8 staging frames.

## What happened

The subject and opponent are ordinary spawns at two chosen points on
Brodek Vale with the valley sides, victory rules and map objects. I chose
the pair of runs after observing outcomes on main 2845f75f. Neither tank
was ordered to shoot or take damage. `gun_take.cpp` reads the simulation
at 20 Hz. The view shows the subject alone, at nominal level elevation.
It omits the incoming shot, opponent, death, sound, muzzle flash and HUD.
The fixed dust setting represents the verge under the muzzle. These
captures test gun direction, the immediate response and the surface.

* In seed 4 the tank was immobilised at tick 1. It slewed from about
  -88° to -0.13° and fired at tick 45. At tick 51 the smoke and loose
  earth remain at the shot while the turret is already turning back.
* In seed 5 it was disarmed at tick 1. No return shot in 342 observed
  living ticks. The simulation identifies a loss of ability. Droop,
  exposed sleeve and a tube held back are an interpretation of that
  state. They say nothing about the point struck or the cause of failure.
* The reader checks the observations against this pair, including the
  shot tick, before rendering. A different fight requires new review.
  Part targeting and the design of the crossing remain separate questions.

## Binding for the Unreal lane

1. On the live Run 13 tanks only, take the zero-pitch trunnion and lip
   from the existing [barrel lookup](MUZZLE.md). In turret-local metres
   call [solve](gun_mount.h) on **lip minus trunnion**, the requested
   elevation, the observed disarmed flag and elapsed visible seconds.
   A previously disabled vehicle first revealed in fog uses the settled
   pose. If unsupported, leave the current presentation in place.
2. Keep nominal pitch and yaw separate. Apply the returned yaw **once**
   to the visual turret. Apply the returned pitch to both GunPitch and
   the lip lookup. Preserve the real heading of the hull. Clear transient
   motion on reuse and leave death and detached turret poses alone.
   The damaged meshes have their own baked turn and droop. At level,
   the corrections are about -9.46° yaw and +5.99° pitch on ADC.
   The armed case works without the optional shader.
3. The optional [shader](gun_material.py) keeps the original gun/axle
   movement. Port its local slide on the turret only. SlideCm is
   `-100 * stroke(ageSinceVisibleShot, pose.jam) * pose.local`.
   Use negative shot age before a shot. Only start travel on an admitted
   main-gun shot. It peaks at 36 cm after 0.10 s and returns by 0.65 s.
   The held pose reaches 52 cm and -6.5° over 0.48 s. GunLoss takes
   pose.jam. OnTurret is 1 on the turret, 0 on the hull. The colour
   study includes a dry topcoat. Compose it with existing wear once.
   Keep exactly one launch point for the visual shot, sound and tracer.
   After firing leave the gas and dust at their origins. Translate
   gun-mounted contacts and scars with the tube. The stationary ring
   stays fixed. Never rotate or stretch the simulation to fit a mesh.
4. [Light and soil](gun_light.py) use the [Till](TILL.md) maps and
   [Alder](ALDER.md) plants. Keep the current [Reed](REED.md) detail
   layout, vary fill separately from directional sun, and compare with
   and without the optional Lane mask **before** live traffic. The
   [two local files](gun_release.json) are in `Saved/Court/Gun916Kit`.
   Ruts.png is a linear 2048² mask covering the 128 m square from
   (304,720), 16 pixels/m, +X east and +Y north. Red is relief in metres
   times 1600 plus 128, green damp wear, blue loose material and cover.
   Its red channel changes lighting normals only. Keep the clamp,
   perimeter fade and distance fade. The JSON adds 1,770 local shoulder
   sprays in Reed instance order. These describe **existing farm wear**.
   A live vehicle still needs its own mark on top. Test the extra sample,
   mask memory and stem cost before considering coverage beyond this lane.

## Recheck

Use the repository root and a clean, isolated art project as in [the
field study](FURROW.md). Use the Run 13 tank hulls and turrets including
the immobilised versions for both factions. Add the existing Bore, Reed,
Pannier and Alder installs, the original Vale plants and hedges. Keep
`Saved/Court/Organic`, Furrow916Kit and Till916Kit in place. Use an empty
study folder below `Saved/Court` and the normal editor lock and quiet gap.

* Build Release simcore and compile `tools/art/court/gun_take.cpp` as
  C++20 with `simcore/include` and that library. Run
  `python tools/art/court/gun_observe.py <path-to-exe>` from the repo
  root and save stdout as UTF-8 `gun.txt` under the study folder.
* Rebuild Shoulder via [Reed](REED.md). Copy Gun916Kit into the study as
  Weather. For an independent bake run
  `python tools/art/court/gun_lane.py <fresh-output-folder>` with NumPy
  and Pillow, then compare both hashes. A different encoder may change
  bytes. Use the reviewed files for replay.
* With the private repo and ground variables set as in the field study,
  call `gun_study.record(study_path, unused_output_path)`. The **Before**
  gallery frame is the first, sparse staging pass with corrected aim.
  The final script replays the dressed version. Fitted and Shade isolate
  the light, Shade and Aim isolate the road mask, Ready and Loss isolate
  the disabled gun. Check the reverse angle, the two heights and the
  individual motion frames before proposing a battle binding.

## Limits

In a matched reverse control the diagonal hatching on the road bank
disappeared with contact shadows off and returned after restoration.
The final pass keeps ordinary cast shadows and ambient occlusion.
Recheck with the live sky and the material on the battle terrain.

The front field still reads as a soft, mottled surface. The two isolated
crowns and the hard far parcel edges still need work. The rigid hull fits
a plane through fourteen belt stations. It sinks on the high part of the
bank. The live test needs the [running gear](RIDE.md) check on both
damage states. From some angles a tree obscures the vehicle. At 150 m
the muzzle gas and held pose are easy to miss. The new shader, gallery
and mask are art studies. Battle integration, performance at battle
scale, in-game observation and PO acceptance remain open.
