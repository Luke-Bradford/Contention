# Screenshots of map 01's power lines at the 100 m camera (#372: trees kept out of the wire spans, map01-dressing.md
# 2.6.1), for before/after checks.
# Usage (from the repo root):  & tools/unreal/run_wire_shots.ps1 -Out D:\Contention\work\372\after
# The run is off screen, at low priority and capped at 60 fps (ContentionCapture.ps1). The shots are copied as
# wire_<nn>_<view>.png, with the game log as wire.log. The views (seconds of game time; the first ~45 s are shader
# preparation), each at 100 m and 45 degrees (Contention.CameraPreset ref100) looking north:
#   1 main_road south of the village (avenue + pole line)   2 main_road north of the village
#   3 the village street (service drops to the houses)        4 track_farm, middle   5 track_farm at the farmhouse
param(
    [Parameter(Mandatory = $true)][string]$Out,
    [string[]]$Extra = @(),
    [string]$Engine = "D:\UE\5.8"
)
$ErrorActionPreference = "Stop"
. "$PSScriptRoot\ContentionCapture.ps1"
$views = @("506 230", "518 800", "512 500", "330 470", "240 415")
$names = @("main_road_south", "main_road_north", "village_street", "track_farm_middle", "track_farm_farmhouse")
$schedule = @()
$t = 48
foreach ($v in $views) {
    $schedule += @("$t=Contention.CameraLook $v -90", "$($t + 0.5)=Contention.CameraPreset ref100", "$($t + 4)=Shot showui")
    $t += 5
}
$null = Invoke-ContentionCapture -Out $Out -Name "wire" -Schedule $schedule -ShotNames $names -Seconds ($t + 1) -GameArgs $Extra `
    -LogPattern "fps|wire|dressing \d+ objects|Error" -Engine $Engine
