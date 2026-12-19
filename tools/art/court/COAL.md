# Fire in the hull at two exposures

19 December 2026 · #916 · private Unreal staging

Open `Saved/Art/index.html?smoke`. Use **Before**, **After**, the two
heights and **Try EV 12**. [Tank film](SPUR.md) uses the revised
materials at the field entrance. The comparison keeps the same staged Ardent hit,
lighting direction, 50° horizontal FOV and time (+4.33 s). At each EV,
direct illumination, firelight and fog inputs are scaled together to keep
the surrounding field comparable. These are controlled camera tests.
They do not reproduce the actual light or adaptation history in Vale.

The old Sky control only drives haze and the ambient part of the ash.
At the bright setting, 0.075 darkened the smoke but the brightest orange
samples still clipped red. At EV 12 the flame itself was hard to see.

## Material change

Keep Sky at 1 for the first A/B. The candidate multiplies integrated
unlit RGB by `View.OneOverPreExposure` once, before returning straight
colour. The verge burst and its soil deposit use the same correction.
Do not stack an inverse adaptation node or external exposure factor on
top. The fire expands at the socket. A periodic offset in metres rolls
the soot with the original Drift cycle, fading the finer motion at
distance. Dense soot gets less fill and the sunward folds pick up light.
The sampled density can change. The integration, scene depth clip,
textures, sample counts and instance slots stay the same.

- The three private materials in `Saved/Court/Coal916Kit/` use the
  existing Bench textures. Verify relative paths against
  `coal_release.json`. Keep earlier deliveries unchanged.
- In the game importer use `coal_shader.SHADERS[name]` for HullFire
  and Brew together. Keep their current bound texture objects and
  instance layouts. Switch at 2.25 s for an admitted ammunition event.
  Trial `verge` separately with Light near 1 and without any earlier
  exposure compensation. Check what the current live path actually
  passes. Road remains unchanged. No game assets are in this delivery.
- For a staging rebuild follow [ARDENT.md](ARDENT.md) with the same
  physical private Reload project and the trace in `root/Trace`.
  Keep the existing Hull907, Brew907 and Eject assets in place. Use
  D3D12 SM6 with extended luminance range. Run `coal_import.build(root)`
  in a fresh destination. If interrupted, close without saving and
  start from another physical copy of the source project without
  `Content/Bench/Court/Embers`. Never reuse a partial build.
  In a new editor process run
  `coal_profile.run(root)`, then `coal_study.record(root, dest)`.
  Use the shared editor lock and 60 second gap.
- Outside Unreal, run `python tools/art/court/coal_check.py <dest>` on
  the full PNGs. Compare median RGB within 1.3 m of the projected plume
  axis 5–10 m up, excluding the base mask. Warm counts use R minus B
  above 70 in the projected base region. These regions include scenery.

## Staging measurements

Locked histogram bounds at EV −4 with bias −0.3 and EV 12 with zero
bias. A manual +0.13 control gave similar corrected samples.

| Height and setting | Plume RGB before → after | Warm pixels before → after |
| --- | --- | --- |
| 40 m EV −4 | 192/186/181 → 45/42/35 | 781 → 2318 |
| 40 m EV 12 | 26/24/18 → 45/42/35 | 436 → 2314 |
| 150 m EV −4 | 198/193/187 → 41/39/33 | 24 → 170 |
| 150 m EV 12 | 22/21/16 → 41/39/33 | 23 → 169 |

On reload include frames 57–64 and 94–101 at 30 Hz to inspect Drift
wrap and the Brew to HullFire handover. The EV −4 mean absolute RGB
change over the two masks from 97 to 98 was 1.7 levels at 40 m and
1.5 at 150 m, within the neighbouring frame changes. Each exported
pose settles for five draws. Real-time camera cuts still need testing.

Five stationary wrecks on a plain floor at 1920 × 1080, alternating
material order, 12 warm-up and 40 measured pairs per pass. Median paired
capture plus synchronous pixel readback deltas on the final reload,
in ms for the outward and return passes respectively.

| Material | 40 m | 150 m |
| --- | --- | --- |
| HullFire | +0.165 / +0.188 | +0.068 / −0.051 |
| Brew | +0.117 / +0.034 | −0.110 / +0.070 |

The far results change sign. These timings include CPU and synchronization
noise. They cannot establish a GPU budget. The verge material needs its
own volley measurement. The column still loses internal definition against
dark foliage, the flash barely lights the turret underside and the charred
hull loses too much surviving paint. Battle cost, camera transitions,
lighting in the actual presets and PO acceptance remain open.
