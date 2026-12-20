# Ardent on the west lane · 20 Dec 2026 · #916

Open `Saved/Art/index.html` on the art machine and choose **West lane**
then **Earlier work** → **Tank fittings** (or open `index.html?kit`). Compare Before, Fitted
and Hit at 150 m and 40 m. The full frame opens
from the picture. These are Unreal 5.8 staging views of the last pose of
the [recorded move](TREAD.md) with [Reed](REED.md) growth. The earlier
battle capture and Tank film have their own tabs.

## What changes

The turret carries compressed canvas, stitched ends, buckles and a rear
roll slung from two points on the basket. The spring bases, cupola and
sight stay exposed. The fixed returns over the sprockets have projecting
guards, rubber leaves and an asymmetric bend. The 14 [moving side
sheets](SPUR.md) keep their pivots, damage, masks and collision surfaces.

The previous driving material set Ignition to −2, bypassing the entire
hull finish. Use −1 on an intact driving hull to keep the underlying
atlas, apply the dry finish and suppress the impact mark. The new layer
separates the rear service deck, worn gun sleeve, dark muzzle, glass,
dust at the wheel shoulders and splashes on the aprons. In a disposable
copy, `pannier_study.enamel` changes the existing comparison shaders in
memory. The six new packages alone do not change those other materials.

## Unreal handoff

- Verify `Saved/Court/Pannier916Kit/Art` against `pannier_release.json`
  including `load.raw`. Verify the six packages against `pannier_install.json`.
  They use the existing Vale Ground112 colour scan. Preserve the old kits.
- On a seated Run 13 ADC MBT, substitute SM_Pannier_Carrier for Ardent
  Rail at the driving hull pivot. Substitute SM_Pannier_Cage for Ardent
  Rack and add SM_Pannier_Load at the same turret pivot. Never stack the
  two racks. Use the existing −90° render adjustment for all three.
  Update both turret instances when the turret turns. The surface table
  uses the physical ring axes in cm, +X forward, before that correction.
- Load the table once as a shared `CourtDoor::Steel::Mesh`. Keep one
  `CourtDoor::Pannier::Load` per vehicle, reset on a new nonzero lifetime.
  Pass the matching lifetime, strictly increasing positive sequence, ring
  pose **at the hit**, existing part, shooter position, paired steel face
  and verdict to `record`. Only a confirmed turret path through the cargo
  up to that face can leave a mark. A first penetration supersedes a scuff.
  Subsequent shots keep that tear. The hit location, hue, opacity cut and
  displacement share the same rest coordinates. The tear displaces cloth
  down by at most 24 cm, with the bottom held at the support.
- Six instance floats. For Load use `pack(seed, heat)` in existing Ardent
  order with Offset carrying the lateral coordinate. Cage and Carrier take
  seed, zero, zero, zero, heat, zero. Enable evaluation of world position
  offset on the load. Heat is the presenter's existing 0–1 burn amount.
  Neither cloth nor guards affect hits, movement, cover or sight.
- This test covers the seated intact mesh. Do not extend the fixed-gravity
  cloth effect to a flying turret or reuse the intact support surface on
  the bent model. Keep the existing Keel breakup path until the sling
  release, burnt mounts, detached support points and handover have been
  tested together. No detached cargo flight or live battle cost is claimed.

## Reproduce privately

1. Build the [Reed](REED.md) comparison in a clean private Reload project.
   Use the same Drive and Shoulder folders, paths, data pins and editor
   lock with a full minute between commandlets. Keep all binaries under
   Saved. The comparison uses the existing mounted Ardent and Spur kits.
2. Run Blender with `--factory-startup --python-exit-code 1 --python tools/art/court/pannier_mesh.py -- <fresh Art directory>`.
   Blender writes new times and object IDs on export. The hashes pin
   the delivered files. For a fresh build compare the imported positions,
   topology, transforms, normals, colour and UV channels and the raw
   contact table. Use the pinned Art folder for step 3.
   Compile `pannier_check.cpp` as C++20 and run it on the exported
   `load.raw`. Write its stdout as ASCII `contact.json` next to Drive.
   The test supplies an oblique line and an admitted roof penetration on
   the measured 72 cm deck. It checks a miss, a graze, an upgrade,
   duplicate and stale events and a recycled vehicle. The scene shows
   the result at rest. No fire, projectile or gameplay event is implied.
3. In Unreal Python call `pannier_import.install(root, kit / "Art")`
   once, reload, then `pannier_study.record(root, fresh_destination)`.
   Keep the camera order. The extra Repeat pair is for the renderer's
   alternating sample pattern. Reverse is a separate diagnostic.

## Measured review, still open

Unreal reload, one parked tank, forced detail, fixed exposure, 1920 × 1080.
Both Before frames re-encoded identically to the retained Reed views.
At a maximum absolute RGB channel change greater than 16/255, the
unchanged Repeat showed 22,037 different pixels at 40 m and 13,643 at
150 m. Capturing Hit at the same sampling phase as Fitted reduced this
to 350 pixels at 40 m (52 × 25 bounding box) and 49 at 150 m (12 × 8).
These counts are from the lossless exports. They measure locality only.

The replacements have 8,032 carrier and 7,720 cage triangles. The extra
masked instance has 6,960. The export and Unreal LOD0 vertex positions
agree to within 0.001 cm. The load stays within 2.431 m of the ring axis
and the two upper bundles start at 72.3 cm. An early export dipped 6 cm
through the roof. The reversed contact test caught that defect.

The final draw with synchronous readback changed from 7.05 to 7.44 ms at
40 m and 7.07 to 7.14 ms at 150 m. The repeat measured 6.77 and 7.09.
One tank in an editor capture is insufficient for a performance claim.
Measure both tiers with the Unreal lane under battle load before rollout.

The fresh review and recheck found that the tear and slump read at 40 m.
At 150 m the mark remains ambiguous, the barrel end and deck merge into
the verge, and the centre skirt still repeats. A shrub rooted 3.79 m
beside the centre of the vehicle screens the near middle wheels. The
reverse view shows the other belt seated with little detail in shadow.
Retain that occlusion. Check low growth contact and rolling motion in
battle. The ground, tree spacing, grass and shrubs are unchanged from Reed.

The existing tank photos are low angles and support form checks only.
**Blocked for acceptance** pending matched photographic views, the full
material and depth diagnostics, live damage through separation, battle
timings, independent calibrated judging and PO review. Keep #916 open.
