# Directional tank dust for #1081

18 December 2026 · #904 and #916 · source measurements and private test procedure

The [four sources](front_release.json) in `Saved/Court/Front1081`
fit the [existing gun effect](MUZZLE.md). The forward edge rolls up
in broken lobes while heavier streaks stay low on the flanks. The
centre clears under the lip. Only the Lift volume and its hash in
`bore.json` change. The gas and neutral ground atlas are byte-identical
to Bore1081. The old pack and its pins stay available for rollback.

## Unreal handoff

For an opt-in build via `tools/unreal/setup_bore.py`, select all
three together in the Unreal lane before rebuilding the Bore group.

- Set `CONTENTION_BORE` to the new directory.
- Select `front_release.json` as RELEASE for preflight, retaining the
  checks on all four files before any change to existing packages.
- Pass `front=True` to `bore.run(SOURCE, verify, front=True)` for
  both build and verify. Keep the current builder root and defaults.

The default still expects Bore1081. Use one version at a time.
Reuse the event and the existing two batches, light, pigment, wind,
terrain samples, seed, sound, lifetime and limits. No additional
simulation or renderer inputs. The shape is a fixed field with the
existing shot variation. It cannot respond to blast shielding by a wall.

## What changed in the field

The numbers below come from [front_check.py](front_check.py) on
the two pinned source volumes, before GPU compression. Height is
the density-weighted mean above flat grade. The nose covers ±45°
about the barrel. The flanks cover the two adjacent 90° sectors.
Area integrates overhead opacity at unit load. Forward CV measures
how unevenly that opacity splits across 36 equal sectors in the
forward half, using standard deviation divided by the mean.

| Age | Source | Nose | Flanks | Area | Forward CV | Peak opacity |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| 0.512 s | Bore | 37 cm | 37 cm | 42.41 m² | 0.41 | 81% |
| 0.512 s | Front | 69 cm | 34 cm | 41.92 m² | 0.56 | 85% |
| 0.838 s | Bore | 39 cm | 39 cm | 45.62 m² | 0.35 | 73% |
| 0.838 s | Front | 69 cm | 36 cm | 46.96 m² | 0.56 | 84% |

## Reproduce

Run with the original four root sources available. Use a new output
directory. The bake checks the original manifest, Jet and Bed against
their original pins before creating the output. The report checks
both sets of four hashes and the original 64-frame constraints.

```powershell
$old = 'Saved/Court/Bore1081'
$new = 'Saved/Court/FrontTrial'
python -B tools/art/court/front_bake.py $old $new
python -B tools/art/court/front_check.py $old $new
python -B -m unittest discover -s tools/art -p test_blast_front.py
```

Use the blank UE 5.8 project and terrain fixture in [MUZZLE.md](MUZZLE.md).
Include the seven original Bore test packages and both tanks. In a
private Python commandlet with the court folder on the module path
make an isolated builder as in the engine lane. Here `pack` is the
new source directory as a pathlib Path. Set `verify` to False on
the first run and True after reopening.

```python
import importlib.util
import muzzle_import
import muzzle_gpu

spec = importlib.util.spec_from_file_location('front_instance', muzzle_import.__file__)
front = importlib.util.module_from_spec(spec)
spec.loader.exec_module(front)
front.ROOT = '/Game/Bench/Court/Front'
for fn in (front.upload, front.volume, front.make):
    fn.__kwdefaults__['root'] = front.ROOT
front.run(pack, verify, front=True)
if verify:
    muzzle_gpu.check_tips()
    muzzle_gpu.run(profile_folder=terrain, front=True)
    muzzle_gpu.run(timing=True)
    muzzle_gpu.run(timing=True, front=True)
    muzzle_gpu.run(compare=True)
```

The terrain check creates a test texture and needs a clean test
copy. Keep at least 60 seconds between editor runs. Check the
log for shader failures. Only the four root sources go to Unreal.

## Reading the checks

The paired check alternates the two Lift materials on an unlit flat
stage with gas off. It uses red-channel energy at 0.21, 0.512 and
0.838 s and the existing 40 m and 150 m camera settings. The target
is a 1024 × 640 centre crop at the original pixel scale. The depth
difference with the turret hidden selects the rightmost fifth of
its visible span, an estimate of the end of the barrel in this
side view. The test rejects red above 0.005 there on Front or
a total Front to Bore ratio outside the open interval (0.7, 1.35).
This checks occlusion and gross signal change. The ten-shot timing
fixture includes readback and instance updates. The battle still
needs a check of the shape, wind, ground contact and renderer cost.
