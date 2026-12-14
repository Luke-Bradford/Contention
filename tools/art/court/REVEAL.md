# Village window depth and plaster

Use **Saved/Art/index.html → Village → Window depth → Compare** for a
view through the same sash from three angles. **Worn plaster** shows the
wall by the red door and the balcony. **Surfaces at height** returns to
the game camera. These views compare a pair of private Battle copies.
The plants in this test are the earlier boxes. The replacement
[window plants](SILLS.md) have separate Blender views.

## What the material changes

- [Window shader](reveal_room.ush). The opening ID retains the same
  choices across the individual panes, including the transom. A view
  ray meets the walls and back of an implied room. Curtains, blinds
  and a cupboard sit at different depths. Cloth detail softens at
  distance. The window edges collect a film and the surface reflects
  through the engine. The glass is opaque and the room is an illusion.
  A broken window needs separate retained parts and a visible interior.
- [Plaster and glass bindings](reveal_import.py). Keep the existing
  drainage and wear maps for each house. Break the plaster edge using
  finer aggregate in metric coordinates. Retain the brick course
  direction along the wall. The two homes share material graphs. A
  material instance supplies the corner house's own maps. The surfaces
  reuse existing ambientCG scans from the private project.
- [Project checks](reveal_project.py). The control is the verified
  [corner house copy](LINDEN.md), which already includes the
  [house beside the car](ROSE.md). Compare its two mesh packages with
  the known imports. The treatment changes the Glass and Lime slots
  only. Check every other binding, Nanite flag, triangle report, bounds
  and footprint marker. Check source geometry before editing materials.
  The initial binding attempt produced unexpected bounds. Restoring
  the verified meshes and loading LOD0 before editing gave matching
  bounds, including on reopening. The underlying cause is unconfirmed.

## Evidence

[Capture checks](reveal_battle.py) verify the scenario, original and
modified packages, camera data, game logs and all 20 pairs. The gallery
keeps 18 pairs. The grocer and return to the front are checks only.
The changed pixel threshold is a difference above 22 in any 8-bit
colour channel. The angle test projects 4,212 sample points on the
same nominal opening plane into both oblique views, then checks a
return to the original camera. Lighting, reflections, projection and
temporal sampling can also change those readings.

In the checked pair, 1,290 of 4,212 samples changed across the two
oblique views with the revised material. The original changed at 79
points. Neither run crossed the threshold on the front return. The
grocer control also had zero pixels above threshold. At 40, 90 and
150 m the overcast comparisons changed 4,174, 1,331 and 512 pixels
respectively. The surface work is easiest to see up close. Rooflines
and setbacks still matter more from above.

An earlier render showed a detached horizontal line behind several
windows. The net curtain now extends up to the head and the folds
gather less uniformly. The exposed brick now picks up the colour of
the mortar. The curtain edges still look soft. Inspect the vertical
cutoff in the damaged plaster below the sill to the left of the door,
the grain at grazing angles and the clean stone arches. Compare a
moving camera before accepting this design.

## Rebuild

Keep all output under `Saved/Court/Field/Reveal`. Use the original
matched build. Each PowerShell mode takes the shared editor reservation
and releases it when finished. Run the copy step only for first setup.
Use the combined [gallery command](ROSE.md) after verifying the views.

```powershell
python tools/art/court/reveal_project.py --copy --full
.\tools\art\court\reveal.ps1 -Mode Control
.\tools\art\court\reveal.ps1 -Mode Import
.\tools\art\court\reveal.ps1 -Mode Reveal
python tools/art/court/reveal_battle.py
```

The screenshot runs use a 60 fps cap. For timing, leave the GPU free,
repeat the four poses three times per build and take the median of
three six-second windows at each position. Check the spread, including
the repeat at street level, before interpreting a difference.

```powershell
.\tools\art\court\reveal_perf.ps1 -Mode Control
.\tools\art\court\reveal_perf.ps1 -Mode Reveal
python tools/art/court/reveal_perf.py
```
