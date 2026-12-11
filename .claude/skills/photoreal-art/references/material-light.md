# Material and light (engine gates)

Added 2026-12-11 after an outside review of the in-game village (blind judge 3.6 of 10; the PO: "a simple
asset, no texture, no feeling of what it is made of"). The review measured the cause: texture sets at 512 px
with near-constant roughness (lime render 0.82-0.85), one peeling pattern shared by four sets, relief that
stopped at a normal map, an overcast preset that still cast hard sun shadows, and reveals and sills too thin to
read at 40 m. Every gate below would have caught one of those. The numbers are starting values: check each
against the engine version in use before relying on it.

## 1. Order: substance, then light, then wear

1. Light rig locked (section 4).
2. Material sets that read as their material on a plain wall and roof (sections 2 and 3).
3. Section depth: reveals, sills, eaves, plinth (section 5).
4. Wear and stains, driven by the construction record.
5. Setting: ground contact, clutter, horizon.

Stains on a wall with no substance are wasted work. Prove steps 1-3 on one building before any rollout.

## 2. Texture sets (checked on the source files, by script)

- 512 px per metre on main building faces, within 25%. A 2048 px set covers 4 m.
- Maps: base colour, height (16-bit, with its real depth in mm recorded), normal derived from that height,
  ORM. Normal handedness is recorded and checked in the engine on a known raised ridge.
- Base colour holds no light: no directional gradient, no cast shadow, no occlusion. Correlation of base-colour
  luma with the AO channel below 0.5.
- Roughness is authored from the material's state, never a constant. Log p5, p50 and p95. Reject a worn
  non-glass set whose p95 minus p5 is below 0.08. Starting bands:

  | Surface | Roughness |
  |---|---|
  | Lime render, dry / damp | 0.60-0.85 / 0.40-0.60 |
  | Brick face / mortar | 0.62-0.82 / 0.82-0.95 |
  | Clay tile / deposits, lichen | 0.45-0.72 / 0.75-0.90 |
  | Sheet: paint / bare metal / rust | 0.35-0.60 / 0.25-0.45 / 0.70-0.90 |
  | Paint on joinery / bare wood | 0.28-0.50 / 0.60-0.82 |
  | Glass, clean / grimy | 0.04-0.12 / 0.15-0.28 |

- Metallic is 0 for everything except bare metal (1). Rust and paint are 0.
- Structure at three scales: millimetre grain, centimetre joints and flakes, 0.3-3 m patches and unit groups.
- No pattern shared between sets: luma correlation between any two sets below 0.3.
- Tiles seamlessly; no readable repeat at 40 m or 150 m (3×3 test).
- Our own generated sets are the default (they beat downloaded scans in the wall study). Generic CC0 surfaces
  are allowed. No procedural noise as colour or relief.

## 3. Master material (checked in the engine)

- Relief is real: displacement where the engine and the GPU carry it, parallax occlusion as the fallback.
  Measure the frame cost of each at 150 m and 40 m before choosing. Tile lips, ridges, verges and sheet ribs
  that break the silhouette are mesh.
- Layers follow the construction record: a skin over a structure (render over brick) is a height-blended
  layer, so where the skin is lost the structure shows with its own colour, relief and roughness.
- Every wear mask drives base colour, roughness and normal together. Damp is separate from dirt.
- Macro variation at 3-12 m per building, from a stable seed.
- Glass is its own material: stable id per pane, reflects the sky, dark interior that varies by pane,
  roughness from dirt.
- The channel contract is checked against the live graph: which texture feeds which input, sRGB or linear,
  which UV set, what each mask changes.

## 4. Light rig (two presets, fixed)

- One movable sun, one real-time-capture sky light, sky atmosphere, clouds, height fog with volumetric fog,
  global illumination and reflections on, exposure fixed (no auto exposure in captures).
- Measure with two identical grey cards, one on open ground, one on sun-blocked ground under open sky:
  1.1-1.5 to 1 for overcast, 2.5-4 to 1 for low sun. Record the two ratios with every capture set.
- Overcast casts no hard directional shadow. In low sun the ground in shadow keeps its detail.
- No clipped diffuse highlights. No visible terrain edge: distant ground, tree lines and haze cover it.
- Before and after captures use the same preset, exposure, film settings, resolution and scalability.

## 5. Section depth

- Reveals 10-25 cm, sills projecting 3-5 cm, fascia and eave with thickness, a plinth that meets the ground.
- Geometry that changes the play-camera silhouette or casts a readable shadow stays geometry, whatever its
  size. (This replaces "anything under 10 cm is texture".)
- Proof: an oblique engine crop of one opening and one eave beside the reference photo.

## 6. Evidence sheet (required for a pass; Blender renders validate the export only)

- Fixed cameras at 150 m and 40 m plus one near oblique, both presets.
- Beside each beauty frame: base colour, roughness and world normal buffer views.
- A raking-light sweep of one wall and one roof.
- Logged: field of view, exposure, resolution, roughness p5/p50/p95 per surface, texel density on main faces,
  grey-card ratios, frame time before and after from the same session.

## 7. The material-read test

A reviewer who sees only a 40 m engine crop of one wall and one roof names what each is made of (lime render,
brick, clay tile, sheet metal, timber, glass). If they cannot, or name the wrong one, it fails, whatever the
numbers say.

## 8. Construction record

Each building part has one record in data: structure and thickness, skin, roof covering and its structure. The
sim reads it for strength and for how the part fails, step by step. Art reads the same record for the surface,
for what shows inside a hole and for what rubble falls. The sim decides; Unreal shows. Art never invents a
material the record does not name.
