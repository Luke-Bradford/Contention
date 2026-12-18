# Ground contact after a blast

This optional replacement for the #906 loam mesh follows the drawn
crater as neighbouring cells change. An earth hit heaves up sod and
gravel. Asphalt fractures into slabs around exposed sub-base and soil.
Each has two original cuts, with a stable bearing and stretch per
event. Wetness darkens the colour and changes the highlight. The
terrain supplies the excavation. The art adds a broken lip and debris
with a maximum added height of 9% of the rim diameter. There is no
second depression, collision or change to sight, movement or cover.

## Binding for Unreal

Check [all nine hashes](rim_release.json) under the private delivery
`Saved/Court/Rim904`. Overlay its `Install/Content` on the lane's
private Content. Keep the package paths under `/Game/Bench/Court/Rim`.
Nothing here installs itself in the game.

1. Start from a crater that the existing scenery logic has admitted.
   Keep its visibility, spacing, replacement, lifetime and 2,000 cap.
   Reuse the confirmed blast contact, seed and surface when available.
   A cell-only record keeps its stable admitted centre and needs a
   confirmed receiver. Use the existing fallback for unknown material,
   mixed surfaces, water, structures, unverified grade or missing assets.
   Never draw both crater meshes for one mark. Leave the flash, impulse,
   sound and airborne plume on their existing clocks.
2. Use one movable ISM of `SM_Rim` with its lit masked `M_Rim`. Set
   ten custom floats before adding instances. Enable world position
   offset at both cameras. Disable collision, navigation and shadow
   casting. On one shared dynamic material instance bind `RimGround`
   to a 2048 by 1024 linear G8 texture with no mips or streaming,
   bilinear filtering, initially zero. The provided black texture sets
   the format. Keep the runtime texture and material alive with the view.
3. Call [CourtRim::fit](rim_stamp.h) with a free slot, the site and a
   height query. World XYZ are in cm with +Y south. Dampness is 0 for
   dry, 1 for wet. A small rim is 180 cm across, a large one 400 cm.
   The call snaps the carrier to the nearest 25 cm. The texture keeps
   the hit offset. Use the returned XYZ and scale (scale, scale, 1)
   with identity rotation. Only the texture rotates.
4. Query the installed surface along the full footprint, including
   ground lift exactly once. It must match the 25 cm terrain lattice
   with the descending diagonal in world XY. Small stamps sample
   15 by 15 points and subdivide those triangles. Large ones sample
   29 by 29. On Vale, wait for every intersecting tile to finish drawing
   before using the updated offsets. A separate street mesh requires
   the actual visible road heights and a compatible surface. An
   undeformed road over a lowered cell must never receive the terrain
   heights. Return a non-finite height for unavailable support.
5. On success, upload `Stamp::tile` as a 32 by 32 byte region at
   `(32*(slot%64), 32*(slot/64))`, pitch 32 bytes. Row zero is minimum
   world Y. Keep the bytes alive through the render upload. Submit
   `Stamp::data` in [shader order](rim_shader.py) and the transform
   together once those bytes are ready. The tile holds height relative
   to the footprint's min and max. The carrier adds 0.5 cm plus half
   a quantisation step. A height span over 400 cm rejects the fit.
6. Store the site against the admitted mark independently of the
   render index. Refit when the surface under the square changes
   (half-width 175 or 350 cm about the snapped centre), including a
   later explosion, a size change or a rebuilt tile. Update only dampness
   at float 8 for weather. Hide by zeroing float 1 before release, reuse
   or failed refresh. Retry after the supporting draw becomes available.
   Restore from the same site on camera return. Cancel stale uploads
   before slot reuse. Reset the mapping and release the resources with
   the view. The 2 MiB grade texture has 2,048 slots. A change writes
   1 KiB per mark. One mesh has 1,568 triangles in one section.

When combining with [surface bursts](EJECT.md), suppress their optional
deposit with `BedAmount=0` where this surface takes its place. The
chip flight and landing still assume a plane. Keep that placement test
and fallback, especially after excavation.

## Reproduce

Use an empty private project. The four source assets go under `Bake`.
Create that folder first. A new Blender export can change FBX metadata.
Issue a new hash record for changed inputs and outputs. Keep delivered
hashes and paths stable.

```text
python -B tools/art/court/rim_bake.py Saved/Court/RimWork/Bake
blender -b --factory-startup --python-exit-code 1 -P tools/art/court/rim_mesh.py -- Saved/Court/RimWork/Bake
python -B tools/art/court/rim_grade.py Saved/Court/Organic/grade-28769d3b2b67d145.rg32f Saved/Court/RimWork/Check
python -B -m unittest discover -s tools/art -p test_rim_stamp.py
```

In UE 5.8 add `tools/art/court` to Python's path. Pass a Path for the
release root to `rim_import.run` with `source_only=True` for a fresh
build from the pinned sources. Reopen the saved project in a new process
and call `rim_import.run(release, verify=True)` for the pinned delivery.
The readback also needs the two #906 crater meshes and their loam
material, Vale's `M_ValeGround` and `M_Vale_Metalling` with dependencies,
the engine Cube and the Procedural Mesh, Editor Scripting Utilities
and Python plugins. Use a blank transient level with offscreen SM6
rendering. Call `rim_gpu.run(check)` with the generated Check folder.
It creates a test texture under `/Game/Bench/Court/RimTest` once.
Keep that package out of the delivery. Pass `timing=True` separately
for the cost fixture.

## Private checks on 18 December 2026

The private SM6 fixture uses six full-weight Vale patches near the
[muzzle grade](muzzle_grade.py) sites, centred on odd metre cell
centres. It samples the 1 m triangulated grade, then applies a 30 cm
or 100 cm offset at a cell and optionally a second 100 cm offset 2 m
east. Heights follow the smooth interpolation on the 25 cm mesh.
These are controlled damage states on real heights. Both test materials
use that same mesh. The shot is 9 cm east and 6 cm north of centre.
The comparison places the existing #906 crater at the same XY, zero
yaw and the original grade minus 3 cm with the battle scale factors.

An overhead scene-depth readback measures the median separation from
the bare ground in the centre three-pixel radius. Ranges span the six
patches. Old values use the loam mesh. New values include both cuts
of each material.

| Input | Old centre cm | New centre cm |
| --- | ---: | ---: |
| Small | 1.62-1.80 | 0.55-0.63 |
| Large | 37.83-38.23 | 0.75-0.97 |
| Large after adjacent deformation | 39.72-40.14 | 0.70-1.16 |

At the 40 m and 150 m pitches, a 224 px square samples the centre of
a 1920 px wide view at 50 degrees horizontal FOV. Count differences
over 0.01 in mean linear RGB. Switching the cut between asphalt and
earth on the same receiver changed at least 2,138 pixels at 40 m and
250 at 150 m. Across all 72 comparisons, parking returned the bare
surface and removing the instance, changing camera and restoring it
returned the original mark with zero pixels over that threshold.
This checks visibility and repeatability. It cannot judge realism.

One isolated timing run used a flat plane, RTX 2080 Ti and D3D12,
1920 by 1080. Two thousand preloaded instances sit 6 m apart in
a 50 by 40 grid, split equally between sizes. The old path uses two
batches and the new one uses one. For each camera the fixture rotates
the order, discards four rounds and reports the median of 21 synchronous
captures per setting including one pixel readback.

| Height | Hidden ms | #906 ms | Rim ms |
| --- | ---: | ---: | ---: |
| 40 m | 4.119 | 4.219 | 4.269 |
| 150 m | 3.322 | 4.215 | 4.103 |

These samples include frustum culling and capture overhead. The small
differences between the two visible cases need live profiling. Test
native placement, queued uploads, real road geometry, burst overlap,
weather, fog and GPU time during combat before accepting this in Vale.
