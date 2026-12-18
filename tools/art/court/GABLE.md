# Fire in a collapsed roof

18 December 2026 · #916, #1035 and #1073 · private Unreal 5.8 test

At the moment of roof loss the player should see the dark edges of
timbers interrupt the fire. Flame travels along a surviving strip of
roof. At collapse, fire should fill the space above the broken
timbers even on the short burnt bay. Embers and the smoke column
climb above the walls. Once the fire goes out, leave the char and
smoulder. See [the revised materials and checks](FLARE.md).

## Binding in the Unreal lane

Keep the [original pack](gable_release.json) at `Saved/Court/Gable1035`.
Rebuild the live material with `tools/unreal/setup_hearth.py`.
The private comparison keeps paths under `Install/Content`. Load `gable.json` once or
compile its six contact records into the building renderer. No mesh
readback, raycasts or fluid simulation are needed during play.

* Draw only while visible and `LevelsAt` supplies `RoofFlame > 0`
  (StageFallen). Use the **actual** fallen roof instances. A building's
  fire stage alone cannot tell us which bays are present. Look up the
  drawn piece ID in `contacts`. Use the complete component transform
  including base elevation, pivot, yaw and non-uniform scale. Ignore
  standing roof patches, including marks around holes, even if they
  reuse a burnt mesh.
* For each selected bay, transform `centre_m * 100` from local cm to
  world cm. Multiply `size_m` componentwise by the piece scale and
  use the piece rotation. These are the centre, scale and rotation of
  an instance of `/Engine/BasicShapes/Cube`. Use a preallocated batch
  with `/Game/Bench/Court/Gable/M_Gable`, no collision or shadows.
  Keep one to three separated bays. Skip duplicate placements and
  sources outside the standing footprint. Begin with one at distance.
* Four floats in order give the phase `Cycle`, strength `Fire`,
  `MirrorFire` and `RoofTile`. Set phase to the fractional part of
  game seconds × 24/64 plus a stable per-building, per-bay offset.
  Use `RoofFlame` in [0,1], a seeded mirror bit and the record's
  integer `tile`. Mirror the gas only. The bed stays on the mesh.
  On hide, replacement, reload or exit release stale slots. Restore
  phase from game time. Keep normal depth testing on opaque geometry.
* Suppress `PartRoofFlame` for a house covered by this effect. Keep
  collapse dust, [window fire](HEARTH.md), char and the existing
  light and ember budgets. Start embers at transformed points from
  `sources_m[MirrorFire]` with a small lift above the timber. The
  optional 64-entry `flux` gives normalized light per phase frame.
  Interpolate the adjacent values including the wrap.
* Use one [smoke column](ROOF_SMOKE.md) per building. Move its root
  to the burning bays as the roof falls. Keep the top continuous by
  letting the old smoke rise away while new smoke fills below. Stop
  flame, reflected heat and sparks at StageOut. Keep the charred
  debris and use the fading smoulder at those points. Visibility,
  damage, obstruction and the lifetime of the smoke cloud stay with
  the simulation.
* When the draw has no such mesh, keep the existing fallback until the
  renderer can place a matching charred bay inside the exposed shell.
  Do not attach this volume to the former roof plane. The source points
  belong to a specific mesh. Trial this separately on sectioned and
  procedural houses in Vale.

## Rebuild and check

Run in an empty scratch directory with absolute paths. Use Blender
5.3 in background mode with factory defaults and Python exit code 1.

1. Run `gable_gas.py` with `-- CACHE` for the 128-frame gas bake.
2. Run `gable_bake.py` in Blender with `-- CACHE FIELD.npy`. This
   keeps the bottom 32 downsampled slices and fades the upper edge.
3. Run `python gable_bake.py FIELD.npy R14_ROOT PACK` outside Blender
   with NumPy and Pillow. The manifest and each GLB are checked.
   Independent fluid solves may differ. For a new release review the
   new pack and update its record hashes before import.
4. Set `CONTENTION_GABLE` to PACK and run `gable_import.py` with the
   render commandlet in a private D3D12 SM6 project with Python, editor
   scripting and Interchange enabled. Retain the four packages under
   their relative paths. Check a clean copy with
   `CONTENTION_GABLE_VERIFY=1`. Verify hashes again after copying.
5. For the in-memory test also enable ProceduralMeshComponent and
   include copies of the run-14 ruins and the roof smoke delivery.
   Run `gable_gpu.run(Path(PACK))` from Python on an empty untitled
   level after import verification, with this folder on sys.path.
   Only this editor check reads the mesh triangles. The editor warns
   that cooked meshes lack CPU access. Leave those mesh settings alone.

## Original Gable1035 measurements

The private copy used the 40 and 150 m pitches at the pixel density of
a 1920-wide, 50° horizontal field of view. All six roofs passed at both
heights. Their geometry reduced the flame signal. An opaque cover or
zero fire strength reduced it to zero. With the edge of the two-storey
brick wall across the sagged bay, summed linear red fell from 448.08 to
168.84 at 40 m and from 52.49 to 22.34 at 150 m. The smoke column and
fire both contributed when drawn together on the brick bay.

All 216 point checks on the installed meshes found a surface. The
largest offsets were 8 cm below and 3.5 cm above it, rounded outwards.
The shared field used 6 MiB in the editor. The material takes 32 steps
nearby and 16 beyond 160 m of view depth. This test measures visibility
on an unlit fixture. Check sorting with smoke, the lighting response,
the actual shell change and GPU cost in a mixed battle before sign-off.
