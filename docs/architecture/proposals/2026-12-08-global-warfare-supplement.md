# Persistent Global Warfare RTS — UE5 Design Bible

**Status:** Proposed design supplement for integration into the existing project bible  
**Setting:** 2030–2035  
**Engine:** Unreal Engine 5  
**Genre:** Grand strategy / operational warfare / real-time strategy

## Integration instructions for Claude

Review this document against the existing project bible, codebase and architectural decision records (ADRs). Preserve existing approved decisions unless explicitly superseded by the project owner. Identify conflicts, missing dependencies and technical risks before implementation. Treat proposed technologies, budgets, faction names and development order as candidates, not approved requirements. Do not rewrite working systems solely to match this document.

The original Claude bible was not available for inspection when this supplement was written. No engine benchmarks or codebase inspection have been performed. The UE5 version, target hardware and deployment model remain unconfirmed here.

## 1. Product vision

A persistent global conflict navigable continuously from an interactive globe down to realistic UAV-style tactical combat. The player can manage territory, infrastructure, production and logistics at planetary scale, then descend to command formations, squads and vehicles in the same world.

**One world. One timeline. One authoritative simulation. Multiple levels of representation.**

The camera must not determine whether a unit exists or whether a region progresses. Territorial changes, orders, casualties, supplies, construction and destruction persist when the player looks elsewhere. Detailed rendering and simulation can be selectively activated; global real-time physics is not a requirement.

The player should be able to delegate lower-level decisions. The game is not intended to require simultaneous micromanagement of every squad. There is no separate first-person or close-observation gameplay mode.

## 2. Command scales

| Scale | Camera / representation | Player responsibilities |
|---|---|---|
| Global | Orbital globe, territorial overlays and formation symbols | Territory, diplomacy, economy, research, construction, industry, international logistics |
| Theatre | Regional geography and infrastructure | Bases, supply networks, major formations, regional objectives and deployments |
| Operational | Local geography, settlements, roads and formation markers | Companies, platoons, movement, reinforcement, local objectives and delegated orders |
| Tactical | Detailed 3D terrain, buildings, squads and vehicles | Direct RTS control, building occupancy and local engagements |

These are continuous zoom ranges, not separate game modes. Transitions and thresholds should be configurable and driven by viewport scale, visibility and performance rather than arbitrary fixed altitude bands. Closer inspection is part of tactical command, not a fifth mode.

## 3. Camera and interaction

- Continuous cursor-centred zoom between orbital and tactical views.
- Free yaw, adjustable pitch, horizontal movement and smooth camera transitions.
- Perspective tactical projection; avoid a fixed isometric angle.
- Preserve geographical focus and selection through representation changes.
- Context-sensitive controls, overlays and unit selection at each scale.
- Use a UAV-inspired presentation without requiring the camera to behave like a physical drone.
- Avoid excessive camera shake, scanlines, noise or HUD elements that reduce legibility.
- Reference tactical frame: 2560 × 1440, approximately 100 m above local ground, 45° downward pitch, true-scale units. Field of view remains to be specified and tested.

## 4. UE5 feasibility and candidate technologies

UE5 can provide the rendering, streaming and entity-processing foundations, but does not supply a turnkey planetary RTS simulation. The following are candidates to verify against the chosen engine version and platform.

| Technology | Proposed use / qualification |
|---|---|
| Large World Coordinates | Improve precision at large distances; not a complete planetary coordinate solution |
| Georeferencing | Transform global and local coordinates; establish explicit coordinate conventions |
| Cesium for Unreal (optional) | Globe and terrain streaming; assess licensing, offline requirements, data coverage and integration |
| World Partition | Stream detailed local environments; validate integration with globe/local coordinate architecture |
| HLOD | Simplified distant environment representations |
| Nanite | Static buildings, rubble and suitable environment geometry; benchmark material and platform costs |
| MassEntity | Data-oriented entity processing; evaluate suitability against custom simulation requirements |
| MassGameplay | Candidate entity representation and simulation LOD; verify feature maturity |
| StateTree | Candidate local unit behaviour and automation |
| PCG | Procedural settlements, vegetation and environment placement |
| Chaos | Bounded local destruction and transient debris |
| Niagara | Smoke, fires, dust, rain and other effects |
| Animation Budget Allocator | Bound skeletal animation workload |
| Unreal Insights | CPU, GPU, memory, streaming and simulation profiling |

High-level globe rendering, global logistics, persistent identities and UAV-style tactical scenes are plausible. Large battles, procedural global settlements and persistent destruction require substantial engineering. Fully active planetary physics and detailed combat everywhere are explicitly out of scope.

## 5. Simulation architecture

Separate authoritative state from UE5 presentation. The world simulation owns identity, position, orders, time, condition, inventory, supplies and ownership. UE actors, Mass representations, icons and meshes are views of that state, not independent sources of truth.

```mermaid
flowchart TD
    A[Authoritative world simulation] --> B[Global economy and logistics]
    A --> C[Operational formations and movement]
    A --> D[Tactical local simulation]
    A --> E[Persistence and save/load]
    B --> F[Representation and streaming adapter]
    C --> F
    D --> F
    F --> G[UE5 globe terrain actors animation UI]
```

| System | Global | Operational | Tactical |
|---|---|---|---|
| Infantry | Formation records | Squad records | Animated representations |
| Vehicles | Inventory and position | Individual or grouped records | Rendered vehicles |
| Movement | Network routes | Local paths | Detailed navigation |
| Combat | Statistical resolution | Group simulation | Local detailed engagements |
| Buildings | Infrastructure records | Footprints and condition | 3D geometry |
| Destruction | Persistent state | Structural condition | Damage meshes and local effects |
| Logistics | Supply networks | Distribution | Visible local transport where applicable |

### Required invariants

- Stable entity and formation identifiers across zoom, streaming and save/load.
- No duplicate actors or units during aggregation/disaggregation.
- No resetting orders, ammunition, health or construction when changing representation.
- A single authoritative clock and consistent resource accounting.
- Explicit handover of state between simulation detail levels.
- Camera movement must not provide an exploitable advantage through simulation switching.
- Visual fidelity and simulation fidelity are independently configurable.
- Off-screen regions can progress through lower-cost scheduled simulation rather than continuous detailed physics.

Test transition consistency before scaling content. A detailed implementation may produce different outcomes from an aggregate model; define acceptable error, transition rules and reproducible tests rather than assuming perfect equivalence.

## 6. Visual direction

### Global

Satellite intelligence platform rather than colourful board-game map. Natural globe materials, atmospheric scattering, clouds, day/night, subtle boundaries, formation symbols and optional economic, infrastructure, intelligence and supply overlays.

### Theatre and operational

Recognisable terrain, settlements, rivers, roads, railways, ports and industrial areas. Infrastructure is functional rather than decorative. Construction, ownership and destruction should be reflected at appropriate scales.

### Tactical

Photorealistic UAV-style footage of modern or plausible near-future conflict. True-scale infantry and vehicles, muted colours, grime, weathered surfaces, damaged concrete, rubble, exposed floors, smoke, fog and restrained effects. Units can occupy buildings and visible openings; no requirement for every room to be modelled.

No exaggerated unit proportions, glowing science-fiction weapons, powered armour or cartoon explosions. Tactical readability must take precedence over cinematic effects. Keep selection markers and faction overlays clean and optional where practical.

## 7. Environment and destruction

Use modular, predefined persistent damage states initially, supplemented by bounded local Chaos effects. Replace settled debris with static representations. Store damage state independently of streamed actors and preserve it across save/load.

| State | Visual representation |
|---|---|
| 0 Intact | Complete structure |
| 1 Light damage | Broken windows and damaged surfaces |
| 2 Structural damage | Missing walls and exposed interiors |
| 3 Partial collapse | Destroyed sections or floors |
| 4 Ruined | Collapsed structure and rubble |
| 5 Cleared | Removed debris or reconstruction site |

Navigation, collision and building occupancy must reflect state changes. Fully simulated collapse of every building on the planet is not required.

### Initial modular environment kit

- Five- and nine-storey panel apartment blocks; 1960s low-rise buildings; village houses.
- Shops, offices, supermarkets and garages.
- Factories, warehouses and storage tanks.
- Roads, bridges, railways and electrical infrastructure.
- Lamp posts, fences, signs, bins, bus stops and barriers.
- Civilian cars, vans, buses and abandoned variants.
- Rubble piles, damaged walls, exposed floors and craters.
- Trees, woodland, grass, rivers and agricultural land.

Each core building type requires matching intact, damaged and ruined reference views, consistent footprint and modular interfaces.

## 8. Factions and unit assets

Six proposed fictional factions. Regional inspirations are art-direction starting points, not assertions about real-world militaries. Names and gameplay identities remain subject to existing project decisions.

| Faction | Inspiration | Proposed gameplay identity | UI accent |
|---|---|---|---|
| ADC — Atlantic Defence Coalition | North America / Western Europe | Precision, coordination | #456987 |
| EDP — Eurasian Defence Pact | Russia / Eastern Eurasia | Heavy armour, firepower | #873F3A |
| PSA — Pacific Strategic Alliance | East Asia | Automation, mobility | #917343 |
| SCU — Southern Continental Union | Africa / South America | Adaptability, mobile forces | #52674A |
| DSA — Desert Sovereignty Alliance | Middle East / North Africa | Rapid deployment, asymmetric gameplay | #B4A07A |
| IOF — Indian Ocean Federation | India / South Asia | Versatility, balanced forces | #397975 |

**ADR-0008 constraint, as communicated by Claude:** fictional equipment only; no real flags, logos or vehicle names. Earlier concept sheets containing real-world identifiers are superseded in that respect. UI accent colours are not mandatory camouflage colours.

Common roster: rifle infantry, heavy infantry, reconnaissance, support/engineer/medic classes, light tactical vehicles, APCs, IFVs, tanks, artillery, air defence, reconnaissance UAVs and logistics vehicles. Additional classes should follow gameplay requirements rather than exhaustive catalogues.

### Production asset standard

- Consistent real-world scale (UE centimetres unless existing conventions differ), pivots, collision and material definitions.
- Orthographic front, side, back and top views; height or dimension scale; neutral background.
- Consistent character silhouettes, modular clothing and equipment, compatible skeletons and shared animations where practical.
- Vehicle representation and animation requirements documented independently of concept art.
- Distance-based representations, texture and animation budgets determined through actual gameplay-camera tests.
- No unnecessary facial or interior detail invisible at normal tactical zoom.
- Generated concept art is not a production mesh, accurate engineering drawing, rig or validated orthographic model.

## 9. Lighting and atmosphere

Use the same scene for comparative lighting studies: overcast daylight (default), golden hour, night with fires, rain/wet surfaces and stylised thermal observation. Thermal and low-light rendering may initially be post-process approximations, not physical sensor simulations. Effects must preserve readability and have measured performance budgets.

## 10. Visual reference deliverables

Priority order, aligned with Claude's supplied art request:

1. **True gameplay camera frame:** one full-screen ruined street at 45° downward pitch, about 100 m above ground, 1440p framing, true-scale units, no close-ups. Evaluate visibility before authoring detailed assets.
2. **Environment kit sheets:** five- and nine-storey panel blocks, 1960s low-rise buildings, village houses, shops and factory; each in intact, damaged and ruined states; separate street furniture and rubble sheet.
3. **Orthographic turnarounds:** one rifleman and one IFV per faction, front/side/back/top with consistent scale. Twelve separate reference assets; validate cross-view consistency manually.
4. **Lighting and mood boards:** same location under the five lighting/observation conditions.
5. **Continuous zoom storyboard:** the same fictional geographical location at global, theatre, operational and tactical scales, consistent geography and context-sensitive UI.

For all generated references: fictional equipment, no real flags, logos or vehicle names. Keep concept imagery clearly distinguished from engine screenshots and tested assets.

## 11. Proposed performance and validation targets

Initial reference: 1440p, 60 FPS (16.7 ms frame budget), 2 × 2 km detailed tactical test area. These are provisional targets, not measured performance. Select reference hardware, engine version, rendering settings and internal resolution before acceptance testing.

Progressive stress tests: 100, 250, 500, 1,000 and 2,000 entities. Define infantry/vehicle mix, visible counts, active simulation counts and background population separately. Record CPU/game-thread, render-thread and GPU timings, memory, simulation cost, navigation, animation and streaming latency. Track frame-time spikes during zoom transitions, not just average FPS.

Acceptance checks: persistent IDs and orders; no unit duplication; stable save/load; damage persistence; off-screen progress; clear transitions without objectionable stalls; readable true-scale tactical view.

## 12. Proposed development sequence

1. **Continuous zoom proof:** globe selection and transition to one detailed local scene, with coherent coordinates and no obvious loading screen where feasible.
2. **Persistent simulation:** stable identities, positions, ownership, orders, time and save/load.
3. **Tactical vertical slice:** two fictional factions, one damaged town, infantry, armoured vehicles, occupancy and basic RTS UI.
4. **Operational layer:** formations, delegated orders, reinforcement and simulation detail transitions.
5. **Global strategy:** production, logistics, infrastructure construction, territory and economy.
6. **Content expansion:** six factions, regional kits, weather, aircraft and naval units if supported by the existing roadmap.
7. **Scaling and optimisation:** larger populations, wider geographic coverage and improved streaming. Profiling and performance checks also occur throughout earlier phases.

### Defining first end-to-end milestone

Select a formation on the globe, follow it into a region, descend into a town, see its individual units, issue orders, zoom back out and return later to find the same world has progressed. Demonstrate identity, order and state preservation through the complete cycle.

## 13. Questions for integration review

Before changing the implementation, Claude should report:

- Which existing ADRs and systems already satisfy this proposal?
- Which requirements conflict with the current bible or implementation?
- What UE5 version, hardware and rendering targets are already agreed?
- What globe/terrain source, coordinate model and streaming strategy are implemented or planned?
- What is the authoritative simulation model, persistence format and aggregation strategy?
- Which proposed UE5 features are experimental or incompatible with the existing stack?
- What is the smallest next implementation milestone and how will it be tested?

Return a reconciliation and recommended changes before treating this supplement as an authoritative replacement bible.
