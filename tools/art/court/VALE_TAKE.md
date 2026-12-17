# The church junction · Brodek Vale · 16 December 2026

Open the private `Saved/Art/index.html` and select **Latest → Watch the
exchange**. Play once at 150 m, then at 40 m. Try to name what happened
to the three vehicles and the house before pausing. Keep the health bars
off in the live comparison.

**Earlier** keeps the time and changes back to the original [junction
film](JUNCTION.md). Both cuts share the camera, eleven contacts and the
same 24 fps clock. **Revised** brings the later road, verge, broken tread
and roof into the same shot. These changes are grouped here. Use **Road
and verge**, **Roof collapse** and **After the hit** on Latest to inspect
individual differences. The staging does not change any game outcome.

| Pause | What to compare |
| --- | --- |
| Approach · 0 s | Compare the kerb bank, the ground beside the house, the wall and the wheel wear on both drives. |
| Asphalt · 2.08 s | Low grey spray and pieces crossing the dark road. Check what remains on the surface later. |
| Track · 3.71 s | Follow the tread as it comes away beside the walk. Advance through the dust to see where it lands. |
| Roof · 5.04 s | Watch the chimney and framing drop inside. The opening should stay visible after the dust disperses. |
| Door · 6.79 s | Follow the truck from the first flash through the broken glass, mirror, wheel arch and door. Watch where the door comes to rest. |
| Fire · 9.67 s | Look through the cab opening, then at the pool of light on the road. Check the earlier vehicle and street again. |

**Lighting** opens the nearest of these six stops as an independently
rendered still under low sun or overcast skies. Select the image for full
screen. **After fire** is a separate cold pose with the last geometry and
the effects off. There is no elapsed cooling time in this 11-second cut.
Use **Earlier → Original timing notes and stills** for the full list of
events from [the original staging clock](junction_take.json).

## Read at the two cameras

At 40 m, the split roof and resting tread are clear once the smoke moves.
The fallen door can blend into the edge of the pavement. At 150 m the
larger opening, dark soil and hot cab read first. The loose metal gets
lost against the pavement. The pose alone is insufficient to tell which
survivor can move. At full resolution at least three strongly orange
pixels appear together at frame 189 at 40 m and 193 at 150 m. A test
using only peak brightness at quarter resolution missed the distant
cab. A patch of light canvas was brighter. The colour check catches
premature orange pixels in the fixed cab region, excluding only the
road flash at 44 and the three cab flashes at 128–129, 145–146 and
161–162. A glow confined to those exact frames is indistinguishable from
the intended flashes in this test. It also rejects a brief flash in
place of sustained fire. It cannot predict what a player notices.
Hold that test open for a live response and a return
to the same spot after culling.

Compared with the existing private Slepotice oblique and Drslavice aerial
references in `Organic/HouseFire`, the lawn has less abrupt colour variation
than the earlier take but still lacks the variation in use between gardens.
The apron outline, straight wall, near-identical roofs and number of isolated
shrubs are conspicuous. No reference photograph is packaged here.

## What the scene includes

* Original junction staging and audio from #979 plus the stopped outcome
  from #980. The [mobility study](MOBILITY.md) carries the rolling comparison.
  Landing sounds follow the two track contacts and first tile drop.
* One wall strike followed by the first roof drop from #986. The separate
  roof film contains the second break and the house fire. The cab fire
  uses the existing #974 volume and illumination. The longer wreck fire,
  fluid and wind studies remain separate.
* Asphalt and verge use #987 with depth per frame, including the moving
  vehicles. The far camera uses the reduced set. The fixed camera allows
  a static surround at 150 m. Depth for the moving crop replaces the
  original depth before the dust is drawn.
* The staging walk can stand about 32 cm above the lawn. The bank fits
  both meshes and leaves the road top exposed. The approach uses two
  Cycles renders of the intact scene at the same sample count and light.
  Their ground difference supplies the change in lawn, wheel wear and
  growth. Depth and colour rejection protect moving shapes and transient
  light. This fixed-view technique can miss part of the adjustment under
  moving shadows. A moving camera needs the real surfaces. The kit, terrain
  and original street exports are unchanged.

No claim of battle performance, gameplay damage, visibility, spread,
destruction persistence or final audio. The [art brief](../../../docs/art/claude-brief.md)
requests a matched battle replay. The lead and PO review remains open.

## Rebuild privately

The recorded 150 m render combined two CPU jobs. The first provided
frames 0–146 and the second 147–263. The base and overlapping frames
117 and 144–146 matched in depth. The largest mean absolute colour
difference across these overlaps was 0.009 on an 8-bit scale. The
procedure below renders each height in one job.

Use the private inputs in [JUNCTION.md](JUNCTION.md), including the original
Junction flow cache, 40 and 150 m WAVs and selected movies. Keep the existing
Mobility, Slate and Grit kits and Slate fall data under `Saved/Court/Organic`.
Use Blender 5.3 with CPU Cycles, OpenVDB and OpenImageDenoise, Python 3.12+
with NumPy and Pillow, and FFmpeg with adjacent ffprobe. Use a fresh staging
tree with those inputs. Each render directory is create-only.

Start in this source worktree. Set `$court` to the private Saved/Court
directory, `$work` to the existing audio workspace and `$blender`, `$ffmpeg`
to the executables. Set `$vehicles`, `$street`, `$fire` to the respective
`tools/art/court` directories from #977 at `89faa14`, #988 at `2a843f7`
(includes #986 and #987) and #985 at `d88ccbd` (shared release checks).
Use trusted source checkouts for these Python imports. After integration
a combined directory can supply all three. The final digest readback
runs separately in isolated Python using only the standard library.

```powershell
$code = 'tools/art/court'
$root = Join-Path $court 'Organic'
$take = Join-Path $root 'ValeTake'
New-Item -ItemType Directory -Path $take -ErrorAction Stop
$batch = @('-b','-t','8','--factory-startup','--disable-autoexec','--python-exit-code','1','-P')
$deps = @($court,$vehicles,$street,$fire)
python -B "$code/vale_take_sound.py" $root $work $vehicles $street
if ($LASTEXITCODE) { throw 'Audio guide failed' }
foreach ($h in 40,150) {
    & $blender @batch "$code/vale_take_stage.py" -- @deps "$take/view$h" $h 5
    if ($LASTEXITCODE) { throw 'Moving scene failed' }
    & $blender @batch "$code/vale_take_stage.py" -- @deps "$take/proof$h" $h 9 proof
    if ($LASTEXITCODE) { throw 'Lighting views failed' }
    & $blender @batch "$code/vale_take_yard.py" -- @deps "$take/lane$h" $h sun cloud
    if ($LASTEXITCODE) { throw 'Surface views failed' }
    foreach ($pass in 'proof','film') {
        python -B "$code/vale_take_movie.py" $pass $take $street $h $ffmpeg
        if ($LASTEXITCODE) { throw "Composition failed for $h $pass" }
    }
}
python -B "$code/vale_take_review.py" verify $take $fire $ffmpeg
if ($LASTEXITCODE) { throw 'Review checks failed' }
```

Inspect the decoded films, compare both lights and check the candidate
against `vale_take.json`. A changed byte requires a new review and matching
gallery digest. The publisher requires the exact approved record. It copies
the 31 selected files into a write-once private `review` directory and
checks the selected earlier movies before replacing `Saved/Art/vale.html`.
Use the same command with `publish` in place of `verify` in the private
checkout. Refresh the master site with #971. With Playwright and Edge,
run `node tools/art/court/check_vale_take_gallery.cjs <absolute-path-to-index.html>`.
The landing page requests one WebP. The other camera, earlier cut and
stills load on selection. Keep all binary outputs private.
