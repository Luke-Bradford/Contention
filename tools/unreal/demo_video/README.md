# Demo video of map 01 (#893)

A two-minute video of the game on map 01, cut like a trailer: every frame is a real frame of a deterministic run of the
game (the sim's own fights, no edited results), rendered off screen through the #461 launcher.

## Make it

```powershell
& tools/unreal/run_demo_video.ps1 -Check                    # validate shots.json, print the shot table (no engine)
& tools/unreal/run_demo_video.ps1                           # render every shot, then edit
& tools/unreal/run_demo_video.ps1 -Shots 01_aerial,04_contact   # these shots only (then the edit uses only them)
& tools/unreal/run_demo_video.ps1 -EditOnly                 # re-cut from the frames already rendered
```

Output (default `D:\Contention\work\893`): `contention-map01-demo.mp4`, `contact_sheet.png`, `frames\<shot>\frame_NNNNN.png`,
`logs\<shot>.log` (the game's log: `Battle started ... (seed N, data hash ...)`, fps, the staging commands as they ran).
Each game run takes the shared editor lock (`Saved\Court\Editor.lock` of the main checkout) and releases it when the run ends.
ffmpeg is read from `D:\Contention\tools\ffmpeg\*\bin` (gyan.dev essentials build, fetched through the throttle proxy).

## How a shot is made

* One game run per shot, started with `-UseFixedTimeStep -FPS=30`: every frame is exactly 1/30 s of game time, so the sim
  steps and the camera move the same way each time. `-ContentionSeed` names the sim's seed; `-ContentionCapture`,
  `-ContentionCaptureFrom` and `-ContentionCaptureUI` write the frames from `start` for `length` game seconds (the HUD is in
  them only when the shot says `hud: true`; otherwise `showhud` turns it off).
* The run before `start` is the battle building up from its staging; it is played at full speed and not saved.
* The staging is a list of `<game seconds>=Contention.<command>` entries (spawns, orders, fire missions), the same console
  commands the `run_*_shots.ps1` scripts use. A staged fight is still the sim's: the commands are inputs, the outcome is not
  edited. A sim or data change moves outcomes: re-probe a shot's times (run it with a short `length` and look at its frames and
  log) before the final render.
* The camera path is keyframes. `Contention.CameraTo <seconds> <x> <y> <height> [yaw [pitch|bands]]` eases the RTS camera to a
  pose (smoothstep) and `Contention.CameraTrack <squad> [dx dy]` follows a squad's drawn position (the keyframe's x, y are then
  metres from it). The camera follows the ground and keeps its clearance like the player's camera.
* Slow motion is a higher capture rate (`slowmo`: frames at 30 x N, played at 30), never repeated or dropped frames, and the
  caption says so.

## Edit

`demo_video_edit.py` cuts one clip per shot (lower-third caption from the shot list, fades at both ends, `fade` seconds), adds an
end card, joins them with `-c copy` and checks the length against `max_seconds` (2:15). No audio in v1: the capture is off
screen with no sound device. Audio could be added later from the sim's event log (shots, impacts, blasts with their ticks, as
the game's own audio component reads them): render a track from those events at their game times and mux it with `-i track.wav`.

## Pure parts and tests

`demo_video_plan.py` (the shot list rules and what a shot turns into) and `demo_video_edit.py` (the ffmpeg command lines) have
tests in `test_demo_video_plan.py`; the camera's easing is `Contention.Camera.DemoMove` in the Unreal automation suite.
