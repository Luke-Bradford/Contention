# Factions (v1, #43)

*Six fictional factions (ADR-0008). Names, palettes and markings live in `data/factions.json` and can change
without code. The look follows `docs/art/visual-target.md`: photoreal, modern, Company of Heroes-level
detail as a game 20 years later would show it.*

## Design rules
- **Different to play, not just to look at.** Each faction has a doctrine that changes how you win
  (column "Playstyle"). Shared roles (rifle squad, MG, AT, engineers, mortar, IFV, MBT, truck) exist for
  all of them, so balance stays readable, and each has 2-3 signature units.
- **Realistic identity, readable at 150 m.** Factions differ in camouflage family, uniform and gear
  silhouette, and vehicle paint. Each also wears a **physical ID marking in one distinct colour**
  (tape, bands, patches, painted symbols), as real armies do to tell friend from foe. These are the
  "faction colours" on the models. Bright team colours stay in the UI (outlines, icons, minimap).
- **Silhouette first.** At RTS height the helmet shape, vest bulk, pack and weapon length identify a
  faction before any texture does. Each faction's kit list gives one silhouette cue.
- **No real-world marks.** Camo patterns are generated (see "Pipeline"), not copied. Equipment
  analogues are by class ("western 3rd-gen MBT"), never a real design's distinctive shape or name.

## The six

| Faction | Analogue | Playstyle | Camo / look | ID marking |
| --- | --- | --- | --- | --- |
| **Atlantic Compact** | US-led western coalition | Few, expensive, deadly: precision fires, helicopters, information | *Tidewater* five-colour multi-terrain; coyote plate carriers, high-cut helmets with NVG mounts | Blue IR-reflective square patch |
| **Continental Defence League** | European alliance | All-rounder: dig in, breach, hold with IFVs and engineers | *Fernwald* three-colour dot camo on dark green; covered full-cut helmets | Cyan chevron tape |
| **Northern Federation** | Large eastern federation | Heavy hammer: massed artillery and armour, jamming, accepts losses | *Taiga* small grey-green digital; heavy vests with collars; slat-caged vehicles | Red tape bands, red hull stripes |
| **Meridian Concord** | East-Asian power bloc | Swarm and see: drones everywhere, rockets on what they find | *Lattice* blue-green angular digital; light vests, bullpup rifles, drone packs | Yellow helmet and arm band |
| **Valdorian Defence Forces** | The home nation's army and territorial defence | Home ground: cheap militia, ambushes, civilian vehicles pressed into service | Mismatched: old woodland, donated multi-terrain, civilian jackets; cope cages, hand-painted numbers | Lime-green tape, lime crosses on vehicles |
| **Sable Line Security** | Private military contractor | Contract war: tiny elite teams paid for objectives, not territory | No camo: black, charcoal, ranger green; plate carriers over softshells, caps under headsets; unmarked SUVs and technicals | White armband with a black diamond |

## Signature units (first pass; stats go in `data/units.csv` once designed)
- **Atlantic:** air-assault rifle squad (helicopter-inserted), precision-guided mortar, armed scout
  helicopter.
- **Continental:** combat engineer section (breaching, bridging, mines), tracked IFV with dismounts,
  self-propelled howitzer.
- **Northern:** EW jamming truck (disables drones and comms in a radius), heavy MBT with slat armour,
  multiple rocket launcher.
- **Meridian:** drone recon team (reveals the map), loitering-munition launcher, wheeled assault gun.
- **Valdorian:** territorial-defence militia (cheap, knows the ground, hides well), technical with an
  autocannon, ATGM ambush team.
- **Sable:** four-man contractor team (expensive, elite accuracy and morale), armoured SUV,
  quadcopter strike drone.

## Vehicle families (shared silhouettes, faction-specific details)
Main battle tank, tracked IFV, wheeled APC (8x8), utility 4x4, logistics truck, self-propelled
artillery or rocket launcher, attack or utility helicopter, plus the Valdorian and Sable civilian
vehicles (pickups, SUVs, minibuses). Faction variants differ in turret and hull details, paint,
markings, add-on armour (slat, ERA blocks, cope cages) and stowage. One base mesh per family
keeps the work bounded.

## Pipeline (see ADR-0010)
1. **Bodies:** realistic human base meshes and rigs; variation in face, build and skin.
2. **Gear:** modular hard-surface meshes (helmets, vests, pouches, packs, weapons) per faction,
   attached to the shared skeleton.
3. **Camouflage:** generated tileable patterns per faction from `art.palette` (noise for organic,
   Voronoi or grid quantisation for digital, dots for Fernwald). One master material with wear, dirt
   and wetness; each faction is a material instance driven by data.
4. **Vehicles:** one scripted base mesh per family, then faction details and paint.
5. **Distance tiers:** full skeletal mesh close up, simplified LODs mid-range, instanced vertex
   animation far away (2,000 soldiers on screen).
