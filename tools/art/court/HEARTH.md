# Flames inside openings and soot above them

17 December 2026 · #916, #1035 and #1073 · private UE 5.8 test

The 17 December fire3 log for #1035 shows the barn using 18 procedural
windows until the swap to 15 kit walls and one breach at stage 3. The
house has a state with 25 procedural windows and four kit mounds but
zero kit walls. The presence of a kit component alone cannot tell us
how to draw the fire.

Use the actual drawn surface. The two materials sample the same animated
gas. A real hole can reveal the inside of the room. The procedural
window has an opaque panel over a continuous wall. Its material starts
the ray at the panel and integrates into a virtual room behind it.

## Engine handoff

The [release](hearth_release.json) is under `Saved/Court/Soot1035`.
Preserve the paths under Install/Content. Include hearth.json and the
pinned [#1068 opening data](RUIN_FIRE.md) in the build or compile them
into the lookup. The old delivery stays unchanged. All new materials
live under `/Game/Bench/Court/Hearth`. Use preallocated batches of
`/Engine/BasicShapes/Cube` with no collision or cast shadows. Sizes
below are scales on this 100 cm cube. Positions are in metres. Turn
off the old window flipbook only where the new source is bound.

### Real openings

* For each kit **instance** read that piece's openings in the original
  ruin_fire.json order. Skip pieces with no openings. Use the local
  coordinates in [bounds](hearth.py), +X along the wall and +Y out.
  Transform the centre and box by the piece transform once, including
  the scale. The front of the fire box is 35 mm inside the wall.
  Skip particle offsets, camera pull and billboard rotation. The
  material reads the scene depth and stops at opaque geometry.
* Apply `M_Streak_render`, `M_Streak_brick` or `M_Streak_stone`
  on the opaque wall slot in stages 1–2. Leave the dust skirt alone.
  Set two scalar parameters per piece group. FirstTile is
  hearth.json → first[piece ID] after removing SM_. WindowCount is
  the length of the opening list. They address **individual openings**.
  BurnTile still addresses entire pieces in the separate #1068 pack.
* Reserve ten custom floats on the wall instance. Indices 0–4 are
  Coat0…4 for deposits and 5–9 are Heat0…4 for reflected light. Zero
  unused slots. The mask follows local XZ. The original colour,
  vertex shade, normals and ORM remain underneath. The glow is a
  surface approximation. It casts no light into the street.
* Draw one `M_Hearth` cube per admitted burning opening. Its custom
  data is Cycle, Fire, MirrorFire. Keep the kit smoke point from
  #1073. On collapse rebuild against the remaining pieces, switch
  the wall to #1068 and keep only the authorised opening fires.
  Stage 4 has no flame or hot edge. This pass leaves the separate
  stage 3 roof flames and the ground smoke alone.

### Solid procedural window panels

In FFacadeWriter::Window retain the actual wall frame, sill, width,
height and free margin on either side and above the head. This skips
entrances and gaps in the wall. A nominal point every three metres can
land on masonry. For a burning procedural window use one
`M_HearthPane` cube aligned to that frame. Use [panel](hearth.py)
with side equal to the smaller free margin to the next bay or edge.
Limit above to clear wall before the eave or the next tier. The origin
for the returned centre is the sill midpoint on the wall plane.
The face sits 24 mm forward, over the existing 12 mm window panel
and behind the raised surround. Keep depth testing on. Suppress the
old rectangular soot panel or kit soot decal at this same window.

| Custom data | Source |
| --- | --- |
| 0–2 | Cycle, Fire, MirrorFire as above |
| 3–4 | Coat, Heat for this window |
| 5–6 | WidthRatio, HeightRatio from panel |
| 7–9 | MarkTile, TemplateX, TemplateTop from one stable templates entry |

Select a streak template by stable building and aperture ID on the
CPU. It supplies just the deposit shape. No geometry or interaction
changes. For an intact authored mesh with no measured pane, keep the
current fallback. Never place a panel across an actual hole.

### Clock and rebuilds

[The reference payload](hearth.py) takes seconds since ignition from
the game clock, the current stage and one slot per opening. Restore
the original ignition time on reload and through component and stage
changes. Elapsed time alight can exceed the ignition age by at most
1 ms due to rounding. Larger differences indicate a clock mismatch.

Keep every opening in the original order. Use None for an absent bay.
Give each present opening its stable phase offset, flame level and
seconds alight derived from the existing WindowAlight order and stage
times. A smoking but unlit opening receives level and elapsed zero.
Keep elapsed when culling a flame. Set its level to zero and remove
the fire instance. Never compact the array or resample on a camera
change. Keep sim visibility and effect budgets.

The 64 fields loop at 24 Hz. Linear interpolation of flux at the same
phase drives the edge light. Update the batch once after all writes.
At stage 1 the deposits start faintly at smoking windows. A burning
window develops the deeper stain over its own first 12 seconds. This
avoids instantly blackening every window at the stage 2 transition.
Stages 0 and 4 clear the window data without consulting the old fire
clock or slots. On reset remove the active overrides and clear the
batches. The damage and fire clocks belong to the simulation.

## Verification

The bake uses four pulsing sources with a sill, jambs and lintel.
It packs 64 fields of 48 × 32 × 48 samples. Repeating conversion on
the same solve gave identical PNGs and index. Cold loading a copy of
the release on D3D12 SM6 gave a 4.5 MiB volume. Each ray takes 10–20
steps with two volume samples per step. The editor source, 2048²
wall mask, material overhead and draw cost are separate.

A private blank level exercised the stock 40 m and 150 m pitches at
the pixel pitch of a 1920-wide view with a 50° horizontal field. The
240 × 160 target is a central crop. Three run-14 two-opening walls
each had a second instance. The checker reads base colour and linear
scene red in memory. Coats darkened independently, a full coat changed
more than a partial coat, and reset cleared heat and flame. We checked
the render wall across all 64 frames. The wall and pane tests used
0° and ±35°. A solid blocker in front removed the flame signal in
all 18 wall cases and all six front panel cases. Both reverse panel
views were dark. The panel backing was a solid test block. The test
did not load the battle barn.

All 255 masks reached surviving material above their own lintels in
the offline area estimate. The minimum estimated area at 150 m and
45° was 9.13 px². This estimate ignores compression and occluders.

A separate probe put the procedural sill, head, jambs, pane and
optional centre bar in front of the effect using the dimensions in
FFacadeWriter. It tried seven configurations at each height, with
25 front views from −60° to 60° and five reverse views. All front
views showed fire. The reverse views showed none.

Keep the edge light when a small window is burning at range. In a
64-frame orbit from 55° to 61° at 150 m, the 0.6 × 1.2 m opening
nearly lost its flame between the jambs. With heat on, the minimum
summed red difference against the cold pane increased from 0.106
to 2.634. The largest single-frame change divided by the median
signal fell from 1.369 to 0.465. This was a linear buffer test with
an 8 lux sun, no sky or fog and a solid backing. Check for flicker
on narrow windows with battle antialiasing and exposure.

A separate timing test used 12 kit walls, 60 active window volumes and
three roof plumes in a 1920 × 1080 target. It alternated hidden,
windows and windows with smoke using the same updates and a centre
pixel readback. Each pass used 12 warmups and 48 matched sets.

| Camera | Windows over hidden | Windows and plumes over hidden |
| --- | --- | --- |
| 40 m | 0.216–0.264 ms | 0.644–0.797 ms |
| 150 m | 0.227–0.248 ms | 0.234–0.346 ms |

These ranges cover the two median paired differences per height.
The isolated timings include Python, rendering and readback stalls.
All modes upload the same number of values and draw the wall shader.
There are no shadows or battle actors in this test.

Check the shell-to-kit change, daylight exposure, glass, frame edges,
scaled and rotated walls, fog, reload and camera travel in the live
battle. Measure the three-fire and five-wreck load before raising any
effect limits. No battle cost or visual acceptance yet.

## Rebuild

Use an empty private output path. Blender 5.3 provides bpy, NumPy
and OpenVDB. Standalone Python needs NumPy and Pillow.

```powershell
$out = 'Saved/Court/HearthRebuild'
$kit = 'D:/Contention/work/assets-r14-ruins-b'
blender -b --factory-startup -t 4 --python-exit-code 1 --python tools/art/court/hearth_gas.py -- "$out/Gas"
blender -b --factory-startup -t 4 --python-exit-code 1 --python tools/art/court/hearth_bake.py -- "$out/Gas" "$out/field.npy"
python -B tools/art/court/hearth_bake.py "$out/field.npy" Saved/Court/Fire1035 "$out/Pack"
python -B tools/art/court/hearth_check.py $kit Saved/Court/Fire1035 "$out/Pack"
python -B tools/art/court/hearth_check.py $kit Saved/Court/Fire1035 Saved/Court/Soot1035 .
python -B -m unittest discover -s tools/art/court -p test_hearth.py
```

The final check with a project root verifies the actual delivery and
its nine shared dependencies. A new solve or encoder may change the
release pin. Keep the old delivery and inspect the new one before
updating hearth_release.json.

Use a fresh private project with Interchange, Python and a copy of
Environment/Ruins. Set CONTENTION_HEARTH to the absolute pack path.
Run hearth_import.py as a D3D12 SM6 rendering commandlet.
Respect the shared editor lock and 60 s gap. Reopen in a blank level
with the court tools on sys.path. Use pathlib Paths for pack and
contacts, the latter pointing to Saved/Court/Fire1035. Call
`hearth_import.run(pack, True)` then `hearth_gpu.run(pack, contacts)`.
Check shader compilation and the final HEARTH checked room contacts
message.
