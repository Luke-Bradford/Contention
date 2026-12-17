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

## How an eight-person section should read

In the seed 14 trace the first three enter the two-metre wall strip
within 0.85 seconds. Five are inside that strip at step 1119. The stagger
comes from their travel time. Nobody claims a landing or waits for a
teammate to cover the crossing. At 150 m this is the larger problem.

For an ordinary move, test this sequence next.

1. **Approach.** Use the opening on the route. If the order stops at
   the near face, stay there. For an order across a standing panel,
   break the wedge near the wall. Slow and turn before contact.
2. **Wait.** On a clear stretch let a first pair use separate supports.
   The others should stay low, off the approaches, with some looking
   away from the wall. At a single opening allow only as many bodies
   as fit. A fixed pair count would give the wrong result at a narrow gate.
3. **Cross.** On the 1.2 m wall, look for the supporting palm taking
   weight, the opposite hip turning, the weapon close to the chest and
   the legs passing to one side. Check the silhouette from both sides
   before accepting the 40 m view. A taller wall would need a different
   action with the chest and hip resting along the top, assistance, or
   another route. Do not stretch the same action vertically.
4. **Release.** Have the first men land low and move clear. Release the
   next man on space becoming free. No one should land on a casualty.
   The far side takes over watching while the rear pair cross. Re-form
   once the last man is clear and there is enough room.

These are acceptance criteria. Only the route, individual crossing and
adjustment of trailing slots are implemented here. Waiting, changing
responsibilities, and clearing a blocked landing need simulation decisions
that survive a new order, casualty, breach, save and replay. Test two
sections meeting, reverse movement and an interrupted crossing. Compare
a fast move with a cautious move. A render-only delay would separate
a soldier from the position used for shooting.

## Inspect the latest crossing

In the local gallery choose **Latest → Crossing**. The two silent 20-second
clips show the same section in the Unreal Battle map with the HUD and motion
blur off. Switch heights while paused to compare the same instant. Choose
**Wall** for six seconds from the other side at the 12 m zoom setting
(12.83 m above local ground). **Changes** holds 15 December comparisons.
The weathered churchyard from #949 is a separate Blender study.

Repeat the [original orders](vale-hedge.md#reproduce) with a 600-frame
burst beginning at 42 seconds. For the side camera begin at 52.9 seconds
and take 180 frames. Use the seed argument and state hash to identify the
run. The [startup message](../../Source/Contention/Private/ContentionSimSubsystem.cpp)
prints a literal seed 1 even when the world receives the override.
With `-ContentionSeed=14`, the recordings use the simulation at `441351b`.
At tick 1200 the recorded hash is `11d32904f8592254`. The replay at
`65fe546` includes building fire (#1048) in the hash and gives
`4522b08bf80150ef`. All 13,600 sampled soldier records match the
earlier trace at the recorded precision.

| Cue | Crossing frame at 30 fps | Wall frame | What to check |
| --- | ---: | ---: | --- |
| Blast | 23 | | The hedge opens before the move. |
| House | 180 | | Watch the last man at the gable. |
| Gap | 322 | | The rear pair approach the cut. |
| Plant | 368 | 41 | Check for forward travel while the man takes his weight. |
| Brace | | 50 | Look for the supporting hand on the near edge. |
| Top | 392 | 65 | Check the folded knees, rifle clearance and exposed silhouette. |
| Land | 414 | 87 | Watch the lead man crouch before he sets off. |
| Halt | 580 | | Check the trailing pair on the far side. |

In the [simulation replay](vale-crossing.md) from #1045, all eight use the
breached cells in row 248. No sampled centre enters west_4. All eight cross
row 254. The leader stays on y = 508.22 m during the plant and y = 509.78 m
during recovery. The last man leaves the wall row on step 1203 and reaches
his final position on step 1210. Repeat with `hedge_trace --vale-gap`.
A centre clear of a house does not guarantee room for a shoulder or pack.

**Formation follow-up.** In the rejected run a rear slot remained on the
approach side. The simulation now adjusts trailing wedge slots at the
wall when the leader has moved well beyond it. Test a shorter and longer
move on each side and reverse them. A move to shelter beside a wall should
let the squad stay in cover. Give a real covering team its own orders.

## Checks for a low wall crossing

Use the uninterrupted six seconds at normal speed before stepping through
the contact. Follow the lead soldier from his last running step to his first
stride after the landing, then watch the next two. The high angle can hide a
boot in the wall behind the pack. Check the view from each side. Pause on
the same simulation tick at the two game zooms.

* **Approach.** The last running foot must stop before the near edge.
  Watch for a rifle snapping up when the run blends into the brace.
* **Support.** The shoulders lower, the wrist settles and one foot stays
  down while the opposite knee rises. Check the forearm from below the
  line of the shoulder. It must stay clear of the stone.
* **Weight transfer.** The pack rolls with the chest. The hips turn and
  the boots pass on one side. An abrupt change in bend, or both knees
  drawing up under a standing trunk, fails the motion check.
* **Recovery.** The supporting hand clears the far edge. One boot takes
  weight first, then the knees compress. Check that the next step leads
  away without an immediate turn back into the face.

For the local diagnostic, record the final bone positions on the animation
worker in mesh centimetres. Add the signed wall offset to Y and the body
lift to Z. Compare the ankles, toe joints, knees, forearm and wrist with
the 120 cm height wherever they pass over the 70 cm cap. Check successive
positions and distances between parent and child joints. This test can
spot a missed contact. It cannot certify the surface of a skinned sleeve,
the weapon, or a different skeleton. Keep the recording out of the build.
Near the camera a climber evaluates a fresh pose each frame. Beyond 85 m
of camera distance the existing animation budget applies.

## Current review boundary

The timed climb uses the standing wall's 1.2 m feature height. The soldier
faces across it, pauses, braces, tucks his legs and drops low. The boots and
supporting hand aim at the cap. They can still slip, and the rifle can swing
out. Check both sides. Test a nearby gate, a destroyed panel, another squad
at the landing and an injured man. Stationary cover and the passage through
an open cell need different poses.

The battle view also shows a shoulder push on tall brush and a shorter
step on low debris. The test does not establish that soldiers can climb
over a car, that each short wall has a valid handhold, or that teams take
turns covering one another. Soldier models and tactical movement still need
separate work.
