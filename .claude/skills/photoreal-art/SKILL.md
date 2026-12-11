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
| Textures, the engine material, light presets, section depth, the evidence sheet | `references/material-light.md` |

## The loop (gates; nothing advances without its evidence)

0. **Reference sheet.**
   - 3-6 real photos of this exact subject type and region. They must be free licence and credited, and show no war casualties.
   - Measured dimensions with a source for each.
   - No sheet, no modelling.
   - One generic photo reused for many subjects does not count.
1. **Bar.** Name the accepted bar image for the family (photo plus our best accepted render, see
   `references/review.md`). You compare against it. You never set a bar; only the PO does.
2. **Build big to small.** Work in this order: massing, then silhouette breakers, then openings and depth, then trim, then material, then wear.
   - Material before wear: a surface must read as what it is made of before any stain goes on it.
   - Prove one building in the engine (light rig, material, section depth) before any rollout.
   - Before a rebuild, list what the last version got right; the rebuild keeps every item on the list.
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
   - Roughness p5/p50/p95 logged per surface; p95 minus p5 at least 0.08 on worn non-glass surfaces
     (provisional: from an outside review, not yet measured by us; #705 tests it).
   - Base colour holds no baked light; no pattern shared between sets (`references/material-light.md` section 2).
   - Layout (checked by eye on the top-down frame; no script yet): nothing overlaps, floats or sits on a road; fences and hedges meet their neighbours and the road;
     every house has a door to its path.

   A tripwire is a floor, never a goal: a number met by a trick (stacked noise to reach a variation figure) fails.

   A failure goes back to step 2 with no judge call.
4. **Check sheet.** Photo | render at the same framing, plus greyscale and blurred versions of both. For anything
   that ships, the sheet is the engine evidence sheet (`references/material-light.md` section 6): engine frames
   under both light presets with base colour, roughness and normal views. A Blender render validates the export only.
   - Use the fixed cameras: 150 m, 100 m and 40 m at 45-60° down, plus a 5 m close-up.
   - Use the same HDRI or physical exposure every time.
   - A 1.8 m figure and a 1 m staff appear in every frame.
   - Add a 3×3 repetition test for kits and tiles.
5. **Judge = not the author.** A fresh session, preferably a different model, sees only the sheet and the rubric.
   - It lists at least 5 located defects first.
   - It then answers pairwise (new vs last accepted, new vs photo), asking again with A/B swapped. A disagreement between the two orders is a fail.
   - It runs the "primitive" test (see review.md) and the material-read test (`references/material-light.md` section 7).
   - Scores and votes come second to the gates: fog or grading can lift a score while the material stays wrong.
   - The author and the lead never publish their own score. The lead's guesses ran 1.5 points above the judge.
   - From time to time a different model reviews the method itself (frames, texture files, material script, this
     skill), not only the picture. The first such review found what four judged rounds had missed.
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

  Fine grain under 10 cm is texture. A sill, reveal, lip or rib that casts a readable shadow or changes the
  silhouette stays geometry, whatever its size.
- **No flat anything.**
  - Bevel every hard edge.
  - Roughness varies everywhere.
  - Every stain has a cause: streaks under sills, a splash zone at 0-0.5 m, moss on north faces, soot over chimneys.
  - Then cut the dirt back about 30%.
- **Material sets with real relief are the base.**
  - Our own generated sets (base colour, height, normal, roughness) are the default; generic CC0 surfaces are allowed.
  - Relief reaches the engine as displacement or parallax, not only as a normal map.
  - Add wear with masks computed from the building's geometry (under sills, below eaves, near ground, shaded
    side), not by painting new colours and never with procedural noise as colour or relief.
  - Wear changes colour, roughness and relief together.
- **Light is part of the asset.** Two fixed presets (overcast, low sun) with sky fill, bounce light, haze and
  fixed exposure, checked with grey cards (`references/material-light.md` section 4). Flat light makes any
  material read as plastic.
- **What it is made of is data.** Each building part has a construction record shared by the sim and art; it
  sets the surface, how the part breaks and what shows inside a hole.
- **A model is judged in its setting**: ground contact, neighbours, clutter and horizon in frame.
- **Variety without copy-paste.**
  - Two-level randomness: style per street, variant per house.
  - Seed it from a stable id.
  - Vary width, storeys, ±5° pitch, eave height and colour.
  - Split façades so textures never mirror.
  - Adjacent houses differ.
- **Organic subjects come from our own dedicated generators** (trees, foliage, humans), never from third-party
  model libraries. Primitive modelling of organics is the most reported AI failure.
- **Judge at play distance first.** A close-up cannot rescue a bad 150 m read. Only engine shots count for the
  look; a Blender gain that does not reach the engine is no gain. Editor viewport impressions don't count.
- **Report numbers honestly.** If your own metric got worse, say so and do not pass. (r16 called cars done while
  their luma gap rose from 51 to 56.)
- **Never self-approve.** "Looks good" without a defect list is invalid.

## Project constraints

- Own work: meshes are always self-built, never third-party. Textures are our own or generic CC0; log the licence
  per asset. Nothing anyone could point at and name its source: reference photos are for looking only, places are
  like real ones, never copies. Never commit Fab, Megascans or `Content/`.
- Fictional names only. No real logos or brands on signs or vehicles.
- Blender runs headless: `blender -b --factory-startup -P script.py -- args`. Cycles on CPU only (the 2080 Ti
  crashes on GPU volumes). Engine captures use the quiet off-screen launcher (#461).
- Gameplay never reads visuals. Damage states come from the sim. Art swaps meshes per sim state.
