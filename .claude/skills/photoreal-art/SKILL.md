---
name: photoreal-art
description: Use before making, changing or judging any Contention visual work - rebuilding a target frame, a scene or a street, Blender models and bakes through tools/art/pipeline, materials and textures, Unreal light, exposure, atmosphere, ground, vegetation, buildings, vehicles, soldiers, effects, set dressing, damage states, capture shots and reviews. Gives the order of work (scene before asset polish), what reads at the 40-150 m game camera, starting values per layer, the binding gates and the tools they need, and the review that stops self-approval.
---

# Photoreal art for Contention

The bar is an accepted target frame or real photographs, matched from the same camera under the same light, at the
game camera 40-150 m [disk] from the subject. "Better than before" is never the bar. The village scored 3.6 of 10
[disk: judge log in the previous skill] because work began at one wall's surface while layout, canopy, light and
ground cost far more at this distance. This skill puts the scene first and asset polish last.

Paths on `D:\` are on the home server (CLAUDE.md "Machines"). A sandbox session that reaches a step needing them
stops and reports. Research: `docs/research/art/01-04` and `docs/research/art-2026-12/` (see `references/sources.md`).

## Numbers: tags and gates

- **[gate]**: a binding threshold. Work that misses it fails. **[gate, provisional]**: binding too, but set by
  judgement. Only the lead changes a gate number. If you think one is wrong, report the measured value and your
  reason; never relabel it, never pass on it.
- **[estimate]**: a starting value of a setting or a size. Tune it freely and log the value you used. A gate number
  may itself have begun as a judgement; once tagged `[gate, provisional]` it binds all the same.
- **[disk]** confirmed in the local UE 5.8 install, Blender 5.3 or our code; **[doc]** official documentation;
  **[practice]** a named practitioner, studio or forum report. These say where a value comes from.
- Process counts (photos per sheet, fix rounds) are project policy.

## Read, by task (in this order; nothing else is required)

| Task | References |
|---|---|
| Scene blockout or target rebuild | `scene.md`, `distance-read.md`, `light.md`, `review.md` |
| Light or atmosphere | `light.md`, `review.md` |
| Ground, roads, scatter | `distance-read.md`, `ground.md`, `review.md` |
| Trees, hedges, grass | `distance-read.md`, `vegetation.md`, `pipeline.md` sections 1-2, `review.md` |
| A building family | `distance-read.md`, `buildings.md`, `surfaces.md`, `pipeline.md`, `review.md` sections 1-4 |
| A vehicle or a soldier | `distance-read.md`, `vehicles-soldiers-fx.md`, `pipeline.md`, `surfaces.md` sections 1-3, `review.md` sections 1-4 |
| Smoke, fire, dust | `vehicles-soldiers-fx.md` section 4, `unreal.md`, `review.md` |
| Choosing an engine feature, budgets, destruction | `unreal.md` |
| Sizes | look them up in `scale.md`; do not read it through |
| Anything marked "measure first" | `open-questions.md` |

## Who owns what (CLAUDE.md lanes)

| Deliverable | Owner |
|---|---|
| Heights, building footprints, roads, cover, tree positions, dressing density and season on gameplay maps (`data/maps`); construction data (`data/constructions.json`) | design lane |
| `Source/`, `Config/`, `Contention.uproject`, `tools/unreal/` (launcher, rigs, importers, C++ helpers) | unreal lane |
| `tools/art/`, `tools/lookdev/` (Blender pipeline, kits, analysis scripts) | unreal lane, when the issue says so (lead ruling 2026-12-11) |
| This skill, `STATUS.md`, ADRs | lead |

**Simulation data is not art's to change.** On a gameplay map, ground height, footprints, roads, cover and tree
positions come from `data/maps` and the sim reads them (ADR-0005). Art never adds relief or moves them for looks; it
files a `role:design` issue with the target and the measurement. Dressing meshes that present a feature already in
the data (a kerb on a road edge) are allowed if they do not change the ground height where units stand. On a
look-dev map with no simulation (the look-dev street, a target-scene map) art may shape the ground freely.

## Order of work

Cost to realism at this camera runs, from highest: layout and depth, canopy and vegetation mass, light and exposure,
ground, then building and vehicle surfaces. Evidence goes to `D:\Contention\work\art-process\log\<issue>\`.

| Step | Gate (evidence) | Scene | Asset family | Material | Light | Effect |
|---|---|---|---|---|---|---|
| 1 Target | `target.md`: target path, layer list, measured dimensions | yes | yes | yes | yes | yes |
| 2 Match camera | anchors within 2%, corners within 3% of frame [gate, provisional] (`camera.json`, `overlay.png`) | yes | photo-matched camera in Blender | no | yes | no |
| 3 Light | grey-card ratios and depth wedge in band (`cards.txt`, `depth_wedge.png`) | yes | an accepted preset | an accepted preset | yes | an accepted preset |
| 4 Blockout | land-use coverage per depth tier within 10 points, landmark area within 15% [gate, provisional] (`blur_pair.png`, `bands.txt`) | yes | no | no | no | no |
| 5 Mass and depth | canopy cover and tiers in `bands.txt`; skyline matches before any surface work | yes | in its scene | no | no | no |
| 6 Asset | dimensions within 5% [gate, provisional]; base colour and metallic checks; hand-off tests passed (or BLOCKED, see below) | per family | yes | yes | no | sprites only |
| 7 Dressing | `layout_check.txt` empty [gate]; ground parity [gate, provisional] | yes | no | no | no | no |
| 8 Verify | sheet, measured checks, frame time, fault list, judge (`review.md`) | yes | yes | yes | yes | yes |
| 9 PO | the PO accepts the sheet; an AI pass means "ready for the PO" | yes | yes | yes | yes | yes |

An asset family is proven with one asset in its setting (a scene, or the look-dev street under both presets) before
the family is rolled out (ADR-0012). A lone asset on a pad is not evidence.

## Tools the gates need

A gate whose tool is missing is **BLOCKED**, never "failed" and never "skipped". A blocked gate does not stop the
issue: the work may merge with the gate listed as BLOCKED in the PR and the report, it is not called ready for the
PO on that gate, and the family is not rolled out past its one proof asset until the gate has run. The art issue does not build the
tool ad hoc: stop that gate, report BLOCKED with the tool's name, carry on with the steps that are not blocked, and
the lead files a tooling issue. Never describe a blocked gate as passed.

| Gate | Tool | Exists? | If missing |
|---|---|---|---|
| Asset build, masks, hand-off textures, manifest | `tools/art/pipeline` (`assetlib.py`, `kitrun.py`, `kitbatch.py`, `handoff.py`; tests in `tools/art/test_pipeline.py`) | yes | |
| Side-by-side sheet with luminance and saturation stats | `tools/art/pipeline/compare_sheet.py` | partly: no greyscale, blur or patch columns | blur, tier and patch tool |
| Asset in its setting (Blender) | `tools/art/pipeline/street_preview.py` | yes, street cameras only | distance-test scene at gameplay heights, pitches, FOV 50 |
| Engine captures | `tools/unreal/ContentionCapture.ps1`, `run_*_shots.ps1` | partly: no buffer views, no scalability flag, no logged warm-up, pitch -52 instead of the gameplay pitch | launcher flags |
| Match camera | FOV and camera-freeze command, `camera.json` writer, 50% overlay | no (`Contention.CameraHeight/Pitch/Look` exist; FOV is fixed in config) | camera tool |
| Light presets on main | sun and overcast presets with fixed exposure | no (the #705 rig is uncommitted) | port of the light rig |
| Grey cards | scene-linear (HDR) metering capture | no | HDR metering capture |
| Depth wedge | wedge scene, patches at 50-1,000 m | no | wedge scene |
| Blur test | per-class id capture, land-use coverage per tier, landmark area | no | blur and coverage tool |
| Base colour checks | per-surface median from `bc.png` and the Base Color buffer against a data file | no | albedo checker and target file |
| Layout check | `layout_check.txt` from placement data | no | layout checker |
| Ground parity | visual ground minus sim height at unit and footing positions | no | parity checker |
| Hand-off tests S1-K1 | `pipeline.md` section 4 | no (`test_pipeline.py` covers arguments and manifests only) | hand-off test scene |
| Texture-set checks | roughness per state, repeat panel, set correlation | no | texture-set checker |
| Look regression | functional screenshot tests | no (plugin not enabled) | screenshot test setup |
| Frame time | `run_ruin_frametime.ps1`, `run_strategic_frametime.ps1` | partly | extend for the pan |

## Hard rules

- **Distance first.** Judge the 150 m view first, then 40 m. A close-up never rescues a far read. Only engine frames
  count for the look; a Blender render validates geometry and input maps only; editor viewport impressions do not.
- **Spend where it reads** (`distance-read.md`): shape 2 px [estimate] or more at 40 m, or casting a shadow that
  long, is geometry; below that it is normal map, roughness and filtered colour.
- **One pipeline.** Assets go through `tools/art/pipeline` and its contract (`pipeline.md`). Changes to that contract
  are proposed migrations in `open-questions.md`, never a second layout.
- **Generators, not meshes.** Seeded from a stable id; rebuild from parameters, never patch a mesh. Before a
  rebuild, list what the last version got right; the rebuild keeps every item.
- **Causes, not noise.** Every new stain, streak, patch and worn path has a source feature, a direction and a hard
  edge on at least one side (`surfaces.md` section 4).
- **What it is made of is data.** `data/constructions.json` defines materials and wall, roof, floor and opening
  types; each building's `construction` object in `data/maps/*/map.json` assigns them. Art never invents a material
  the data does not name.
- **Gameplay never reads visuals.** Damage states come from the sim; art swaps meshes per state.
- **Report numbers honestly.** A worse number is reported first and the round does not pass. Never self-approve:
  "looks good" without a located fault list is invalid.
- **Fix rounds:** keep the best version; revert a round that is not better; stop after about 4 rounds and report
  the gap.

## Forbidden

- Any third-party mesh, however licensed, and anything anyone could point at and name the source of. The engine
  content and plugins that ship such assets are listed once, in `unreal.md` section 5.
- Allowed inputs: our own generated textures; generic CC0 surface textures and CC0 sky HDRIs, licence logged per
  asset. Reference photos and generated concept images are for looking only: never traced, projected or used as
  textures.
- Real manufacturer, product or military equipment names, logos and markings (ADR-0008).
- Depth of field and motion blur in match, gameplay and judging frames; automatic exposure in any capture; raising
  sky light or exposure compensation to cure a dark scene [practice]; global grading or saturation to rescue a
  material; albedo multipliers that compensate for exposure; fractional metallic.
- Committing anything from `Content/`, Fab or Megascans (ADR-0009).

## Project constraints

- Blender 5.3, headless, CPU: `<blender> -b --factory-startup -P script.py -- args`, where `<blender>` is the
  environment variable `CONTENTION_BLENDER` if set, else `D:/Contention/tools/blender-5.3.0-windows-x64/blender.exe` (the default
  in `tools/art/pipeline/kitbatch.py` [disk]; Blender is not on PATH). GPU volumes crash the 2080 Ti. Engine captures
  use the quiet off-screen launcher (#461).
- Bars live in `D:\Contention\work\art-process\bars\<family>\`. Only the PO sets or raises a bar; agents enforce it.
