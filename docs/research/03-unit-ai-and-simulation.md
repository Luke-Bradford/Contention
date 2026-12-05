# Spike 03: Unit Simulation & AI at Scale

Status: research complete (Dec 2026). Scope: simulation architecture, command hierarchy, cover/suppression/morale, pathfinding, perception and combat resolution, decision-making tech, enemy commander AI, performance budgets, build order, risks.

---

## 1. Summary & recommendation

**Headline recommendation:** Build an **engine-agnostic, data-oriented, fixed-timestep simulation core in plain C++** (a static library with no UE types), driven by commands, and treat Unreal Engine 5 as the *presentation layer* (rendering, animation, audio, input, UI, editor tooling). Units are rows in tightly packed arrays (a hand-rolled ECS or a small library such as EnTT/flecs); UE5 reads a snapshot each frame and interpolates visuals. Use Mass Entity only for *rendering/representation* of the thousands of soldiers (ISM/vertex-animated far LOD, pooled actors near camera), not as the authoritative simulation.

Why:
- **Determinism and replays later** require that the sim own its own clock, RNG and math; UE's Mass, Chaos, NavMesh and StateTree are not designed to be bit-deterministic across machines. Age of Empires-style lockstep shows the payoff (thousands of units with tiny bandwidth) and the cost (desync bugs from any tiny divergence). Keep that door open from day one, ship single-player first.
- **AI-written code** is easiest to test headless: a pure C++ sim can be unit-tested and soak-tested (thousands of AI-vs-AI battles) in CI without the editor.
- **Scale** at 2,000 soldiers + 300 vehicles is very achievable for the *simulation*; the hard budget is *rendering and animating* 2,000 skinned soldiers, which is where UE5 (Nanite, ISM + vertex-animation textures, animation sharing) helps most.

**Key technology picks**

| Area | Pick | Notes |
|---|---|---|
| Sim core | Custom C++ DOD/ECS, fixed tick (10-20 Hz logic, sub-stepped movement at 20-30 Hz) | Render interpolates. Seeded RNG owned by the sim. |
| Determinism | Design-for (command stream, seeded RNG, ordered iteration); defer fixed-point until multiplayer decision | Floats are fine single-player and for same-binary replays on one machine. |
| Hierarchy | Player -> Platoon (optional) -> Squad -> Soldier, squad is the unit of command | CoH model. |
| Squad movement | Leader path + formation slots + catch-up + per-slot short A* (Jurney/CoH) | Terrain-aware shapes (wedge/column). |
| Cover | Pre-baked + dynamic cover points tagged heavy/light/negative, directional | Recompute locally on destruction. |
| Suppression/morale | Per-squad suppression accumulator with activate/recover thresholds (CoH) + slower cohesion/morale meter (WARNO) | Fully data-driven. |
| Pathfinding | Hierarchical grid (HPA*-style) + flow fields for large group moves; local avoidance via ORCA/RVO2 for infantry; kinematic (turning-radius) path smoothing for vehicles | Own the nav in the sim; do not depend on Recast for authority. |
| Perception | Grid-based LOS/visibility with concealment fields (forest, smoke, night) + event-based sound with distance through chokepoints | Time-accumulating detection (Splinter Cell). |
| Combat resolution | Statistical (hit-probability) resolution in sim; projectiles are cosmetic, spawned to *agree* with the rolled outcome; armour via penetration vs zone armour tables | Hybrid model. |
| Soldier AI | Small hand-written FSM/utility selector in the sim (cheap, deterministic) | Not per-soldier BTs. |
| Squad AI | Utility AI (scored actions: take cover, return fire, flank, retreat) | |
| Enemy commander | Layered: strategic utility/goal planner + influence maps + data-driven "strategy tables"/HTN for operations | Halo Wars 2 pattern. |
| UE-side behaviour | StateTree only for presentation-side things (ambient, cinematic, scripted mission flow) | |

---

## 2. Simulation architecture

### 2.1 Data-oriented design / ECS

- **UE5 Mass Entity / Mass Gameplay.** Mass is Epic's data-oriented layer: entities composed of fragments, processed in bulk by processors. Mass Gameplay adds representation LOD (high-res actor, low-res actor, instanced static mesh, or nothing per LOD level, with actor pooling and vertex-animated ISMs), a 4-level LOD system with separate *visualization*, *simulation* and *replication* LOD clients and per-level max counts, signal-driven StateTree per entity, SmartObjects, and combined steering/avoidance forces. Mass replication and ISM animation are still flagged **experimental** in the docs. ([Epic: Mass Gameplay overview](https://dev.epicgames.com/documentation/en-us/unreal-engine/overview-of-mass-gameplay-in-unreal-engine))
- Mass StateTree ticks only when signalled (not every frame), runs mostly on the game thread, and task `DeltaTime` can be many seconds; scaling relies on this sparse ticking. ([x157 Mass StateTree notes](https://x157.github.io/UE5/Mass/StateTree))
- Community data points: developers report a few thousand Mass entities with instanced static meshes is unproblematic but skeletal meshes are CPU-skinned per instance and cannot be instanced, so crowds use vertex-animation / shared animation (Days Gone shared animation across 10-20 zombie clusters). ([UE forum: Mass thousands of units](https://forums.unrealengine.com/t/mass-5-5-mass-entity-thousands-of-units/2487745)) A solo UE5 developer demoed 100,000 agents with flow fields, spatial partitioning and Nanite ISM + VAT at about 10 ms game-thread sim cost, using custom C++ rather than Mass. ([80.lv](https://80.lv/articles/watch-100-000-ai-agents-navigating-maze-with-collision-in-unreal-engine-5))
- **Unity DOTS** (Entities + Jobs + Burst) is the more mature ECS option. Example: *Cataclismo* uses DOTS/Jobs for targeting and separation, GPU instancing, texture-baked animation played on GPU, NavMesh with partial rebakes, plus a custom Jobs flow field for ~1,000 enemies on screen. ([80.lv on Cataclismo](https://80.lv/articles/learn-how-this-unity-powered-rts-displays-thousands-of-entities-on-screen-at-the-same-time)) *Broken Arrow* (the closest modern-warfare comparison, Steel Balalaika, 2025) is built on Unity. ([Wikipedia](https://en.wikipedia.org/wiki/Broken_Arrow_(video_game)))

**Recommendation:** Own the authoritative sim in a separate C++ module (`SimCore`), structured as struct-of-arrays component pools with systems run in a fixed order. UE5 side: a `USimBridge` subsystem steps the sim on a fixed accumulator, pushes player commands in, and reads out a render snapshot (positions, orientations, anim state, events such as "shot fired from A to B, hit/miss") consumed by Mass representation processors / Niagara. This mirrors Total War's approach of decoupling battle logic from rendering: logic computes a "future" state across several display frames while the renderer shows "now", which they used to avoid frame drops with thousands of units, alongside multicore job spreading and batched projectile checks. ([Game Developer: Total War Warhammer II](https://gamedeveloper.com/design/designing-i-total-war-warhammer-ii-i-to-handle-tons-of-units-and-massive-battles))

### 2.2 Fixed timestep

- Sim tick: **10 Hz for decisions/combat**, **20-30 Hz for movement integration** (or one tick of 20 Hz with AI staggered across ticks). Rendering at 60+ fps interpolates between the last two sim states.
- AI thinking is **time-sliced**: each squad re-evaluates every 0.5-1 s (Relic's Dawn of War 2 AI re-analysed surroundings about every 0.5-1 s; CoH followers repath roughly every 0.5-0.75 s). ([bit-tech](https://bit-tech.net/reviews/gaming/how-ai-in-games-works/6/), [Jurney, AIGPW4](https://forum.arongranberg.com/uploads/short-url/rWod3K2KhNWcOEdjewnsLXQKU6A.pdf))
- Game speed control and pause become trivial (change ticks per real second).

### 2.3 Determinism: single-player first, lockstep-ready

- **Lockstep** (Age of Empires): every machine runs the same sim and only exchanges commands, which are scheduled to execute two ~200 ms turns later; state-sync would have capped them at ~250 moving units. Desyncs were the hardest bugs: tiny divergences compounded, every random call had to happen in the same order on all machines, and non-sim randomness (e.g. sound) had to be kept out. They checksummed world, pathing and targeting. ([1500 Archers on a 28.8](https://www.gamedeveloper.com/programming/1500-archers-on-a-28-8-network-programming-in-age-of-empires-and-beyond))
- **Floating point** differs between CPU vendors/generations and especially x86 vs ARM/consoles; the robust fix is fixed-point math (e.g. 64-bit integers with 12 fractional bits), at the cost of rewriting trig/sqrt and not using float-based third-party libraries. ([Game Developer: cross-platform RTS sync](https://gamedeveloper.com/programming/cross-platform-rts-synchronization-and-floating-point-indeterminism)) Unity's Burst has a deterministic float mode but Unity forums show this has historically been a pain point. ([Unity: State of determinism](https://discussions.unity.com/t/state-of-determinism-in-unity/867770))

**Rules to adopt now (cheap, high value):**
1. All game-state change flows through **serialized commands** (`MoveSquad`, `AttackTarget`, `UseAbility`) stamped with tick numbers. This gives replays, save/load, AI-vs-AI testing, and future lockstep for free.
2. **One seeded RNG per sim** (or per-system streams); never call engine/`std::rand`; visual-only randomness uses a separate RNG.
3. **Stable iteration order** (no iteration over hash maps keyed by pointers; entity IDs are dense indices).
4. Sim never reads engine state (physics, animation, navmesh) - only its own data. Animation is driven by the sim, not the other way round.
5. Wrap math behind a `Scalar`/`Vec2` type so switching float -> fixed-point later is a mechanical change. Do movement on a 2D(+height) model; avoid physics engines for authority.
6. **State hash per tick** in debug builds so desyncs/replay divergence are caught immediately.

Decision point: if multiplayer becomes real, choose lockstep (needs fixed-point, all clients same sim) vs server-authoritative with Mass/UE replication (simpler math, more bandwidth, harder at 2,000+ units). For this unit count, lockstep is the genre norm.

### 2.4 Simulation LOD

Large maps with quiet and hot zones suit **spatial sim LOD**:
- **Tier 0 (full):** in or near combat or near camera - per-soldier movement, cover, LOS, per-shot resolution.
- **Tier 1 (reduced):** not engaged, not near camera - squad-level movement only (soldiers snapped to formation slots), AI ticks at 1-2 Hz, perception at coarse grid.
- **Tier 2 (aggregate):** far, no contact - squad is a single point moving along its path; combat if any is resolved squad-vs-squad with a Lanchester-style attrition model.
- Promotion triggers: enemy within perception range +margin, camera proximity, player selection. Demotion has hysteresis.
- Important: if determinism is ever needed, LOD must be driven only by sim state (contact/proximity), **never by camera position**, otherwise clients diverge. Camera may only affect *visual* LOD. Simplest rule: sim LOD depends on enemy proximity only.
- Mass offers a Simulation LOD client with variable update frequency that can be used for presentation-side work. ([Epic docs](https://dev.epicgames.com/documentation/en-us/unreal-engine/overview-of-mass-gameplay-in-unreal-engine))

---

## 3. Command hierarchy & squads

### 3.1 Levels

```
Player / AI Commander
  └─ Platoon / Task Force (optional grouping: 2-4 squads + attachments; orders: "attack this sector")
       └─ Squad (THE unit of command: 2-12 soldiers or 1 vehicle crew)
            └─ Soldier / Crew member (no player orders; autonomous micro: slot, cover, shooting)
```
- Player orders squads (CoH/WARNO model). Platoons are an optional convenience layer (group move, maintain frontage) and are the level the enemy commander thinks in.
- Vehicles are a squad of one hull plus crew records (crew casualties feed the damage model).
- Weapon teams (MG, mortar, AT) are squads with a "crewed weapon" entity and setup/teardown states.
- Snipers: 1-2 soldier squads with a special stealth/visibility profile.

### 3.2 Squad formation movement (CoH proven approach)

From Chris Jurney's "Company of Heroes Squad Formations Explained" (AI Game Programming Wisdom 4): ([PDF excerpt](https://forum.arongranberg.com/uploads/short-url/rWod3K2KhNWcOEdjewnsLXQKU6A.pdf))
- Squad split into core, left flank and right flank elements, each with a leader; roles reassigned minimally on casualties/reinforcement.
- Only the leader does a full path; followers target slot offsets relative to the leader's *predicted* position ~2 s ahead.
- Speed modifiers make units ahead of slot slow down and behind speed up (catch-up).
- A cheap step-limited A* finds the nearest reachable point to each ideal slot, so formations deform through chokepoints.
- Random drift per unit avoids a robotic look.
- **Shape adapts to terrain**: wide wedge in open ground, tight wedge in cramped areas, staggered column on roads.
- Element leaders can break off toward cover/points of interest ("soft" curving toward cover); a virtual leader prevents the squad veering after the real leader.
- Followers repath only on meaningful order changes (~every 0.5-0.75 s). On arrival, soldiers reserve final spots, face the threat and seek cover in the formation's facing.
- Destruction needs no special code because everyone repaths frequently.

This is the most directly applicable reference for the "move as squads, adapt to surroundings" requirement.

### 3.3 Order types & stances

- Move, Fast move (no cover seeking), Attack-move, Assault (close and clear), Hold/ambush (hold fire until enemy within X), Retreat (to rally point, high suppression resistance, like CoH), Garrison building, Mount/dismount vehicle/helicopter.
- Rules of engagement per squad: fire at will / return fire / hold fire (essential for stealth).
- Platoon orders: frontage line moves (WARNO-like formations of multiple squads), bounding overwatch (squad A covers, B moves).

---

## 4. Cover, suppression & morale

### 4.1 Cover (CoH model)

- CoH uses **heavy, light and negative** cover (plus garrison, trenches, etc.). Cover reduces received accuracy/damage; negative cover (e.g. craters/open water) makes things worse. Cover is directional: it only protects against fire from the covered side.
- Implementation:
  - **Cover points** baked offline from geometry (walls, sandbag lines, hedgerows, rubble, wrecks) with type, facing normal, height (crouch/prone), capacity.
  - **Cover fields**: a coarse grid storing cover quality per 8 directions (or a function of attacker bearing) - fast for squad-level "where to stand" scoring.
  - **Dynamic updates** when things are destroyed or wrecks appear: recompute only the affected cells (Fallout 3 recomputed cover edges on the fly cheaply; DoW2 re-analysed every 0.5-1 s). ([bit-tech](https://bit-tech.net/reviews/gaming/how-ai-in-games-works/6/))
- Squad arrival: score candidate slots by (cover vs known threats) x (proximity to ordered point) x (LOS to threat) and assign soldiers greedily.

### 4.2 Suppression (CoH mechanics, verified numbers)

From CoH (1) data mined by CoH-Stats: ([CoH-Stats suppression](https://cohstats.com/stats/coh-stats.com/Info_Suppression.html))
- Each bullet adds suppression to the target squad **whether it hits or misses**; a smaller "nearby" multiplier affects squads within a radius.
- Per-squad thresholds: suppressed-activate (e.g. 0.2 for riflemen), suppressed-recover (0.15), pinned-activate (0.6), pinned-recover (0.5) - hysteresis prevents flicker. Elite units have higher thresholds.
- Continuous recovery (~0.008/s), boosted after ~7 s of no incoming fire; **cover multiplies recovery** (light x2.5, heavy x5, negative x0.5).
- Suppressed: cannot use abilities, slowed; pinned: cannot fire or capture, crawl only.

### 4.3 Stress / cohesion / morale (WARNO model)

WARNO/Eugen layers a slower morale model over suppression: ([WARNO stress guide](https://www.magicgameworld.com/warno-stress-and-suppression-guide/))
- Shots generate stress in an area around impact (bombs large, rifles small); armour reduces incoming stress.
- A 0-1000 suppression gauge with slow natural decay that speeds up after ~10 s without new stress; casualties add stress.
- A separate stun gauge (temporarily disables the unit).
- **Cohesion** bands (high/strong/mediocre/low) modify speed and rate of fire; at very low cohesion units take a rout test and may break and flee, ignoring orders.
- Broken Arrow similarly has infantry becoming "shocked" or "panicked" under heavy fire. ([Slitherine](https://www6.slitherine.com/news/what-makes-broken-arrow-unique))

**Recommendation:** two tiers:
1. **Suppression** (fast, seconds): CoH thresholds with hysteresis; drives crouch/prone, accuracy penalty, move speed, inability to act.
2. **Morale/cohesion** (slow, minutes): casualties, nearby friendly losses, leader death, being flanked, isolation, fatigue; bands modify accuracy/RoF; at the bottom, auto-retreat/rout. Officers and veterancy buff it.
All values in data tables (JSON/CSV or UE DataTables generated into sim structs) for tuning.

---

## 5. Pathfinding & movement

### 5.1 Representation

- Keep the authoritative navigation in the sim: a **2D grid** (e.g. 1-2 m cells) with terrain cost layers (road, field, forest, mud, water, building interior) and per-movement-class passability (foot, wheeled, tracked, amphibious). Grids are deterministic, easy to update on destruction, and directly support flow fields, influence maps, cover fields and LOS.
- Optionally export a UE NavMesh for presentation/debug only.

### 5.2 Long-range search: hierarchical

- **HPA\*** (Botea, Müller, Schaeffer 2004) clusters the grid into sectors with entrance nodes and pathfinds on the abstract graph, then refines locally; near-optimal and much faster on big maps. ([HPA* paper](https://webdocs.cs.ualberta.ca/%7emmueller/ps/hpastar.pdf)) Sector graphs also give cheap reachability ("is this reachable?") and are updated locally when bridges/buildings are destroyed.

### 5.3 Many units, one goal: flow fields

- Flow fields compute a Dijkstra integration field from the goal and a per-cell direction field that any number of agents sample (bilinear blend), ideal for big groups to a shared destination. Supreme Commander 2 and Planetary Annihilation used flow fields, with tiling to save memory and LOS tests near the goal to avoid 8-direction artefacts. ([howtorts: flow fields](https://howtorts.github.io/2014/01/04/basic-flow-fields.html))
- For this game, squads mostly have *different* goals, so flow fields are best for: platoon/army-level moves to one point, retreat-to-base fields (one shared field per faction/rally point, recomputed rarely), and AI "advance on sector" moves. Per-squad leaders use HPA*; followers use Jurney slots.

### 5.4 Local avoidance

- **ORCA / RVO2** (UNC, Apache-2.0) gives oscillation-free reciprocal avoidance for crowded agents. ([RVO2](https://gamma.cs.unc.edu/RVO2/)) Use for soldiers, with squadmates lower priority to each other and vehicles treated as high-priority (infantry yield). Run on a spatial hash; only for Tier 0/1 units.
- Implement in the sim (port ~1k lines, deterministic order) rather than UE's detour crowd.

### 5.5 Vehicles

- Tanks/trucks have turning radii, pivot-turn capability (tracked), reverse, and size. Approach: grid path with clearance (inflate obstacles by vehicle radius) -> string-pull -> fit curves respecting min turn radius (Dubins/Reeds-Shepp segments where reverse allowed); a full **hybrid A\*** (state = x, y, heading) only for short tight manoeuvres. Followed by a pure-pursuit steering controller.
- Vehicles in convoy: column formation on roads with spacing; road preference via cost layer.
- Helicopters: 3D-ish but simple - fly straight at altitude bands, avoid AA threat zones from influence maps, landing zones validated against clearance.

### 5.6 Formation movement for larger groups

- Platoon frontage/line formations: compute slot targets per squad on a line perpendicular to the move direction, then each squad pathfinds to its slot; matching speed to slowest member (option toggle).

---

## 6. Perception, stealth & combat resolution

### 6.1 Line of sight & spotting

- **Visibility grid**: heightmap + blocker heights (buildings, tree canopy). LOS by raymarch on the grid (Bresenham with height interpolation). Cache results per squad pair with a time-to-live; recompute at 2-5 Hz for engaged units only.
- **Spotting vs detection**: each observer has optics quality; target has a *signature* (size, moving/stationary, firing, stance). Effective range = optics x signature x concealment x light. Detection accumulates over time inside range (Splinter Cell Blacklist's signal grows the longer a target stays in the view cone; they raycast to several bones and the stance sets how many must be visible). ([Game Developer: Blacklist stealth AI](https://gamedeveloper.com/design/bringing-balance-to-stealth-ai-in-splinter-cell-blacklist))
- Fog of war = union of faction detections; "revealed" vs "identified" stages (WARNO-like).
- Concealment layers on the grid: forest (strong concealment, blocks LOS beyond N metres inside), tall grass, buildings, **smoke** (dynamic volumes with lifetime, blocks LOS through), **night** (global multiplier; night-vision/thermals restore range per unit).
- Firing reveals the shooter for a short time (big for unsuppressed guns, small for suppressed sniper rifles).

### 6.2 Sound & stealth

- Model noise as **events** (gunshot, explosion, vehicle engine, footsteps by stance/speed, takedown) with loudness and type. Listeners within effective radius gain awareness: gunshot gives direction + approximate position, footsteps only at short range.
- Attenuation via the grid: Blacklist measured sound distance as the sum of segments through chokepoints/doorways, making a 10 m sound through a door "count" as much further. ([Game Developer](https://gamedeveloper.com/design/bringing-balance-to-stealth-ai-in-splinter-cell-blacklist)) Cheap approximation: run a short Dijkstra on the coarse nav grid from the source with wall penalties, capped.
- Awareness states per squad: Unaware -> Suspicious (investigate) -> Alert (search, combat stance) -> Combat. Do not drop back to unaware fully (Blacklist approach), decay to "alerted patrol".
- **Quiet takedowns**: special action available when an attacker reaches melee range of an unaware/suspicious target from outside its view cone; resolution is near-deterministic; generates low noise; body discovery raises alert.
- Design principle from Blacklist: plausibility beats cleverness; fairness and readability matter. Expose detection meters in UI.

### 6.3 Ballistics: statistical resolution, cosmetic projectiles (hybrid)

Options:
1. **Hit-probability tables** (CoH, WARNO): accuracy by range band x target size x modifiers (moving, cover, suppression, veterancy). Cheap, deterministic, tunable, readable.
2. **Fully simulated projectiles** (Men of War, Total War): every round traced; Total War simulates every projectile but had to batch/queue checks carefully because of cost. ([Game Developer: TW:WH2](https://gamedeveloper.com/design/designing-i-total-war-warhammer-ii-i-to-handle-tons-of-units-and-massive-battles))
3. **Hybrid (recommended):**
   - Small arms: sim rolls hit/miss per burst (or per bullet for short bursts) from tables; suppression added per bullet regardless of hit. Presentation spawns tracers that hit the target or deliberately miss nearby (impact on cover). Cheap and deterministic.
   - Large-calibre direct fire (tank guns, ATGMs): roll hit/miss statistically, but on hit resolve **which zone** (front/side/rear/top, hull/turret) from the geometric angle between shooter and target, then penetration vs armour.
   - Indirect fire (artillery, mortars): simulate the *impact point* (dispersion ellipse, deterministic RNG) and apply blast/fragment damage radially with cover/building occlusion. Shells are visually simulated arcs ending at the pre-computed impact.
   - Snipers: high per-shot accuracy, target selection logic prefers officers/MG gunners/crew, long reveal-on-fire delay.
   - Missiles/AA: guided missiles as lightweight sim entities (they can be shot down by APS / dodged by flares) - few enough to simulate.

### 6.4 Armour & vehicle damage

- Penetration value (by range interpolated) vs **effective armour** at the hit zone (armour value adjusted for angle). Outcome bands: ricochet/no-pen (suppression/stun only), partial (crew shaken), penetration -> roll component damage.
- **Component damage**: engine (immobile), tracks/wheels (immobile, repairable), main gun, optics/sights, turret ring, ammo rack (catastrophic), crew members (reduced RoF/accuracy). Broken Arrow uses this kind of modular vehicle damage (tracks, sights, loading mechanism). ([Slitherine](https://www6.slitherine.com/news/what-makes-broken-arrow-unique))
- Keep an HP pool for simplicity + criticals for flavour (CoH approach) rather than War Thunder-level internal module simulation; the per-zone + criticals approach gives 90% of the feel.
- Helicopters: HP + critical systems (rotor, engine) and an autorotation/crash outcome; vulnerable to AA zones and small arms at low altitude.

---

## 7. Decision-making tech

| Tech | Strengths | Weaknesses | Fit |
|---|---|---|---|
| FSM | Trivial, cheap, deterministic | Spaghetti at scale | Soldier micro-states (moving/in cover/firing/reloading/pinned) |
| Behaviour Trees | Industry standard, visual, debuggable | Reactive priority logic gets awkward; per-agent tick cost | Optional for scripted mission units |
| **Utility AI** | Smooth context-sensitive choices, easy to tune with curves, cheap | Needs good considerations/curves; can be opaque | **Squad decisions**, target selection, commander priorities |
| GOAP | Emergent plans (F.E.A.R.) ([Orkin GDC 2006](https://gdcvault.com/play/1013394/Three-States-and-a-Plan)) | Planning cost, hard to art-direct | Not recommended at this scale |
| **HTN** | Designer-authored multi-step plans, efficient; Guerrilla's Decima uses HTN for NPC high-level decisions with backtracking over preconditions, compiled to C++ ([Guerrilla](https://guerrilla-games.com/read/htn-planning-in-decima)); Killzone 2 used a layered strategic/squad/individual bot system ([Verweij](https://www.guerrilla-games.com/media/News/Files/VUA07_Verweij_Hierarchically-Layered-MP-Bot_System.pdf)) | More infrastructure | **Enemy commander operations** ("assault village": recon -> smoke -> bound -> clear) |
| UE StateTree | Native UE, integrates with Mass, signal-ticked | Game-thread, not deterministic, lives in engine | Presentation-side only, mission scripting |

Utility AI references: Dave Mark's Infinite Axis Utility System (GDC AI Summit). ([gameai.com IAUS](https://gameai.com/iaus.php))

**Recommendation (layered):**
- **Soldier:** FSM in the sim (`Idle/Moving/TakingCover/Firing/Reloading/Suppressed/Pinned/Wounded/Dead`), purely reactive, set by squad.
- **Squad:** utility selector every 0.5-1 s over ~10-15 actions (hold, return fire, move to better cover, suppress, flank, throw grenade/smoke, retreat, follow order, ambush wait). The player's order is a strong consideration, not an override (except "force move").
- **Platoon/AI operations:** HTN or simple scripted plan templates.
- **Commander:** see next section.
All in C++ within the sim, with data-driven curves; a debug overlay in UE shows scores per action (crucial to tune and to let the human see "why").

---

## 8. Enemy commander AI

Layered architecture, proven in shipped RTS:
- **Halo Wars 2**: a macro *strategy planner* (alert manager for local reactions, strategic decision maker, strategy manager) plus a micro behaviour selector with ~10 unit behaviours (focus fire, hold, pull back, kite...). Personalities are data-driven "strategy tables" (XML) listing build orders, tech preferences and allowed behaviours; five macro styles (Rush, Boom, Map Control, Fast Tech, Turtle) derived from top human players; one table per difficulty, scaled down; 94 tables at launch growing to 220. They rejected deep-learning approaches as too costly and hard to tune per difficulty, and avoided cheating for fairness. ([Game Developer: Atriox commander AI](https://gamedeveloper.com/design/atriox-s-commander-ai-in-halo-wars-2))
- **Killzone 2**: strategic / squad / individual layering with per-squad path analysis fed by influences. ([Game Developer: GDC 2010 AI Summit](https://www.gamedeveloper.com/programming/gdc-2010-day-1-1-the-bottom-of-the-ai-summit))
- **Influence maps** (Dave Mark, Game AI Pro 2): per-faction proximity and threat maps built by stamping precomputed templates; combine via add/multiply/invert for queries like "safest approach", "front line where threats overlap", "best artillery target"; update every 0.5-2 s on a reused working map. ([Game AI Pro 2 Ch.30](https://www.gameaipro.com/GameAIPro2/GameAIPro2_Chapter30_Modular_Tactical_Influence_Maps.pdf))

**Proposed commander stack:**
1. **World model** (1 Hz): influence maps (own/enemy strength, threat by weapon class: AT, AA, infantry), known enemy contacts with decay (no cheating; respects fog of war), sector graph of the map with objective values.
2. **Strategic layer** (every ~5-10 s): utility scoring of sector goals (defend, attack, recon, hold reserve) given resources, personality weights and phase of battle; allocates platoons to goals.
3. **Operational layer** (per platoon, HTN plan templates): e.g. *Attack sector* = recon (snipers/drones) -> prep fire (artillery on strongest enemy cluster from influence map) -> smoke -> bound with overwatch -> clear buildings -> consolidate.
4. **Tactical layer**: squad utility AI (same as player squads' autonomous behaviour).
5. **Economy/production** (if the game has call-ins/deck like WARNO/Broken Arrow): data-driven build/call-in tables per personality.
6. **Difficulty**: reaction time, information quality (perception noise), micro quality, and aggression parameters - not stat cheats.

Testing: run headless AI-vs-AI batches nightly; log outcomes, track win rates per personality.

---

## 9. Performance budgets

Target: 2,000 soldiers + 300 vehicles, 60 fps, mid-high PC (8-core CPU).

**Simulation (C++ DOD, 8 worker threads):**

| System | Rate | Budget per sim tick | Notes |
|---|---|---|---|
| Movement + ORCA (2,300 agents) | 20 Hz | 1-2 ms | Spatial hash, SoA, parallel |
| Squad AI (~250-350 squads) | each ~1 Hz, staggered | <0.5 ms | ~25-35 squads per tick at 10 Hz |
| Pathfinding (HPA* requests) | async, queued | 1-2 ms spread | Cap requests per tick, cache paths |
| LOS / spotting | 2-5 Hz, engaged only | 1-2 ms | Grid raymarch, pair caching |
| Combat resolution | 10 Hz | <0.5 ms | Table lookups |
| Influence maps | 1 Hz | 1-2 ms spread | Coarse grid (e.g. 16 m cells) |
| Commander AI | 0.1-1 Hz | amortised | |

Total sim cost of ~4-8 ms per 50 ms tick (20 Hz) is comfortable; 2,300 entities is small for DOD (the 100k-agent UE5 demo ran its sim in ~10 ms on the game thread). ([80.lv](https://80.lv/articles/watch-100-000-ai-agents-navigating-maze-with-collision-in-unreal-engine-5))

**Rendering/animation (the real bottleneck):**
- 2,000 *skeletal-mesh* soldiers with full UE animation blueprints is not viable. Plan: near camera (~100-200 soldiers) use pooled skeletal actors with simple anim graphs (shared/URO update rate optimisation); mid/far use ISM + vertex-animation textures via Mass Representation; furthest use impostors or nothing. Skeletal meshes are CPU-skinned per instance and cannot be instanced. ([UE forum](https://forums.unrealengine.com/t/mass-5-5-mass-entity-thousands-of-units/2487745))
- Vehicles (300) are rigid with few bones: ISM/Nanite + per-part transforms, cheap.
- VFX: Niagara GPU tracers pooled; cap tracers per second globally; muzzle flashes/impacts are LOD-culled.
- Total War learned that LOD alone was not enough given zoom/rotation and needed multicore spreading and decoupled logic. ([Game Developer](https://gamedeveloper.com/design/designing-i-total-war-warhammer-ii-i-to-handle-tons-of-units-and-massive-battles))

**Realistic targets by milestone:** prototype 200 soldiers/20 vehicles; vertical slice 800/80; target 2,000/300; stretch 5,000 with heavier sim LOD. Comparable shipped games: Broken Arrow advertises "hundreds of units" in 5v5 ([Slitherine](https://www6.slitherine.com/news/what-makes-broken-arrow-unique)); Total War shows thousands on screen; CoH-style squads keep per-player counts in the low hundreds of soldiers.

---

## 10. Phased build order

1. **Sim skeleton (weeks 1-3):** C++ `SimCore` library, fixed tick, entity pools, command queue, seeded RNG, state hash, headless test runner, replay of command log. UE bridge drawing capsules with interpolation.
2. **Movement (weeks 3-6):** grid nav with cost layers, A* then HPA*, ORCA local avoidance, squad leader + Jurney formation slots, terrain-adaptive shapes. Vehicles with turn radius + pure pursuit.
3. **Combat core (weeks 6-9):** weapon/armour data tables, LOS grid, hit tables, suppression thresholds, cover points + cover scoring on arrival, cosmetic tracers via Niagara.
4. **Squad AI (weeks 9-12):** soldier FSM, squad utility AI, return fire/seek cover/retreat; debug overlays (scores, LOS, cover, suppression bars).
5. **Representation at scale (parallel, weeks 6-14):** Mass representation with ISM + VAT for far soldiers, pooled skeletal near; profile 2,000 units early.
6. **Perception & stealth (weeks 12-15):** detection accumulation, concealment layers, smoke, night, sound events, awareness states, takedowns, snipers.
7. **Vehicles & damage (weeks 14-17):** zones, penetration, components, crews; helicopters (transport insert, gunships), artillery with dispersion.
8. **Morale & sim LOD (weeks 17-19):** cohesion/rout; tiered sim LOD with promotion/demotion; aggregate combat.
9. **Enemy commander (weeks 19-24):** influence maps, sector utility, HTN operation templates, personalities, AI-vs-AI soak testing.
10. **Multiplayer decision (later):** if yes, fixed-point conversion behind the `Scalar` type, lockstep transport, desync tooling.

---

## 11. Risks

| Risk | Impact | Mitigation |
|---|---|---|
| Rendering/animating 2,000 soldiers in UE5 | High | Prove LOD pipeline (VAT/ISM, pooled skeletal) in first 6 weeks with dummy sim |
| Mass Entity API churn/experimental bits | Medium | Use Mass only for representation; sim is independent |
| Determinism retrofit later is expensive | High if MP wanted | Adopt command/RNG/ordering rules now; `Scalar` abstraction |
| Squad AI looks dumb (units standing in open, clumping) | High (core feel) | Jurney formations + cover scoring early; debug overlays; iterate with the human playtesting |
| Pathfinding edge cases (bridges, buildings destroyed, vehicles stuck) | Medium | Stuck detection + repath + unstuck nudges; sector graph updates; automated path tests on every map |
| Tuning combinatorics (weapons x armour x cover x morale) | Medium | All data-driven; headless batch sims to produce balance reports |
| AI commander complexity | Medium | Start with scripted plan templates, add utility scoring later; avoid ML |
| LLM-written code drift/perf regressions | Medium | Headless perf benchmarks in CI (fixed scenario, ms per tick), replay hash tests |
| Stealth and large-scale war conflicting design | Low-medium | Stealth is squad-scale and local; use sim LOD tiers so quiet zones are cheap |

---

## 12. Sources

- Epic, Mass Gameplay overview: https://dev.epicgames.com/documentation/en-us/unreal-engine/overview-of-mass-gameplay-in-unreal-engine
- Epic, MassAIBehavior / StateTree API: https://dev.epicgames.com/documentation/unreal-engine/API/Plugins/MassAIBehavior/UMassStateTreeProcessor
- x157, Mass StateTree notes: https://x157.github.io/UE5/Mass/StateTree
- UE forum, Mass thousands of units: https://forums.unrealengine.com/t/mass-5-5-mass-entity-thousands-of-units/2487745
- 80.lv, 100,000 agents in UE5: https://80.lv/articles/watch-100-000-ai-agents-navigating-maze-with-collision-in-unreal-engine-5
- 80.lv, Cataclismo Unity DOTS RTS: https://80.lv/articles/learn-how-this-unity-powered-rts-displays-thousands-of-entities-on-screen-at-the-same-time
- Game Developer, Total War: Warhammer II large battles: https://gamedeveloper.com/design/designing-i-total-war-warhammer-ii-i-to-handle-tons-of-units-and-massive-battles
- Bettner & Terrano, 1500 Archers on a 28.8: https://www.gamedeveloper.com/programming/1500-archers-on-a-28-8-network-programming-in-age-of-empires-and-beyond
- Game Developer, Cross-platform RTS sync & float indeterminism: https://gamedeveloper.com/programming/cross-platform-rts-synchronization-and-floating-point-indeterminism
- Unity forum, State of determinism: https://discussions.unity.com/t/state-of-determinism-in-unity/867770
- Jurney, Company of Heroes Squad Formations Explained (AIGPW4 excerpt): https://forum.arongranberg.com/uploads/short-url/rWod3K2KhNWcOEdjewnsLXQKU6A.pdf
- CoH-Stats, Suppression: https://cohstats.com/stats/coh-stats.com/Info_Suppression.html
- WARNO stress and suppression guide: https://www.magicgameworld.com/warno-stress-and-suppression-guide/
- Slitherine, What makes Broken Arrow unique: https://www6.slitherine.com/news/what-makes-broken-arrow-unique
- Wikipedia, Broken Arrow: https://en.wikipedia.org/wiki/Broken_Arrow_(video_game)
- bit-tech, How AI in games works (DoW2/Fallout 3 destruction): https://bit-tech.net/reviews/gaming/how-ai-in-games-works/6/
- Game Developer, GDC 2010 AI Summit (Jurney, Champandard/Killzone 2): https://www.gamedeveloper.com/programming/gdc-2010-day-1-1-the-bottom-of-the-ai-summit
- howtorts, Basic flow fields (SupCom2, PA): https://howtorts.github.io/2014/01/04/basic-flow-fields.html
- Botea, Müller, Schaeffer, HPA*: https://webdocs.cs.ualberta.ca/%7emmueller/ps/hpastar.pdf
- RVO2 Library (ORCA): https://gamma.cs.unc.edu/RVO2/
- Game Developer, Splinter Cell Blacklist stealth AI: https://gamedeveloper.com/design/bringing-balance-to-stealth-ai-in-splinter-cell-blacklist
- GDC Vault, Modeling AI Perception and Awareness: https://gdcvault.com/play/1021236/Modeling-AI-Perception-and-Awareness
- Orkin, Three States and a Plan (F.E.A.R. GOAP): https://gdcvault.com/play/1013394/Three-States-and-a-Plan
- Guerrilla, HTN Planning in Decima: https://guerrilla-games.com/read/htn-planning-in-decima
- Verweij, Hierarchically Layered MP Bot System (Killzone 2): https://www.guerrilla-games.com/media/News/Files/VUA07_Verweij_Hierarchically-Layered-MP-Bot_System.pdf
- Dave Mark, Infinite Axis Utility System: https://gameai.com/iaus.php
- Dave Mark, Modular Tactical Influence Maps (Game AI Pro 2): https://www.gameaipro.com/GameAIPro2/GameAIPro2_Chapter30_Modular_Tactical_Influence_Maps.pdf
- Game Developer, Atriox's commander AI in Halo Wars 2: https://gamedeveloper.com/design/atriox-s-commander-ai-in-halo-wars-2

Note: CoH cover/received-accuracy multipliers beyond the suppression data above were not verifiable (coh2.org blocked by bot check); treat CoH-specific numbers other than suppression as approximate. Budget numbers in section 9 are engineering estimates, not measured.
