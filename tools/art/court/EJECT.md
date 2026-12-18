# Asphalt and earth thrown by the same blast · #904 and #916

The current battle passes a subsoil colour to the same open-ground
Niagara system. This optional pair replaces its dirt, grit and low
dust on confirmed ground hits. The original [Grit](GRIT.md) samples
give the asphalt a shallow grey fan and the earth a taller broken
brown one. The largest 160 fragments on each surface are solid chips.
Each skips or turns according to its flight time, bounces once and
comes to rest. The dust changes with view and light direction. The
surface keeps a broken ring of deposited material around the crater.

## Binding for Unreal

The local handoff is `Saved/Court/Eject904`. Check [the pins](eject_release.json)
under `Bake` and from the delivery root for `sha256`. Overlay
`Install/Content` on the Unreal lane's copy of `Content`. Packages
stay under `/Game/Bench/Court/Eject`.

1. Start from the admitted blast's contact, surface, seed and arrival
   time. Trial `road` on asphalt and `verge` on dry open soil or field.
   Leave water, buildings, armour, mixed receivers and wet ground on
   their own paths. Keep the existing flash, fireball, light, shake,
   crater, sound and long smoke once. Avoid doubling the dirt and
   debris. Preserve all sim visibility and damage rules.
2. Use one instanced cube with `M_<cue>` and one instance
   of `SM_<cue>` with its own opaque `M_Chip_<cue>`. Disable collision
   and shadow casting for these two batches. Each mesh contains
   2,880 triangles. Use the imported UE coordinates with local +Z
   along the fitted ground normal. Choose a fixed yaw from the event
   seed. Local X and Y remain tangential to the ground. Apply that
   same rotation to both.
3. At reference size, centre the cube 360 cm along the normal from
   contact, scale (16,16,7.6). Seat the fragment mesh at contact
   with unit scale. Use the 100 cm engine BasicShapes/Cube.
   Treat the 16 m patch as locally planar. Clip the optional deposit
   to eligible terrain by placement. It tests depth
   within 16 cm of the plane and cannot identify the receiver. Suppress
   on curbs, hedges, broken slopes and crossing geometry where that
   would stain the wrong object. Chips use the same plane and can float
   or sink on those transitions. Fall back there.
4. Write the ten floats below in order. The fragment batch takes
   just the first two. Set both from the same event clock each frame.
   `AgeS` zero hides the shot. At 2.625 s the air is clear, the
   chips are stationary and the mark remains. Stop updating then.
   Keep that state on camera return for the lifetime of the visual
   ground scar. Reclaim both batches with the mark. Use the existing
   impact fallback if either package is missing.

| Index | Name | Input |
| --- | --- | --- |
| 0 | AgeS | Elapsed presentation seconds since impact |
| 1 | Seed | Stable variation in [0,1) for flight times, spin, bounce and plume shear |
| 2 | Amount | Airborne density 0–1, default 1 |
| 3 | BedAmount | Surface deposit 0–1, default 1 |
| 4 | Light | Nonnegative ambient and exposure gain, 1 for the private daylight test, 0 in darkness |
| 5–6 | SunX, SunY | Local XY of unit direction to the light |
| 7–8 | DriftX, DriftY | Local wind offset in metres added to the authored drift, length at most 2 |
| 9 | Busy | 0 standard, 1 reduced step count for a crowded view, fixed per shot |

The field and landing positions are authored for each surface.
Vary the yaw as well as the seed. Changing the seed alone retains
the footprint while changing individual trajectories. There is no
rigid-body simulation, gameplay effect, sound source or new crater
in these assets. Varying weapon yields, weather, events on moving
objects and battle-scale performance need live checks.

## Testing the contact plane on Vale

Sample the drawn surface once on admission. A local slope alone can
miss the far ditch. For a quick rejection test, fit a plane by least
squares through the contact using eight equally spaced heights
4 m out. Reject if any of those miss the plane by more than 2 cm. Also check 16 heights
8 m out with an 8 cm limit. Both rings start on map +X. This filters
bad sites, with no guarantee between probes. For stricter placement
compare all 160 resting pivots with the surface. Each row in the
delivered `Bake/<cue>.json` starts with local X and Y in Blender metres.
Negate Y for UE before applying the shot rotation. Fall back for a
poor fit. Check the road mesh separately from terrain.

A private soil calculation used the staged grade (SHA-256 prefix
`28769d3b`) on the default 1 m triangle grid. It covered 1,538 field
locations where all sampled triangles had full grade weight. Each
had eight headings 45° apart starting at a seeded yaw. With the
inner test alone, the largest absolute vertical gap at a landing
pivot was 51 cm. Using both tests retained 630 locations. Across
806,400 landings there the 99th percentile gap was 3.91 cm and
the largest 8.05 cm. These are geometric estimates before mesh
quantisation, obstacles and craters. The study excludes the blended
street and makes no prediction about the fraction of live hits
eligible for this effect.

## Rebuild

Start in the repository root with the private Grit Kit and a fresh
output folder. A new FBX export can change the package hashes.
`eject_bake.py` uses Python with NumPy and Pillow. Blender uses its
own NumPy.

```text
python -B tools/art/court/eject_bake.py Saved/Court/Organic/Grit/Kit Saved/Court/EjectWork
blender -b --factory-startup --python-exit-code 1 -P tools/art/court/eject_mesh.py -- Saved/Court/EjectWork
python -B -m unittest discover -s tools/art/court -p test_eject.py
```

For the pinned delivery, set `folder` to a Python Path to the delivered
`Bake` directory. For an independent rebuild, inspect the new files
and update the eight bake pins in a private checkout first. Run a
blank UE 5.8 D3D12 SM6 project with Python, Editor Scripting Utilities
and Procedural Mesh Component. Use the legacy FBX importer
(`Interchange.FeatureFlags.Import.FBX=0`) and put this directory on
Python's path. Run `eject_import.run(folder)` once. The import switches
off async texture compilation temporarily to avoid an empty road
volume. Reopen the saved packages in a clean project and call
`eject_import.run(folder, verify=True)`. Use `eject_gpu.run()` and
`eject_gpu.run(timing=True)` with the battle M_Street_asphalt and
M_ValeGround materials and their dependencies installed. Leave
the untitled test level empty for both checks.

If a build stops partway, close the private stage without saving.
Some packages may already be on disk. Leave the failed copy alone
and restart in a fresh blank project with the same inputs and an
empty destination. The importer refuses to overwrite the Eject
directory. Only use verification mode on a complete set.

## Private measurement · 18 December 2026

Verified in a fresh project. The readback at game pixel scale used
448 × 320 crops, matching 1920-wide 50° horizontal FOV. At 40 m
and 150 m the pre-hit and hidden controls matched the background.
Raising opaque geometry over the effect hid it. Both surfaces
retained the same measured cold state after a further 18 seconds.
These are comparisons of R + 0.6 G + 0.25 B in linear scene colour.

In a separate side view at 55 m range, 0.32 s after contact, the
centre of the earth dust response was 30.29 pixels higher than the
road one. The highest visible chip was 25 pixels higher. The dust
and chips were isolated separately for this check. The landed chips
lit from above. Reversing the sun left under 1% of their summed
response. Both 512 × 512 × 48 volumes reported 12 MiB each. The
first 32 ages sample the 24 Hz bake exactly, then the shader blends
between odd frames up to 63.

The full HD stress case alternates 15 road and 15 earth hits in
a 6 × 5 grid, 6 m apart, over the same Vale ground plane. Each
pass cycles hidden, standard and busy in rotating order for 45
matched ages after nine warm-ups. The table gives median and maximum
visible minus hidden wall time in milliseconds for this reload run.

| Camera | Standard median | Max | Busy median | Max |
| --- | ---: | ---: | ---: | ---: |
| 40 m | 3.707 | 39.409 | 2.454 | 5.288 |
| 150 m | 0.599 | 2.465 | 0.683 | 2.247 |
| 150 m | 0.811 | 5.254 | 0.448 | 12.099 |
| 40 m | 3.577 | 26.929 | 2.416 | 6.061 |

These times include per-instance writes, scene capture and a blocking
pixel read. Both modes had spikes across runs, including a 53.532 ms
busy difference at 150 m in an earlier trial. Compare in a live trace
including the admission frame. Default to standard at distance. Try
busy for heavy near overlap only. At 0.32 s the busy difference summed
over the crop was 15.6–16.1% of the isolated dust signal at 40 m and
20.2–26.3% at 150 m. Both use the same fragments. The moving-camera
result, pool budget, sound and the PO verdict are open.
