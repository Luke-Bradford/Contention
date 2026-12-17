# Asphalt and soil at the church junction

**Brodek Vale · 16 Dec 2026 · Blender staging · #916**

Open **Latest → Watch road and verge** in the private `Saved/Art/index.html`.
The player loads one eight-second film at a time. At 150 m, watch without
pausing or reading the cues. Can you tell where each hit landed after
the house falls? Switch to 40 m, pause on **Soil** and compare **Earlier**,
**Revised** and **Lighter**. The player keeps the time and playback speed.

Both cameras reuse the 15 December street plates, the earlier smooth
roof break, lighting, flash, large fragments, scars and underlying dust
from #975. This isolates the new airborne and deposited material.
**Roof collapse** on Latest shows the later house separately.

## What changed

- Asphalt at frame 24 throws a low grey sheet with dark grit. The verge
  at 52 throws a taller broken brown fan. Both catch the light, shade
  themselves and cast a moving shadow near the surface. Larger grains
  in the data drive a short stereo scatter over the earlier sound mix.
- At 40 m the full pass separates the rising soil from the clods.
  **Lighter** softens the leading streaks into broader dark patches.
  At 150 m the fine spray mostly disappears. Read the larger shapes
  against the road and the patch of dark earth that stays on the grass.
- The private Slepotice oblique and Drslavice aerial in HouseFire show
  quieter areas of garden colour and less even road margins. The
  spotted lawns, hard verge and straight paths remain. These are village
  references only. No photos or new recordings are distributed here.
- Timing is scripted. The depth pass holds both scars, an intact house
  and static street objects. It cannot occlude against moving fragments
  or follow a changing wall. The fixed light, approximate depth fades,
  display-space conversion and ground projection need testing with a
  moving camera, true terrain, wet surfaces and changing illumination.
  This preview proves neither hit selection nor persistent gameplay state.

## Trial inputs

The private folder `Saved/Court/Organic/Grit/Kit` contains eight textures
and [grit_kit.json](grit_kit.json), 5,477,857 bytes together on disk.
Use the recorded hashes and the existing road and verge parents in
[street_motion.json](street_motion.json). Keep the prior handoff intact.
All names below have a `road` or `verge` stem. All inputs are linear data.
Use local art metres about the contact at ground level. Convert offsets
to world centimetres as (100x, −100y, 100z) in the artist's map frame.
Increasing columns follow +X, increasing rows follow +Y. Hold this orientation
for the first test. Only the sim can choose the event and actual surface.

| Suffix | Contents |
| --- | --- |
| `.png` | 2048² RGBA8 density, 8 by 8 ages in reading order. Each 256² tile has four 128² quadrants in reading order. RGBA holds four consecutive heights per quadrant, bottom first. Square each normalized channel and multiply by 4 for vertical optical depth. |
| `_far.png` | 512² RGBA8 density, 64² per age. Same extent. Channels integrate layers [0,2), [2,6), [6,10), [10,16) in that order, with horizontal 2 by 2 averaging. Square and multiply by 8. |
| `.exr` | 1024 columns by 64 rows, signed RGBA16F. Each column follows one grain. Row zero RGB holds radius in metres, relative light and fractional landing frame. Rows 1 through 62 hold local XYZ. Hide Z ≤ 0 and row zero. Row 63 is empty. Alpha stays one. Sample exact centres. |
| `_fallout.png` | 512² RGB8 over the same footprint. Red darkens patches, green blends deposited colour, blue adds individual landing marks. Keep the prior lip visible. Fade out on other receivers and different elevations. The staged marks develop over 8 and 24 frames and stay through the final shot. |

Run once at 24 fps. Ages 0 and 63 have clear density. The field spans
16 by 16 m centred on the contact and rises 7.2 m in 16 steps of 0.45 m.
No sRGB, alpha processing, cross-tile mips or cross-frame filtering.
Clamp to half-texel centres **within** the quadrant or band. Read all
channels independently. The offline view decodes before spatial filtering.
See [grit_view.py](grit_view.py) for extinction, lighting and partial
depth testing. The high reference samples three depths per layer for
ages below 22. It is deliberately expensive.

## Cost and scale

[grit_cost.json](grit_cost.json) sums the rectangular pixel regions processed
for dust in each of 192 frames, including overlap. One unit is 1280 × 720.
Mean includes quiet time. This excludes particle work, shadows, masks, the
underlying plate and all renderer costs outside those rectangles.

| Camera and treatment | Grains per contact | Peak planes across both | Peak area | Mean area |
| --- | ---: | ---: | ---: | ---: |
| 40 m Revised | 1,024 | 53 | 7.3525 | 1.4498 |
| 40 m Lighter | 1,024 | 8 | 1.2693 | 0.3290 |
| 150 m Revised | 256 | 8 | 0.1356 | 0.0350 |

Use the four bands as the first trial for crowded views. The near peak
area falls by 82.7%. No GPU speedup has been measured. The distant trial
uses the first 256 grains at 1.53 times the radius. The 15 paired samples
per camera keep grain count, positions, deposits, light and framing fixed
while changing density detail. At frame 57 the far full pass changes 4,326
pixels, four bands change 4,539. Counts require an absolute difference
above 3 in any 8-bit RGB channel from the underlying frame. Mean delta
compares the two versions over the union of those pixels before encoding.
At 125 and 191 their deposits match. Check motion and shading as well.

## Thirty overlapping contacts · projection test only

Trimming invisible edges on the four-band version helps the average.
It barely affects the busiest frame at 40 m. Ask for continuous GPU
timing through the thinning plume, even after the fragments have settled.

| Camera | Full mean | Trimmed mean | Area saved over 64 ages | Full peak | Trimmed peak |
| --- | ---: | ---: | ---: | ---: | ---: |
| 40 m | 11.6993 | 9.5315 | 18.53% | 12.7225 | 11.9896 |
| 150 m | 1.3316 | 1.0559 | 20.70% | 1.4454 | 1.3497 |

One unit here is the viewport area. These values refer to projected
horizontal quads clipped to the screen, including overlap. The previous
table counts screen-aligned CPU work rectangles in the two-hit movie.
Do not multiply the savings together. Neither test measures frame time.

Use the same two camera matrices over a flat patch at (493, 574, 11.8).
Start 15 road and 15 verge fields together, alternating in a six-column,
five-row grid with 6 m spacing along each map axis. The grid is a stress
fixture independent of the actual surfaces and events at those positions.
Both cases omit empty bands. The full case uses the entire 16 m square
for each remaining band. Trimmed draws only a padded rectangle in that
square. Full coverage first peaks at age 14 and trimmed at 45, about
1.88 seconds after contact. Very faint late wisps still occupy a large
area. No occlusion, shading cost, shadows, grains or lights are counted.

[The optional bounds](dust_budget.json) also include the two single hits.
Use only with the two matching four-band PNG hashes. Concatenate the
boxes in the stated cue order, then age, then channel. Each of the 512
boxes packs into four unsigned bytes, 2,048 bytes total before any engine
alignment. Check the packed SHA-256. Each row holds RGBA boxes in order.
Use zero for absent bands. Other entries hold min X, min Y, exclusive max
X and exclusive max Y in 64² texels. Keep the original UVs when trimming.

- Convert each limit to local metres by multiplying by 0.25 and subtracting
  8. Expand both sides on each axis by 0.5 m for filtering plus the furthest
  sweep tap. That tap adds 0.75 times the band thickness in metres times
  the absolute horizontal eye offset on that axis divided by the vertical
  offset. Use the eye relative to the contact in local axes. Clip the
  result to the original square.
- Use these bounds only for the discrete ages and filtering in this
  experiment. Keep the full square for other filters, lower mips, a
  different sweep or a camera below the dust. For temporal blending use
  the union of both ages. The offline test covers only the two fixed
  cameras with discrete samples and the prescribed footprint.
- Run `python dust_budget.py Grit` with the private working folder for
  the full check of all 64 ages, four channels, two original contacts and
  30 synthetic locations per camera. It checks nonzero swept samples
  plus the final bilinear footprint within the square and prints the
  record. To replay the clipped areas from the JSON alone run
  `python -m unittest discover -s . -p test_dust_budget.py`.

## Reproduction

Use the art checkout and a separate fresh Grit working folder. Preserve
the approved Kit, review and the existing StreetDamage source plates.
Run from the court scripts directory. The stage argument points to the
court scripts from #985 with deck_scene and deck_review. This branch
also needs its #986 parent. Use Python 3.12+ with NumPy and Pillow,
Blender, FFmpeg with ffprobe beside it, and the #802 WAV source folder.

1. In headless Blender run `grit_bake.py -- Grit/Kit` and
   `grit_depth.py -- Organic stage 40 Grit/z40`. Repeat depth for 150.
   Supply actual paths for these names. The bake saves EXR readbacks
   beside Kit. Run `python grit_kit.py bake Grit` on that new set and
   compare the JSON with the selected record. Use `check` for readback.
2. Run `python grit_movie.py encode Grit 40 ffmpeg wav` with the absolute
   executable and WAV paths. Repeat for four and 150. Then run
   `python grit_movie.py compare Grit` and check the cost report.
3. Run `python grit_review.py verify Grit stage ffmpeg`. Review the decoded
   frames and compare candidate.json with [grit_review.json](grit_review.json).
   The release command replaces verify with publish. It requires the
   selected files in the real private Grit folder and the existing site.
   It reopens the installed copy in a fresh process as the publisher.
4. Refresh the private gallery with #971. From the gallery account run
   `node check_grit_gallery.cjs path/to/Saved/Art/index.html` with
   Playwright and Edge. Test both return links. Source-only checks run
   with `python -m unittest discover -s . -p test_grit.py`.

Battle acceptance, simultaneous contacts, device budgets, replay, visibility,
sound at distance and the combined newer house remain open in the art brief.
