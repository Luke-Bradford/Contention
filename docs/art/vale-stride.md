# A rifle team crosses the garden · #916

**Brodek Vale, 17 December 2026. Private Battle on `144da88`.**
Open `Saved/Art/index.html` and choose **Latest → Stride**. At **Running**,
switch between **Original** and **Revised** on the same frame. The
gunner trails three riflemen. Watch his lead foot, the
angle of the packs and the two men in the middle. **Firefight** shows
the same encounter at 40 and 150 m. The clips are silent with the HUD
off. Both heights and both sides of the comparison use the staging
override `r.MotionBlurQuality 0`. Review in the shared game is still open.

## What the assets can change

The [Battle view](../../Source/Contention/Private/ContentionBattleView.cpp)
selects a model by role. Each faction has four sets of movement.
The [animation instance](../../Source/Contention/Private/ContentionSoldierAnimInstance.cpp)
starts a different clip at zero. A gunner and a rifleman can now start
on opposite feet. Two riflemen starting the same run together can
still match step for step. Keep the existing simulation events,
including the simultaneous shots in [the firing trace](vale-rifle-contact.md).

Each source loop has 46 samples at 30 Hz and plays for 45 intervals.
The original run spans three strides and the other motions two. The old
last key jumps to the first without an interval to join them. The
[new sampling](../../tools/art/court/vale_stride.py) uses all 46 poses
around a circle. The 46th output key repeats the first. The cycle still
takes 1.5 s. On top of the motion the upper body pitches forwards about
the lower spine, with an opposite turn at the neck. Both hands rotate
together. Check the weapon and both grips during transitions.

### Checks on the keys

At the boundary compare the first and last positions of the ankle
and ball of each foot in skeleton space. Take the largest Euclidean
distance over both factions and all four roles. For a rough contact
speed, take consecutive samples of the ball of the foot within 3 cm
of its own lowest position for the clip. Use only intervals where the
foot moves backwards. Pool both feet over all eight models and take
the median of −30 times the change in Y, in m/s. This measures a
motion asset at rate 1, before the game blends poses or places feet
on a slope. The joint is inside the boot.

| Motion | Largest gap before | Gap after | Median speed before | Median speed after |
| --- | ---: | ---: | ---: | ---: |
| Run | 22.28 cm | < 0.01 cm | 5.99 | 6.12 |
| Walk | 14.25 cm | < 0.01 cm | 2.92 | 2.99 |
| Crouch walk | 9.65 cm | < 0.01 cm | 1.90 | 1.94 |

All 12,144 positions (24 clips × 46 keys × 11 joints) matched on
a fresh commandlet load. A continuous joint position does not
guarantee a continuous velocity. Inspect the original boundary
and the first step after the hold, especially on uneven ground.

### What to check at a crossing

On seed 14 of the [same drill](vale-rifle-contact.md#repeat-the-engagement)
the five men recorded 63 live positions in hedge cells during steps
250–529. Soldier 128 stopped at step 500. The other 62 samples
exceeded 0.15 m/s. Compute speed as the horizontal distance from
the previous trace row for that soldier times 20. Median speed
while moving was 3.94 m/s. At 50 of those 62 samples speed
exceeded 2.3244 m/s. The [animation rate](../../Source/Contention/Private/ContentionUnitArt.cpp)
caps the crouch walk at 1.3 times normal, about 2.32 m/s by the clip
constants. The crossing test can also pick this slow pose during
a rush. The trace alone cannot say which pose was visible in a blend.

Do not lengthen the stride of every careful advance to compensate for
a fast crossing. Test a distinct fast push through brush, local branch
movement, a separate wall crossing and foot placement on sloping ground.
The simulation decides if the passage is open and where the man goes.
No change here to that decision, the formation, cover or weapon cycling.

## What the camera shows

The 12.38 m pair covers 6 s. The game begins the second rush at
step 266. Pause at frame 68, then at 145 as the team settles.
At 40.64 m the moving team passes the trees on the left of the
screen. The near team still flashes together at frame 119.
At 150.25 m I can follow the movement on the field side of the
road and the flashes beside the cars. The stride difference is too
small to judge. Check the blue side overlay separately at this height.

The two six-second films (Clear and After) plus Pace40 and Pace150
contain 1,200 frames. Each film uses consecutive captures. Each run
matched the tick 1200 hash `c380fcc42c8cc4c3` and logged 114 flashes
and 114 impacts. Both close camera records matched the original
blur-on control. On the original clips motion blur obscured the boots
and stocks during the run. Switching it off makes the movement easier
to inspect. The two middle rifles still move in step. At the halt all
four kneel in a similar pose. The hedge and the positions have not
changed. At 40 and 150 m the camera records matched the earlier
Rush40 and Rush150 runs, which used the default blur.

Check the source frames before drawing conclusions from the encode.
For example, in the 12 m pair at frame 68 there were 20,924 pixels
with a change over 22 in at least one RGB channel, 20,017 inside
the runners' rectangle (x = 350…1239, y = 400…719). Frame 12, before
the rush, had three changed pixels across the whole view. These counts
locate change. They cannot establish whether a stride looks natural.

## Reproduce in a private project

The current comparison is in `Saved/Court/ValeStride` (7,312,432 bytes
of editor assets plus `cues.json`). The cue file SHA-256 is
`18764053936d2c9efc156a74802ae43c1f4514eaa75761c64a506bb19e499edf`.
Reserve these assets for isolated comparisons.

1. Use a new physical staging worktree under `Saved/Court` and copy
   the current soldier content. Copy the assets into Content/Units
   and Content/Bench in the worktree. Use the same [four packs](vale-rifle-contact.md)
   for both sides of the comparison. Keep a clean control. Never run
   the bake against the shared game. The [input list](../../tools/art/court/vale_stride.json)
   pins the 24 original packages.
2. Under the editor lock with the 60-second gap, run the Unreal Python
   commandlet with [vale_stride_bake.py](../../tools/art/court/vale_stride_bake.py)
   and `CONTENTION_STRIDE=bake`. The commandlet edits those private
   copies in place. If interrupted, start again from a fresh copy.
   Launch a fresh commandlet with `CONTENTION_STRIDE=verify`.
   Compare `Saved/stride-bake.json` and `Saved/stride-verify.json`.
   Each file lists all output hashes and 11 sampled joint positions in cm
   at each key. Check the first and last key and the change on reload.
3. Use the same orders, camera, seed and clock as the rifle exchange.
   For the closer pair change the camera at 3 s with
   `Contention.CameraLook 503 482 -157`, then `Contention.CameraGame 12`
   at 3.1 s. Begin a 180-frame burst at 12.5 s. Keep the
   game running to at least the tick 1200 checkpoint.

These are pose studies only. The player samples poses directly.
The copies omit 96 template contact events and 112 sync markers.
Their original and remapped times are in the bake report. Marker rows
give the name and both times in seconds. Event rows also give both
durations. Rebind and verify footsteps against the actual planted
boot and ground surface in Unreal before using a notify-driven player.
Do not route a second copy of the shot sounds through movement clips.

Both Unreal Python commandlets completed without errors or warnings.
The game logs in the controls and trials contain the same startup
errors for the Unreal Python attributes `AgentSkill` and
`PythonTestRunner`. Keep them separate from the movement checks.
The film timing uses a fixed clock. This pass provides no fresh
frame-rate or multi-village measurement.
