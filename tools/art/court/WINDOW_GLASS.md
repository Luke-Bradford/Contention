# Window loss on a Run 13 light vehicle · #907 / #916

[Door contact](DOOR_CONTACT.md) already separates a hit on the glass from
a plate strike. On the first confirmed pane loss, swap to the existing
[broken door](DOORS.md), retain its jagged rim, throw a short spray of
glass and leave a small scatter on the street. A second shot through
the opening has no window to break. A low shot that only hits the
plate gets no glass.

## Presenter binding

- [window_glass.h](window_glass.h) uses the side kit and contact from
  the drawn mobile or immobilised hull. Units are UE world cm and seconds.
  Keep the paired sim outcome, visibility and replay clock. The presenter
  decides whether this event can remove glass. Never seek a higher line
  or amplify an unconfirmed hit.
- Gate on the first **successful** `CourtDoor::change` from whole to
  broken. Change the mesh even if the debris budget is full. Use the
  same event once for sound. No new gameplay raycasts or cover rules.
- Pass a rigid world hull transform. The first member of `Pose`, named
  hinge for door flight, is the hull origin here. The kit supplies the
  individual hinge, cabin lean and ride height. Use travel towards the
  target and velocity at contact in world axes. Lock the visible event
  seed and an upward unit receiver normal and point at arrival.

```cpp
// After verifying the hit, event, target, skin and available split meshes
using namespace CourtDoor;
if (allowGlassLoss && change(panels, hit, Skin::broken))
{
    // Install the broken panel and keep this state on transition to wreck.
    // burst belongs to this one admitted visual event.
    if (admitGlass && burst.prepare(kit, hit, {hullOrigin, hullAxes},
                                   end - from, vehicleVelocity, patch, eventSeed))
    {
        // Record the arrival clock, the burst and the first landing cue.
    }
}
```

At age `now - arrival`, call `burst.read(i, age, draw)` for
`0 <= i < Burst::count`. On success use centre, axes and scale directly
as a world transform on a pooled, shadowless, collision-free instanced
static mesh. Each chip is 20 triangles. One shared mesh and material
cover all active events. Do not parent released chips to the car.
At `burst.settled` freeze the transforms, stop updating and release
the flight data. Prioritise the hole over the 32 chips under load.
Never replay the burst or its audio on a camera return. Reset cosmetic
state on vehicle reuse or rebuild at the correct age on replay seek.

The first flake starts at contact. Smaller pieces cluster near that
point and others sample both pane triangles. Only the outward chips
are modelled. Spin, kick, vehicle speed and gravity lead into one
damped hop and a flat rest. Contact uses the rotated bounding box.
The receiving patch must be planar over the whole flight, with no
intervening walls or props. Reject an unsafe patch at admission.
The model has no cabin, body, wheel or individual shard collisions.
It does not simulate an exact fracture of all the glazing.

## Sound

The six new clips are original synthesis, dry mono PCM16 at 48 kHz.
Use `Audio/crack_0..2.wav` at the hit and at most one
`Audio/scatter_0..2.wav` at `arrival + burst.first` on a hard surface.
Use `burst.read(burst.leading, burst.first, draw)` to locate the
second sound. Select a take by the event seed. Respect the existing
impact category, concurrency limits, visibility and propagation delay
from each point. Retain the armour verdict. Do not add a second
projectile report or one voice per chip. The source peaks are about
−4 and −12 dBFS. Mix in battle and check audibility against the gun.

## Verification · 18 December 2026

[glass_release.json](glass_release.json) pins the nine private files
relative to `Saved/Court/Glass907`. Install the two UE assets under
`Content/Bench/Court/Window` preserving those paths. The FBX is the
source for reimport. Rebuild to a fresh folder with Blender 5.3 and
Python with NumPy.

```text
blender -b --factory-startup --python-exit-code 1 -P tools/art/court/glass_chip.py -- <out>
python tools/art/court/glass_sound.py <out>
python -m unittest discover -s tools/art -p test_window_glass.py -v
```

The Linux test compiles the public geometry fixtures with C++20. The
eight weighted totals check all 1,792 transforms against an independent
calculation. For an additional sweep of the full private geometry,
define `COURT_CONTACTS` and include `Saved/Court/Strike907` at compile
time. Run the test with no arguments for the full checks. To reproduce
the numerical UE probe use `--trace` on the public test instead.

```text
c++ -std=c++20 tools/art/court/test_window_glass.cpp -o <test>
<test> --trace > <trajectory.txt>
```

Use an empty UE 5.8 stage with the 28 DoorTest/Run13 meshes,
matching vehicle materials, LTV turrets, Vale ground and dependencies.
With `tools/art/court` on the Python path, run
`glass_import.build(Path(out))`, then `glass_import.check()`. Reopen
in a new process and call
`glass_gpu.run(Path(panels), Path(trace))` with the Body916/Panels
directory and text trace. Observe the 60 s editor gap between runs.

The private GPU pass on base feb0dff used independently computed
trajectories for those same cases, event seeds 93654 through 93661. The 356 × 264 crop preserves a 1920-wide 50° view
at game pitch, with directional light and fill. Measure changed pixels
above a 0.02 absolute linear RGB sum difference. Compare the opening
against whole glass, then each fragment sample against the open door.
Clearing the instances restored that baseline.

| Height | Pane loss, 16 cases | Chips at seven sample ages | Chips at rest |
| --- | --- | --- | --- |
| 40 m | 280–345 | 27–65 | 41–62 |
| 150 m | 18–29 | 2–9 | 2–7 |

In those stationary cases first touch was 0.558–0.628 s after the
hit and all chips settled by 1.17 s. Far chips are subpixel cues.
The gap does most of the work. This is staging evidence. Live binding,
mixed audio, occlusion, motion, battle cost and visual acceptance
are still open.
