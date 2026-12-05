# Spike 05 - Vehicles, Aircraft, Artillery, Engineering and Logistics

Status: research spike, v1 (2026-12-05)
Scope: ground vehicles, armour/damage, helicopters and fixed-wing, artillery, drones, engineers/construction, logistics.
Assumption: UE5 client (Unity 6 alternative), with a deterministic engine-agnostic **sim core** (plain C++ library or similar) holding the rules. Claude writes most code; the human runs the editor.

Confidence labels used below: **[verified]** = confirmed in a source fetched for this spike; **[community]** = player-measured or forum figures, treat as approximate; **[design]** = my recommendation or inference, not taken from a shipped game.

---

## 1. Summary and recommendation

1. **Do not use Chaos Vehicles for unit movement.** Use **kinematic, sim-core-owned movement**: a 2D position and heading on a terrain heightfield, a turn-rate and acceleration model per chassis (wheeled vs tracked), and a path follower that plans turns ("turn plans" over an A* path, as Company of Heroes 3 does). The engine only *visualises* it: it aligns the hull to the terrain normal, offsets the suspension and wheels or tracks with traces or a heightfield lookup, scrolls track textures, and plays dust/VFX. This is how WARNO, Steel Division, CoH and similar games get hundreds of vehicles. Unreal community advice also calls physics vehicles overkill for RTS units. **[verified + design]**
2. **Armour: facing-based values (front/side/rear/top), separate KE and HEAT/CE penetration, and range falloff for KE**, as in Wargame/WARNO and Broken Arrow. Add a **light component-crit layer** (mobility, firepower, crew, ammo cook-off) as CoH and Men of War/Gates of Hell do. Keep it table-driven (data rows per weapon and armour), not geometric ray-traced armour like War Thunder. **[verified + design]**
3. **Air: altitude bands, not a flight sim.** Helicopters get three states (landed, nap-of-the-earth/low, high). NOE hides behind terrain but exposes the helicopter to ground fire and slows it, as in Broken Arrow. Fixed-wing aircraft are **call-in sorties from off-map**, with a run-in path, ordnance, and flares, then they leave and rearm (WARNO, Broken Arrow, Armored Brigade II). **[verified]**
4. **Artillery: projectile-in-flight sim with a dispersion ellipse, aim time, flight time and spotting dependency.** Include a **counter-battery "exposure pool"** so that firing from one position raises the chance of being located. Support both on-map batteries and off-map call-ins as the same `FireMission` object. **[verified + design]**
5. **Drones: two archetypes only.** (a) Recon UAV: a loitering vision source with battery or endurance, its own altitude band, and vulnerability to SHORAD and EW. (b) FPV/loitering munition: a consumable, guided "missile with a long fuse" that is launched from an operator squad, can be jammed (with a fiber-optic variant that ignores jamming), and is countered by EW, cages and shotguns. Model EW as **area fields** in the sim. **[design, informed by current-war reporting]**
6. **Engineers: placement on a grid snapped to the heightfield**, with slope limits and footprint flattening (decals and foundations, not terrain deformation). Use build-progress structures (sandbags, trench, wire, mines, tank traps, AT ditch, bridge, FOB) paid for with **supply** delivered to the site, as in Squad's FOB model. **[verified + design]**
7. **Logistics: a single "Supply" resource flowing through a graph** of Source -> Depot/FOB -> Unit. Units carry ammo, fuel and HP pools that are refilled from supply in range. Trucks and helicopters are *mobile depots* (Wargame/WARNO). Out-of-supply effects should be gradual (slower reload, then no main-gun fire, then immobile). Add **automatic convoy routing** so players defend the network rather than micromanage trucks. This fits a data engineer's mindset: a flow network with capacities, which also gives the AI min-cut targets for interdiction. Avoid Foxhole-style manual hauling chores. **[verified + design]**

**One-line recommendation:** a data-driven sim core with kinematic vehicles, tabular armour and crits, altitude-band aircraft, a projectile-based artillery model, two drone archetypes, a grid-based engineering system, and a graph supply network. Build it in the order in section 9, and do not start air or drones until ground combat, supply and artillery are fun.

---

## 2. Ground vehicles

### 2.1 Physics (Chaos Vehicles) vs kinematic movement

| Approach | Pros | Cons | Verdict |
|---|---|---|---|
| Chaos Wheeled Vehicle (physics) | Realistic suspension, rollovers, mass | Hard to steer precisely to a path, nondeterministic, doesn't use navmesh natively, expensive at scale, no first-class tracked support | Only for a hero or cinematic vehicle |
| Character/MovementComponent tweaked to drive like a car | Uses navmesh and CMC networking | Character classes are still costly at large counts | OK for prototypes only |
| **Custom kinematic mover in sim core** | Deterministic, cheap, testable outside the engine, scales to hundreds | Write your own steering, path following and collision avoidance | **Recommended** |

- On the Unreal forums, an experienced user describes Chaos vehicles as significantly heavier and overkill for RTS movement, and harder to control precisely. They note that only character classes use the navmesh natively, and that a custom lightweight actor is the most efficient choice at large counts if you write your own movement and navigation. They also advise stress-testing early with 100 and then 1,000 units, and say default replication falls apart at very large unit counts. Some developers have written deterministic lockstep networking instead. **[verified, forum]**
- People who do run many Chaos vehicles use the async physics thread and parallelism. One write-up turns a single-car async Chaos prototype into a plugin that steps vehicles via `PhysicsParallelFor` off the game thread. That shows it is *possible*, but it is an investment with no gameplay payoff for an RTS. **[verified, partial]**
- **Why shipped RTSs simplify:** players issue path-level orders, so movement must be predictable. Relic's CoH3 pathing patches are instructive. They separate **A\* over a grid (with deliberate leeway)** from **"turn plans"** that decide how a vehicle actually drives the path: forward vs reverse, turn radius, and casemate (turret-less) S-turns. Relic tightened reverse planning so vehicles prefer driving forward unless you click directly behind them. They de-prioritised wide "donut" turns that preserved speed. They **turned off road preference** because it made routes unpredictable and map-dependent. This is a directly copyable architecture. **[verified]**

### 2.2 Recommended movement model (sim core) [design]

```
ChassisDef { type: Wheeled|Tracked|HalfTrack, maxSpeedRoad, maxSpeedOffroad,
             accel, decel, turnRateDeg/s (tracked: can pivot in place at 0 speed),
             minTurnRadius (wheeled), reverseSpeed, slopeLimitDeg, fordDepth,
             amphibious, weightClass (bridge limits), footprint (OBB) }
```
- Path: hierarchical A* on a **terrain-cost grid** (cost layers: road, field, forest, mud, water, slope). Precompute sector or portal graphs for large maps.
- Follow: pure-pursuit or a turn-plan follower. **Tracked** vehicles can neutral-steer (pivot) and lose speed when turning. **Wheeled** vehicles use a minimum turn radius (a Dubins/Reeds-Shepp-like plan, simplified), are faster on roads, and are worse off-road.
- Speed = f(terrain cost, slope, damage state (engine crit), supply (fuel = 0 means immobile)).
- Local avoidance: RVO/ORCA or simple steering separation. Convoy/column formation for road moves (Wargame-style "fast move" on roads).
- Hull facing matters for armour, so **expose "face target" orders** and auto-facing to the threat when stationary (WARNO-style).
- **Visual layer (engine):** per-tick sample of the heightfield at 3-4 hull points gives hull pitch/roll (with spring smoothing). Per-wheel line traces or heightfield samples give suspension offset via Control Rig/AnimBP. Track UV scroll comes from the speed delta per side, so tracks counter-rotate on pivot. Add dust, track decals and engine audio. None of this feeds back into the sim. **The sim is authoritative, and the visuals are cosmetic.**
- Scale: render vehicles as skeletal meshes with LODs, or as ISM/vertex-anim at far LODs. Consider **Mass Entity** for many simple units. One community RTS framework claims about 250 skeletal meshes plus 600+ ISMs at 60 fps with Mass, GAS, custom replication and client-side prediction. The hardware isn't stated, so it is an anecdote, not a benchmark. **[verified, unbenchmarked]**

### 2.3 Turrets and stabilisation [design, informed by WARNO/Broken Arrow behaviour]
- The turret is a separate yaw (and gun pitch) with a traverse rate. Casemate vehicles (TDs, some IFVs with fixed ATGM launchers) must turn the hull.
- `stabilised: bool` or `fireOnMoveAccuracy: float`. Modern MBTs fire on the move with a small penalty. Older vehicles, and ATGM launchers that need to stop or keep line of sight, either cannot fire on the move or take a large penalty. WARNO and Wargame both expose "accuracy moving vs stationary" style stats.
- Target acquisition delay: Broken Arrow notes that acquiring a target takes a couple of seconds and varies by unit. This is a good knob for optics or thermal quality. **[verified]**
- Penetration-gating: Broken Arrow units won't fire if their penetration can't beat the target's armour, to save ammo and avoid revealing themselves. This is a nice, cheap AI rule. **[verified]**
- Guided missiles (ATGM): fly as projectiles at modest speed. The launcher must keep LOS (SACLOS) or not (fire-and-forget, e.g. Javelin). APS/ERA can intercept them (see 3.3).

---

## 3. Damage and armour

### 3.1 What shipped games do
- **Wargame/WARNO (Eugen):** armour values per facing (front/side/rear/top) on a small integer scale. KE (AP) weapons gain penetration as range closes. Community analysis puts this at roughly +1 AP per 175 m. Damage scales with how much penetration exceeds armour. HEAT ignores range and has its own curve. Weapons with too little penetration still do token damage. Community-derived approximation: KE damage is about (AP - AV) x 0.5 + 1 for AV of 2 or more, and HEAT one-shots at around +14 overmatch. **[community, approximate]** The lesson is a **small integer table plus a lookup curve**. That is readable for players and easy to balance in a spreadsheet.
- **Broken Arrow:** armour by facing (front, sides, rear, top), split into KE and CE (chemical energy) values. KE penetration drops with distance. Units won't fire if they can't penetrate. Armour reduces damage from non-penetrating hits. Add-ons change matchups: slat armour (weak vs KE), ERA (strong vs HEAT, weaker vs KE), and APS (strong vs CE, moderate vs KE, but limited charges that saturation defeats). Heavier armour reduces mobility. **[verified]**
- **Company of Heroes:** hit chance, then a **penetration probability** (weapon pen vs target armour, scaled by range, with rear armour lower), then HP damage. **Vehicle criticals** (engine damage, immobilised, main gun destroyed, crew shocked) are rolled on penetrating hits, more often at low HP. Repair by engineers restores HP but some crits need specific repair. **[general knowledge of the series; the CoH2 crit thread could not be fetched, so the mechanics are not re-verified here]**
- **Men of War / Gates of Hell:** a true component model. Each vehicle has modules (tracks, engine, turret ring, gun, crew positions, fuel and ammo racks), and projectiles are traced against the armour geometry with angle and thickness. The crew can bail out, and infantry can recrew abandoned vehicles. This is most immersive, but it costs the most: detailed collision meshes per vehicle and per-shot raycasting. War Thunder's ground "module" model is the extreme version. **[general; War Thunder module wiki listed in sources]**

### 3.2 Recommended model: "Tabular armour + component crits" [design]
Data per vehicle (CSV/JSON, editable in a spreadsheet):
```
ArmourDef { front_KE, front_CE, side_KE, side_CE, rear_KE, rear_CE, top_KE, top_CE,
            era: {charges, vsCE, vsKE}, aps: {charges, reloadSec, vsCE, vsKE}, slat: vsCE }
WeaponDef { type: KE|CE|HE|SmallArms, pen@0m, penFalloffPer100m (KE only), damage,
            accuracyStatic, accuracyMoving, range, rof, ammoPerShot, suppression, heRadius }
```
Resolution per hit (all in the sim core, deterministic RNG):
1. **Hit roll:** accuracy (static/moving, range, target size, target moving, crew shock), then hit/miss. A miss can still produce near-miss suppression.
2. **Facing:** angle from the shooter, or the incoming vector for top attack, relative to hull yaw. That selects the front/side/rear/top band (using ±45° or configurable arcs).
3. **Active defence:** APS rolls an intercept if it has charges. ERA reduces CE pen.
4. **Penetration:** `effPen - armour = margin`. If margin is 0 or less, apply a small chip damage (or none) and a suppression/"shocked" chance. If margin is above 0, `damage = base * curve(margin)`.
5. **Crit roll on penetration** (weight table by facing and margin):
   - Front: gun/optics damaged, driver hurt (slower), turret jammed
   - Side/rear: engine (slow, then immobilised), tracks (immobilised, repairable in the field), ammo cook-off (chance scales with ammo remaining, meaning instant kill), fuel fire (damage over time)
   - Top (artillery, top-attack ATGM, FPV): engine deck/crew, high cook-off chance
   - Crew casualty: reduces reload and accuracy. With 0 crew the vehicle is abandoned and can be recrewed.
6. **HP** remains as a coarse "structural" pool so balance stays tractable.

Why this level: it shows on a tooltip, AI can reason about it (attack the flank, use top-attack against MBTs), balance lives in spreadsheets (which suits a data engineer), and no per-vehicle armour geometry is needed. Geometric raycasts against hit-zones can be added later for just the crit-location choice if desired.

### 3.3 Modern-specific features worth including [design]
- APS/ERA/slat (Broken Arrow proves they make interesting counter-play). **[verified]**
- Thermal optics vs smoke: smoke blocks visual LOS but not thermal (or partially). This makes optics a data field.
- Top-attack munitions (Javelin, NLAW overfly, FPV drones, DPICM/SADARM) hit `top_*` armour.

---

## 4. Helicopters and air

### 4.1 Altitude layers [verified concept, design detail]
- Broken Arrow: helicopters can fly **nap-of-the-earth**, lowering altitude to hide behind terrain and break LOS. The trade-off is lower speed and exposure to ground vehicles and infantry. The recommended tactic is to pop up, strike, and drop back down. SHORAD is very deadly to helicopters but less mobile, which creates cat-and-mouse play. Countermeasures (flares) have limited uses and can't stop shells already in flight. Helicopters have limited ammo and must land to resupply, which makes them vulnerable to artillery. **[verified]**
- Armored Brigade II models helicopter "running fire": pop-up-and-peek attacks at speed, flares, and a sideslip-dive exit. **[verified]**

Recommended states (sim core):
```
AirLayer: Landed (0 m) | NOE (~10-30 m, follows heightfield + obstacle clearance) | Low (~100 m) | High (~500 m+)
```
- LOS checks use the unit's layer height. NOE units are masked by terrain and forest, while higher layers see further and are seen further.
- Weapon envelopes: small arms and AAA hit NOE/Low. MANPADS hit Low (and NOE only with an acquisition penalty). SAM radar systems hit Low/High but **cannot see** NOE behind terrain. Fighters engage High/Low.
- Movement: helicopters use a 3D kinematic mover (accel, max speed per layer, hover, turn on the spot). No flight model. Altitude is the max of layer height and terrain plus clearance, smoothed.
- Downwash: purely cosmetic (dust/grass/water VFX, plus a small suppression or visual-signature bonus to spotting when landing in dusty terrain). Do not simulate it.

### 4.2 Transport, landing zones and fast-rope [design, informed by Broken Arrow]
- Broken Arrow carriers range from one squad (Mi-24/35) to four squads plus vehicles/supplies (CH-47), and the Mi-26 can **sling-load** vehicles. **[verified]**
- Implement `TransportComponent { capacitySlots, allowedCargoClasses, slingLoad }`.
- **Landing zone validation:** slope under limit, clearance radius free of trees and buildings (query a precomputed "LZ-valid" grid layer), and not water. If invalid, auto-pick the nearest valid cell. For "hover insert" types, allow **fast-rope** in no-LZ areas: disembark time is longer, the helicopter must hover at NOE, and it can't drop vehicles.
- Embark/disembark is a timed state (e.g. 3-6 s) during which the helicopter is Landed or hovering and very vulnerable. This is the core risk/reward.
- Helicopter resupply happens at a **FARP** (engineer-built or deck-deployed), which ties the air system into logistics.

### 4.3 Fixed-wing
- Model as **off-map call-ins/sorties**. The aircraft spawns at a map edge, flies a scripted attack profile (run-in heading, release point, egress), and returns off-map to rearm on a timer. Broken Arrow aircraft return to base to rearm when out of flares or ordnance. WARNO uses the same sortie loop. **[verified for Broken Arrow]**
- Armored Brigade II's loft-bombing approach is low at up to 300 m/s, pulls up about 30°, releases around 600 m, and dives out. It is hard to hit but inaccurate, and targets terrain points. SAMs like SA-8 can still threaten it. Airspace can extend beyond the map edge with a buffer zone. **[verified]**
- Mission types: CAS (guns/rockets/bombs, LGBs with a laser designator from recon), SEAD (anti-radiation vs active SAM radar), and CAP/air superiority (engage enemy aircraft).
- Air units don't need pathfinding beyond waypoint splines. They are targets for AA and use a `Countermeasure` pool.

### 4.4 Air defence interaction [design]
- AA entity: `radar (active, detectable by SEAD) | IR (passive)`, `minAlt/maxAlt layer`, `range`, `reaction time`, `missiles in flight`.
- Missiles are projectiles with a guidance model (proportional-navigation-lite, or simply a "homing with turn-rate limit"). Each flare launch gives a per-missile decoy roll.
- Radar AA "emitting" reveals it on the enemy's map for a short time, which drives SEAD and EW gameplay.

---

## 5. Artillery

### 5.1 Patterns in shipped games
- WARNO: mortars are accurate at medium range and degrade past their average range. Howitzers stay accurate along their trajectory to long range but have long aiming times. MLRS saturate large areas but with poor precision, since the vehicle moves as rockets launch. MLRS are slow to aim. Mortars and howitzers fire smoke. **[verified]** WARNO also has a player-controllable counter-battery behaviour. Players have reported it changing so that only one gun answers. **[community]**
- Broken Arrow: several bombardment patterns (pinpoint through creeping barrage). Recon units spot for artillery and laser-designate for airstrikes. Support units should stay behind the front because they are vulnerable once spotted. **[verified]**
- Antistasi (Arma 3 mod) counter-battery: each shot adds to a per-position "reveal" chance pool. Moving more than 300 m resets it. If the pool roll succeeds, the position is revealed and counter-fire can follow. **[verified]** This is a neat, simple **shoot-and-scoot** incentive.

### 5.2 Recommended model [design]
- **FireMission** object: `{ shooterIds | offMapAsset, targetPoint|targetArea, pattern (point, line, area, creeping), shellType (HE, smoke, illum, DPICM, guided), rounds, rate }`.
- **Requirement to fire indirect:** the target point must be *visible to any friendly* (spotter, FO, drone, recon), **or** be a pre-registered target. Otherwise the mission is allowed with a large dispersion penalty ("map-grid fire"). This makes forward observers and drones valuable.
- **Aim time:** setup time when stationary and deployed (SP guns short, towed long), then the first round.
- **Projectile in flight:** time of flight = f(range, gun type), with simple ballistic arcs for visuals. The sim only needs the impact time and point. Flight time matters for gameplay: a moving target can escape, and a whistle/telegraph decal gives counter-play.
- **Dispersion:** sample an elliptical bivariate normal around the aim point, with the long axis along the gun-target line. σ scales with range and gun type. It shrinks with consecutive rounds on the same target ("adjusting fire"), with a FO present, and with guided rounds (Excalibur/Krasnopol need a designator).
- **Effects:** HE has a blast radius with damage falloff, suppression in a larger radius, and hits top armour for vehicles (so a direct hit can kill light armour and crit MBTs). Smoke places a LOS-blocking volume with a lifetime. DPICM gives area top-attack bomblets.
- **Counter-battery:** each salvo adds to the battery's `exposure` value. Enemy CB radar units (or simply sound ranging, with less accuracy) roll per salvo to create a **position estimate** (fuzzy circle shrinking with more shots). Moving resets exposure (Antistasi-style). Units with CB radar plus available guns can auto-fire on the estimate ("auto counter-battery" toggle).
- **On-map vs call-in:** both create the same FireMission. Off-map assets (e.g. division artillery, a 155 mm battery, or a strike) have a cooldown and a supply cost, and cannot be counter-batteried. On-map batteries are cheaper, flexible and vulnerable. Start with on-map, because it's more engaging and simpler for logistics. Add call-ins as commander abilities later.

---

## 6. Drones

Modern relevance is high. Reporting from Ukraine describes an ongoing contest between FPV drones and jammers, including fiber-optic-controlled drones that are immune to RF jamming, and vehicles retrofitted with cages and counter-drone kit. **[sources: IEEE Spectrum, National Interest, TWZ, Army Recognition; headlines verified, articles not fetched in detail]** Broken Arrow itself includes drones only lightly: as recon units, plus special-forces drone tech, with no published detail. **[verified]** This is an opportunity for differentiation, but keep the model coarse.

### 6.1 Recommended archetypes [design]
| Archetype | Sim representation | Counters |
|---|---|---|
| **Recon UAV** (Raven/Orlan class) | Air unit in its own `Drone` layer (low, small radar signature), long endurance timer, strong optics, may designate for artillery or LGBs; returns to operator to recharge | SHORAD, small arms (low chance), EW field (link loss means it returns home or drifts), weather |
| **FPV / loitering munition** (FPV, Switchblade, Lancet) | Consumable launched by an operator squad/vehicle. Flies at a set speed; guided like a slow missile; seeks a target; attacks top/rear armour with CE warhead | EW field (jam chance per second inside the field, unless `fiberOptic`), cages/slat (CE pen reduction), APS, AA guns, shotgun-armed infantry (close range) |

- **EW as area fields:** `EWJammer { radius, strength, bands }`. Each sim tick, drones inside roll link loss (strength x distance falloff). Jammers emit, so they are detectable and can be targeted by anti-radiation munitions or artillery. Use a **coarse influence grid** (e.g. 25-50 m cells) for cheap lookups.
- **Operator dependency:** an FPV needs an operator with `controlRange` and LOS-free radio range (or relay). Killing operators stops the drone threat. This is good counter-play.
- **Spotting:** drones are small and hard to spot (low visibility value), and audible within short range (reveal at a short radius).
- **Balance caution:** FPVs can trivialise armour. Gate them via cost, supply (each drone is ammo), operator limits, EW prevalence and flight time.

---

## 7. Engineers and construction

### 7.1 References
- Squad: the FOB centres on a **radio** that is a spawn point within about 30 m and can be destroyed by one player with explosives. A HAB adds spawning. The ammo crate rearms and repairs some vehicles. Defences include sandbags, walls, HMGs, AT emplacements and mortars. **Logistics trucks carry 1,000+ supply** from main to FOB and need escort. There are separate build, ammo and (some maps) fuel supply types. **[verified, community wiki]**
- Wargame: FOBs are immobile, large-supply buildings placed only at deployment. **[verified]**
- Men of War 2 / Gates of Hell / CoH: engineers dig trenches, place sandbags, wire, tank traps and mines, repair vehicles, and build bridges in some missions. CoH engineers also do field repairs and minesweeping. **[general; Men of War 2 article could not be fetched]**

### 7.2 Recommended design [design]
- **Construction as a two-step process:** (1) place a *blueprint ghost* (free, instant), then (2) engineers plus **delivered supply** progress it (`buildPoints` per second per engineer). Supply must exist at the site, either from a truck in radius or an FOB in range. This ties engineering to logistics and makes trucks targets.
- **Buildables (tiers):**
  - Field: foxholes and trenches (a cover modifier for infantry, hull-down for vehicles in a "vehicle revetment"), sandbags, concertina wire (blocks infantry), tank traps/hedgehogs (block vehicles), AT and AP minefields (hidden; detectable by engineers and recon), smoke, demolition charges (bridges, buildings).
  - Structures: **FOB** (supply depot node, repair/rearm radius, reinforcement point, small build radius), **FARP** (helicopter rearm/refuel), field hospital/aid station, AA site, observation post, CB radar site.
  - Bridges: AVLB vehicle bridge (deploy over gaps of up to N m in seconds), pontoon bridge (slow build, lets heavy vehicles cross). Bridges have `weightClass` limits.
  - Repair: engineers or repair vehicles fix crits (tracks first), restore HP at a supply cost, and recover immobilised vehicles (ARV tows).
- **Placement on uneven terrain:**
  - Snap to a **build grid** (e.g. 2 m). Test the footprint's height samples: max slope and max height delta under a threshold. Show a green/red ghost.
  - For valid placements, **don't deform terrain**. Use a foundation mesh that extends below ground (skirt) and align the yaw only, keeping it upright. Small props (sandbags) can align to the terrain normal. Trenches are visually done with decals plus a mesh "lip". Gameplay cover is a sim attribute, not real geometry. True runtime heightfield deformation in UE5 (landscape edit at runtime) is costly and risky. Defer it, or fake it with Runtime Virtual Texture decals.
  - Linear objects (wire, trench lines, sandbag walls) use **drag-to-place splines** that segment into grid pieces, each validated individually.
  - Placed structures update the **pathing cost grid** and the **LOS/cover grid** incrementally (dirty-region rebuild).

---

## 8. Logistics model

### 8.1 How others do it
- **Wargame/WARNO (tactical):** supply is a single pool. Units have ammo, fuel and HP. FOBs (about 16k supply in Wargame, placed only at deployment) refill **supply trucks** (cheap, small capacity) and **supply helicopters** (larger capacity, conspicuous, best as mobile FOBs). Supply vehicles must be stopped to resupply, and repair, rearm and refuel can each be toggled off to conserve supply. **[verified]**
- **Steel Division 2:** similar truck/FOB structure at tactical scale. **[sources listed]**
- **Squad:** supply types (build, ammo, fuel) are hauled to FOBs, and the FOB radio is the vulnerable node. **[verified]**
- **Supreme Ruler (strategic):** supply is **projected** from sources (cities, bases, depots) with **distance decay** that is faster in rough terrain. A hex takes the max of any source in range. Roads and rails carry and amplify supply. Depots stack. Units consume more in enemy territory and when using heavy weapons. Out-of-supply units fight badly or freeze until resupplied by trucks or aircraft. **[verified]**
- **Hearts of Iron IV (strategic):** a capital hub sends supply via **railways** (capacity by rail level) to **supply hubs**. Hubs feed nearby provinces, with range and throughput extended by **trucks** (motorisation), which are consumed. When demand exceeds a hub's cap, divisions lose organisation. A supply map mode visualises flow and bottlenecks, and "upgrade bottlenecks" fixes the weakest rail link. Trains carry the bulk, and trucks do the last mile. Shortfalls are split evenly among divisions on the hub. **[verified]**
- **Battleplan (Slitherine):** supply is a mix of ammo, fuel and food. Consumption is low at idle and high when moving or fighting. Fixed **hubs** produce per hour into player-placed **depots** (a limited number). Depot-to-unit delivery speed depends on distance and terrain. Hubs and depots can be captured, and encircled units run dry and suffer attrition. **[verified]**
- **US Army "Flow Wars" NFcL model:** treats theatre logistics literally as a **network flow** problem. Nodes (ports, distribution points, zones) and edges (sea, air, land routes) have capacities. It computes a **max-flow sustainment** figure, flags chokepoints, and is wargamed by disrupting nodes and re-solving. **[verified]** This is real validation that a flow-network model is the right abstraction.
- **Anti-pattern - Foxhole:** fully player-driven hauling and production. About 1,800 logistics players signed an open letter and staged a "logistics strike" over how the role plays. **[verified]** Lesson: **don't make players manually ferry boxes as the core loop.**

### 8.2 Recommended design: "Supply graph, automated flow, contested edges" [design]

**Resource:** one primary currency, `Supply` (abstract tonnes). Optionally split later into `Ammo` and `Fuel` if playtests show depth. Start with one.

**Graph:**
```
Nodes:  Source (map-edge entry / airfield / rail head; fixed rate per minute)
        Depot  (FOB, FARP, captured town; storage cap, throughput cap, service radius)
        Mobile depot (supply truck, supply helo; small storage, moves)
        Consumers (units: ammo/fuel/HP pools)
Edges:  Road / offroad / air corridor segments derived from the path graph
        capacity = f(road quality, bridges intact, convoy count)
        risk     = f(enemy vision / fire along route)
```

**Flow each logistics tick (e.g. 1-2 s, sim core):**
1. Units in a depot's service radius (or within a stationary supply truck's radius) **pull** from it at a resupply rate, prioritised by the user's toggles (rearm/repair/refuel, Wargame-style).
2. Depots below their *target stock* raise **demand**. A **logistics planner** (your max-flow / min-cost-flow solve on a small graph of about 10-50 nodes, which is cheap) assigns **automated convoys**: spawned supply trucks with real sim presence that drive real paths and can be ambushed. The player can override (manual truck control), but doesn't have to.
3. Convoy throughput is bounded by edge capacity (a blown bridge cuts an edge, and the graph re-solves).
4. Depots project a **"supplied" overlay** (heatmap with distance decay, Supreme Ruler-style) so players read their supply state at a glance. This is the HOI4 supply map lesson.

**Out-of-supply effects (gradual, readable):**
- Ammo is per unit (rounds per weapon). At 0 the weapon can't fire. Below 25%, AI conserves ammo (fires only at good targets).
- Fuel: low fuel slows the vehicle, and at 0 it is immobile (can still shoot).
- Units beyond any depot's radius for N minutes take a morale/suppression-recovery penalty. No HP attrition at tactical scale.

**Why it's fun, not tedious:**
- The player's decisions are **where to put FOBs, how to protect routes, and when to interdict the enemy's**. Truck driving is automated by default.
- Enemy logistics is a **target**: the AI and the player can compute min-cut edges, such as bridges, crossroads or the FOB, and hit them with artillery, drones, helicopter raids or SF. That's the gameplay of "Flow Wars" in miniature.
- Visual clarity: flow lines on the map (thickness = throughput, red = interdicted).

**Data engineer angle:** this is literally a small DAG/flow pipeline. Nodes have storage (buffers), edges have throughput (bandwidth), and consumers have demand. Code it as a pure function `step(graph, demands, dt) -> (flows, newStocks)` in the sim core. Unit-test it like a data pipeline, and visualise it in an editor debug overlay. Max-flow with Edmonds-Karp or push-relabel on under 100 nodes runs in microseconds.

---

## 9. Phased build order [design]

Each phase ends with a playable slice. "Sim" = engine-agnostic core. "Vis" = UE5 layer.

| Phase | Deliverable | Notes |
|---|---|---|
| **P0 - Movement** | Sim: heightfield, cost grid, A*, kinematic wheeled+tracked movers, turn plans, local avoidance. Vis: hull alignment, wheel/track visuals, selection, orders | Stress-test 200-500 vehicles headless and in-engine early (per the UE forum advice) |
| **P1 - Direct fire** | Turrets, LOS/spotting, hit roll, facing armour, KE/CE pen, HP, crits (mobility/firepower/crew/ammo), smoke | Data tables in CSV/JSON; spreadsheet-balanced |
| **P2 - Supply v1** | Unit ammo/fuel pools, static FOB, manually-driven supply trucks, resupply radius, out-of-supply effects | Already playable as a mini-WARNO |
| **P3 - Artillery** | Mortars + SP howitzer, FireMission, spotting requirement, dispersion ellipse, flight time, smoke, CB exposure | Needs P1 LOS |
| **P4 - Engineers** | Blueprint placement on uneven terrain, build-with-supply, sandbags/wire/mines/traps, repair, FOB construction | Ties P2 and P3 together |
| **P5 - Supply graph v2** | Depot graph, automated convoys, flow solver, overlay, bridges as edges, interdiction | The "signature" system |
| **P6 - Helicopters** | Altitude layers, NOE masking, transport embark/disembark, LZ validation, FARP, MANPADS/SHORAD | |
| **P7 - Fixed-wing & AD** | Off-map sorties, attack profiles, SAM radar emissions, SEAD, flares | |
| **P8 - Drones & EW** | Recon UAV, FPV/loitering munition, operators, EW fields, cages | |
| **P9 - Polish** | APS/ERA, bridgelayers, call-in arty, AI use of min-cut interdiction | |

---

## 10. Risks

| Risk | Impact | Mitigation |
|---|---|---|
| Temptation to use Chaos physics for vehicles "for realism" | Nondeterminism, steering bugs, perf collapse | Kinematic sim; physics only for wreck debris/cosmetics |
| Vehicle pathing feels bad (reversing oddly, donuts, traffic jams) | Players hate it most (Relic patched this repeatedly in CoH3) | Copy Relic's split: A* plus turn plans; prefer forward; no road preference by default; build debug viz early |
| Armour model becomes a War Thunder rabbit hole | Months lost, unbalanceable | Tabular facings plus crit tables; no geometric armour in v1 |
| Air units trivialise ground play (or are useless) | Balance | Strong SHORAD/MANPADS, limited ammo, rearm loop through FARP/off-map, cost |
| Drone/EW meta overwhelms armour | Balance | Consumable cost, operator limits, EW fields, cages; add late (P8) |
| Logistics becomes tedium (Foxhole lesson) | Players disengage | Automate convoys; player decisions are placement and protection; clear overlay |
| Runtime terrain deformation for trenches/craters | UE5 Landscape edits at runtime are expensive and complex | Decals/RVT plus meshes; sim-side cover attributes |
| Determinism for multiplayer (lockstep) | Desyncs | Fixed-point or carefully controlled float in sim, seeded RNG, no engine physics in sim; decide MP model early |
| Scale (hundreds of vehicles plus projectiles) | FPS | Sim in plain C++ with SoA/ECS; Mass or ISM rendering at distance; LODs; projectile pooling |
| Authenticity disputes over real equipment stats | Community noise (PC Gamer flagged the War Thunder-style "leaked documents" risk for Broken Arrow) | Use abstracted integer stats; fictionalised designations optional |

---

## 11. Sources

Ground vehicles / engine
- Unreal forums - Vehicles in RTS: https://forums.unrealengine.com/t/vehicles-in-rts/774180
- Unreal forums - Optimising many Chaos wheeled vehicles: https://forums.unrealengine.com/t/how-to-optimize-large-numbers-of-chaos-wheeled-vehicle-pawns/1805421
- Async Chaos fleet write-up (dev.to): https://dev.to/fgrenoville/from-one-car-to-a-fleet-asynchronous-physics-in-ue5-that-scales-with-multithreading-44ol
- UE Chaos Vehicles docs: https://dev.epicgames.com/documentation/ja-jp/unreal-engine/chaos-vehicles
- RTS Unit Template (Mass + GAS, 250 units claim): https://forums.unrealengine.com/t/rts-unit-template-a-multiplayer-rts-framework-for-ue5-mass-entity-gas-250-units-60fps/2735388
- Mass AI crowds tutorial: https://forums.unrealengine.com/t/community-tutorial-designing-scalable-crowds-with-mass-ai-a-comprehensive-ue-guide/2686225
- Relic - CoH3 1.6.0 Pathfinding Improvements: https://coh3.companyofheroes.com/1-6-0-pathfinding

Armour / damage
- Broken Arrow Dev Diary #1 - Ground Combat Vehicles: https://www6.slitherine.com/news/broken-arrow-dev-diary-1-ground-combat-vehicles
- Wargame: Red Dragon AP damage discussion (community formulas): https://steamcommunity.com/app/251060/discussions/0/1698293255133608347
- WARNO tanks guide: https://www.magicgameworld.com/warno-the-ultimate-guide-to-tanks/
- War Thunder ground vehicle modules (reference for full component models): https://wiki.warthunder.com/mechanics/4775-ground-vehicle-modules
- War Thunder Ground Forces Damage Model dev diary: https://warthunder.com/en/news/384-Developers-Diaries-Ground-Forces-Damage-Model-Part-2-en

Air
- Broken Arrow Dev Diary #2 - Helicopters: https://www6.slitherine.com/news/broken-arrow-dev-diary-2-helicopters
- Broken Arrow survival guide: https://www6.slitherine.com/news/broken-arrows-survival-guide
- Armored Brigade II Dev Diary #6 - Air Support: https://www.matrixgames.com/news/armored-brigade-ii-dev-diary-6-air-support
- Armored Brigade II Dev Diary #7 - Air Assault: https://www.slitherine.com/news/armored-brigade-ii-dev-diary-7-air-assault
- PC Gamer - Broken Arrow preview: https://www.pcgamer.com/broken-arrow-is-a-convincing-attempt-at-a-modern-warfare-rts
- WARNO Steam page: https://store.steampowered.com/app/1611600/WARNO/

Artillery
- WARNO artillery guide: https://www.magicgameworld.com/warno-artillery/
- WARNO counter-battery discussion: https://steamcommunity.com/app/1611600/discussions/0/604141771964929723
- Antistasi counter-battery mechanic: https://official-antistasi-community.github.io/A3-Antistasi-Docs/reference_guide/concepts_info/concepts/counter_battery_fire.html
- Shoot-and-scoot (background): https://en.wikipedia.org/wiki/Shoot-and-scoot

Drones / EW (real-world context)
- IEEE Spectrum - Ukraine's killer drones vs jamming: https://spectrum.ieee.org/ukraine-killer-drones
- National Interest - FPV drone jammers: https://nationalinterest.org/node/212144
- TWZ - Fiber-optic controlled drones in EW exercise: https://www.twz.com/air/fiber-optic-wire-controlled-drones-featured-in-navy-electronic-warfare-exercise.md
- Army Recognition - Bradley counter-drone upgrades: https://www.armyrecognition.com/focus-analysis-conflicts/army/conflicts-in-the-world/russia-ukraine-war-2022/ukraine-s-us-donated-m2a2-bradley-ifvs-upgraded-with-extra-armor-counter-drone-solution

Engineers / construction
- Squad FOB and rally system: https://guildorder.com/games/squad/wiki/fob-and-rally-system
- CoH Engineer Squad wiki: https://companyofheroes.fandom.com/wiki/Engineer_Squad
- Men of War 2 fortifications (Prima): https://primagames.com/gaming/how-to-dig-trenches-and-build-fortifications-in-men-of-war-2

Logistics
- Wargame wiki - Logistic: https://wargame.fandom.com/wiki/Logistic
- Steel Division wiki - GMC Supply: https://steeldivision.fandom.com/wiki/SD:GMC_Supply_(US)
- Supreme Ruler - Supply Model: https://supremeruler.gamepedia.com/Supply_Model
- HOI4 supply guide (Gamer Empire): https://gamerempire.net/?p=63427
- PCGamesN - HOI4 supply with trains: https://www.pcgamesn.com/hearts-of-iron-iv/supply-trains
- HOI4 Dev Diary - Traiiiiins: https://forum.paradoxplaza.com/forum/developer-diary/hoi4-dev-diary-traiiiiins.1489330/
- Battleplan Dev Diary #4 - Supply: https://www6.slitherine.com/news/battleplan-dev-diary-4-supply
- US Army - Flow Wars (NFcL network-flow logistics model): https://www.army.mil/article/282470/flow_wars_wargaming_logistics_networks_in_a_military_tug_o_war
- PC Gamer - Foxhole logistics strike: https://www.pcgamer.com/uk/logistics-players-in-mmo-wargame-foxhole-go-on-strike/
- NME - Foxhole logistics strike feature: https://www.nme.com/features/how-a-logistics-strike-in-foxhole-created-a-war-like-no-other-3163884

Notes on verification: several pages (HOI4 dev diary forum, CoH2.org crit thread, Prima MoW2 page) were blocked by bot checks or fetch errors. Claims about them come from secondary summaries or general series knowledge and are labelled. The Wargame damage formulas are community reverse-engineering, not developer-published.
