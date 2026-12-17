# The first flash · Brodek Vale · 16 December 2026

On the private `Saved/Art/index.html` page choose **Latest → Volley**.
Switch between **Earlier** and **Revised** at 40 m and 150 m. **Watch
the volley** holds the same moment. **Play from start** gives the four
seconds with sound. Use **Flash** and **Smoke** to pause and **¼ speed**
to check the transition. Both return links preserve the camera and cut.

The motivation is frame 14 in `904/blast2/impacts` beside the #957
control in `957/b/impacts`. At 110 m in Map 01 the four front vehicles
carry the same white star with a straight edge. The two Vale cuts are
a **Blender reconstruction** with four stationary Motorpool vehicles.
Earlier uses the original private #950 sheet. The camera, poses, light
on the road, directional smoke, low dust and stereo guide are common
to both. Only the flash artwork and its frame lookup differ. The same
staging gain is applied to both. Unreal exposure and bloom may give a
different result. These shots isolate the departure. The gallery's
**Watch the exchange** and **Truck fire** still show impacts and damage.

## What changed

| View | Earlier near-white pixels | Revised near-white pixels | Stereo correlation with guide |
| --- | ---: | ---: | ---: |
| 40 m | 7,764 | 4 | 0.9949 |
| 150 m | 668 | 0 | 0.9960 |

The counts sum the four windows in decoded frame 19 at 1280 × 720.
Each channel must reach 240. The windows are 96 px across at 40 m and
32 px at 150 m. This is a check for white patches. It cannot establish
realism or player recognition. At both heights the revised flashes
remain distinct from the ground. The pole on the right occludes part
of the fourth. The first and third still have similar forked tips.
Check these in motion with a different background and see whether they
remain visible in fog. The soundtrack uses existing private cuts as a
timing guide. Light starts at frame 18. Mean absolute stereo level peaks
in frame 19 in both guides. Every film is 96 frames at 24 fps.

## Unreal trial

Keep the current package and material as controls. The new private pair
is `Saved/Court/Organic/Volley/Release/Kit/volley.png` and `volley.json`.
Check the [selection](volley_atlas.json) before import.

- Use a linear RGBA sheet, straight alpha, pivot (0.5, 0.9609375), top
  left first. The grid is 8 × 8 with 128 px cells. Four 16-frame clips
  share the sheet. At RGBA8 this is 4 MiB before mips, versus 16 MiB
  for the earlier 256 px cells. Check the actual compressed residency.
- Select one variation per visible event. Keep it stable in a replay.
  With zero-based variant k and normalized age a, select
  `16*k + min(15, floor(16*a))`. Duration is 0.24 s. The existing
  full-sheet age lookup would play all four in succession. For a test
  with the current floor(age × 63.99) material supply the selected
  frame centre `(index+0.5)/63.99` as its age input only. Keep the
  real particle age for all other behaviour. Check the transparent
  margin and mip bleed, especially at 150 m.
- Keep the original event, attachment, depth fade, exposure and draw
  size. Follow the moving source during the flash. Leave emitted smoke
  behind. The staging code uses the previous Drift light fields with
  animated sampling and deterministic wind. It draws up to 52 smoke
  and dust particles across these four vehicles. This is a test load.
  Measure timing, overdraw and dropped events with other effects active.
  An isolated four-vehicle cut cannot establish a battle budget.

## Reproduce

Use a fresh private Volley folder. Keep the published inputs and
[media](volley_review.json) intact. From the repository root,
use the same Blender 5.3 CPU build, Python with NumPy and
Pillow, local FFmpeg with ffprobe, and Node with Playwright and Edge.
The earlier private Vale scene, Motorpool, Followup textures, Drift
lighting and audio bank must be available. The support scripts from
#977, #988 and #985 now share the same directory.

```powershell
$art = 'tools/art/court'
$out = 'Saved/Court/Organic/Volley'
$vehicles = $art
$street = $art
$fire = $art
$ff = (Get-Command ffmpeg -CommandType Application -ErrorAction Stop).Source
python -B -m unittest discover -s $art -p test_volley.py
New-Item -ItemType Directory "$out/Release" -ErrorAction Stop
python -B "$art/volley_atlas.py" candidate "$out/Release"
python -B "$art/volley_atlas.py" verify "$out/Release"
if ($LASTEXITCODE) { throw 'Unselected atlas' }
foreach ($h in 40,150) {
    blender -b -t 14 --factory-startup --disable-autoexec --python-exit-code 1 -P "$art/volley_stage.py" -- Saved/Court $vehicles $street $fire $out "view$h" $h 10 12 0 1 2 3 4 5 6 7 8 9 10 11
    if ($LASTEXITCODE) { throw 'Render failed' }
    python -B "$art/volley_movie.py" $out $vehicles $street $fire $h D:/Contention/work $ff
    if ($LASTEXITCODE) { throw 'Encode failed' }
}
python -B "$art/volley_review.py" verify $out $fire $ff
```

Compare the private candidate with the selected record. Only a matching
candidate can pass the same command with `publish` in place of `verify`.
Refresh the gallery with #971 and run
`node tools/art/court/check_volley_gallery.cjs Saved/Art/index.html`.
