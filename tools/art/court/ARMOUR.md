# Armour at the Vale shop

15 December 2026 · #916 and #907 · Blender staging · 7 s with sound

Open **Vehicle combat** from the main gallery. Start with **Armour** at 40 m
at normal speed. Follow the moving vehicle across the driveway. After it stops,
look for dark exposed wheels and pieces that stayed on the ground. Pause on
**Panel** or **Debris** and change height. **Close** tracks the same instant.
At 150 m try the sequence muted with no prior jump to the event. Check whether
the change in movement and outline still tells you which vehicle was hit.
**Truck A** and **Truck B** compare the [earlier encounter](EXCHANGE.md).
They share a clock with each other. Changing vehicle families starts a new scene.

This is an offline example of damage without a sustained fire. It makes no
ruling on whether the vehicle can fight, is destroyed or can move again.
The scene uses the Vale road, hedges, parked cars and shop. Ground breakup
and the blank shop are still weak here. Neither is a new terrain delivery.

## Picture and sound

All event numbers start at zero. The 1280 × 720 films play at 24 frames/s.
Each camera reuses one mesh bake, two airborne volumes per frame from
frame 24 and the same sound cues. The individual sparks are deliberately
larger in the RTS views. Fine brass is culled at distance.

| Frames | What to inspect |
| --- | --- |
| 24 → 26, 28 → 30, 33 → 35 | Three quick source flashes, travel, local paint loss and a short skipping glint each. The vehicle keeps moving. |
| 53 → 55 | One panel departs. It strikes the driveway at 69 while the vehicle continues. |
| 79 → 82 | A stronger flash illuminates the side and gravel. The body rolls, three more pieces leave on 82, 83 and 84. A low dust fan separates from the rising smoke. |
| 101, 102, 110 | Three more ground contacts. The running gear stops at 102 and the body settles with a lean. |
| 156–167 | Four loose meshes hold their final poses. The exposed side and dark stain remain visible through thinning wisps. |

[Audio](armour_audio.py) puts the report, contact and panel landings on
separate cues. The engine slows with the tracks. The stereo field narrows
and the level drops at distance. The WAV sources are existing registered
CC0 cuts from #802 and #353. See [the additional hashes](armour_audio.json)
and [the truck bank](exchange_audio.json). This mix is a timing reference.
Live audibility, occlusion and priority still belong to the engine.

The RTS cameras use the [game zoom bands](game_camera.py) and 50° horizontal
field of view. In the Blender street's metres, let `R` turn −90° about Z.
Use `B = T(514.56, 500, 11.743) R Rx(-0.019)`, with Rx in radians.
The shot looks at `B (4.74, -1.6, 0.18)`. Add
`R (sin(0.255) d, -cos(0.255) d, h)` for the eye. The horizontal offsets
d for h = 40 and 150 are 44.14823 and 113.93156 m. The assembly origin is
`B T(-1.6, -1.82, -0.010)`. Close is a moving inspection camera.

## Private art for an engine trial

All paths here are relative to `Saved/Court/Organic/Armour`. Nothing in
this directory goes into git. Keep the previous combat and street releases
intact. Use the original Motorpool exterior identified by the source digest.

- **Bodywork** contains six FBXs, matching sidecars, [the parts record](armour_parts.json)
  and `motion.json`. Replace only the fixed lower shell. Keep the other
  exterior groups and running gear. Attach frame, rear, middle, forward
  and lid at their bind transforms. Scrape combines the three marks for
  use after the initial burst. The film shows each mark at its own frame.
  Darkening, rocking, wheel rotation and tread circulation are presentation
  in [the stage](armour_stage.py). They are separate from the exported poses.
- The FBXs and poses are in metres, forward −Y, up Z. The illustration
  originally faces +X. Convert between them once. The poses are
  `[x, y, z, qx, qy, qz, qw]`. In the study's fixed assembly space, use
  `body[f] × bind` until release and `poses[f - release]` from then on.
  Applying the moving body again carries fallen debris down the street.
  The 24 Hz tracks are for offline replay. In battle follow the permitted
  unit transform, event and grade. Never drive the unit from these tracks.
- The four loose parts use authored initial motion, then an offline rigid
  body solve against a level plane. Reimport checks the first vertex within
  12 mm of ground, penetration, and rest. The film adjusts each part to
  the street mesh, approximating the outer shoulder beyond that mesh.
  Fine chips use a simpler bounce. Check ground contact again in engine.
- **Far** has an [optional distance variant](armour_far.json). Use one of
  `closed`, `open` (rear gone) or `bare` (all four gone) plus only the loose
  pieces omitted by that state. The last two pieces stay bound until their
  own release. Preserve the missing sections when revisiting the unit.
  Read the baked linear Paint vertex colours with one CladdingPaint material.
  This preserves the shape and simplifies the finish. It omits fine scrape
  geometry. The bare shell carries a baked local stain.
- **AirCards** contains [two projected one-shots](armour_sheets.json) for
  a cheaper material test. The films render the 3D fields. The sheets still
  need comparison in the engine. Keep `armour_grit` on the contact patch
  at ground level (10.4 m span, 2.292 s). Start `armour_haze` three frames
  later by the damaged side (8.9 m span, pivot 0.86 m above grade, 5.792 s).
  Its tail runs beyond the film. Avoid parenting old smoke to a moving unit.
  Both use the [combat layout](COMBAT.md), 8 × 8 tiles of 256 px, straight
  alpha, pivot (0.5, 0.9609375), sRGB fallback and linear RLT and BBF light
  responses. Coverage matches across each triple. The first and last tiles
  are clear and the outer five pixels of each tile are clear. Test mip bleed,
  wind, depth and the base against the vehicle from both sides.

### Cost to verify in battle

| Lower shell and four parts only | Split kit | Distance trial |
| --- | ---: | ---: |
| Intact, visible material sections | 21 | 1 |
| First panel on the ground | 21 | 2 |
| All four pieces visible on the ground plus the stripped shell | 21 | 5 |
| Triangles with all pieces present, excluding scrape | 26,684 | 26,684 |

The distance variant trades extra static assets for fewer sections. It
does not simplify the rest of the vehicle. Both kits keep the same pivots.
The three lower shells share overlapping geometry, so measure resident
memory before deciding which variants to keep. Reimport checks the vertices,
corner colours, slot, transform, UVs and triangle count. The two films at game
height use the split source. The cheaper version loses fine paint detail at
40 m. Keep it for the distance trial. Section counts are not GPU timings.

## Rebuild and check

Use a fresh private destination beside the previous releases. Start with
the same Vale stage and Motorpool scenes. Use Blender 5.3 with OpenVDB,
Python with NumPy and Pillow, FFmpeg with FFprobe, and the licensed sound
library. The following PowerShell commands assume the repository root.

```powershell
$b = 'D:/Contention/tools/blender-5.3.0-windows-x64/blender.exe'
$ff = 'D:/Contention/tools/ffmpeg/ffmpeg-9.1-essentials_build/bin/ffmpeg.exe'
$work = 'D:/Contention/work'
$c = 'Saved/Court'
$r = "$c/Organic/Armour"
$a = 'tools/art/court'
function Invoke-ArmourBlender($script) {
    & $b -b -t 8 --factory-startup --disable-autoexec --python-exit-code 1 -P "$a/$script.py" -- @args
    if ($LASTEXITCODE) { throw "$script failed" }
}
Invoke-ArmourBlender armour_bake $c "$r/Bodywork"
# Check the new FBXs, sidecars and poses against armour_parts.json before continuing.
Invoke-ArmourBlender armour_far $c "$r/Far"
Invoke-ArmourBlender armour_flow "$r/Air"
Invoke-ArmourBlender armour_sheets "$r/AirCards"
python -B "$a/armour_far.py" "$r/Far"
python -B "$a/armour_sheets.py" "$r/AirCards"
Invoke-ArmourBlender armour_stage $c 40 near
Invoke-ArmourBlender armour_stage $c 150 wide
Invoke-ArmourBlender armour_stage $c detail orbit
Invoke-ArmourBlender armour_stage $c 40 farNear --far 0 71 167
Invoke-ArmourBlender armour_stage $c 150 farWide --far 0 71 167
python -B "$a/armour_review.py" $r $work $ff
python -B -m unittest discover -s $a -p 'test_armour*.py'
```

Compare the optional far frames with the corresponding full-detail views.
In the wide shot the village outside a 580 × 360 region remains static.
Only the moving region is rendered again each frame. The encoder checks
every input, both streams, changes in brightness along the five timed
events in each fixed view and the decoded audio against the reference mix.
It cannot establish whether the scene feels convincing.

A fresh FBX export or encode can change bytes. Inspect and version any
replacement kit as a set, including its JSON record, before downstream use.
Verify the films against [the release hashes](armour_review.json). With
the gallery and earlier releases installed, keep every file in
`cab_review.HOT` and `cab_review.COLD` intact. The publisher checks them
against [the hot set](cab_review.json) and [the cold set](bodywork_review.json)
as well as the four [truck films](exchange_review.json). Run
`python -B tools/art/court/armour_review.py $r`. Pin the resulting page in
the gallery publisher and refresh the main collection. With Playwright
and Edge run `node tools/art/court/check_exchange_gallery.cjs --require-armour`.
Verify navigation in both directions before sharing.

**Still open** · Follow the [live handoff](../../../docs/art/claude-brief.md)
for matched, unlabelled Vale captures with and without these changes.
Check the state on return and under load. Log the battle cost and PO verdict.
