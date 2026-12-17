# What survives the fight at Brodek Vale

**Review plan for #916 · updated 17 December 2026 · proposed order for the lead.**
First prove one engagement on the lane beside the churchyard. Hold the camera
after the firing stops. Can a player tell which vehicle can still move, which
wall gave way and where the ground was torn up with the HUD off?

**Spend the next art pass on contact, smoke and fire together.** Defer new
vehicle families and full-map dressing until the street passes at game
speed. Milestones, gameplay and [handoff](claude-brief.md) payloads stay
unchanged.

| Priority | Deliverable | Review gate |
| --- | --- | --- |
| 1 · Effects | One continuous in-game exchange, sound and smoke included | Follow the shot and name the result at 150 m. Inspect contact at 40 m. |
| 2 · Damage | A survivor, a cold wreck, a burning wreck and a breached house | Identify the states without labels after the effects clear. |
| 3 · Street | Surface damage, debris and broken cover | Return to the same corner and still read the fight. |
| Every pass · Scale | Frame cost and a stress run | Protect the tactical camera under load. Record untested larger cases. |

## Where to look · 17 December

Open the private `Saved/Art/index.html`. **Latest** shows the 40 m
Crossroads hedge in the 17 December #930 firing arc test. Choose
**Squad crossing** in the same view for the earlier moving squad.
The two captures have different units and orders.
**Changes** holds the 15 December #935 Vale village and valley views
at 40 m and 150 m. **Studies** holds the separate staging films.
Keep one verified snapshot. Replace its image, digest and caption together
after checking the map and camera in the game log.
The live combat review remains open.

### Infantry and HUD review

**17 December, Crossroads.** The #930 Hold Wall test (run f, seed 1,
AI off, 20 s) shows a blue arc above a three-person weapons team.
The panel reports all three in cover. One figure almost disappears into
the hedge shadow. The other two look exposed on the grass.
[The HUD](../../Source/Contention/Private/ContentionHUDPlayer.cpp)
counts rank 2. The [simulation](../../simcore/src/world.cpp) awards
it for heavy cover or a blocked sight line to the squad's cover threat.
[T-COV-7](../design/formations.md) deliberately counts a man hidden by
a hedge five cells away. Check the threat point and which rule applies
to each man here. A count alone cannot establish protection from fire.

**14 December, Crossroads.** The #899 squad crossing predates the
16 December cover changes. The camera tracks squad 28. At
3.1 s the tree hides the front of the group while the rear team is
near the bottom of the frame. At 6.2 s several figures have emerged
left of the trunk. The hedge gives little indication of a passage.
The squad changes roles twice in the log. The film makes it hard to
tell who is covering. Repeat with a fixed oblique camera wide enough
for both teams. Keep the original follow camera as a second check.

The private clip uses all 286 frames of #899 `04_bounding` at 30 fps,
starting at frame zero without a fade, added title or sound. The two
pause buttons use the first frames logged for squad 28 at the changes
of phase. Tick 291 shares render frame 437 with capture 93. Tick 353
shares render frame 530 with capture 186. These mark simulation events.
Check separately when the figures actually change pose.

**PO finding, 16 December.** The Crossroads hedge looks continuous while
men pass through it. Their starts, stops and spacing make them look like
individual models following points. Judge this from motion. The wall
still alone cannot establish coordinated movement.

1. Replay the hedge crossing with the sim path, individual positions,
   feature cells and rendered hedge outline on one diagnostic pass.
   #932 counted 159 crossing samples. It did not identify which used
   openings. Separate a clear gap, a permitted passage through brush and
   a solid section. Check the same locations after damage. Vegetation
   must leave the simulated gaps clear. A visibly solid barrier with an
   unintended path needs a design or sim decision.
2. For a permitted brush crossing, fit the movement to the simulated
   speed and show contact at the shoulder and hands. Branches should
   part locally and settle afterwards. A gap should stay clear without
   a contact animation. Use a crossing clip for a wall in place of the
   current vertical lift. Preserve the simulation position and timing.
3. Show a whole group starting, turning, passing a narrow opening,
   pausing and reforming. Compare the movement of the individuals to
   their assigned slots and existing movement states. Record overlap,
   feet sliding, instant pivots, repeated gait phase and isolated stragglers.
   Keep the timing of real pauses. If the simulation sends the group
   through at once, report it instead of inventing new delays in art.
4. Check the figures at player zoom with the icons off. Compare body
   proportions, load-bearing straps, kit silhouettes, fabric values and
   contact shadows across the group. Restore the HUD and check whether
   the viewer can still see the posture and the ground at each foot.

Use one continuous Unreal replay with the squad moving, taking cover,
firing, reacting and moving again. Include a close camera to diagnose
pose changes and the 40 m and 150 m views to judge readability. Record
the scenario, build, camera, time and whether each shot is a test or a
playable build. The 14 December #899 footage predates the #1007 cover test.

| Check | What the replay should show |
| --- | --- |
| Arrival and movement (#908, #865) | Feet meet slopes. Bodies settle behind the wall without snapping. Check gaps, crossings and the transition back to movement. |
| Aim and recoil | Compare facing, pose and the visible target in the same frames. At game speed, the shot, flash, sound, impact, recoil and recovery should read together. |
| Reload and interruption | Verify which events the simulation exposes. A visible reload should agree with those events and stop cleanly if the action changes. Record missing events as a dependency. |
| Unit icons and HUD | Repeat with the interface on and off. Check overlapping markers, selection rings across terrain, contrast on grass and smoke, clipped labels and the orders panel. Keep the selected unit identifiable with its body visible. |
| Scale | Repeat with several squads at 150 m. Record frame cost and verify that switching to the cheaper animation still preserves visible state. |

### Playable review proposal for #5

Aim for a fresh Windows demo every day or two when main changes. Keep one
stable link to the latest successful build, one previous build for rollback
and the symbols on the build machine. Report the source commit, content
revision, scenario, timestamp and installed size. Attach comments to that
build with the scenario, replay seed and elapsed time.

First compare a dependency-based cook with the existing full cook. Check
dynamic asset loads in both Crossroads and Vale before excluding benchmark
content. Launch both scenarios on a clean machine, check the log for missing
assets, verify sound and gameplay, and capture the same 40 m and 150 m views.
Publish a new snapshot and build together only after those checks pass.
If packaging fails, keep the last working build and its dated capture.
Keep project copies, intermediate renders and test captures off the player
share. Retire duplicate scratch files after verifying the handoff.

| Gallery link | What to watch |
| --- | --- |
| Compare truck wrecks (#1001) | Choose **Truck wreck**. Switch **Earlier** and **Revised** at 40 m. Compare **Film model** with **Revised** at 150 m, then follow **Watch the truck fire** for the preceding sequence. |
| Watch the volley (#997) | Choose **Volley**. Compare **Earlier** with **Revised** at the same flash, then **Play from start**. Pause on **Smoke** and switch heights. This is a four-second source study with identical sound and smoke in both cuts. |
| Watch the full film | Start with **Truck fire** at 150 m. Use **Play from start**. At 11 s the fire and cooldown switch to time-lapse. Compare **Burning** and **Cold wreck** at 40 m. |
| Compare vehicle damage | Select **Tread landing**. Use **Earlier** and **Revised** on Latest to see the landing at either height. Open the comparison and select **Replay → At landing**. Switch versions on the paused frame. In the stills, compare **Revised**, **Parked** and **Burnt out** from **Other side** at 150 m. |
| Watch the exchange | Watch at 150 m before pausing. Switch to 40 m, then compare **Earlier** and **Revised** at the same instant. **Lighting** pairs low sun and overcast. **After fire** is a separate still. |
| Road and verge | Pause on **Asphalt** or **Soil**. Switch to **Earlier**. Compare the four-layer **Lighter** pass at 40 m. Check the deposits in **Aftermath**. |
| Roof collapse | Follow the chimney and roof into the room, then the corner and window. Compare **Old roof** with **Revised**. **After fire** shows the later cold state. |
| Smoke over the road (#983–#985) | Pause on **Fire**. Compare **Revised** with **Old smoke** for the plume and street shadow. Compare **Old smoke** with **Old fire** for the damaged openings. **Drift** shows smoke after the fire dies. **After** shows the road. |
| Wreck fire · Day and dusk (#981) | Compare the smoke and the earlier flame treatment at day and dusk. |
| After the hit (#980) | Watch once at 150 m. Which vehicle can move? At 40 m, follow the loose parts until they settle. |
| Watch the exchange → Earlier → Original timing notes and stills (#979) | Check each event against the original sequence. |

The four-vehicle study uses the earlier flash artwork beside the new
four-variation sheet. The straight white base has receded. At 40 m the
first and third flashes still have a similar fork. At 150 m all four
sources remain visible at the selected instant. Check again in a live
volley with tracers, moving vehicles and fog. The study ends without an
arrival. Keep the continuous exchange as the timing test.

The 21-second film follows both vehicles on one clock. The truck
sheds its door. The cab and the road light up separately. The canvas
gives way and the exposed hoops buckle. Smoke leaves the vehicle and
the camera holds on the blackened bed, loose tread, crater and broken
roof. At 150 m look for the missing cover and dark silhouette. The
hoops are easier to see at 40 m. Fire duration and spread are illustrative.

The wide view still has a problem. The first small patch of orange in
the actual encode clears the visibility check five frames later than
at 40 m. Compare ignition against the sound in battle. Check that
camera changes never restart the effect. Budget the peak overlap of
the two plumes, with separate timings for receivers, light and smoke.
Keep the debris and cold state when the transient effects are culled.

In **Compare vehicle damage**, the two versions share the same timing,
sound and loose tread. The earlier cloud covers the landing. The revised
version separates the smoke, kicks dust off the pavement on contact
and leaves a folded, blackened edge visible from across the road. The
three-second clips show the stranded survivor. The stills add the
parked and burnt alternatives. At 150 m the wreck reads from both
sides. The dark patch on the survivor is visible but does it tell
a player what happened? Confirm with the HUD off, a moving camera and
a return after culling. Compare the answer against the simulation.

Test the reduced smoke against the detailed one under the same street
load. In a projection of 30 overlapping clouds, cropping four layers
to the visible density reduced peak summed area from 11.01 to 2.37
frames at 40 m and from 1.42 to 0.25 at 150 m. Those are projected
areas. Measure actual GPU time, overdraw, retained memory and frame
spikes in the battle. Check whether the cheaper smoke covers up the
landing at 40 m.

**Watch the exchange** uses the earlier tread with the first
roof drop, surface dust and the cab fire on one clock. Listen for separate landing
sounds. At 150 m the roof and hot cab stand out. A stopped vehicle
remains difficult to distinguish from one that cannot move. Check the
fallen door and both pieces of tread at 40 m. The straight churchyard
wall, abrupt drive edges and repeated garden patterns remain open.

The ground comparison keeps the 15 December street and house in both
versions. At 40 m the four-layer plume looks less deep. The peak sum of
dust crop areas falls from 7.35 to 1.27 times the frame area. Start the
engine trial with four layers at 150 m. Measure overdraw, frame time and
memory with overlapping effects and a moving camera. These offline
pixel counts cannot settle the performance question. Check the road
and verge together with the newer house in the same battle.

The roof study joins the two house breaks in one view. It starts with a
damaged street and an intact house. The comparison stills isolate the first
roof change. The cooled still includes both falls. At 150 m, check the
silhouette first, then the fire and the timing of the sounds. Ask Unreal
to compare both animated meshes with the single static version after the
second fall. Keep the near version for inspection.

The burnout study starts with a burning wreck. It cannot show whether
an impact triggered the right damage. Use **The church junction** for
the staged contact and sound check. Test the two together in battle.

## What the existing shots tell us

| Evidence from 15 December | Decision |
| --- | --- |
| Map 01, #957 run B versus #904 firing-dust study (`blast2`). Same demo, seed 1, 110 m, fixed 60 Hz capture. In frame 14 four near-identical flashes obscure the front row. By frame 29 the new ground dust makes the firing vehicles easier to pick out. At 80 s there are still strings of pale blobs and a flame with a straight lower edge. | Keep the ground response. Rework the repeated flash shape, white trails, flame contact and later smoke. Test wet road beside dry track. |
| #904 column study (`col4`), 40 m and 150 m. The dark plume stands out over grass. At 40 m the bright base is cut off. These are debug fires in a field without hulls. | Check the sunlit and shaded sides through the full height of the plume. Require a moving-camera test on a real wreck before accepting the fire. |
| #904 barrage (`r19barrage`), 150 m and 45 m. The craters read. Several dark plumes have the same rounded silhouette. The team's reference photographs show irregular streaks of earth and scattered fragments against the sky. | Keep the crater and debris layers. Vary the mass and breakup by surface. The photos are shape references only. Repeat at the actual 40 m camera. |
| Vale #935 stills show a track meeting asphalt, a verge, a hedge, a long wall and houses in one view. No battle here in these shots. | Use this junction to expose any uniform ground response and to test damage across boundaries. |

**Code baseline at `24046a4`.** Keep the layered impacts (#918), flashes
and material puffs (#950) and wreck playback (#956). The first actual
record import after #964 failed (#968). Before judging attachments, have
Unreal verify the #969 fix on a real vehicle import and re-import. Check
that each named point appears once on the intended mesh. The map 01
volley and surface tests can proceed independently.
The [renderer](../../Source/Contention/Private/ContentionVfxComponent.cpp)
already distinguishes bounce and penetration. It starts wreck playback
from a roof height and can add a cosmetic delayed fire after knockout.
Verify attachment in battle. Ongoing fire damage needs its own rules.
Check #965 and #967 together in a fresh Unreal build. The torn
truck in #966 is an offline study. None of these studies is Vale acceptance.

## In order

### 1. Make one exchange readable at speed · M5 effects · #904, #907

**First delivery from Unreal and art.** Rebuild the materials together and
rerun the #957 volley as a control. Record one uninterrupted Vale take from
intact street to aftermath, then replay the same events at the other height.
Use a controlled encounter while the valley opponent can idle (#919).
Include rapid fire, a heavy arrival, a damaged survivor and a wreck.
Use a second event trace for the contrasting damage case.
Retain the same lens, exposure, weather, time, seed, commands and camera
path within each before/after pair. Keep a control with sound and HUD.

- **Fast exchange.** Keep the flash and initial smoke at the moving source.
  Let previous smoke drift independently. A burst leaves a thinning veil. At 40 m show
  occasional tumbling brass where the model supports it, with a short bounce
  and fade. At 150 m favour the rhythm of the burst and the answering chips
  across the lane. Reject identical stars, continuous bright lines and a
  separate white ball hanging in the air for every shot.
- **Heavy arrival.** Follow one existing missile or large projectile event
  from departure through visible travel to contact. Let the source disturb
  its surroundings. Give the struck object a short, weight-appropriate
  response, then let fragments land while dust is still clearing. The
  impact, sound, local break and change of state must agree on the landing
  moment. Keep the RTS camera controllable. Use the existing
  [audio design](../design/combat-audio.md) for distance and overlapping reports.
  Review at normal speed with sound, then muted. Log missing sets under #802
  and data timing work under #832 for post-slice.
- **Smoke.** Give hot smoke a rising core and ragged, translucent edges.
  Let it roll, pick up light on one side, self-shade and break into thinning
  wisps as it drifts. Ground dust stays lower and falls away sooner. Use
  consistent scene wind. Check crosslight, backlight and a camera orbit for
  square corners, repeated loops, flat black blankets or a visible join
  between the lit base and the upper trail. Preserve unit readability.
- **Fire.** Start the glow inside the damaged opening. Let the remaining
  frame hide parts of the flame as the camera moves. Vary intensity across
  openings, flicker light on adjacent material and ground, and leave soot
  above the source. A few hot flecks can land, dim and disappear. Finish on
  a darkened body with intermittent wisps. No light floating above the roof.

**Stop and compare.** At 150 m the viewer can point to the firing group,
the arrival and the changed object on first playback. At 40 m the same
contact holds when paused and orbited. If placement fails, fix the binding
first. Re-bake a clip only if its silhouette, edges or motion still fail
when correctly anchored and lit.

### 2. Show what broke · M5 destruction · #907, #713, #708, #616, #714

**Unreal and art, with the lead checking events.** Reuse the
[simulation events](../../simcore/include/simcore/world.h). Follow one hit
through movement, another hit nearby, a change of detail level and a pan
away and back. Preserve earlier damage on the same object.

| Comparison to capture | At 40 m | At 150 m, after the flash |
| --- | --- | --- |
| Ricochet beside a damaging hit | Place the glancing streak and paint scrape on the struck face for a bounce. For a damaging hit, place chips, darkening and any authorised break at the same contact. | One vehicle carries on. The other shows the actual loss of function through behaviour or silhouette. A penetration alone need not disable it. |
| Damaged survivor, knockout, burning wreck | Use matching intact and damaged parts. Keep scars fixed to the model. Distinguish a stopped, cold wreck from a burning one. Test a truck and an armoured vehicle separately. | Read continued motion or operation, disablement and burn state without a health bar. A heavier impact need not end in a fireball. |
| Burning wreck with a leak, plus a dry control | If the state supports a leak, show an irregular dark wet trail below the body, reflected firelight, a few fading splashes and a scorched margin. | A broken silhouette, stain and char stay after the flame dies. The dry case stays dry. |
| Same house, two different bays, then roof loss | Follow `BuildingHit`, `SectionDamaged`, `RoofDamaged` and `FloorLost`. Reveal wall layers, a dark interior and debris underneath the opening. | Keep the surviving roof pitch, footprint and colour. Read intact, breached and partially collapsed by the missing mass. |

For #1001, first replay a truck that lost its door. Compare the old
burnt mesh and the new one on the same frame. Neither a camera return
nor a level change should restore that door. Repeat with a different
damage history to catch an unconditional swap. Keep ground deposits
and settled panels in both distance tests. At 150 m check the truck
against an intact open-bed vehicle before accepting the silhouette.

**Three follow-ups for the lead to scope.** Use existing events first.

1. **Unreal, then sim if needed.** Trace two simultaneous hits on one moving
   target. Record event tick, visible source, target, local contact, surface
   and outcome. Check that neither mark migrates or triggers a second hit.
   `VehicleDamaged` alone gives no panel contact. If association is ambiguous,
   request a stable event link and local region. Keep cosmetic marks distinct
   from authoritative component damage. The sim owns deflection outcomes.
   Have design audit any missing angle-dependent cases before requesting
   new rules. A cosmetic streak must never register a second impact.
2. **Design and sim.** Specify whether an active vehicle can burn, lose more
   function, leak, go out or leave a hazardous patch. Include a survivor,
   extinction, no-leak and replay test. Coordinate building spread with #714.
   Until rules exist, keep landing embers decorative. Never infer spread,
   sight loss, follow-on damage or a new collision from a particle or decal.
3. **Unreal and art.** Keep a bounded record of visible scars and changed
   parts. Rebuild persistent damage from state when detail returns. Test
   decal eviction, a late view of the fight and revisiting after burnout.
   Keep effects consistent with the visibility rules for hidden units.

### 3. Let the street carry the history · #916, #462, #665, #904

**Art and Unreal.** Replay neighbouring impacts across the junction with
the [surface data](../../data/vfx.json) and
[destruction events](../design/destruction-v2.md). Check the material under
the contact, especially where a verge crosses a cell boundary.

| Surface | First response | After the air clears |
| --- | --- | --- |
| Dry track, grass, wet soil | Tan fines, torn turf or heavy dark clumps respectively. Stagger the landing of coarse fragments and the drift of fine dust. | Disturbed colour and crushed growth around the existing crater where one is recorded. |
| Asphalt and masonry | Short grey grit, hard fragments, plaster revealing darker backing. | Chipped edges, exposed aggregate and debris against the kerb. No identical brown soil patch. |
| Timber, hedge and fence | Splinters or shaken leaves shed from the contact. | A missing span only where the sim records the loss. Scuff nearby growth. |
| Water | Spray, falling drops and a spreading disturbance. | Clear back to water without a dry scar. |

Check the same corner after repeated hits. Keep damaged cover, openings,
crater height and rubble consistent with the sim. Report ground or sight
disagreements under #944. Once the exchange reads, return to infantry
movement and use of cover (#908). Keep cumulative ruts (#854), weather
and visibility changes (#937–#940) and prop fires (#671) in post-slice.

## Large-map test from the first pass

Profile separately from fixed-rate captures. Log hardware, resolution,
upscaling, quality and build. The [combat VFX target](../design/combat-vfx.md)
is 60 fps with at most 4 ms GPU for effects on its reference setup. Check
the [gaming PC budget](look-bible.md) separately at 1440p with upscaling.
It allocates 2 ms to units and VFX together, with a separate allowance
for fog, smoke and translucency. Do not add the two budgets.

1. Measure the quiet scene, 30 simultaneous impacts (#904), five active
   wrecks (#907), then both together with sustained firing. Report frame
   time median, p95 and p99, game/render/GPU time, VFX GPU delta, peak
   memory, pool drops, overdraw and worst hitch. Repeat with effects off
   and compare sim hashes at the same ticks.
2. For the scale test (#15), repeat across two active villages and an urban
   edge when a suitable map exists. Pan rapidly between them and return
   after the smoke clears. Record any missing damage, pop-in, stale fire,
   hidden-unit information or memory growth. Keep this test open if only
   one junction was measured.
3. Spend detail near the camera. Pool short effects, budget lights and
   omit distant brass first. Combine distant cosmetic wisps, retain major
   arrivals and state silhouettes, and follow the existing drop order and
   visibility rules. Off-screen fires must return at their current age.

### How long to profile a volley

Keep profiling through the dispersal. In #997, light starts on frame
18. At both heights the sum of appreciably visible smoke and dust peaks
on frame 41. The sum of sample regions peaks later on frame 57. All
indices start at zero. At 24 fps these peaks are about 0.96 s and 1.63 s
after the first light. Neither peak establishes when the GPU works hardest.

| Staged camera | Peak pixels above 0.015 alpha | Peak pixels in sample regions | Last frame above threshold |
| --- | ---: | ---: | ---: |
| 40 m | 248,568 | 6,579,922 | 88 |
| 150 m | 26,569 | 705,612 | 88 |

To reproduce on the #997 checkout, use the 1280 × 720 Blender passes
and the private Drift light data for the same camera. For each frame
18–95, run the smoke and dust pass once. For each return from
`sheet_point` inside `airborne` in `volley_movie.py`, count
`(a > 0.015).sum()` and `a.size` after depth fade. Sum across particles
within the frame, then take each column's maximum across frames.
The two cuts share this pass. It peaks at 52 particles. Even at frame
95, some still submit samples. Overlap counts repeatedly, including
the generous empty margins in the second column of counts. These are
offline sampling figures only. Multiple faint contributions can still
be visible together. Test any proposed cull against the complete image
and measure the actual translucent draw cost in battle.

### What the 15 December load tests missed

**Measure the first frame of destruction.** In each #904 run, the game
logged all 30 impact requests on one frame. The next timing window
opened three frames later. It missed the event frame and any hitch then.
An average above 60 fps can still hide a visible pause.

Both 15 December logs report `greybox_01`, demo, seed 1, 150 m, 1920 × 1080 and an
RTX 2080 Ti. Each cell gives mean, p95 and worst wall-clock frame time
in milliseconds. Window names follow the [capture script](../../tools/unreal/run_impact_904.ps1).

| #904 run | Quiet | hits_0_2s | hits_2_5s | smoke_5_10s |
| --- | --- | --- | --- | --- |
| load | 14.26 / 16.00 / 17.92 | 16.28 / 18.68 / 20.07 | 15.75 / 18.53 / 22.38 | 15.19 / 17.12 / 18.68 |
| r10load | 14.30 / 20.24 / 30.98 | 16.55 / 21.24 / 22.92 | 16.21 / 24.16 / 35.31 | 15.22 / 19.65 / 35.27 |

To verify, compare the 30 `Contention.FxImpact` confirmations with the
`hits_0_2s` start in each private `904/<run>/load.log`. The frame numbers
are 441 → 444 and 628 → 631. Read the four `Frame window` results.
Quiet frame times varied between runs. Neither measures GPU cost or
the new Vale art. The [particle count](../../Source/Contention/Public/ContentionVfxComponent.h)
reads the component's own array. A zero there cannot establish a zero
Niagara load.

For the next run, start a continuous frame trace during the quiet period.
Mark the event frame and keep recording through the smoke and the camera
return. Report the worst frame around contact separately from the cost of
sustained fire. Match an effects-off replay at the same ticks. Capture
Niagara counts and GPU timings alongside the existing summaries.

## Acceptance record for each revision

Keep one current comparison in the gallery. Label the map, build, date,
camera and exact change. Put older runs behind the history link. Supply
matching low-sun and overcast views at 40 m and 150 m, a reference still
at comparable scale, the event trace and profile. Label any missing case
**untested**. Use the #893 contact, armour and barrage controls separately.

The lead watches the take and inspects contact frames. The PO watches at
speed without labels, calls the states, then checks the event record.
Record each misread and the next fix. Repeat with markers on to check
legibility. Acceptance requires the live battle and the PO's verdict.

| Build / run / map / seed | Camera / light | Expected → seen | Timing / cost | Lead / PO verdict | Owner of next fix |
| --- | --- | --- | --- | --- | --- |
| 16 Dec · Vale roof study · staged | 40 m and 150 m · daylight | Two openings remain after the fire. The ground pattern and the church wall still stand out. | At 150 m the static version retains 812 of 824 visible debris pixels in the geometry check. Battle cost unmeasured. | Open | Unreal playback, art review |
| 16 Dec · Vale junction revision · staged | 40 m and 150 m · low sun film and matched stills under both skies | The road, verge, cab and roof keep their changes in the cold stills. The tread and small panels are hard to read at 150 m. | 11 s at 24 fps. Battle cost unmeasured. | Open | Unreal replay and timings, art review |
| 16 Dec · Vale volley #997 · staged | 40 m and 150 m · low sun | All four source flashes clear the visibility check. The new sheet reduces the white patches. Fog and moving vehicles untested. | Guide sound peaks one frame after first light. Overlap peaks later. Battle cost unmeasured. | Open | Unreal material trial, art review |
| 16 Dec · Burnt truck #1001 · staged | 40 m and 150 m · street and cab side | The old wreck fills the doorway. Both new exports preserve it. The opening is hard to see at 150 m. Ground stain absent from this comparison. | 29,763 and 11,618 triangles. Cost and transition timing unmeasured. | Open | Unreal replay with settled parts and ground mark, art review |
| Pending Vale engagement | 40 m and 150 m | Untested | Unmeasured | Open | Unreal capture, art review |
