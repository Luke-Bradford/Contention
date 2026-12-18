# Solid fragments on disturbed ground

Use this optional replacement for the solid part of [Eject](EJECT.md).
An admitted open-ground hit still throws 160 pieces, in one mesh
instance. Asphalt breaks into thin flakes. Earth throws taller clods.
The same piece can land further out, skip more quickly or pitch onto
a different face of the crater on another shot. A stable event seed
keeps each result fixed when the camera returns.

## Binding for Unreal

The four local packages in `Saved/Court/Landing904` are pinned in
[landing_release.json](landing_release.json). Check the four hashes
before overlaying `Install/Content` on the lane's private Content.
Keep [Rim](RIM.md) installed at its pinned paths. The two new
materials reference its default grade texture and relief map. Keep
the original Eject packages for the airborne dust and the fallback.
No gameplay rule reads this geometry.

1. Start once from the admitted ground contact. Keep the existing
   receiver, visibility, lifetime and budget decisions. Pick
   `/Game/Bench/Court/Landing/SM_road` on confirmed asphalt and
   `SM_verge` on confirmed open soil. Use their assigned materials.
   Replace just the old solid batch. Keep the original flash, sound
   and dust once. Use zero deposit amount on uneven ground. The
   airborne layer still uses the Eject placement rules.
2. Call [CourtLanding::fit](landing.h) with the slot, Rim site, original
   impact Z in world cm before excavation, yaw in radians, a stable
   seed in [0,1), whether the matching rim is drawn, and the height
   query. Use the same seed fraction and yaw as the airborne layer.
   The query reads the installed terrain or compatible road surface
   after deformation, with ground lift once and without the art lip.
   Follow the 25 cm world lattice with +Y south. Include the full
   17 m square about the snapped origin. Return a non-finite height
   where the receiver is unknown or unavailable. A span over 4 m or
   an origin height more than 2.5 m from the patch mid-height rejects
   the fit. Keep the fallback for unsuitable contacts.
3. The returned `Patch::rim` is the companion Rim stamp. Submit it by
   the normal Rim path only when admitted. The fragment instance
   uses `(patch.rim.x, patch.rim.y, patch.z)`, identity orientation and
   unit scale. The shader handles rotation. Use one movable instanced
   batch per mesh with 17 custom floats, world position offset enabled
   at both cameras and no shadows, collision or navigation.
4. Bind `LandingGround` on both dynamic materials to one zeroed,
   linear, bilinear G8 texture, 2560 by 5120 with no mips or streaming.
   Leave `LandingRelief` on the supplied Rim texture. Keep both materials,
   the texture and slot ownership alive with the view. Reserve slots
   0 through 2047 separately from mutable instance indices. Upload
   `patch.tile` with pitch 80 to the 80 by 80 rectangle starting at
   `(80*(slot%32), 80*(slot/32))`. The atlas costs 12.5 MiB and each
   changed patch sends 6,400 bytes. Keep upload storage alive until
   the render operation finishes. A slot with a zero final byte is hidden.
5. Send `patch.data` in [shader order](landing_shader.py) after the
   matching upload completes. Update float 0 with seconds since the
   original impact. Late placement uses actual age. Stop ticking at
   3.5 seconds and retain that value, including on camera return.
   A neighbouring hit needs a refit once the draw tiles are current.
   Restore age on the refreshed data. Keep the same seed, launch Z,
   yaw and site. Reclaim on expiry or rebuild. Park at zero age and
   drain pending writes before recycling the slot.

## Limits

The motion is visual. A piece follows a gravity arc with horizontal
drag to first contact, then makes one short skip. The flight time
adjusts for different launch and landing heights. A lower bound at
the sampled surface prevents its pivot travelling under a rise.
The base tips as one rigid body. The ground query includes one
matched lip and the underlying damage offsets. It cannot see another
stamp's raised art, moving bodywork, walls or water. Avoid the batch
where it would cross an ineligible receiver. A later refit reseats
old debris. It does not simulate a second impulse. The lip has a
torn mask with a view-dependent edge, so part of a fragment can
overhang the break.

## Rebuild and verify

Use a fresh private UE 5.8 project with the Procedural Mesh, Editor
Scripting Utilities and Python plugins. Overlay the pinned Eject and
Rim installs first. Put `tools/art/court` on the Python path. Pass a
Path to the private Saved/Court root to `landing_import.run`. The
importer checks the original Eject FBX hashes, reuses the mesh UVs,
and builds only the new mesh and material packages. Reopen in a
separate process and call `landing_import.run(court, verify=True)`.
The pinned handoff is the four files from the Landing package folder.
A rebuild can change package hashes. Use a separate output location.

```text
python -B -m unittest discover -s tools/art -p test_landing.py
python -B tools/art/court/landing_grade.py Saved/Court/Organic/grade-28769d3b2b67d145.rg32f Saved/Court/LandingCheck
```

For the GPU checks add Vale's M_ValeGround and M_Vale_Metalling
with dependencies to the private stage. Run `landing_gpu.run(folder)`
on an empty transient level, with the generated LandingCheck folder.
Run separately with `timing=True` for the barrage. Both use offscreen
SM6 rendering. Each creates test textures once, under LandingTest
or LandingBench in the private Bench/Court folder. Keep those out of
the delivery. Mesh inspection uses editor access to the vertex buffers.
No cooked build needs this inspection.

## Private checks on 18 December 2026

The fixture uses the [Rim grade sites](rim_grade.py) and a 25 cm
receiver with either Vale material. Each of six sites receives three
damage states, small, large and large after an adjacent depression.
Both materials are tried on each state. This exercises 36 batches
of 160 landing pivots. The comparison holds the original batch
horizontal at the undeformed impact height to isolate the effect of
a flat landing plane. Live Eject placement can tilt or fall back.
The two meshes use their own predicted landing points because the
new batch scatters individual pieces.

Measure from below with only the solids present, then from above
with only the receiver and rim. Subtract the calibrated plane depth.
A 768 px orthographic view covers 17 m. At a mask edge one pixel can
include a different surface than the pivot. Recheck coarse differences
over 2.5 cm centred on the pivot at the same resolution over 45 cm.

| Absolute gap | Median cm | 95th percentile cm | Peak cm |
| --- | ---: | ---: | ---: |
| Horizontal, 5,760 | 21.453 | 85.688 | 179.625 |
| Fitted, 5,760 | 0.094 | 0.422 | 11.859 |
| Fitted coarse outliers, 12 centred rechecks | 0.016 | 0.500 | 0.500 |

At each camera a 416 px square samples the centre of a 1920 px wide
50 degree horizontal view. Compare the sum of linear RGB with a
0.015 threshold. The table gives the smallest changed pixel count
across the 18 cases in each group. The two motion samples are at
0.23 and 0.82 seconds. The variation test holds yaw, time and damage
fixed and changes only the seed.

| Surface | Height | In flight vs hidden | Between motion samples | Rest vs hidden | Another seed at rest |
| --- | ---: | ---: | ---: | ---: | ---: |
| Asphalt | 40 m | 329 | 669 | 344 | 690 |
| Asphalt | 150 m | 31 | 73 | 36 | 74 |
| Soil | 40 m | 916 | 1,806 | 869 | 1,706 |
| Soil | 150 m | 85 | 170 | 91 | 180 |

Across all 72 cases there were zero changed pixels at age zero
versus hidden, after another minute versus rest, or after clearing
the instances, switching cameras and restoring the original state
versus rest. This checks coverage and stability. Individual flakes
occupy very few pixels at 150 m.

### Thirty hits

The separate stress fixture uses a 5 by 6 grid on a synthetic
receiver, 6.5 m between sites, with the 30 depressions and rims
installed. It mixes 15 road and 15 soil batches. Up to 4,800 pieces
are present before culling. During flight the Eject clouds run on
the busy setting with the optional deposit suppressed. At rest
they are hidden. Compare each visible solid path against the same
scene with solids hidden. The script checks for a visible difference
before collecting timings.

UE 5.8, D3D12 SM6, RTX 2080 Ti, 1920 by 1080. Median paired extra
milliseconds after nine warm-ups and 30 measured rounds per case,
rotating the order. Each cell shows two passes. The synchronous
capture includes a one-pixel readback and Python age writes, even
on the settled batch.

| Height | State | Original ms | Fitted ms |
| --- | --- | ---: | ---: |
| 40 m | Flying | 0.075 / 0.126 | 0.228 / 0.259 |
| 40 m | Rest | 0.092 / 0.043 | 0.238 / 0.146 |
| 150 m | Flying | 0.150 / 0.144 | 0.337 / 0.376 |
| 150 m | Rest | 0.079 / 0.104 | 0.137 / 0.195 |

Measure native placement and GPU cost separately in the battle.
In particular the initial grade queries and texture transfers are
outside these timings. Check accumulated marks, culling, view return,
mixed road edges, secondary craters and obstructions in Vale.
Live binding and visual acceptance remain open.
