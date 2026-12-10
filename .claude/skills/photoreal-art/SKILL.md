---
name: photoreal-art
description: Use before making, changing or judging any Contention visual asset or look - Blender models, materials, Codex art runs, Unreal lighting, terrain, buildings, villages, set dressing, damage states, capture shots. Sets the realism bar (photo side by side, measured scale), the gated build loop, and the review protocol that stops "good enough" self-approval.
---

# Photoreal art for Contention

The PO's bar: real places, as photographed, at RTS distance. Not a model village and not "better than
before". The PO judged the 2026-12-10 battle map "like a 4 year old's drawing". It had box houses with
flat colour, one ground texture, no scale and no wear. Every rule below exists to stop that happening again.

Research behind this skill, with sources: `docs/research/art/01-04`. Where a research note and this skill disagree on a number,
the skill and its references win: they reconcile the sources. Read the matching reference file
before working:

| Work | Read |
|---|---|
| Any asset: sizes, proportions | `references/scale.md` |
| Blender modelling, materials, bpy, export | `references/blender.md` |
| Unreal lighting, terrain, PCG, instancing, destruction, captures | `references/unreal.md` |
| Judging any image, yours or another agent's | `references/review.md` |

## The loop (gates; nothing advances without its evidence)

0. **Reference sheet.**
   - 3-6 real photos of this exact subject type and region. They must be free licence and credited, and show no war casualties.
   - Measured dimensions with a source for each.
   - No sheet, no modelling.
   - One generic photo reused for many subjects does not count.
1. **Bar.** Name the accepted bar image for the family (photo plus our best accepted render, see
   `references/review.md`). You compare against it. You never set a bar; only the PO does.
2. **Build big to small.** Work in this order: massing, then silhouette breakers, then openings and depth, then trim, then material, then wear.
   - Check the silhouette against the photo before adding detail.
   - Build parametric generators and kits, never one-off hand meshes.
   - Rebuild from parameters; don't patch meshes.
3. **Tripwires (automatic, before any judge):**
   - Dimensions within 5% of the sheet.
   - Albedo 30-240 sRGB, 50+ for non-metals where possible.
   - Texel density within ±25% of target.
   - Tris within budget.
   - No missing UVs or textures.
   - Render luminance histogram near the photo's (mean, p5, p95).

   A failure goes back to step 2 with no judge call.
4. **Check sheet.** Photo | render at the same framing, plus greyscale and blurred versions of both.
   - Use the fixed cameras: 150 m, 100 m and 40 m at 45-60° down, plus a 5 m close-up.
   - Use the same HDRI or physical exposure every time.
   - A 1.8 m figure and a 1 m staff appear in every frame.
   - Add a 3×3 repetition test for kits and tiles.
5. **Judge = not the author.** A fresh session, preferably a different model, sees only the sheet and the rubric.
   - It lists at least 5 located defects first.
   - It then answers pairwise (new vs last accepted, new vs photo), asking again with A/B swapped. A disagreement between the two orders is a fail.
   - It runs the "primitive" test (see review.md).
6. **Fix round.** Fix every listed defect. A verifier re-renders and confirms each fix.
   - Keep the best version so far. If a round is not better, revert.
   - About 4 rounds, then stop and report the gap honestly. Never loop forever, and never pass on fatigue.
7. **PO.** An AI pass means "ready for the PO", never "done". A family is done when the PO accepts its sheet on
   the look page.

## Hard rules (the ones broken before)

- **Metres, real sizes.**
  - Door leaves are 1.98-2.1 m. Old town-house entrances with a transom have a head at 2.4-2.8 m.
  - Storeys (floor-to-floor) are 2.8-3.0 m for post-war houses, 3.3-3.8 m for pre-1914 town houses and 3.5-4.5 m for
    shop ground floors.
  - Pitched village roofs default to 40-50°. Use 35° minimum, about 30° in the south and up to 60° in the north, as
    `references/scale.md` says.
  - A wrong-size asset is wrong, however nice its texture.
- **The game camera sees metre-scale form.** At 100 m one pixel is about 10 cm. Spend geometry on:
  - roof form and eaves (0.3-0.6 m);
  - window and door recesses (10-25 cm) with sills and lintels;
  - chimneys, dormers, annexes, and the plinth.

  Anything under 10 cm is texture.
- **No flat anything.**
  - Bevel every hard edge.
  - Roughness varies everywhere.
  - Every stain has a cause: streaks under sills, a splash zone at 0-0.5 m, moss on north faces, soot over chimneys.
  - Then cut the dirt back about 30%.
- **Scanned materials are the base.**
  - Use CC0 ambientCG / Poly Haven, unmodified, as the base layer.
  - Add wear with masks (cavity, up-facing, height), not by painting new colours.
  - Bake procedural Blender materials to textures.
- **Variety without copy-paste.**
  - Two-level randomness: style per street, variant per house.
  - Seed it from a stable id.
  - Vary width, storeys, ±5° pitch, eave height and colour.
  - Split façades so textures never mirror.
  - Adjacent houses differ.
- **Organic subjects come from libraries or dedicated generators** (trees, foliage, humans). Primitive
  modelling of organics is the most reported AI failure.
- **Judge at play distance first.** A close-up cannot rescue a bad 150 m read. Engine shots beat Blender
  shots. Editor viewport impressions don't count.
- **Report numbers honestly.** If your own metric got worse, say so and do not pass. (r16 called cars done while
  their luma gap rose from 51 to 56.)
- **Never self-approve.** "Looks good" without a defect list is invalid.

## Project constraints

- Free assets only: CC0 or own work. Log the licence per asset. Never commit Fab, Megascans or `Content/`.
- Fictional names only. No real logos or brands on signs or vehicles.
- Blender runs headless: `blender -b --factory-startup -P script.py -- args`. Cycles on CPU only (the 2080 Ti
  crashes on GPU volumes). Engine captures use the quiet off-screen launcher (#461).
- Gameplay never reads visuals. Damage states come from the sim. Art swaps meshes per sim state.
