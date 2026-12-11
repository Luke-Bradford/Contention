# Vehicles, soldiers, effects

Tags and gates: see SKILL.md. Judge vehicles and soldiers on the road and in the field under both presets, never only
on the look-dev pad: its 0.10 albedo under automatic exposure lifted every frame of the #659 lineup [disk].

## 1. Vehicles: form

- Bodies from measured section rings and panel breaks, built by a pipeline kit; separate meshes for body, wheels or
  tracks, arches, glass, canvas and every moving part (moving parts stay non-Nanite).
- Bevel by visible radius [estimate]: armour plate edges 1-2 cm, panel returns and small parts 3-10 mm (the kit
  runner's single bevel width is a limit, `open-questions.md` M4). Faceted hull planes show in today's lineup [disk].
- Gaps are geometry: turret ring, mantlet, track-to-hull and door gaps as 3-8 cm dark slots [estimate]. Stowage,
  jerrycans, cables, mudguards, sagging track skirts are geometry; antennas get a minimum on-screen width.
- Tyres 24-32 sides at the 40 m LOD, 12-16 far; canvas with support bows and folds 0.10-0.30 m wide [estimate].
- A 4.5 m car is 105-155 px long at 40 m and 40-50 px at 150 m, end-on to broadside [disk-derived]. LOD1 under about 80 px
  long axis, LOD2 under about 30 px, keeping windows, wheel wells and tyres [estimate].
- Fictional only: no real names, badges or markings (ADR-0008).

## 2. Vehicles: paint stack (masks in one shader, then baked through the pipeline)

| Layer | Mask | Values [estimate] |
|---|---|---|
| Steel | | metallic 1, base about (0.56, 0.57, 0.58) [doc], roughness 0.4-0.6 |
| Primer | chip mask dilated 2-4 mm | red-brown or grey, roughness 0.6 |
| Base coat | per panel | linear 0.06-0.10 green or 0.25-0.35 sand; roughness 0.45-0.70; 3-5% value per panel |
| Camouflage | 0.5-1.5 m patches, hard step, 2-6 mm overspray edge | 2-3 colours, at least 25% value contrast |
| Panel lines, bolts | grooves of 2-5 mm, baked normal | darkening in the AO channel only |
| Chipping | convex edges x noise, hard step; hatches, steps, front plate, guards | 2-8% coverage |
| Dust | up-facing x open x low height | colour from the map's terrain albedo; roughness 0.8-0.9 |
| Mud | below 0.8 m x occlusion x splatter, behind wheels | roughness 0.4-0.7 wet core, 0.9 dry edge |
| Rust at seams | concave, narrow occlusion 2-5 cm | roughness 0.8, metallic 0 |
| Exhaust soot | distance from the outlet along the flow (Geometry Nodes Geometry Proximity [disk]) | albedo about 0.03, roughness 0.9 |

- The lower 30-50% carries the terrain's albedo; dirt matches the ground the vehicle crosses [practice]. About 3:1
  value contrast inside the silhouette: dark running gear, mid hull, lighter dusty top [estimate].
- Other surfaces [estimate]: canvas 0.68-0.87, rubber 0.72-0.90; civilian paint 0.24-0.42 with clear coat 0.10-0.25
  at roughness 0.18-0.30.
- r13 vehicle faults [disk]: numpy-noise paint and wear; camouflage from nearest-neighbour 22x17 and 11x9 grids; paint
  metallic 0.02 to 0.32; a pale "chalk" lerp up to 24% by noise; a nearly flat normal map. Replace, do not tune.
- Engine: kinematic placement from the sim; cosmetic pitch and roll from 4 ground samples plus a presentation spring;
  track tread scrolled by sim speed [estimate]. No Chaos vehicle physics: it fights the deterministic sim. Wrecks
  stay visually distinct from live units [practice].

## 3. Soldiers

- A 1.8 m soldier is about 46 px tall at the 40 m game camera, 20 px at 90 m and 12 px at 150 m; 128 px in the 12 m
  close band [disk-derived: `distance-read.md` section 1, vertical factor `cos(|pitch|)`]. What reads: silhouette
  (helmet, pack, weapon line, carrier bulk), value against the ground, pose and contact.
- Kit 10-20% chunky; webbing adds 5-10 cm to the torso outline; camouflage macro blobs 15-40 cm with at least 20%
  value contrast [estimate]. 3-5 clothing silhouette and value families; gait phase and heading vary by stable id.
- LOD1 below about 35 px tall (between the 40 m and 90 m views), LOD2 below about 15 px, keeping arm and leg
  separation and boot contact [estimate].
- Faults [disk]: kit base colour x2 (`KIT_BRIGHTNESS`); constant face roughness 0.55; the r15 atlas multiplies
  albedo by AO and has fractional metallic. Fix the cause (fixed exposure, `pipeline.md` section 4), never the albedo.
- The side-tint overlay is a readability feature, on by default, values in `Config/DefaultGame.ini` [disk]. Switch it
  with the console command `Contention.SoldierTint 0|1` [disk]: realism frames with 0, gameplay frames with 1, each
  labelled.
- Test small units moving across grass under TSR: ghosting on small moving objects is widely reported [practice].
- Bodies: lead ruling 2026-12-11: no new soldier is built on a third-party body base (own-work rule). The current
  soldiers keep theirs until the self-built body replaces it (tracked issue); do not extend or re-export that base.

## 4. Effects

- Smoke and fire today are opaque instanced meshes with custom data [disk]: hard silhouettes, no self-shadowing.
  Smoke columns dominate the battle read from 100 m [estimate].
- Smoke, fire, dust: Niagara GPU sprites with lit flipbooks (Niagara is enabled by default [disk]). Flipbooks are ours:
  simulated offline in Niagara Fluids and baked with the Niagara Baker [estimate]. Niagara Fluids is beta and not
  enabled [disk]: enabling it in `Contention.uproject` is unreal-lane work. Niagara systems are binary assets.
- Keep instanced meshes for tracers and muzzle flashes; tracers match sim results. A stack plume: one small emitter of
  low-opacity sprites with soft depth fade [estimate]. Battle haze and collapse dust: Local Fog Volumes.
- Effects are seeded and cosmetic; nothing in an effect feeds a rule. Log their frame cost at the 150 m view in the
  densest fight.
