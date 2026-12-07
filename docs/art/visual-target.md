# Visual target: modern, photoreal, scan-based (#39)

*PO direction, 2026-12-06. This replaces the "Blender mock-ups" target in `look-bible.md` (those renders are
v0 and were judged not realistic enough). The pillars, budget and mood table in the bible still apply.*

## The bar in one sentence
**Company of Heroes' density of detail at the RTS camera, as a game made 20 years later might show it, in a
modern setting, with photogrammetry-grade materials.** CoH is a reference for *how much detail*, not
something to copy: no copied layouts, units, UI or art (see the project's originality rule, ADR-0008).

What that means in practice:
- **Buildings are real buildings.** Facades are modelled, not drawn on boxes: window reveals and frames,
  balconies, drainpipes, plaster over brick, shopfronts, roofs with tiles, gutters and chimneys. Interiors
  can be seen through breaches and windows. Damage cuts through the wall's layers.
- **Soldiers read as people at 150 m.** Helmet, plate carrier, pouches, pack, a rifle held in a real pose,
  and an individual stance. Up close, at close zoom, they are character-quality models with fabric, straps
  and wear.
- **Streets are full.** Kerbs, drains, signs (blank or fictional text), parked and wrecked cars, bins,
  fences, wires, trees with real canopies, verges and weeds in cracks. Rubble is scanned debris, not
  procedural cubes.
- **Ground is scanned material.** Megascans asphalt, mud, gravel and grass blended by mask, with decals
  for tyre tracks, scorch and debris.

## Realism reference (2026-12-07)
The PO shared an AI-painted concept of a ruined Eastern-European town under attack, seen from an oblique RTS
camera. It shows the **level of grit and realism** wanted: weathered panel blocks, collapsed roofs, rubble,
burnt cars, smoke columns and fire glow, wet asphalt, an overcast grade, and small blue unit markers over
readable squads. It is **not a spec**. Its HUD, resources and objectives were never discussed and are not
decided. Everything is built in-house from free sources (ADR-0010 addendum), so "Megascans" below means
"scan-grade CC0 or self-made".

## Shot list (the "artist impression" set)
Each shot is a screenshot taken in UE 5.8 at 1440p from the gameplay cameras. No paint-overs: the target
is something the engine can actually draw.

| # | Shot | Camera | Must show |
| --- | --- | --- | --- |
| 1 | Street fight, overcast | RTS, ~45-50 deg pitch, 120-150 m | Two fireteams bounding, a breached corner house, a burnt car, smoke drifting, readable soldiers |
| 2 | Corner, close zoom | 4-6 m up, behind the lead fireteam | Character-quality soldiers, wall layers at the breach, rubble, wet asphalt |
| 3 | Apartment block | RTS, oblique | A 5-storey panel block with balconies, a dish-covered facade and a courtyard with parked cars |
| 4 | Edge of town | RTS, wide | A garden plot pattern, fences, a treeline and a field, plus haze depth |
| 5 | Night variant of 1 | as 1 | Sodium lamps, a flare, lit windows, a fire lighting the street |

## How to get there
1. Free Megascans from Fab (ADR-0009 addendum) for surfaces, debris, props and foliage.
2. A modular building kit in UE (PCG), scripted from the terrain extract. Footprints and heights come from
   the OSM layers, and facades are assembled from kit pieces so nothing is a box.
3. Soldiers: the licence for scanned or character assets is still to be checked (MetaHuman / Fab
   characters). Until that is done, use the best placeholder that has a clear licence.
4. Lighting: Lumen + Sky Atmosphere + volumetric fog, using the light levels measured in the bible.

## Done when
The PO looks at shots 1 and 2 and says "that's the game".
