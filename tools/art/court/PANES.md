# Individual panes

Open **Saved/Art/index.html → Fighting → Individual panes**. Compare the
first loss of glass with the intact window. **Open** removes most of the
same sheet, **Both panes** adds a second loss beside it, and **Reset**
puts the original glass back. **Two floors** shows the lower and upper
windows separately and together. The detail buttons show the blind and a
different side of the house. The gameplay recording remains at the top of
Fighting. All the new pane views are Blender studies.

## Geometry and state

The [register](rose_glass.py) addresses all 75 sheets within the
[house's 29 openings](ROSE.md). Map coordinates use east and north in
metres with height above this building's pivot. The study supplies
specific points on glass. Frames, walls and ambiguous contacts cannot
silently change a nearby pane. The register keeps the first contour
on each sheet as more of it is lost. The state is a JSON dictionary.
No gameplay code calls it.

The [panel builder](rose_panel.py) leaves an actual hole, retains the room
coordinates on surviving shards and adds edge returns, cracks, folded
cloth or a blind, and fragments at the sill. The [exporter](rose_parts.py)
reopens eight FBXs in Blender. Under `Saved/Court/Field/Rose/Lights`,
`SM_Rose_Fixed` has 145,424 triangles. `SM_Rose_Clear` adds the original
150 triangles of glass. Use just one of the seven glazing batches with
the common shell. The other batches are example combinations for review.
The full master and the common shell must never be placed together.

| Batch | Changed sheets | Visual stage |
|---|---|---|
| Clear | None | Intact |
| Star | 33.1 | 1 |
| Lost | 33.1 | 3 |
| Pair | 33.1 and 33.0 | 3 and 2 |
| High | 38.1 | 2 |
| Corner | 50.0 | 3 |
| Two | 33.1 and 38.1 | 3 and 2 |

The [check](rose_light_check.py) verifies the exported files and compares
a digest for each sheet. It samples 12 points on each of 75 sheets,
checks that each maps back to its own pane, and tests all three stages
at every point. The retained and missing areas add up to the original
sheet in all 2,700 cases. The shell check covers triangle corners, material,
vertex colour and UV data. The recombined intact render differed from the
original by at most 1 on an 8-bit channel. The reset was pixel-identical.
At the two-floor camera, counting pixels where an RGB channel changed by
more than 22, the lower window changed 5,008 and the upper 2,795. The
combined view gave the same counts and zero elsewhere above that threshold.

## Rebuild

After the [house build](ROSE.md), from the main checkout, run

```powershell
& 'D:/Contention/tools/blender-5.3.0-windows-x64/blender.exe' --background --factory-startup --disable-autoexec --python-exit-code 1 -t 10 --python tools/art/court/rose_parts.py
& 'D:/Contention/tools/blender-5.3.0-windows-x64/blender.exe' --background --factory-startup --disable-autoexec --python-exit-code 1 -t 10 --python tools/art/court/rose_views.py -- Low_Original Low_Clear Low_Star Low_Lost Low_Pair Low_Reset Top_Clear Top_High West_Clear West_Corner Both_Clear Both_Lost Both_High Both_Two
python tools/art/court/rose_light_check.py
```

Rebuild the single gallery with the command in the house guide. The
current glass remains opaque and dark. Some cracks look straight, and the
fabric and opening depth need a closer material pass. A second point on
one sheet currently increases the existing loss. It does not add another
centre. Claude still needs to confirm what event locations, heights,
layers and persistent IDs the game provides. Optical appearance, saved
game behaviour, real runtime selection and performance remain unverified.
