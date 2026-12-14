# One house, three plots

For a longer street with choices that no longer cycle every third house,
open [Nine houses](BANK.md) in the same Village menu.

Open **Saved/Art/index.html → Village → One house, three plots → Compare**.
Use [Village rooflines](LINDEN.md) for the same lane with a second structure.
The ochre house on the
left stays put. In the first image, all three use its porch, window boxes,
shutters and materials. The second image keeps the same buildings on the
same plots. The middle house now has a timber porch with a pitched roof.
The green house has a bare vine trained on wires and no canopy. Use
**Along the lane** and **Along · identical** for a second angle. The last
three buttons take you to the individual doors.

These are Blender Cycles renders of a fictional lane. The source is the
[surveyed village house](ROSE.md) beside the car. No placement on the
Battle map has moved. The working scene is
`Saved/Court/Field/Rose/Row/MillLane.blend`. Its two collections are
`Mixed` and `Repeated`. Show one at a time. The material scans and sky
are the same local assets as the house study. The [pines](GROVE.md),
[hedges and grasses](VERGE.md) are existing original project models
shaded in Blender for this setting.

## How the copies work

- [Plot settings](rose_row.py) use three permanent lot numbers on one
  fictional street. The street seed spaces three main finishes apart.
  Each lot has independent choices for paint, clay, timber, room shades,
  window boxes and age. Inserting another plot leaves those choices alone.
- [Assembly](rose_terrace.py) identifies the fittings by their source face
  labels on the bevelled model. The six house objects across the two
  collections use a single shared wall and roof mesh. Object material slots
  carry each finish. Opening numbers stay fixed. Shutter pairs, boxes,
  skylights and metal canopies use linked parts. The central porch and
  trained vine use separate geometry.
- Each address gets its own pair of linear rain and plaster maps. This is
  deliberately expensive for a visual comparison. Three material sets in
  Blender do not establish draw count or memory cost in Unreal. For game
  use, test a small shared library of masks, palette parameters, local
  repair patches and optional components before adding more addresses.
- [Validation](rose_row_check.py) compares camera, source, material and
  image records. The two pairs change the middle and right plots. Compare
  shadows as well as colours. Reflected light can affect the first house.
  In both angles, no pixel in the leftmost 460 columns changed by more
  than 22 in any 8-bit colour channel. Reopening the scene confirmed the
  shared mesh, matched positions, six packed fields and local scan paths.

## Rebuild

After the [main house](ROSE.md), from the main checkout, run

```powershell
python tools/art/court/rose_row.py
& 'D:/Contention/tools/blender-5.3.0-windows-x64/blender.exe' --background --factory-startup --disable-autoexec --python-exit-code 1 -t 10 --python tools/art/court/rose_terrace.py -- Lane_Mixed Lane_Repeated Along_Mixed Along_Repeated Vine_Mixed Gable_Mixed Tin_Mixed
python tools/art/court/rose_row_check.py
```

The [house guide](ROSE.md) has the combined gallery command. Keep the
scene private. The three major choices repeat on longer streets. The
shared gable shape, upper opening line, straight paths, dormancy of the
planting and dark glass still give the houses a family resemblance. The
[corner house](LINDEN.md) tests a different roof, corner entrance and
extension beside the barn in Battle at street level, 40, 90 and 150 m.
[Front gardens](LINDEN.md#front-gardens) tests independent dressing for
the lane. Review cost in Battle before expanding the kit.
