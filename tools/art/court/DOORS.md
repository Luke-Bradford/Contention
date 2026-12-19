# Run 13 light vehicle doors

Keep one hull until a local mark or panel change needs separate parts.
Use the [matched driving hulls and panel screen sizes](CLOSED_HULLS.md)
with a complete split kit. The old immobilised hull can restore glass
on the next door hit. The private handoff for #916 and #907 is
`Saved/Court/Body916/Panels`. Its `doors.json` SHA-256 is
`93e576b0f6e8138ab734a80a91458d58f1f271e0c4b691e0190581a2093eed2c`.
This pins the delivery. A new Blender export has its own FBX timestamps
and hashes. The earlier Wreck13 delivery stays unchanged.

## Rebuild and check

Use Blender 5.3 from the repository root with a fresh output directory.
The inputs are the original army handover and the FBXs from
`tools/unreal/vehicle_split.py`. No additional textures are needed.

```text
blender -b --factory-startup --python-exit-code 1 -P tools/art/court/door_export.py -- D:/Contention/work/assets-r13-army Saved/Court/Body916/Rebuild
blender -b --factory-startup --python-exit-code 1 -P tools/art/court/door_fit.py -- D:/Contention/work/634/army Saved/Court/Body916/Rebuild
python -m unittest discover -s tools/art/court -p test_door_geometry.py
```

`door_faces.json` gives half-open triangle ranges in the original GLB
hull before joining. The cuts include the hinges, handles, plate fittings
and EDP rear cage. They exclude the pillars, mirror arms and interior.
Each range set is tied to the source GLB hash. Remap the ranges from the
generator's door, glazing and hardware batches if a source mesh changes.

## Unreal handoff

* Import each group of three LODs as one static mesh, with the same
  axes, colour, UV settings and `ltv_vehicle` material as #634. Keep the
  regular turret and its existing socket location. Both factions use
  the same naming pattern. Stage all 14 groups per faction before use.
* Replace the hull with `<unit>_<state>_carrier` and up to four
  `<unit>_<key>_<shape>` pieces in one update. Use `damaged` for
  immobilisation and `intact` otherwise. Preserve the independent
  door states on that transition. The carrier omits the old scattered
  debris and ground residue. Ground effects belong at the event site.
* `neg` means the vehicle's right, `pos` its left, from Blender's Y.
  Each door pivots at its lower hinge. All manifest positions are in
  Unreal centimetres, X forward, Y right, Z up. For a column vector
  `p` on a door, its hull point is `pins_cm[key] + rotation * p`.
  Rotation is a row-major 3 by 3 matrix. Apply the vehicle pose once.
* On an authoritative hit, match the observed contact only on the struck
  vehicle. LOD0 `faces_cm` gives the two exterior triangles each for
  the plate and, while present, the pane in door space. Use these same
  patches at every LOD. If the contact is unknown, keep the local state.
  These surfaces carry no gameplay hit, penetration or visibility rules.
  See [panel contact](DOOR_CONTACT.md) for first-surface selection.
* `whole` retains the original glazing. `broken` leaves jagged remnants
  on the seal. `bent` drops the latch and twists the frame. A missing
  door has no component. Treat these as choices per contact. There is
  no timer or fixed sequence. Never spawn the same missing part twice.
* Transfer the current pose to an independent pooled piece. Use
  [door flight](DOOR_FLIGHT.md) for motion and keep the final pose.
  Its supports include all three levels of detail. No shard actors
  are required. For static LOD0 placement only, align `rest.up` to the
  ground normal, preserve the landing heading and translate the
  rotated `contact_cm` onto the surface.

## Budget and remaining checks

With every pane broken on a mobile vehicle, the hull plus four panels
adds 350, 220 and 128 triangles at LODs 0, 1 and 2 over the #634 hull
in each faction. Four extra mesh components per affected vehicle may
matter more. Batch repeated pieces, keep undamaged vehicles on their
single hull and test visibility changes, recovery after culling, missing
assets and many simultaneous hits. Record frame cost on Vale at 40 and
150 m. Keep this open until checked live.

## Keeping gaps open on a wreck

The matching private bodies are in `Saved/Court/Body916/Ash/Vehicles`.
The SHA-256 of `Ash/wreck_doors.json` is
`e6cd53da7e67ed0d687c17de7fc87b732c9c1ff4f6058d688acba6ec928b2497`.
It pins the sidecar hashes, which in turn pin their FBXs. Use the
[Wreck13 panel pass](WRECK_KIT.md) to assign M_Wreck13Char to all
78 meshes under `/Game/Bench/Court/Combat/Wreck13/Doors`. The FBX
slot remains BurntSteel.

1. Retain all four panel choices when changing a split vehicle to a
   wreck. A lost panel stays absent. Do not spawn it again. The sim
   and the existing turret rules decide which wreck to use.
2. Replace only the lower mesh with `SM_<unit>_<label>_carrier`. Use
   `burnt`, `disabled` or `turret_off` to match the original Wreck13
   body. Keep its corresponding upper piece, yaw and socket behaviour.
   All three bodies retain the turret and effect points.
3. Attach the surviving `SM_<unit>_<label>_<key>_<shape>` meshes to
   the carrier at its `Door_<key>` socket. Each socket already contains
   `mount_m` times (100, -100, 100) in cm. Apply the offset once.
   The panel already has the wreck's lean and pitch. Use identity
   rotation relative to its carrier. The kit yaw applies once on the
   carrier. Do not reuse the survivor's pins or rotation.
4. Bind a complete set or retain the normal Wreck13 fallback. Allow
   for at most four attached panels. Test transitions with different
   doors gone on opposite sides, intact glass beside broken glass, and
   a bent door beside an empty opening. Check the cold wreck and fire
   against the same state after moving the camera away and back.

Rebuild from the frozen #1053 package. Use a new output directory.

```text
blender -b --factory-startup --python-exit-code 1 -P tools/art/court/wreck_door_export.py -- D:/Contention/work/assets-r13-army Saved/Court/Wreck1040/Import Saved/Court/Body916/AshRebuild
blender -b --factory-startup --python-exit-code 1 -P tools/art/court/wreck_door_fit.py -- D:/Contention/work/assets-r13-army Saved/Court/Wreck1040/Import Saved/Court/Body916/AshRebuild
python -m unittest discover -s tools/art/court -p test_wreck_door_mounts.py
```

The Blender check reopens the six carriers and 72 panel meshes. It
checks an empty door and window on the carrier, each hinge and the
centre of each installed plate and pane. It compares socket records
with Wreck13 and measures distance to the carrier at each effect point.
Actual hits, state retention, visibility, cost and fire playback remain
Unreal checks.
