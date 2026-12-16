# The street by the church

**15 December 2026 · Brodek Vale · staging for #916**

Open **Street damage** in the private main gallery. Select **First damage**
when the house fire is available. The film runs for eight
seconds with sound on play. Switch between 40 m and 150 m without moving
the playhead. Pause on **Wall** before the roof slips. Compare **Before**
and **After** with the game UI out of view.

## What changed

The camera holds on west_6. The road throws dark plates across broken
metalling. The verge throws lumps of earth and darker dust. The upper
storey opens at the window, then part of the roof folds into the room.
Timbers, broken tile courses and an uneven edge remain after the dust
clears. The original house, weather page and street stay unchanged. The study uses one
upper window bay. The [follow-up study](HOUSE_FIRE.md) adds an independent
second opening to the same room.

The road flash and the roof loss read at both heights. The difference
between the two ground materials is strongest during contact at 40 m.
Individual fallen bricks and the difference between turf and asphalt
are easy to miss at 150 m. Check this in motion in a busy battle before
changing the size or contrast.

This is a Blender study with an authored timeline. The two films use
the same manual stereo mix of existing #802 sounds. The source of fire
is off screen. There is no simulated firing, propagated audio or game
damage decision here. Both impacts on the ground use raised lips above
a dark bed. The actual level does not sink. Broken cover, sight, movement
and continuing damage are simulation questions.

## Art delivery

Private root `Saved/Court/Organic/StreetDamage`. Compare every file with
`street_release.json` and `street_motion.json` using `street_verify.py`.
The private Kit directory holds street.json, finish.json, the FBX meshes
and their matching JSON sidecars. Motion contains motion.json, four
mesh and sidecar pairs and one signed EXR. Keep the full release together.
The original house and weather page remain in the adjacent Intact directory.
The public branch carries source and records only.

| State or layer | Detailed triangles | Reduced triangles |
| --- | ---: | ---: |
| OpenBay | 46,632 | 12,590 |
| OpenRoof | 53,007 | 14,311 |
| Rubble | 3,432 | 660 |
| FracturedRoad | 5,829 | 1,617 |
| TornVerge | 5,049 | 1,353 |
| Settled corner, with the open roof | 67,317 | 17,941 |

Use **one** of the three house states at a time. The broken variants
retain the original pivot, slots, colour and all three UV sets. ValeWash
is channel 2. ValeFracture uses linear vertex RGB and roughness 0.94.
The ground pieces share that slot. Place them on the rendered surface
normal at the art contact. Test the lip against slopes and puddles.

Rubble shares the house pivot and represents the final pose of both
structural cues. Only show the full rubble pile after both events.
Swap out the moving pieces before drawing their settled equivalent.
Keep the mesh aligned to the local grade. The example has no collision
against fences, wires, walls or passing vehicles. It uses authored arcs
with a bounce and a damped slide against approximate ground height.

### Optional replay for the Unreal lane

One indexed mesh per cue holds all the pieces at rest. Each corner has a
UV0 pointing to a texel centre on sample zero. The art export uses UV
origin at bottom left. On import verify top-left UVs against the table
before connecting the offset. Treat the 1024 × 512 EXR as signed linear
RGBA16F data, nearest sampling, no mips, no sRGB. Budget 4 MiB if kept
in that format. Check the cooked format and bounds in engine.

For sample `i = clamp(floor(age_seconds * 24), 0, 100)` add
`(0, 5*i/512)` to the top-left UV. RGB is displacement in local art metres
from rest. Rotate the vector into the same basis as the mesh, convert to
centimetres and add it to the rendered vertex. UV channels and vertex
colours must survive import. Use the per-cue motion bounds while moving.
Clamp on the last sample so a settled piece never launches again. Before
its cue the mesh is absent. Unborn chips collapse to the origin for their
first few samples. Use the final colour alone when settled.

The four cues cover 595 chips at 7,140 triangles total. The EXR drives
position only. Normals stay in the settled pose in this proposed renderer.
The Blender films shade the actual moving pieces and include extra slipping
roof sections, local lighting and volumetric dust. Those layers are
staging references. The motion export covers the airborne chips, boards
and clods. At 150 m the film uses reduced building and ground variants
and all animated chips. The smaller Rubble file is an additional candidate
for use after settling. Test that swap for popping.

`street_finish.py` reimports all ten static meshes and checks material slots,
bounds, UVs, triangle counts, colour and the openings in both states. It
also checks that structural debris stops moving before the hold.
`street_motion.py` reopens the EXR and each FBX and compares every decoded
corner to the source motion over 101 samples. Maximum error in this build
was 4.1 mm. These checks do not measure frame time or verify Unreal import.

## Reproduce privately

Run from the repository root in PowerShell with Blender 5.3, Python with
NumPy and Pillow, FFmpeg and the existing private files. Set `$blender`
and `$ffmpeg` to the local applications. The scene for this study is
ValeOrganic.blend with SHA-256
`a6a3d6768543bec6eccbfd275c15709297b7c10282fdeff65920193eeec51415`.
Use an empty StreetDamage directory in a scratch copy of Organic to rebuild.
FBX and video hashes apply to the delivered release. A fresh export needs
its own inspected records before publication.

```powershell
$court = "tools/art/court"
$root = "Saved/Court/Organic"
$work = "$root/StreetDamage"
$bg = @("-b", "-t", "8", "--factory-startup", "--disable-autoexec", "--python-exit-code", "1")
& $blender @bg -P "$court/street_damage.py" -- $root
& $blender @bg -P "$court/street_finish.py" -- $root
& $blender @bg -P "$court/street_motion.py" -- $root
& $blender @bg -P "$court/street_stage.py" -- $root 40 view40 1280 8
& $blender @bg -P "$court/street_stage.py" -- $root 150 view150 1280 8
python -B -m unittest discover -s $court -p "test_street*.py"
python -B "$court/street_verify.py" $work
python -B "$court/street_review.py" $work D:/Contention/work/802/wav $ffmpeg
python -B "$court/street_review.py" $work
```

The 150 m render caches the static surroundings. The central 640 × 512
region includes the moving shadows. Selected frame arguments after the
sample count produce full-frame inspection renders in a separate directory.
The encoder holds only the quiet first and last poses. It rejects missing
plates during the action. Media publication requires the paired MP4 hashes
in street_review.json. The gallery publisher on #971 verifies the complete
page and media before offering the link. Run check_street_gallery.cjs
with Playwright and Edge on the published gallery. Both return links,
frame jumps, speed, replay, camera switching and narrow screens must pass.

The stereo preview uses only the prepared cuts named in street_audio.json.
Their source sets are recorded in data/audio_sources.json under CC0 or
project ownership. No new third-party purchases or licences.
