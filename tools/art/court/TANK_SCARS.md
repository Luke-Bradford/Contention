# Persistent tank hits

18 December 2026 · #907 and #916 · private UE 5.8 stage

A confirmed bounce strips paint along the shot's path. A penetration
leaves a dark pit, exposed rim and a broader scorch. Pitch lifts the
mark on the gun. After turret separation, the scar moves with the
surviving part. A lost plate takes its mark with it. This is surface
wear. It makes no geometric hole, produces no fragments and cannot
decide a hit, a fire or the fate of the vehicle.

## Battle handoff

1. Check [the pins](patina_release.json) against the local delivery
   `Saved/Court/Patina907`, the project's `Content` and the separate
   [char finish](wreck_char_release.json). Check the [driving tables](steel_release.json)
   too. The data depends on those exact triangle orders. Skip this
   layer if a family, mesh, bank or material is missing or mismatched.
2. Add the delivered `patina_map.h` to the private include path alongside
   [tank_scars.h](tank_scars.h). Keep one `Scars::History` per vehicle.
   Use the immutable generated `Scars::adc` or `Scars::edp` bank.
   Give the vehicle a fresh nonzero lifetime key on spawn and reset
   both components on reuse. Keep the history across a visibility cull.
   Use the current fog and event admission rules.
3. For each paired armour verdict, pass the [strike](STEEL.md) contact
   from the pre-swap mesh, including the gun's material pitch. Use the
   incoming travel vector. Supply a visual radius in cm, 0.25 to 14.
   The probe uses 10 on armour and 4 on a gun. Process once, in order.
   The nonzero sequence is per lifetime. A rejected event consumes
   its number. There is no extra trace.

```cpp
using namespace CourtDoor::Steel;
// Once at spawn, with patina_map.h included
Scars::History history;
history.reset(lifetime, isAdc ? Scars::adc : Scars::edp);
// At a confirmed arrival on the existing driving mesh
history.record(lifetime, sequence, tank, struck, face, end-from, verdict, radiusCm);
// When the rendered state changes
history.advance(nextState);
auto bodyData = history.pack(Scars::Piece::lower);
auto headData = history.pack(Scars::Piece::upper);
```

4. Advance with the actual render state. Start at `intact`. Use
   `damaged` for the immobilised driving pair, `burnt` for burnt and
   seated, `disabled` for disabled and disabled_seated, `separated`
   for turret_off and detached. The damaged pair can go to disabled
   or separated. Either seated wreck can separate. A reverse transition
   needs a reset and replay. Republish both arrays on a change of mesh.
   Leave the lower data on the hull and give the upper data to the new
   turret component, even in flight. Clear the old component.
5. Keep the three delivered materials in `/Game/Bench/Court/Patina`.
   Only override the painted slot on a marked component. Use the
   appropriate `M_Patina_adc` or `M_Patina_edp` while driving, including
   `Dist` and `GunPitch` on the dynamic instance. Use `M_Patina_char` on
   the wreck. Preserve hidden slots. Reserve primitive floats 0–31
   exclusively on those components and write the full array including
   zeros. Restore the original material when empty. No per-frame mark
   updates are needed on a moving vehicle.

Each piece has four slots. A scrape cannot evict a penetration.
Each slot contains the rest position in cm, signed radius, unit normal
and in-plane angle in radians. Positive radii denote penetrations.
The gun adds 10 to the angle. The driving shader uses UV2 to separate
the gun from its mount. Wrecks have static geometry and use depth and
facet direction. A small adjacent coplanar detail can catch the rim.
Wheels, tracks and loose parts outside the authored hull, turret and
weapon get no history. Direct hits after the wreck swap are out of scope.

## Reproduction

* Run [patina_bake.bake](patina_bake.py) in Python with NumPy, the
  Run 13 army root, Wreck1040/Import, Steel907/Mesh and a new header
  path, all as Path objects. The bake joins triangle corners in part
  space before wreck subdivision. It rejects an ambiguous or missing
  driving face if the exact face multiset cannot be reproduced.
* In a clean private project with the pinned source packages, textures
  and char finish, run [patina_extract.extract](patina_extract.py)
  with a fresh directory and [patina_import.run](patina_import.py).
  Respect the shared editor lock and the 60 s gap.
* Compile [test_tank_scars.cpp](test_tank_scars.cpp) as C++20. For
  the private sweep define `COURT_PRIVATE_MBT` and include the court
  and generated header directories. Pass Steel907/Mesh, the extracted
  wreck directory and a new trace path.
* In a fresh process run [patina_gpu.run](patina_gpu.py) with the trace
  and Steel907/Mesh/trunnions.txt as paths. Repeat with `timing=True`
  for the load probe.

## What the stage checked

Base 5f45a93. A grid of vertical rays hit both intact tanks at 6 cm
spacing. Each eligible contact was tested independently in all five
states. The count includes the original state. Results are transfers,
so a single hit can contribute five entries.

| Tank | Retained | Dropped | Maximum plane error |
| --- | ---: | ---: | ---: |
| ADC | 31,990 | 5,205 | 0.000064 cm |
| EDP | 32,428 | 4,787 | 0.000059 cm |

The error is the nearest intersection along a 0.04 cm segment centred
on the mark, using the source triangles. The GPU can simplify those
triangles. A mark is allowed to disappear when its plate disappears.

At 1920-wide pixel scale, UE 5.8 SM6 compared a 71 by 61 crop against
the unmarked base colour. The camera pitches were 42.17779° at 40 m and
52.78174° at 150 m. A pixel counted if the RGB sum changed by more than
0.01. Four sites per tank, both verdicts and five states gave 80 pairs
per height. The upper component turned 13° and driving gun samples used
12° of elevation. Each component was tested separately.

| Height | Driving | Wreck | Gun pixels per sample |
| --- | ---: | ---: | ---: |
| 40 m | 32/32 | 44/48 | 13–28 |
| 150 m | 32/32 | 42/48 | 1–3 |

All ten zero results came from the same EDP turret side fitting. The
seated wreck surface at its centre was about 14 cm behind the expected
point. The shader accepts up to 3.5 cm on a wreck. Extending it to the
next surface would risk transferring damage to another part. The
detached fitting also dropped out at 150 m. All 160 clean and reset
comparisons were unchanged at the same threshold. At 150 m the vehicle
silhouette, lost parts, burn state and smoke still have to carry the read.

A separate 1920 by 1080 test alternated the original and marked finishes
on ten stationary tanks with four occupied slots per component. Each
run took the median of 30 paired draw and synchronous readback
differences after six warmups. The results ranged from −0.004 to
+0.362 ms at 40 m and −0.128 to +0.014 ms at 150 m. The sign changes
show measurement noise. The host still needs battle timing and a check
of motion, lighting, visibility, replay and return to a settled wreck.
