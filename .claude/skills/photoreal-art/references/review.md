# Review protocol: how any image of ours is judged

Sources: `docs/research/art/04-quality-process.md`. That file also explains why AI judges fail:
- they rate 3D quality worse than humans;
- they prefer their own output;
- they are swayed by image order;
- they miss fine spatial detail.

The protocol below is built around those failures.

## Bars
- **Where bars live.** A bar is one image per asset family: reference photo plus our best PO-accepted render. Bars live in
  `D:\build\art-process\bars\<family>\` (`bar.png` plus `bar.md`, which records who accepted it and when). Until the PO accepts
  one, the bar is the reference photos alone. "Better than before" is never the bar.
- **Who sets bars.** Only the PO raises or sets a bar. Agents enforce bars; they never declare one.

## Check sheet (the unit of review)
- **One PNG per asset or scene.** Each row is a camera:
  - **Cameras:** 150 m, 100 m and 40 m at 45-60° down; 5 m close; a silhouette (black on white).
  - **Columns:** reference photo | render | greyscale of both | Gaussian blur (squint) of both.
  - **Framing:** same framing and same size per row.
- **Always:** a 1.8 m figure and a 1 m staff in the render; the same HDRI or physical exposure (EV recorded); native-pixel crops for
  the far rows. Never upscale small renders to hide or exaggerate.
- **Kits and tiles:** add a 3x3 repetition panel. **Villages:** add a 40-house street panel.
- **References:** use one reference per subject. A single generic photo reused across many subjects is not a reference.
- **Rendering:** render without its reference beside it = not reviewable.

## Tripwires (scripted, before any judge; a fail goes straight back to the author)
- **Dimensions:** within 5% of the reference sheet (doors, storeys, footprint, height).
- **Albedo:** 30-240 sRGB (dielectrics ideally 50+). Metals 180-255 (sources give 180 or 186 as the floor). No pure black or white.
- **Texel density:** within ±25% of target. No faces without UVs, no missing textures. Tris within budget.
- **Luminance histogram vs photo:** mean, p5 and p95 within tolerance. Saturation not above the photo by more than a set margin.
- **Regression:** any metric worse than the previous round is reported in the report's first lines, and the round does not
  pass (r16 hid a 51 → 56 luma gap).
- **Image metrics:** CLIP, LPIPS and FID may reject; they never approve. CLIP is semantic only: a primitive house still scores "house".

## The judge
- **Who:** a fresh session, preferably a different model, and never the author. It gets the sheet, the bar and this rubric, and nothing
  else: no author notes or claims.
- **Order of work:**
  1. **Defects first.** List at least 5 concrete differences from the photo, each with its place in the image. "Looks good" with no
     defect list is invalid.
  2. **One criterion per question, yes/no plus a named defect:**
     - proportion and scale (against the 1.8 m figure);
     - silhouette;
     - depth (recesses, eaves);
     - material read;
     - wear logic;
     - value structure (greyscale);
     - detail density at play distance;
     - variety (copy-paste check).
  3. **Pairwise.** Is A or B closer to the photo: new vs last accepted, and new vs bar? Ask again with A and B swapped. If the two
     orders disagree, it fails.
  4. **The primitive test.** "If a professional environment artist saw this beside the photo, would they call it primitive? Name
     the three biggest tells." Any of these tells fails the gate:
     - box primitives or flat slab roofs;
     - flat single colours or constant roughness;
     - no bevels or trim, or openings with no depth;
     - no wear, or wear without a cause;
     - identical repeated units or mirrored textures;
     - floating or interpenetrating objects, or no ground contact;
     - wrong proportions against the figure;
     - toy-like saturation;
     - no atmospheric depth at 150 m.
- **Distance first.** The 150 m row is judged first. A close-up cannot rescue a bad play-distance read, and close-ups must not look
  primitive either.
- **Fix rounds.** A verifier re-renders and confirms that each listed defect was fixed. Keep the best version so far; if a round is
  not better, revert. Stop after about 4 rounds and report the remaining gap plainly.
- **Calibration.** Before a judge prompt or model is trusted, run it on the PO-rejected sheets (the 2026-12-10 battle map
  `D:\build\633\ba_house.png`, `D:\build\641\shots\after_01_rts150_standing.png`, and the r16 car sheet `D:\build\assets-r16-detail\evidence\sheets\cars.jpg`). It must reject every one.
  Re-run whenever the rubric or model changes.

## Village and town scenes: dressing checklist
For each item, record it as present or as consciously omitted with a reason:
- **Kerbs, gutters, drains:** verges where there are no kerbs.
- **Overhead services:** poles and wires (telecom and power across and along streets), street lights.
- **Signs:** street, traffic and shop signs (fictional, no brands). Bus stop, benches, bins.
- **Vehicles:** cars parked where they fit, plus farm vehicles and trailers.
- **Plots:** each plot has a boundary (wall, fence, hedge, gate), a garden use (vegetable beds, sheds, woodpiles) and a path.
- **Wear and vegetation:** weeds in joints and at wall bases, moss on north and damp faces, overgrown verges, puddles in low spots.
- **Roofs:** colour and age varied, patched tiles, chimneys, dishes and aerials.
- **Windows:** curtains, shutters open or closed, flower boxes, some broken.
- **A landmark:** church, memorial or similar.
- **Neighbours:** no two adjacent façades are identical. A street reads as one place.
- **Placement:** props sit where they would be used. Ask how it works: deliveries, power, drainage.

## Logging
For every iteration, keep:
- the sheet;
- the tripwire numbers;
- the judge's answers;
- later, the PO verdict.

Store them in `D:\build\art-process\log\`. When the PO and an AI judge disagree, the difference becomes a new rubric line here, like
`docs/review-lessons.md` does for code.
