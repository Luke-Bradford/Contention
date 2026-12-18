# Tank gun dust and gas · #1081

18 December 2026 · #904 and #916 · private UE 5.8 SM6 tests

[The release](muzzle_release.json) is under `Saved/Court/Bore1081`.
Copy Install/Content preserving paths, including the texture sources.
This adds `/Game/Bench/Court/Bore`. It changes no existing package.
Use M_Lift for dust and M_Jet for gas. Each samples a separate
64-frame 3D flipbook. Both use a 100 cm cube, no collision or cast
shadow, per-instance data and an opaque-depth cutoff.

## Shot binding

1. In UContentionVfxComponent::Muzzle use this only for an admitted
   tank_gun event. Keep the event time, tracer, muzzle flash, sound,
   visibility and limits. When both materials are ready, replace the
   six BlastDust domes and two PuffDust sprites as one group. Retain
   the engine fallback if unavailable. Fire both effects once. No new
   simulation state, smoke obstruction or damage.
2. Sample the visible barrel tip at the shot. On the run-13 adc_mbt
   and edp_mbt use [barrel](muzzle.py) with the actual turret component
   transform and the GunPitch applied by the material. It rotates XZ
   about the trunnion in local metres. Convert to cm, transform both
   points, then take the direction from trunnion to lip. Damaged
   turrets have different baked angles. Use these contacts only on
   the corresponding meshes. The level intact tip is 5.85 m ahead
   and 0.4 m up from the ring. The current Tip formula puts the flash
   centre 1.6 m from the shooter's XY on a level shot. Check this
   alignment in battle before changing flash placement.
3. Use the projected barrel bearing for dust, +X forward, +Y right,
   +Z up. Set its origin at the drawn terrain under the muzzle. Use
   the actual barrel direction for gas, with its origin at the lip.
   Orient both boxes in their respective frames. Apply the local
   centre offsets in [pose](muzzle.py) once. Leave them at the place
   of firing when the shooter moves or the turret turns.
4. Send the custom floats below. Use effect age from the shot clock.
   Preallocate separate batches, update once per batch and clear the
   slots on reset. The volumes already interpolate between fields.
   Do not apply billboard rotation, fast-start, distance scaling or
   minimum pixel size.

| Measure | Lift | Jet |
| --- | --- | --- |
| Lifetime | 3.25 s | 1.575 s |
| Field | 128 × 128 × 12 | 64 × 32 × 32 |
| Box scale | 24, 24, H | 12, 6, 6 |
| Centre in metres | 3, 0, low + H/2 − 0.1875 | 4.5, 0, 0.75 |
| GPU volume | 12 MiB | 4 MiB |

H is 2.25 m plus the difference between the highest and lowest
sampled heights. Low is the minimum height relative to the dust
origin. The short offset puts the first layer of grains at grade.

| Floats | Values |
| --- | --- |
| 0 | Life from 0 to 1, age divided by the respective lifetime |
| 1 | Amount in [0,1]. Zero at recycle. Use the terrain's load for dust and 1 for gas |
| 2–3 | FlipY and Shear from a stable cosmetic seed. See pose |
| 4–5 | DriftX and DriftY in metres along the local axes, from the wind and shot age |
| 6–8 | Linear RGB from PIGMENT for dust and GAS for the jet |
| 9–10 | XY of unit vector towards the sun in the respective local frame |
| 11 | Light gain, 1 at test daylight, reduce for shade and dark conditions |
| 12–16 | Lift only, ground heights or profile header as below |

The gas has no ground tint. Dust uses the terrain at the point under
the lip. Wet mud lifts less than a dry road. Water suppresses dust.
Snow is an art swatch. Season and wetness selection depend on the
engine. Both materials use precomputed transmission from overhead and
four sides. They approximate incoming light, so they need the host's
light gain. Neither casts light.

## Terrain

Use AContentionMapView::DrawnGroundM at the sample positions converted
to map XY. Sample heights in metres relative to the same ground
origin. Sample once on emission and keep the height range with the
instance. Only the texture coordinates move with wind and seed.

* On even ground, use the nine samples in SAMPLES in [muzzle.py](muzzle.py).
  Rows go from −12 to +12 m in Y and columns from −9 to +15 m in X.
  For each height h calculate q = 512 + round(h / 0.02). Pack each
  adjacent pair as q0 + 1024 × q1, then send the final q8 alone.
  Use the rounded heights to compute the box bounds. The range is
  ±10.22 m. Keep these data as float32.
* On rough ground use a slot of a shared 256² linear R8 GroundAtlas
  on the Lift batch's dynamic material. Bilinear filtering, no mips.
  Slots 0–63 are 32² pixels in row order. Reserve until the shot dies.
  Sample the same rectangle at 32 points per axis, endpoints included.
  X varies fastest. Encode height as round(255 × (h − low)/(high − low)).
  Use at least 0.01 m range. Upload this 1 KiB tile before setting
  floats 12–16 to (low, high, 0, 0, −1 − slot). The default T_Bed is
  neutral. Keep the nine-sample path until that upload is available.
  A stale slot draws another shot's ground. Check new craters under
  lingering dust if the height field changes mid-shot.

## Verification

The ground field has a fast outward roll, a patchy wake and a slower
settling tail. At 0.512 s in the uncompressed source, 79.7% of the
projected opacity area was ahead of the muzzle. The density-weighted
height was 0.37 m. The jet comes from a Blender gas solve, with a
brief central pulse and weaker side flows. Both clips use the
same roof lighting encoding. At each voxel, R carries skylight and
lateral fill, G and B store the two signed horizontal differences
and A stores square-root density. Linear texture filtering stays
inside the selected frame and the terminal frames are clear.

I tested the installed materials in a private empty level on D3D12
SM6. With the two run-13 tank meshes, the test reads linear colour
at the pixel pitch of a 1920-wide view with a 50° horizontal field
of view. Dust and gas registered at three angles at both camera
heights. An opaque blocker and a reset both gave zero signal. The
test used one 8% slope and six separate ground patches from Vale's
installed grade file. The patch test uses a private G8 texture via
the GroundAtlas parameter. It does not exercise streaming updates.

The ground profile check compares reconstructed heights against
the measured half-metre grid in the inner part of six 24 m squares.
Before adding the profile, the largest miss was 1.34 m beside a
lane. The 32² profile brought that to 0.176 m. The largest 95th
percentile error was 0.107 m. These checks only cover places with
full grade weight and no new craters.

A separate 1920 × 1080 test placed ten tanks in two rows, all firing
together over a flat plane. An 8 lux sun lit the tanks. No shadows,
sky or other battle effects. Each of four passes per height used
12 warmups and 48 sets of three paired draws in rotating order.
Each mode writes the same instance data and reads a centre pixel.

| Camera | Dust above hidden | Dust and gas above hidden |
| --- | --- | --- |
| 40 m | 1.17–1.42 ms | 1.51–1.91 ms |
| 150 m | 0.22–0.30 ms | 0.32–0.39 ms |

The ranges cover the four medians on an RTX 2080 Ti. Elapsed time
includes Python, rendering and readback stalls. Some volumes extend
outside the view. Measure full battle GPU time, texture updates
and frame pacing before changing effect budgets. The Unreal lane
still needs to check scale, flash continuity, tint under the battle
sky, terrain contact, simultaneous shots and unit visibility in Vale.

## Rebuild in private staging

Use an empty output path. Standalone Python needs NumPy and Pillow.
Blender 5.3 includes NumPy and OpenVDB. A fresh gas solve may differ
from the release. Keep the existing delivery until a new one has
passed the checks.

```powershell
$out = 'Saved/Court/MuzzleRebuild'
$kit = 'D:/Contention/work/assets-r13-army'
blender -b --factory-startup -t 4 --python-exit-code 1 --python tools/art/court/muzzle_gas.py -- "$out/Gas"
blender -b --factory-startup -t 4 --python-exit-code 1 --python tools/art/court/muzzle_extract.py -- "$out/Gas" "$out/jet.npy"
python -B tools/art/court/muzzle_bake.py "$out/jet.npy" "$out/Pack"
python -B tools/art/court/muzzle_check.py "$out/Pack" $kit
python -B tools/art/court/muzzle_grade.py Content/Environment/Vale/grade.rg32f "$out/Terrain"
python -B tools/art/court/muzzle_check.py Saved/Court/Bore1081 $kit --release
python -B -m unittest discover -s tools/art/court -p test_muzzle.py
```

Use a blank private 5.8 project with Interchange, Python, Editor
Scripting Utilities and ProceduralMeshComponent. Copy the intact
ADC and EDP MBT hulls and turrets, their damaged turrets and the
Run13 materials and textures under Content/Units/Vehicles. Add the
court tools to sys.path. Use pathlib Paths. Call muzzle_import.run
with the pack path and False to build from the pinned sources.
For a new bake, check the source hashes before changing the pin.
Copy the seven Bore packages to a separate blank test project with
the same prerequisites. Use the editor lock and 60-second gap for
every commandlet. Run the following in that copy with rendering
enabled, D3D12 SM6 and static lighting disabled.

```python
import muzzle_import
import muzzle_gpu
muzzle_import.run(pack, True)
muzzle_gpu.check_tips()
muzzle_gpu.run(profile_folder=terrain)
muzzle_gpu.run(timing=True)
```

Here terrain points to the Terrain folder produced by muzzle_grade.
That test imports T_TestGrade in the test copy. Leave it out of
the release. Check the logs for shader failures even if Unreal
returns success. The tip readback uses editor vertex access only.
