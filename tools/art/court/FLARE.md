# Fire among the fallen rafters

18 December 2026 · #916 · follows #1105 and #1106

As the roof gives way the flame should spread and lift above the
broken roof, with dark timber interrupting the hot core. The previous
material left most of the heat very close to the wood. Each ray now
uses the space from the measured timber surface to the top of the bay.
The flame widens faster across the short side. The existing turbulent
field still drives both colour and extinction. A soft fade clears
the sides and top. All six sources stay fixed for each orientation.

Both column materials darken dense or shaded smoke as Ember rises
from 0.35 to 1. The change is in scattered daylight. The glow at
the foot, opacity, wind, sim cloud and ground coverage are unchanged.
The intermediate fire at 0.7 gets part of the effect. With no fire
there is no extra darkening.

## Battle integration

Unreal lane, rebuild with `tools/unreal/setup_hearth.py` and
`tools/unreal/setup_roof_column.py`. Keep the existing texture inputs,
tables, slot counts and ember sources. Use the current stage clock.
Do not copy private comparison materials into Battle.

Check the house and barn through collapse on Brodek Vale at 40 and
150 m. Include a side view with a surviving wall, night, wind, redraw,
the last ember and the transition to cold smoke. Look for exposed
straight edges, sheets of light covering the wood, sparks detached
from the fuel and a jump in the plume as the roof disappears.
Check three burning buildings with five wrecks for sorting and cost.
A bay still ends at its original bounds. If fire is confined to
isolated spots in a large building, compare the selected bays with
the actual exposed rafters before increasing intensity.

## Private comparison

The [three material packages](flare_release.json) in
`Saved/Court/Flare1035` use the existing [fire](gable_release.json)
and [column](column_release.json) textures. The original materials
and [steady plume](plume_release.json) remain available for comparison.

1. Check the release files and their SHA-256 entries. In a blank
   UE 5.8 D3D12 SM6 project follow the [roof test](GABLE.md)
   prerequisites and include Plume1035. Keep paths under
   `Install/Content` and put `tools/art/court` on the Python path.
2. Add Flare1035, or call `flare_build.build()` once in a clean
   copy without that folder. Reopen in a fresh process.
3. Call `gable_gpu.run(Path(PACK), compare=True)` on the empty
   untitled level with PACK pointing to Gable1035. The in-memory
   test uses unlit geometry and the game pitches at the pixel
   density of a 1920-wide, 50° horizontal field of view.

## Measurements on 535da07 with this change

Eight phases, alternating mirror, on each of six roofs at both
heights gave 96 matched pairs. Effective area is the square of summed
linear red divided by the sum of squared red. Uniform gain cancels.
Area increased by 2.35–3.29×. The test also limits each red peak to
three times its paired original. The counts below use 0.1 linear red
for reporting only. Each cell is the median across eight phases.

| Bay | 40 m original | 40 m revised | 150 m original | 150 m revised |
| --- | ---: | ---: | ---: | ---: |
| Sagged | 760.5 | 2138.5 | 70 | 195.5 |
| Burnt | 302 | 923.5 | 31 | 84.5 |

At phase 0.27, a foreground brick wall reduced the sagged bay's
summed red from 2615 to 1055 at 40 m and from 243 to 116 at 150 m.
A solid lid or zero strength cut it to zero. All 216 original contact
checks passed. Both brick bays ran all 64 frames at each height.
The loop transition stayed within 8% of the median frame change
in each run. Battle anti-aliasing and bloom can still affect the result.

At phase 0.29, full fire and full skylight, the steady plume retained
49% of its old summed green at 40 m and 40% at 150 m. These are
values inside the test crop. At zero heat or zero skylight both
materials matched the original per pixel in all three RGB channels.

A separate UE check exercised a single integration step. A 257×257
float target swept the side distance from 0 to 0.12 and density
from 0 to 0.006. It used the shader's fade and accumulation lines
with red and alpha both set to density, green and blue zero, Fire 1,
step 0.14 and stretch 0.76. At each density, emitted red and opacity
fell together to zero at the boundary. The largest absolute difference
between red and opacity times `1.95*density/max(.003,density)` was
below 3e-9. The floor changes the slope without a jump in light.

Six burning bays and three steady columns at 1920×1080 gave the
following changes in milliseconds per draw. Each entry is the median
of 36 pairs after eight warmups, alternating order. Each timed sample
averaged three synchronous draws with a pixel readback. The second
process used a fresh copy of the delivery.

| Height | Build project | Clean copy | Median of six |
| --- | --- | --- | ---: |
| 40 m | +1.2124, +0.0266, +0.1635 | −0.8712, +0.5957, +0.2142 | +0.19 |
| 150 m | −0.1104, +1.1650, +0.2219 | +0.5975, −0.0022, −0.8332 | +0.11 |

The spread exceeds the median change. Unreal reported 319 pixel
shader instructions for the bay, up from 301, and 314 for the
steady column, up from 307. These private measurements include
submission overhead. GPU cost in battle remains open.
