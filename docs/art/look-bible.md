# Contention look bible (v0, for PO sign-off)

*Issue #36. Mock-ups: `tools/lookdev/` (Blender, scripted, reproducible). Status: **draft until the PO picks a mood.***

This is the visual target for the Unreal look-dev slice. It has one page per pillar, then a
performance budget, then the mood options the PO is choosing between. Every rule here should be
something a reviewer can check against a screenshot or a profiler capture.

The mock-ups are a **target, not a promise of fidelity**: they are offline path-traced renders of a
real street layout (Sochaczew, anonymised) with placeholder soldiers and vehicles. What they do not
show is listed at the end.

---

## Pillar 1 — Real

*The world looks like a real place you could drive to, not a game level.*

- **Layouts come from real places.** Streets, plots, fences, gardens and building footprints come from
  OSM extracts (anonymous layers, no names or landmarks). Nothing is placed "for composition" if it
  contradicts the layout: buildings never sit across roads, fences follow plot lines.
- **Ordinary clutter, in ordinary amounts.** Satellite dishes, air-con units, bins, overhead wires,
  street lamps, parked cars, garden sheds, unkempt verges. Density is set by building type
  (apartments carry more dishes and balconies; houses carry chimneys and garages).
- **Physically plausible light.** Light levels are set in real units and checked, not eyeballed:
  street lamps ~10-30 lux on the ground, a flare ~40 lux, overcast daylight from a calibrated sky.
  Each sky (HDRI) is measured for its horizontal irradiance before use, because HDRIs from
  different sources differ by up to 8x at the same "strength".
- **Atmosphere has depth.** Every mood has aerial perspective (haze): distant streets fade and
  desaturate. Never a perfectly clear 300 m view.
- **Camera like a person or an aircraft.** The RTS camera is angled (about 45-50 deg pitch), not
  top-down. The close camera sits at about first-floor height (4-6 m) behind the unit, as a drone or
  an observer would see it.

**Check:** a screenshot without UI should not be obviously a game to someone who knows Eastern European
towns. Anything floating, intersecting, mirrored or too clean is a defect.

## Pillar 2 — Gritty

*War has visibly happened here, and it is dirty, wet and broken, not stylised.*

- **Weathering on everything built.** Walls get grime at the base, rain streaks under sills and
  random tint variation per building. Roads get cracks, patches and worn markings. Nothing is factory-new.
- **Damage is material, not decals alone.** Breached walls show the wall thickness, the dark interior
  and a debris spill outward. Rubble is brick- and fist-sized chunks with a few leaning slabs,
  tilted at random. **Not** stacked flat plates (an early mock-up defect).
- **Craters are pits with ejecta**: scorched centre, broken asphalt and soil thrown all round,
  thinning outward.
- **Smoke billows and leans.** Columns are tight at the source, widen with height, drift downwind and
  break up at the edges. A straight, uniform, opaque pillar is a defect.
- **Fire is a light source, not a white blob.** Fires light their surroundings warmly but never clip
  to white at normal exposure. Burning interiors glow through openings.
- **Wet means reflective in patches.** Rain darkens surfaces and adds roughness variation and a
  *small* puddle cover (~10-15%). Wide mirror-smooth cover reads as snow at RTS angles.

**Check:** compare against reference photos of damaged residential streets. Damage must be
believable in scale (a 30 mm hit is not a 152 mm hit).

## Pillar 3 — Authentic

*Soldiers and kit behave and look like the real thing, under fictional names.*

- **Tactical posture in every frame.** Units are never idle in a line. A fireteam shows a
  bounding pattern: someone moving, someone covering from a corner (kneeling), rear security
  facing back. Overwatch is prone or kneeling behind cover.
- **Spacing:** 3-5 m between soldiers in the open, closer only at a corner or a doorway.
- **Silhouettes read at RTS height:** helmet, plate carrier, pack and weapon must be legible at
  150 m. Shape beats texture detail.
- **Muted, functional palette.** Uniform camouflage sits slightly darker than the ground. No bright
  team colours on the models. Each faction is identified by its camouflage family and a physical ID
  marking in one distinct colour (tape, bands, patches, painted symbols), as real armies do. Side
  colour for gameplay lives in the UI (outlines and icons). See `docs/design/factions.md`.
- **Fictional equipment** (ADR-0008): no real manufacturer names, markings or logos. Vehicles and kit
  are plausible analogues.

**Check:** the military-tactics reviewer (see #35) signs off staging: positions, spacing, facing
and use of cover.

## Pillar 4 — Performant

*It must hold 60 fps at tactical zoom on the gaming PC with a full battle on screen (master plan
M1.5). Looks that cannot hit this are not targets.*

- **Every look feature has a named real-time technique** (table below) and a cost line in the
  budget. Nothing in the mock-ups relies on path tracing that has no UE equivalent.
- **Scale by importance and distance**: effects, lights and unit detail drop with distance and with
  how many are on screen (presentation LOD, master plan section 4).
- **One GPU system per effect type** (Niagara Data Channels), never one actor per bullet or per
  smoke puff.
- **Lights are rationed**: MegaLights for many small lights (lamps, fires, muzzle flashes); shadowed
  lights are capped per view.

| Mock-up element | UE 5.8 technique | Cost notes |
| --- | --- | --- |
| Sky light, haze, aerial perspective | Sky Atmosphere + Exponential Height Fog (volumetric) | Volumetric fog grid resolution is the main knob |
| Global illumination | Lumen **Lite** at tactical zoom, Lumen HQ at close zoom | Lite is ~2x cheaper per Epic. Measure at M1.5 |
| Buildings and rubble | Nanite meshes, a procedural kit (PCG) | Debris as Nanite instances, not physics actors |
| Weathering, wetness, puddles | Material layers + world-aligned masks; puddles as a wetness parameter | Global wetness parameter driven by weather |
| Craters, scorch | Deferred decals + small Nanite ejecta set | Decal count capped |
| Smoke columns | Niagara six-way-lit flipbooks (heterogeneous volumes for hero columns only) | Overdraw is the risk. Cap screen coverage |
| Fire | Niagara flipbook + MegaLights point light | Lights culled by importance |
| Street lamps at night | MegaLights, no per-lamp shadow at tactical zoom | |
| Trees and shrubs | Nanite foliage (5.8) or impostors past ~300 m | Evaluate Nanite foliage at M1.5 |
| Soldiers | ISM + vertex animation far, pooled skeletal near | Per master plan presentation LOD |

## Performance budget (targets, to be measured at M1.5)

Target: **60 fps (16.6 ms)** at tactical zoom, 1440p with upscaling (TSR/DLSS), on the gaming PC,
with the M1.5 load (2,000 soldiers, 300 vehicles, smoke, rain at night). These are **planning
targets, not measurements**. M1.5 replaces them with Unreal Insights numbers.

| GPU pass | Budget (ms) |
| --- | --- |
| Nanite geometry + base pass | 3.5 |
| Shadows (Virtual Shadow Maps) | 2.5 |
| Lumen Lite GI + reflections | 4.0 |
| Volumetric fog, smoke, translucency | 2.0 |
| Units (instanced + skeletal pool) and VFX | 2.0 |
| Post-processing, upscaling, UI | 1.0 |
| **Headroom** | 1.6 |

| CPU (game thread) | Budget (ms) |
| --- | --- |
| Sim tick (10-20 Hz, amortised per frame) | 4.0 |
| Presentation sync (sim state to instances) | 2.0 |
| Everything else (input, UI, audio, streaming) | 4.0 |

**Rule:** a look feature that blows its line must either get cheaper or come with a written
trade-off for the PO. It does not silently eat the headroom.

---

## Mood options (pick one as the slice target; the rest become weather/time variants)

All five use the same street, units and damage. Renders: `build/lookdev/<mood>_<shot>.png`, two
shots each: **RTS** (150 m, 48 deg pitch) and **close** (19 m behind the lead fireteam).

| Mood | Light | Feel | Gameplay readability |
| --- | --- | --- | --- |
| **Overcast** | Soft diffuse sky, light haze, damp | Neutral, documentary, the "default war" look | Best: even light, no hard shadows hiding units |
| **Golden** | Low sun (9 deg) through haze, long shadows | Cinematic, warm, hopeful-before-the-storm | Good. Long shadows can hide units, so they need UI help |
| **Dusk + fire** | Red sunset sky, fires and smoke dominant | Dramatic, the aftermath | Medium: dark areas and bright fires fight each other |
| **Rain** | Heavy grey sky, wet reflective surfaces, dense haze | Bleak, cold, gritty | Medium: haze cuts long-range reading |
| **Night** | Moonlight, sodium lamps, lit windows, flare | Tense, intimate | Lowest: needs thermal/NV view modes (master plan) |

Claude's recommendation: **overcast as the slice target**. It is the best read for gameplay and
the hardest to make look good, so if it works the others are variations. Night and rain become the
showcase moods for the M1.5 spectacle test.

---

## What the mock-ups do not show (known gaps)

- **Soldiers can't be seen in the RTS views.** At 150 m the placeholders fail this bible's own
  "silhouette legible at 150 m" rule. Real silhouettes plus UI outlines/icons must solve it, and the
  M1.5 test should check it.
- **Soldiers are placeholders** (posed primitives). Real targets: scanned or high-quality free
  soldier models (#36 follow-up, licensing via the IP reviewer).
- **Vehicles are boxes.** No CC0 car models were in the free set used. Fine at RTS height, poor in
  the close shot.
- **No combat in progress:** no tracers, muzzle flashes, dust or suppression effects yet.
- **No terrain relief:** the extract is flat until elevation (GUGiK NMT) lands in terrain part 3.
- **Render method:** CPU path tracing. The home server's GPU faults on volume rendering (see
  STATUS), so these renders say nothing about real-time cost. That is the job of M1.5.
