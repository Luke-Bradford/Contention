# Spike 04 - Combat VFX, Environment/Weather, Audio

Status: research complete (2026-12-05). Engine assumption: Unreal Engine 5 (Unity 6 noted as alternative).
Verification note: versions and licensing were checked against vendor pages/news in Dec 2026. Items marked
"(unverified)" are from general engine knowledge and should be confirmed when we build the prototype.

---

## 1. Summary & recommendation

**Recommendation: UE 5.8 (current stable, released June 2026) with Niagara + Niagara Data Channels for all
combat VFX, built-in Sky Atmosphere / Volumetric Clouds / Exponential Height Fog driven by Ultra Dynamic Sky +
Ultra Dynamic Weather (Fab), Lumen (consider Lumen Lite) with MegaLights for muzzle flashes/flares/fires, and
native UE audio (MetaSounds + Sound Concurrency + submixes) instead of Wwise/FMOD for v1.**

Key points:

- **The whole problem is "many cheap things", not "one beautiful thing".** An RTS with thousands of shooters
  must treat VFX like data: one GPU simulation per effect *type* (fed by Niagara Data Channels or an
  instanced-mesh tracer manager), never one actor/component per bullet. This architecture decision must be made
  in the first prototype; retrofitting is expensive.
- **Gameplay and visuals are separate layers.** Smoke-blocks-LOS, weather-reduces-visibility, mud-slows-tanks,
  and night-reduces-spotting are simulation rules (in C++/ECS/Mass). VFX only *display* them. Never raycast
  against particles.
- **Buy the environment layer, buy most source audio, build the combat-VFX "systems" ourselves on top of free
  Epic examples and a purchased flipbook library.** Claude can write the C++/HLSL plumbing (managers, pooling,
  data channel writers, scalability rules); the human does the in-editor tuning.
- **Audio middleware is not needed for v1.** UE's native audio (MetaSounds, concurrency, attenuation, submix
  effects, Audio Gameplay Volumes) is sufficient and keeps everything in one codebase that Claude can script.
  Wwise remains the upgrade path if the mix becomes unmanageable (free under $250K budget).
- **Upgrade cadence:** stay on 5.8 for the prototype; UE 5.9 is in preview (Nov 2026) with relevant features
  (Lumen World Cache, voxel OIT for smoke/particle sorting, in-editor MCP server for AI agents). Re-evaluate
  when 5.9 ships.

Rough "buy" budget for this spike's scope: ~USD 300-600 (sky/weather, flipbook smoke/explosion pack, 1-2 SFX
libraries), plus optional EmberGen Indie (USD 300 first year) if we bake custom smoke.

---

## 2. VFX approach

### 2.1 Unreal Niagara (recommended)

- **Niagara** is UE's node-based particle system with CPU and GPU simulation, ribbons, mesh particles, sprite
  particles, light renderers, collision against the depth buffer / distance fields, and Simulation Stages.
- **Niagara Data Channels (NDC)** are the key feature for an RTS. Game code (or other Niagara systems) writes a
  small payload (position, normal, surface type, caliber, etc.) to a channel; a single *listener* system per
  region consumes all entries and spawns the particles. Epic's docs describe this exactly for burst effects like
  impacts, where spawning a separate system per hit is costly, and note significant performance gains.
  - **Islands** mode partitions the world: each island gets one listener system, spawned when an event lands
    inside its bounds, with configurable extents and pool size. Listeners use "Complete if Unused" so idle
    islands shut down. This maps neatly onto RTS battle areas.
  - A batch-write Blueprint/C++ path exists for writing many entries per frame. Some forum reports show quirks
    (initialising batch-spawned particles, island particle caps), so build a test map early.
- **Niagara Effect Types + Scalability** (per-platform/quality budgets, max instance counts, distance/visibility
  culling, significance handlers) give us effect LOD by distance and importance - see section 10.
- **Pooling:** Niagara components support auto-pooling (`PoolingMethod` on SpawnSystemAtLocation) for the
  remaining "one system per event" effects (big explosions, burning wrecks).
- **Lightweight / stateless emitters** (shown in Epic's free examples pack) are cheaper for simple bursts.
- **Free starting point:** Epic released a free *Niagara Examples Pack* on Fab for UE 5.7 with 50+ systems,
  including explosions, fire, smoke, sparks, bullet impacts, tracers, an auto-fire system and an NDC system that
  handles all impacts/footprints of an island in one system. Systems are pre-configured with effect types and
  scalability groups. This is the ideal template library for Claude to study and extend.
- **MegaLights** (production-ready in 5.8) now supports Niagara particle shadows (added in 5.7) and allows many
  shadow-casting dynamic lights - relevant for muzzle flashes, fires and flares.

### 2.2 Unity 6 VFX Graph (alternative)

- VFX Graph is GPU-only, node-based, with Shader Graph integration, GPU events, depth-buffer collision (now in
  URP via the camera buffer), a built-in profiling panel (Unity 6 / VFX Graph 17), and **six-way lighting** for
  baked smoke. Unity 6.3 is the current LTS.
- It is capable, but there is no direct equivalent to NDC's "one sim for all impacts of a type" out of the box;
  you would build it with GPU events / GraphicsBuffers. HDRP's volumetric clouds/fog are good but Unity lacks a
  marketplace sky/weather product as mature as Ultra Dynamic Sky for photoreal UE.
- Verdict: viable, but UE gives more out-of-the-box photoreal environment and RTS-scale VFX tooling.

---

## 3. Tracers / impacts at scale

### 3.1 Design rule

Simulation decides *who shot whom and whether it hit*; VFX gets a **fire event** (muzzle pos, target/impact pos,
weapon class, tracer flag, time). Bullets are not physics objects. Most RTS shots are resolved instantly
(hitscan or analytic ballistic arc), with the visual tracer flying independently.

### 3.2 Tracer rendering options (cheapest first)

1. **GPU tracer pool via Niagara Data Channel** - one "Tracers" channel; each entry = start, end, speed, colour,
   width. A single GPU emitter spawns a stretched sprite or short ribbon per entry and kills it on arrival.
   Thousands of tracers per frame cost roughly one draw call per renderer. **Recommended default.**
2. **Instanced Static Mesh / HISM tracer manager** - a C++ manager owning one ISM of an emissive capsule mesh;
   update per-instance transforms each frame (or better: write start/end/time into per-instance custom data and
   animate entirely in the vertex shader, so CPU only touches instances when spawning). Good fallback if NDC
   proves awkward; fully deterministic and easy for Claude to write.
3. Per-shot Niagara components - only for hero effects (tank main gun, ATGM smoke trails).

Tracer realism tips: only every Nth round is a tracer (real belts use roughly 1 in 4-5); use emissive HDR
colour + bloom rather than lights; add a light only for the muzzle flash, and only for nearby/important units.
Ricochets: spawn a second, short, randomly deflected tracer from the impact event at low probability (hard
surfaces, shallow angle).

### 3.3 Impacts

- Use one NDC per impact class (dirt, concrete, metal, water, armour-spark, flesh-less "hit" puff). Payload:
  position, normal, physical-material ID, calibre scale.
- Surface type comes from the simulation's terrain/material lookup (Physical Material on traces, or a
  material-ID texture lookup for the ground), not from per-particle collision.
- Aggressively cap: at RTS zoom, a puff of dust per *burst* reads the same as one per *round*.

### 3.4 Decals for impacts and craters

- **Deferred decals** (DBuffer decals) are fine for a few hundred; for thousands, use **Mesh decals** or
  **Runtime Virtual Texturing (RVT)**: render scorch marks / craters into the terrain's virtual texture once,
  so they cost nothing after being written ("write once, persist forever"). (RVT approach: unverified at our
  scale - prototype it.)
- Niagara can emit decal-like particles (Niagara decal renderer, UE 5.3+ (unverified version)) for short-lived
  marks.
- Fade and recycle: hard cap on live decals, oldest-first recycle; persistent marks go into RVT.

### 3.5 Deformable terrain / craters

| Option | Cost | Notes |
|---|---|---|
| Decal + normal-map crater (RVT) | Low | Visual only; no geometry change. Best default for small arty. |
| Crater mesh stamp (Nanite mesh with blend-to-terrain material) | Low-Med | Pre-made crater meshes placed at impact; reads as real geometry from RTS height. Recommended for medium/large shells. |
| Runtime Landscape heightmap edit | High | Possible via render-target-driven displacement / Landscape edit layers at runtime; collision/nav update is costly. Not recommended for v1. |
| Mesh Terrain (UE 5.8, experimental) | Unknown | Full 3D mesh terrain; experimental, and forum reports say Water plugins don't yet work with it. Do not depend on it. |
| Voxel plugins (e.g., Voxel Plugin) | High | Real deformation but big perf/workflow cost. Overkill for an RTS. |

Gameplay effect of craters (cover for infantry, slow for vehicles) should be a simulation-side "crater
field" grid, independent of the visual.

---

## 4. Smoke & fire

### 4.1 Rendering approaches

| Approach | Look | Cost | Use for |
|---|---|---|---|
| **Flipbook sprites with six-way (6-way) lightmaps** | Very good, responds to sun/night lighting | Low | Default for all smoke: plumes, smoke screens, dust, explosions |
| Niagara Fluids (Gas 2D/3D grid sim) | Excellent, real sim | High (GPU grids) | Hero shots, cinematics, maybe 1-3 instances near camera |
| Heterogeneous volumes / sparse volume textures (VDB-baked) | Excellent | Med-High | Large static plumes (burning oil depot), unverified at scale |
| Mesh-based / volumetric fog particles (Volumetric Fog material on particles) | Good soft fill | Med | Ground haze, smoke-screen fill under sprites |

- **Six-way lighting**: smoke flipbooks carry lighting from six directions baked into textures, so the sprite
  reacts correctly to a moving sun, muzzle flashes and night lighting. Unity ships it natively in VFX Graph;
  in UE it is a material function (community-solved, and included in many Fab packs).
- **Niagara Flipbook Baker** (built in) can bake Niagara Fluids sims into flipbooks - a free path to custom
  smoke textures.
- **EmberGen (JangaFX)**: real-time volumetric fire/smoke/explosion tool that exports flipbooks (incl. six-way
  / motion vectors) and VDBs. Indie licence (revenue or budget under USD 1M/yr): **USD 300 first year,
  permanent licence, USD 180/yr optional maintenance**; Elemental Suite (EmberGen, GeoGen, LiquiGen, IlluGen)
  USD 525 first year. Only buy if purchased packs don't cover our look - an artist-skill tool, not a coder tool.
- Sorting: overlapping translucent smoke is a known sorting/overdraw issue. UE 5.9 preview adds an adaptive
  voxel-based order-independent transparency for smoke/particles - watch this.

### 4.2 Overdraw - the real cost

Large smoke screens from RTS camera height are full-screen translucent overdraw. Mitigations: fewer, larger,
well-shaped sprites; low-resolution translucency (Separate Translucency at reduced res); depth-fade; cull
smoke sprites that are inside other smoke; reduce particle count with distance but grow size to preserve
coverage.

### 4.3 Gameplay-linked smoke (smoke blocks line of sight)

- Implement smoke as **simulation objects**: a smoke cloud = list of spheres/capsules (or cells in a coarse
  2D/3D grid) with density that grows, drifts with wind, and decays over time.
- LOS check = ray vs. smoke volumes, accumulating optical depth; block when above threshold (partial
  smoke = reduced spot chance). Cheap with a spatial grid; deterministic (needed for multiplayer/replays).
- The VFX system reads the *same* cloud state each tick (position, radius, density, wind) via a Data Channel
  or Niagara user parameters, so what you see equals what blocks sight. Never use particle collision for LOS.
- Thermal view (section 6) should make most smoke transparent, which is a nice gameplay counter.

### 4.4 Fire and burning vehicles

- Burning wreck = persistent looping system: flame flipbooks + rising smoke plume + ember sparks + flickering
  point light (light only within a distance budget). Because wrecks are long-lived and numerous, give them a
  strict significance budget (e.g., top 20 nearest/most-important get full fidelity, the rest get a cheap
  smoke-column-only LOD, far ones are an impostor column).
- Secondary explosions (ammo cook-off) are scripted timed events on the wreck.

---

## 5. Weather & time of day

### 5.1 Built-in UE components

- **Sky Atmosphere** (physically based sky/sunset, aerial perspective), **Volumetric Clouds** (ray-marched,
  material-driven; costly - use lower sample counts at RTS view), **Exponential Height Fog** with **Volumetric
  Fog** (light shafts, local fog volumes), **Local Fog Volumes**, **Directional Light** (sun/moon), **Sky
  Light** (real-time capture). UE 5.8 adds experimental fog screen-space scattering that improves how fog,
  smoke and dust are lit.

### 5.2 Ultra Dynamic Sky (Fab) - recommended buy

- By Everett Gunther. One "Time of Day" value drives the whole sky; includes volumetric / 2D / static cloud
  modes, moon/stars, auroras, real sun/moon positions from lat/long/date, multiplayer support, and the bundled
  **Ultra Dynamic Weather** (rain, snow, lightning, wind, plus - per its documentation, unverified on the Fab
  page we fetched - material wetness/snow coverage, puddles and dust). Widely used, actively maintained.
- Price was not visible on the Fab page we fetched; historically about USD 50-ish (unverified). Alternatives
  exist (e.g., other sky/weather bundles on Fab), but UDS is the de-facto standard.
- Integration plan: treat UDS as the *visual* driver; our simulation owns a `WeatherState` (time, cloud cover,
  precipitation, wind vector, ground wetness, snow depth, visibility km) and pushes it into UDS each tick.

### 5.3 Wetness, snow, mud material system

- Use a **global material parameter collection** (Wetness, Puddles, SnowAmount, MudAmount, WindVector) read
  by a shared terrain/master material function. With **Substrate** (production-ready since 5.7) layered
  materials make wet/snow coating cleaner.
- Snow/mud **tracks** under vehicles: render-target "trail" texture around the camera (or per-tile) stamped
  from vehicle positions, read by the terrain material for displacement/normal/darkening. Classic technique,
  well documented in community tutorials; Claude can write the stamping code.
- Rain: GPU particles in a camera-relative volume (never world-wide), occluded by a top-down depth capture so
  rain doesn't fall indoors/under bridges. Splashes via depth-buffer collision.

### 5.4 Gameplay effects of weather (simulation layer)

| Weather | Visibility | Mobility | Other |
|---|---|---|---|
| Fog/heavy rain/snow | Spotting range multiplier (e.g., 0.3-0.7) | - | Air units grounded/limited; optics (thermal) partially restore |
| Rain over time | - | Ground wetness -> mud; wheeled > tracked slowdown, off-road penalty | Dust from vehicles suppressed |
| Snow depth | Slight | Speed penalty, track marks visible to enemy (fun mechanic) | - |
| Wind | Smoke drift direction/speed | - | Artillery dispersion, helicopter stability (optional) |
| Night | See section 6 | - | - |

Keep these as data tables (CSV/DataTable) so the product owner (data engineer) can tune them.

---

## 6. Lighting & night combat

### 6.1 Lumen vs baked

- **Baked lighting is incompatible with our goals** (dynamic day/night, destruction, moving smoke, weather).
  Use fully dynamic lighting.
- **Lumen** (software or hardware RT) gives dynamic GI and reflections. From RTS camera height Lumen's
  screen-space traces lose detail and large view distances are expensive; tune Lumen scene detail/view
  distance, and test both software and hardware ray-tracing modes on the target GPU.
- **Lumen Lite** (new in 5.8): Epic claims up to ~2x faster than Lumen High Quality while keeping most of the
  visual impact. Strong candidate as our default "Medium/High" setting given heavy VFX load.
- **UE 5.9 preview**: experimental Lumen World Cache (runtime path-traced lighting cache, needs HW RT) and
  experimental Ambient Lighting Volumes - re-evaluate once 5.9 ships.
- **Fallback**: Lumen off + Sky Light + distance field AO for a "Low" preset.
- **Virtual Shadow Maps** with Nanite for sun shadows; MegaLights for many local lights.

### 6.2 Night combat

- **MegaLights** (production-ready in 5.8): many dynamic, shadow-casting lights with low noise; perfect for
  muzzle flashes, fires, flares and illumination rounds. Still budget them: e.g., max N shadowed lights,
  everything else unshadowed or emissive-only.
- **Muzzle flashes**: emissive flipbook + very short light only for near/important units; at distance, emissive
  only (bloom sells it).
- **Illumination rounds / flares**: long-lived, slowly descending, swinging point/spot light with shadows,
  plus smoke trail. These are hero lights - always allowed shadows. Gameplay: temporary spotting bonus in radius.
- **Tracers at night** look spectacular with HDR emissive + bloom; no lights needed.
- **Thermal / night-vision view mode**: implement as a **post-process material** toggle plus a custom
  stencil/heat channel:
  - Each unit/vehicle writes a "heat" value (engine running, recently fired, burning) into a Custom
    Depth/Stencil value or per-instance custom data; thermal post-process maps heat to white-hot/black-hot palette,
    with smoke made mostly transparent and weather noise added.
  - Night vision: amplified luminance, green tint, noise/grain, bloom on light sources.
  - Gameplay: thermal-equipped units ignore darkness/most smoke penalties in the simulation.

---

## 7. Audio

### 7.1 Engine choice

| Option | Licence (Dec 2026) | Fit |
|---|---|---|
| **UE native (MetaSounds, Sound Cues, Concurrency, Attenuation, Submixes, Audio Gameplay Volumes)** | Included with UE | **Recommended v1.** Everything in-engine, scriptable by Claude, no extra tool. |
| **Wwise (Audiokinetic)** | Free "Indie" for production budgets up to USD 250K; Pro (up to USD 2M budget) USD 8,000 first platform; royalty option 1% of gross; GaaS tier free under USD 100K/month revenue | Best for very large, dense mixes (HDR audio, voice management, profiler). Upgrade path. |
| **FMOD Studio** | Free Indie for dev budget under ~USD 600K and company revenue under ~USD 200K/yr (third-party summary of fmod.com, Sept 2026 - verify on fmod.com, which we could not render); Basic/Premium above | Friendlier tool than Wwise; UE integration is good but less "native" than MetaSounds. |
| **Steam Audio (Valve)** | Free, open source | Plugin for occlusion/propagation/reverb; could complement native audio. Probably unnecessary for top-down RTS. |

Rationale: RTS audio is mostly about *voice management and prioritisation*, which UE's Sound Concurrency +
priority + virtualisation handles. Middleware adds a second authoring tool the human must run, and its
project files are harder for Claude to edit than UE assets/C++.

### 7.2 Distance-based gunfire (crack / thump / delay)

- Sound in air ~343 m/s: a shot 700 m from the listener should arrive ~2 s late. Implement a small
  **delayed-playback scheduler**: on a fire event, compute distance to the *listener*, schedule playback at
  `t + d/343`. Visual muzzle flash is immediate - the delay is a big realism win at low cost.
- **Layered weapon sounds by distance**: close (mechanical + full report), mid, far (low-passed boom/thump),
  very far (rumble). Use MetaSounds to crossfade layers by distance parameter; attenuation curves with
  low-pass filter (air absorption) built in.
- **Supersonic crack**: when a round passes near the listener/camera focus, a crack is heard *before* the
  distant thump - optional nice-to-have, mainly for zoomed-in views.
- **Listener placement for RTS**: put the listener at the camera's ground focus point (or between camera and
  ground), not at the camera itself, otherwise everything sounds distant when zoomed out. Scale attenuation
  with zoom level.

### 7.3 Mixing thousands of sources

- **Never play one sound per shot at scale.** Aggregate: a battle-area "volley" system counts shots per weapon
  class per spatial cell per ~100 ms and plays one representative sound (or a pre-made "massed fire" loop whose
  intensity follows the count). This is how large-scale war games stay audible rather than noise.
- **Sound Concurrency** groups per weapon class (max voices, resolution rule "stop farthest/quietest"),
  **priority** (player-selected units, voice lines, hero explosions highest), **virtualisation** for
  out-of-range loops (engines, fires).
- **Submixes / sound classes**: Weapons, Explosions, Vehicles, Ambience/Weather, UI, Voice; side-chain duck
  (submix dynamics) weapons under unit voice lines; master limiter.
- **Ambient battle bed**: distant war ambience loop whose intensity tracks global combat intensity - fills
  the soundscape cheaply.
- **Occlusion**: for top-down RTS, full raycast occlusion is low value. Use cheap attenuation + low-pass by
  distance, plus Audio Gameplay Volumes for interiors/forests. Revisit Steam Audio only if needed.
- **Weather audio**: rain/wind loops driven by WeatherState; thunder delayed after lightning by distance (same
  scheduler).

### 7.4 Sound asset sources

- **Sonniss #GameAudioGDC bundles** (free, royalty-free, no attribution, unlimited projects): the 2026 bundle is
  ~7.5 GB from 17 vendors; past years' bundles (10+ years) also free. Contains lots of weapons, explosions,
  ambience. Start here.
- **Paid weapon/military libraries** (e.g., BOOM Library, Soundmorph, Sonniss marketplace, Fab audio packs):
  buy 1-2 dedicated modern firearms + explosions + military vehicle libraries with distance perspectives
  (close/mid/far). This is the single best audio quality lever.
- **Freesound.org**: check each file's licence (CC0 vs CC-BY attribution).
- Voice lines: record/hire later; for prototyping, TTS placeholders are fine.

---

## 8. Asset sources (buy vs build)

| Item | Decision | Source / notes |
|---|---|---|
| Sky, clouds, time of day, weather particles, wetness/snow | **Buy** | Ultra Dynamic Sky + Weather (Fab) |
| Base VFX templates (impacts, tracers, NDC examples) | **Free** | Epic Niagara Examples Pack (Fab, UE 5.7+); Content Examples project |
| Smoke/explosion/fire flipbooks (six-way) | **Buy** | Fab VFX packs for realistic military explosions/smoke; or bake our own with EmberGen / Niagara Flipbook Baker |
| Tracer manager, impact data channels, smoke-LOS sim, effect LOD/significance manager, weather state, thermal view | **Build (Claude)** | Core game-specific systems; C++/HLSL |
| Crater meshes, debris, wreck variants | **Buy/Free** | Fab, Quixel Megascans (free with UE on Fab) |
| Terrain materials w/ wetness/snow/mud | **Build on bought/free textures** | Megascans surfaces + our master material function |
| Weapon/explosion/vehicle SFX | **Buy + free** | Sonniss GDC bundles; 1-2 paid military libraries |
| Music | Buy/licence later | Not in scope |
| Custom hero smoke sims | **Defer** | EmberGen Indie (USD 300) only if packs fall short |

Fab monthly free content and Megascans are worth checking regularly. Always check each asset's licence
(Fab Standard licence allows use in games; "Personal" licences may not).

---

## 9. Performance / scalability strategy for an RTS camera

### 9.1 Budgets (initial targets, 1440p, strong GPU, 60 fps)

- VFX GPU: <= 3-4 ms total; translucency/overdraw is the main risk.
- Active Niagara systems: few hundred max; particle count is far less important than *system count* and
  *overdraw*.
- Shadowed dynamic lights: hard cap (e.g., 32-64 with MegaLights; tune).
- Audio voices: e.g., 64-96 real voices.

### 9.2 Effect LOD by distance AND importance

Build a **VFX Significance Manager** (C++, using UE's Significance Manager or Niagara's built-in significance
handlers) that scores every effect request:

`score = importance(class, owner is player-selected/visible, size) x 1/distance_to_camera_focus x on_screen`

Then per class:

| Tier | Example | Treatment |
|---|---|---|
| Hero | Large arty explosion near focus, flare | Full system, light + shadows, decal, camera shake, audio |
| Normal | Infantry firefight on screen | NDC impacts, tracers 1-in-N, no lights |
| Distant | Off-focus battle on screen | Tracers only, merged impact puffs, no decals |
| Off-screen | Anything culled | No VFX; audio aggregation only |

Plus:
- **Niagara Effect Types**: per-quality max instances, cull distance, cull-when-not-rendered, budget scaling.
- **Camera-height-aware rules**: when zoomed far out, reduce spawn rates but increase sprite size; disable
  ground dust for small units; switch to "battle haze" overlays.
- **Wind/weather particles** camera-relative only.
- **Scalability presets** (Low/Med/High/Epic) wired to `sg.EffectsQuality`, Lumen vs Lumen Lite vs off,
  volumetric cloud quality, volumetric fog resolution.
- **Profiling tools**: Unreal Insights, `stat Niagara`, Niagara Debugger, GPU Visualizer (`ProfileGPU`),
  `stat SoundWaves`/Audio Insights. Build a **stress-test map** early: 2,000 units firing, 20 arty barrages,
  10 smoke screens, rain at night - and keep it as a regression benchmark.

---

## 10. Risks

| Risk | Impact | Mitigation |
|---|---|---|
| Per-shot actors/components creep in | Frame rate collapses with scale | Enforce event -> manager -> NDC/ISM architecture from day 1; stress map in CI |
| Translucent overdraw from smoke/dust at scale | GPU-bound, especially zoomed-in on big fights | Size/count LOD, low-res translucency, caps, test with smoke screens early |
| Lumen cost + RTS view distances | Low fps / noisy GI | Lumen Lite, tuned view distance, HW RT test; "Low" preset without Lumen |
| NDC quirks (batch init, island caps) | Bugs/time sink | Prototype first; ISM tracer manager fallback |
| Visual vs gameplay mismatch (smoke, weather) | Player frustration | Single source of truth in simulation; VFX reads it |
| Deformable terrain scope creep | Months lost | Decals/RVT + crater meshes only for v1 |
| Audio cacophony with thousands of shots | Unpleasant, unreadable mix | Aggregation, concurrency, priority, ducking |
| Human has no VFX/audio editor experience | Slow tuning loop | Buy polished packs; Claude writes tooling/presets; consider UE 5.8+ MCP plugin for AI-assisted editor tasks (experimental) |
| Asset licence issues | Legal | Track licences in a spreadsheet; prefer Fab Standard / royalty-free |
| Engine version churn (5.8 -> 5.9) | Breakage of plugins (UDS, etc.) | Lock version per milestone; upgrade only between milestones |
| UE royalty | Cost at success | Standard UE terms: 5% royalty on gross revenue above USD 1M lifetime per product (verify current EULA) |

---

## 11. Suggested first prototype (2-3 weeks)

1. UE 5.8 project + UDS/UDW + Megascans terrain; time-of-day and weather sliders.
2. Import Epic Niagara Examples Pack; build `TracerManager` (NDC) and `ImpactManager` (NDC islands).
3. Stress map: 1,000 -> 5,000 shooters with random targets; measure with Insights.
4. Smoke screen with simulation LOS + matching visual; thermal post-process toggle.
5. Native audio: delayed distance playback, volley aggregation, concurrency groups, Sonniss sounds.
6. Scalability presets and significance manager; record benchmark numbers.

---

## 12. Sources

- UE 5.7 announcement: https://www.unrealengine.com/news/unreal-engine-5-7-is-now-available
- UE 5.7 release thread (MegaLights beta, Niagara shadows, Substrate production-ready): https://forums.unrealengine.com/t/unreal-engine-5-7-released/2673913
- UE 5.8 release thread (MegaLights production-ready, Lumen Lite, fog screen-space scattering, Mesh Terrain): https://forums.unrealengine.com/t/unreal-engine-5-8-released/2729274
- PC Gamer on UE 5.8 (Lumen Lite, MCP plugin, Mesh Terrain): https://www.pcgamer.com/au/software/unreal-engine-5-8-launches-with-improved-terrain-and-vegetation-tools-a-lumen-lite-option-for-faster-global-illumination-and-for-the-times-we-now-live-in-an-open-standard-plugin-for-llm-systems/
- UE 5.8 release notes: https://dev.epicgames.com/documentation/unreal-engine/unreal-engine-5-8-release-notes
- UE 5.9 preview coverage: https://digitalproduction.com/2026/11/16/unreal-engine-5-9-preview-agents-canvas-and-a-browser-sized-ambition/
- UE 5.9 preview thread: https://forums.unrealengine.com/t/2852840
- Niagara Data Channels overview: https://dev.epicgames.com/documentation/en-us/unreal-engine/niagara-data-channels-overview
- NDC forum issues (batch spawn, islands): https://forums.unrealengine.com/t/cannot-correctly-initialize-batch-spawned-particles-created-with-the-write-to-niagara-data-channels-batch-node/2583983 , https://forums.unrealengine.com/t/niagara-data-channel-islands-prevent-spawning-more-than-a-certain-number-of-active-particles-at-once/2600431
- Niagara systems as a service: https://dev.epicgames.com/documentation/unreal-engine/niagara-systems-as-a-service
- Free Niagara Examples Pack (50+ systems): https://www.unrealengine.com/news/discover-over-50-free-niagara-systems-ready-to-use-in-unreal-engine-5-7
- Niagara Flipbook Baker: https://dev.epicgames.com/documentation/unreal-engine/niagara-flipbook-baker-quick-start-guide-in-unreal-engine
- Six-way smoke lighting (Unity blog / UE community): https://unity.com/blog/engine-platform/realistic-smoke-with-6-way-lighting-in-vfx-graph , https://realtimevfx.com/t/solved-6-way-lightmap-smoke-in-unreal/13844
- EmberGen vs Niagara Fluids tutorial: https://forums.unrealengine.com/t/2651278
- JangaFX pricing: https://jangafx.com/software/pricing
- Unity VFX Graph 17 (Unity 6) what's new: https://docs.unity3d.com/Packages/com.unity.visualeffectgraph@17.0/manual/whats-new-17.html
- Unity VFX Graph six-way lighting: https://docs.unity3d.com/Packages/com.unity.visualeffectgraph@17.6/manual/six-way-lighting.html
- Unity 6.3 LTS: https://www.cgchannel.com/2025/12/unity-6-3-lts-is-out-see-5-key-features-for-cg-artists/
- Ultra Dynamic Sky (Fab): https://www.fab.com/listings/84fda27a-c79f-49c9-8458-82401fb37cfb
- Wwise pricing for games: https://audiokinetic.com/pricing/for-games
- FMOD licensing (official, page did not render for us): https://fmod.com/licensing ; third-party summary: https://www.itechguides.com/products/fmod-studio/pricing/
- UE Audio Engine overview: https://dev.epicgames.com/documentation/unreal-engine/audio-engine-overview-in-unreal-engine
- UE Sound Concurrency: https://dev.epicgames.com/documentation/unreal-engine/sound-concurrency-reference-guide
- UE Sound Attenuation: https://dev.epicgames.com/documentation/unreal-engine/sound-attenuation-in-unreal-engine
- UE Audio Gameplay Volumes: https://dev.epicgames.com/documentation/en-us/unreal-engine/audio-gameplay-volumes-overview
- Steam Audio Unreal integration: https://valvesoftware.github.io/steam-audio/doc/unreal/index.html
- Sonniss GDC 2026 bundle: https://rekkerd.org/sonniss-releases-gdc-2026-game-audio-bundle/ , https://bedroomproducersblog.com/2026/03/16/sonniss-gdc-2026-bundle/
- Unreal Engine EULA: https://www.unrealengine.com/en-US/eula
