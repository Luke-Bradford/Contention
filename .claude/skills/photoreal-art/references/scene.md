# Scene first: target, match camera, blockout, mass, layout

Tags and gates: see SKILL.md. Evidence goes to `D:\Contention\work\art-process\log\<issue>\`. A gate whose tool is missing
(SKILL.md "Tools the gates need") is reported BLOCKED.

## 1. Targets

| Target | Where | Status |
|---|---|---|
| Eight city and town-edge concept frames (`town_edge_sun.png`, `city_street_40m_fog.png` and others) | `D:\Contention\work\concept-city\` | accepted by the PO on 2026-12-11 as the look to aim at; the city is built after the village |
| `target_town_edge_sun.png`, `target_street_40m.png` (outside reviewer's copies) | `D:\Contention\work\gpt-critique2\` | not confirmed as accepted; ask the lead before using them as a bar |
| The village | none accepted; `D:\Contention\work\art-process\bars\` is empty | use credited photos of the subject type and region until the PO accepts a bar |

Concept images set layout, density, palette and light. Real photos decide the shape and material of each object
type. Copy the target an issue uses to `D:\Contention\work\art-process\bars\<scene>\target.png`.

`target.md` holds: the target path; one row per layer (terrain and distance; ground; roads and paving; houses and
plots; landmarks; larger blocks; furniture and services; clutter; vehicles and people; canopy, hedges, shrubs, ground
cover) with counts, dimensions in metres, depth tier and the source of each number; the patch tolerance for
`review.md` section 4, declared before measuring. Count from the target. An asset issue lists 3-6 credited,
free-licence photos of this subject type and region (no casualties) and measured dimensions with a source each.

## 1a. Object register: the same picture, object for object

The PO's test is spot the difference, not "an impression of": a building on the left of the target facing right is
the same building, in the same place, facing the same way, in the game frame.

- Before placing anything, write the register (a JSON plan file beside the scene's setup script): every object a
  viewer can single out in the target. Buildings: id, image outline of the visible faces, ground position, footprint,
  storeys, eave and ridge height, roof type and pitch, facing, wall and roof material class, colour sampled from the
  target. Also each readable tree or tree group, each road, rail and paved area, each vehicle and group of people.
  Far background may be registered as groups, each with an outline.
- One to one: every entry has exactly one counterpart in the scene with the same id; nothing in the scene is absent
  from the register. The report lists both kinds of mismatch; either fails [gate].
- Per object, from the match camera: centre offset and outline overlap (intersection over union) against the
  registered outline. First pass: near and middle objects within 2% of frame size and overlap 0.6 or more; far
  groups 3% and 0.5 [gate, provisional]. Later passes tighten; the issue states the numbers. Tool: match report
  (missing: BLOCKED until filed).
- Order within a scene: position, size, facing and silhouette of every object; then colour and value; surface
  detail last.

## 2. Match camera (`camera.json`, `overlay.png`)

1. Lay out the 4-6 clearest elements in metres: a carriageway edge pair, a crossing, a landmark base and tip, plot
   corners, a vertical wall line. Calibrate scale with a known size: a two-lane carriageway 6.5-7.5 m, a door 2.0 m,
   a person 1.55-1.90 m [estimate]. Height, pitch and focal length are coupled; fix them by a known size.
2. Put the target at 50% opacity over the engine view; solve height, pitch, yaw and horizontal FOV together.
   Worked example for `town_edge_sun.png` (outside reviewer's fit): 49 m up, 17.5 degrees down, 56 degrees horizontal
   FOV, a 34 mm lens on a 36 mm sensor with horizontal fit [estimate]; `f = 18 / tan(hFOV / 2)`.
3. Freeze it. `camera.json` holds transform, height, slant to frame centre, pitch, FOV and its axis, output size,
   screen percentage, dynamic resolution state, scalability level, EV100 and light preset.
4. Gate: each named anchor within 2% of frame width and height, corners within 3%, curves through their target
   points [gate, provisional]. BLOCKED today: the game camera has no FOV command (FOV 50 is fixed in config) and
   nothing writes `camera.json` or the overlay.
5. Gameplay views are a separate set: the game camera at 40, 90 and 150 m height with its own pitch
   (`distance-read.md` section 1). The 1.8 m figure and 1 m staff appear in calibration frames, never in the match.

## 3. Blockout (gate 4)

Build with flat materials at the median base colour of `surfaces.md` section 2 and mid-band roughness, no texture
detail, no wear:
1. **Ground form.** On a look-dev map with no sim, shape it to the target: around a town centre 1-3 m of relative
   grade over 200-300 m, 0.3-1 m steps between plots, church platform and square, fields with 3-12 m of relief over
   250-800 m [estimate]. **On a gameplay map the ground is sim data:** if the target needs relief the map lacks,
   file a `role:design` issue with the target and measurements and build on the current heights meanwhile.
2. **Street and plot layout** from street sections and plot polygons (gameplay maps: from `data/maps`).
3. **Masses:** every building as a box with its real footprint, eave and ridge height and roof form.
4. **Light:** an accepted preset (`light.md`). Until a preset passes the light gate, every blockout result is
   provisional and is re-shot after it.

## 4. The blur test (`blur_pair.png`, `bands.txt`)

1. Linear-luminance greyscale of target and render at 1920x1080, each blurred at 8 px and 24 px sigma [estimate].
2. Land-use masks (hardscape, roofs, canopy, grass and fields, sky) on both, split by depth tier (section 5): on the
   render from a per-class capture, on the target from masks drawn once and kept in the bar folder.
3. Gate: per land use and tier, coverage within 10 percentage points of the target; landmark silhouette area within
   15% [gate, provisional]. It passes on these numbers only, never on "looks the same". BLOCKED today: no per-class
   capture and no coverage tool exist.
4. A blockout that fails is fixed in layout, grade (look-dev maps only), mass or light, never with texture.

## 5. Mass and depth (gate 5)

- Depth tiers for a match frame: near under 100 m, mid 100-400 m, far 400 m to the horizon [estimate].
- Canopy first: dark, medium and ochre crown proxies with visible holes at the densities in `vegetation.md`
  section 1, then understory, then ground cover. On gameplay maps tree positions and density are design data.
- Distance: terrain continues 2-4 km along the view with field and wooded silhouettes [estimate]; a broken skyline,
  never a straight terrain edge. Today's skirt to 6 km shows flat field [disk]. Haze: `light.md` section 3.
- Skyline breaks: chimneys, spires, roof equipment, pole rhythm; vehicles and people as dimensioned stand-ins.
- Skyline and mid-scale mass match the target in the blur pair before any roof material, wear or ornament.

## 6. Layout logic (`layout_check.txt`, gate 7)

Scripted from placement data; zero failures [gate]. BLOCKED today: no checker exists.
- Every door reaches a path, every path a gate or road; every gate sits in its fence or wall line.
- Fence, wall and hedge runs meet their neighbours and the road; kerbs return at junctions and drives.
- No base floats or sinks by more than 2 cm [gate, provisional] (sample the ground under every footing and wheel).
- No scatter or prop in a carriageway, path or door swing; trees clear walls and wires.
- Every wire ends at a support; every gutter runs to a downpipe and a drain or the ground.
- **Ground parity on gameplay maps:** visual ground height minus sim height at every unit and footing position within
  0.10 m [gate, provisional]. The current terrain adds up to 0.5 m of cosmetic undulation off roads and villages
  [disk], which this gate will flag. Lead ruling 2026-12-11: that undulation is a known fault tracked with the terrain review
  (#721); list it once in the report and apply the gate to what this issue places or changes.

## 7. Occupation and clutter

- Write two lines of "what happened here" per street or yard; place debris, tracks, stores and wear to match.
  Props come with their consequences: a bin with spilled litter, crates with drag marks [practice].
- Group clutter by job (loading, storage, upkeep) at doors, fence edges and unloading areas; leave quiet areas;
  delete props hidden behind others [practice]. Log unique meshes per 64 m cell and cut variants used once [practice].
- Record each visible clutter group's count, reason and depth tier in `target.md`.
