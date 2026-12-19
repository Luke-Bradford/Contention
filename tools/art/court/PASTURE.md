# From the lane to the wet meadow

19 December 2026 · #916 · Unreal staging

At `Saved/Art/index.html?trees`, use **Before** and **Now** at 150 m
for the harvest, junction and low ground. At 40 m follow the two
wheel cuts past the damp patches. **Before** retains the earlier long
skirts. **Now** also shows the [short plates](SPUR.md). **Tank film**
uses the new field. The isolated field control in the measurements below
uses short plates in both views.

The surface, camera, lighting, impact, flight and sound are the same as
the short plate test. This is a private strip. No new gameplay trees,
brush, obstruction, smoke, sight, height or vehicle rules enter Vale.

## What changed

- Two turns enter the gate from opposite directions. Both have a
  pair of compacted wheel paths and broken gravel outside them.
  The turns become tangent to the lane. The old ruts run past the
  damp patches. One fresh pad pitch fades into disturbed turf.
  The shader reuses the original scan reads. More arithmetic is
  required, and matching texture sample counts alone say little
  about shader cost.
- The lower field has shorter cropped grass. Retained grass varies
  in lean, colour and height along the ditch and the old bank. Every
  tuft samples the triangles under its root. Keep roots out of the
  lane, worn turns, the strip's turret landing and the open gate.
  This is root clearance. Individual stems can overhang a rut.
- A broken band of regrowth follows the damp hollow. In this particular
  strip the young trees take root between −2.17 and −1.09 m relative
  to the vehicle. Use local moisture and drainage in the game. Keep
  existing trees authoritative. No placement in this test is a
  proposal to make the vehicles drive through unmodelled cover.
- Bush spacing increases to 1.41 m, grass to 0.281 m. The original
  173 tree locations, 4.1 m spacing and the oak test remain. Six
  smaller alders and birches join the wet margin. The first attempt
  made the pasture look striped and ran a wheel arc past the lane.
  The second erased part of each rut. Thinner growth beside the
  traffic helps preserve the dark plate against the verge.

## Reproduce

```powershell
python -B -m unittest discover -s tools/art/court -p test_hay.py
```

Use the physical project, mesh kit, atmosphere, trace, guide sound
and commands in [SPUR.md](SPUR.md). Keep the editor lock and 60 second
gap. In separate runs use `spur_study.record(root, kit, dest, trace)`
for the previous short plate study and add `field=hay_field` for
the new one. Supply a fresh destination on each run. Repeat with
`field=hay_field, fallen=True, samples=(0,), views=(150,40)` for
the separate oak end pose. Use [Marl](MARL.md) with Ardent plates
for **Before**. Use the new strip at frames 0, 26 and 160 for
**Now**, **Hit** and **Wreck**. Keep the film at 30 Hz for all
180 frames. The site reuses its ten stills and three film slots.
The public repository carries the scripts, tests and hashes only.

## Cost and limits

| Source geometry | Short plate control | Revised |
| --- | ---: | ---: |
| Trees | 173 | 179 |
| Shrubs | 1,566 | 1,619 |
| Grass instances | 13,216 | 10,749 |
| Triangles for the three rows above | 7,255,170 | 7,193,524 |
| Triangles in long verge grass | 66,344 | 139,952 |
| Combined triangles before culling | 7,321,514 | 7,333,476 |

The revised grass layer contains 11,250 instances. The count above
uses 10,749 grass instances after removing 501 weeds before lookup in
`bough_release.json`. The sums exclude weeds (588 and 501), litter, pressed landing grass,
ground, effects and vehicles. This private authoring mesh is expensive
to construct. Stream reusable clusters with distance culling for the
game. Review individual passes and overdraw in battle.

Medians in ms for one 1920 × 1080 scene draw with synchronous pixel
readback after a 180-frame capture at each height. Same lighting,
short plates and 5 draws per captured frame. The control and candidate
ran in different commandlets.

| Camera | Control intact | New intact | Control burning | New burning |
| --- | ---: | ---: | ---: | ---: |
| 40 m | 8.540 | 9.352 | 11.739 | 12.787 |
| 150 m | 10.482 | 9.435 | 12.806 | 12.740 |

The 40 m burning run was 1.048 ms slower. The near-equal triangle
totals do not predict the cost of subpixel stems, shader work or
overdraw. A crowded moving battle and actual GPU timings are open.

The wheel grooves are still too even through the bend. The same
pointed crowns repeat on the right and there are pale fans along the
bank at 40 m. The near verge has a pale ribbon and the new growth
makes a pronounced hook around the hollow. At 150 m the panel and
marks are harder to see than in the short plate control. The
plume, fire and turret carry that view. This test holds the blast and
turret trajectory fixed. No claim of PO acceptance.
