# Master Plan — Contention

*Version 0.3 — 8 December 2026 (art strategy and budget changed by ADR-0012; v0.2 was 5 December). Product owner: Luke. Development: Claude (AI), with research by 7 spike agents.*
*Detailed research lives in `docs/research/01–07`. This document is the summary and the decisions.*

---

## 1. The verdict

The game you described can be built by one person working with Claude, provided we stage it. Every individual system already exists in a shipped game: Company of Heroes squads and cover, WARNO/Broken Arrow logistics and armour, Supreme Commander zoom, Total War scale. The plan below is built so that:

1. **Something playable exists within weeks**, and every milestone ends in a build you can play.
2. **The hardest risks get tested early.** The first big test is drawing 2,000 soldiers on screen at once, followed by thousands of tracers and lots of smoke. These are prototyped before any content is bought in bulk.
3. **No decision locks us in.** The game rules live in our own engine-independent code. Unreal only draws the result.
4. **Running costs stay at about £0–3 a month.**

Realistic expectation: **9–15 months part-time to a vertical slice**, meaning one photoreal map, two factions and about 10 unit types, played against an AI opponent. A full game is a multi-year project. That is normal, and the slice tells us early whether the game is fun.

---

## 2. Vision and pillars

**Pitch:** a modern combined-arms RTS on real-world terrain. Zoom from a map-table view of the whole battle down to a squad vaulting a hedgerow under tracer fire.

**Pillars, used to judge every feature:**
1. **Believable combat.** Cover, suppression, line of sight, armour facing, artillery and smoke matter tactically, not just visually.
2. **Living terrain.** Real places with hills, valleys, hedgerows, woods, villages and towns that change how you fight.
3. **Scale with clarity.** Big battles that you can still read: NATO symbols when zoomed out, full detail when zoomed in.
4. **Logistics as strategy.** Supply lines are worth defending and worth cutting, without hauling crates by hand.
5. **Contrast.** Intense firefights in one sector, and quiet stealth, snipers and recon in another.

**Not in v1 (deliberately):**
- multiplayer
- the campaign map (ADR-0011: a Total War-style campaign layer above the battle maps, built after the M5 slice)
- terrain you can deform as the game plays
- fixed-wing aircraft flown on the map
- drones and electronic warfare
- physics-driven vehicles
- naval units

The architecture leaves room for each of these later.

---

## 3. Key decisions

Each becomes an Architecture Decision Record (ADR) in `docs/architecture/adr/`.

| # | Decision | Why | Lock-in hedge |
|---|---|---|---|
| ADR-0001 | **Unreal Engine 5.8, C++ only, minimal Blueprints** | Best photoreal toolset (Lumen, Nanite, MegaLights, volumetric clouds and fog, Niagara, World Partition, procedural foliage tools, large-world support). Free until $1M gross, then 5%. Code is plain text, which Claude can write and review. UE 5.8 also ships an experimental plugin that lets an AI drive the editor. | Game rules are not in Unreal (see ADR-0002). Note: Epic says 5.8 is the **last planned major UE5 release** before UE6, so we stay on 5.8.x and plan one migration to UE6 once it matures. Thin adapter code keeps that migration small. |
| ADR-0002 | **Separate simulation core (`simcore`)**: plain C++20 library with no Unreal code, fixed tick (10–20 Hz), data-oriented, command-driven, seeded random numbers, state checksum | Claude can build and test it in the cloud without a GPU or editor. It allows replays, AI-vs-AI soak tests, and lockstep multiplayer later. Thousands of units are cheap here. | The core could be wrapped for Unity or Godot if we ever had to switch engines. |
| ADR-0003 | **Single-player first, determinism-ready** | Lockstep multiplayer is where RTS projects stall (Age of Empires' biggest headache was desync bugs). We adopt the cheap rules now: every action is a recorded command, one seeded random generator, a fixed processing order, and a hidden number type. We defer the expensive part (fixed-point maths) until we decide on multiplayer. | Multiplayer stays possible. |
| ADR-0004 | **Bounded battle maps from real GIS data**: 8×8 km first, designed so 16–32 km works later | Every shipped game in the genre uses bounded maps. The real limit for a solo developer is content cost, not engine precision. Real data (UK 1 m LiDAR, OpenStreetMap, ESA land cover) gives believable terrain almost for free, through a Python pipeline that suits your skills. | A campaign or continent layer is a separate scene added later. |
| ADR-0005 | **Gameplay and visuals are separate layers** | The rules decide hits, line of sight, smoke and weather effects, and Unreal only displays them. We never trace rays against particles or rendered meshes for gameplay. | Simple, deterministic and testable. |
| ADR-0006 | **Two storage tiers**: text in a public GitHub repo (no LFS), binary assets in Perforce's free tier on the home server, with backup to an external drive plus Backblaze B2 | Public repos get unlimited free Actions minutes. The cost trap is large-file storage (LFS) past the free 10 GiB (verified on GitHub's billing docs). Perforce is the industry standard for game assets and free for up to 5 users and 20 workspaces (verified). | Standard tools, easy to move. |
| ADR-0007 | **Data-driven balance**: unit, weapon and armour stats live in CSV/JSON in git, checked against a schema in CI and imported into Unreal | Your home turf. Balance in spreadsheets, versioned and diffable. Renaming units is a data change. | Engine-independent. |
| ADR-0008 | **Fictionalised factions and equipment**: analogues of the USA, Europe, Russia and Asia with invented names (e.g. Atlantic Compact, Northern Federation; "M7 Ardent" MBT); no real trademarks or logos | The lowest-risk approach, and freedom for lore. Not legal advice; get a clearance review before launch. | Names live in data and can be swapped in minutes. |
| ADR-0009 | **Public GitHub repo**, MIT licence for code | Free unlimited CI on Linux and Windows. Nothing secret at this stage. | Self-hosted runner locked to pushes on `main`; no assets in git. |

---

## 4. Architecture at a glance

```
            ┌────────────────────── Your PC (Windows, strong GPU) ──────────────────────┐
            │                                                                            │
 GIS data ─►│  tools/terrain (Python+GDAL) ─► heightmaps, masks, OSM points, GameplayMap │
            │                                      │                     │               │
            │                                      ▼                     ▼               │
            │   Unreal Engine 5.8  (PRESENTATION)                 simcore (RULES, C++)   │
            │   ├─ Landscape + PCG forests/fields/towns            ├─ world state (SoA)  │
            │   ├─ Mass/ISM + vertex-anim soldiers (far)           ├─ orders & squads    │
            │   ├─ pooled skeletal soldiers (near)  ◄── snapshots ─┤  pathfinding, LOS   │
            │   ├─ Niagara tracers/smoke/explosions ◄── events ────┤  combat, morale     │
            │   ├─ Sky Atmosphere + weather, Lumen                ├─ supply graph       │
            │   ├─ MetaSounds audio                               ├─ AI (squad/command) │
            │   └─ Camera, UI, NATO-symbol strategic view ─ cmds ─►└─ replay & checksum  │
            │                                                                            │
            └────────────────────────────────────────────────────────────────────────────┘
   GitHub (public, free): code, docs, data, CI      Perforce (local, free): art/content
```

- **Simulation tick:** 10–20 Hz. Unreal smooths movement between ticks at 60+ fps.
- **Unit representation by distance** (the real performance bottleneck is drawing and animating soldiers, not the rules):
  - about 100–200 fully animated soldiers near the camera
  - cheaper instanced soldiers with animation baked into textures at mid range
  - impostors, then NATO symbols, at strategic zoom
- **Strategic zoom:** a smooth camera from soldier level to a "map table" view of the whole battle map. The campaign map comes later as a separate scene (ADR-0011): armies move and recruit there, and battles are fought on the battle maps with only the forces that entered, plus off-map support from nearby regions.

---

## 5. Systems: what we build, and how

| System | Approach (summary) | Research |
|---|---|---|
| **Terrain & world** | EA LiDAR 1 m (or Copernicus 30 m outside the UK), ESA WorldCover and OSM, processed in Python/GDAL into Unreal Landscape. Unreal's procedural tools (PCG) place forests, crops, hedgerows and buildings. A separate gameplay grid of about 2 m cells holds height, terrain class, movement cost, cover and concealment. | 02 |
| **Towns** | OSM building footprints are matched to 20–40 modular, garrisonable building prefabs. Damage swaps between intact, damaged and ruined models; physics destruction is cosmetic only. | 02 |
| **Squads & formations** | The squad is what the player commands. The leader plans the path and followers hold formation slots, as in Company of Heroes. Formation shape adapts to terrain: wedge in the open, column on roads. | 03 |
| **Cover, suppression, morale** | Directional cover points (heavy, light, negative). Suppression thresholds (suppressed, then pinned). A slower morale meter, like WARNO's, leading to a rout. | 03 |
| **Pathfinding** | The simulation owns the grid. Hierarchical A* for long routes, flow fields for big group moves, ORCA avoidance between infantry, and turn-radius-aware paths for vehicles. | 03, 05 |
| **Perception & stealth** | Line of sight on the grid. Detection builds up over time and is reduced by forest, smoke and night. Sound travels as events through chokepoints. Awareness states support snipers and quiet takedowns. | 03 |
| **Combat resolution** | Shots are decided by hit-chance tables in the simulation. Tracers and ricochets are cosmetic and spawned to match the result. | 03, 04 |
| **Vehicles & armour** | Kinematic movement, not physics. Unreal adds hull tilt, suspension and tracks visually. Armour by facing, kinetic vs HEAT penetration, plus a light critical-hit table (mobility, firepower, crew, ammo cook-off). | 05 |
| **Helicopters** | Altitude bands (landed, nap-of-the-earth, low, high). Troop insertion with landing-zone checks, fast-rope, and a forward helicopter rearm point (FARP). | 05 |
| **Artillery** | A single fire-mission object that needs a spotter, with aim time, flight time and a spread pattern. Counter-battery exposure rewards shoot-and-scoot. Smoke rounds. | 05 |
| **Engineers** | Players place a building outline, then engineers build it using delivered supply: sandbags, trenches, wire, mines, bridges and forward bases. Placement snaps to a grid with slope checks. | 05 |
| **Logistics** | A supply flow network (sources, depots and forward bases, units) with automated convoys and a supply overlay map. Cutting the network's weak links is a strategy, for the player and the AI. | 05 |
| **Enemy AI** | Soldiers run simple state machines, squads choose actions by score (utility AI), and platoons follow plan templates. The commander uses influence maps and data-driven strategies, like Halo Wars 2. It does not cheat. | 03 |
| **VFX** | Niagara with Data Channels, meaning one GPU system per effect type and never one object per bullet. Decals for craters. Flipbook smoke with six-way lighting. Effects scale by importance and distance. | 04 |
| **Weather & light** | A self-built sky and weather system on Unreal's Sky Atmosphere, volumetric clouds and fog (ADR-0012), fully dynamic lighting with Lumen and MegaLights. Weather changes visibility and mobility in the simulation. Thermal and night-vision view modes. | 04 |
| **Audio** | Unreal's built-in audio (MetaSounds) first, with Wwise as the upgrade path. Gunfire is delayed by distance, with crack and thump layers and volley grouping. | 04 |

---

## 6. Art and content strategy

Decided by the PO on 8 December 2026 (ADR-0012, which replaces the "buy packs" strategy of v0.2):

- **No spend on assets. Everything is self-built**, models included: buildings, props, soldiers, vehicles, effects textures and sounds come from this project's own scripts and tools (Blender by script, then Unreal).
- **Allowed inputs:** CC0 surface scans (ambientCG, Poly Haven) as material inputs, the CC0 MPFB body under a self-made uniform and gear, and CMU motion capture (ADR-0010). No bought packs and no shelf models.
- **Method:** high-poly source, low-poly, baked maps, layered materials with wear and dirt. Assembled primitives are a blocking-out stage only.
- **Depth before breadth:** one street, one building family, one soldier and one vehicle reach the visual target (`docs/art/visual-target.md`, #462) before any roster-wide or map-wide pass.
- **Acceptance:** a visual piece of work is done when the PO has looked at in-engine shots beside the reference and accepted them.
- **Style guide** from day one: real-world centimetre scale, texel density, a shared master material and post-processing, a side-by-side test scene, and a register of licences for every input.

---

## 7. Tooling, repo and costs

**Two machines, two roles:**

| Machine | Role |
|---|---|
| **Home server** (lots of CPU, RAM and disk; RTX 2080 Ti; VS Code; always on) | **Perforce server** (asset depot). **Self-hosted CI runner**: compiles Unreal, builds packaged game versions, runs automated tests and overnight AI-vs-AI soak tests of the simulation core. **Shared Unreal cache (DDC)** so your gaming PC doesn't recompile shaders. **Terrain pipeline** (GDAL jobs are CPU and disk heavy). **Backup hub** (nightly snapshot to an external drive, then Backblaze B2). Development in VS Code. The 2080 Ti can run the editor for content work at lower settings. |
| **Gaming PC** (strong GPU) | Playtesting at full quality, performance measurements (the M1.5 spike), lighting, effects and material tuning in the editor. It pulls builds from the server. |

- **GitHub (public, free):** `contention` repo under `github.com/Luke-Bradford` holding `simcore/`, `Source/` (Unreal adapters), `data/`, `docs/`, `tools/` and `.github/`. No LFS. A £0 spending limit on every GitHub product that charges by usage.
- **Perforce free tier on the home server:** the `Content/` folder (Unreal assets and marketplace packs). Both machines are Perforce workspaces, well inside the 20-workspace limit.
- **CI:** the simulation core and data checks run on Linux in GitHub's free minutes. Unreal builds and tests run on the free self-hosted runner on the home server. Each successful build is dropped to a shared folder so the gaming PC can play it.
- **Project memory:** `CLAUDE.md` (conventions), `STATUS.md` (where we are, updated each session), ADRs and the backlog. This is how each new Claude session picks up the work.
- **Backlog:** GitHub Issues and a Project board, with labels including `ai-ready` / `needs-editor`, issue forms, and a pull-request template with a playtest checklist.

| Item | Cost |
|---|---|
| GitHub, Perforce, Unreal (under $1M) | £0 |
| Backblaze B2 offsite backup | ~£0–2/month |
| Steam Direct fee (at release) | $100 one-off, recouped after $1,000 of revenue |

---

## 8. Roadmap

Each milestone ends in a playable build and a short playtest by you. Durations assume part-time effort from you, with Claude writing most of the code.

| Milestone | Contents | Exit test | Rough duration |
|---|---|---|---|
| **M0 — Foundations** | Install Unreal 5.8 and Perforce. Create repo, CLAUDE.md, ADRs 0001–0008, CI. Simulation core skeleton (tick, commands, seeded random numbers, checksum, replay), with Unreal drawing capsules. | `simcli` runs a scenario headless, and the same scenario plays in Unreal. | 2–4 weeks |
| **M1 — Box Battle** | Grey-box squads and vehicles: drag-select, move orders, the grid and pathfinding, formation movement, basic shooting with stats from CSV. RTS camera with zoom. | Fight a small grey-box battle on a flat map. | 4–6 weeks |
| **M1.5 — Scale & spectacle spike** | **Risk tests:** 2,000 soldiers (instanced soldiers with baked animation) plus 300 vehicles; 1,000–5,000 shooters producing tracers; smoke; rain at night. Measure on your GPU. | 60 fps at tactical zoom, or a clear plan to get there. | 3–4 weeks |
| **M2 — Real terrain** | Python pipeline turns an 8×8 km generic Eastern European area (fictional "Krasnevo Valley": farmland, forest belts, villages, river, small town, from open elevation and land-cover data, renamed) into a Landscape plus PCG forests, hedgerows and fields, plus the gameplay grid. Debug overlays for line of sight and cover. | Line of sight through tree lines and village gaps matches what you see, and the map regenerates in under 30 minutes. | 4–6 weeks |
| **M3 — Combat core** | Line of sight, fog of war and spotting; cover, suppression and morale; armour facing and penetration; squad AI (seek cover, return fire, flank, retreat); smoke blocks sight; cosmetic tracers and impacts. | A firefight that "feels like CoH" to you. | 8–10 weeks |
| **M4 — Combined arms** | Supply v1 (ammo and fuel, trucks, a forward base); engineers; artillery with spotters; stealth and snipers; transport helicopters. | A full skirmish loop against a scripted enemy. | 8–12 weeks |
| **M5 — Vertical slice** | Self-built art (ADR-0012) for 2 factions × ~10 units, weather and time of day, audio, enemy commander AI v1, UI, strategic zoom with NATO symbols. | **Go/no-go playtest.** Is it fun? Show a few friends. | 10–14 weeks |
| **M6+ — Expansion** | Supply graph v2 (convoys, interdiction), attack helicopters, fixed-wing call-ins, air defence, drones and electronic warfare, more maps (Fulda Gap), campaign layer, multiplayer decision (lockstep), Steam Early Access. | Prioritised after the slice. | Ongoing |

**Total to vertical slice: about 9–15 months part-time.** Content cost and polish are the variables, not code volume.

---

## 9. How we work together

**Roles**
- **You (product owner):** vision, priorities, accepting work (including the look), playtesting, and work only the editor can do: importing content, tuning materials and effects, lighting. You also run the builds on your PC.
- **Claude (development team):** turns your requests into issues, writes code, tests and data tools, opens pull requests, keeps docs, ADRs and STATUS.md current, and runs research spikes when a question comes up.

**Loop for each feature**
1. You describe what you want in plain language, e.g. "squads should hug walls when they're suppressed".
2. Claude writes an issue with acceptance criteria and labels it `ai-ready` or `needs-editor`.
3. Claude implements it with tests and opens a pull request that includes "how to verify" steps.
4. The home server builds it automatically. You play it on the gaming PC, then send back notes, screenshots and logs (`collect_logs.ps1`).
5. Merge, and STATUS.md is updated.

**Weekly rhythm:** a short planning chat (top 3–5 issues), then a playtest note in `docs/playtests/`.

**Limits to know:** Claude can't see the game running, and can't edit binary Unreal assets (Blueprints, materials, maps) directly. Hence C++ first, data in CSV/JSON, assets set up by script where possible, and your screenshots as the feedback loop. Unreal 5.8's experimental AI-editor plugin may later let Claude drive the editor while you have it open.

---

## 10. Budget

**Assets: £0** (ADR-0012). The v0.2 plan budgeted $1,400–4,500 of bought packs for the slice and more for the full game; the PO has decided against buying assets.

| Item | Cost |
| --- | --- |
| Assets and art tools (Blender, CC0 inputs) | £0 |
| Running costs (offsite backup) | ~£0–3/month |
| Steam Direct fee, legal naming review | at release only |

The cost of this choice is time: each asset takes longer to reach the target, so the slice shows fewer finished assets.

---

## 11. Top risks

| Risk | Mitigation |
|---|---|
| Drawing and animating thousands of soldiers kills performance | Representation tiers; scale spike at M1.5 before content is built in bulk |
| Too many visual effects (smoke filling the screen, thousands of tracers) | One GPU system per effect type, importance-based scaling, the M1.5 stress map |
| Squad AI "looks dumb" | Debug overlays, CoH-proven movement patterns, frequent playtests |
| Gameplay and visual layers drift apart (you see a gap, the game says blocked) | One shared pipeline builds both, plus a debug overlay check |
| Scope creep (air, drones, campaign early) | Pillars and non-goals; nothing past M5 until the slice is fun |
| Learning Unreal as a beginner | C++-first, scripted setup; Claude writes step-by-step guides for editor tasks |
| UE5 to UE6 migration | Stay on 5.8.x; the simulation core is engine-independent and adapters are thin |
| Art misses the target | Depth before breadth, a reference-compare loop, the PO accepts each look proof (ADR-0012) |
| Mismatched art | One pipeline and master material, a style guide, a test scene |
| Trademarks | Fictional names only, a banned-word check in data CI, names in data, legal review before launch |
| Retrofitting determinism for multiplayer | Determinism rules from day one, checksums in CI |
| Solo motivation and time | Playable output every few weeks; a small, visible STATUS.md |

---

## 12. Decisions made (5 Dec 2026)

1. **Name:** Contention. Repo: `github.com/Luke-Bradford/contention`.
2. **Repo:** public (ADR-0009), with the safeguards listed there.
3. **Setting:** fictionalised, 2030–2035. Six invented alliances from the PO's faction guide (ADC, EDP, PSA, SCU, DSA, IOF; `data/factions.json`, `docs/design/factions.md`). The first theatre is the fictional Eastern European republic of Valdoria.
4. **First map:** generic Eastern European, 8×8 km (fictional "Krasnevo Valley"). The source terrain is picked in M2 from open data, avoiding active conflict zones.
5. **Slice size:** 800 soldiers and 80 vehicles, with the engine proven to 2,000 and 300.
6. **Home server:** Windows. It runs the Perforce server, the self-hosted Unreal build runner, the shared cache and backups.

## 13. Research index

| # | Spike | File |
|---|---|---|
| 01 | Engine and rendering | `research/01-engine-and-rendering.md` |
| 02 | Terrain and world | `research/02-terrain-and-world.md` |
| 03 | Unit AI and simulation at scale | `research/03-unit-ai-and-simulation.md` |
| 04 | Combat VFX, weather, audio | `research/04-combat-vfx-weather-audio.md` |
| 05 | Vehicles, air, artillery, engineers, logistics | `research/05-vehicles-air-logistics.md` |
| 06 | Assets, animation, licensing | `research/06-assets-animation-licensing.md` |
| 07 | Tooling, repo, workflow, costs | `research/07-tooling-and-workflow.md` |

Spike reports mark verified facts vs estimates and list their sources. Figures that change (prices, versions) were checked in November and December 2026 and should be re-checked before purchases.
