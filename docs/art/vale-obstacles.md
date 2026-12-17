# What a squad can cross on Brodek Vale

17 December 2026 · #916 · Movement and art review

An engineer opens one hedge. That replay tells us nothing about getting over
a car, shooting through a fence or trying the same route after a collapse.
Use a separate example for each. Inspect both the moving bodies and the
positions that decide hits, cover and orders.

## What the game knows today

The Vale [map](../../data/maps/brodek_vale/map.json) has 60 hedge lines,
one churchyard wall, 45 buildings, 12 parked vehicle props, eight small
structures, four woodpiles and 361 individual tree records. It has no fence
or bale features. A visible garden rail, shrub, pole or piece of loose debris
does not acquire collision, cover or damage rules just by appearing in a shot.
Check which feature the map actually places underneath it.

The table describes intact **routing and cover**. A positive path cost allows
entry on otherwise passable ground. It does not guarantee a safe route for
a human body, a successful mount, or an animation. Heights come from the
[feature table](../../data/features.csv) and [prop rows](../../data/props.json).
The [combat rules](../../data/combat_rules.json) supply damaged states.

| Object | Foot | Wheels | Tracks | Sight and protection | What changes |
| --- | --- | --- | --- | --- | --- |
| Hedge | Allowed | Blocked | Can clear | Opaque, light cover, peek | Thinned, gapped, removed. A low remnant and an empty cell need different steps. |
| Churchyard wall | Allowed | Blocked | Can clear | Zero opacity, heavy cover, peek | Holed, rubble, removed. Check each panel and its two neighbours. |
| Fence | Allowed | Blocked | Can clear | See through, no cover | Down or absent. Test outside Vale. |
| Parked vehicle | Allowed | Blocked | Can crush | Partial opacity, heavy cover, peek | Shot up, burning, husk, flipped or crushed. A burning prop loses cover. |
| Small structure | Blocked | Blocked | Can flatten | Opaque, light cover | Holed or flattened. Check actual garage and bus shelter footprints. |
| Woodpile | Allowed | Blocked | Can scatter | Partial opacity, heavy cover, peek | Scattered low debris. |
| Hay bales | Allowed | Blocked | Can scatter | Opaque, light cover, peek | Burning, scattered or burnt away. Test outside Vale. |
| Building | Door and garrison rules | Blocked | Blocked | Opaque, heavy cover | Check doors, breached bays, partial collapse and ruin access separately. |
| Hulk feature | Allowed | Blocked | Blocked | Opaque, heavy cover, peek | Test the actual combat wreck separately from a parked prop. |

Opacity is one input to line of sight. The end cells, peek rules, ground,
smoke and elevation matter. A wall can leave a target visible and stop a
round. For the ordinary direct-fire cover roll, light cover reduces hit
chance but has zero block chance. Heavy cover has a 0.5 block roll and
stops a struck round up to penetration class 2. Building sections have
additional rules. Check the shot event and actual endpoint instead of
inferring a hit from the tracer. See [world.cpp](../../simcore/src/world.cpp)
and [garrison.cpp](../../simcore/src/garrison.cpp).

Currently only tracked mobility is in the crush list. Crushing an object,
blasting it and driving through the resulting gap are distinct events.
A tracked vehicle can bring a tree down. The resulting trunk can still
affect movement. Craters under a surviving feature can be hidden until
the feature clears. Check [props](../../simcore/src/destruction.cpp),
[lines and ground](../../simcore/src/destruction_cells.cpp) and
[trees](../../simcore/src/destruction_trees.cpp).

## Next work in order

1. **Make the route fit the object.** Start with `shop_car`, `shop_delivery`
   and `mill_tractor`. Vale's seven cars, three trailers and two tractors
   share a single vehicle row. The map provides polygons without a bonnet,
   cab or load-bed contact surface. Prefer going around the solid body.
   Author a low crossing only where the asset supplies a reachable support
   surface, clear approach and free landing. A burning wreck, high cab
   or occupied vehicle needs a different decision. Do not vault a whole
   multi-cell vehicle once per cell. Have the simulation choose the route
   and crossing interval before the renderer places feet or hands.
2. **Give the squad room.** Compare a narrow gate, a street corner and a
   yard with two exits. Auto currently resolves to a wedge. Let pairs choose
   a file through a narrow gate with a second man waiting off the entrance.
   Leave a team watching the exit during a bound. Keep their weapons oriented
   toward their assigned threats. Re-form only once there is space. Test
   reversing, new orders, casualties at the lip, pinned men, a dragger,
   a blocked landing and destruction midway through contact. Limit nearby
   searches to the active squad and route. Test many simultaneous crossings.
3. **Rebuild the soldier silhouettes and motion together.** At 40 m, check
   rifle, gun, launcher and leader against both light and dark ground. Vary
   helmet outlines, garment volume, straps under load, pack size and weapon
   carry within a faction. Keep a recognisable silhouette in the distant
   mesh. At 150 m judge team spacing and heading. At 12 m inspect rifle grips,
   sling, boots, knee bend and pack contact. Capture starts, braking, pivots,
   shoulder transitions, reload, flinch and prone recovery in the same run.
   Changing stride phase alone leaves identical body shapes and reactions.
4. **Verify damage and performance together.** Repeat each example intact,
   damaged, removed, then after save/load. Check a sight line and a shot in
   both directions, plus foot, wheel and track orders. Match debris, smoke
   and impact material to the state change. Retire collision with removed
   geometry. Measure simulation time separately from render time at both
   game heights with several sections and multiple villages in view. Keep
   detailed limb solving close to the camera and avoid a physics body for
   every splinter.

## Inspect the latest crossing

In the local art gallery choose **Latest → Crossing**. The two silent
20-second clips follow the same section with the HUD hidden and motion blur
off. Use **View at 150 m** or **View at 40 m** while paused to keep the same
moment. **Changes** holds 15 December comparisons. The churchyard finish
from #949 is a separate Blender study.

Repeat the [original orders](vale-hedge.md#reproduce) with a 600-frame
burst beginning at 40.5 seconds. Use the seed argument and the state hash
to identify the run. The [startup message](../../Source/Contention/Private/ContentionSimSubsystem.cpp)
prints a literal seed 1 even when the world receives the override.
With `-ContentionSeed=14`, the expected step 1200 hash for the new run
is `db89d6709f38b586`. Keep the old hashes for reproducing the failure
on its original revision.

| Cue | Frame at 30 fps | What to check |
| --- | ---: | --- |
| Blast | 68 | The hedge opens before the move. Dust then obscures part of the line. |
| House | 225 | Watch the last man at the near corner and along the gable. |
| Gap | 367 | The leading men have reached the track. The rear pair approach the cut. |
| Wall | 413 | The first man crosses. Check for sliding hands and a trailing boot. |
| Halt | 576 | The section has stopped. One man is still on the near side. |

The matching simulation trace from #1042, steps 873–1799, has all eight
through row 248 in breached cells and no sampled centres strictly within
west_4. Seven cross row 254. Soldier 127 ends at (498.96, 506.18), on
the approach side. Members 121 and 124 finish just 0.61 m apart beyond
the wall. By step 1151 all eight are at their last recorded positions.
Repeat this check with `hedge_trace --vale-gap`. Inspect bodies too.
A centre clear of a house does not guarantee room for a shoulder or pack.

**Formation follow-up.** A command to stop near cover needs a distinct
test from a command to get everyone past it. A wedge slot can remain on
the approach side despite the leader reaching open ground. Test a shorter
and a longer move on each side of a wall, then reverse them. Where the
intent is to clear the wall, fit the rear ranks on the far side, spread
them along free frontage and keep the halt preview in agreement. Preserve
a real covering team when the order calls for one. A man left behind by a
formation offset is not evidence that he is watching the entrance.

## Current review boundary

The [seed 14 regression](vale-crossing.md) covers a specific opening,
a house edge, spacing and the final halt. Separate simulation tests cover
a vertical cut, an elbow and a short order. The battle view reads live cells
and stages a shoulder push on standing brush, a lower step on remnants and
a vault on intact walls or fences. It does not identify a low part of a car,
guarantee a handhold on irregular masonry, implement formation doctrine,
or replace the soldier models. Those remain explicit acceptance items.
