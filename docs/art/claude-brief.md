# Art handoff for Brodek Vale

## Next combat review for #916

Please coordinate the [playable review](combat-roadmap.md#playable-review-proposal-for-5)
with #5. The PO wants one current game snapshot and a demo every day or two.
Compare full and dependency-based packages, report sizes with symbols
separate, and keep the last working demo until its replacement passes.

### Crossing and the churchyard · 17 December

The [original film](vale-hedge.md) failed at the house, the opening and
the wall. In the [new seed 14 replay](vale-crossing.md) all eight take
the cut and finish beyond the wall. See **Latest → Wall** in the local
gallery for the side view and **Crossing** for both game cameras. The [object list](vale-obstacles.md)
separates the current rules from the remaining work on vehicles, formation
spacing and soldiers. Repeat under fire with a second section, a casualty
and a cancelled order before accepting this route more broadly.

* **Unreal scenery.** The PO recognised the straight red cap and repeated
  ground pattern in fresh Battle frames. The 40 m run loaded Vale relief
  at 0.5 m sample spacing, drew ground every metre, used
  `/Game/Environment/Vale/M_ValeGround` and placed 308,457 clumps.
  [BuildWalls](../../Source/Contention/Private/ContentionBuildingMesh.cpp)
  still selects Whitewash and RoofTiles for the churchyard. The map log
  counts 120 wall cells and two piers. #949 was a Blender comparison.
  Carry its worn coping, damp foot and soil variation into the live
  sections and ground material. See [churchyard and lighting](#churchyard-and-lighting-follow-up--916)
  below. Keep the walkable gap, climb contact height and damage ownership.
  A second static wall would still be there after a breach. Check the
  same shot intact, damaged, after removal and on reload. Compare 40 m
  and 150 m in Battle with fixed light and report the frame cost.
  The [ground import](../../tools/unreal/import_vale_ground.py) uses a
  4,096 px colour map across 1,024 m. Isolate base colour, the two
  reads of each grass, soil and mud scan, and the clump layer in turn.
  Inspect the active mip levels and texture residency in the game camera.
  The material name alone cannot tell us which detail survived filtering.
* **Compare the yard.** In the Slepotice oblique the tracks continue
  through a gate to the house, paving meets the walls and the roof has
  eaves and rainwater pipes. In the Drslavice aerial broad areas of
  short grass sit between darker boundaries. In the 40 m view the path
  ends in a rounded patch beside the gable and the same mottling
  continues across most of the plot. Start by joining the entrance,
  apron and path and reducing the contrast on maintained ground.
  Use the private photos in `Saved/Court/Organic/HouseFire` for form
  and spacing. Their seasons differ from Vale.
* **Crossings.** The battle view now reads the live grid. An opening keeps
  the travelling stride. Tall brush selects `A_PushThrough`, low debris
  gets a smaller step. On standing walls #1045 supplies the direction
  and clock for a stationary plant, low lift and crouched recovery. The
  wall and the pose read the same 1.2 m feature height. The soldier can
  still reach too far with the rifle and the supporting hand can slip.
  When a route uses an existing one to three cell wall opening the
  followers now narrow through it. The search for cover against a guessed
  threat avoids doubling back through a gate. Check under actual fire.
  See the [section crossing](vale-obstacles.md#how-an-eight-person-section-should-read)
  for the waiting, support and clearance behaviour still needed.
  Test diagonal approaches, isolated panels, a change of direction
  halfway across, a blocked landing and injury during contact. View the
  palm, both boots and the weapon from each side. Check plant movement
  on contact separately. The pose does not deform the hedge.
* **Staging assets.** The private run uses the 24 `ValeStride` sequences
  and the eight separately named `ValeBrush` sequences. There is no
  crouch-walk substitution in this run. The optional three
  `SM_hedge_cut_*` pieces from `Saved/Court/ValeThorn/Cut` replace
  the green blocks on a breached hedge. Keep the [handoff and performance
  checks](vale-hedge.md) for the seven standing pieces. Check the cooking
  list and the fallback with older packages. Verify that ordinary damage
  and replay restoration agree with engineer cuts. Shared packages have
  not been replaced.
* **Formation and animation.** Gait phase now varies by identity on entry
  and carries across compatible movement loops. Test stopping, pivots,
  restarting after leaving view and the original and revised clips at each
  pace. Foot phase does not settle where the next man should wait or who
  is watching the far side. Keep both decisions in simulation.
* **Unreal and art.** A hit, a near miss and a team taking cover
  should read differently. Test a running hit, a pinned drop and a
  change of direction midway through a rush. The current animation
  selector can return Run or CrouchWalk before testing a hit for a
  moving man. Check the hit event against the actual body on that
  frame. Preserve weapon direction, follow-through and the support
  foot across the reaction. Check staggered starts from sim events,
  shared foot phase, and one man interrupting a crossing on injury.
  Keep shot, impact and audio on their event clocks. Compare at
  40 and 150 m with a closer diagnostic shot for contact.
* **Presentation.** Compare the game motion blur with the trial at
  `r.MotionBlurQuality 0` on an identical path and a camera pan.
  At the gate the moving weapon is still hard to pick out. Check
  the support hand, grip and muzzle through the run-to-fire blend.
* **Asset boundary.** `Saved/Court/ValeStride` is an isolated pose
  comparison only. Do not overwrite the shared packages. Its
  `cues.json` holds the original and study hashes plus marker and
  event timings for both clocks. Retain the source clips and rebind
  the appropriate events before production. The films use no audio.
  Real footsteps and gunfire in the game mix remain unverified.

### Rifle teams on Vale · 17 December

See [the exchange, timing, gear and cost](vale-rifle-contact.md).
The equipment trial used the soldier packages on `d5a42ed`. The
archived Firefight repeats that exchange with revised movement.
The 14 s clip starts 12.5 s into the run. Both heights have the same clock.

* **Lead and simulation.** Check the same five ADC rifles firing on
  both steps 267 and 287 and the four firing together at 440, 460,
  480 and 500. Is this the intended cadence? Keep displayed shots
  and sound on the authoritative events. Automatic formation still
  [resolves to a wedge](../../simcore/src/world.cpp) (#75). Test
  spacing and choice of approach when leaving the field for the road.
* **Unreal.** The kit source is recovered. `Saved/Court/ValePacks`
  holds the four optional packs and their material. Keep current
  skeletal meshes, animations and weapon bindings. Test a short
  draw distance and recheck cost. Check for clipping on both
  factions, the synchronised gait, feet on the slope (#865) and
  whether the soldiers look towards their actual targets. Inspect
  120, 122, 124, 126 and 128 on hedge row 248. Use the gate or a
  visible brush reaction appropriate to the simulation. Check 121
  at the hit on step 434 and the defenders crowded by the building.
* **Audio and effects.** In the close capture 88 sound requests were
  dropped full. Check this with the real game mix and voice limits.
  Follow step 327 from the barrels at the parked cars to the targets.
  The simultaneous flashes and isolated round brown puffs are still
  conspicuous. Check the material and location on both sides of
  the road and the lack of persistent marks. Film at least one
  magazine cycle with actual aim, recoil and reload timing.
* **Review.** Repeat in the shared game with fog of war, the
  command HUD and multiple villages in view. The staged shots
  have no sound or HUD. Keep #916 open.

### EDP truck breakup · #907 and #916 · 17 December

Open **Latest → Breakup** for the [staged sequence and export](vale-breakup.md).
**Truck hit** remains the silent Unreal control with the one-step wreck.
The two clips show different engagements. Please keep the existing hull
and other combat deliveries intact. Test this EDP cab on an isolated copy.

* **Unreal.** Check local axes against the door, mirror and pane points
  in `Saved/Court/ValeBreak/contact.json`. The old shot endpoint uses
  `VehicleHalfCm` and `AimUpCm` in `ContentionVfxComponent.cpp`.
  Compare a visible side hit against the registered surface and the
  posed muzzle. Use one event for the incoming streak, hit, material
  response and the local damage. Confirm the fire starts inside the
  missing window. Check a survivor separately before adding heat.
* **Lead.** The `VehicleDamaged` emitters in `simcore/src/world.cpp`
  provide a target and outcome but can use `kNoSoldier` and
  `kNoWeapon`. They do not specify a door strike. Please confirm how
  a visible shot can be associated reliably with that consequence.
  Ambiguous hits keep the whole-hull response. Do not infer hits from
  the closest projectile in a burst, reveal a hidden shooter, or add
  simulation damage based on the geometry.
* **Playback and cost.** Film the same shot with the local treatment
  on and off at both heights. Include the actual game mix. Check the
  tyre line, ground fit, debris retention and any reappearing panels
  after zoom or a visibility change. Compare whole and separate parts
  in the existing volley profile. Keep this off wider deployments until
  the game comparison, timing and PO review pass.

### Findings from the 17 December Battle tests

Use the [fixed shots, paths, mesh records and timings](vale-contact.md).
Both tests ran on the private art stage at `3158b9b`. Keep #916 open.

* **Unreal and design, hedge crossing.** #1022 fixed the stationary
  weapons team. For the moving rifle squad, check soldiers 121, 123,
  125 and 127 at the cosmetic wires in cells (151,150) and (152,150).
  Suppress decorative spans crossing a passable route. Where the map
  needs a real barrier, agree that with design and sim. Record the
  drawn feet and shoulders against the feature and wire extents.
  Use local brush contact for a hedge and a separate wall crossing.
  Keep the current path and the breach footprint.
* **Lead and sim, formation.** The 88 steps of tight spacing between
  124 and 128 in the earlier build did not repeat after #1018. In the
  trace on `6dad95c`, 129 and 133 pass within 7 cm near (300.8,375.1)
  at steps 1036 and 1048 for seeds 1 and 11 respectively. Check the
  last few metres of the move for slot conflicts. On that revision use
  seed 6 to film both rushes and seed 1 for the wire at members 126,
  128, 130 and 132. The earlier films use the previous roster.
* **Unreal, animation.** The first runners are in step at frame 165.
  New sequences start at zero in `ContentionSoldierAnimInstance.cpp`.
  Try stable per-man offsets for locomotion loops only and compare foot
  contact and turning. Keep reactions, aim, recoil and reload on their
  real cues. The four extra kit models fall back to plain. Confirm the
  kit attachment transforms before fitting replacements.
* **Unreal, vehicles.** Check the truck binding, material and sockets in
  the shared import. Align the flash and tracer to the posed barrel.
  Check the hit and the wreck emitter against the mesh. The flame has
  a hard horizontal base. The autocannon set is empty. Capture audio
  through the game mix for the next comparison.
* **Effects and profiling.** Hold the hedge import. With a volley and
  five fires the private test fell from 63.2 to 54.9 fps at 40 m.
  At 150 m it went from 67.6 to 67.2. Check the close Lumen scene
  update before the first volley. Compare the two-sided material and
  mesh cost independently. Repeat with Niagara counts, several villages
  and the effects toggle on a real replay. Check the long frames in
  the quiet controls and at ignition.

Please capture one continuous [infantry and HUD review](combat-roadmap.md#infantry-and-hud-review)
on Vale. The #1007 wall still cannot show aiming, recoil, reload timing
or movement. Include the same replay with the HUD on and off. Please
confirm which animation events exist before asking for new clips. Flag
any missing simulation events to the lead.

Please follow the [combat roadmap](combat-roadmap.md) for #904 and #907.
Unreal to repeat the #957 volley with the smoke and firing dust together,
then capture one continuous engagement at the Vale churchyard junction at
40 m and 150 m. Include sound, the event trace, the quiet aftermath and
a separate frame profile. Start the trace before the first impact. The
[earlier windows](combat-roadmap.md#what-the-15-december-load-tests-missed)
missed the burst frame. Include the first hitch if any, Niagara counts
and GPU cost for the same replay with effects on and off.

For the four flashes in #997 keep the trace running at least through
the four-second take. The staged [smoke coverage](combat-roadmap.md#how-long-to-profile-a-volley)
peaks nearly a second after the light. Check the #957 control before
experimenting with the four-clip sheet. Preserve the earlier package.

Open the private **Studies → Truck wreck** comparison to check the final
cab shape. **Volley** and **Truck fire** keep their own camera controls.
The gallery now uses the selected source files from #936 through #971.
The old #757 benchmark tools stay on their original branch. They need
a separate cleanup and editor import check if brought over later.

Before testing wreck attachments, please confirm
a successful vehicle import and re-import after #968 / #969. Art will
check contact, light and damage against the same events at both heights
before expanding the asset set.

Lead to scope the three open questions in the roadmap with design, sim
and Unreal. Can we follow a hit on a moving model, retain its scars after
a camera change and distinguish cosmetic fire from ongoing damage?
Keep the existing art paths and hashes for this test.

## Burnt truck continuity · #916 and #907, 16 Dec

Open **Studies → Truck wreck** for the two staged angles. The [hand-off
and camera checks](../../tools/art/court/CINDERS.md) cover two whole
truck exports in `Saved/Court/Organic/Cinders/Kit`. The old burnt mesh
closes the cab even after its door comes off. Use the new whole mesh
only for the matching truck history, retaining settled debris and the
ground mark. Keep the existing deliveries and material assets intact.

For Unreal, please capture an uninterrupted Vale run at 40 m and 150 m
without HUD, with audio and event ticks. Follow the same truck through
panel loss, broken glass, fire, burnout, culling and a return across
the detail transition. Check for a duplicated door or wheels, relit
smoke, lost soot, a visible change of pivot and the roof or frame
jumping at the swap. The staging comparison omits the film's ground
stain. Please include it in battle. If the confirmed history cannot
distinguish this state, report that dependency for the simulation lane.

Compare identical battle replays with the original and revised meshes.
Record visible wreck counts, frame time percentiles on game and render
threads, GPU time, draws and resident memory. Include overlapping
smoke and a cold pass on a populated map. Both costs and PO acceptance
are open.

## Four simultaneous flashes · #916 and #904, 16 Dec

Select **Studies → Volley** in the private gallery. Compare the four flash
shapes on the same frame at 40 m and 150 m. Both cuts are staged.
The [trial sheet and sampling notes](../../tools/art/court/VOLLEY.md)
keep the older files intact. The new sheet has four separate clips.
Playing the entire sheet once per event would show four flashes.

For Unreal, please compare #957 and #904 blast2 with the new sheet in a
separate material trial. Hold the size and exposure constant. Capture
the same event at both Vale heights with HUD off and sound, including
the first visible frame, smoke drift, tracer and arrival. Keep the
older cut for comparison. Record GPU time and overdraw with overlapping
fires. Check the new source colours against fog and bright sky. Report
missed bursts or timing drift with their event ticks. No change to
the simulation or shared effect assets is requested here.

## Cargo cover replacements · #916, 16 Dec

Three extracted states and their distant versions are available in
`Saved/Court/Organic/Canopy/Kit`. See the [cover handoff](../../tools/art/court/CANOPY.md)
for axes, vertex data and [hashes](../../tools/art/court/canopy.json).
Please use only with the existing Motorpool adc_logistics truck and
Bodywork cab. Replace Cargo cover at the original pivot, preserve the
linear Finish layer and check that the hoops stay dark. Keep the older
packages intact. The 21-second film still shows the authored sequence.

In Vale, check the original, scorched, open and spent outlines at both
heights. Revisit after culling, switch distance during smoke and record
frame time and memory with several trucks. Bind artwork to confirmed
damage events. Please report missing local states in the simulation
before attempting to infer them from fire or movement.

### Codex · 17 December · #1031 crew weapons ready

Use `Saved/Court/Crew1031/Props/manifest.json` for the 21 GLBs, one
Kit slot each with the faction's existing r15-b maps. The source frame
is +X forward, Y left and Z up in metres. GLB stores (X,Z,-Y).
Keep deployed parts ground-relative and put their front along the team's
heading. Use the muzzle anchors on the active prop for flashes.

Use the matching `Saved/Court/Crew1031/Backs/empty.json` variants for
AT gunners drawing a separate launcher. The original AT skin already
has the tube on its back. The six replacement FBXs have the same bind
transforms and slots as the respective original bodies. Keep the soldier
and the attached weapon as one visual change across LODs. Drop the held
LMG and the carried prop when the deployed gun appears. For the light
launcher use the shoulder pivot. See `tools/art/court/CREW_KIT.md`.
Please check contact with the prone and covered poses and the change
back to carry on packing. No change to the sim's set-up clock.

## Impact through cooldown · #916, 16 Dec

The [continuous staging cut](../../tools/art/court/COOLING.md) is on
Studies under **Truck fire**. The last ten seconds are time-lapse.
Keep the existing import paths and hashes. The film adds no runtime
assets. The truck bed and canopy changes are staged Blender geometry.

For the Unreal lane, please capture a continuous Vale engagement at
40 m and 150 m without markers, through ignition, burnout and a camera
return. Keep audio and the originating event clock. At 150 m the first
three orange pixels appear five frames later in the staging encode.
Check whether a player hears the fire before being able to see it.
Look for contact lighting on the bed, ground contact under the spill,
smoke leaving the truck after the source stops, and a cold silhouette
that survives a camera change. Verify the previous loose parts, roof
opening, surface marks and crater remain on return.

Please record matched effects-off and effects-on CPU and GPU timings,
overdraw, peak memory and frame spikes for one street and several
simultaneous streets. Separate smoke, light, debris, receivers and
persistent meshes. Test distant simplification and re-entry. The
offline counts only describe the staged view.

For design and simulation, which authoritative events distinguish
local damage, disabled, burning and cold vehicles? Which expose changes
to adjacent flammable surfaces, sight, cover, collision and movement?
Keep a burning spill visual only unless a simulation event confirms
damage. Do not infer duration, new damage or gameplay obstruction from
the presentation.

## Landing visibility · #916, 16 Dec

The [revised comparison](../../tools/art/court/SHEAR.md) keeps the
earlier landing sounds and tread poses. Please test the folded upper
trim, local soot and separate wind-carried clouds against the stopped
case below. The optional private files live in
`Saved/Court/Organic/Shear/Kit`. See `shear_kit.json` for the hashes
and `shear_budget.json` for the reduced layer bounds. Keep the earlier
packages intact. The trim indices refer to the original Blender mesh.
Map the poses to the matching geometry before any runtime vertex splits.

Please compare both sides at 40 m and 150 m with the HUD off. Include the
instant of landing and a return after culling. Try the reduced four
layers at distance. Check which parts of the body remain legible through
the smoke, which contact sounds survive the mix, and whether the dust
starts at the ground. Compare deployment off, full and cropped on the
same replay, both alone and alongside road dust, the roof and cab fire.
Capture frame time on CPU and GPU, translucency cost, retained memory,
visible counts and spikes at camera changes. The 30-cloud projection
counts overlap but omits occlusion, other effects and the cost of shading.
Keep visibility, contact, damage, fire and movement sim-owned.
The staged marks and debris add no cover, sight block or damage.

### Fire continuity check for the next recording

In the 15 December Map 01 captures under `904/combo1`, the lower-left
wreck still has a bright flame in both `vd_04_burning.png` and
`vd_06_burnt_out.png`. The clocks read 28:40 and 27:50. Its outline
is almost the same. The two frames could share a loop phase. They
cannot establish a frozen animation or the actual state of that wreck.
The crew view in between uses another camera.

Please follow one visible wreck continuously through the transition
with its actual state and effect age recorded. Include a camera move
away and back, plus an uninterrupted control. Check the flame behind
the broken edges, changes in reflected light and how the smoke thins
after the flame dies. A true cold wreck should keep its scorched shape
and marks on return without restarting the fire or playing the hit again.

## Stopped vehicle comparison · #916, 16 Dec

The [aftermath study](../../tools/art/court/AFTERMATH.md) has a separate
optional kit for the stopped survivor. Keep the existing mobility study
and the full exchange available as controls. The new geometry and motion
are in `Saved/Court/Organic/Aftermath/Kit`. The 512 px linear RGB mask in
`Aftermath/Contact` separates drag, chipped surface and carbon. The hashes
are in `aftermath_kit.json` and `aftermath_mask.json` next to the study.
The baked poses fit this patch of ground. Do not assume the same grade
or the same exposed side elsewhere.

Please compare intact, immobilised and burnt examples from both sides
of the street. Use actual known outcomes, hold the camera after the cloud
clears and revisit after culling. Keep the damage and its ground contact
in the same place across the near and far views. At 150 m the vehicle
can hide the tread. Check that a player can distinguish a voluntary stop
without markers. Record misses, debris clipping, floating strips and any
audio that plays twice on return. Keep hidden events hidden.

Please measure the extra CPU and GPU time, draws, visible debris,
overdraw and retained memory against the current exchange during contact,
at rest and on camera return, at both heights under the combined street
load. Test the reduced mesh at rest and compare with the same fight
with the new pass disabled. Keep sight, cover, movement and damage in
the sim. The staging poses and ground marks are cosmetic.

## Combined street comparison · #916, 16 Dec

Use [the church junction](../../tools/art/court/VALE_TAKE.md) as the current
art reference for the live exchange requested below. The camera and event
clock match the original. The earlier comparison is still available in
the player. Keep the original interfaces and hashes. No new runtime package.

Please include the tread and the first roof drop in the same battle capture
as the street effects, cab fire and stereo. Match the visible recipient,
material, location, timing and current geometry to the authoritative replay.
At 150 m the loose metal is easy to miss. Return after the fire and try to
read the survivors without markers. Check the door against the pavement,
the bank under the walk, ground marks under moving vehicles and whether
the cloud hides the next contact. Capture culling, camera motion and both
lighting cases. Keep the larger street test below open through the first
busy frame and the combined load. Include late, dropped or duplicated
sounds and any visible effects from hidden events in the report.

## Smoke over the road for #907 and #916 · 16 Dec

**Studies → Watch burnout → Fire** in the private `Saved/Art/index.html`
gallery opens the [smoke comparison](../../tools/art/court/DRIFT.md).
Switch **Revised** and **Old smoke**. Both use the same fire and sound.
**Drift** shows what is still moving after the flames go out.

Unreal lane, please compare the new sheets in `Saved/Court/Organic/Drift/Kit`
with the previous smoke in a single visible wreck replay. Keep the fire,
wind, lighting and authorised state fixed. Check attachment, shadow and
motion at both 40 m and 150 m against dark trees and sunlit ground. Turn
the camera, vary wind and check for repeated paths across wrecks. Verify
that plume, light and shadow all respect visibility and replay scrubbing.
The moving shadow in these shots uses two fixed Blender views. A live
test needs its own world projection and an unshadowed control.

Start timing before impact. Compare the earlier outline with squares and
the optional `Drift/Cut` lookup, then measure lighting and shadow separately.
At five origins, the estimated mean area drawn with overlap goes from
61.5% to 73.7% of a frame at 40 m and from 43.8% to 41.9% at 150 m with
the lookup. A second table in `Drift/Near` brings 40 m down to 62.1%
only if both sheets always use explicit mip zero. Keep the wider mesh
during mip transitions and measure the cost of forcing full resolution.
The films use full squares. Please report actual GPU time,
memory and frame spikes at the battle loads below. Keep the existing
effect available until cost and readability pass in play.

## Volume fire comparison for #907 and #916 · 16 Dec

**Studies → Watch burnout → Fire** also shows the [volume study](../../tools/art/court/FIRE_VOLUME.md).
Switch **Old smoke** and **Old fire** on the same frame. The first two linear R8
images in `Saved/Court/Organic/Volume/Kit` drive the openings and the
surface fire. The optional sample limits are in `Volume/Ranges`. Keep
the earlier fire kit and spill mask unchanged for the control.

Unreal lane, please test on one visible wreck first. Check the moving
outline from both sides at 40 m and 150 m against grass and bright
paving. Watch for a break between the lip of the opening and the
flame, slicing at shallow angles, repeated motion and heat appearing
above dry ground. The revision covers fewer bright pixels. Keep a
control with existing fire and fixed lighting. Use the same authorised
state and timing for both takes.

If viable, compare the full volume, sample limits and original flame
sheets at the loads below. Measure GPU time, memory, shader divergence
and stutter when a wreck returns to view. Separate the cost of the
surface reflection. The limits skipped about 52% of volume samples in
staging with identical per-pass images. They cost extra lookups. Keep
the previous material if it wins in the battle. Engine integration,
the live captures, profiling and the PO verdict remain open.

## Burnout and road contact trial for #907 and #916 · 16 Dec

**Studies → Watch burnout** on the private art site compares a dry surface
and a spill at the same point in an accelerated burn. Both start with an
already burnt vehicle. [Runoff](../../tools/art/court/RUNOFF.md) records
the Vale placement and the small linear mask in `Saved/Court/Organic/Runoff/Kit`.
This mask only fits this pose and road.

Unreal lane, please test this as an optional visual layer on the same
replay as the wreck trial. Does the sim already supply a leak event,
surface point, ignition state and ages for a wreck? Without these, keep
the dry control in play and use a forced comparison only in staging.
The sim owns spread, additional damage, persistence and visibility.

Check the kerb from both sides, a camera orbit, a return after leaving
view and a cold wreck with no direct glow. Keep the stain fixed to the
world. Compare dry, stain only and full effects under the same load as
below. Report the incremental GPU and CPU cost, decal count and any
popping when reducing detail at 150 m. Test overlap with existing
craters, wet weather and moving units when those cases are available.
The effects cannot reveal a hidden unit. Leave the trial open until
there are HUD-free battle captures at both heights and a PO decision.

### Codex · 17 December · #1040 deck fire and #1041 burn ready

Please use the two independent clips for the wreck. Under `Saved/Court`
the main flame is `Organic/WreckFire/Kit/Textures/wreck_flame.png`
(2.5 s) and the low side view is `Wreck1040/Deck/wreck_low.png`
(1.925 s). Keep building_fire for buildings. Both loops are 8 × 8,
256 px, linear emissive, straight alpha, pivot (0.5, 246/256). Use the
model's Fire socket and a second distinct Hatch_N near it. Do not double
the first socket. Retire the fixed world offsets and the half-card shift
toward the eye for these two effects. Let steel obscure their roots.
Bind the six-way wreck_plume beside the main flame with both light maps
and its 5 s clock. Its opaque-core mean linear colour is 0.0047868.

`Wreck1040/Burn/wreck_scorch.png` keeps the 2.5 m margin. The matching
`wreck_grass.png` is linear R, one suppresses grass. To save a texture
use smoothstep(0.08, 0.89, scorch alpha) with the decal's seeded UVs.
Keep the ground stain after the flame dies. The source checks and pins
are in `tools/art/court/deck_verify.py` and `wreck_deck.json`.

## Wreck fire trial for #907 and #916 · 16 Dec

Unreal lane, please compare the [dedicated fire and oil set](../../tools/art/court/WRECK_FIRE.md)
on the #973 burnt vehicle in Vale. The private handoff is
`Saved/Court/Organic/WreckFire/Kit`. Only try this on the wreck path.
On main at 7e7bba0 the two wreck flames share building art, use world
offsets and get the general half-card shift toward the camera. That can
put both flames in front of steel. Keep the other effects unchanged.
Use the body anchors, a short depth fade and the game's actual fire state.
Please check the active fire through the handoff to grey smoke and a cold
wreck, including a moving camera, terrain contact, a different body heading,
night contrast and return after leaving view.

Capture HUD-free matched previous and revised daylight and dusk on Brodek
Vale at 40 m and 150 m. Lock replay, exposure, wind and camera within
each pair. For cost, record hardware, build, resolution, frame times
(mean, p95, p99), CPU and GPU separately, peak live particles and
translucency cost for zero and five fires, then a busy multi-village
exchange with overlapping smoke. Repeat with far embers and extra light
off. Keep the older Map01 observations separate. The gallery at
`Saved/Art/index.html` shows staging under **Studies → Compare wreck fire**.
The battle result, performance and PO decision are open.

For the upper trail alone, please compare the original square with the
[shared outline](../../tools/art/court/WRECK_FIRE.md#optional-upper-smoke-mesh--16-dec)
on the same texture and replay. One staged wreck at 150 m sums to 19.415%
of the screen in projected upper trail squares, or 10.173% with the
outline. Check for clipped wisps across mip transitions and camera changes.
Keep the square if the material needs wider filtering or the extra geometry
costs more than it saves.

## Damaged vehicles still in play · #916, 16 Dec

Please include one mobile and one immobilised survivor in the Vale replay,
using the existing authoritative outcome and only what the viewer is allowed
to see. The [two staged passes](../../tools/art/court/MOBILITY.md) share a
contact for comparison. They do not set a gameplay rule. Use real transforms
and timing. A vehicle stopping by choice must keep its running gear. Only
show a shed track when that specific visual is supported. Leave a surviving
vehicle visibly distinct from a wreck.

At 40 and 150 m return to the same spot after culling, with bars off. Check
the motion of the hull, idle sound, terrain contact and settled pieces on the
actual grade. Include camera changes during separation. Compare pooled or
baked movement with one merged settled mesh, recording CPU, GPU, memory,
draws and dropped cues against the existing profile below. The staging kit
is for one location only. Please flag missing state, placement or visibility
data before trying to generalise it.

## One live exchange at the junction · #916, 16 Dec

The [junction film and comparison frames](../../tools/art/court/JUNCTION.md)
are staged direction. Please return a contiguous Vale battle take with event
times and a separate profile. Keep authoritative outcomes, even when they
differ from the film. Use the #915 camera bands at 40 and 150 m, focus
(500, 574.1, 12) m, camera offset heading −0.335 radians in the art scene.
Match low sun and overcast. Record map, build, seed and fixed simulation ticks.

* First capture with markers and health bars off. Return to the same spot
  after leaving view. Capture again with markers for legibility. Carry the
  current damage state across culling and scale changes. Check the same
  road, cab, armour and house from both heights.
* Supply the visible event stream with stable receiver IDs, surface, contact,
  outcome, piece release, ignition, extinguish, ground scar, structural state,
  presentation times and corresponding sounds. Flag missing fields and
  occluded cues. Keep hidden units hidden. No simulation input from the
  film or its timing sheet. Route any missing sight, penetration, spread
  or movement rule to the simulation lead.
* Measure quiet, 30 concurrent impacts, five burning wrecks and both under
  sustained action. Include GPU delta against effects off, p50/p95/p99 frame
  times, overdraw, missed cues, peak memory, and simulation hashes. Repeat
  across two villages and a built-up edge once available. Attach hardware,
  resolution, upscaler and quality settings. No cost inferred from Blender.

## Burnt wreck performance test for #907 and #916

Please compare the current battle wreck with the full Nanite mesh and the
two [reduced meshes](../../tools/art/court/WRECK_LOD.md) in
`Saved/Court/Organic/WreckLOD`. Check their five effect sockets against
the original. Use ten visible examples on the same Vale camera path at
40 m and 150 m. Please return matching HUD-free views, a slow zoom,
CPU and GPU timings and memory figures with and without effects.
Keep the other states and gameplay geometry intact.

## Terrain request for #916

Keep the five original #915 shots as the baseline. For Vale only, read the
[grade study](../../tools/art/court/LANDFORM.md) after confirming the plan
and payload hashes. The local art handoff is under Saved/Court/Organic.
Sample the two floats at all four corners of each 0.5 m square, mix the
existing rendered grade in metres toward target_m by weight at each vertex,
then interpolate on the SW to NE diagonal. Target heights include the final
surface elevation. Apply no additional terrain noise or lift to the target.
World centimetres are (100x, -100y, 100z). Draw level pond water at z=0
over its bounding rectangle plus 4 m, with the bed below. Keep this out of
the gameplay grid. Use one visual surface for ground, roads, foliage, actors,
feet, markers and effects. Keep the fixed street and building pivots.
Check tile seams and profile before choosing the runtime tessellation.

Please file a sim follow-up for the sunken approaches if they should screen
sight. At x=286 on Mill Lane, y=492 is about 1 m below the south bank at
y=486. Also check the folds west of the water meadow around (630, 500).
A low observer may be hidden by the picture while the sim sees over it.
Keep the current LOS rules until that decision. Compare the same live 40 m,
low-sun 150 m, street and churchyard views and add the cut and pond poses
from vale_proof.py. Report any floating entrances or occluded markers.

## Church junction damage trial for #916

15 December. Please test [west_6 and the two surface responses](../../tools/art/court/STREET_DAMAGE.md)
in a private Vale battle. The delivery is in Saved/Court/Organic/StreetDamage.
The gallery study is a timing reference. Keep the existing intact import
and the gameplay grid unchanged.

- **Unreal** — Check Kit and Motion against the release pins. Use the
  house variants only when the visible event refers to this upper bay or
  the corresponding roof section. Test one other bay as a negative control.
  If the local section is unavailable, record the missing field and leave
  this variant out of general playback. Ground examples in map metres
  are asphalt (503.1, 572) and verge (495, 579.1). Check grade contact.
- **Design and sim** — Confirm what a lost wall or roof means for cover,
  visibility, movement and later fire. The mesh opening and flying debris
  carry no rules. Keep hidden contacts hidden, including sound and marks.
- **Capture** — Centre on (493, 574, 11.8), world yaw −152°, horizontal
  FOV 50°. Camera positions in map metres are (531.9806, 553.2737, 51.8)
  with pitch −42.1778° and (593.5956, 520.5124, 161.8) with pitch −52.7817°.
  Replay both heights from the same seed, no health bars. Include the
  firing source in a second take, audible arrival, contact, debris settling
  and a return to the street after the smoke clears.
- **Budget** — Record a matched control, normal encounter and dense run
  with several streets visible. Report event counts, GPU and game thread
  p50 and p95, draw calls, memory, effects culled and the cost after
  settling. Compare the static swap alone with the optional motion texture.
  Leave battle acceptance open for the PO.

## A second hit at the church junction · 16 December 2026 · #916

Please repeat the trial above on the same west_6 instance. The
[additional room and fire kit](../../tools/art/court/HOUSE_FIRE.md) is
under Saved/Court/Organic/HouseFire. The first delivery stays in place.

- **Unreal** — Compare the original bay alone, the other corner alone
  and both orders of damage. Preserve the first opening, fallen pieces,
  grade and weather. Test roof loss with both bays open, fire behind
  surviving rafters, a later cold return and the same site after reload.
  Exclude repeated events and changes leaking to a neighbouring plot.
  Report which local section, fire state and time fields are available.
- **Design and sim** — Confirm the authoritative state for ignition,
  extinguishing, spread, cover, sight and movement. Keep hidden events
  hidden. None of these decisions follows from the staged sequence.
- **Capture and audio** — Use the two poses above from one HUD-free replay,
  including the source and contact sounds. Check whether smoke disappears
  against dark tile at 150 m and whether flames cross solid walls during
  an orbit. Repeat under low sun and overcast. Supply the build and seed.
- **Cost** — Compare the same quiet, active and dense runs with the
  effect disabled, rectangular sheets and fitted sheets. Also try omitting
  the animated fragments at 150 m. Report GPU, game and render thread
  p50/p95/p99, overdraw, memory, dropped events and residual cost after
  settling. Hold quality, resolution and upscaling fixed.
- **Surroundings** — The verge and church plots repeat the same mottled
  colour in both views. Compare [Drslavice](https://www.drslavice.cz/fotogalerie/2021-podzim-v-drslavicich/)
  and [Slepotice](https://www.frantisekskipala.cz/prodej-domu-se-zahradou-ve-slepoticich-21)
  for the separate lawns, access tracks, planting and sheds. Please
  identify which ground and planting masks survive the live import before
  the next terrain pass. The photographs are for comparison only.

## Follow the two falls at west_6 · 16 December 2026 · #916

The [roof comparison and handoff](../../tools/art/court/SLATE.md) adds
`Saved/Court/Organic/Slate/{Kit,Fall,Rest}` beside the earlier deliveries.
Please trial this one house in the same Vale replay. Preserve the plot
pivot, damage order, visibility and event age from the simulation.
Keep the first debris when the corner goes. Only show scorch for a
recorded burn. If the necessary event state is missing, please identify
which transitions cannot be expressed. This staged roof supplies no
collision, cover or sight decisions.

- **Unreal and audio** — Check each event once at normal speed with
  sound, after a seek and on returning to the plot. Compare the fixed
  40 m and 150 m HUD-free views, an orbit and the cold state. Check
  bounds, signed motion, the UV3 mask, leaks around the remaining
  wall and sound alignment. Keep both earlier studies available.
- **Performance** — On the same quiet and busy replay compare the
  prior house, both complete falls and the far static substitution
  after settlement. Record visible instances, batch counts, streaming
  memory, overdraw, GPU and game/render thread timings at contact and
  during sustained fire. Include p50, p95 and p99 and a cold return.
  Test several streets at once. The geometry comparison retained 812
  of 824 settled debris pixels at 150 m. Please check for a visible
  jump in shadow, colour or silhouette before adopting that option.
- **Review** — Please return build, map, seed, event ticks, captures and
  profiles for the gallery. The films use a locked staging camera, a
  separate upper smoke treatment and the older surrounding terrain.
  Lighting in a live moving view and PO acceptance are still open.

## Asphalt and verge trial · 16 December 2026 · #916

Please compare the existing ground response against the four bands in
[GRIT.md](../../tools/art/court/GRIT.md) using the same Vale contacts at
40 and 150 m. Use Saved/Court/Organic/Grit/Kit with the existing road and
verge meshes. Keep the heavier 40 m study for a separate quality comparison.
Do not stack the full study over the current battle effects by default.

Use the actual surface, contact, wind, visibility and replay time. Check
the boundary between asphalt and turf, ground slope, moving occluders,
times of day, camera rotation and the second roof fall in one take.
Check the first sound, the smaller landing sounds, then the street after
the dust clears and after leaving and returning. Keep cosmetic changes
out of cover, movement, sight and damage. Flag missing surface or event
information for the simulation lane.

Please return matched quiet, single and overlapping battle samples, HUD off.
Record hardware, resolution, visible counts, frame time percentiles on CPU
and GPU, overdraw, resident memory and any culled effects. Repeat with a
busy map beyond this junction. The 82.7% lower peak projected dust area
in the 40 m staging test says nothing about actual frame-time savings.

### Thirty overlapping contacts · optional four-band trial

Compare full quads against the [trimmed areas](../../tools/art/court/GRIT.md#thirty-overlapping-contacts--projection-test-only)
with the same two textures and UVs. Skip empty channels in both trials.
In a synthetic 30-contact projection the smaller shapes still cover
11.99 times the viewport at 40 m at peak and 1.35 times at 150 m.
The trimmed maximum was late, around 1.88 s. Capture the whole interval
from before contact to clear air and include the creation frame.
Measure GPU work, CPU setup and the effect on batching. Compare
visibility of thin edges during zoom and motion before adopting a cut.
The stress layout supplies no gameplay positions or event requests.

## Cab breakage test for #916 and #907

Please use the [bodywork handoff](../../tools/art/court/BODYWORK.md) on
one matching Motorpool cargo truck. Import and re-import the six pieces.
Show two outcomes, a survivor and a cold wreck, in one fixed sequence.
The primary check is whether the missing panels stay missing after moving,
turning, crossing a detail boundary and returning to the site. Keep detached
pieces in the world. Use the flat-ground bake only for the parked control.

Return 40 m and 150 m clips with the event trace and the cost of multiple
simultaneous breakups. The staged cab change is hard to see at 150 m.
Before adding further parts, test whether the resulting stance and motion
make that outcome legible without the HUD. Check another hit zone separately.
Use the same events with debris disabled to verify unchanged results.

## #916 Vale cottage and barn binding

Use Saved/Court/Organic/Farmsteads/farmsteads.json for the 13 intact
plots. Choose by plot ID, with the original family supplying the Homes
material recipes. See FARMSTEADS.md for the mask and pivot details. Bind
only one intact model per plot. Check open side bays against pathing and
damage swaps, then return village_40 and village_150 and a camera on
west_1_store. The existing #933–935 deliveries are unchanged.

## Additional fixed views

These supplement the #915 baseline. The values below use the
`Contention.CameraMatch` convention, with position in map metres and
pitch, world yaw and horizontal field of view in degrees. Keep the same
coordinates between versions, including the original height at the focus.

| View | X | Y | Z | Pitch | Yaw | FOV |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Mill Lane, 40 m | 326.9335 | 475.4618 | 62.0946 | -42.1778 | -158 | 50 |
| Pond, 150 m | 859.5180 | 487.5962 | 150 | -52.7817 | -164 | 50 |
| Street front, 40 m | 519.3533 | 412.3198 | 51.7967 | -42.1778 | -116 | 50 |
| Village, 150 m | 406.2903 | 365.5465 | 161.9999 | -52.7817 | -56 | 50 |

## Moving armour at the Vale shop · #916 and #907

Please capture the [armour study](../../tools/art/court/ARMOUR.md) at
40 m and 150 m in Brodek Vale, HUD off, sound on. Keep the viewpoint
locked from the first visible flash through the stop and clearing dust.
Check the contact point, local marks, first missing panel, remaining
breaks, ground contact sounds and exposed side. Orbit, zoom out and come
back. Missing panels should stay absent. Debris should stay on the road.
Check that the airborne material moves independently of the vehicle.

Use the visible simulation events and unit transforms for the live run.
If contact position, permitted outcome or persistent part state is
missing, tell the lead which field is needed. Keep marks and loose pieces
cosmetic. Never infer sight, cover, mobility, destruction or ongoing damage
from them. A hidden unit must stay hidden in the effects and audio too.

Compare the split kit, the optional one-material distance states and
the existing presentation on the same warmed replay. Include five
concurrent events, the separate fire test and the #973 cold wreck
trial. Check [the two short smoke sheets](../../tools/art/court/armour_sheets.json)
in the existing lighting path, including crosslight and grazing views.
Keep the HUD-free recordings separate from the profiling overlay.

For each run please return hardware, resolution, weather, scenario, seed,
unit counts, repeat count, game thread, render thread and GPU median, p95,
p99 and worst frame time, peak resident memory, visible sections, overdraw,
piece counts, voices and dropped cues. The 15 Dec #907 greybox_01
60 m test recorded p95 of 12.98 ms quiet and 13.52 ms with five fires,
with a 38.50 ms worst frame during fires. That diagnostic predates this
kit. Recheck the spikes in Vale under actual combat load.

## Moving truck at the Vale shop · #916 and #907

Please capture the [two reference outcomes](../../tools/art/court/EXCHANGE.md)
in the same live Vale street view with sound. Use 40 m and 150 m, no HUD.
Follow a visible source, contact, lost bodywork, movement and aftermath
without cuts. For the survivor, confirm the remaining door and broken
window stay with the moving truck while detached parts and the road mark
stay behind. For a burning wreck, check the glow is inside the opening
and the plume stays there when the camera moves. Leave and revisit each
state. Compare the first visible contact and each landing with its sound.

Use only permitted simulation events. The offline timings are a viewing
reference. If the event stream cannot distinguish the struck surface,
a damaged survivor, a stop and a burning wreck, please record the missing
fields for the lead. Do not guess outcomes, change visibility or reveal
hidden units through effects or sound.

Please return a matched run with the new presentation disabled and enabled
at the same battle load, including the five-fire test requested for the cab and simultaneous
moving survivors. Record unit counts, hardware, resolution, game thread,
render thread and GPU median and p95 frame times, peak memory, translucent
overdraw, live detached pieces, audio voices and dropped cues. Keep the
distant silhouettes and outcomes visible when fine debris is culled.

## #907 vehicle art delivery

Read attach_m.hatches from the existing 72 body JSONs in
Saved/Court/Combat/Import/Vehicles. Refresh the cached records, with
the active body variant supplying its own points. No mesh reimport
is needed. Use Combat/Kills/kills.json for the three sheets and decal.
Test the glow inside the body and check for a hovering scorch on grades.
Please return the 40 m and 150 m battle shots for timing and exposure.

## Other art inputs

The local review page and editable scene are index.html and
ValeOrganic.blend in Saved/Court/Organic. The five PRs can be assessed
separately. For a cumulative comparison please use this order.

1. Take grade.json and grade.rg32f from grade.zip. The private art map
   uses CRLF. The #914 map uses LF. The normalized files agree at
   b291787. Use the two verified hashes in vale_study.json from #925.
2. Use edges.json from #921 for the hedge anchors and the matching
   parcel and traffic masks. Hide the old ribbons and hedge boxes in this
   treatment. Keep each hedge associated with its source feature.
3. Use ground.json from #923 for albedo and the roughness, soil and
   moisture channels. Check the same field at adjacent mip levels.
4. Use plants.json from #924 for cosmetic scatter. Profile by habitat
   and range before enabling all instances. Keep simulated trees distinct.
5. Use wear.json and the study scene from #925 for intact building
   controls. Compare mesh bounds before applying local offsets. Retire
   added roof details with the intact exterior on damage.

The separate #922 player and followup.json are under
Saved/Court/Combat/Followup. Textures contains the twelve colour
atlases and two directional pairs. This leaves the #906 package and
live effects untouched.

## #916 field rows and wood edges

Use Saved/Court/Organic/Copse/copse.json as an optional layer over the
original #935 planting. Sample the presentation height at each anchor.
Use matching seasonal variants from the map's asset families, retaining
the individual surveyed trees and gaps. Do not give decorative trunks
collision or independent simulation state. Check player readability
and whether vegetation must follow the existing tree damage system
before enabling. Please capture the eastern field row at 40 and 150 m
and the south-east forest boundary at 150 m. See VEGETATION.md.

## After the first #915 capture

The first run at D:/Contention/work/915/a has 32 named models and
13 fallback plots. Use these additional inputs from Saved/Court/Organic
in the art checkout. Please keep the original capture and shared
import sources for the comparison.

1. Use Homes/SM_village_cottage and Homes/SM_village_barn from #925.
   Each has an FBX, a JSON for the shared importer and two adjacent
   weather masks. Use the original mesh names and bind slots by name
   as described in BUILDINGS.md. Check 9 by 7 m and 12 by 8 m wall
   sockets respectively, with all four cottage and nine barn placements.
   Keep the entrance offsets in the models. Check map 01 as well.
2. For the replacement SM_ValeStreet in #921, use StreetPass as
   CONTENTION_VALE. The church file is unchanged. At the shop the old
   west ramp was dark and grass penetrated it. Exclude grass across the
   entire gravel fan. Retain the game's gravel parking and bus shelter.
3. Check the straight churchyard wall and repeated roof shapes against
   the village photograph at 150 m. Repeat all five #915 poses. The names containing 5m use CameraHeight
   and clamp to the 12 m minimum. Keep those for comparison. If a true
   5 m inspection is needed, add a separate CameraMatch shot. The gallery
   follows the original settings. The Blender lighting differs, especially
   from the low sun. Please return the log, frame times and new captures
   before deciding on the look.

## Intact building comparison after the #933 baseline

The art checkout has [pinned inputs](../../tools/art/court/vale_intact_inputs.json)
for the two Homes exports and the replacement StreetPass. Keep those
locations for the first run. Readback of the new western gravel entrance
at y=501 found 260 panels. The highest corner was 0.107 m above the
rendered grade. Check the shop approach for daylight under the lip and
grass coming through the gravel in the live village_40 capture.

After the planned #933 to #935 comparisons, please try the independent
[weathered exterior set](../../tools/art/court/INTACT.md) in Vale only.
Use Saved/Court/Organic/Intact in the art checkout. Its intact.json
has SHA-256
`8b3dd2f8870d9970f7681c99297d850da73c344f1d4552e7a0ed3b984e6bb634`.
The [release record](../../tools/art/court/vale_intact_release.json)
pins every mesh, importer record and texture. All 45 plot variants have
the fitted silhouettes. They include 21 buildings with gutters, seven
breaks and five sets of ridge caps. The trims leave with the intact
mesh on damage. Preserve the current mesh as the fallback. Keep the
original shared assets on map 01.

Please compare the 40 m facades and 150 m roof colours, check the
four cottages and nine village barns by ID and post the same five
Battle poses. Measure the cost of 45 unique LOD0 meshes and their maps
at 150 m. The set has 1,413,770 source triangles before any runtime
reduction. The Blender review cannot settle the lighting or frame time.

## Mill Lane look study · #916

Keep the #933–935 and #941 paths, hashes and import order. The new
private `Saved/Court/Organic/MillLane/index.html` is a Blender comparison
for PO review. See `tools/art/court/MILL.md`. No new import is requested.

If the PO selects any of this treatment, try just the 150 × 150 m patch
first. Apply the local grade delta once on top of the Vale landform.
The ditch is shallow presentation detail. There is no new sight blocker
requested. The dense planting is provisional and needs a check against
the sim's cover and sight lines. Please flag any misleading screen of
trees before wider use. Budget the 707 tree and shrub placements and
dense individual grass blades for real time before considering adoption.
Reuse the live shop parking and shelter to avoid duplicate geometry.

For judgement please return the original village 40 m and low-sun 150 m
Battle poses, the frame times at both, and a check of the gravel fan
from the road. The gable panel has no matching #915 capture. The three
new renders use different lighting from Battle.

## Terrain follow-up · #916

The terrain comparison is `Saved/Court/Organic/MillTerrain/index.html`.
The two Battle choices use the private #933 after shots. The main gallery
in #936 keeps only the three current Vale pictures. See the preceding
Mill Lane section for the unchanged engine package order.

At 40 m the #933 entrance meets the ground. The abrupt change from mud
to pale gravel and the grass within the fan remain visible. For an
engine trial, sample a continuous ground mask on both the gravel fan
and the adjoining terrain. Exclude tall plants on the wheel bed and
keep the approach to the road clear. At 150 m check how the wheel marks
die away in the turning areas. Avoid showing the old circular patches
and broad path strips over the new wear.

The study's denser soil surface, furrows, ditch and banks are local
presentation experiments. Keep the simulation and existing grade files
unchanged. The extra grade reaches about 0.9 m in the outer folds.
If that hides a unit from view, flag the location for a sight-line
decision before carrying the fold into Battle. No new occlusion rule
is assumed. The dense offline grass and geometry need a real-time
budget before adoption.

## Late autumn, visible cover and damage · #916

Open `Saved/Court/Organic/MillAutumn/index.html` and select **Inspect game
objects** for the intact footprints. The two Battle comparisons now use
the #934 after captures. This is a private Blender target for one 150 m
square. Leave the #933–935 inputs and hashes alone.

At 40 m the #934 ruts end at a sharp gravel edge and the pavement stops
in square steps. Carry the wear across the join, recess kerbs at drives
and keep the road crown drier than the broken edges. At 150 m the dark
yard ends read as flat polygons. Use the approach direction and actual
doors for the wear. Keep the foliage, lighting and ground in one season.
The Vale dressing calls for late autumn under overcast light. Use bare
fruit, birch, lime and yard crowns here with occasional ivy or privet in
the hedge. Keep the dry oak and evergreen exceptions elsewhere. Check
the silhouette of the hedge, brightness of the churchyard coping, damp
plinths and downpipe stains beside the credited photos.

Please check these in Battle before carrying the study across.

- Bind shop_car, shop_van, shop_delivery and bus_stop to their map IDs.
  The stop centres on (521, 508), by the pole. Its sight rule is opaque
  at ground level. The study uses solid panels. The rear delivery trailer
  occupies cells (273, 245) and (274, 245). Confirm the garages follow
  their long footprint axes. Retire details with the owning object when
  it is crushed or destroyed. Avoid a second static copy on the street.
- Remove hedge stems, retained leaves and attached dressing by damaged
  cell. Keep the wall low enough to see over. Show thinning, cleared gaps,
  broken coping, standing and fallen trees. Hide intact finishes, roof
  seams, shutters and gutter runs with damaged building sections. Check
  both a fresh frame and a reloaded damaged battle.
- For surface checks compare the road, wet verge, track, churchyard wall,
  cars, shelter and shop. SurfaceAt currently requests building plaster
  for every shed, including the metal stop. Urban concrete can also be
  chosen on visible gravel. Please keep damage and sight on the simulation
  cells and consider a visual material override at the contact point.
  Verify craters affect the visible road and track surface, water stays
  clear and overlapping feature damage reveals the right ground state.
- Small verge plants, signposts, paving, rails and utility lines have no
  independent gameplay footprint here. If any should obstruct sight,
  grant cover or take persistent damage, please request a design or sim
  decision. Avoid presenting them as durable barriers in the meantime.

Please return the same two cameras before and after damage, with frame
times. The inspector shows the initial grid only. It cannot verify live
visibility, effects or destruction.

## Churchyard and lighting follow-up · #916

The current local comparison is `Saved/Court/Organic/MillParish/index.html`.
Select a village camera and then Day, Night · lights on or Night · lights
off. The day comparison still uses #934. The night pair is an art study
with one fixed exposure. The painted windows, porch lights and lamps are
a proposed look. No services or power outages were simulated.

1. Preserve the low wall and the church gate between (503, 530) and
   (503, 536). Carry the limewash, damp plinth and muted individual coping
   tiles into the existing wall sections. Keep their bases seated on the
   grade. Retire the cap and face together on section damage. Check that
   the wall still reads low at both cameras.
2. Keep grass short on maintained ground and long in the ditch and next
   to hedges. Use dark mud in traffic and drainage, broken stubble on
   resting plots, small tended beds and seed heads near graves. Avoid
   regular stripes, visible scan repeats and abrupt changes at tile edges.
   These are visual details with no new sight or cover rules.
3. The Vale dressing calls these low-voltage power poles and wires.
   The staging street has the wires, poles and arms in one mesh. If
   outages are wanted, please request a design decision on local supply
   groups for lamps and buildings, maps without a supply, and what stays
   lit independently. Keep persistent supply state in the simulation if
   it affects play. Show the same view before and after loss of supply
   and after reload. Keep night exposure fixed across the change.
4. Please separate clock, weather, seasonal art and surface wetness.
   The #331 look presets and the weather design in #913 cover different
   work. A low-sun capture alone cannot demonstrate sunrise, sunset or a
   running clock. Match any future fog and rain to the game state from
   #938 and #940. Test dew as a morning surface change independently of
   rain. Snow cover and leaf-on summer need separate art and seasonal
   checks. Please return 40 m and 150 m Battle frames with frame times.

## #904 and #950 follow-up import

Refresh the four puff sheets and building_fire from Saved/Court/Combat/Followup.
Add puff_dust for dry tracks and soil. Use followup.json for the timing and
colour space. Compare the unmasked puffs at 40 m and 150 m and scrub the fire
through frames 16–25. Check M_Loam on instanced craters after reimport before
retiring the usage workaround. This branch changes the offline importer only.

### Codex · 15 December · Vale ground and effects review

The gallery now opens with #934 before and #935 after at 40 m and 150 m.
The close view shows a hard transition into the road and soft wheel marks.
The unique colour and substrate maps allocate a pixel to 25 cm. In the art
bake some wheel marks start only one to three pixels wide before a 0.84 px
blur. The fine grass and soil scans cannot restore the missing edge geometry.
For a first Unreal trial, keep the 4K map and use the existing fine soil
sample to vary coverage only through mixed grass and dirt near the camera.
Test narrower, broken wheel edges and the drive apron in the same two shots.
Please check mip choice, texture residency and frame time. The #933–935
inputs are unchanged. No visibility rule is requested.

For #907 see Saved/Art/index.html under Effects. These are staged studies
of timing and contact lighting. Please capture the same sequence on a visible
vehicle in battle with a short impact, time for smoke and a smaller delayed
fire on the truck. Keep the intermittent cook-off distinct. Show the whole
model and contact shadows at close range and compare at 40 m and 150 m.
Check for detached flame bases, light bleeding across opaque surfaces and
smoke that vanishes in front of the hull. Only show outcomes allowed by the
simulation. Please also capture the upstairs window fire for #714 when bound.

### Codex · 15 December · What one vehicle hit should change

The PO rejected the #960 effects on intact models. The Effects tab now
uses one ADC cargo truck. The benchmark is a staged hit on the cargo
cover with exposed load, body movement, a spreading burn and falling
debris. Check Intact and Damaged with all flames hidden. The Unreal tab
shows a different test from #957 and is the current engine reference.
The staged timing is compressed for inspection. It is not balance data.

#### What main actually delivers at 90feb6f

* In simcore/src/world.cpp the hit and penetration records carry the
  shooter, target and weapon. VehicleDamaged supplies the outcome, with
  no weapon or shooter attribution on that record. There is no persistent
  vehicle panel contact. BuildingHit and SectionDamaged already have a
  separate section model in simcore/include/simcore/world.h.
* In UContentionVfxComponent the death outcome starts AddWreck at
  Ground(Pos(target), BurningRoofCm). The presentation picks whether a
  knocked-out wreck catches and the delay. WreckLevels controls the
  visual burn and smoulder. The current hatch offsets are cosmetic.
  A particle cannot inflict further damage. The #964 socket import work
  alone cannot add an ongoing fire rule.

#### Requests for the lead, simulation and design lanes

1. Give each impact a stable event identifier and retain its cause through
   the outcome. Provide a vehicle-local region and contact for presentation,
   or mark the contact unknown. Never present an invented precise strike as
   a measured one. Keep cosmetic interpolation out of state decisions.
2. Allow an initially surviving vehicle to ignite at the damaged region.
   The sim owns region condition, burning state, extinguishing, progression
   and any later loss of function. A second failure needs its own tick and
   attribution even with no new incoming hit. Smoke only, extinguished
   and already destroyed are distinct cases. Define the rules in design
   data. Do not infer a kill from the presence of a flame.
3. Separate decorative embers from a sim-owned burning debris or ground
   hazard. If the latter can spread, the sim chooses its cell, lifetime and
   consequences. Represent the result on the ground after contact. Require
   deterministic replay and identical outcomes with effects disabled, at
   different frame rates and after save/load. No gameplay reads Chaos or
   Niagara collisions. Keep building fire progression with #714.

#### Request for Unreal #907

Keep one model identity across the hit. Resolve any presentation contact
once in vehicle-local space and reuse it for hit marks, geometry changes,
light and smoke. Preserve earlier damage when the model moves, leaves
view or changes detail level. Fire should be visible through the opening,
occluded by the sides, and leave darkened panels after it goes out. Use
bounded debris and lights. A purely decorative landing may put a brief
spark on the ground. Only authoritative hazards may show ongoing spread.

Private cover states are in Saved/Court/Organic/TruckCovers/covers.json.
Match the six FBXs against tools/art/court/truck_covers.json. They use
the Motorpool adc_logistics vehicle pivot in metres, front -Y. Mount one
cover at a time on the matching uncovered Motorpool body. Do not stack it
on a closed cover or substitute it on the old run-13 truck. DustPaint,
DarkSteel and Canvas use the Yard/haul.png UVs, Char is a matte burnt
edge. Use two-sided cloth. The Fire anchor is local to this study only.
The frame numbers are for the offline movie. The rail deformation,
supports, lamp and gas remain in the Blender study.

Please deliver a continuous in-game recording from before the strike
through the later change of state and a still after the effects subside.
Include the event trace and the same action at 40 m and 150 m. Test two
different hit regions, movement after a nonfatal hit, an extinguished
case, a clean replay with VFX off and five active wrecks with frame cost.
No roster-wide or look approval from this single staged example.

## Truck fire and smoke at the Vale gate · #907 and #916

Please test the [damaged truck](../../tools/art/court/BODYWORK.md)
cold first, then compare the existing wreck treatment with the
[cab-specific layers](../../tools/art/court/CAB_FIRE.md) under
`Saved/Court/Organic/CabFire`. Bind the light and flame to the broken
opening in the mesh. Check the pillars still occlude the flame during
an orbit. Anchor smoke above the opening. Keep the mark on the road
after the glow fades. The offline volume film is the art target only.

Please return matched live 40 m and 150 m views with HUD off, plus an
uninterrupted run with sound. Hold on the cold and burnt states, move
away and return. Log frame times, memory and overdraw with the base
column, lights and decals toggled separately and with five simultaneous
fires. Confirm the damaged survivor never gets a cosmetic wreck fire.
Any further gameplay damage, spreading fire or changes to visibility
need authoritative simulation support. Keep those decisions with the lead.

### Codex · 17 December · #1040 run 13 parts ready

The matched set is in `Saved/Court/Wreck1040/Import` with SHA-256
`46d41b542777818393cb80e9cf1dabe489a48512b155f1b9d58b50f5e9c050b4`
for `wrecks.json`. Eight units, six parts each. The new destination is
`/Game/Bench/Court/Combat/Wreck13`. Keep the original kit for fallback.

For #907 please bind only complete pairs. Keep the last relative yaw on
`burnt` + `seated`, or `disabled` + `disabled_seated` after immobilisation.
The new knockout bodies have no gun. Apply the existing kit yaw to the
hull, parent the seated piece to its Turret socket and apply only the
saved relative gun yaw there. For `turret_off` + `detached`, start the
piece by aligning the two Turret sockets at the last bearing before
the throw. The old compiled centre offsets belong to the old kit.
Keep brew-up selection with the sim, including which vehicles can throw
a turret. Check rollback if a piece is missing. Please rebuild the cook
with the corrected M_BurntSteel when the editor pass is confirmed.

### Codex · 17 December · #916 independent light vehicle doors

Both run 13 light vehicles now have four separable panels, broken
windows and bent variants at all three detail levels. The private kit
is in `Saved/Court/Body916/Panels`. The SHA-256 of doors.json is
`93e576b0f6e8138ab734a80a91458d58f1f271e0c4b691e0190581a2093eed2c`.
All 84 FBXs passed the Blender checks against the #634 handover.
See [DOORS.md](../../tools/art/court/DOORS.md) for the import settings,
hinge transforms, plate and glass contacts and ground support points.

For #907 please keep the normal whole hull until damage requires a
split. Use a confirmed vehicle hit and a resolved contact, never the
nearest vehicle or a timed sequence. Retain each missing piece through
immobilisation, culling and return. Pool loose panels at the event site.
Please check the draw cost in battle at both heights. This is a survivor
kit only. Knockout continuity and engine binding are still outstanding.

### Codex · 17 December · #916 survivor to wreck handoff

The companion to the split light vehicles is ready at
`Saved/Court/Body916/Ash`. The SHA-256 of wreck_doors.json is
`e6cd53da7e67ed0d687c17de7fc87b732c9c1ff4f6058d688acba6ec928b2497`.
Its six lower meshes retain the original Wreck13 turret and effect
points. The 72 panels use per-pose hinge offsets and BurntSteel.
The previous packages have not moved.

For #907 please carry the four choices across the swap. Reuse the
matching turret pair, keep detached debris in world space and never
fill a missing opening. Each attached piece has the wreck lean baked
in. Use its mount_m with identity relative rotation. See
[DOORS.md](../../tools/art/court/DOORS.md) for the axes and fit test.
Blender passed all 78 meshes. Live hits, fallback, fire and cost are
still open.

### Codex · 17 December · #904 crew MG burst

The private pack is at `Saved/Court/Burst904`. See [the playback notes](../../tools/art/court/MG_BURST.md)
and [file hashes](../../tools/art/court/mg_release.json). The UE 5.8 stage
reopened the ISM material and atlas. The firing views come from the same
gas volumes. There are five takes, four tracer profiles and three edits
of the existing MG recording in each of four distance layers.

For Unreal, please attach the visible crew flash to the deployed #1031
prop muzzle. Start a six-cell clip from burst.json at 0, 70 and 140 ms. Keep the shot,
visibility clip, tracer eligibility, #1046 miss point and arrival intact.
The new streak expects five floats and length along V. The current streak
batch uses three floats and length along U. Play one sound edit per admitted
MG voice with the existing sound delay. Please check dropped voices, fog,
contact with the barrel through recoil and frame cost in a busy fight at
40 m and 150 m. The pack has no live binding yet.

### Codex · 17 December · #1035 and #714 ruin surfaces

The fire2 log confirms 24 charred slots on village_house_1 and 25 on
the rebuilt village_barn with the fallback. The material pack for
those groups is at `Saved/Court/Fire1035`. See [the binding and
checks](../../tools/art/court/RUIN_FIRE.md) and [release hashes](../../tools/art/court/ruin_fire_release.json).

Please use the six M_BurntRuin materials on existing ruin kit
components in stages 3 and 4 before the flat fallback. Keep the Dust
suffix on residue and set BurnTile per group from ruin_fire.json.
Use each opening's XZ in the **piece instance** transform as a
candidate anchor. Start 5 cm inside the opening. Skip PushFlip's
half-size camera pull on window flames so the surround can hide their
base. Offset local z by a quarter of the smaller opening
dimension up for smoke or down for the flame base. Skip the existing
extra offsets here. A fixed 60 cm rise would hit masonry at 244 of
255 openings. Rebuild these anchors on kit changes. Solid walls and
full rubble get no guessed windows. These points do not apply to an
intact model or a procedural shell. Keep the sim smoke disc and the
stage timing. Check the barn after the rebuild, the cold house, reload
and cost with three fires and five burning wrecks at both game heights.
No live binding or visual acceptance yet.

### Codex · 17 December · #1035 and #714 roof smoke

The [volume and controls](../../tools/art/court/ROOF_SMOKE.md) are
ready for an Unreal trial under `Saved/Court/Roof1035`. The [five
hashes](../../tools/art/court/column_release.json) include the Unreal
material, volume and editor source. Keep the #1068 burnt surfaces.

Please substitute one pooled cube for PartColumn in the near fire path.
Keep the sim's cloud centre and ground smoke, existing stage timing,
windows, smoulder and fallback. For standing Vale models use the
[roof heights](../../tools/art/court/column_roots.json) from the drawn
mesh. Only the visible column on west_3 and west_7 shifts 2 m east
to clear the open corner. Keep the sim cell. Drop the model offset
on a swap and follow the remaining storeys. Keep wind in sync.

Prepare the instanced component before the first view. A late-created
component was blank in a single-frame editor test. Check this in game
with a new fire and when reusing a slot. Profile both heights under
the three-fire, five-wreck load. The texture is 9 MiB on the test GPU.
No live cost or visual acceptance yet.

### Codex · 17 December · #1073 and #1035 window fire

[Private opening pack](../../tools/art/court/HEARTH.md) and
[hashes](../../tools/art/court/hearth_release.json) for Saved/Court/Soot1035.
Keep #1068 intact. Use M_Streak for stages 1–2 and M_Hearth inside
the kit openings. Bind by opening ordinal and instance. Restore
M_BurntRuin at stage 3 and remove flames at stage 4.

The #1035 fire3 barn uses procedural windows until stage 3. Its panels
cover the wall. Please expose the actual FFacadeWriter::Window frames
and free margins for M_HearthPane. Keep the sim clock and WindowAlight
order. Drop duplicate rectangular soot and front-facing flame cards
where the pack is active. Rebuild when the walls change. Keep unknown
intact models on the fallback.

The clean SM6 stage passed the two camera checks with separate marks
on neighbouring windows and repeated wall pieces. Test the barn swap,
the cold building, reload, daylight and combined cost in the battle.
The tall roof flames after collapse and fallen charred timber remain
separate work. No live binding or PO acceptance yet.

### Codex · 18 December · #1081 tank gun dust ready for binding

The private [tank blast](../../tools/art/court/MUZZLE.md) in
Saved/Court/Bore1081 has seven packages and four source files.
[Hashes](../../tools/art/court/muzzle_release.json) cover all 11.
Install the new Bench/Court/Bore subtree only. Use one M_Lift and
one M_Jet cube per admitted tank shot in place of the six BlastDust
and two PuffDust calls. Keep flash, sound, tracer, shot clock and
visibility. No changes to simulation or /Game/Fx.

Use muzzle.py for custom floats and the trunnion, barrel and pitch.
The intact ADC and EDP MBT lips sit 6.2 m ahead of hull origin at
level forward yaw. The current Tip is 1.6 m out on a level shot.
Damaged variants have baked angles. Please check the flash alignment
alongside both effects. Project the lip onto DrawnGroundM for dust.
Use the nine heights on even ground and a 32² R8 profile per shot
on banks and ditches. Keep the jet grey when the terrain tint changes.

Both camera checks and the six Vale terrain fixtures passed on SM6.
Please bind and check ten firing tanks at 40 and 150 m in the live
battle, including the rough-ground upload, particle counts, GPU time
and frame pacing. The lead's live comparison remains open.

### Codex · 18 December · missile smoke for #904 after #1062

The [trail](../../tools/art/court/WAKE.md) in Saved/Court/Wake1062
has [three pinned files](../../tools/art/court/wake_release.json).
Install just the two packages under Bench/Court/Wake. Leave the
existing puff material and /Game/Fx alone.

Please bind M_Wake on the #1062 rocket and missile line segments.
Keep the same six floats, with RGB in 0–2, trail alpha in 3, integer
P.Cell in 4 and age / P.Life in 5. For these segments try a 55 ms
fade-in and multiply alpha by Real / Size to offset distant overlap.
The shader maps the plane's long axis onto V. Keep the shot clock,
motor, light, tracer, sound, wind, visibility, budgets and fallback.

In the private controlled test, the gap from motor to 5% opacity
fell from 5.57 to 2.44 m at 40 m and from 4.04 to 2.23 m at 150 m.
Please check the actual missile clock at low frame rates, long flights,
contrast in flat light, sorting where the trail crosses blast dust and
mixed battle cost. The comparison uses continuous release times.
Live binding and acceptance remain open.

One more timing change for the Unreal lane to trial. Render calls
TrailMissiles after building the particle arrays. Draw new guided
segments in their crossing frame, using the bounded time since
crossing in WAKE.md. With the new strip and a 30 Hz clock, that cut
the measured gap from 8.03 to 2.44 m at the 40 m camera in staging.
Keep simulation and impact time unchanged.

### Art · 18 December 2026 · #1035 and #1073 · fire on dropped roof bays

Unreal lane, please trial [GABLE.md](../../tools/art/court/GABLE.md)
and [the seven pinned files](../../tools/art/court/gable_release.json)
in `Saved/Court/Gable1035`. When StageFallen has a real fallen bay,
replace the high `PartRoofFlame` cards with a low fire on that piece.
Carry its transform and ID from the ruin draw. Use the supplied points
for sparks, the base of the column and subsequent smoulder. Retain
charred timbers after the flame dies. Houses with no matching mesh
still need a placed bay inside the exposed shell. Please check the barn
and house through the swap and reload, against the standing walls,
under battle lighting at both cameras. Measure mixed battle cost and
sorting with smoke. The private UE test covers six roof meshes. Live
binding and acceptance remain open.

### Art · 18 December 2026 · #1035 and #1073 · smoke during roof loss

Unreal lane, please use the [PLUME.md](../../tools/art/court/PLUME.md)
variant when trialling the building smoke column. Add the one material
in `Saved/Court/Plume1035` beside the original Roof1035 set. Same
transform, 11 floats and shared volume. Keep one column per burning
house even with several [Gable](../../tools/art/court/GABLE.md) bays.
Compare M_RoofPlume with M_RoofSmoke on the three-fire, five-wreck
run. Watch the plume as the roof drops and the last smoke lifts away.

In staging the new material tracked growth more closely in both
views. With 15 overlapping columns it saved 0.52–0.58 ms at 40 m.
The 150 m cost was mixed. Check timing in the battle and preserve
the sim cloud. The live binding and acceptance are still open.

### Art · 18 December 2026 · #1031 and #916 · deployed gun contrast

Unreal lane, please trial [BELT.md](../../tools/art/court/BELT.md)
on the two deployed GPMGs in Vale. The three files in
`Saved/Court/Belt1031` total 22,844 bytes. Assign MI_Belt_adc or
MI_Belt_edp to slot 0 of the matching deployed gun only. Keep the
original kit fallback and clear any override on pack-up.

Ground contrast improved in 256/256 private views at 40 m and
252/256 at 150 m. At the far camera please include the weaker side
view with sun elevation 23°, light yaw 97° and camera yaw 88°.
Check movement, contact with the gunner, bursts and frame cost
in battle. Binding and acceptance are open.

### Art · 18 December 2026 · #904 and #916 · road and soil impacts

Unreal lane, please try the [surface bursts](../../tools/art/court/EJECT.md)
in `Saved/Court/Eject904` on matched road and dry field hits in Vale.
The battle currently sends one effect two soil colours. Replace its dirt
column, low dust and debris together on those hits. Keep one crater,
flash, fireball, light, shake, long smoke and sound at the actual contact.
Use the existing effect where surface or contact is uncertain.

One instanced box and one chip mesh per hit. Hold yaw and seed through
settling and recover the cold state on camera return. Use a locally
flat patch with no other receivers. The chips settle against a plane.
Test cuts, slopes, moving occluders, admission, sound and visibility in
battle. Compare the two sampling settings through the impact frame and
after the dust clears. The private timings in EJECT.md include readback.
Live cost, binding and acceptance remain open.

### Art · 18 December 2026 · #907 and #916 · Wreck13 paint and door sockets

The pale Wreck13 paint is baked into the vertex colours. The old
M_BurntSteel material is still right for Vehicles. Please apply the
[Wreck13 upgrade](../../tools/art/court/WRECK_KIT.md) on a private
project copy. On the original kit it reimports six light vehicle bodies and
changes the material alone on the other 42 pieces. Reopen
with verify enabled and try both death fates under the battle lights.
The optional delivery at `Saved/Court/Char907/Install` contains the
new material and 78 burnt light vehicle parts. Earlier pins stand.

For [door continuity](../../tools/art/court/DOORS.md) use the matching
carrier and its `Door_<key>` sockets. Keep the upper mesh and bearing.
Preserve the four choices through knockout, culling and camera return.
Leave absent panels out. Keep the unsplit fallback when no door has
changed or any part is missing. Please check #1107 contact mapping,
fire at the retained sockets and cost with five burning wrecks.
The art probe exercises model states only. Binding and acceptance
remain open.

### Art · 18 December 2026 · #907 and #916 · doors after release

[Door flight](../../tools/art/court/DOOR_FLIGHT.md) is ready for the
Unreal lane. The private profiles in `Saved/Court/Tumble907` fit the
eight driving-kit bent panels. On a confirmed separation keep the gap
on the hull and hand a pooled piece the current mounted world pose,
inherited velocity, local plate contact and outward impulse. #1110
alone gives no precise contact. Please use the same point as the hit
effect or leave the door in place. Keep moving debris independent of
the wreck. Sample the drawn ground and road surfaces. Check return
from culling, a turn after release and cost with five burning wrecks
at both heights before acceptance. This helper has no battle binding.

### Art · 18 December 2026 · #907 and #916 · local hit placement

For the doors run see [panel contact](../../tools/art/court/DOOR_CONTACT.md).
The private `Saved/Court/Strike907/door_surfaces.h` fits both driving
poses. AimPoint uses 180 cm, leaving an intact broadside hit at 120 cm
height about 79 cm outside the plate. Use the confirmed shot's actual
line, signed side and current panel state. Only the placeholder mode
continues the line beyond that aim radius. Use the same surface point
for the tracer, impact and sound. Leave panels alone on a cage or
fitting hit. Preserve the changed key through knockout.

The combined COURT_CONTACTS run passed against all 102,400 reference
lines on 18 December. Repeat before binding if inputs or code change.
The private Unreal alignment checks passed. The normal level shot is
below the glass. Check a higher incoming line separately. Live binding,
performance and acceptance are still open.

### Art · 18 December 2026 · #907 and #916 · persistent plate marks

For the LTV door pass after #1121, use [plate scars](../../tools/art/court/PLATE_SCARS.md).
The generated sheets and three material packages are in
`Saved/Court/Metal907`. On a confirmed visible steel hit, record the
verdict and terminal vector on the vehicle before changing the panel.
Repack for the visible mesh after a bend or knockout. Give a released
panel its own copy. Leave the hull gap empty. Reset overrides and 32
primitive floats on reuse. Keep wheels and hull animation separate.

Both marks registered at all 420 clear 40 m sample sites in staging.
Three of 816 clear 150 m cases fell below the test threshold. Keep
larger changes legible at distance. Please check a pair of hits on a
turning target, removal, firelight, return from culling and cost with
five burning wrecks in Vale. Battle binding and acceptance remain open.

### 18 Dec · #916 / #907 · Wreck fire and oil column for the Unreal lane

[Hull fire](../../tools/art/court/HULL_FIRE.md) has the five hashes,
two existing column dependencies, slot layout and staging costs.
The local delivery is `Saved/Court/Hull907`. No live content has changed.

Please bind a single cube to the visible ignited Wreck13 hull's world
`Fire` socket in ContentionVfxComponent. Use WreckLevels and the existing
age and phase. Replace both WreckFire draws and the OilColumn base
together. Avoid duplicate black smoke in the first 14.4 m. Keep released
smoke, grey smoulder, flash and jets. Use the baked centroid and gain in
the existing light pool. Keep current fallback, visibility rules and
simulation authority. Check ignition, delayed burn, extinction, wind,
turret loss, ground spill, light reuse and cull return in Vale at 40
and 150 m. Profile five nearby wrecks plus overlapping distant columns
with combat active. Battle integration, cost and visual acceptance remain open.

### 18 Dec · #916 / #907 · LTV window loss

Unreal lane, please try [WINDOW_GLASS.md](../../tools/art/court/WINDOW_GLASS.md)
on the existing split doors. `Saved/Court/Glass907` has the two UE
assets, FBX and six original sound cues. Preserve the current impact
verdict, event time and visibility. Only a confirmed high glass hit
and the first successful whole to broken change can release chips.
Keep the opening when transient effects are culled. Leave it on the
wreck too. Use one pooled mesh batch on clear planar patches, one
crack at contact and at most one scatter cue on first hard landing.

In the private 150 m check the gap changed 18–29 pixels and the
chips 2–9. Please check a moving and immobilised vehicle, a second
shot through the opening, culling, an occluding wall, audio timing and
cost in a busy Vale engagement. Binding and visual acceptance are open.

### 18 Dec · #916 / #907 · retain damage from contact to wreck

Unreal lane, use [HIT_CONTINUITY.md](../../tools/art/court/HIT_CONTINUITY.md)
as the single entry point for the LTV handoffs above. The private
packages and paths have not changed. Bind the visible paired contact
before the wreck swap and share the returned point and clock with the
tracer, impact and sound. Keep damage with the vehicle across culling.
Preserve an empty door even when debris is over budget. Use the
original kit as a fallback if the split meshes are unavailable.

Please exercise a turning LTV, two hits on the same tick, a real pane
strike, a detached marked door and the killing hit in Vale. Check
visibility, replay, sound and five simultaneous wrecks at 40 and 150 m.
Compare frame cost and draw calls with the same fight on single hulls.
Private assembly checks passed. Live binding and acceptance remain open.

### 18 Dec · #916 / #907 · penetration smoke on a moving vehicle

Unreal lane, please use [VENT.md](../../tools/art/court/VENT.md)
with the confirmed LTV strike. At 6 m/s, the sixth scheduled puff on
main 3b69939 starts 11.25 m behind the moving vehicle. The new source
follows the actual puncture while air already released keeps drifting.
Try the four files under `Saved/Court/Vent907` with the same body and
paint handoff. Replace just the six delayed puffs for an admitted trail.
Keep the existing flash, sound, sparks and lamp at the strike.

Check the same moving, turning and stopped target in Vale with five
simultaneous hits. Watch the hole at 40 m and the trail at 150 m.
Include loss of the door, fog, camera return and ignition. Please measure
native and GPU costs alongside hull fire. Live binding and acceptance
remain open.

### Codex, 18 December 2026 | #904 and #916 | craters on changing ground

Unreal lane, please trial [RIM.md](../../tools/art/court/RIM.md) for
admitted Vale craters. The existing #906 mesh sits relative to the
original grade. Bind the new surface to the installed damage tiles
including ground lift, and refresh overlapping marks after a new hit.
Use the separate asphalt cut only on confirmed compatible road surfaces.
Keep the old fallback elsewhere. The nine private files are under
`Saved/Court/Rim904`. All changes here are presentation only.

Check both sizes, a nearby second impact, culling and return, rain,
tile seams and road edges at 40 m and 150 m. Please measure the cost
of updates and steady drawing at the battle cap, including the existing
surface burst and debris. Battle binding and acceptance remain open.

### Codex, 18 December 2026 | #904 and #916 | fragment landings

Unreal lane, please pair [LANDING.md](../../tools/art/court/LANDING.md)
with the Rim trial. The four private packages in `Saved/Court/Landing904`
replace only the Eject solids. Use one shared grade texture and one
17-float batch per material. Start from the same confirmed point as the
air and sound. Keep the original launch Z. Refresh after the installed
draw tiles change. The handoff includes the C++ fitter and the matching
Rim stamp. The 3.5 second terminal age applies to the solid batch.

Check a slope, road cut and overlapping hits in Vale at 40 m and 150 m.
Look for pieces hanging across a torn lip or passing into a nearby
obstacle. Please profile native height reads, texture uploads and GPU
time under a 30-hit barrage, including already settled debris.
The private checks leave live binding, performance and acceptance open.

### Codex · 18 December · #1081 tank gun dust follow-up

For Unreal, please trial the [directional Lift volume](../../tools/art/court/FRONT.md)
from `Saved/Court/Front1081` once the private editor checks are confirmed.
The new four-file pin is `tools/art/court/front_release.json`.
Select that pin and source together and pass `front=True` to the existing
builder for build and verification. Keep Bore1081 for the control run.

At 0.512 s the packed dust averages 69 cm high ahead of the gun and
34 cm at the sides. Both used to be 37 cm. Check for separate spurs and
rolling dust above the low spray at 40 m, preserving the hollow centre
and the 150 m read. Keep the gas and placement from #1126. Please check
crosswind, a bank, wet ground and a simultaneous volley on both tanks.
Compare battle cost against the current Bore binding with the same shots
and cameras. Leave live acceptance open.

### Codex · 18 December · #907 road spill trial

[Spill907](../../tools/art/court/SPILL.md) adds a growing road film,
low fire in the wet area and a cold stain. The four pinned files in
`Saved/Court/Spill907` use the Rim grid and HullFire gas volume.
Please trial one stationary, visible wreck on a known road. Feed the
actual release point below the damaged hull. Keep it on the ground
after the fire dies. Use the same seed, mark age and recorded state
when returning to the street.

Please confirm which recorded event permits a leak and a burning
pool. Until that decision, keep the spill out of default wreck
playback. A broken door or hit alone cannot establish a fuel leak.
The art supplies no secondary damage, fuel consumption or fire spread.
If those are wanted, the sim lane needs to own the events.

Check a blocked verge, a slope, a camera return, cold residue and
five burning wrecks at 40 and 150 m. Profile the initial grade queries
and texture update with the draw cost. Live binding and acceptance
remain open.

### Codex · 18 December · #907 loose panel landings

[Clatter907](../../tools/art/court/PANEL_LANDING.md) follows a released
Run 13 door to the ground. Please connect the contact output of each
existing cosmetic flight to one sequence at 120 Hz. Look up the visible
surface under the loaded edge. Keep the short dust and sound there even
if the wreck moves away. Skip unsupported ground and hidden events.
Keep the existing missing door and settled piece when transient effects
are culled. No simulation changes are requested.

The local delivery in `Saved/Court/Clatter907` includes three packages,
their source sheet and twelve WAV edits. Design, please review the
[five registered sources](../../tools/art/court/clatter_sources.json),
derived uses and voice priority before any sound import. Unreal, please
check the split vehicle on road and soil, wetness, camera return,
occlusion, listener delay and overlapping releases at 40 and 150 m.
Profile with the other battle effects and audio active. Private tests
passed. Live binding, mix, cost and acceptance remain open.

### Codex · 18 December · #904 and #907 armour contacts

[Steel907](../../tools/art/court/STEEL.md) supplies the Run 13 tank
surfaces and an instanced strike material. Please trial it on paired,
visible bounces and penetrations. Use the actual arriving line and
posed target, keep the host chance roll, and test the reflected path
against visible geometry before admitting a long tracer. Put the end
of the incoming streak, flash and permitted hit sound at one contact.
Use the resolved plate on the split LTV. Keep existing penetration
smoke, light, fog rules and fallback. No simulation change requested.

For #1081, please check the rotation centre used in ContentionBore.
The imported intact turret rotates about 60 cm in Z. The existing
physical trunnion reference uses 40 cm. The 24 depth checks matched
the imported centre within 0.01 cm. To match the present material,
rotate both the physical trunnion and lip about the UV1 centre. The
four measured rows, including damaged guns, are in
`Saved/Court/Steel907/Mesh/trunnions.txt`.

Please measure the CPU cost at admission and the full battle cost at
40 and 150 m under overlapping fire. The staging checks cover hardware
occlusion, contact and sparks. The battle tracer, sound and acceptance
remain open.

## 18 December 2026 · #916 / #907 · persistent tank damage

Unreal lane, please bind the [armour finish](../../tools/art/court/TANK_SCARS.md)
after the tank contact lookup. The private bank and three materials
are in `Saved/Court/Patina907`. Keep the Steel907 inputs unchanged.
Record the confirmed strike once on the old pose. Carry surviving
marks across immobilisation, burning and separation. Hand upper data
to the thrown turret, clear pooled components and retain survivors
across culling. Use the current visibility rules and leave unpaired
events alone. No simulation changes requested.

Please check primitive floats 0–31 are free on the painted components,
preserve the existing gun and wheel parameters, and time the full
battle at 40 and 150 m. Include the EDP side fitting in the wreck check.
It can disappear on the simplified mesh. All 64 driving samples and
86 of 96 wreck samples changed base colour in the private stage.
Live binding, performance and visual acceptance remain open.

## 18 December 2026 · #916 and #1105 · exterior soot through roof loss

Unreal lane, please rebuild both window and burnt wall materials
from main using your existing setup_hearth.py and setup_ruin_fire.py.
The [wall notes](../../tools/art/court/LINTEL.md) cover the unchanged
paths and controls. Keep Fire1035, Soot1035 and the compiled tables.
No simulation change or new runtime textures. Lintel1035 is a private
comparison only. The existing game packages still need the rebuild.

At 40 and 150 m the wall beside the windows now kept 66–69% of clean
base luminance after collapse, up from 17–18% in the isolated test.
The black strip above the frame stayed below 9%. Stage 1 soot appears
earlier and stage 2 carries a taller trail. All sampled interior patches
matched the original char. No measured exterior patch in either version
was brighter than its unburnt surface. The reported pale circles still
need a live comparison with decals and lighting held fixed.

Please check the house, barn and procedural Vale walls through the
swap and after redraw. Include night, overlapping fire and battle cost.
Roof flame volume and the column are separate work.

## 18 December 2026 · #916, #1105 and #1106 · roof fire at collapse

Unreal lane, please rebuild the Gable and RoofSmoke materials with
`tools/unreal/setup_hearth.py` and `tools/unreal/setup_roof_column.py`.
The first also picks up the window changes from #1149. Keep the
current sources, tables, bay count, ember budget and stage timing.
Flare1035 is a private comparison only.

On six roof meshes at 40 and 150 m, the effective area of the hot
gas grew 2.35–3.29×. The steady plume retained 40–49% of the original
summed green in the daylight crop. The cold column and glow alone
matched. See the [roof checks](../../tools/art/court/FLARE.md).

Please check the broken timber silhouettes and rising embers on the
house and barn, including any gaps between burning bays. Keep the
night, wind, redraw, extinction and mixed battle timings open.
The private timings were noisy. Live rebuild and acceptance remain open.

### Bent LTV doors · 18 December · #916 and #907

Unreal lane, please try the [folded finish](../../tools/art/court/CREASE.md)
after the #1147 split kit. Private `Saved/Court/Crease907` is ready.
Keep the Metal907 and Body916 files unchanged. Build into a dedicated
vehicle folder and verify all 32 instances before changing slot 0 of
the bent meshes only. The presenter already follows mesh defaults.
Leave the other states and the original fallback alone. A future
per-impact override needs to preserve this fold in the same material.

Please check broken glass beside bent steel on both sides, in motion,
in firelight, after knockout and after camera return. The difference
from a broken door increased in all 40 mounted cases at 40 m. At 150 m
it decreased in nine wreck views, most on ADC disabled neg_rear.
Check that one in Vale. Measure GPU time and material changes with
multiple hits and fires. Private tests only. Battle and PO acceptance
remain open.

### Shell smoke · 18 December · #916 and #904

Unreal lane, please trial the [replacement heavy smoke](../../tools/art/court/BILLOW.md)
on `T_FxSmokeHeavy` from `Saved/Court/Billow904/smoke_heavy.png`.
Keep one existing smoke emitter on both #1154 paths. The Combat
package and surface kit are unchanged. At 2.625 s the contrast of the
settled soil through smoke rose from 75% to 92% at 40 m and 71% to
90% at 150 m in the private test. Pale overlapping beds are a separate
problem with the surface material.

Please check the actual Vale volley and the fallback at both heights.
Follow sound and flash through the throw, especially 0.55–1.65 s.
Check drifting smoke across units, cold camera return, repeated shapes,
night and mixed battle GPU cost. Keep #1152 open. The planes in the
test approximate Niagara. Live playback and PO acceptance remain open.

### Mortar soil after #1154 · 18 December · #916 and #904

Unreal lane, for the pale strip between hits, rebuild both verge
materials via `tools/unreal/setup_eject.py` from the existing
`Saved/Court/Eject904/Bake`. The eight inputs and landing table are
unchanged. See [the measurements and pigment values](../../tools/art/court/EJECT.md).
Keep the original gains. The private Install copy predates this change.

The four-hit test left 35% mean soil cover between hits, down from
86%. Contrast from the fragments at 0.5 s increased about fourfold
at both heights. The clean reload passed. Please check for over-dark
soil and moving clods, first without the shell smoke trial and then
with it. Include settled timings. Thirty overlapping marks cost
0.52–0.57 ms more at 40 m on the isolated stage. Check the live
volley and camera return. #1152, Landing904 and acceptance remain open.

### 19 Dec · #907 and #916 · Repeated hits on split doors

Unreal lane, please carry [the combined finish](../../tools/art/court/DENTS.md)
into #1147's door path. Use its existing plate contact once, before the
skin changes. Keep scrapes on whole doors and refresh paint even on a
bent-to-bent hit. The private 43-package kit is in `Saved/Court/Dent907`.
Metal907 and Crease907 stay pinned. The extra shader work is for marked
bent panels only.

Please verify in Vale at both heights, including a bounce before the
first shape change, two different strike points, release where supported,
wreck, camera return and pool reuse. Check impact and sound timing.
Measure the cost of splitting more vehicles on bounces during a volley.
The isolated test excludes that cost. Battle binding and acceptance
remain open.

### 19 Dec · #907 and #916 · Prevent a door hit from restoring glass

Unreal lane, please use the [matched driving hulls and door LODs](../../tools/art/court/CLOSED_HULLS.md)
with #1147 before enabling marks on whole doors. The old immobilised
single has open right windows. Switching to a carrier can restore them.
The private `Saved/Court/Closed907` set keeps the lean, running gear and
four whole doors until the first local change. Keep the existing fallback.

Use Interchange and the original turret positions. Scale the separate
doors' screen sizes by their radius relative to the damaged carrier.
Check the full 1920×1080 view. Narrowing the FOV to test a crop can
hide a mismatched detail level. In a broadside stage test the swap alone
changed up to 3,316 pixels at 40 m before this and at most one after.
Please check zoom transitions, volley cost, wheel motion and continuity
into wrecks in Vale.

### Art · 19 December · #907 ammunition fire and camera check

For the next vehicle fire pass please try [Brew](../../tools/art/court/BREW.md)
from `Saved/Court/Brew907` with Hull907. Its optional 12 MiB volume
replaces the round secondary glows and their puffs during a confirmed
ammunition fire. Preserve the initial flash, parts, crew, admission,
sound and the original fallback. Check against #1159 at 40 and 150 m.
Please measure several simultaneous kills and the transition back to
the steady column. Check exposure against the smoke and the deck.

The review films use a separate stage, fixed throw, sound mix and
sculpted track. A one-tick offscreen capture showed square wheels
and coarse crowns. Rebuilding the private copies without Nanite for
the study exposed the missing links and branches. Compare a warmed
battle view to the source detail before attributing the same fault
to live play. Keep the game's streaming settings until profiled.
The bright flat window fires, repeated foliage, vehicle paint change
and terrain response remain open. No battle or PO sign-off.

The two independent [Ardent fittings](../../tools/art/court/ardent_release.json)
are ready in `Saved/Court/Ardent916` for a close test. Keep all Run13
and Wreck13 imports intact. See BREW.md for local yaw, ring attachment
and triangle costs. Please check full traverse and elevation, sight
clearance, the change to the stripped hull, cost in a column and
the transition to the existing distant mesh. Neither part supplies
new collision. Assess against a daylight hold before firing.

### Field margins and fallen crowns · 19 December 2026 · #916

For Unreal and design, try [the Bough kit](../../tools/art/court/BOUGH.md)
from `Saved/Court/Bough916Kit` on a private Vale build. Verify the
24 records against [the release](../../tools/art/court/bough_release.json).
The gallery's Field edge tab shows a planted test strip at 40 m and
150 m. It has no map or simulation changes.

- Report actual mesh selections on the wood edge and at the bank. The
  street substitutions can hide the new birch, alder and oak. Of the 361
  trees in Vale's map, 172 are fruit trees, a separate family outside this kit.
  Check visual height against existing map trees, crown fade, troop
  silhouettes and sight under the branches. Preserve the original positions.
- For a lying tree try the corresponding `_down` mesh when present.
  Keep the current standing scale, pivot, fall direction and length from
  the tree view. Retain the original fallback for every unpaired mesh.
  Check snapped and felled cases, the stump after clearance and slopes.
  Report any branches hanging or buried on the return to camera.
- Use equivalent light, seed, battle size and view for the control. Measure
  GPU, game thread and memory in the woods and under simultaneous impacts.
  Check the ground masks separately. The track treatment and loose earth
  illustrate local contacts. They still need live terrain and vehicle inputs.

### 19 December 2026 · #916 · Ardent armour contact in Vale

Unreal lane, please test the new side armour on one adc_mbt in the live
Vale battle. The physical kit is in `Saved/Court/ArdentDamage916/`. Check
`tools/art/court/ardent_damage.json` and `ardent_install.json` first.
See [ARDENT.md](../../tools/art/court/ARDENT.md) for the pose, render yaw,
six instance floats and release contract. Use one set of fittings. All
earlier handoffs stay at their original paths and hashes.

- Feed the existing hull hit and sim verdict before any mesh swap. Keep
  history per lifetime. Gate loose parts on an admitted loss, retain marks
  when the pool is full and preserve the underlying hull contact in a gap.
- Check a bounce, a retained hole, loss on the move, a slope, return after
  culling and reset. Compare at 40 and 150 m with the same seed and light.
  Report GPU and game thread deltas, memory and the peak loose count on a
  crowded view. Decide the distance cut with that evidence.
- The local Tank film is staged. Its turret path, ejection kick, ignition,
  ground dressing and audio guide are controlled. The plate motion is
  solved. Use real turret contact and track positions for the landing
  scuff and flattened grass in game. Gameplay and PO acceptance stay open.

### 19 December 2026 · #916 · Wreck smoke exposure test

Unreal lane, please try the paired HullFire and Brew shader sources in
[COAL.md](../../tools/art/court/COAL.md) for #1173. This supersedes my
provisional Sky 0.075 suggestion. Use Sky 1 and no extra inverse node.
The old Sky scalar only darkened part of the effect. The new materials
correct the combined colour once. Verify the private Bench copies in
`Saved/Court/Coal916Kit/` against `tools/art/court/coal_release.json`.

Keep the same shot, event age, light pool and wind. Check a single loss
and simultaneous kills at 40 and 150 m, the 2.25 s switch, default
exposure, low sun and a sudden view change. Watch for adaptation lag,
glowing smoke in shadow, lost orange and insufficient light on the hull.
Please return GPU and game thread deltas and memory in Vale. Compare
the verge shader separately against the existing Light input on the
#1168 volley, including the cost of 30 settled marks. The local stills
are staged. No battle or visual acceptance yet.

### 19 December 2026 · #916 · Field entrance and contact

See [MARL.md](../../tools/art/court/MARL.md) for the matched 40 and 150 m
views, example planting distances, contact grid and staged timings. The
private strip has higher stubble ground above a wet meadow. The crossing
fills the ditch at the gateway. Nothing changed in game.

- Design, please check a real Vale gateway and the path to the meadow.
  A rise of the size in the example can mask a vehicle and a bank can
  hide infantry. Use a separate sim issue for any grade that should
  block sight, carry cover or affect movement. Keep the staging height
  function out of the live map.
- Unreal, please test a representative group at both heights. Keep sim
  tree positions and fallen state. Apply spacing to cosmetic planting
  only. Sample root and litter heights from the rendered triangles.
  Feed the actual field boundary, soil wetness and travel history into
  the material. Use actual wheel and landing points for pressed grass.
- Check that the gun, road wheels and detached side plates stay readable,
  the fall stays grounded on slopes and the flash lights nearby surfaces.
  Return GPU, game thread and memory for matched crowded views including
  a volley. The staged capture timings cannot establish a battle budget.
- An isolated test without the mounted plates exposed the wheel hubs
  at about 52 cm above the ground. Their sightline grazes the aprons
  at the 40 m camera. Keep #1175 fittings separate from the moving
  ArdentDamage916 set. Recheck both silhouettes before the next export.

### 2026-12-19 · #916 · Ardent running gear and plate contact

- Please compare the original moving plates against the shorter set on
  one Ardent in live Vale at 40 and 150 m. See [SPUR.md](../../tools/art/court/SPUR.md).
  Use `Saved/Court/ArdentDamage916` for the carrier, rack, masked material
  and baseline. `Saved/Court/Spur916Kit` adds three meshes with matching
  contact and flight data. Keep #1175 fixed fittings separate. Never draw
  the short sheets over the original set.
- Apply the same sim hit stream to both versions. Check a low pass below
  the new edge, a retained scrape, a later penetration, loss on a moving
  hull, a full loose pool and a second hit into the gap. Check a tilted
  shoulder, return from distance, replay and reuse. The new running gear
  finish and disturbed earth are staging trials. Use local surface and
  contact data for any live marks. Keep gameplay and occlusion in sim.
- Compare dry gunfire, steel and soil sound on the shot and rebounds.
  Record game thread, GPU, draw calls, material cost and memory for
  intact traffic and eight simultaneous losses. Keep the cost of any
  contact marks separate. Please return matched captures and timings.
  The first hit is brief at 150 m. The turret path and landing are
  authored in this study. Use the real event and local slope in battle.

### 2026-12-19 · #916 · Field entrance, cut pasture and wet hollow

- Unreal lane, [PASTURE.md](../../tools/art/court/PASTURE.md) has the
  comparison and limits. Trial this beside an actual Vale turnout
  at 40 and 150 m. Follow the real wheel paths into the field. Use
  existing land use, soil moisture and local slope for rough grass
  and woody regrowth. Keep roots clear of traffic and the visible gap.
  The new six young trees belong only to the private study. Do not
  add visual cover to the game. Use the sim's trees and obstruction data.
- Please compare the material and plant passes separately in motion,
  including camera return, night lighting, fire and a busy volley.
  Check repeated grass edges, mowing bands, distant shimmer, where
  tread prints fade and whether a loose panel disappears at 40 m.
  Return GPU, thread times and memory. A temporary high-density
  grass mesh or a coordinate-based imprint from this study would
  be unsuitable across a whole map. Use culling and shared clusters.
- Design, this pass makes no change to elevation, cover, movement
  or line of sight. Any new shelter belt or playable ditch with
  occlusion needs corresponding gameplay data before placement.

## 20 December 2026 · #916 · Ardent contact and field study for Unreal

- [Keel](../../tools/art/court/KEEL.md) is a staging test. Keep
  Spur as the moving armour. The old plate hit and flight traces
  match byte for byte on the shared solver. Use the separate
  `Saved/Court/Keel916Kit/ring.txt` and pinned meshes for a trial
  of the detached ADC turret only. Use the sim outcome and the
  battle's launch vector. The barrel and rear rack can meet
  different parts of the terrain. The sample take has contacts at
  2.183 and 2.425 s after release. Drive the ground marks and audio
  from the actual contact times. Do not bake those delays into battle.
- Please check at 40 and 150 m in Vale with a slope, camera return,
  partial visibility, a penetrating hit and a deflection. Measure peak
  concurrent loose pieces, frame times, GPU, allocation and memory with
  the full battle active. The private wreck capture at 150 m cost
  0.74 ms more per draw and synchronous read than its control. The
  increase includes the field pass. Also compare the fitted plate colour
  in `keel_skin.FITTINGS` against #1187 under the same light. Its
  masked tear and per-instance damage inputs are unchanged.
- At strip_11 the worn entrance is still hard to see. Trial linear
  RutTint (0.48, 0.42, 0.37) and ApronTint (1.14, 1.07, 0.98)
  against the current 0.62/0.56/0.50 and 1.08/1.03/0.96 with the same
  pasture mask. Check a wet and a dry stretch at noon and in low sun.
  The Keel planting is local reference only. Keep gameplay cover and
  the road network authoritative.
- For #1199 keep the existing house meshes and map the sim storey to
  the model's drawn floor and window heights, as for garrison windows.
  Moving the model's floors would disturb the intact and damage kits.
- In #713 the ring of raised puffs comes from
  `UContentionVfxComponent::BuildingDamaged`. It emits up to 64
  `EKind::Puff` instances on a disc centred one metre above the ground.
  `collapse_dust` feeds the tank gun's `EBook::BlastDust` path.
  Keep the gun asset in place. For the building please provide the
  failed wall spans and their outward normals, ground heights and
  the existing two construction colours. Replace that puff layer with
  low overlapping rolls along the failed spans, first finish then
  structure. Preserve the separate burning core and falling debris.
  Check a single falling half as well as a full collapse. An intact
  opposite wall must not emit a matching ring.

## 20 December 2026 · #916 · Loose plate ground marks for #1187

The missing pack is in `Saved/Court/Skid916Kit/Install`. See
[the material pin](../../tools/art/court/skid_release.json) and
[SKID.md](../../tools/art/court/SKID.md). No other package changes.

Please bind `CourtDoor::Scuff::Trail` on each released Spur sheet in
`FLoose::Tick`, using the support strike from the moving plate before
the piece resets. Use actual ground and wetness. Skip unknown ground,
water and hidden events. Retire the evidence with the owning piece.
Use one bounded batch per visible area and share the opaque material.
Keep the marks out of the simulation and collision system.

Please compare marks on and off at 40 m and 150 m on a slope,
with a second strike, overlapping losses, camera return and fog of war.
Check the live count, memory, ground queries, mesh update and frame
cost. Keep evidence position and expiry independent of camera height.
Test a distance cutoff if the 150 m marks do not resolve.

## 20 Dec 2026 · #916 / #1196 · Vale houses after partial collapse

The local handoff is `Saved/Court/Course916Kit`. Please verify
`tools/art/court/course_install.json` against the kit root before promoting
the four packages under `Install/Content/Environment/Buildings/Meshes`.
`tools/art/court/COURSE.md` gives the matching models, socket counts and
GLB checks. The two houses use the existing run-20 materials. The meshes
preserve the footprint and the simulation's choice of fallen half.
The scattered bricks outside the footprint are visual only.

Please run the #1196 B2 replay for the village house south down and
farmhouse north down. Confirm the log names the authored side.
Also check west_2 and the three farmhouse aliases in a Vale battle.
Check fire and smoke origins after the roof goes, window fire and
occupation on the standing side, existing impact marks, the slope under
the outer rubble, and visibility after camera and fog-of-war changes.
Please capture both directions without HUD at 40 m and 150 m, including
one clear frame after dust settles. Compare visible triangles, draws,
resident memory and frame cost against the fallback at the same tick
with several damaged buildings. The private art study has no sim,
live Nanite streaming, fire, sound or battle cost. The other nine
families wait for PO review of these two in battle.

## 20 Dec 2026 · #916 · Standing and breached hedges on Vale

Please trial `Saved/Court/Wattle916Kit` in an isolated build. Check
`tools/art/court/wattle_install.json` against that folder. The 11 files
under `Install/Content/Environment/Dressing/Meshes` are seven standing
sections, three sheared sections and the unchanged Thorn material.
The names match the dressing and breach loaders. The original names
are shared with other maps. Please keep this a Vale trial until the
other maps and package list are checked.

The [study](../../tools/art/court/WATTLE.md) holds the tank and light
fixed. It shows longer grass and a denser lower hedge, torn wood and
heaped soil after a cut. The underlying cell line can still read as a
straight boundary. Check an oblique section, a slope, existing gaps
and the three-cell opening at hedge_39 with infantry moving through it.
Confirm that cover, LOS and targeting stay authoritative, destruction
and replay restore the right mesh and the low roots sit on the ground.
Check visibility at 40 m and 150 m, instance and draw counts, GPU time,
frame times and memory against the existing dressing. A lower triangle
count alone does not demonstrate a frame saving.

## 20 Dec 2026 · #916 · Crop surfaces at the Vale west lane

Please trial `Saved/Court/Furrow916Kit` on a disposable Vale build.
Check its ground.json against
[the delivery record](../../tools/art/court/furrow_release.json).
Set `CONTENTION_VALE_GROUND` to the kit for the existing
`tools/unreal/import_vale_ground.py` import. Keep Organic as the
control. Both use the same map, material, scan set and texture sizes.

Compare the #1188 turnout at (381, 786) with the tank and planting
fixed, north up, no HUD at 40 and 150 m. Include the traffic pass,
live grade, a pan, camera return and a ground impact on each side of
the verge. Check the corner of the soil field to the southeast and
the fallow field just south of the lane. The old puddle ends on the
lane still look rectangular. Keep mud, dust, cover, movement and all
other gameplay decisions on the existing sim inputs.

The [art comparison](../../tools/art/court/FURROW.md) uses a private
target-grade mesh without live traffic or streaming. Please compare
the two map imports at the same tick for GPU and frame time, texture
residency and memory before promotion.
