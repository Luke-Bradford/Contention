# Run 13 LTV hit continuity

Art handoff for #916 and #907, 18 December 2026. The C++20 adapter
joins [side contact](DOOR_CONTACT.md), [paint](PLATE_SCARS.md),
[window loss](WINDOW_GLASS.md) and [flight](DOOR_FLIGHT.md).
It has no engine dependencies. The battle binding is still open.

## One lifetime per vehicle

Include [ltv_models.h](ltv_models.h) in a private translation unit with
`tools/art/court` and the three existing directories on the include path
under `Saved/Court` — `Strike907` for door_surfaces.h, `Tumble907` for
door_profiles.h and `Metal907` for plate_sheets.h. Keep the generated
data private. Use the corresponding faction throughout the event.

```cpp
using namespace CourtDoor::Damage;
Vehicle state(isAdc ? adc : edp, lifetime); // retained with the vehicle
```

* Resolve a visible, paired hit once, with the drawn pose at impact.
  Keep the lifetime token stable across culling. Give each new occupant
  a new token. Dispatch in arrival order, including a stable tie break
  for two rounds arriving together. Assign positive sequence numbers in
  that order and preserve them on redelivery. Use 1 through 4294967294
  per lifetime. Reserve zero and the all-ones 32-bit sentinel. A duplicate,
  earlier sequence, invalid index or non-finite motion is ignored without
  advancing the cursor. A valid arrival with no surface still consumes
  its number.
* `state.swap(Body::damaged)` selects the lowered driving kit. Apply
  the killing hit to the pose struck before switching to `burnt`,
  `disabled` or `turret_off`. Death freezes further contacts. A later
  wreck change can still retain the damage. To seek, reconstruct from
  the visible history with one-shot sound muted. Drop obsolete debris.
* In [ContentionVfxComponent](../../../Source/Contention/Private/ContentionVfxComponent.cpp)
  pair the existing hit or resolved missile with its real armour
  contact. Use signed side only on ArmourSide, zero otherwise. Keep
  cover, misses, unpaired and hidden events on their existing path.
  Never apply a second hit from VehicleDamaged. Resolve permission to
  break, bend or shed independently of the optional effect budget.
  Use the actual verdict for a scrape or penetration. Default response
  only locates the impact. Nothing here determines damage from hit count.
* `Arrival` takes world points in UE cm and a nonnegative presentation
  clock in seconds. Only the old 180 cm radial AimPoint can use
  `CourtDoor::End::placeholder180`. Use a finite observed terminal line
  for other hits. Skip the override if the real segment is unavailable.
  No synthetic shot at a window. Supply rigid hull axes, origin, world
  speed there in cm/s and spin in rad/s. The kit handles lean.

```cpp
const Impact result = state.arrive(arrival, motion, response, debris);
```

1. Keep the old effect for `Surface::none`. Otherwise take the tracer
   endpoint, impact and audio from the same world point and clock.
   Hardware gives contact only. On a successful glass loss use the
   crack cue once. Schedule first ground scatter at `landingSeconds`
   and `landing` only for `scattered`. Apply fog and audio budgets.
2. Keep the single hull until `split()`. On a change, paint, swap or
   re-entry, restore all [doors](DOORS.md) together. Read `piece(key)`
   for each key. Hide missing pieces. Apply the returned relative pose
   once under the driving hull or under the corresponding wreck socket.
   Apply Wreck13 yaw on its carrier only. Rebind all 32 paint floats
   and clear old material overrides on component reuse. Preserve the
   original Fire, Smoke and Turret sockets and the sim's turret result.
3. Supply free debris slots only. Glass needs the receiver plane and
   event seed, the loose door a world outward kick. Accept slots only
   for `scattered` or `detached`. Missing budget or an invalid kick
   still leaves the confirmed opening. For flight use the original
   faction's driving bent mesh with the detached key and copied paint.
   Advance its independent flight at 120 Hz on the drawn surface to
   rest or retirement. Keep the pose at rest. Do not reparent on death.
   Preserve the existing vehicle fallback if the split kit is absent.

## Checks

The public [sequence test](test_hit_continuity.cpp) uses a small fixture.
The [test runner](../test_hit_continuity.py) builds and runs it on Linux
or macOS with C++20. With the private includes and `COURT_CONTACTS`,
compilation checks the 96 driving paint corners in hinge space, lowered
mesh identity and shape sides across both families. The optional runtime
sweep also tries to shed all eight real panels in both poses. The [panel landing](PANEL_LANDING.md) check ran
that sweep through the first strike and settling on a flat road.

In UE 5.8 staging on main 46774a1, separate from the C++ tests, a
fixed damage pattern put a missing front door and broken rear pane
on the right and a bent front door and whole rear door on the left.
A detached bent panel lay on the Vale material beside the vehicle.
Both factions used two driving poses and all three wrecks, the latter
cold and with HullFire active. Each range below spans 16 observations
on the facing side. A pixel counts if any scene-linear RGB channel
changed by more than .001 in a 356 by 264 crop at 1920-wide, 50 degree
horizontal field of view. Pitches were -42.17779 and -52.78174 degrees.

| Single change | 40 m | 150 m |
| --- | ---: | ---: |
| Right front door removed | 1436–1581 | 105–125 |
| Right rear pane broken | 244–283 | 15–39 |
| Left front door bent | 1226–1926 | 136–162 |
| Two marks on bent door, 9 cm pit and 6 cm scrape | 40–178 | 3–21 |
| Loose door removed from ground | 1460–1467 | 150 |

After replacing the four panels with whole ones, hiding the assembly
and restoring its damage, zero pixels exceeded the threshold in all
64 comparisons. This checks mesh, material and socket reuse in a fixed
lighting phase. It cannot establish live event timing, motion quality,
sound, performance or whether a player recognises the marks in combat.

### Geometry budget

A separate read of 116 imported meshes in the same private stage used
`get_static_mesh_description(0).get_triangle_count()` and
`get_num_sections(0)`. For five ADC burnt lower bodies, the single
mesh path totals 348,200 source triangles across five sections.
The tested split pattern totals 346,250 across 25 sections. Each wreck
uses a Wreck13 carrier, three surviving panels and a loose driving
door. Retiring all five loose pieces leaves 344,080 and 20 sections.
These counts exclude turrets, glass fragments and fire. Nanite and LOD
selection affect the actual work. Sections do not predict draw calls
or frame time. Keep untouched vehicles on the original hull and measure
the extra components and submissions in battle.
