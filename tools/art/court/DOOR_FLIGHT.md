# Loose light vehicle doors · #907 and #916

[door_flight.h](door_flight.h) is a stand-alone C++ presentation helper for
the [split kit](DOORS.md). The handoff in `Saved/Court/Tumble907/door_profiles.h`
is 17,639 bytes, SHA-256
`451cfce0f0ef60df319e20887de4d7ff35020a7a0e8f208c33f1fc2602a80163`.
It holds eight shapes in the namespace `CourtDoor`, for example
`adc_ltv_neg_front`. Keep both headers on the private include path.
No file reads, engine includes or heap allocation in the flight helper.

## Battle binding requested

1. A confirmed hit needs a resolved contact on a still present panel.
   #1110 supplies a side and facing. On ArmourSide, +1 (left) matches
   `pos_*`, -1 (right) matches `neg_*`. Neither selects a specific door.
   Use the same hinge-local point on the plate that locates the visual
   impact. Do not select a door from the sign of X or remove a panel on
   every penetration. The sim owns the outcome.
2. When a panel separates, retain its absence on the hull through LOD,
   culling and knockout. Hand a pooled loose `*_bent` mesh its current
   world pose. Once released, it stays independent even on the wreck swap.
   Use the driving kit in `Body916/Install/Content/Bench/Court/Combat/DoorTest/Run13`
   for this piece. The burnt meshes already contain their own wreck lean.
   The proxy does not fit them.
3. `Flight::release(shape, start, velocity, omega, contact, kick)` takes
   Unreal centimetres and seconds. `start` is the mounted world hinge and
   three unit world axes in X, Y, Z order. Include the cabin lean once.
   Supply world velocity at the door centre (including any turn), angular
   velocity in rad/s such that point velocity is `omega.cross(offset)`,
   hinge-local contact in cm and a world separation impulse per unit mass
   in cm/s. The kick must point out of the cabin. An invalid release leaves
   the slot inactive. Use only on a free or deliberately recycled slot.
4. Accumulate presentation time per slot. For each elapsed `Flight::step`
   (1/120 s), call `tick(sample)`. Use `tick(sample, &hit)` to also
   drive [panel sound and dust](PANEL_LANDING.md) on that step. Use the same surface as the wheels,
   including road height. `sample(x,y)` takes world cm and returns
   `Ground{zCm, unitUpNormal}` from the drawn triangle. Return `Ground{}`
   for unknown terrain to retire the piece. Use cached surface data,
   never a physics scene query for each support. Read `pose()` once per
   displayed frame to place the mesh by hinge. Keep ticking out of view.
   On `resting`, keep the last pose and stop. On `inactive`, hide the mesh.
   Bound the pool and retire old debris without restoring its door.

The impulse turns the panel about its area centre. A spin limit keeps the
rim outside its initial inset on a translating hull before ground contact.
The solver uses a diagonal inertia estimate and constant free spin. Ground
impulses respond to the plate, cage and fittings with rebound and dry
friction. Adjacent vehicles, walls, later changes of course, water, very
steep terrain, new craters under a sleeping piece and secondary damage
need battle handling. No gameplay collision or damage feeds back.

## Checks

From a developer prompt in a clean scratch directory set `court` to the
absolute tools/art/court directory and `saved` to Saved/Court. Use
PowerShell and the x64 compiler. The first run needs only public source.
The grade file, FBXs and generated header stay outside git.

```powershell
cl /std:c++20 /EHsc /W4 /WX /O2 "$court/test_door_flight.cpp"
.\test_door_flight.exe
blender -b --factory-startup --python-exit-code 1 -P "$court/door_bake.py" -- "$saved/Body916/Panels" .
cl /std:c++20 /EHsc /W4 /WX /O2 /DCOURT_PANELS /I. "/I$court" "$court/test_door_flight.cpp"
.\test_door_flight.exe "$saved/../../Content/Environment/Vale/grade.rg32f"
python -B -m unittest discover -s "$court" -p test_door_mass.py
```

Blender 5.3 reopens the 24 bent FBXs against the panel manifest and
writes a new header in the working directory. The loader checks each
file hash and the LOD0 centre. Each shape combines supports from three
levels, with 33 to 49 points. Use a fresh directory on repeat.
The private grade file tested on 18 December has SHA-256
`28769d3b2b67d145ff18fae528a91bec6b13dd5063d13873fe12dc6d27e06caa`.

At base fd172f8 all 768 trials on the flat and three 40 m full-weight
Vale patches settled in 135 to 474 ticks. The test uses 24 combinations
per door, varying heading, speed, kick and lever arm. It also checks
two constant slopes. A separate check sampled the FBXs across the last
moving pose of each trial. The deepest sample below terrain was 0.09 cm.
The cost in a native loop with cached grade triangles was under 1 µs
per moving piece per tick on average. This excludes draw, engine sampling
and component updates. Measure again in a full battle.

Private UE 5.8 on a flat Vale material compared each door visible and
hidden on the same vehicle at six positions, from release through rest.
At 1920-wide pixel scale, 50° FOV, base-colour RGB sum difference above
.01, the lowest changed area was 263 pixels at 40 m and 17 at 150 m
(edge-on rear door). Settled pieces changed 100 to 123 pixels at 150 m.
These are isolated visibility checks. Live contact selection, camera
return, smoke, lighting, collision with other objects and cost stay open.
