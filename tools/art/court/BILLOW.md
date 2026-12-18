# Lingering shell smoke · #904 and #916

18 December 2026 · Private art delivery for Brodek Vale.

The four cards in the battle emitter start with a compact,
opaque puff and keep swelling long after the dirt falls. This replacement
starts transparent, opens up behind the burst, then lets light through
the breaking cloud. Keep the immediate dirt impulse and the late
drift on the same event clock.

## Unreal handoff

* The four [pinned files](billow_release.json) live in
  `Saved/Court/Billow904`. Keep Combat/Import as delivered.
  For a texture-only trial, give the shell's `T_FxSmokeHeavy` the new
  `smoke_heavy.png` source, with sRGB and alpha. Keep the existing
  SubUV grid, pivot, tint, particle count and lifetime. The two linear lighting
  atlases pack right/left/top and bottom/back/front. Both use the
  same opacity as the colour texture. The current shell material uses only colour.
* For a full rebuild, run the first command below into a fresh folder
  and use its absolute path as `--tex-dir` in the usual
  `tools/unreal/build_vfx.py` workflow. Keep the folder if Unreal uses
  those files as reimport sources. The helper checks the original Combat
  index, all five retained textures, the four new files and the playback
  record before publishing the six inputs. Pass the main checkout's
  Court directory if working from a lane worktree.
* Smoke starts at 0.35 s. Its authored eight seconds stretch over the
  existing 10–14 s particle lifetimes. Leave one smoke emitter active on
  both the Niagara fallback and the surface burst path (#1154).
  Keep the trajectory from the existing emitter settings. Wind from
  the simulation remains a separate integration question.
* In Vale check the mortar volley at (430, 400) and a fallback hit near
  (473.5, 34.7) at 40 m and 150 m. Follow the flash into the dirt, the
  first roll past the chips and the reveal of the crater and nearby
  vehicles. Check repeated hits from a moving camera, low sun and night,
  sound at contact, cold texture loads and actual GPU cost. Keep the
  #1152 road exclusions. A smoke change cannot seat loose asphalt on
  uneven ground.

```text
python -B tools/art/court/billow_kit.py Saved/Court Saved/Court/BillowInputs
python -B -m unittest discover -s tools/art -p test_shell_smoke.py
```

## Rebuild the source

Use Blender 5.3 on CPU, from the repository root, with fresh output
folders. A new simulation may produce different hashes.

```text
blender -b --factory-startup -t 12 --python-exit-code 1 -P tools/art/court/billow_gas.py -- Saved/Court/BillowGas
blender -b --factory-startup -t 12 --python-exit-code 1 -P tools/art/court/billow.py -- Saved/Court/BillowGas Saved/Court/BillowRender
```

Nine short, offset inlets feed an 80-frame, 224³ gas simulation. A
separate soot tracer follows the velocity field between frames.
The tracer adds cross-axis shear and conserves mass. Before lighting,
a vertical falloff removes the flat gas floor where the ground dust
belongs. Integrate light through the density in six directions. One
orthographic projection covers the full clip. Retiming advances
through the pressure impulse quickly, then slows down for the drift.
Interpolate with associated opacity, then store straight alpha. Leave
eight clear texels around each tile for the first three mip reductions.

## Checks · isolated Unreal 5.8 stage

The atlas check compares all three sets of opacity bytes and every
tile, including the transition between rows. An earlier version lost
3.87 percentage points of mean opacity in one scanline near the
ground. The replacement lost at most 0.35 there. Total opacity over
the 64 tiles fell by 17.1%. Peak summed opacity moved from frame 36
to 11, counting from zero. Frames 0 and 63 are clear.

A separate SM6 test used four instanced planes at unit weapon scale,
facing the camera, with the shell emitter's tint, pivot, blended frames
and two-metre depth fade. Each plane used a fixed offset within 4.2 m,
tilt within 10°, initial width 19–24 m, growth to 1.35× and a lifetime
within 10–14 s. Motion used constant acceleration with linear drag.
Compare identical placements on level Vale ground and street asphalt.
Use 1920-wide pixel density, 50° horizontal field of view, pitches
42.18° and 52.78°, texture streaming disabled. These are smoke-only
material measurements with fixed inputs. The game chooses its own
offsets, draws the other emitters and scales the effect with range.

At 2.625 s, when the surface kit settles, measure the absolute change
in linear R + 0.6 G + 0.25 B against each bare surface. For differences
d, effective area is (sum d)² / sum(d²), independent of uniform gain.

| Surface | Camera | Effective pixels before → after | Summed difference ratio |
|---|---:|---:|---:|
| Ground | 40 m | 50,562 → 185,164 | 2.72 |
| Ground | 150 m | 4,840 → 18,945 | 2.22 |
| Asphalt | 40 m | 64,686 → 212,356 | 3.06 |
| Asphalt | 150 m | 6,014 → 18,818 | 3.05 |

Across twelve samples over ground, the largest summed difference
moved from 7.4 s to 4.2 s at both heights. At 11 s it was about
half the original. The new layer left the background unchanged at
0.35 s and both versions cleared at 14.5 s. No signal over 0.015
touched the crop edges in these comparisons.

## Overlap with the surface burst

With the [Eject904](EJECT.md) materials and 160 fragments, compare
the change when enabling the burst against the same scene with the
burst off. Divide by that difference without smoke. Ratios measure
contrast, can exceed one and do not count visible objects. Use yaw
0.892 radians and seed 0.341036. Hold the burst clock at 2.625 s once
settled. At 14.5 s both smoke layers had cleared and the recovered
surface matched the original settled readback exactly.

| Burst at 2.625 s | 40 m before → after | 150 m before → after |
|---|---:|---:|
| Soil | 75% → 92% | 71% → 90% |
| Asphalt | 55% → 71% | 51% → 64% |

I also disabled the deposit and measured airborne dust and solid
fragments separately. The first pass left just 84% of the fragment
signal over soil at 150 m and 0.8 s. Easing the density in before
lighting brought that to 98%. At that instant the dust retained
101%. Repeating with different smoke offsets and seed 0.81217 gave
99% for fragments and 103% for dust. At 40 m the fragment ratios
were 98% for both placements.

Occlusion is still stronger at some ages. At 150 m and 1.2 s, soil
fragments fell from 90% to 88% and from 96% to 91% against the
original game smoke. Asphalt fragments fell from 80% to 69% at
1.65 s, and isolated asphalt dust from 110% to 79% at 0.8 s. No
road site passed the #1154 Vale sample. These are controls on a
flat test surface. The light, connected soil deposits visible in
the first battle integration need a separate material correction.

## Cost of the four planes

On an RTX 2080 Ti, overlap 30 hits in a 6 by 5 grid on ground, spaced
7.2 by 6.2 m with ages 1.2 + 0.27 i seconds for i from 0 through 29.
Rotate hidden, original and replacement at 1920 × 1080. For each
setting, settle once then time three scene draws with synchronous
single-pixel reads and divide by three. Discard ten triplets. Take
the median of 36 paired differences. Three runs per height gave
the following results in milliseconds.

| Height | Replacement minus original | Replacement minus hidden |
|---|---|---|
| 40 m | +0.0003, −0.0090, −0.0960 | 3.0762, 3.2033, 3.1040 |
| 150 m | +0.0021, +0.0082, +0.0039 | 0.5851, 0.5588, 0.6099 |

These wall times include synchronization. No speedup or live GPU
budget follows from them. The four planes still share one projected
clip. Check repetition, exposure and parallax in the actual volley.
