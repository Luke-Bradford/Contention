# Ground bursts on Vale slopes

20 Dec 2026 · #916 · #1152 · **Unreal staging**. No battle binding in this change.

Open More studies → Ground bursts in the local `Saved/Art/index.html` or
append `?bursts`. The bank takes the first hit, the field the second.
Pause on **Bank** or **Field**, switch height and compare **Before**
with **Settled**. The parked tank gives scale. These are two synthetic
events 0.4 s apart at the coordinates of two rejected mortar effects.
The sequence isolates dust, fragments and the mark. It omits the weapon,
flash, crater, long smoke, sound, casualties and damage to the tank.

## What failed

On the original 1 m terrain in the #1234 test, `Eject` refused both
mortar sites. Tilting the whole effect to an average plane would put
debris in the air or inside the bank. These packages put each fragment's
base on the individual terrain triangles. The plume rises vertically.
The grain and outline of the soil mark vary with the shot. The first
version left an empty ring on uncut terrain. The centre now shows
disturbed soil where the drawn surface is close to the survey.

Reconstruction from the Vale grade on main `99bce1c1`. The first three
locations are from #1234. The fourth is a northern #1116 road probe.
The ring columns give maximum height residuals from a least-squares
plane through eight samples 4 m out, then checked at sixteen 8 m out.
The last column measures a different thing, the worst absolute
difference between the packed CPU lookup and the drawn triangle model.

| East, north (m) | Surface trial | Inner (m) | Outer (m) | Resting error (mm) |
| --- | --- | ---: | ---: | ---: |
| 393, 796 | soil | 0.5484 | 2.7505 | 4.345 |
| 370, 776 | soil | 0.1099 | 0.5364 | 4.518 |
| 373, 797 | soil | 0.4507 | 1.3063 | 5.640 |
| 460.3, 828.8 | road | 0.0230 | 0.2182 | 2.971 |

32 headings per site × 160 fragments × 5 base corners. Each lookup
uses the original geometry before FBX import. The test excludes sim
damage, GPU precision, rasterisation and physical collisions. The
cannon site differs slightly from the logged 0.453 and 1.302 m. The
road trial tests the height calculation only. Grass crosses this
lane in the stage. It cannot establish a correct asphalt match.

## Unreal trial request

Use a separate opt-in comparison. Keep [Eject](EJECT.md) and its
fallback intact. Try this only after a height rejection (`InnerRing`,
`OuterRing` or `Landing`). Keep the weapon, receiver, patch, vehicle,
visibility, timing and capacity checks. Require **visible** asphalt
for road. Keep grass-painted road cells, village street meshes, wet or
mixed surfaces and obstructed sites on their existing paths.

1. Verify [the seven files](strata_install.json) from
   `Saved/Court/Strata916Kit`. They use the existing Eject volume and
   fallout textures for both cues under `/Game/Bench/Court/Eject`.
   Check [their pins](eject_release.json) from `Saved/Court/Eject904`.
   The separate `StrataProbe` texture used by the study stays out of
   the delivery. Never use the default neutral texture to admit a hit.
2. Use [profile](strata.py) on the default 1 m Vale mesh. Sample 26 × 26
   drawn vertices at integer metres, starting at floor(contact) minus
   12 in each sim axis. Include earlier damage. Reject missing vertices,
   non-finite heights and ranges over 4 m. Use the actual landing
   surface. If a new crater changes it relative to the pre-hit test,
   keep the fallback until the new footprint is sampled and verified.
   The depth gate alone cannot keep solids off a new hole.
3. Each 32 × 32 slot stores a 25 × 25 grid of RGBA8 cells with corners
   SW, SE, NW, NE. X increases east, rows increase north. Join SW to NE.
   Use linear uncompressed bytes, no mips, no streaming. Bind the same
   256 × 256 texture to `ShotGround` on the volume and `Bed` on the chips.
   Publish the 4 KiB update before either instance can draw. Hold the
   slot through settlement and retire both before reuse. Keep the
   game's lower limits. All 64 slots together take 256 KiB at mip zero.
4. Use an upright pair with the same UE yaw in radians from the event
   seed. East is world +X and north is −Y. Seat the unit-scale
   `SM_<cue>` at the triangle contact. Use the engine 100 cm cube
   with `M_<cue>`, scale and centre offset from `site.cube(cue)`.
   The vertical field is 13 m for soil and 7.2 m for road. Allow for
   the full range of the bed in the bounds. Disable collision and cast
   shadows on both batches.
5. Append `site.header()` to the original ten Eject floats and to the
   first two on the fragments, giving 17 and 9 respectively. The order
   is slot, low relative to contact, span, fractional east and north
   each plus 12, cosine and sine of yaw. Use metres and transform sun
   and wind into this yaw frame. The same confirmed event clocks both.
   Preserve the original flash, crater, long smoke and sound once.
   Test return to view, expiry, ground revision, reset, slot exhaustion
   and visibility changes. Retire stale landings. A lost texture or
   failed survey must leave the original response available.

No new sim rules. The two fields and landing shapes are authored per
surface. Seed, heading, wind, light and local height change the result.
The trajectories include one skip and a visual floor. The chip bases
conform to the slope without a rigid-body simulation.

## Reproduce and measure

Use the tools under `tools/art/court` on an isolated local stage. Example
paths below assume a private study folder `Saved/Court/StrataTest` and
the existing local kits in `Saved/Court`. Run from the repository root.

```powershell
python -B tools/art/court/strata_contact.py Saved/Court/Organic Saved/Court/Eject904/Bake
python -B tools/art/court/strata_fixture.py Saved/Court/Organic Saved/Court/StrataTest/Blend
python -B tools/art/court/reed_field.py Saved/Court/Organic Saved/Court/Furrow916Kit Saved/Court/StrataTest/Shoulder
```

Use a disposable UE 5.8 project under that study folder with private copies
of Vale ground from #1234, Bough, the Ardent hull and turret with Run13,
the Alder, Reed and Wattle deliveries, and the pinned Eject packages.
The field uses Gun916Kit for the verge. As in the other Vale studies, set
`CONTENTION_REPO` to the checkout and `CONTENTION_VALE_GROUND` to
Furrow916Kit. Put `tools/art/court` and `tools/unreal` on the Python path.
Use D3D12 SM6, rendering enabled and the legacy FBX importer. Respect
the shared editor lock and 60 s gap. Call
`strata_study.record(root, dest, reopen=False)` with the study folder
as root and a fresh output path. Reopen with `reopen=True` to verify
saved graphs and add `film=True` to render 112 frames per height
at 30 fps. All paths passed to Python functions are Path objects.

The still sweep compares clear, launch, rise, fall and rest, two
isolated layers, a deliberately wrong slot (`Below`), the reduced
march and both single-site trials. Reload uses the same local inputs.
The two layers share one height texture. No upload code runs in battle
yet. A full soil march uses up to 31 steps near the camera, 16 at
distance, plus one bed lookup per step. Standard Eject caps are 21
and 13. Two simultaneous soil hits in the last isolated still run
gave the following whole-frame medians in ms, including a synchronous
pixel read. The first four of 22 repetitions are discarded.

| Camera | Empty | 0.60 s | Reduced | Settled |
| --- | ---: | ---: | ---: | ---: |
| 40 m | 6.750 | 7.186 | 7.016 | 6.615 |
| 150 m | 7.194 | 6.756 | 6.668 | 7.057 |

Noise exceeds some differences. These numbers cannot establish the
incremental GPU cost. Ask Unreal for the same battle with the trial
off and on, overlapping bursts and 30 settled marks, including
survey and texture upload costs. Check grazing angles for faint
sampling grain. Test default and low sun separately under #1190.
The present trial uses the daytime light input.
