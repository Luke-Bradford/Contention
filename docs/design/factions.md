# Factions (v2, #43)

*Six fictional alliances (ADR-0008) from the PO's faction concept guide: a near-future conflict, 2030–2035,
grounded in contemporary military technology and commanded through a live UAV-style battlefield view.
These are gameplay archetypes inspired by regional equipment, military heritage and industry, not
assessments of real militaries. Names, palettes and markings live in `data/factions.json` and can change
without code. The look follows `docs/art/visual-target.md`. Equipment is mass-produced, functional,
weathered and believable: no powered armour, lasers, glowing surfaces or exaggerated proportions.*

**v1 → v2 (2026-12-07).** Atlantic Compact → **ADC** (absorbs Continental's engineers and breaching);
Northern Federation → **EDP**; Meridian Concord → **PSA**; **SCU**, **DSA** and **IOF** are new.
Valdorian Defence Forces and Sable Line Security are no longer playable; they stay in the setting as the
home nation's territorial defence and a contractor force (`setting.non_playable`).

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

| Faction | Inspiration | Identity and playstyle | Camo / look | ID marking |
| --- | --- | --- | --- | --- |
| **Atlantic Defence Coalition (ADC)** | Western transatlantic heritage | Precision and technology: few, expensive, deadly; see first, strike first, breach with engineers | *Tidewater* five-colour multi-terrain; coyote plate carriers, high-cut helmets with NVG mounts | Blue IR-reflective square patch |
| **Eurasian Defence Pact (EDP)** | Eastern Eurasian, Soviet-heritage industry | Heavy armour and firepower: massed artillery and tanks, jamming, accepts losses | *Taiga* small grey-green digital; heavy vests with collars; slat-caged vehicles | Red tape bands, red hull stripes |
| **Pacific Strategic Alliance (PSA)** | East Asian high-volume industry | Automation, mobility, numbers: drones everywhere, fast wheeled units, rockets on what drones find | *Lattice* blue-green angular digital; light vests, bullpup rifles, drone packs | Yellow helmet and arm band |
| **Southern Continental Union (SCU)** | South American and African heritage, mixed-source kit | Adaptability and mobile warfare: long wheeled raids, flanking, improvised and captured kit | *Veld* four-colour woodland; chest rigs, covered full-cut helmets, sun-faded wheeled vehicles with stowage | Orange tape, orange vehicle triangles |
| **Desert Sovereignty Alliance (DSA)** | Middle Eastern and North African heritage | Rapid deployment and asymmetry: arrive fast, ambush with missiles and drones, disperse | *Dunefall* sand dot pattern; tan carriers, shemaghs, armed pickups with roll cages | White arm and helmet bands, white chevrons |
| **Indian Ocean Federation (IOF)** | South Asian heritage, large domestic industry | Versatile combined arms: infantry, armour, artillery and air defence in balance | *Monsoon* olive-brown-sand brushstroke; carriers with collars, radio-heavy leaders | Cyan chevron tape, cyan hull bands |

## Core roster (every faction, per the concept guide)
Infantry: **rifle, heavy (MG/AT), reconnaissance, support (mortar/engineer)**. Vehicles: **light tactical
vehicle, APC, IFV, MBT, mobile artillery, air defence, recon UAV, logistics truck**. Same roles everywhere so
balance stays readable; each faction differs in silhouette, kit, paint and 2–3 signature units. Stats come in
the roster pass (`data/units.csv` holds placeholders only).

## Signature units (first pass)
- **ADC:** air-assault rifle squad (helicopter-inserted), precision-guided mortar, combat engineer section
  (breaching, bridging, mines).
- **EDP:** EW jamming truck (disables drones and comms in a radius), heavy MBT with slat armour, multiple
  rocket launcher.
- **PSA:** drone recon team (reveals the map), loitering-munition launcher, wheeled assault gun.
- **SCU:** long-range wheeled recon raid group, wheeled tank destroyer, technical with an autocannon.
- **DSA:** rapid-deployment ATGM team (fast in, fast out), armed pickup swarm, shoulder-fired air defence team.
- **IOF:** mechanised combined-arms company HQ (buffs nearby mixed units), tracked self-propelled howitzer,
  short-range air defence vehicle.

## Vehicle families (shared silhouettes, faction-specific details)
Main battle tank, tracked IFV, wheeled APC (8x8), utility 4x4, logistics truck, self-propelled
artillery or rocket launcher, air defence vehicle, recon UAV, attack or utility helicopter, plus civilian
vehicles pressed into service (pickups, SUVs, minibuses) for SCU, DSA and the non-playable forces. Faction
variants differ in turret and hull details, paint, markings, add-on armour (slat, ERA blocks, cope cages)
and stowage. One base mesh per family keeps the work bounded.

## Pipeline (see ADR-0010)
1. **Bodies:** realistic human base meshes and rigs; variation in face, build and skin.
2. **Gear:** modular hard-surface meshes (helmets, vests, pouches, packs, weapons) per faction,
   attached to the shared skeleton.
3. **Camouflage:** generated tileable patterns per faction from `art.palette` (noise for organic,
   Voronoi or grid quantisation for digital, dots for Dunefall). One master material with wear, dirt
   and wetness; each faction is a material instance driven by data.
4. **Vehicles:** one scripted base mesh per family, then faction details and paint.
5. **Distance tiers:** full skeletal mesh close up, simplified LODs mid-range, instanced vertex
   animation far away (2,000 soldiers on screen).
