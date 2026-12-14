# Two EDP field packs

Open **Infantry → EDP uniform → Compare** in `Saved/Art/index.html`.
**Rear** and **Seam** follow the soldier with the high pack.
**Canvas** shows the low pack. **Group** shows both in their squad.
At 40 or 90 m select **Enlarge**, then **High pack** and **Low pack**
to switch between them in the same pictures. **Full frame** restores
the original view. Escape returns to Overview.

The left side shows the original role materials. The first four
pictures follow the second role in the prior [one-role trial](TWILL.md),
where that soldier still wore the original pack. The right side uses
the new material on both roles. **Squad uniforms** uses the new material
on both sides of the personal gear switch. All of these are captures
from private copies of Battle. The [design review](INFANTRY.md) for
new bodies remains open.

## Fit and wear

The bright canvas on the second role is part of the body. Its extra
roll has a different material. I tracked the green bag in the private
colour probe at game height, then followed the same soldier for four
closer views. Only the unmarked game pictures appear on the page.

The [Blender survey](satchel_survey.py) read the original FBXs. On
both bodies the canvas uses the last quarter of the same atlas cell.
The second shell sits 11.319 cm higher. Its width is 33.77 cm compared
with 32.30 cm on the first body. The front pocket sits proud of the
shell at the two near detail levels. The far model omits that pocket.

The [material](satchel.ush) uses the measured height in a parameter
on each of two instances of one parent. The high pack has a deeper
flap, a stitched repair with placement taken from the personal cloth
cut, an olive roll and a brown pocket. The low pack has a shallow
opening and a darker roll. The seam fades with distance. The shapes
come from the existing geometry. These stitches and the repair change
surface colour only. Both uniforms have more of the original darker
inks, with reinforcement at the [shoulders and knees](satchel_cloth.ush).
The six per-person values still come from the game. The original
brightness, normals and surface maps remain in use.

## Daylight and game height

The comparison samples the same pixels on each side with the overlay
off and on. The first soldier uses the exact sample from the previous
[low-sun check](TWILL.md#team-colour-and-the-field). For the second
soldier the mask covers the pixels that changed by more than 22 in a
colour channel under both overlay settings. Measurements are median
display brightness in the changed cloth minus the median to either side
on the grass. A negative value means the sample is darker than the field.

| Sky and height | Low pack before | Low pack now | High pack before | High pack now |
|---|---:|---:|---:|---:|
| Cloud at 40 m | −32.7 | −46.1 | +13.2 | −49.1 |
| Cloud at 90 m | −42.6 | −54.8 | +3.7 | −52.1 |
| Low sun at 40 m | −3.2 | −18.6 | +44.5 | −17.1 |
| Low sun at 90 m | −15.5 | −30.6 | +33.8 | −19.2 |

The table uses the untinted shots. At 40 m in low sun with team
colour on, the two revised samples were 19.6 and 19.4 levels darker
than the field. The close rear pack dropped from 222.7 to 83.6 in
overcast light and from 236.4 to 120.3 in low sun. The two close
angles in both skies retained at least 98.8% of the previously red
armband pixels in the sampled rectangles. This says little about
reading teams in motion, on darker paving or in shade. Check those
cases at the original scale before extending the material.


## Evidence and remaining work

The trial checks 82 new pictures, four diagnostic shots and eight
matching source pictures from the prior wardrobe. The first shader
attempt used a reserved HLSL name. The import succeeded but the game
substituted a default material. That run failed the log check. The
corrected material was compiled in the same private project and every
published pose was captured after the correction.

The log records 112 assignments and 74 extra bags. The fingerprint
`bfeca5e4c8321303` survived a rebuild and independent launch. Turning
personal looks off changed 110 to 1,792 pixels at the eight game
views. In the repeat run zero pixels at those heights differed from
the first launch by more than 22 levels in any colour channel. The
closer group had 21,165 changed pixels on switching looks and 98 on
relaunch. In the overcast group view 93.6% of the original red pixels
in the weaker of the first soldier's two band samples still met the
red threshold. Recheck the markings through motion and distance
changes.

Battle ran using the retained build `b012d28`. The local copy of
`origin/main` at `d82ba7f` includes the ankle and appearance merges.
The changes to appearance code between those revisions clamp floats
for placed objects. The per-soldier data mapping is unchanged. The
look book has JSON tests. Calls to write and restore those records
were confined to tests in that revision. A fresh roster with the same
seed leaves restoration from a saved Battle unverified.

## Timing the personal gear switch

The private editor rendered at 1920 × 1080 and scalability 2 with
streaming off. The two uncapped runs used a fixed simulation step at
30 Hz. Eight Battle starts used the same roster and map. The first
order was off, on, on, off. The second reversed the order. Each
observation uses elapsed wall time for 180 frames after settling,
with four logged frame markers and no screenshots. The checks
required all four kit models to load with personal gear enabled,
and no kit model loads after a rebuild with the switch off.

| Height | Median off | Median on | Paired changes in milliseconds per frame, on minus off |
|---|---:|---:|---|
| 40 m | 18.261 ms | 18.220 ms | +0.744, −3.284, −0.061, +0.228 |
| 90 m | 18.150 ms | 18.014 ms | +0.967, −11.350, +0.422, −1.006 |

One off sample took 29.194 ms per frame at 90 m. The other three
off samples at that height ranged from 17.494 to 18.539 ms. All
samples are included. The paired changes switch sign. Concurrent
host work was uncontrolled. The figures do not establish a speedup
or a reliable cost. This switch covers personal cloth values and
luggage together. Both modes use the new parent. Measure the shader
and attachment draws separately in a cooked build.

## Reproduction

Work under `tools/art/court` in PowerShell 7 with the matching editor
and an available editor lock. Start from the independent [Twill
copies](TWILL.md). All new outputs stay in `Saved/Court/Field/Satchel`.

1. Run Blender in the background with `--factory-startup --python-exit-code 2 --python satchel_survey.py`.
   Run `python satchel_project.py --create` once for the working copy.
2. Run `./satchel.ps1 -Mode Trace -Runs Follow` and
   `./satchel.ps1 -Mode Dyed -Runs Follow,FollowSun` for the diagnostic
   and reference. The optional Scout schedule helps locate the figure.
   Scout pictures are excluded from the checks and the page.
3. Run `./satchel.ps1 -Import` once. If a shader needs a correction,
   `./satchel_refresh.ps1` updates the parent in the working copy.
   Recapture all ten schedules whenever the parent changes.
4. Run `./satchel.ps1 -Runs Follow,FollowSun,Cloud,Sun,PlainCloud,PlainSun,Close,CloseSun,Uniform,Repeat`.
   Check the files with `python satchel_check.py --full`. Inspect the
   paired poses in both skies. Run `python twill_gallery.py` to update
   only the current review.
5. For timing, close other GPU work. Run `./satchel_perf.ps1 -Pass Out`,
   then `./satchel_perf.ps1 -Pass Back` and `python satchel_perf.py`.
   The two passes reverse the switch order. Compare the same game
   frames at each height with the HUD and team overlay disabled.


## Current review checks

Revision `2285e16573fc7dd9` passed the Edge checks at 1366, 768,
390 and 320 pixels wide. Each pass opened 79 clothing comparisons,
32 vehicle comparisons and 30 house views. The test centred both
soldiers in turn in the eight game views, returned to full frame
and exercised Escape to Overview. The art suite passed 416 tests,
including the check that invalid inline JavaScript leaves the
current page and dataset untouched when Node is installed.
