# Verification: captures, measured checks, fault list, judge

Tags and gates: see SKILL.md. AI judges rate 3D quality worse than people, prefer their own output, are swayed by image
order and miss fine detail (`docs/research/art/04-quality-process.md`). Only like-for-like comparisons count.

## 1. What counts as a comparison

- **Valid:** same subject, same camera, same light. A scene against its target through the frozen match camera; an
  asset against its photos (proportion in a photo-matched Blender camera, then the read in engine at the game cameras
  beside the photo under the matching preset); a Lumen frame against a path-traced frame of the same scene once ray
  tracing is compiled in (Q1).
- **Not valid as evidence of realism:** our own before and after (progress only); a photo of another place, season,
  light or view height; a generated image that shows different things. `grade_compare.py` says so of its own
  reference [disk].
- Bars: `D:\Contention\work\art-process\bars\<family>\` (`bar.png`, `bar.md`: who accepted it and when). Empty today [disk].

## 2. Capture protocol

- The quiet off-screen launcher (#461), named shot lists, the same shots before and after. Engine frames only.
- Fixed exposure, fixed sun, frozen time of day; 1920x1080, screen percentage 100, dynamic resolution off, the High
  tier (`light.md` section 6); everything logged in `camera.json` per shot [estimate].
- Game-camera pitch per height (`distance-read.md` section 1). The village look-shot script holds -52 at 40 m [disk];
  until the launcher sets the game pitch, label those frames "pitch -52".
- One screenshot per engine tick, driven from `unreal.register_slate_pre_tick_callback`, one camera per tick [disk;
  practice].
- Warm-up: after every camera cut wait a fixed number of frames and log it; never wait by clock time. Lumen's radiance
  cache, shadow cache, TSR history and RVT residency all settle over frames [doc; practice]. Start at 60 frames
  [estimate]; raise it if two captures of one shot differ (Q14).
- No depth of field, motion blur, bloom, vignette, grain or lens effects. `Contention.SoldierTint 0` for realism
  frames, 1 for gameplay frames, labelled [disk].
- Native-pixel crops for far rows; never rescale to hide or exaggerate. One 10-15 s pan and zoom through 40, 90 and
  150 m over the densest point at shipping resolution, for shimmer, popping, grass rings and shadows in motion.

## 3. Evidence sheet (`sheet.png`)

One row per camera: target or photo | render | greyscale of both | 8 px and 24 px blur of both. Rows: match camera
(scenes), 150 m, 90 m, 40 m; a 10 m row for diagnosis only. Both presets. Beside each beauty frame: Base Color,
Roughness and World Normal views. A raking-light sweep of one wall and one roof; a 3x3 repeat panel for kits and
tiling sets (place nine copies through `kitbatch.py` places); a whole-block panel at 150 m for villages. The 1.8 m
figure and 1 m staff in calibration frames only. `compare_sheet.py` builds the side-by-side part today; the greyscale,
blur and patch columns need the missing analysis tool.

## 4. Measured checks (a fail goes back to the author with no judge call)

| Check | Threshold | Tool |
|---|---|---|
| Patches (plaster, roof, bare soil, lit asphalt, shaded asphalt, canopy): linear median and p5/p95 against the target's matching patch | median within 20% [gate, provisional] | missing |
| Depth tiers: mean luminance, contrast (p95/p5), saturation per tier; fade from near to far in the same direction | direction matches; values logged | missing |
| Blur pair: coverage and landmark area (`scene.md` section 4) | 10 points, 15% [gate, provisional] | missing |
| Dimensions against the reference sheet | within 5% [gate, provisional] | manifest `size_m` [disk] |
| Base colour, metallic (`surfaces.md` section 2) | the table [gate, provisional]; metallic 0 or 1 [gate] | missing |
| Layout and ground parity (`scene.md` section 6) | zero failures [gate]; 0.10 m [gate, provisional] | missing |
| Whole-image histogram | only between frames with the same camera, content and exposure | |
| Regression | any metric worse than the last accepted round is reported first and the round does not pass [gate] | |
| Look regression | functional screenshot tests at Low tolerance with noisy features disabled [doc]; a change outside the touched area fails | missing (plugin not enabled) |

Image metrics (CLIP, LPIPS) may reject, never approve: a primitive house still scores "house".

## 5. Diagnostic views (`buffers/`; exact commands)

| View | Command |
|---|---|
| Base Color, Roughness, World Normal | `viewmode VisualizeBuffer` with `r.BufferVisualizationTarget BaseColor` (or `Roughness`, `WorldNormal`) [disk] |
| Lighting only | `viewmode lightingonly` |
| Lumen scene; surface cache coverage (pink = none) | `ShowFlag.VisualizeLumen 1` with `r.Lumen.Visualize 3`; `r.Lumen.Visualize 5` [disk] |
| Lumen cards | `r.Lumen.Visualize.CardPlacement 1` [disk] |
| Mesh distance fields | `ShowFlag.VisualizeMeshDistanceFields 1` [disk] |
| Nanite | `r.Nanite.Visualize overview`, `r.Nanite.Visualize overdraw` [disk] |
| Shadow casters | `r.Shadow.Virtual.Visualize casters` [disk] |
| Metering | `ShowFlag.VisualizeHDR 1` [disk] |
| RVT residency, TSR | `r.VT.Residency.Show 1`; `r.TSR.Visualize` [disk] |

The launcher cannot set these per shot yet (missing launcher flags). Fix the input a view shows is wrong; do not
compensate elsewhere.

## 6. Fault list by a second agent (`faults.md`)

A fresh agent that did not do the work gets the sheet, the target, the views and the issue text, nothing from the
author. It lists at least 5 located faults, each with its place, layer and depth tier, and at least one from each of
the three highest-cost layers that apply (scene: layout and depth, canopy, light; asset: silhouette and form, surface,
contact). The author answers each with a fix or a measured reason; a verifier re-renders and confirms each fix.

## 7. The blind judge

- A fresh session, preferably a different model, never the author; it gets the sheet, the bar and this rubric only.
- Calibrate first: it must reject every PO-rejected sheet (`D:\Contention\work\633\ba_house.png`,
  `D:\Contention\work\641\shots\after_01_rts150_standing.png`, `D:\Contention\work\assets-r16-detail\evidence\sheets\cars.jpg`). Re-run when
  the rubric or model changes.
- Order: (1) at least 5 located differences from the target; (2) one yes/no per criterion with a named defect: layout
  and depth tiers, canopy mass, light (key to fill, shadow detail, haze with distance), ground transitions,
  proportion against the figure, silhouette, section depth, material read, wear logic, greyscale value structure,
  detail at play distance, variety; (3) pairwise, new against last accepted and new against the bar, asked again with
  A and B swapped; disagreement fails; (4) "would a professional environment artist call this primitive beside the
  target? Name the three biggest tells."
- Tells that fail: box primitives or slab roofs; printed roof fields; flat colour or constant roughness; no bevels,
  faceted tubes; openings without depth; a grey panel under every window; evenly spaced streak bars; wear without a
  cause; repeated or mirrored units; floating, sunk or intersecting objects; roads below fields; empty lawns and
  isolated "lollipop" trees; toy saturation; no haze with distance; a straight horizon or a world edge.
- **Material-read test, done by the judge session:** from a 40 m engine crop of one wall and one roof it names what each
  is made of; wrong or unsure fails.
- The 150 m row is judged first. The author and the lead never publish their own score.

## 8. Fix rounds and logging

Keep the best version; revert a round that is not better; stop after about 4 rounds and report the gap. Log the sheet,
the checks, the fault list, the judge's answers and later the PO verdict in `D:\Contention\work\art-process\log\`. A PO and judge
disagreement becomes a new rubric line here.

## 9. Dressing checklist (village and town)

Present, or omitted with a reason: kerbs, gutters and drains, or verges; poles and wires ending at supports; street
lights; fictional signs; benches, bins, a bus stop; parked cars where they fit; every plot with a boundary, a use and a
path to the door; weeds at joints and wall bases, moss on north faces, uncut verges, puddles in low spots; varied roof
age and repairs, chimneys, dishes; curtains, shutters, some broken panes; a landmark; no two adjacent facades alike.
