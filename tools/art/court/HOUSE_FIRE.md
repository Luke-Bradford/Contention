# The second opening at west_6

**Brodek Vale · 16 December 2026 · Blender staging · #916**

Open **Street damage → House fire** in the private main gallery.
Start at 150 m. At game speed, can you see the new break to the left of
the first one? Pause at **Debris**, switch to 40 m and follow the sash
to the lawn. Check the boards in front of the flames on **Close pass**.
**Burnt** is a later still with all light, smoke and flame from the fire
removed. **First damage** replays the [earlier film](STREET_DAMAGE.md).

The two fixed views keep the poses from the first study. The roof is
already open at frame zero. The second contact is at frame 24, the first
fuel source starts at 50 and the upper smoke simulation starts at 71.
All times use zero-based frames at 24 fps. The new film lasts eight seconds.
The close camera moves to check occlusion. Its encode uses an edge-aware
spatial denoiser on warm pixels. The two game views retain the original
Cycles output apart from the static background blend and compression.
The cut to the cold room
makes no claim about how long a fire takes to go out.

At 40 m the open corner, falling sash and lit floor are distinct.
At 150 m the flash and fire are clearer than the debris. Dark smoke
merges with the tiles early in the burn. The grass repeats across
the plots and the path entrances still look abrupt. Check the same
exchange in the live battle under different light before judging it.

## Scope

One house, two authored upper bays and a roof section. The off-screen
contacts, ignition, spread across the room and extinguished state are art
cues. Only the game can authorise a change in the world. Test the links
to firing, damage, sound, cover, fire and visibility with the
[lead](../../../docs/art/claude-brief.md). No gameplay or editor
changes are in this delivery.

## Private handoff

Use `Saved/Court/Organic/HouseFire` next to the unchanged StreetDamage
and Intact directories. Verify with house_verify.py and house_cards.py
before import. Source records are next to this guide. FBX files, images,
motion data, audio and films stay private.

### Rooms

house_kit.json pins six FBX files with sidecars and a 512 × 512 linear
RGBA mask. Select a single building mesh at the intact pivot. The first
bay refers to the break in the earlier film. The corner is centred at
(8.33, −5.42, 4.31) in house-local art metres.

| Active damage | Mesh suffix | Triangles | Far triangles |
| --- | --- | ---: | ---: |
| Corner alone | LeftBay | 48,048 | 12,726 |
| Both bays, roof present | BothBays | 56,444 | 14,957 |
| Both bays and roof | BothRoof | 69,514 | 18,330 |

Continue to use the earlier OpenBay or OpenRoof for the first bay alone.
The new film uses OpenRoof then BothRoof. The other two new states passed
mesh reimport and opening probes. They still need moving-camera checks.
Keep visible damage on a second event, including when it arrives in the
opposite order. There is no general building fracture system here.

Preserve ten named slots, corner colours and all four UV sets. ValeWash
stays on channel 2. RoomWear on channel 3 samples T_west_6_RoomWear.png
as packed channels with sRGB off. Red is soot, green is heavier char,
blue is an ash rim and alpha is the maximum of soot and ash. Apply the
mask to the affected instance only. Allow soot and char to build separately
and retain both after flames vanish. Do not add a heat glow to a cold room.
See house_light.py for the colour multipliers and reflected light study.

### Fall

house_motion.json pins a single 1,004-triangle mesh with one ValeFracture
slot and 102 loose pieces. Draw at the original house pivot. Keep the
first site's piles separately. The cold pose is the undeformed geometry.
For a visible second break use the signed linear 1024 × 64 RGBA16F
table T_west_6_Sash.exr, 512 KiB before any format conversion. Use
nearest sampling without mipmaps. Check the top-left UV convention on
import. UV0 addresses sample zero. Add `(0, i/64)` for
`i = clamp(floor(24 * age_seconds), 0, 63)`. RGB is the vertex offset
in local art metres. Apply the same rotation and unit conversion as the
mesh. Respect motion_bounds until the offset returns to zero. Hold at
rest. Do not restart the animation on a revisit.

The export replays 712 vertex positions over 64 poses after reimport.
Peak difference from the source is 2.81 mm, rounded. The table carries
position only. The staged glass uses opaque tinted fragments. Debris
samples this plot's ground and follows authored arcs with one bounce
and a short slide. It can pass through moving objects and nearby props.
The film shades the rotating pieces. A position-only material keeps
the rest normals. Test the difference at 40 m.

### Sheets

The review films use two 3D gas bakes with moving embers, wall and beam
obstacles in the room, and animated local lights. The upper plume is a
separate, overlapping bake. The following cheaper option is for an engine
trial. The films do not demonstrate Niagara playback.

house_sheets.json pins five 2048 × 2048 textures and records the three
placements. Each loop uses 64 tiles of 256 px at 24 fps, row major from
top left, straight alpha, pivot (0.5, 246/256). The final part blends
back through earlier samples in associated alpha. Keep depth testing on.

- **room_window** is a vertical linear emissive layer inside the room.
  **room_overhead** faces up. Keep their axes and pivots tied to the house.
  Reduce the second layer at shallow views. Check for doubled brightness.
- **roof_plume** is camera facing, anchored at the broken roof. Use the
  sRGB fallback or the two linear lighting sheets from [COMBAT.md](COMBAT.md).
  Their alpha matches the fallback. Check for smoke separating from the
  opening on rotation. Use only the matching open-roof state for this rig.
- **house_cards.json** gives a twelve-corner outline for each sheet in
  tile pixels, origin top left. Divide by 256 before applying the frame
  offset and tile scale. Each outline covers the union of all frames
  with a three-pixel filtering margin. Test the actual cooked mips.

house_proxy.py checked the three planes inside the broken room at
frame 158 using the fallback smoke. It uses the lighting and embers from
staging. The sheets look brighter and flatter than the full gas, especially
at 40 m. The following projected areas sum the three polygons at 1280 × 720,
before clipping, depth rejection and opacity. Overlap counts more than
once. These numbers measure geometry coverage only.

| Camera | Square area in pixels | Fitted area in pixels | Reduction |
| --- | ---: | ---: | ---: |
| 40 m | 166,925 | 100,685 | 39.7% |
| 150 m | 16,464 | 9,902 | 39.9% |

Compare one house and a dense encounter on the same replay. Record
frame costs, overdraw, streaming and the settled return. Test whether
the movement layer and second flame layer are worth retaining at 150 m.
Live integration, cost and PO acceptance remain open.

## Rebuild and verify

Use Blender 5.3 with OpenVDB, Python with NumPy and Pillow, and FFmpeg
with ffprobe. For a new bake, use an isolated copy of the private Organic
inputs and create an empty HouseFire beside them. Preserve the released
files. FBX and solver results may change on rebuild. Compare new records
before promoting the matching JSON pins in a new release. Copy the
verified Rooms/house_kit.json and Fall/house_motion.json to the source
record directory before building sheets. Do the same for the Sheets
records before the card and review checks. Run the following commands
from the checkout where the source and private inputs are available.

```powershell
$court = "tools/art/court"
$root = "Saved/Court/Organic"
$work = "$root/HouseFire"
$bg = @("-b", "-t", "8", "--factory-startup", "--disable-autoexec", "--python-exit-code", "1")
& $blender @bg -P "$court/house_cut.py" -- $root "$work/Rooms"
& $blender @bg -P "$court/house_motion.py" -- $root "$work/Fall"
& $blender @bg -P "$court/house_gas.py" -- $work Room
& $blender @bg -P "$court/house_gas.py" -- $work Plume
& $blender @bg -P "$court/house_sheets.py" -- $work "$work/Sheets"
python -B "$court/house_verify.py" $work
python -B "$court/house_cards.py" $work --write
python -B "$court/house_cards.py" $work
& $blender @bg -P "$court/house_proxy.py" -- $root "$work/Proxy40" 40 158
& $blender @bg -P "$court/house_proxy.py" -- $root "$work/Proxy150" 150 158
& $blender @bg -P "$court/house_stage.py" -- $root 40 near 8
& $blender @bg -P "$court/house_stage.py" -- $root 150 wide 8
& $blender @bg -P "$court/house_stage.py" -- $root 0 close 12
python -B -m unittest discover -s $court -p "test_house*.py"
python -B -m unittest discover -s $court -p "test_street*.py"
python -B "$court/house_review.py" $work D:/Contention/work/802/wav $ffmpeg
```

The listening mix uses cuts already pinned in street_audio.json, plus
procedural glass, timber and fire noise. The glass and timber hits use
the first landing times. The far mix is attenuated and filtered. Both
the sound and the films stay local. Review all three films and later
stills before pinning their SHA-256 values in house_review.json.

Run `python -B tools/art/court/house_review.py Saved/Court/Organic/HouseFire`
to install the private page after the main gallery exists. The #971
publisher verifies the page, all six new files and the original two films
before replacing the first entry with the combined link. Run
`node tools/art/court/check_street_gallery.cjs --require-fire` with
Playwright and Edge from the art checkout to test it from the home page.
