# Rocket and missile exhaust · #916 and #904

18 December 2026 · follow-up to #1062 · Unreal 5.8 SM6 staging

The [private pack](wake_release.json) is in `Saved/Court/Wake1062`. Copy
the two assets under Install/Content, keeping their paths. T_Wake.png
is the rebuild source. No dependency on /Game/Fx or shared art edits.

## Unreal handoff

Use M_Wake on the existing 100 cm plane only for admitted
`LayTrail` segments with `bLine` true. Keep the #1062 transform,
projected length, width, wind, clock, visibility, random draws and
LingerCap. Keep the motor, tracer, impact and sound. Leave tank guns,
grenades, backblast and ordinary puffs alone. Fall back to the
existing path when the material is missing or FxTrail is off.

Send each segment once. One option is a separate instanced batch with
the same six-float stride. Sort far to near and clear on reset. Check
overlap against the main puff batch, as separate batches lose global
per-puff order. Another option is to select the texture inside the
existing sorted path.

| Float | Trail value |
| --- | --- |
| 0–2 | P.Colour RGB, including shade |
| 3 | P.Alpha0 × min(1, age / 0.055) × (1 − T) × Real / Size |
| 4 | P.Cell as an integer 0–3 |
| 5 | T, age / P.Life |

Age is seconds since P.Born. Real and Size are the positive widths
before and after the game's distance adjustment. The ratio compensates
for the extra overlap at 150 m. The short fade replaces the 0.25 s ramp
for these segments only. Do not apply both. The last two floats replace
the old pair of half-cell offsets.

The [bake](wake_bake.py) projects a bundle of 128 filaments at three
stages of mixing through rotating regions of air. The 512² linear BC7
texture has four 128 × 512 columns. R shades the smoke, A is fresh
coverage, G loose and B dispersed. [M_Wake](wake_import.py) reads one
sample, blending coverage at 0%, 24% and 66% of segment life. The
material maps local X to texture V and clamps the mip footprint inside
the column. It uses the same non-directional translucent lighting and
120 cm depth fade as M_VfxPuff. The test GPU reported 384 KiB.

## What the checks show

The [fixture](wake_line.py) uses the game's width, overlap and drift
ranges with its own repeatable draws. It lays 64 segments across 96 m
at 250 m/s in a 2 m/s crosswind. It uses continuous release times at
the end of each 1.5 m interval. Guided missiles in battle stamp the
update time on newly laid segments. Check the worst frame interval
for a gap behind the motor and jumps when the aim changes.

The [readback](wake_gpu.py) compares the current puff and proposed
binding against white in a dark level. The 768 × 256 crop has 1920-wide
pixel pitch. Gap is distance from the modelled motor to the first
pixel above 5% opacity at mid-flight. Peak is maximum opacity in the
crop half a second later. The motor light itself is excluded.

| Camera | Gap, old → new | Peak, old → new |
| --- | --- | --- |
| 40 m | 5.57 → 2.44 m | 70% → 45% |
| 150 m | 4.04 → 2.23 m | 90% → 40% |

Both comparisons include the proposed timing and overlap compensation.
The new trail had no empty column in the central 512 pixels at 0.5 or
2 seconds. The blocker and expiry checks passed the 0.1% peak opacity
limit. Live lighting, visibility, tracer alignment, wind changes and
sorting against other smoke still need checking in battle.

### Guided timing

`Render` calls `TrailMissiles` after building its particle arrays. New
segments are stamped with Now. At 30 Hz a 250 m/s head travels 8.33 m
between updates. Even the new strip can leave a gap. With the same
new material on each side, the fixed-speed fixture gave these gaps.

| Camera | Stamped at 30 Hz | Stamped at 60 Hz | Interpolated at either rate |
| --- | --- | --- | --- |
| 40 m | 8.03 m | 3.91 m | 2.44 m |
| 150 m | 7.13 m | 3.86 m | 2.23 m |

Please test emitting guided segments before the particle draw loop,
after expiry and the live-count refresh. Preserve missile resolution
order. In the existing `At <= A` loop, estimate seconds since crossing
as `clamp((A - At) * span, 0, elapsed)` with span equal to the flight
duration used for A. In TrailMissiles the span is max(0.02, T.Arrive −
T.Born) and A is (Now − T.Born) / span clamped to [0, 1]. The fixture
uses seconds from launch, so T.Born is zero there. Bound elapsed to
the current presentation step.
At this first eligible update set Born = Now − offset once. At every
draw use age = draw time − Born. The fixture returns that age. It
reconstructs the first eligible update from the draw time. Keep the sim,
arrival, aim and impact clocks unchanged. This test assumes constant
speed and a fixed aim point. Check pause, retarget, veer, very short
flights and the last interval on arrival in battle.

### Timing cost

For a cost comparison the timing mode alternates a hidden baseline,
the current material and the new one on eight parallel trails in a
1080p target under a 6 lux light. There are 512 fixed segments per
visible batch. Some extend outside the view. It reports the medians
of 48 paired draws over three passes at each height, after 24 warmup
draws. On the RTX 2080 Ti the last run's new minus old medians were
0.010 to 0.070 ms at 40 m and −0.033 to 0.075 ms at 150 m. These
small deltas include readback noise. Measure uploads, sorting and
other effects separately in battle.

## Recheck

1. Run `python -B -m unittest discover -s tools/art/court -p test_wake.py`.
   For a new bake use `python -B tools/art/court/wake_bake.py Saved/Court/WakeRebuild`
   with NumPy and Pillow and a new destination. Check hashes before
   switching releases. The importer rejects a changed PNG. The tests
   pin decoded RGBA on every host and check the PNG bytes with the
   release zlib. A different zlib reports that file test as skipped.
2. Use a blank private project with Python, Interchange and Editor
   Scripting Utilities. Copy Vfx/M_VfxPuff and Vfx/Textures/T_VfxPuff
   from Content, preserving paths. Put tools/art/court on sys.path.
   With `folder` a pathlib Path to the pack, call
   `wake_import.run(folder, False)` to build. In a second clean project
   with the two installed packages use `wake_import.run(folder, True)`
   to verify the pack and installed hashes. Only exact copies of the
   release pass. Follow with `wake_gpu.run()` and optionally
   `wake_gpu.run(timing=True)`. Use D3D12 SM6, commandlet rendering and
   static lighting off, with the editor lock and 60-second gap.
3. Recheck in Vale with the weapon, target and ground visible. Include
   crossings with blast dust, a long range shot at the 120-segment cap
   and turns of the camera. Measure the mixed battle's GPU and frame
   times before accepting the change.
