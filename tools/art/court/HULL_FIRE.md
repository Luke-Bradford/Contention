# Hull fire and black smoke · #916 / #907

One volume per ignited Wreck13 hull, rooted just below the deck. The
camera can pass around the vehicle and see the near armour hide the fire.
Both gas fields share the same optical path. Dense smoke in front absorbs
flame light. Hot gas below the column warms the first rolls of smoke.
Once combustion stops, the last column can lift away on its own.

This is an art handoff. Only the battle presenter knows whether, when
and where the wreck burns. The motion within each field is baked.
The light, opacity, wind, depth clipping, clock and smoke extent respond
to the instance. The fire cannot damage anything, consume fuel, spread,
collide with the hull or change game visibility. Opaque occlusion works
per view ray. Transparent glass, other translucent columns, cutaway
interiors and shadowing of the ground need separate checks.

## Files and rebuild

- Check all five hashes in [hull_fire_release.json](hull_fire_release.json)
  relative to `Saved/Court/Hull907`. Install the three assets under
  `Install/Content/Bench/Court/HullFire` with their paths intact. The PNG
  is the bake source. The JSON is the 64-entry light track. Keep it
  available to the presenter through the engine lane's normal cook path.
- Reuse `T_RoofSlices` and `V_RoofSmoke` from
  [column_release.json](column_release.json) in
  `/Game/Bench/Court/RoofSmoke`. Their existing bytes and paths are
  unchanged. The field adds 5,898,240 bytes in the staging build plus the
  shared column if it is not resident yet. No new third-party content.
- To rebuild, create an empty output folder. Run
  `python -B tools/art/court/hull_heat.py Saved/Court/Organic/Volume <output>`
  with NumPy and Pillow. The source reader verifies
  [fire_volume.json](fire_volume.json) and its original Mantaflow fields.
  The new 48 × 40 × 48 field packs 64 time slices in a 4 × 4 × 4 grid.
  The channels encode square roots of premultiplied red heat, yellow
  heat, sky exposure through soot and optical density. The shader
  squares them before blending neighbouring frames.
- In a private UE 5.8 stage with the two column assets, add
  `tools/art/court` and `tools/unreal` to the Python path.
  Call `hull_import.run(Path(output))` once with a fresh HullFire
  destination. Restart and call `hull_import.run(Path(output), verify=True)`.
  Use the shared editor lock with a full 60 s gap between commandlets.
  Rebuilds may change UE package IDs. The listed hashes identify the
  tested handoff.

## Presenter contract

Use [cue](hull_fire.py) as the reference for the visible wreck and
its saved age. Work in world metres along UE axes. Read the lower
mesh's `Fire` socket in world space, including the wreck rotation.
Convert cm to m once. For an unbound wreck, keep the old presentation.

Use one unrotated, movable, unlit translucent ISM cube
(`/Engine/BasicShapes/Cube`, no collision or shadows) with
`/Game/Bench/Court/HullFire/M_HullFire`. Apply the returned centre
times 100 in cm and scale as returned. The box starts 0.18 m below
the socket. Its width grows to enclose the full wind displacement.
No camera offset, camera-facing rotation, read-scale boost or second
wind transform. Set all eleven custom floats on every reuse.

| Slot | Value |
| --- | --- |
| 0 Cycle | Fractional flame cycle, based on age and saved phase |
| 1 Heat | Current 0–1 fire level from WreckLevels |
| 2–3 LeanX, LeanY | Wind XY in m/s divided by positive smoke rise in m/s, vector length capped at 0.8 |
| 4 Sky | Sky fill from 0 to 1 |
| 5 Drift | Separate, slower smoke cycle from the same clock |
| 6 Oil | Optical strength of the black column, 0–1 |
| 7–8 SunX, SunY | XY of world unit vector toward the sun, zero without direct sun |
| 9–10 Bottom, Top | Lower and upper limits of visible black smoke in metres from the box floor, ordered within 0–14.4 |

Use the same phase and age after culling or a replay seek. During
ignition advance Top from zero at the smoke rise speed. After the
last emission set Heat to zero, carry the remaining smoke strength
and advance both ends at the rise speed, clamped to the height.
Drop the instance once both signals are absent. Preserve visibility
rules including hidden wrecks. Retain the separate grey smoulder,
jets, throw and impact flash. Avoid double drawing the old twin
WreckFire clips, OilColumn base or freshly emitted black puffs inside
the volume. Let previously released puffs finish.

Use the existing light budget. The last two results of cue give the
position in world metres and the intensity multiplier including Heat.
Interpolate both track values across the same two frames as the gas.
Use the current candela and exposure controls. Omit the old +150 cm
offset and random gain on this path. Reset position and intensity on
pool reuse. The tracks model the luminous centroid and relative power.

## Verification · 18 Dec 2026 UTC

Run `python -B -m unittest discover -s tools/art/court -p test_hull_fire.py`.
For the GPU check use a blank private UE 5.8 D3D12 SM6 project with
the two volumes, the upgraded Wreck13 set, Vale ground and their
dependencies. Run `hull_gpu.run(Path(output))` with rendering enabled.
It reads linear scene colour into memory. A 232 × 226 crop retains
the pixel scale of a 1920-wide, 50° horizontal view. Camera pitches
are 42.18° at 40 m and 52.78° at 150 m. Two bearings per pose,
eight vehicles across both factions, seated, disabled and missing
turret. The missing turret test draws the hull alone. The check
uses cue at zero age and phase 0.24. It brackets the cold test
with two reads of the scene with the effect instance absent. If
the underlying scene changes it repeats that trial, up to four
attempts. The cold RGB crop must then match exactly except for
an eight-pixel border where each channel must stay within 1/255
in linear colour. In a diagnostic sweep with the instance entirely
removed versus cold, the largest difference was 0.00226 on the
bottom row of ground at 40 m. The same signal occurred before
ignition. The projected flame is well inside that border.

In a separate sweep with Cycle 0.24, Drift 0.28, Heat and Oil 1,
a hot pixel gained over 0.08 red and over 1.35 times the change
in blue relative to the cold state. The nearest such pixel was
within 1.6 px of the projected Fire socket at 40 m and 0.7 px at
150 m. A foreground wall completely suppressed the effect. Uncovering
the wreck restored the original signal. The cold state produced no
hot pixels in all 96 views. At reduced heat (0.48, Cycle 0.45) the
nearest hot pixel could be 6 px away at 40 m. Recheck partial occlusion
and ignition on the moving battle camera.

| Camera | Full burn hot pixels, min / median / max | Five flames, ms | Five with smoke, ms |
| --- | --- | --- | --- |
| 40 m | 1638 / 2139 / 2567 | 0.54, 0.59 | 1.11, 1.03 |
| 150 m | 129 / 175 / 227 | 0.53, 0.40 | 0.46, 0.45 |

Timing used full 1920 × 1080 on an RTX 2080 Ti. Five stationary
vehicles on Vale ground, one ISM, wind lean (0.30, 0.08). After 15
warm-up captures rotate hidden, flames and combined each sample.
Each number is the median of 48 paired elapsed times minus the
matching hidden pass, including Python updates, capture and a blocking
pixel read. Lamps off. The timing includes CPU work and synchronisation.
Measure GPU time, translucent overlap and frame cost with lights and
the rest of combat in the actual battle before choosing a distance
cutoff.

A separate 40 m low-light run on a rotated ADC tank used a single
1.5 cd light times the track gain. With the gas hidden, the receiver
changed through 16 phases and returned exactly to baseline with the
light off. Testing a single lamp does not cover pool exhaustion,
daylight exposure, visual quality in motion or battle acceptance.
