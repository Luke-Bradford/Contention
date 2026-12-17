# Rifle fire by the church road · #916

**17 December 2026 · private Unreal Battle on `d5a42ed`.** The original
Rush films are archived under `Saved/Court/PackTest`. The gallery now
shows the [movement retake](vale-stride.md) on the same clock. Open
`Saved/Art/index.html` and select **Latest → Firefight**. Pause at
**Return fire** and change from 40 to 150 m. The three flashes by the
parked cars are visible at both heights. At 150 m look near the bottom
of the road. The men are hard to track. **Snapshot → Compare packs**
shows the same two kneeling soldiers at close range before and after
adding the equipment. The game project and the simulation are unchanged.
Both films are silent. The HUD is off. PO review remains open.

## Does the movement read?

In this run the team by the cars returns fire while the other team
moves. Individual soldiers still move in step, and branches do not
part as men go through them. At the east building the defenders bunch
against the wall. The additional kit changes silhouettes at close
range. It has very little influence on those problems.

The camera holds for 420 consecutive frames at 30 fps. Frame zero
is the game's capture at 12.5 s. These are zero-based indices, taken
from the engine log. A switch of role can precede a visible pose change.

| Film frame | What to look for |
| ---: | --- |
| 26 | The second team starts moving at simulation step 266. |
| 119 | Three near-simultaneous flashes on the car side. The next switch is logged on this frame, step 328. |
| 169 | Soldier 120 is obscured at the right tip of the west hedge. |
| 255 | The second team moves again at step 419. |
| 278 and 297 | The game reports 121 wounded at step 434. **Casualty** pauses 19 frames later as he falls in the road. |
| 340 | **Hedge** shows the following soldiers disappearing into the plants. |
| 378 | At step 501 the team near the cars moves. The other team fires at 502. |

The [simulation trace](../../tools/art/court/hedge_trace.cpp) records
48 shots from the new ADC squad and 16 from the opposing side over
steps 250–529. At both steps 267 and 287 the same five soldiers
(120, 121, 123, 125 and 127) fire in one step. From steps 419–500
the holding side of squad 28 fires 21 shots while its four other
members have the rush role. The next four shots at step 502 come
from 122, 124, 126 and 128. This is a real change of roles. The
regular firing cadence is partly in the simulation. Check aim and
weapon cycling against those events before changing the animation.

Five paths reach hedge cells around y = 496–498 m. Members 120, 122,
124, 126 and 128 spend 12, 10, 10, 10 and 21 simulation steps
respectively in hedge cells during the clip. This counts positions.
It cannot tell whether a shoulder or rifle touches a rendered branch.
The fence and the wires need rendered contact checks too.

## What changed in the private project

The control copy of the game fell back to plain for all four optional meshes.
The wardrobe trial from #757 retained their original package paths and
material. [The recovery tool](../../tools/art/court/vale_packs.py)
checks the [source and package hashes](../../tools/art/court/vale_packs.json)
before copying anything. Each LOD entry pairs the triangle count from
the original March build with its FBX SHA-256. The four meshes and
one material total **819,386 bytes** in editor packages. The old and
current skeleton packages matched for all eight variants. All eight
body packages and the 136 shared animation packages differed. The
current animation folders have 32 additional clips. No earlier body
or animation was copied into this trial.

Run `python tools/art/court/vale_packs.py verify Saved/Court` where the
private handoff is installed. To reproduce in a fresh Court directory,
retain `Field/March/Build` and `Field/BrodekVale/Battle/Trial`, and use
`recover` in place of `verify`. It will refuse an existing delivery.
Use only an isolated project for the following check.

1. Begin with empty kit paths and the current soldier content. Capture
   the control. For the second run copy `ValePacks/Content/Units/Kits`
   and `ValePacks/Content/Bench/Field/March` to the same paths under
   the **private** project's Content. The 982 original files under
   Units and Bench matched before the addition. The four kit models
   went from plain fallback to loaded. Their one material is
   `/Game/Bench/Field/March/M_Travel`. Rehome it through Unreal and
   check the saved references before a production import.
2. [Battle](../../Source/Contention/Private/ContentionBattleView.cpp)
   attaches the meshes at `spine_03` without collision. The 7.3 s
   still captures the dark bag and bedroll behind the two ADC soldiers.
   The page shows matching 360 px squares at (1540,660) in the two
   lossless 1920 × 1080 images. The camera requested 10 m and measured
   12.15 m above the terrain. The EDP figures at 30.2 s partly overlap.
   Inspect both packs on separated EDP bodies, every role, prone, dive,
   fall and turn transitions before accepting fit.
3. The control and fitted runs used 19 stills apiece. Camera records at
   the detail and street positions matched byte for byte. At 7.3 s,
   2,240 pixels differed by more than 22 in at least one RGB channel.
   At 16.5 s at 40 m the count was 391. At 38 s at 150 m it was six.
   These are whole-frame differences, including render noise. A
   loading message alone does not establish a visible improvement.

## Repeat the engagement

Use `brodek_vale`, `valley`, seed 14, no AI, fog of war off, fixed
step at 30 fps. Hide the HUD at 2 s. Spawn `adc_rifle_squad` for
side 0 at (510,480) at 5 s and `edp_rifle_squad` for side 1 at
(510,604) at 5.5 s. Select 28 at 8 s, move to (510,540) at 8.3 s
and clear selection at 8.4 s. At 9 s use `Contention.CameraLook`
with (509,490,−129°) or (510,526,−95°). At 9.2 s use
`Contention.CameraGame` at 40 or 150 m. The two positions frame
the near team and the wider engagement respectively. Heights measured
40.64 and 150.25 m. Use `Contention.CaptureBurst 420 Rush40` or
`Rush150` at 12.5 s and keep running to 63 s. The snapshot is
Rush40 frame 119. Encode without changing frame order or speed.

For the 19 still comparison use the 40 m schedule on both runs and
omit the burst. Start at (510,474,−110°) at 3 s, 10 m at 3.1 s.
Keep the 9 s change above. From 27.6, 31, 35 and 40 s use the
following camera centres and yaws. Set the given game height 0.1 s
after each camera move.

| Camera | Shot times in game seconds |
| --- | --- |
| (510,474,−110°) at 10 m | 7.3 |
| (509,490,−129°) at 40 m | 12.2, 14, 15.5, 16.5, 18, 20, 21, 22, 23.5, 25.2, 26, 27 |
| (510,604,80°) at 10 m | 30.2 |
| (508,510,−135°) at 12 m | 33 |
| (510,526,−95°) at 150 m | 38 |
| (510,520,−122°) at 40 m | 45, 52, 61 |

Build the standalone trace as in [the earlier check](vale-contact.md).
Run without arguments for the Crossroads control. Run `--vale` for the
rifle comparison and `--vale-mg` for the closer machine gun position
at (510,566). Each Vale mode checks seeds 1–16. Movement goes to
stdout. Phase changes, shot, hit and kill events and the tick 1200
hash go to stderr. Seed 14 was chosen for the visible exchange,
not to estimate how often this behaviour occurs. In the machine gun
run only seed 2 showed a change of moving team. Its last enemy was
out of action at step 310, before the first rush at 363. The
machine gun check matched Battle at `ec4a9a9e9b28d719`.

The two rifle films and both still runs match the trace at tick 1200
(`c380fcc42c8cc4c3`). Over the first 1200 steps the trace contains
114 shots. The 40 m run logged 114 flashes and 114 impacts, with five
effect tracers. This does not verify a particular impact point, the
material hit or the number visible on screen. The 40 m audio log
reports 255 scheduled, 167 started, one too quiet and 88 dropped
full. The 150 m log reports 310 scheduled, 230 started, one too quiet
and 80 dropped full. The shared off-screen launcher uses `-nosound`.
Verify actual voices, recoil, reloading and shot-to-impact timing in a sound-enabled
game replay before accepting continuity.

## Performance at the church road

The separate cost run uses the same orders, a fixed simulation
clock and uncapped rendering. The FrameWindow timers use wall time.
No continuous frame recording here. Capture CSV GPU stats from 11 to
116 s. At 13 s start a four-second window over the exchange. Move
the camera centre to (509,496) at 30 s. At 33 s order twelve more
ADC rifle squads at all combinations of x = 502, 511, 518 and
y = 477, 491, 505, 519. That adds 108 appearance records for a
total of 237, including the scenario roster. This count includes
records outside the view.

At 50 s measure the group. At 68 s request five `FxWreck brew`
effects along (512−i,480+10i) for i = 0…4. At 73 s start the near
window. Centre the wider view at (510,526) at 89 s, then request
the 150 m camera again. Start the far window at 99 s. Both last
four wall seconds. Half a game second into each, request 30
`FxImpact mortar_81` bursts at (490+8i,480+8j) for i = 0…5
and j = 0…4. These are synthetic effects. The opening exchange
uses real fire events. Compare the tick 1200 and tick 2400 hashes
(`30a92e83fb614129` and `137d661eab58655e`) separately from the films.

All four runs matched those hashes on the staging machine. Columns
are in run order. Each entry gives **fps / p95 frame time in ms**.

| Window | Standard | With packs | With packs again | Standard again |
| --- | ---: | ---: | ---: | ---: |
| 40 m exchange | 74.2 / 16.53 | 74.2 / 17.57 | 72.0 / 20.07 | 73.1 / 17.79 |
| 40 m group | 67.5 / 18.07 | 67.1 / 18.32 | 66.6 / 18.03 | 67.1 / 19.17 |
| 40 m group and effects | 57.8 / 21.03 | 57.8 / 20.62 | 57.5 / 21.22 | 57.4 / 20.52 |
| 150 m group and effects | 67.1 / 17.81 | 66.1 / 17.53 | 66.6 / 17.80 | 66.8 / 18.67 |

Starting at each FrameWindow marker in the CSV, take the logged
frame count and average `RHI/DrawCalls` and `GPUTime`. In the wide
window the standard runs averaged 1,787 draws and 14.08–14.10 ms
of GPU time. With packs they averaged 1,929 draws and 14.27–14.31 ms.
The close effect runs were much closer at 16.50–16.53 ms across
all four passes. The change in fps at 40 m is within run variation.
At 150 m the extra work bought almost no visible detail. Test hiding
the separate meshes at distance, including transitions and respawns.
Do not infer a full-map budget from one street, these two repetitions
or an editor build. A multi-village run with the Unreal lane and
a sound-enabled game on the playtest machine are still needed.
