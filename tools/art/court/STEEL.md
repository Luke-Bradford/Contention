# Armour strikes at the drawn surface

18 December 2026 · #904, #907 and #916 · private UE 5.8 handoff

A shot into an intact ADC tank at 120 cm height can stop at the old
180 cm aim radius while the visible nose is 374.1 cm from the centre.
The effect then starts inside the tank. At broadside the same radius
can put it in the air. This kit places the flash, sparks and start of a
possible deflection at one point on the drawn vehicle.

## Battle binding requested

Use this only for a visible, **paired and confirmed** bounce or penetration.
The simulation owns the verdict. The kit does not classify armour from
a model, infer a second hit or change game state. Keep fog of war, range
culling, priorities, exposure and sound limits in the presenter.

1. Verify [the local file hashes](steel_release.json). The paths in
   `sha256` are relative to `Saved/Court/Steel907`. The source hashes
   refer to the project's `Content`. Keep `M_Strike` under
   `/Game/Bench/Court/Steel`. Cook the twelve mesh tables and the four
   pivot rows in `Mesh/trunnions.txt` through the host's normal asset path.
   If geometry, verdict or pairing is missing, keep existing playback.
2. At load, share one [Steel::Mesh](steel_surface.h) per table.
   `load(bytes)` takes a span of uint8 and builds a bounding volume tree.
   Each little-endian table contains two uint32 counts (vertices, indices),
   packed float32 XYZ in cm then uint32 triangle indices. Read the trunnion
   X and Z in cm by exact turret name. Select the correct vehicle family
   and driving pose, including the matching damaged turret and gun.
3. At arrival use the actual component pivots, unit axes, slew and pitch.
   X forward, Y right, Z up. Unit scale. Pass the final **incoming** line
   before any correction. For the old horizontal 180 cm offset only, use
   `EndPoint::placeholder180`. It can extend to the closest horizontal
   approach to the hull origin. Use `EndPoint::exact` for finite segments,
   including all obstruction checks. No query on a miss or a cover event.

```cpp
using namespace CourtDoor::Steel;
Tank tank{bodyMesh, bodyPose, turretMesh, turretPose, gunMesh,
          pitched(turretPose, pivotXcm, pivotZcm, gunPitchDegrees)};
Face face;
Part struck = tank.trace(face, from, end, endKind);
```

4. On success, place the terminal tracer, visual impact and permitted
   impact sound at `face.point`. Keep the event clock and apply listener
   delay once. For a [split light vehicle](HIT_CONTINUITY.md) reuse
   `Face{hit.point,hit.normal}` from a confirmed plate arrival instead.
   Never manufacture a plate from a window or a missing door.
5. Call [Burst::start](steel_strike.h) once per admitted response.
   Pass the face, original travel vector, velocity at the hit in cm/s,
   verdict, look, stable cosmetic seed, existing ricochet chance result
   and a visual clearance callback. Use the matching row of
   `data/vfx.json` for diameter (puff_m × impact_scale × 100), life
   in seconds and linear RGB. Do not roll again. Keep the existing
   penetration light and smoke at the resolved point. Preserve the
   vehicle's confirmed damage and any [panel mark](PLATE_SCARS.md).
6. The callback takes two world points in cm. Return true only on a
   clear segment. Check the target itself, visible ground and known
   obstructions. Do not query hidden units. An outgoing ray can clear
   one plate and meet another part of the same vehicle. Each short
   spark checks three chords under drag and gravity, cutting its life
   at the start of a blocked interval. This samples static geometry at
   arrival. Thin obstacles between chords and later motion can diverge.
7. If `burst.ricochet`, use the existing half-bright tracer from the
   impact to `burst.endpoint` for 0.3 s. The reflected direction picks the
   side within the [§3.3 envelope](../../../docs/design/combat-vfx.md).
   Keep only the local response if no outward path fits. Do not also play
   the old random streak or sparks.
8. Each frame, call `burst.draw(items, ageSeconds)` with an array of
   `Burst::capacity` draws. Use only the returned prefix. Retire old slots.
   Use one unshadowed, collision-free ISM batch of 100 cm engine cubes
   with `M_Strike`. Supply centre in cm, basis columns, scale and all
   four floats per instance. The additive shader uses a soft ellipsoid
   clipped to opaque depth. The contact and shavings stay in the world.
   No delayed replay on camera return. The response does not add a
   permanent mark on the tank.

## Pitch alignment for #1081

The intact UV1 rotation centre in Unreal is (146,60) cm in turret XZ.
The physical pivot in [muzzle.py](muzzle.py) and the current Bore table
uses (146,40). The ADC and EDP damaged rotation centres have Z of
69.051 and 66.151 cm respectively. The exported material reads UV1 as
imported. At +12° the two intact pivots move the muzzle lip about 4.16 cm
apart along X. Keep the rest geometry unchanged and rotate **both** the
rest pivot and lip around the imported centre when deriving the live axis.
Alternatively coordinate a UV correction and regenerate the tables together.
The delivered Bore assets and engine sources are unchanged.

## Reproduce

In a clean private project, stage the eight Run 13 tank packages, their
material dependencies and Vale metalling. Put `tools/art/court` and
`tools/unreal` on the Python path. Use the shared editor lock and full
60 second gap. Use new paths on each export.

* `steel_extract.extract(meshFolder)` takes all LOD 0 hull sections and
  separates the turret's pitching faces by UV2. `steel_import.run()`
  creates the material. Reopen with `steel_import.run(verify=True)`.
* Build [test_steel.cpp](test_steel.cpp) as C++20. Running with no
  arguments uses synthetic cases. Pass the mesh folder and two new
  output filenames for contact and bore traces. In Unreal call
  `steel_gpu.run(contactPath, bore=borePath)` and separately
  `steel_gpu.run(contactPath, timing=True)`. Python paths are Path objects.

## Evidence on base 1fd229c plus this patch

MSVC, four shapes, horizontal bearings 0–359° and inclinations −5°, 0°
and 5°. All 4,320 rays found the tank. Relative to the placeholder
radius, 804 stopped short and 3,492 ended too deep (0.1 cm tolerance).
The largest horizontal correction was 231.09 cm. With tracer admission
forced on, 874 directions passed the angle test and 420 also cleared
the target and ground. These counts describe the sweep only.

The private camera check used 16 lines across both factions and both
driving states. Each used both verdicts at impact scale 1 with seeds
700–715. A separate pitch check covered 24 barrel stations at −5°,
0° and +12° using the actual material. The largest absolute depth error
rounded to 0.004 cm. Both intact guns obscured the initial small nose
flash from the front. Slewing 55° exposed it at the same contact.

D3D12 SM6, 161 by 129 crop at 1920-wide 50° horizontal field of view,
pitches −42.17779° and −52.78174°. Pixels changing by over .01 in
linear red at 40 ms, against the same tank without the response.

| Contact | 40 m | 150 m |
| --- | ---: | ---: |
| Bounce | 33–193 | 3–24 |
| Penetration | 407–740 | 42–70 |

In the final reload, 30 simultaneous responses on ten tanks used 278
instances at 40 ms. At 1920 by 1080 each of three runs per height used
six warmups and 34 alternating pairs. Median extra scene capture plus
synchronous readback ranged from 0.178 to 0.260 ms at 40 m and 0.192
to 0.237 ms at 150 m. An earlier 40 m run reached 0.537 ms. These numbers
exclude CPU admission, the long tracer, audio and gameplay. Separately,
the final private C++ sweep of 4,320 contacts, burst preparation and
path checks took 106 ms in total with MSVC /O2 on the staging machine.
It used seed equal to bearing in degrees, no active engagement or other
occluders and preloaded trees.

Still open are firing and sound timing, the host tracer, intervening
cover, moving targets, visibility, wreck transitions and sustained cost
in a live engagement. The measurements show contact and separation of
signals. Visual acceptance remains with the PO.
