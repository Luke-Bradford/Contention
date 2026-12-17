# Run 13 light vehicle doors

The original single hull stays cheap until a local mark needs separate
parts. The private handoff for #916 and #907 is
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
* `whole` retains the original glazing. `broken` leaves jagged remnants
  on the seal. `bent` drops the latch and twists the frame. A missing
  door has no component. Treat these as choices per contact. There is
  no timer or fixed sequence. Never spawn the same missing part twice.
* Transfer a loose bent piece at its current pose to a bounded debris
  pool. For LOD0, `rest.centre_cm` approximates a tumble centre by area.
  Align `rest.up` to the ground normal, preserve the landing heading and
  translate the rotated `contact_cm` onto the surface. Keep this piece
  independent of the vehicle. Cull small debris before using a cheaper
  LOD with different support points. No shard actors are required.

## Budget and remaining checks

With every pane broken on a mobile vehicle, the hull plus four panels
adds 350, 220 and 128 triangles at LODs 0, 1 and 2 over the #634 hull
in each faction. Four extra mesh components per affected vehicle may
matter more. Batch repeated pieces, keep undamaged vehicles on their
single hull and test visibility changes, recovery after culling, missing
assets and many simultaneous hits. Record frame cost on Vale at 40 and
150 m. Keep this open until checked live. The current knockout kit
still needs compatible cuts before it can preserve missing panels on death.
