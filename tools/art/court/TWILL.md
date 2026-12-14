# First field uniform trial in private Battle

The [two-pack comparison](SATCHEL.md) has replaced this trial on
the review page. The measurements below describe the first material.
Its fixed sample on the grass is the baseline for the current check.

Open `Saved/Art/index.html` and select **Infantry → EDP uniform → Compare**.
**Canvas** and **Group** show the same soldier at the same moment in
the slice. **Canvas in sun** and **Group in sun** change the sky.
The 40 and 90 m choices include the team overlay on and off.
**Enlarge** centres both pictures on the soldier. **Full frame**
restores the squad. The viewer scales the same captured pixels.
**Squad uniforms** uses the revised material on both sides of its
individual gear comparison.

## What was bright

The leading figure still carried a pale bag with the four optional
attachments disabled. The bag is part of the old body. Its material
instance reported a neutral Brightness of 1. In the 2048-square source
atlas, the EDP pack strip had median display RGB (134, 144, 109) and
the adjacent canvas (87, 96, 75).

The [diagnostic](twill_probe.ush) gave each of three older EDP roles its
own colour on a separate copy of the clothing material. The foreground
pack contained 5,832 role 1 pixels in the group view and 56,431 in the
close view. Both samples contained zero role 2 and role 3 pixels. The
figure farther back in green in the diagnostic still carries a pale
role 2 pack in the normal group view. These diagnostic colours never
appear on the review page.

[Blender readback](twill_survey.py) checked the EDP 1 source FBXs at
all three detail levels. The shell, front pocket and roll occupy a
separate strip along the right of the canvas cell. The pocket is
present at the two nearer levels. Its front sits beyond 31.65 cm from
the centre plane. The far model has just the shell and roll. The
[canvas treatment](twill.ush) uses the original fabric sample and
bind-pose position to add darkening, wear, a seam and faded thread.
The pocket seam fades out at distance.

The first trial isolated the pack. That still left a bright shoulder
and waist. The [second treatment](twill_cloth.ush) uses the four EDP
colours from the slice data on the surrounding fabric. It reads the
six [personal values](WASH.md) for print position, dye, fading, rain,
soil and cloth tone. It retains the original face, red tape, normal and
surface maps. No additional sampler or per-person material instance
is needed by this parent. Each trial changed only local asset copies.
The team has other roles with older materials. The current body shapes,
silhouettes and poses remain subject to the [infantry reset](INFANTRY.md).

## Measured result

The two masks from the colour probe isolate the same pack under both
skies. The table uses median brightness from the captured RGB values
on a display scale of 0 to 255. The last column gives the lower of
the two retained red pixel fractions at the shoulder and thigh.

| Frame | Old pack | New pack | Red retained |
|---|---:|---:|---:|
| Canvas | 221.1 | 83.7 | 98.8% |
| Group | 215.9 | 73.1 | 95.5% |
| Canvas in sun | 235.6 | 115.4 | 98.2% |
| Group in sun | 236.3 | 116.0 | 96.8% |

The 112-person roster kept its fingerprint after a rebuild and a fresh
launch. Turning personal looks off changed 120 to 1,789 pixels at
game height across the two factions. Running the same looks twice
changed zero pixels above the same 22-level threshold at these heights.
In the EDP group view the counts were 24,360 and 132. Save loading,
animation variety, material cost and team recognition still need review.

The first soldier enters the 40 m view after the original untinted
capture. The uniform comparison uses the later frame for both tint
settings. Frame 459 at 40 m and frame 639 at 90 m were checked against
Unreal's shot logs at a fixed 30 Hz. The [check](twill_check.py) rejects
an empty comparison or a change in a different part of the frame when
the team overlay switches. The older squad comparison still shows the
whole group at its original timings.

## Team colour and the field

[Read the original pixels](twill_read.py) with `python twill_read.py`.
At each height use only the pixels that changed between old and new
in both overlay settings. Sample the grass at the same height to
either side. Subtract the median for the grass from the median for the
changed area. The first measure is display brightness. The second
is the red channel minus green, useful here because EDP wears red.
The two numbers in each cell show the overlay off and then on.

| Sky | Height | Common pixels | Brightness | Red minus green |
|---|---:|---:|---:|---:|
| Cloud | 40 m | 617 | −32.7 / −32.8 | 0 / +8 |
| Cloud | 90 m | 90 | −42.6 / −42.4 | −10 / +25 |
| Low sun | 40 m | 644 | −3.2 / −4.4 | −3 / +3 |
| Low sun | 90 m | 107 | −15.5 / −19.9 | −13 / +13 |

In this shot the overlay adds a distinct red shift at 90 m. The
weaker result is the low sun at 40 m. The revised cloth comes close
to the surrounding grass in both measurements. Check this case on
the next body at the original viewing scale and during movement.
The samples cover part of one soldier on one surface. The team
recognition decision still requires human review.

## Page checks

Revision `92acc412fde30ff8` passed the local browser checks at 1366,
768, 390 and 320 pixels wide. The checks opened both images in 75
clothing comparisons and 32 vehicle comparisons, exercised 30 house
views and returned to Overview. For all ten enlarged EDP views they
also checked the position of the subject in both frames and restored
the original view. The full trial validated 176 input frames including
the private diagnostic and repeat runs.

## Reproduce on the work machine

Start with the [verified Wardrobe project](WASH.md). Use the retained
editor build and a free editor lock. Run each creation step once under
`tools/art/court`. The four copies live under `Saved/Court/Field/Twill`.

1. Run `python twill_project.py $mode --create` for Trace, Reference
   and Fabric. Use `./twill_stage.ps1 -Mode Trace`, then
   `./twill.ps1 -Mode Trace -Set $set` for Cloud and Close. Run Blender
   in the background with `--factory-startup --python-exit-code 2 --python twill_survey.py`
   and run `python twill_trace.py`.
2. Capture Reference with `./twill.ps1 -Mode Reference -Set $set`
   for Close, Sun and CloseSun. The unchanged overcast reference is
   the checked Wardrobe Personal run. Run `./twill_stage.ps1 -Mode Fabric`
   and the same capture launcher for Fabric in Cloud, Close, Sun and CloseSun.
3. Run `python twill_dye.py --create` then
   `./twill_render.ps1 -Import -Runs Close,CloseSun,Cloud,Sun,Uniform,Repeat`.
   The same role material and geometry are loaded in all six.
   Uniform disables individual looks before rebuilding the battle.
4. Run `./twill_height.ps1 -Mode $mode -Set $set` for Reference
   and Dyed in Cloud and Sun. These runs keep the overlay off as
   the group enters the frame.
5. Run `python twill_check.py --full` and inspect the matched frames.
   After review, `python twill_gallery.py` updates the same page.
   The new comparisons replace the previous one-role, posed or
   single-load menu items. The earlier experiments remain private.
