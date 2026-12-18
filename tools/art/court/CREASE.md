# Folded steel on split light vehicles

Art handoff for #916 and #907 · 18 December 2026

A bent door on the [split carrier](DOORS.md) has already lost its
window. The surviving paint used to read much like a broken door.
The fold now catches light along two irregular shoulders. A dark
trough runs across the sheet, with short chips exposing steel along
the shoulders and the loose edge. Burnt metal has a duller edge.
The crease follows the deformation already in the mesh. Its profile
comes from normal shading. It does not change the silhouette.

Each vehicle type and door position has its own pattern. The same
pattern survives the change from driving to a wreck. Two vehicles
of the same type with the same bent door share that pattern. This
is damage **state**. Keep [individual scars](PLATE_SCARS.md) for
confirmed contacts. These materials both occupy the same slot.
Combine their wear in one shader before using both on a bent door.
Do not infer the strike position or verdict from the crease.

## Unreal handoff

1. Keep the existing split kit, its fallback and the single undamaged
   hull. Run the existing door setup first in a private test project
   with both factions' Run13 textures. The six inputs are
   `/Game/Units/Vehicles/Run13/T_<adc|edp>_<basecolor|normal|orm>`.
2. Check [the release hashes](crease_release.json) under
   `Saved/Court/Crease907`. Use the packaged `Install/Content` tree
   at the same paths for a private check, or build from the inputs
   below. For the game, set `crease_import.ROOT` to a new dedicated
   vehicle material folder in the Unreal installer before building
   and on verification. This keeps private Bench paths out of the
   game. Verify in a second process before assigning any meshes.
3. Iterate `crease.bindings()`. Resolve all 32 pairs first. For
   `(name, side, pattern)` the folder under `/Game/Units/Vehicles` is
   `Combat/Wreck13/Doors` if `side == 'char'`, otherwise `Doors`.
   For each `name` use `ROOT + '/MI_' + name[3:]`. Assign the instance
   to slot 0 on that **bent** static mesh and save. Repeat after a
   fresh split kit import. Keep the original materials when the kit
   is incomplete. Avoid a component override that follows the next
   mesh into the same slot. Whole, broken and missing stay untouched.
4. Check both driving poses and the three wreck bodies in Vale.
   Follow a side hit through window loss, fold, release where supported,
   knockout and camera return. Check moving reflections, firelight,
   oblique views and distance transitions. Keep the current simulation
   and presentation event rules. This needs no additional tick,
   particles, geometry or extra draw pass.

## Rebuild and check

Run from the repo root with NumPy and Pillow. Bake into a new folder.
Use the delivered masks for the pinned import. A new encoder can change
a PNG hash. Rebuilt Unreal packages have their own hashes.

```text
python -B tools/art/court/crease_bake.py Saved/Court/Metal907/plates.json Saved/Court/CreaseRebuild
python -B -m unittest discover -s tools/art -p test_folded_door.py
```

In a blank UE 5.8 project with commandlet rendering, add
`tools/art/court` and `tools/unreal` to the Python path. Use absolute
`pathlib.Path` arguments for the original `Metal907/plates.json` and
the `Crease907` folder. Run `crease_import.run(plates, folder)` once
with an empty destination. Reopen, then call
`crease_probe.run(plates, folder)` on the original split meshes
before changing any slots. This includes
`crease_import.run(plates, folder, verify=True)`. Leave the editor
lock free for at least 60 seconds between runs.

The additional sample is a clamped linear BC7 map with mips.
RG hold slopes along and up the sheet, B exposed metal and A dirt.
The vertex projection uses the same two triangles as the contact
test. The slopes transform with the instance before joining the
base normal. The four corner parameters are constant per mesh.
The optional contact material retains its eight primitive vectors.

## Private results · 18 December

Blender reopened the 72 driving LODs and 72 wreck panels. Both
generated sheet files matched Metal907 byte for byte. UE 5.8 SM6
reopened all 32 instances and the original contact materials. The
contact probe, pointed at the installed door paths, passed all 96
meshes at both scales including empty and cleared marks. On a copy
of the kit, setting slot 0 on each bent mesh then cycling one component
through whole, broken, bent and whole returned the expected materials
in every case. No asset changes were saved to the vehicle kit.

In the unlit probe each panel changed at both heights, with no change
outside the projected plate plus a two-pixel allowance for sampling and
the coarse rim. Returning to the stock material restored every sample.
This measures an absolute change above 0.01 in the sum of linear RGB
at 1920-wide pixel density, 50° horizontal field of view, side-on.

A separate lit check used one selected door on a fully assembled
carrier, other doors whole, on level Vale ground. Both factions, four
doors, intact and immobilised carriers plus three wreck bodies. Aim at
the selected door, looking down 42.18° or 52.78°. Use a single movable
directional light, intensity 5, 39° down and 29° off the viewing azimuth,
no shadows. Read a 252 × 154 crop of linear scene colour at the same
pixel scale. Restore the bent material after each pair. No display
transform, image files or battle playback.

| Mounted door | Median pixels changed by finish | Broken to bent difference increased | Total difference before → after |
|---|---:|---:|---:|
| Driving 40 m | 167.5 | 16 / 16 | 932.72 → 1019.58 |
| Driving 150 m | 20 | 16 / 16 | 86.10 → 99.84 |
| Wreck 40 m | 119.5 | 24 / 24 | 424.54 → 481.50 |
| Wreck 150 m | 18 | 15 / 24 | 37.14 → 38.46 |

The first measure compares the same bent mesh with and without the
finish, counting changes above 0.01 in luminance (0.213 R + 0.715 G +
0.072 B). The other two compare each version to the **broken** panel,
summing absolute luminance differences without a threshold. The finish
registered in all 80 views. It reduced separation in nine distant wreck
views, worst on ADC disabled neg_rear (1.20 → 1.07). Check that door
in particular in motion. These measurements do not establish recognition.

Six mounted vehicles, 24 bent panels, 1920 × 1080, RTX 2080 Ti.
Alternate the order of stock and new slots, one settling draw then
three timed captures per mode. Discard eight warm-up pairs and take
the median of 36 paired differences. Three runs at each height ranged
from −0.009 to +0.002 ms at 40 m and −0.070 to +0.034 ms at 150 m.
Elapsed time includes a blocking pixel read. The change was inside
run variation. The editor reported 214 → 318 pixel shader instructions
for the driving parents and 196 → 301 for char. Profile the GPU and
material switches in a mixed battle before accepting the cost.
