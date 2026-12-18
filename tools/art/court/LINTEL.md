# Soot above a burning window

18 December 2026 · #916 and #1105 · private UE 5.8 SM6 checks on base 885defc

The early wall and procedural pane now pick up soot at the lintel
before the upper trail fills in. The dark deposit follows each opening's
coat even after its glow is culled. When the roof falls the outer masonry
keeps its original colour between the plumes. The existing interior
char, residue, controls, meshes, atlas layout and fire clock stay in use.

## Unreal handoff

Use the existing lane rebuilds after pulling these changes. The game
builds the graphs from [hearth_shader.py](hearth_shader.py) via
[hearth_import.py](hearth_import.py) and from
[ruin_fire_import.py](ruin_fire_import.py). Rebuild both the opening
materials with `tools/unreal/setup_hearth.py` and the charred surfaces
with `tools/unreal/setup_ruin_fire.py` under the shared editor lock.
Keep the 60 s gap. The existing game packages need that rebuild.
No C++ or table change. Keep [Fire1035](ruin_fire_release.json) and
[Soot1035](hearth_release.json) intact, including their source hashes.

The [comparison pack](lintel_release.json) under `Saved/Court/Lintel1035`
contains seven materials for private inspection. It uses the original
private textures and volume. Keep it out of the game install. There are
no new runtime textures or extra wall draws.

* In stages 1 and 2 the per-instance coat still grows independently
  for each opening. Both the procedural pane and the solid kit wall
  now convert optical depth to coverage. Zero coat leaves the surface
  clean. The independent heat term and the animated fire stay in place.
* In stages 3 and 4 BurnTile selects the combined wall mask as before.
  The street side gets a separate finish for the original masonry and
  the brick behind broken plaster. Stone uses the same atlas cells on
  both sides. Local Y distinguishes the room from the street. Tile
  zero, timber, metal, glass and the translucent dust skirt keep the
  existing finish.
* There is no saved history of individual window fires on the new mesh.
  A changed piece uses its own measured openings and the older combined
  mask. Soot can change shape. A new wall at collapse cannot infer the
  exact plume of a procedural window that it replaced.

## What changed on the walls

The table reports a fraction of the unburnt base colour luminance,
before lighting. For each view the test takes the median pixel ratio
within the named patch. Each row gives the median across three
materials and three views. Lower means darker.

| Patch | 40 m before | 40 m revised | 150 m before | 150 m revised |
| --- | ---: | ---: | ---: | ---: |
| Above frame at coat 0.45 | 0.544 | 0.329 | 0.664 | 0.401 |
| Higher on wall at full coat | 0.554 | 0.240 | 0.554 | 0.236 |
| Beside windows after collapse | 0.177 | 0.685 | 0.173 | 0.657 |
| Above frame after collapse | 0.066 | 0.052 | 0.067 | 0.064 |
| Higher on wall after collapse | 0.194 | 0.177 | 0.180 | 0.169 |

The test uses the 4 m two-storey crest A wall in plaster, brick and stone.
Views are straight on and ±45° at each camera pitch, 1920-wide pixel
scale. Depth selects the wall surface. The lower patch is 12–58 cm above
the frame and the higher one 73–128 cm above it. The adjacent patch is
at least 20 cm beyond a jamb. The six interior checks showed no change
to five decimals in base colour luminance.

The lit procedural test used one opaque backing and the same panel
at 0° and 60°. All four comparisons darkened with increasing coat,
cleared on reset and showed motion with the flame on. Check actual
day and night lighting, silhouettes, holes, material swaps, procedural
rebuilds and cost with three fires and five wrecks in battle.

## Cost

A 1080p private stage alternated the old and new materials on 24
instanced sections, half burning and half fallen. Three runs per height
gave the ranges below. Each used 36 paired differences after eight
warmups, drawing and synchronously reading a centre pixel. The settled
test let one draw finish after the material assignment and averaged
the next three before computing the paired difference.

| Median change per run | 40 m | 150 m |
| --- | ---: | ---: |
| First draw after assignment | −0.060 to +0.343 ms | +0.560 to +0.937 ms |
| Settled draws | −0.021 to +0.262 ms | −0.085 to +0.079 ms |

The timing includes readback stalls and is noisy. The editor reports
354 pixel instructions on burnt plaster, previously 312, and 334 on
burnt brick and stone, previously 301. The procedural pane stayed at
298. These measurements leave the live frame cost open.

## Reproduce

1. Run `python -B -m unittest discover -s tools/art -p test_window_soot.py`.
   For the private test run `tools/art/court/lintel_check.py` with
   the run-14 kit, Fire1035 and Soot1035 directories in that order.
   The check projects solid masonry up to 1.4 m above each of 255
   openings at two heights and two bearings. Across views, 94.36–95.25%
   of the area with an opening mask of at least 0.5 still had a wall
   mask of at least 0.25. The smallest shared projected area was
   7.376 square pixels. These are filtered mask estimates.
2. In a blank private project copy the pinned ruins, Hearth and
   RuinFire dependencies with their original paths. Put this folder
   on the Python path and run `lintel_build.run()`. Reopen and run
   `lintel_build.run(verify=True)` followed by
   `lintel_gpu.run(ruins, hearth)` using Path objects for the two
   pack roots. The comparison uses the original private materials as
   its baseline. Rebuilding those in place would invalidate the test.
